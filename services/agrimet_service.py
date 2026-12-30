from flask import json, jsonify, current_app
import os, sys
from pathlib import Path

sys.path.append("/Websites/AgWaterAPI")

from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import requests
import globals
import psycopg2
import config
#import pyet

from psycopg2.extras import RealDictCursor
from agrimet.crop_coefficients import CropCoefficients

# AGRIMET_DATA_DIR = "d:\\Websites\\AgWaterAPI\\agrimet\\histEtSummaries"

def get_agrimet_db_connection():
    """
    Get a connection to the Agrimet PostgreSQL database.
    """
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': 'agwater',
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }
    try:
        conn = psycopg2.connect(**db_config)
        return conn
    except psycopg2.Error as e:
        globals.agrimet_logger.error(f"Database connection error: {str(e)}")
        return None

cropCodes = {
    "ALFA": "Alfalfa",
    "ALFM": "Alfalfa (Mean)",
    "ALFN": "Alfalfa (New Plant)",
    "ALFP": "Alfalfa (Peak)",
    "APPL": "Apples",
    "ASPA": "Asparagus",
    "BEAN": "Dry Beans",
    "BEET": "Sugar Beets",
    "BETS": "Beets (Table)",
    "BLGR": "Bluegrass Seed",
    "BLUB": "Blueberries",
    "BROC": "Broccoli",
    "CABG": "Cabbage",
    "CBBG": "Cabbage (Green)",
    "CGRP": "Concord Grapes",
    "CHRY": "Cherries",
    "CRAN": "Cranberries",
    "CRTS": "Carrot Seed",
    "FCRN": "Field Corn",
    "GARL": "Garlic",
    "GRSD": "Grass Seed",
    "HAYP": "Fescue Grass Hay (Peak Daily Consumptive Use for Mature Grass Hay)",
    "HAYM": "Fescue Grass Hay (Mean Annual Use with 3 Seasonal Cuttings)",
    "HOPS": "Hops",
    "HZLN": "Hazelnuts",
    "LAWN": "Lawn",
    "LILY": "Easter Lilies",
    "MELN": "Melons",
    "NMNT": "New Mint",
    "ONYN": "Onion",
    "ORCH": "Orchards",
    "PAST": "Pasture",
    "PEAR": "Pears",
    "PEAS": "Peas",
    "PECH": "Peaches",
    "POP1": "First Year Poplar Trees",
    "POP2": "Second Year Poplar Trees",
    "POP3": "Third Year + Poplar Trees",
    "POTA": "Potatoes",
    "POTS": "Potatoes (Shepody)",
    "PPMT": "Peppermint",
    "RAPE": "Rapeseed (Canola)",
    "SAFL": "Safflower",
    "SPMT": "Spearmint",
    "SBAR": "Spring Barley",
    "SBRY": "Strawberry",
    "SCRN": "Sweet Corn",
    "SGRN": "Spring Grain",
    "SPMT": "Spearmint",
    "SPNC": "Spinach",
    "SQSH": "Squash",
    "TBER": "Trailing Berries",
    "WGRN": "Winter Grain",
    "WGRP": "Wine Grape",
}


weather_data_codes = [
    {'code': 'ET', 'description': 'penman_et_in_day'},
    {'code': 'ETRS', 'description': 'et_alfalfa_in_day'},
    {'code': 'ETOS', 'description': 'et_grass_in_day'},
    {'code': 'MM', 'description': 'avg_tmp_f'},
    {'code': 'MN', 'description': 'min_tmp_f'},
    {'code': 'MX', 'description': 'max_tmp_f'},
    {'code': 'PP', 'description': 'precip_in_day'},
    {'code': 'PU', 'description': 'precip_water_yr'},
    {'code': 'SR', 'description': 'solar_langley_day'},
    {'code': 'TA', 'description': 'avg_hum_pct'},
    {'code': 'TG', 'description': 'gdds_50f'},
    {'code': 'UA', 'description': 'av_wspd_mph'},
    {'code': 'UD', 'description': 'av_wdir'},
    {'code': 'WG', 'description': 'windgst_mph'},
    {'code': 'WR', 'description': 'windrun_mi_day'},
    {'code': 'YM', 'description': 'avg_dew_f'}
    ]


etCols = [
    "Daily Penman ET (in)-4",
    "Daily Penman ET (in)-3",
    "Daily Penman ET (in)-2",
    "Daily Penman ET (in)-1",
    "Daily Penman ET (in)",
]



def get_gdds(t_mins, t_maxs, t_upper, t_base):
    """Vectorized growing degree days calculation using NumPy.

    Parameters
    - t_mins, t_maxs: array-like of same length (lists or numpy arrays)
    - t_upper: float, upper threshold for daytime temperature
    - t_base: float, base temperature

    Returns a numpy array of GDD values (float). Invalid entries become np.nan.
    """
    tmin_arr = np.asarray(t_mins, dtype=float)
    tmax_arr = np.asarray(t_maxs, dtype=float)

    if tmin_arr.shape != tmax_arr.shape:
        raise ValueError("t_mins and t_maxs must have the same shape")

    # Apply caps/floors
    tmax_c = np.minimum(tmax_arr, t_upper)
    tmin_c = np.maximum(tmin_arr, t_base)

    # Compute GDD and floor at 0
    gdd = ((tmax_c + tmin_c) / 2.0) - t_base
    gdd = np.where(gdd < 0, 0.0, gdd)

    return gdd


def get_gdd(t_min, t_max, t_upper, t_base):
    """
    Parameters
    - t_min, t_max: scalar values for minimum and maximum temperatures
    - t_upper: float, upper threshold for daytime temperature
    - t_base: float, base temperature

    Returns a float representing the GDD value. Invalid entries become np.nan.
    """
    # Apply caps/floors
    tmax_c = np.minimum(t_max, t_upper)
    tmin_c = np.maximum(t_min, t_base)

    # Compute GDD and floor at 0
    gdd = ((tmax_c + tmin_c) / 2.0) - t_base
    gdd = max(gdd, 0.0)
    return gdd


