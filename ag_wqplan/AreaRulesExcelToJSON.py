#!/usr/bin/env python3
"""Convert the Area Rules spreadsheet into `area_rules.json`.

The first row of the target worksheet defines the JSON property names. Each
subsequent row becomes one object in the output array.
"""
import json
import pandas as pd
from pathlib import Path

DEFAULT_WORKBOOK_PATH = Path(__file__).resolve().parent / "Area Rules by MA and Category_2026.xlsx"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent / "area_rules.json"
DEFAULT_SHEET_NAME = "Area Rules by MA"


def convert_area_rules_excel_to_json():
    df = pd.read_excel(DEFAULT_WORKBOOK_PATH, sheet_name=DEFAULT_SHEET_NAME, engine="openpyxl")
    
    records = []
    
    for _, row in df.iterrows():
        record = {col: row[col] for col in df.columns}
        records.append(record)
        
    
    # Write the JSON output to a file with UTF-8 encoding
    with open(DEFAULT_OUTPUT_PATH, "w", encoding="utf-8") as json_file:
        json.dump(records, json_file, ensure_ascii=False, indent=4)
        
    return records
    
    
    
if __name__ == "__main__":
    # load the area rules from the area_rules.json file
    
    convert_area_rules_excel_to_json()
    
    with open('D:/Websites/AgWaterAPI/ag_wqplan/area_rules.json', 'r', encoding='utf-8') as f:
        area_rules = json.load(f)
    