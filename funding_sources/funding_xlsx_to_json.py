"""
Converts Financial_program_summary.xlsx to programs_data.json
matching the format used in FinancialProgramDirectory.jsx.

Usage:
    python xlsx_to_json.py                          # uses default input filename
    python xlsx_to_json.py path/to/your_file.xlsx   # specify a different file
"""

import json
import sys
from pathlib import Path

try:
    import pandas as pd
except ImportError:
    sys.exit("pandas is required. Install it with: pip install pandas openpyxl")


def safe_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def safe_str(value):
    s = str(value).strip() if value is not None else ""
    return "" if s.lower() == "nan" else s


def parse_first_page(xl_path: str) -> list[dict]:
    df = pd.read_excel(xl_path, sheet_name="First page", header=0)

    # Row 0 holds the real column labels; data starts at row 1
    data = df.iloc[1:].reset_index(drop=True)

    programs = []
    for _, row in data.iterrows():
        name = safe_str(row.iloc[0])
        if not name:
            continue
        programs.append({
            "name": name,
            "livestock":          safe_int(row.iloc[1]),
            "annualCrops":        safe_int(row.iloc[2]),
            "specialtyCrops":     safe_int(row.iloc[3]),
            "forageHayPasture":   safe_int(row.iloc[4]),
            "forestry":           safe_int(row.iloc[5]),
            "irrigatedPerennial": safe_int(row.iloc[6]),
            "mixedOperations":    safe_int(row.iloc[7]),
            "supportType":        safe_str(row.iloc[8]),
            "droughtScore":       safe_int(row.iloc[9]),
            "notes":              safe_str(row.iloc[10]),
        })
    return programs


def parse_second_page(xl_path: str) -> dict[str, dict]:
    df = pd.read_excel(xl_path, sheet_name="Second page")

    details = {}
    for _, row in df.iterrows():
        name = safe_str(row.get("Program Name", ""))
        if not name:
            continue
        details[name] = {
            "introduction":          safe_str(row.get("Introduction")),
            "eligibility":           safe_str(row.get("Eligibility")),
            "terms":                 safe_str(row.get("Terms")),
            "applicationInstructions": safe_str(row.get("Application Instructions")),
            "resources":             safe_str(row.get("Resources")),
            "factSheet":             safe_str(row.get("Fact sheet")),
            "programWebpage":        safe_str(row.get("Program Webpage")),
            "organization":          safe_str(row.get("Organization")),
        }
    return details


def convert(xlsx_path: str, output_path: str) -> None:
    print(f"Reading: {xlsx_path}")

    programs = parse_first_page(xlsx_path)
    details  = parse_second_page(xlsx_path)

    for program in programs:
        program["details"] = details.get(program["name"], {})

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(programs, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(programs)} programs → {output_path}")


if __name__ == "__main__":
    xlsx_file = sys.argv[1] if len(sys.argv) > 1 else "D:/Websites/AgWaterAPI/funding_sources/Financial program summary 04012026.xlsx"

    if not Path(xlsx_file).exists():
        sys.exit(f"File not found: {xlsx_file}")

    output_file = "D:/Websites/AgWaterAPI/funding_sources/FundingSources.json"
    convert(xlsx_file, output_file)