def get_station_summary_data(station_id, start_date, end_date):
    """
    Retrieve summary ET data for a station within a specified date range.

    Args:
        station_id (str): The station ID (e.g., 'abei', 'bfgi')
        start_date (str or date): Start date in 'MM/DD' format or date object
        end_date (str or date): End date in 'MM/DD' format or date object

    Returns:
        list: List of dictionaries of weather station data for the specified date range

    Raises:
        ValueError: If date format is invalid

    Example:
        >>> data = get_station_summary_data('abei', '06/01', '06/10')
    """
    try:
        conn = get_agrimet_db_connection()
        if conn is None:
            return None

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        sql = "SELECT * FROM daily_station_data WHERE station = %s AND date BETWEEN %s AND %s ORDER BY date ASC"
        globals.agrimet_logger.info(f"get_station_summary_data: Executing SQL: {sql} with params: {(station_id, start_date, end_date)}")
        cursor.execute(sql, (station_id, start_date, end_date))
        globals.agrimet_logger.info(f"get_station_summary_data: Query executed successfully.")
        rows = cursor.fetchall()
        globals.agrimet_logger.info(f"get_station_summary_data: Number of rows fetched: {len(rows)}")
        
        if not rows:
            globals.agrimet_logger.warning(
                f"No summary data found for station {station_id} from {start_date} to {end_date}"
            )
            return None
        
        return [dict(row) for row in rows]
        
    except psycopg2.Error as e:
        globals.agrimet_logger.error(f"PostgreSQL error: {str(e)}")
        return None
    except Exception as e:
        globals.agrimet_logger.error(
            f"Error fetching summary data for station {station_id}: {str(e)}"
        )
        return None
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()



### WORKING
def get_agrimet_crop_coefficients():
    """Retrieves crop coefficients for a specific crop type."""
    try:
        # make an instance of the CropCoefficients class
        #ccs = CropCoefficients()
        #coeffs = ccs.get_coefficients_from_database(crop_type)
        #return coeffs
        '''url = "https://www.usbr.gov/pn/agrimet/cropcurves/crop_coefficients.txt"
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        records = {}
        lines = response.text.splitlines()

        # Skip the header block and parse each data line by fixed token counts.
        for line in lines[3:]:
            line = line.strip()
            if not line:
                continue

            # First 23 whitespace-delimited fields are fixed; remainder is free-text comment.
            parts = line.split(maxsplit=23)
            if len(parts) < 23:
                continue

            curve_number = int(parts[0])
            crop_coefficients = [float(value) for value in parts[1:22]]
            crop_abbreviation = parts[22]
            comment = parts[23] if len(parts) > 23 else ""
            
            # add crop names by translating the crop abbreviation using the cropCodes dictionary
            records[crop_abbreviation] = {
                "curve_number": curve_number,
                "crop_coefficients": crop_coefficients,
                "crop_name": cropCodes.get(crop_abbreviation, "Unknown Crop"),
                "comment": comment,
            }'''
            # read JSON file with crop coefficients, then parse them into the same format as above
        with open('./agrimet/crop_coefficients.json', 'r') as f:
            data = json.load(f)
            records = {}
            
            for key, value in data.items():
                crop_abbreviation = key
                if not crop_abbreviation:
                    continue
                records[crop_abbreviation] = {
                    "curve_number": value.get("curve_number"),
                    "crop_coefficients": value.get("crop_coefficients"),
                    "crop_name": cropCodes.get(crop_abbreviation, "Unknown Crop"),
                    "comment": value.get("comment", ""),
                }
            
        return records
        
    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching Agrimet Crop Coefficients: {str(e)}")
        return None


def get_agrimet_crop_coefficient(crop_code):
    """Retrieves crop coefficients for a specific crop code."""
    try:
        coeffs = get_agrimet_crop_coefficients()
        if coeffs is None:
            return None

        for coeff in coeffs:
            # convert each string to lowercase and compare to the crop code parameter (also converted to lowercase)
            if coeff["crop_code"].lower() == crop_code.lower():
                return coeff

        return None

    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching Agrimet Crop Coefficient for {crop_code}: {str(e)}")
        return None


 
 
