#!/usr/bin/env python3
"""Load ag_wq_plan practices from data.js into PostgreSQL table ag_wqplan.

Usage:
    python ag_wqplan/import_ag_wqplan_practices.py

"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List
import config

try:
    import psycopg2  # psycopg2 fallback
except ImportError:  # pragma: no cover
    psycopg2 = None

TABLE_NAME = "practices"
DATA_JS_PATH = Path(__file__).resolve().parent / "data.js"


def _find_practices_array(text: str) -> str:
    marker = "export const practices"
    start_marker = text.find(marker)
    if start_marker == -1:
        raise ValueError("Could not find 'export const practices' in data.js")

    first_bracket = text.find("[", start_marker)
    if first_bracket == -1:
        raise ValueError("Could not find opening '[' for practices array")

    depth = 0
    in_string = False
    string_quote = ""
    escaped = False

    for idx in range(first_bracket, len(text)):
        ch = text[idx]

        if in_string:
            if escaped:
                escaped = False
                continue
            if ch == "\\":
                escaped = True
                continue
            if ch == string_quote:
                in_string = False
            continue

        if ch in ("'", '"'):
            in_string = True
            string_quote = ch
            continue

        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return text[first_bracket : idx + 1]

    raise ValueError("Could not find closing ']' for practices array")


def _js_object_array_to_json(js_array: str) -> str:
    # Remove JS comments only when outside quoted strings.
    def _strip_js_comments(text: str) -> str:
        out = []
        i = 0
        in_string = False
        quote_char = ""
        escaped = False

        while i < len(text):
            ch = text[i]

            if in_string:
                out.append(ch)
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == quote_char:
                    in_string = False
                i += 1
                continue

            if ch in ("'", '"'):
                in_string = True
                quote_char = ch
                out.append(ch)
                i += 1
                continue

            # Line comment: // ...\n
            if ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
                i += 2
                while i < len(text) and text[i] not in ("\n", "\r"):
                    i += 1
                continue

            # Block comment: /* ... */
            if ch == "/" and i + 1 < len(text) and text[i + 1] == "*":
                i += 2
                while i + 1 < len(text) and not (text[i] == "*" and text[i + 1] == "/"):
                    i += 1
                i += 2
                continue

            out.append(ch)
            i += 1

        return "".join(out)

    no_comments = _strip_js_comments(js_array)

    # Quote object keys: { id: 'A1' } -> { "id": 'A1' }
    quoted_keys = re.sub(r"([\{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:", r'\1"\2":', no_comments)

    # Convert single-quoted strings to JSON double-quoted strings.
    def _replace_single_quoted(match: re.Match[str]) -> str:
        inner = match.group(1)
        inner = inner.replace("\\", "\\\\").replace('"', '\\"')
        inner = inner.replace("\\'", "'")

        # Ensure JSON-safe escaping for raw control characters in string values.
        inner = inner.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")

        # Escape any remaining control characters (0x00-0x1F).
        inner = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f]",
            lambda m: f"\\u{ord(m.group(0)):04x}",
            inner,
        )
        return f'"{inner}"'

    converted_strings = re.sub(r"'((?:\\.|[^'\\])*)'", _replace_single_quoted, quoted_keys)

    # Convert JS literals.
    converted_literals = (
        converted_strings.replace(": undefined", ": null")
        .replace(": true", ": true")
        .replace(": false", ": false")
        .replace(": null", ": null")
    )

    # Remove trailing commas in objects/arrays.
    no_trailing_commas = re.sub(r",\s*([}\]])", r"\1", converted_literals)

    return no_trailing_commas


def load_practices() -> List[Dict[str, Any]]:
    if not DATA_JS_PATH.exists():
        raise FileNotFoundError(f"data.js not found at: {DATA_JS_PATH}")

    text = DATA_JS_PATH.read_text(encoding="utf-8")
    js_array = _find_practices_array(text)
    json_text = _js_object_array_to_json(js_array)

    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse practices array into JSON: {exc}") from exc

    if not isinstance(data, list):
        raise ValueError("Parsed practices data is not a list")

    return data


def create_table(cur) -> None:
    cur.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
          id TEXT PRIMARY KEY,
          title TEXT NOT NULL,
          category TEXT NOT NULL,
          helps JSONB NOT NULL DEFAULT '[]'::jsonb,
          ecosystem_benefits TEXT,
          costs TEXT,
          benefits TEXT,
          links JSONB NOT NULL DEFAULT '[]'::jsonb,
          tags JSONB NOT NULL DEFAULT '[]'::jsonb,
          tmdls JSONB NOT NULL DEFAULT '[]'::jsonb,
          compliance_notes TEXT,
          created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )


def _to_json(value: Any) -> str:
    if isinstance(value, list):
        return json.dumps(value)
    return json.dumps([])


def upsert_practices(cur, practices: List[Dict[str, Any]]) -> None:
    sql = f"""
    INSERT INTO {TABLE_NAME} (
      id,
      title,
      category,
      helps,
      ecosystem_benefits,
      costs,
      benefits,
      links,
      tags,
      tmdls,
      compliance_notes,
      updated_at
    )
    VALUES (
      %s,
      %s,
      %s,
      %s::jsonb,
      %s,
      %s,
      %s,
      %s::jsonb,
      %s::jsonb,
      %s::jsonb,
      %s,
      NOW()
    )
    ON CONFLICT (id) DO UPDATE
    SET
      title = EXCLUDED.title,
      category = EXCLUDED.category,
      helps = EXCLUDED.helps,
      ecosystem_benefits = EXCLUDED.ecosystem_benefits,
      costs = EXCLUDED.costs,
      benefits = EXCLUDED.benefits,
      links = EXCLUDED.links,
      tags = EXCLUDED.tags,
      tmdls = EXCLUDED.tmdls,
      compliance_notes = EXCLUDED.compliance_notes,
      updated_at = NOW();
    """

    for p in practices:
        cur.execute(
            sql,
            (
                str(p.get("id", "")),
                p.get("title", "") or "",
                p.get("category", "") or "",
                _to_json(p.get("helps")),
                p.get("ecosystemBenefits"),
                p.get("costs"),
                p.get("benefits"),
                _to_json(p.get("links")),
                _to_json(p.get("tags")),
                _to_json(p.get("tmdls")),
                p.get("complianceNotes"),
            ),
        )


def get_db_connection():
    """
    Get a connection to the PostgreSQL database used by AgWater services.
    """
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': 'ag_wqplan',
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }
    try:
        return psycopg2.connect(**db_config)
    except psycopg2.Error as e:
        print(f"Error connecting to database: {str(e)}")
    return None


def main() -> None:
    practices = load_practices()

    conn = get_db_connection()
    if conn is None:
        raise RuntimeError("Failed to connect to database using get_db_connection()")

    try:
        with conn:
            with conn.cursor() as cur:
                create_table(cur)
                upsert_practices(cur, practices)
                cur.execute(f"SELECT COUNT(*) FROM {TABLE_NAME};")
                total = cur.fetchone()[0]
        print(f"Loaded {len(practices)} practices into '{TABLE_NAME}'. Total rows: {total}.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
