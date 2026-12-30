#!/usr/bin/env python3
"""Load ag_wq_plan concernQuestions from data.js into PostgreSQL table concern_questions.

Usage:
    python ag_wqplan/import_ag_wqplan_concernQuestions.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List
import config

try:
    import psycopg2
except ImportError:  # pragma: no cover
    psycopg2 = None

TABLE_NAME = "concern_questions"
DATA_JS_PATH = Path(__file__).resolve().parent / "data.js"


def _find_concern_questions_array(text: str) -> str:
    marker = "export const concernQuestions"
    start_marker = text.find(marker)
    if start_marker == -1:
        raise ValueError("Could not find 'export const concernQuestions' in data.js")

    first_bracket = text.find("[", start_marker)
    if first_bracket == -1:
        raise ValueError("Could not find opening '[' for concernQuestions array")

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

    raise ValueError("Could not find closing ']' for concernQuestions array")


def _js_object_array_to_json(js_array: str) -> str:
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

            if ch == "/" and i + 1 < len(text) and text[i + 1] == "/":
                i += 2
                while i < len(text) and text[i] not in ("\n", "\r"):
                    i += 1
                continue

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
    quoted_keys = re.sub(r"([\{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:", r'\1"\2":', no_comments)

    def _replace_single_quoted(match: re.Match[str]) -> str:
        inner = match.group(1)
        inner = inner.replace("\\", "\\\\").replace('"', '\\"')
        inner = inner.replace("\\'", "'")
        inner = inner.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
        inner = re.sub(
            r"[\x00-\x08\x0b\x0c\x0e-\x1f]",
            lambda m: f"\\u{ord(m.group(0)):04x}",
            inner,
        )
        return f'"{inner}"'

    converted_strings = re.sub(r"'((?:\\.|[^'\\])*)'", _replace_single_quoted, quoted_keys)
    no_trailing_commas = re.sub(r",\s*([}\]])", r"\1", converted_strings)
    return no_trailing_commas


def load_concern_questions() -> List[Dict[str, Any]]:
    if not DATA_JS_PATH.exists():
        raise FileNotFoundError(f"data.js not found at: {DATA_JS_PATH}")

    text = DATA_JS_PATH.read_text(encoding="utf-8")
    js_array = _find_concern_questions_array(text)
    json_text = _js_object_array_to_json(js_array)

    try:
        data = json.loads(json_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse concernQuestions array into JSON: {exc}") from exc

    if not isinstance(data, list):
        raise ValueError("Parsed concernQuestions data is not a list")

    return data


def create_table(cur) -> None:
    cur.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
          id TEXT PRIMARY KEY,
          category TEXT NOT NULL,
          text TEXT NOT NULL,
          created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
          updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        """
    )


def upsert_concern_questions(cur, concern_questions: List[Dict[str, Any]]) -> None:
    sql = f"""
    INSERT INTO {TABLE_NAME} (
      id,
      category,
      text,
      updated_at
    )
    VALUES (
      %s,
      %s,
      %s,
      NOW()
    )
    ON CONFLICT (id) DO UPDATE
    SET
      category = EXCLUDED.category,
      text = EXCLUDED.text,
      updated_at = NOW();
    """

    for q in concern_questions:
        cur.execute(
            sql,
            (
                str(q.get("id", "")),
                q.get("category", "") or "",
                q.get("text", "") or "",
            ),
        )


def get_db_connection():
    """Get a connection to the PostgreSQL database used by AgWater services."""
    db_config = {
        "host": config.Config.POSTGRESQL_HOST,
        "database": "ag_wqplan",
        "user": config.Config.POSTGRESQL_USER,
        "password": config.Config.POSTGRESQL_PASSWORD,
        "port": config.Config.POSTGRESQL_PORT,
    }
    if psycopg2 is None:
        raise RuntimeError("'psycopg2' is not installed. Install it to run this script.")

    try:
        return psycopg2.connect(**db_config)
    except psycopg2.Error as e:
        print(f"Error connecting to database: {str(e)}")
    return None


def main() -> None:
    concern_questions = load_concern_questions()

    conn = get_db_connection()
    if conn is None:
        raise RuntimeError("Failed to connect to database using get_db_connection()")

    try:
        with conn:
            with conn.cursor() as cur:
                create_table(cur)
                upsert_concern_questions(cur, concern_questions)
                cur.execute(f"SELECT COUNT(*) FROM {TABLE_NAME};")
                total = cur.fetchone()[0]
        print(
            f"Loaded {len(concern_questions)} concern questions into '{TABLE_NAME}'. Total rows: {total}."
        )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