def get_agrimet_station_daily_weather_data(station, start_date, end_date=None, include_crop_data=True):
    """
    Retrieves year-to-date weather data for the given station (all crops for that station).
    """
    try:
        # get the year-to-date weather data.
        if end_date is None:
            end_date = datetime.now().strftime("%m-%d-%Y")
            
        start_month = start_date.split("-")[0]
        start_day = start_date.split("-")[1]
        start_year = start_date.split("-")[2]
        
        end_month = end_date.split("-")[0]
        end_day = end_date.split("-")[1]
        end_year = end_date.split("-")[2]
        
        #current_year = pd.Timestamp.now().year
        #yesterday_month = (pd.Timestamp.now() - pd.Timedelta(days=1)).month
        #yesterday_day = (pd.Timestamp.now() - pd.Timedelta(days=1)).day
        
        fields = 'pcode=ET&pcode=ETRS&pcode=ETOS&pcode=MN&pcode=MX&pcode=PP&pcode=SR&pcode=TA&pcode=TG&pcode=YM&pcode=UA'  #&pcode=SR2&pcode=RHN'
        dates = f"year={start_year}&month={start_month}&day={start_day}&year={end_year}&month={end_month}&day={end_day}"
        url = f"https://www.usbr.gov/pn-bin/daily.pl?station={station}&{dates}&{fields}"
        globals.agrimet_logger.info(f"Fetching daily weather data for station {station} from URL: {url}")
        
        response = requests.get(url)
        response.raise_for_status()
        data_text = response.text
        
        # extract text between in the strings "BEGIN DATA" and "END DATA"
        data_text = data_text.split("BEGIN DATA")[1].split("END DATA")[0].strip()

        # Parse the text into a DataFrame, skip first 19 rows, replace "NO RECORD" with NaN
        from io import StringIO
        weather_df = pd.read_csv(
            StringIO(data_text),
            dtype=str
        )
        
        globals.agrimet_logger.info(f"Fetched daily weather data for station {station} with {len(weather_df)} rows")
            
        # Replace "NO RECORD" with NaN, handling potential trailing spaces
        weather_df = weather_df.replace("NO RECORD", pd.NA)
        weather_df = weather_df.replace("NO RECORD   ", pd.NA)
        
        
        # remove the station name from th ecolumn names, e.g. "ABEI ET" becomes "ET"
        weather_df.columns = [col.replace(f"{station.upper()} ", "") for col in weather_df.columns]        

        # replace all column names with stripped versions of themselves to handle any trailing spaces in the column names
        weather_df.columns = [col.strip() for col in weather_df.columns]
        
        # remove any rows with nans
        weather_df = weather_df.dropna(axis=0, how='any')
            
        # Convert numeric columns to float (except DATE column)
        for col in weather_df.columns:
            if col != "DATE":
                weather_df[col] = pd.to_numeric(weather_df[col], errors="coerce")
                    
        # have weather data.  Now get crop date data for this station.
        if include_crop_data:
            crop_stage_data = get_agrimet_station_crop_data(station)
            crop_data = crop_stage_data["crop_data"] if crop_stage_data and "crop_data" in crop_stage_data else None
        else:
            crop_data = None
        
        # have crop data, now get crop coefficients for all crops.
        if include_crop_data and crop_data is not None:
            globals.agrimet_logger.info(f"Fetching crop coefficients for station {station}")
            crop_coefficients = get_agrimet_crop_coefficients()
            '''     crop_coefficients is a dictionary with crop codes as keys and values that are dictionaries with keys:{
                    "curve_number": curve_number,
                    "crop_coefficients": crop_coefficients,
                    "crop_name": cropCodes.get(crop_abbreviation, "Unknown Crop"),
                    "comment": comment,
                }
                '''
        
            # crop_data is a list of dicts, each dict has keys: CropCode, Start Date, Full Cover Date, Termination Date, Daily Penman ET (in)-4, Daily Penman ET (in)-3, Daily Penman ET (in)-2, Daily Penman ET (in)-1, Daily Penman ET (in), Sum ET (in), 7 Day Use, 14 Day Use, Name
            crop_info = {}   # key=cropCode, value is array, one item per day of growing season; 
                             # each item is a dict with keys Date, ET, ETrs, ETos, ETa, Kc, CumGrowingDegreeDays, Precipitation, GrowthStage
            station = station.upper()
        
            crop_cggd = {}  # key=cropCode, value is array of cumulative growing degree days for each day of the growing season
            crop_days = {}  # key=cropCode, value is array of days since start of growing season for each day of the growing season
            
            # iterate through dates in the weather data DataFrame
            for index, row in weather_df.iterrows():
                date_str = row["DATE"]  # eg 01/01/2026
                date = pd.to_datetime(date_str, format="%m/%d/%Y")
                for record in crop_data[1:]:
                    # for this cropCode get the start date, full cover date, and termination date. Then determine the growth stage indicators based on the current date.
                    crop_code = record["CropCode"]
                    if crop_code not in crop_coefficients:
                        continue
                
                    if crop_code not in crop_cggd:
                        crop_cggd[crop_code] = 0
                    cumGDD = crop_cggd[crop_code]
                       
                    if crop_code not in crop_days:
                        crop_days[crop_code] = 0

                    start_date = record["Start Date"]  # eg 01/01
                    full_cover_date = record["Full Cover Date"]  # eg 01/01
                    termination_date = record["Termination Date"] # eg 12/31
                

                    # determine growth stage indicators based on the current date and the crop's start, full cover, and termination dates.
                    if date < pd.to_datetime(start_date + f"/{date.year}", format="%m/%d/%Y"):
                        continue  # skip dates before the start date

                    elif date < pd.to_datetime(full_cover_date + f"/{date.year}", format="%m/%d/%Y"):
                        growth_stage = "emergence to full cover"
                    elif date < pd.to_datetime(termination_date + f"/{date.year}", format="%m/%d/%Y"):
                        growth_stage = "full cover to termination"
                    else:
                        continue
                
                    growing_season_length = (pd.to_datetime(termination_date + f"/{date.year}", format="%m/%d/%Y") - pd.to_datetime(start_date + f"/{date.year}", format="%m/%d/%Y")).days
                
                    kcLeftIndex = 20*crop_days[crop_code]/growing_season_length  # get index into KC array for this day of the growing season
                    kcRightIndex = kcLeftIndex + 1
                    if kcLeftIndex > 19:
                        kcLeftIndex = 19
                        kcRightIndex = 20
                    
                    kcLeft = crop_coefficients.get(crop_code, {}).get("crop_coefficients", [None] * 20)[int(kcLeftIndex)]
                    kcRight = crop_coefficients.get(crop_code, {}).get("crop_coefficients", [None] * 20)[int(kcRightIndex)]
                    # interpolate kc for this day of the growing season based on the two surrounding kc values
                    # and the position of this day between them
                    if kcLeft is not None and kcRight is not None:
                        fraction = (crop_days[crop_code] % (growing_season_length/20)) / (growing_season_length/20)
                        kc = kcLeft + (kcRight - kcLeft) * fraction
                    else:
                        kc = 0  # if we don't have kc values, set kc to None

            
                    # calculate cumulative growing degree days for this crop up to this date, using the daily min and max temperatures from the weather data and a base temperature of 50F
                    t_min = row[f"{station} MN"]
                    t_max = row[f"{station} MX"]
                    t_base = 50.0
                    gdd = get_gdd(t_min, t_max, t_upper=86.0, t_base=t_base)
                    cumGDD += gdd
                    crop_cggd[crop_code] = cumGDD
                    crop_days[crop_code] += 1
                    try:
                        if pd.isna(row[f"{station} ET"]):
                            continue  # skip this date if we don't have ET data for it
                        if pd.isna(row[f"{station} ETRS"]):
                            continue  # skip this date if we don't have precipitation data for it
                        if pd.isna(row[f"{station} ETOS"]):
                            continue  # skip this date if we don't have precipitation data for it
                        #if pd.isna(row[f"{station} ETa"]):
                        #    continue  # skip this date if we don't have precipitation data for it
                        #if pd.isna(kc):
                        #    continue  # skip this date if we don't have a kc value for it
                        #if pd.isna(gdd):
                        #    continue  # skip this date if we don't have valid GDD data for it
                        #if pd.isna(cumGDD):
                        #    continue  # skip this date if we don't have valid cumulative GDD data for it
                
                        crop_info.setdefault(crop_code, []).append({
                            "Date": date_str,
                            "ET": row[f"{station} ET"],
                            "ETrs": row[f"{station} ETRS"],
                            "ETos": row[f"{station} ETOS"],
                            "ETa": row[f"{station} ET"]*kc,  # assuming ETa is the same as ET for this example
                            "Kc": kc,
                            "CumGrowingDegreeDays": cumGDD,
                            "GrowthStage": growth_stage,
                            "Precipitation": row[f"{station} PP"]
                        })
                    
                    except KeyError as e:
                        globals.agrimet_logger.error(f"Missing expected column in weather data: {str(e)}")
                        continue
            
        # all done, return the crop_info dict which has all the data for each crop for each day of the growing season.

        weather_data = weather_df.reset_index(drop=True).drop_duplicates();
        weather_column_names = weather_data.columns.tolist()
        weather_column_names = [col.replace(f'{station} ', '') for col in weather_column_names]  # strip station prefix from column names
        weather_column_names = [col.strip() for col in weather_column_names]  # strip any trailing spaces from column names
        weather_data.columns = weather_column_names  # rename the columns in the DataFrame
        weather_data = weather_data.to_dict(orient='records')
        
        if include_crop_data:
            crop_names = {code: cropCodes.get(code, "Unknown Crop") for code in crop_info.keys()}
            return {"crop_names": crop_names, "crop_codes": list(crop_info.keys()), "data": crop_info, "weather_data": weather_data, "weather_column_names": weather_column_names}
        else:
            return {"weather_data": weather_data, "weather_column_names": weather_column_names}
        
    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching crop data for station {station}: {str(e)}")
        return {"success": False, "error": str(e)}


def get_agrimet_station_crop_data(station):
    """
    Retrieves the past five days of Crop ET for the given station (all crops for that station).
    """
    try:
        url = f"https://www.usbr.gov/pn/agrimet/chart/{station}ch.txt"
        df = pd.read_csv(url,skiprows=1)

        '''
        # fix the bug in agrimet's data
        sevenDay= df.iloc[:,10].values
        # for each value in the 7 Day Use column, split it into two strings of length 3.
        # Store the first 3 characters back in the 7 Day Use column and the next 3 characters in the 14 Day Use column.
        for i, value in enumerate(sevenDay):    
            if isinstance(value, str) and len(value) >= 6:
                df.iloc[i,10] = float(value[:3])
                df.iloc[i,11] = float(value[3:6])
            else:
                df.iloc[i,10] = 0.0
                df.iloc[i,11] = 0.0 
        '''
        # replace NANs with 0.0 in the 7 Day Use and 14 Day Use columns
        df.iloc[:,4] = df.iloc[:,4].fillna(0.0)
        df.iloc[:,5] = df.iloc[:,5].fillna(0.0)
        df.iloc[:,6] = df.iloc[:,6].fillna(0.0)
        df.iloc[:,7] = df.iloc[:,7].fillna(0.0)
        df.iloc[:,8] = df.iloc[:,8].fillna(0.0)
        df.iloc[:,9] = df.iloc[:,9].fillna(0.0)
        df.iloc[:,10] = df.iloc[:,10].fillna(0.0)
        df.iloc[:,11] = df.iloc[:,11].fillna(0.0)
        
        # Crop,Start Date,Full Cover Date,Terminate Date,4,3,2,1,Daily Forecast,Sum ET,7 Day Use,14 Day Use
        column_labels = [
                "CropCode",
                "Start Date",
                "Full Cover Date",
                "Termination Date",
                "Daily Penman ET (in)-4",
                "Daily Penman ET (in)-3",
                "Daily Penman ET (in)-2",
                "Daily Penman ET (in)-1",
                "Daily Penman ET (in)",
                "Sum ET (in)",
                "7 Day Use",
                "14 Day Use",
            ]
        df.columns = column_labels
        
        cropNames = list( df["CropCode"].iloc[1:].values)
        #ETr,01/01,01/01,12/31,0.13,0.09,0.09,0.05,0.09,6.7,0.71.4
        etrefs = df.iloc[0,4:]
        
        df["Name"] = df["CropCode"]
        df = df.dropna(axis=0, how='all')  # drop rows where all values are NaN
        
        json_output = df.to_json(orient="records")
        #json_output = json.dumps(json.loads(json_output))  # Convert JSON string to Python list of dicts
        json_output = json.loads(json_output)  # Convert JSON string to Python list of dicts
        #print(json.dumps(json.loads(json_output), indent=2))
        #etrefs = etrefs.astype(float).tolist()
        #etrefs = [0.0 if pd.isna(x) else float(x) for x in etrefs]
        #return {"crop_codes": cropNames, "etrefs": etrefs.tolist(), "crop_data": json_output}
        return {"crop_codes": cropNames, "etrefs": [], "crop_data": json_output}
        
    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching crop data for station {station}: {str(e)}")
        return {"success": False, "error": str(e)}













def get_agrimet_station_daily_et_data(station, year):
    """
    Retrieves year-to-date  Daily ET and other data for the given station (all crops for that station).
    Removes any stations wth no data for a given day
    
    """
    try:
        # get the year-to-date weather data.
        current_year = pd.Timestamp.now().year
        yesterday_month = (pd.Timestamp.now() - pd.Timedelta(days=1)).month
        yesterday_day = (pd.Timestamp.now() - pd.Timedelta(days=1)).day
        
        
        url = f"https://www.usbr.gov/pn-bin/daily.pl?station={station}&year={current_year}&month=1&day=1&year={current_year}&month={yesterday_month}&day={yesterday_day}&pcode=ET&pcode=ETRS&pcode=ETOS&pcode=MN&pcode=MX&pcode=PP"
        globals.agrimet_logger.info(f"Fetching daily ET data for station {station} from URL: {url}")
        
        response = requests.get(url)
        response.raise_for_status()
        data_text = response.text
        
        # extract text between in the strings "BEGIN DATA" and "END DATA"
        data_text = data_text.split("BEGIN DATA")[1].split("END DATA")[0].strip()

        # Parse the text into a DataFrame, skip first 19 rows, replace "NO RECORD" with NaN
        from io import StringIO
        weather_df = pd.read_csv(
            StringIO(data_text),
            dtype=str
        )
        
        globals.agrimet_logger.info(f"Fetched daily ET data for station {station} with {len(weather_df)} rows")
            
        # Replace "NO RECORD" with NaN, handling potential trailing spaces
        weather_df = weather_df.replace("NO RECORD", pd.NA)
        weather_df = weather_df.replace("NO RECORD   ", pd.NA)
        
        # replace all column names with stripped versions of themselves to handle any trailing spaces in the column names
        weather_df.columns = [col.strip() for col in weather_df.columns]
        
        # remove any rows with nans
        weather_df = weather_df.dropna(axis=0, how='any')
            
        # Convert numeric columns to float (except DATE column)
        for col in weather_df.columns:
            if col != "DATE":
                weather_df[col] = pd.to_numeric(weather_df[col], errors="coerce")
                    
        # have weather data.  Now get crop date data for this station.
        crop_stage_data = get_agrimet_station_crop_data(station)
        crop_data = crop_stage_data["crop_data"] if crop_stage_data and "crop_data" in crop_stage_data else None
        
        # have crop data, now get crop coefficients for all crops.
        globals.agrimet_logger.info(f"Fetching crop coefficients for station {station}")
        crop_coefficients = get_agrimet_crop_coefficients()
        '''     crop_coefficients is a dictionary with crop codes as keys and values that are dictionaries with keys:{
                    "curve_number": curve_number,
                    "crop_coefficients": crop_coefficients,
                    "crop_name": cropCodes.get(crop_abbreviation, "Unknown Crop"),
                    "comment": comment,
                }
                '''
        
        # crop_data is a list of dicts, each dict has keys: CropCode, Start Date, Full Cover Date, Termination Date, Daily Penman ET (in)-4, Daily Penman ET (in)-3, Daily Penman ET (in)-2, Daily Penman ET (in)-1, Daily Penman ET (in), Sum ET (in), 7 Day Use, 14 Day Use, Name

        crop_info = {}   # key=cropCode, value is array, one item per day of growing season; 
                         # each item is a dict with keys Date, ET, ETrs, ETos, ETa, Kc, CumGrowingDegreeDays, Precipitation, GrowthStage
        station = station.upper()
        
        crop_cggd = {}  # key=cropCode, value is array of cumulative growing degree days for each day of the growing season
        crop_days = {}  # key=cropCode, value is array of days since start of growing season for each day of the growing season
            
        # iterate through dates in the weather data DataFrame
        for index, row in weather_df.iterrows():
            date_str = row["DATE"]  # eg 01/01/2026
            date = pd.to_datetime(date_str, format="%m/%d/%Y")
            for record in crop_data[1:]:
                # for this cropCode get the start date, full cover date, and termination date. Then determine the growth stage indicators based on the current date.
                crop_code = record["CropCode"]
                if crop_code not in crop_coefficients:
                    continue
                
                if crop_code not in crop_cggd:
                    crop_cggd[crop_code] = 0
                cumGDD = crop_cggd[crop_code]
                       
                if crop_code not in crop_days:
                    crop_days[crop_code] = 0

                start_date = record["Start Date"]  # eg 01/01
                full_cover_date = record["Full Cover Date"]  # eg 01/01
                termination_date = record["Termination Date"] # eg 12/31
                

                # determine growth stage indicators based on the current date and the crop's start, full cover, and termination dates.
                if date < pd.to_datetime(start_date + f"/{date.year}", format="%m/%d/%Y"):
                    continue  # skip dates before the start date

                elif date < pd.to_datetime(full_cover_date + f"/{date.year}", format="%m/%d/%Y"):
                    growth_stage = "emergence to full cover"
                elif date < pd.to_datetime(termination_date + f"/{date.year}", format="%m/%d/%Y"):
                    growth_stage = "full cover to termination"
                else:
                    continue
                
                growing_season_length = (pd.to_datetime(termination_date + f"/{date.year}", format="%m/%d/%Y") - pd.to_datetime(start_date + f"/{date.year}", format="%m/%d/%Y")).days
                
                kcLeftIndex = 20*crop_days[crop_code]/growing_season_length  # get index into KC array for this day of the growing season
                kcRightIndex = kcLeftIndex + 1
                if kcLeftIndex > 19:
                    kcLeftIndex = 19
                    kcRightIndex = 20
                    
                kcLeft = crop_coefficients.get(crop_code, {}).get("crop_coefficients", [None] * 20)[int(kcLeftIndex)]
                kcRight = crop_coefficients.get(crop_code, {}).get("crop_coefficients", [None] * 20)[int(kcRightIndex)]
                # interpolate kc for this day of the growing season based on the two surrounding kc values
                # and the position of this day between them
                if kcLeft is not None and kcRight is not None:
                    fraction = (crop_days[crop_code] % (growing_season_length/20)) / (growing_season_length/20)
                    kc = kcLeft + (kcRight - kcLeft) * fraction
                else:
                    kc = 0  # if we don't have kc values, set kc to None

            
                # calculate cumulative growing degree days for this crop up to this date, using the daily min and max temperatures from the weather data and a base temperature of 50F
                t_min = row[f"{station} MN"]
                t_max = row[f"{station} MX"]
                t_base = 50.0
                gdd = get_gdd(t_min, t_max, t_upper=86.0, t_base=t_base)
                cumGDD += gdd
                crop_cggd[crop_code] = cumGDD
                crop_days[crop_code] += 1
                try:
                    if pd.isna(row[f"{station} ET"]):
                        continue  # skip this date if we don't have ET data for it
                    if pd.isna(row[f"{station} ETRS"]):
                        continue  # skip this date if we don't have precipitation data for it
                    if pd.isna(row[f"{station} ETOS"]):
                        continue  # skip this date if we don't have precipitation data for it
                    #if pd.isna(row[f"{station} ETa"]):
                    #    continue  # skip this date if we don't have precipitation data for it
                    #if pd.isna(kc):
                    #    continue  # skip this date if we don't have a kc value for it
                    #if pd.isna(gdd):
                    #    continue  # skip this date if we don't have valid GDD data for it
                    #if pd.isna(cumGDD):
                    #    continue  # skip this date if we don't have valid cumulative GDD data for it
                
                    crop_info.setdefault(crop_code, []).append({
                        "Date": date_str,
                        "ET": row[f"{station} ET"],
                        "ETrs": row[f"{station} ETRS"],
                        "ETos": row[f"{station} ETOS"],
                        "ETa": row[f"{station} ET"]*kc,  # assuming ETa is the same as ET for this example
                        "Kc": kc,
                        "CumGrowingDegreeDays": cumGDD,
                        "GrowthStage": growth_stage,
                        "Precipitation": row[f"{station} PP"]
                    })
                    
                except KeyError as e:
                    globals.agrimet_logger.error(f"Missing expected column in weather data: {str(e)}")
                    continue
            
        # all done, return the crop_info dict which has all the data for each crop for each day of the growing season.
        crop_names = {code: cropCodes.get(code, "Unknown Crop") for code in crop_info.keys()}
        return {"crop_names": crop_names, "crop_codes": list(crop_info.keys()), "data": crop_info}
        
    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching crop data for station {station}: {str(e)}")
        return {"success": False, "error": str(e)}



### NEEDS WORK
def get_crop_dates(station):
    """
    Retrieves the planting_date, full_cover, and termination_date for the given crop and station.
    
    Args:
        station (str): The station ID (e.g., 'abei', 'bfgi')
        
    Returns:
        dict: Dictionary containing crop codes and crop dates information
        
    Example:
        >>> crop_dates = get_crop_dates('abei')
        >>> print(crop_dates['crop_dates'])
    """
    try:
        crop_data = get_agrimet_station_crop_data(station)
        if crop_data is None:
            return None
        crop_dates = crop_data.get("crop_dates", [])
        

        url = f"https://www.usbr.gov/pn/agrimet/chart/{station}ch.txt"
        df = pd.read_csv(url,skiprows=1)

        # fix the bug in agrimet's data
        sevenDay= df.iloc[:,10].values
        # for each value in the 7 Day Use column, split it into two strings of length 3.
        # Store the first 3 characters back in the 7 Day Use column and the next 3 characters in the 14 Day Use column.
        for i, value in enumerate(sevenDay):    
            if isinstance(value, str) and len(value) >= 6:
                df.iloc[i,10] = float(value[:3])
                df.iloc[i,11] = float(value[3:6])
            else:
                df.iloc[i,10] = 0.0
                df.iloc[i,11] = 0.0 

        # Crop,Start Date,Full Cover Date,Terminate Date,4,3,2,1,Daily Forecast,Sum ET,7 Day Use,14 Day Use
        column_labels = [
                "CropCode",
                "Start Date",
                "Full Cover Date",
                "Termination Date",
                "Daily Penman ET (in)-4",
                "Daily Penman ET (in)-3",
                "Daily Penman ET (in)-2",
                "Daily Penman ET (in)-1",
                "Daily Penman ET (in)",
                "Sum ET (in)",
                "7 Day Use",
                "14 Day Use",
            ]
        df.columns = column_labels
        
        cropNames = list( df["CropCode"].iloc[1:].values)
        #ETr,01/01,01/01,12/31,0.13,0.09,0.09,0.05,0.09,6.7,0.71.4
        etrefs = df.iloc[0,4:]
        
        df["Name"] = df["CropCode"]
        
        json_output = df.to_json(orient="records")
        #json_output = json.dumps(json.loads(json_output))  # Convert JSON string to Python list of dicts
        json_output = json.loads(json_output)  # Convert JSON string to Python list of dicts
   
   
   
   
   
   
   
   
   
        #crop_codes = [row[0] for row in _data]
        #crop_dates = [{'crop_code': row[0], 'planting_date': row[1], 'full_cover_date': row[7], 'termination_date': row[8]} for row in _data]
        #return { 'crop_codes': crop_codes, 'crop_dates': crop_dates }
        return None
    
    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching crop dates for station {station}: {str(e)}")
        return None



''' ot currently used

def get_crop_water_use_chart_data(station_id, start_date, end_date):
    weather_codes = [
        {"code": "ET", "label": "Evapotranspiration Kimberly-Penman (in)"},
        {"code": "ETRS", "label": "Evapotranspiration ASCE-EWRI Alfalfa (in)"},
        {"code": "ETOS", "label": "Evapotranspiration ASCE-EWRI Grass (in)"},
        {"code": "MN", "label": "Minimum Daily Air Temperature (F)"},
        {"code": "MX", "label": "Maximum Daily Air Temperature (F)"},
        {"code": "MM", "label": "Mean Daily Air Temperature (F)"},
        {"code": "PP", "label": "Daily (24 Hour) Precipitation (in)"},
        {"code": "PU", "label": "Accumulated Water Year Precipitation (in)"},
        {"code": "SR", "label": "Daily Solar Radiation (Langleys)"},
        {"code": "TA", "label": "Mean Daily Humidity (%)"},
        {"code": "TG", "label": "Growing Degree Days (base 50F)"},
        {"code": "YM", "label": "Mean Daily Dewpoint Temperature (F)"},
        {"code": "UA", "label": "Daily Average Wind Speed (mph)"},
        {"code": "UD", "label": "Daily Average Wind Direction (deg az)"},
        {"code": "WG", "label": "Daily Peak Wind Gust (mph)"},
        {"code": "WR", "label": "Daily Wind Run (miles)"},
    ]

    station_weather_data = None
    crop_ET_data = None
    station_crop_data = None
    hist_et_data = None
    forecast_data = None

    #### first, get the weather station data for the station and date range provided
    try:
        # create a date range for the past five days
        start_date = (
            datetime.strptime(start_date, "%Y-%m-%d")
            if isinstance(start_date, str)
            else start_date
        )
        # IMPORTANT: Since the date field is stored as a text string in the database,
        # we need to convert the date to a string in the format 'YYYY-MM-DD' for the query to work correctly.
        start_date = str(start_date)
        #start_date = '2025-03-25 00:00:00'

        end_date = (
            datetime.strptime(end_date, "%Y-%m-%d")
            if isinstance(end_date, str)
            else end_date
        )
        end_date = str(end_date)
        #end_date = '2025-03-30 00:00:00'

        try:
            # get the last five days of station data from the agrimet database
            globals.agrimet_logger.info(f"get_crop_water_use_chart_data: Connecting to Agrimet database")

            conn = get_agrimet_db_connection()
            if conn is None:
                return jsonify({"success": False, "error": "Database connection error"}), 500

            cursor = conn.cursor()
            globals.agrimet_logger.info(f"get_crop_water_use_chart_data: Executing query to fetch Agrimet station data for station {station_id} from {start_date} to {end_date}")

            query = "SELECT * FROM daily_station_data WHERE station = %s AND date BETWEEN %s AND %s ORDER BY date ASC"
            globals.agrimet_logger.info(f"get_crop_water_use_chart_data: Executing query: {query} with params: {(station_id, start_date, end_date)}")
            cursor.execute(query, (station_id, start_date, end_date))
            # cursor.execute("""
            #     SELECT * FROM daily_station_data 
            #     WHERE date BETWEEN %s AND %s
            #     ORDER BY date ASC""",
            #     (start_date, end_date))
            
            globals.agrimet_logger.info(f"get_crop_water_use_chart_data: Query executed successfully. Reading results.")

            station_weather_data = cursor.fetchall()

            globals.agrimet_logger.info(f"get_crop_water_use_chart_data: Retrieved {len(station_weather_data)} rows of weather data for station {station_id}")
            globals.agrimet_logger.debug(f"get_crop_water_use_chart_data: Weather data: {station_weather_data}")
            # station_weather_data is a list of tuples, each representing a row of data (one day)

            # next, get the crop-specific CWU data by applying the crop coefficients
        # except psycopg2.Error as e:
        #     return jsonify({"success": False, "error": str(e)}), 500
        except psycopg2.Error as e:
            error_msg = f"PostgreSQL error: {str(e)}"
            globals.agrimet_logger.error(error_msg)
            return False, error_msg, None
        
        finally:
            if cursor:
                cursor.close()
            if conn:
                conn.close()

    except requests.RequestException as e:
        return jsonify({"success": False, "error": str(e)}), 500

    #### Next, get crops-specific ET data
    try:
        if station_weather_data is not None:
            # make an instance of the CropCoefficients class
            crop_codes = cropCodes.keys()
            ccs = CropCoefficients()
            et_results = ccs.compute_crop_ets(station_weather_data, crop_codes)
            if et_results:
                crop_ET_data = et_results
            else:
                globals.agrimet_logger.error(f"No crop ET data generated for station {station_id}, dates: {start_date} to {end_date}")
                return jsonify({"success": False, "error": "No crop ET data found"}), 404

        # calculate the crop ET data using the crop coefficients based on the following:

    except Exception as e:
        globals.agrimet_logger.error(f"Unexpected error: {str(e)}")
        return jsonify({"success": False, "error": "Unexpected error occurred"}), 500

    ### station data and corresponding et data generated, create data obj: dictionary {column_name: daily values array for period}
    try:
        hist_et_data = load_station_historical_summary(station_id)
        if hist_et_data is None:
            globals.agrimet_logger.error(f"No historical ET data found for station {station_id}")
            return jsonify({"success": False, "error": "No historical ET data found"}), 404

        # reduce to dates between start_date and end_date
        _start_date = start_date.strftime("%m/%d")
        _end_date = end_date.strftime("%m/%d")
        hist_et_data = hist_et_data.loc[_start_date:_end_date,:]        

    except Exception as e:
        return jsonify({"success": False, "error": f"Error loading historical ET data - {str(e)}"}), 500

    combined_data = {}
    if station_weather_data:
        columns = ["Station", "Date"] + [code["label"] for code in weather_codes]
        for i in range(0, len(columns)):
            combined_data[columns[i]] = []
            for row in station_weather_data:
                combined_data[columns[i]].append(row[i])
        # Now, combined_data contains all the weather data for the station in a structured format

    if crop_ET_data:
        # Add crop ET data to combined_data
        for day in crop_ET_data:
            for crop_code in day[
                "crop_results"
            ].keys():  # iterate through each crop code in the day's results
                etc_col = f"ETc ({crop_code})"

                if etc_col not in combined_data:
                    combined_data[etc_col] = []

                # Append the ETc value for the crop on that date
                combined_data[etc_col].append(day["crop_results"][crop_code]["ETc"])
                
    if hist_et_data is not None:
        # Add historical ET data to combined_data
        for crop_code in hist_et_data.columns:
            if crop_code not in combined_data:
                combined_data[crop_code + " (historical)"] = []
            # Append the historical ET value for the crop on that date
            for date in hist_et_data.index:
                combined_data[crop_code + " (historical)"].append(hist_et_data.loc[date, crop_code])

    station_crop_data = get_agrimet_station_crop_data(station_id)
    
    # Next,get the NWS forecast for the station's latitude and longitude.  Get the latitude and longitude
    # from a json file 'usbr_map.json' using the feature.geometry.coordinates property
    # open json file
    try:
        with open(
            "/Websites/AgWaterAPI/agrimet/usbr_map.json", "r", encoding="utf-8"
        ) as f:
            usbr_map = json.load(f)
        # Find the station in the usbr_map
        station_data = next((
            item for item in usbr_map["features"]
            if item["properties"]["siteid"] == station_id
        ), None)
        if station_data:
            # Extract latitude and longitude from the station data
            latitude = station_data["geometry"]["coordinates"][1]
            longitude = station_data["geometry"]["coordinates"][0]
            forecast = get_nws_forecast(latitude, longitude)

        if not forecast["success"]:
            return jsonify({"success": False, "error": forecast["error"]}), 500 

    except FileNotFoundError as e:
        return jsonify({"success": False, "error": "usbr_map.json not found"}), 500   
            
    return {
        "success": True, 
        "data": combined_data, 
        "crop_codes": cropCodes, 
        "station_crop_data": station_crop_data['crops'],
        "nws_forecast": forecast["forecast"]["properties"],  # NWS forecast periods
    }
'''


def get_nws_forecast(latitude, longitude, includeET=False):
    """
    Get National Weather Service forecast for a given latitude/longitude coordinate.

    Args:
        latitude (float): Latitude coordinate
        longitude (float): Longitude coordinate
        includeET (bool): Whether to include evapotranspiration data

    Returns:
        dict: Dictionary containing forecast data or error information

    Example:
        >>> forecast = get_nws_forecast(45.5152, -122.6784)  # Portland, OR
        >>> print(forecast['properties']['periods'][0]['detailedForecast'])
    """
    try:
        # Step 1: Get grid information from coordinates
        points_url = f"https://api.weather.gov/points/{latitude},{longitude}"

        headers = {
            "User-Agent": "(AgWaterAPI, contact@agwater.org)"  # NWS requires a User-Agent
        }

        points_response = requests.get(points_url, headers=headers, timeout=10)
        points_response.raise_for_status()
        points_data = points_response.json()

        # Extract grid information
        grid_office = points_data["properties"]["gridId"]
        grid_x = points_data["properties"]["gridX"]
        grid_y = points_data["properties"]["gridY"]

        # Step 2: Get forecast data using grid information
        forecast_url = f"https://api.weather.gov/gridpoints/{grid_office}/{grid_x},{grid_y}/forecast"

        forecast_response = requests.get(forecast_url, headers=headers, timeout=10)
        forecast_response.raise_for_status()
        forecast_data = forecast_response.json()
        
        if includeET:
            #et = pyet
            pass
        

        return {
            "success": True,
            "location": {
                "latitude": latitude,
                "longitude": longitude,
                "grid_office": grid_office,
                "grid_x": grid_x,
                "grid_y": grid_y,
            },
            "forecast": forecast_data
        }

    except requests.RequestException as e:
        globals.agrimet_logger.error(f"HTTP error fetching NWS forecast: {str(e)}")
        return {"success": False, "error": f"HTTP error: {str(e)}"}
    except KeyError as e:
        globals.agrimet_logger.error(f"Missing expected data in NWS response: {str(e)}")
        return {"success": False, "error": f"Invalid response format: {str(e)}"}
    except Exception as e:
        globals.agrimet_logger.error(f"Unexpected error fetching NWS forecast: {str(e)}")
        return {"success": False, "error": f"Unexpected error: {str(e)}"}

def load_station_historical_summary(station_code, summaries_dir="./agrimet/HistETSummaries"):
    """
    Load a station summary file into a pandas DataFrame.
    
    Args:
        station_code (str): Station code (e.g., 'abei')
        summaries_dir (str): Directory containing summary files
    
    Returns:
        pd.DataFrame: Summary data with DATE as index
    """
    summary_file = Path(summaries_dir) / f"{station_code}_summary.csv"
    
    if not summary_file.exists():
        print(f"Summary file not found: {summary_file}")
        return None
    
    # Read the data starting from header
    df = pd.read_csv(summary_file, skiprows=5)
    
    df.set_index('DATE', inplace=True)
    
    # Convert to numeric
    for col in df.columns[1:]:  # Skip the first column (DATE)
        df[col] = pd.to_numeric(df[col])
        
    df = df.fillna(0)
    return df
