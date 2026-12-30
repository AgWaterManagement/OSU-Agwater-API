from flask import Blueprint, current_app, request
import json
import sys
import datetime
from datetime import datetime, timedelta
import math
import pandas as pd
import hashlib
import globals
import uuid
import math
from typing import Tuple, Dict, Any
import config

# add D:\pyfao56-main\src\pyfao56 to python path
sys.path.insert(0, "../fms/pyFAO56/pyfao56-main/src/pyfao56")



import pyfao56 as fao56
from pyfao56.tools import Forecast, Visualization
from pyfao56 import Weather, SoilProfile, Update

from services.agrimet_service import get_agrimet_station_daily_weather_data

from aquacrop import AquaCropModel, Soil, Crop, InitialWaterContent
from aquacrop.utils import prepare_weather, get_filepath
#AQUACROP_SOURCE_FOLDER = "D:\\aquacrop-master\\aquacrop"
#sys.path.append(AQUACROP_SOURCE_FOLDER)
from aquacrop.entities.crops.crop_params import crop_params
import psycopg2
from psycopg2.extras import RealDictCursor

INCHES_PER_FOOT = 12
SOURCE_EXISTING = -1
SOURCE_AGRIMET = 1

       
####################################################################
# pyFAO56 SUPPORT CLASSES
####################################################################

class AgrimetWeather(Weather):
    """A class for obtaining weather data for Maricopa, Arizona

    Obtains and prepares weather data from the Arizona Meteorological
    Network (AZMET) station in Maricopa, Arizona. If necessary, obtains
    a 7-day weather forecast for Maricopa from the National Digital
    Forecast Database (NDFD) using the Forecast class in forecast.py.
    Computes ASCE Standardized Reference Evapotranspiration for the
    resulting data set. Checks for missing weather data. The class
    inherits from the pyfao56 Weather class.

    Attributes
    ----------
    rfcrp : str
        Type of reference crop  - Short ('S') or Tall ('T')
    z : float
        Weather station elevation (z) (m)
    lat : float
        Weather station latitude (decimal degrees)
    wndht : float
        Weather station wind speed measurement height (m)
    cnames : list
        Column names for wdata
    wdata : DataFrame
        Weather data as float
        index - Year and day of year as string ('yyyy-ddd')
        columns - ['Srad','Tmax','Tmin','Tdew','RHmax','RHmin',
                   'Wndsp','Rain','ETref','MorP']
            Srad  - Incoming solar radiation (MJ/m2)
            Tmax  - Daily maximum air temperature (deg C)
            Tmin  - Daily minimum air temperature (deg C)
            Vapr  - Daily average vapor pressure (kPa)
            Tdew  - Daily average dew point temperature (deg C)
            RHmax - Daily maximum relative humidity (%)
            RHmin - Daily minimum relative humidity (%)
            Wndsp - Daily average wind speed (m/s)
            Rain  - Daily precipitation (mm)
            ETref - Daily reference ET (mm)
            MorP  - Measured ('M') or Predicted ('P') data

    Methods
    -------
    customload(start,end,usefc=True)
        Overridden method from the pyfao56 Weather class to provide
        customization for loading weather data from the Maricopa AZMET
        station and weather forecasts from the National Digital Forecast
        Database (NDFD).
    """

    def customload(self,rfcrp='S',usefc=True, input_data=None):
        """Prepare the wdata DataFrame with required weather data.

        Parameters
        ----------
        start : str
            Simulation start year and doy ('mm-dd-yyyy')
        end   : str
            Simulation end year and doy ('mm-dd-yyyy')
        rfcrp : str, optional
            Define the reference crop (default='S')
        usefc : bool, optional
            Use the 7-day NDFD weather forecast or not (default=True)
        """

        #Define Agrimet weather station parameters
        self.rfcrp = input_data.get('rfcrp', 'S')   #Set the reference crop
        self.z     = input_data.get('z', 361.000) #Weather station elevation (z) (m)
        self.lat   = input_data.get('lat', 33.0690) #Weather station latitude (deg)
        self.wndht = input_data.get('wndht', 3.00000) #Wind speed measurement height (m)

        #Retrieve Agrimet weather history for specified station
        #print('Retrieving Agrimet weather history for specified station...')
        station = input_data.get('station', 'CRVO')
        
        # get weatehr data for that station location
        # note that the date format is mm-dd-yyyy
        # convert start_date and end_date to mm-dd-yyyy format if they are in yyyy-mm-dd format
        start_date = input_data.get('start_date')
        if start_date:
            start_date = datetime.strptime(start_date, '%Y-%m-%d').strftime('%m-%d-%Y')

        end_date = input_data.get('end_date')
        if end_date:
            end_date = datetime.strptime(end_date, '%Y-%m-%d').strftime('%m-%d-%Y')

        globals.fms_logger.info(f"FMS - Retrieving Agrimet weather history for station {station} from {start_date} to {end_date}")
        
        results = get_agrimet_station_daily_weather_data(station=station, start_date=start_date, end_date=end_date, include_crop_data=False)
        globals.fms_logger.info(f"Retrieved Agrimet weather history for station {station} from {input_data.get('start_date')} to {input_data.get('end_date')}: {results}")
        
        weather_data = results["weather_data"]
        
        Year_DOY=[]
        Srad=[]
        Tmax=[]
        Tmin=[]
        Vapr=[]
        Tdew=[]
        RHmax=[]
        RHmin=[]
        Wndsp=[]
        Rain=[]
        ETref=[]
        MorP=[]
    
        # agrimet: https://www.usbr.gov/pn/agrimet/webarcread.html
        # pyFAO56: https://github.com/kthorp/pyfao56/blob/main/src/pyfao56/custom/azmet_maricopa.py
        
        globals.fms_logger.info(f"Processing weather data for station {station} with {len(weather_data)} records.")

        for record in weather_data:
            date_str = record.get('DATE')
            date_obj = datetime.strptime(date_str, '%m/%d/%Y')
            year = date_obj.year
            doy = date_obj.timetuple().tm_yday
            record['Year_DOY'] = f'{year:04d}-{doy:03d}'
            Year_DOY.append(record.get('Year_DOY'))
            
            Srad.append(record.get('SR') * 0.04184)  # langleys to MJ/m2: 1 langley = 0.04184 MJ/m2
            Tmax.append((record.get('MX') - 32) * 5/9)      # F to C: (F - 32) * 5/9
            Tmin.append((record.get('MN') - 32) * 5/9)      # F to C: (F - 32) * 5/9

            TMean = (record.get('MX') + record.get('MN')) / 2
            Vapr_value = 0.61078 * math.exp((17.27 * TMean) / (TMean + 237.3))  # Teten's equation for saturation vapor pressure
            Vapr.append(Vapr_value)  # kPa

            Tdew.append((record.get('YM') - 32) * 5/9)  # F to C: (F - 32) * 5/9
            RHmax.append(record.get('TA')*1.1)   # percent relative humidity
            RHmin.append(record.get('TA')*0.9)   # percent relative humidity
            Wndsp.append(record.get('UA') * 0.44704)  # mph to m/s: 1 mph = 0.44704 m/s
            Rain.append(record.get('PP') * 25.4)  # inches to mm: 1 inch = 25.4 mm
            ETref.append(record.get('ETOS') * 25.4)  # inches to mm: 1 inch = 25.4 mm
            MorP.append('M')  # Measured data

        #If needed and wanted, update wdata with 7-day NDFD forecast
        #if usefc:    # needfuture and usefc:
        #    fc = Forecast( 33.069, -111.972, wndht=self.wndht)
        #    fc.getforecast()
        #    for i in list(range(-1,10)):
        #        day = today + datetime.timedelta(days=i)
        #        key = day.strftime('%Y-%j')
        #        for item in ['Tmax','Tmin','Tdew','Wndsp']:
        #            val = fc.forecast.loc[key,item]
        #            if not math.isnan(val):
        #                self.wdata.loc[key,item] = val
        
        globals.fms_logger.info("Weather data loaded.")

        self.wdata = pd.DataFrame({
            'Year_DOY': Year_DOY,
            'Srad': Srad,
            'Tmax': Tmax,
            'Tmin': Tmin,
            'Vapr': Vapr,
            'Tdew': Tdew,
            'RHmax': RHmax,
            'RHmin': RHmin,
            'Wndsp': Wndsp,
            'Rain': Rain,
            'ETref': ETref,
            'MorP': MorP
        })
        
        globals.fms_logger.info("Checking weather data")
        self.wdata.drop_duplicates(subset='Year_DOY',keep='first',inplace=True)
        self.wdata.set_index('Year_DOY',inplace=True)
        self.wdata.index.name = None
        indx = len(self.wdata.columns)-1
        self.wdata.insert(indx,'ETref_calc',float('NaN'))


        #Compute ASCE Standardized Reference ET
        for index, row in self.wdata.iterrows():
            etref = self.compute_etref(index)
            self.wdata.loc[index,'ETref_calc'] = etref
        globals.fms_logger.info("Computing ASCE Standardized Reference ET")

        #Check for NaN
        #globals.fms_logger.info("Checking for NaN values")
        #lessvapr = self.wdata    # .drop('Vapr', axis=1)
        #nanrows = lessvapr.isna().any(1).to_numpy().nonzero()[0]
        #if len(nanrows) > 0:
        #    print('There were problems with the following records:')
        #    for item in nanrows:
        #        print(self.wdata.iloc[item])
        #else:
        #    print('The weather data was loaded with no issue.')

            
class AgWaterSoilProfile(SoilProfile):
    """A class for loading soil profile data from four ordered lists.

    Inherits attributes and methods from pyfao56 SoilProfile. Overrides
    the SoilProfile customload function to allow soil profile data to be
    loaded from four ordered lists.

    Attributes
    ----------
    cnames : list
        Column names for sdata
    sdata : DataFrame
        Soil profile data as float
        index = Bottom depth of the layer as integer (cm)
        columns = ['thetaFC', 'thetaWP', 'theta0']
            thetaFC - Volumetric Soil Water Content, Field Capacity
                      (cm3/cm3)
            thetaWP - Volumetric Soil Water Content, Wilting Point
                      (cm3/cm3)
            theta0  - Volumetric Soil Water Content, Initial
                      (cm3/cm3)

    Methods
    -------
    customload()
        Overridden method from the pyfao56 SoilProfile class to provide
        customization for loading SoilProfile data from four lists.
    """

    def customload(self, soil_layers):
        """Loads soil profile information from four ordered lists.

        Parameters
        ----------
        soil_layers : list
            A list of dictionaries containing soil layer information.
            Each dictionary should have keys 'depth', 'thetaFC', 'thetaWP', and 'theta0'.

        ***Note on parameters: all lists should be created such that
        data is ordered from the top (shallow part) of the soil profile
        to the bottom (deep part) of the soil profile. For example, the
        FieldCapacity of the third layer down should be the third entry
        in the fc list.
        """
        #  field.properties.layers = [{ depth: 215, thetaFC: 0.24, thetaWP: 0.12, theta0: 0.26, soilType: "loam" }];  // get from soilProps

        # Example soil layer data
        # [{'porosity': 0.4, 'frac_clay': 0.2, 'frac_sand': 0.4, 'frac_silt': 0.4, 'soil_type': 'loam', 'layer_index': 0, 'depth': 100, 'wilting_point': 0.15, 'field_capacity': 0.3}]

        '''
   bottom_depths : list
            A list of the bottom depths (cm, int) of assumed soil
            layers. Order the list from the shallowest layer to the
            deepest layer.
        fc : list
            A list of field capacities (cm3/cm3) of assumed soil
            layers. Order the list from the shallowest layer to the
            deepest layer.
        wp : list
            A list of wilting points (cm3/cm3) of assumed soil layers.
            Order the list from the shallowest layer to the deepest
            layer.
        ini : list
            A list of initial volumetric soil water content (cm3/cm3)
            measurements of assumed soil layers. Order the list from the
            shallowest layer to the deepest layer.

        ***Note on parameters: all lists should be created such that
        data is ordered from the top (shallow part) of the soil profile
        to the bottom (deep part) of the soil profile. For example, the
        FieldCapacity of the third layer down should be the third entry
        in the fc list.
        '''
        bottom_depths = []
        fc = []
        wp = []
        ini = []
        cumulative_depth = 0
        for layer in soil_layers:
            if 'depth' not in layer or 'field_capacity' not in layer or 'wilting_point' not in layer:
                raise ValueError("Each soil layer dictionary must contain 'depth', 'field_capacity', 'wilting_point' keys.") 
            else:
                if 'initial_water_content' not in layer:
                    ini.append(layer['field_capacity']/0.75)  # Use field capacity if initial water content is not provided
                else:
                    ini.append(layer['initial_water_content'])
                    
                cumulative_depth += int(layer['depth'])
                bottom_depths.append(cumulative_depth)        #
                fc.append(layer['field_capacity'] * 2.54)  # convert in/ft to cm/cm
                wp.append(layer['wilting_point'] * 2.54)  # convert in/ft to cm/cm
        

        soil_data_dict = {'thetaFC': fc, 'thetaWP': wp, 'theta0': ini}
        self.sdata = pd.DataFrame.from_dict(soil_data_dict, dtype='float64')
        self.sdata.index = bottom_depths
        #self.sdata.index.astype('int32', copy=False)
        

class AgWaterUpdate(Update):
    """A class for loading crop coefficient updates from a list of dictionaries.
    """
    def customload(self, update_data):
        """Loads crop coefficient updates from a list of dictionaries.

        Parameters
        ----------
        update_data : list
            A list of dictionaries containing crop coefficient update information.
            Each dictionary should have keys 'year', 'doy', 'Kcb', 'h', and 'fc'.
        """
        self.udata = pd.DataFrame( update_data)
        self.udata.index = self.udata['year'].astype(str) + '-' + self.udata['doy'].astype(str)
        #self.udata.index.astype('int32', copy=False)       



       
####################################################################
# DATABASE FUNCTIONS
####################################################################


def get_db_connection(db_name):
    """
    Get a connection to the PostgreSQL database.
    """
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': db_name,
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }
    try:
        conn = psycopg2.connect(**db_config)
        return conn
    except psycopg2.Error as e:
        current_app.logger.error(f"Database connection error: {str(e)}")
        return None

def fms_upsert_data(conn, table, data, where):
    """
    Upsert (insert or update) data into a PostgreSQL table.
    
    Args:
        conn: Active PostgreSQL connection object
        table (str): Name of the table to upsert into
        data (dict): Dictionary of column names and values to insert/update
        where (dict): Dictionary of column names and values for the WHERE clause
                     Used to determine if record exists for update
    
    Returns:
        tuple: (success: bool, message: str, operation: str)
        operation is either 'INSERT' or 'UPDATE'
    
    Example:
        >>> conn = get_fms_db_connection()
        >>> success, message, operation = fms_upsert_data(
        ...     conn=conn,
        ...     table="field_conditions",
        ...     data={
        ...         "field_id": 1,
        ...         "date": "2025-01-15",
        ...         "t_min_c": 10.5,
        ...         "t_max_c": 25.3,
        ...         "soil_moisture": 45.2
        ...     },
        ...     where={"field_id": 1, "date": "2025-01-15"}
        ... )
    """
    try:
        cursor = conn.cursor()
        
        # Validate table name (security check)
        if not table.replace('_', '').replace('-', '').isalnum():
            return False, "Invalid table name - only alphanumeric characters, underscores, and hyphens allowed", None
        
        # Build WHERE clause for checking existence
        where_conditions = []
        where_values = []
        for key, value in where.items():
            where_conditions.append(f'"{key}" = %s')
            where_values.append(value)
        
        where_clause = " AND ".join(where_conditions)
        
        # Check if record exists
        check_query = f'SELECT COUNT(*) FROM "{table}" WHERE {where_clause}'
        cursor.execute(check_query, where_values)
        exists = cursor.fetchone()[0] > 0
        
        if exists:
            # UPDATE existing record
            update_fields = []
            update_values = []
            
            for key, value in data.items():
                update_fields.append(f'"{key}" = %s')
                update_values.append(value)
            
            # Combine update values with where values
            all_values = update_values + where_values
            
            update_query = f'UPDATE "{table}" SET {", ".join(update_fields)} WHERE {where_clause}'
            cursor.execute(update_query, all_values)
            
            operation = "UPDATE"
            message = f"Successfully updated record in {table}"
            
        else:
            # INSERT new record
            # Combine data and where dictionaries for insert (where conditions should be part of the insert)
            insert_data = {**data, **where}
            
            columns = list(insert_data.keys())
            values = list(insert_data.values())
            
            column_names = ', '.join([f'"{col}"' for col in columns])
            placeholders = ', '.join(['%s'] * len(values))
            
            insert_query = f'INSERT INTO "{table}" ({column_names}) VALUES ({placeholders})'
            cursor.execute(insert_query, values)
            
            operation = "INSERT"
            message = f"Successfully inserted new record into {table}"
        
        # Note: We don't commit here - let the calling function handle transaction management
        return True, message, operation
        
    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error during upsert operation: {str(e)}"
        return False, error_msg, None
        
    except Exception as e:
        error_msg = f"Error during upsert operation: {str(e)}"
        return False, error_msg, None
    
    finally:
        if cursor:
            cursor.close()

def fms_upsert_data_with_conflict(conn, table, data, conflict_columns):
    """
    Alternative upsert method using PostgreSQL's ON CONFLICT clause for better performance.
    
    Args:
        conn: Active PostgreSQL connection object
        table (str): Name of the table to upsert into
        data (dict): Dictionary of column names and values to insert/update
        conflict_columns (list): List of column names that define uniqueness constraint
    
    Returns:
        tuple: (success: bool, message: str, operation: str)
    
    Example:
        >>> success, message, operation = fms_upsert_data_with_conflict(
        ...     conn=conn,
        ...     table="field_conditions",
        ...     data={
        ...         "field_id": 1,
        ...         "date": "2025-01-15",
        ...         "t_min_c": 10.5,
        ...         "t_max_c": 25.3
        ...     },
        ...     conflict_columns=["field_id", "date"]
        ... )
    """
    try:
        cursor = conn.cursor()
        
        # Validate table name
        if not table.replace('_', '').replace('-', '').isalnum():
            return False, "Invalid table name", None
        
        # Prepare column names and values
        columns = list(data.keys())
        values = list(data.values())
        
        column_names = ', '.join([f'"{col}"' for col in columns])
        placeholders = ', '.join(['%s'] * len(values))
        
        # Prepare conflict columns
        conflict_cols = ', '.join([f'"{col}"' for col in conflict_columns])
        
        # Prepare update set clause (exclude conflict columns from update)
        update_columns = [col for col in columns if col not in conflict_columns]
        update_set = ', '.join([f'"{col}" = EXCLUDED."{col}"' for col in update_columns])
        
        if update_set:
            # Build the upsert query with ON CONFLICT
            upsert_query = f'''
                INSERT INTO "{table}" ({column_names}) 
                VALUES ({placeholders})
                ON CONFLICT ({conflict_cols}) 
                DO UPDATE SET {update_set}
            '''
        else:
            # If no columns to update, just do nothing on conflict
            upsert_query = f'''
                INSERT INTO "{table}" ({column_names}) 
                VALUES ({placeholders})
                ON CONFLICT ({conflict_cols}) 
                DO NOTHING
            '''
        
        cursor.execute(upsert_query, values)
        
        # Check if a row was affected to determine operation type
        if cursor.rowcount > 0:
            operation = "INSERT" if update_set else "INSERT (no change)"
            message = f"Successfully upserted record into {table}"
        else:
            operation = "UPDATE"
            message = f"Record already exists in {table}, no changes made"
        
        return True, message, operation
        
    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error during upsert operation: {str(e)}"
        return False, error_msg, None
        
    except Exception as e:
        error_msg = f"Error during upsert operation: {str(e)}"
        return False, error_msg, None
    
    finally:
        if cursor:
            cursor.close()
          
def FtoC(f):
    """Convert Fahrenheit to Celsius."""
    return (f - 32) * 5.0 / 9.0

def fms_get_vapor_pressure_kpa(temperature_c, dew_point_c):
    """
    Calculate the vapor pressure in kPa given temperature and
    dew point in Celsius.
    Uses the formula: e = 6.11 * 10^(7.5 * T / (237.3 + T))
    """
    if temperature_c is None or dew_point_c is None:
        return None
    # Calculate saturation vapor pressure at dew point (hectoPascals)
    e = 6.11 * (10 ** ((7.5 * temperature_c) / (237.3 + temperature_c)))
    e_s = 6.11 * (10 ** ((7.5 * dew_point_c) / (237.3 + dew_point_c)))
    return e*0.1, e_s*0.1  # Convert hPa to kPa




#################################################
# SOIL PROPERTIES TABLE AND ACCESS FUNCTIONS
#################################################

INCHES_PER_FT_TO_CM3_PER_CM3 = 0.0833333

#soilTable = [
#    {'name': 'coarse_sand', 'label': 'Coarse Sand', 'field_capacity': 1.2, 'wilting_point': 0.6, 'awc': 0.7},
#    {'name': 'fine_sand', 'label': 'Fine Sand', 'field_capacity': 1.5, 'wilting_point': 0.7, 'awc': 0.8},
#    {'name': 'loamy_sand', 'label': 'Loamy Sand', 'field_capacity': 2.2, 'wilting_point': 1.2, 'awc': 1.0},
#    {'name': 'sandy_loam', 'label': 'Sandy Loam', 'field_capacity': 2.7, 'wilting_point': 1.3, 'awc': 1.4},
#    {'name': 'fine_sandy_loam', 'label': 'Fine Sandy Loam', 'field_capacity': 3.4, 'wilting_point': 1.6, 'awc': 1.8},
#    {'name': 'sandy_clay_loam', 'label': 'Sandy Clay Loam', 'field_capacity': 4.0, 'wilting_point': 2.0, 'awc': 2.0},
#    {'name': 'loam', 'label': 'Loam', 'field_capacity': 4.0, 'wilting_point': 1.8, 'awc': 2.2},
#    {'name': 'silt_loam', 'label': 'Silt Loam', 'field_capacity': 4.3, 'wilting_point': 2.0, 'awc': 2.3},
#    {'name': 'silty_clay_loam', 'label': 'Silty Clay Loam', 'field_capacity': 4.6, 'wilting_point': 2.8, 'awc': 1.8},
#    {'name': 'clay_loam', 'label': 'Clay Loam', 'field_capacity': 4.8, 'wilting_point': 3.0, 'awc': 1.8},
#    {'name': 'silty_clay', 'label': 'Silty Clay', 'field_capacity': 4.8, 'wilting_point': 3.2, 'awc': 1.6},
#    {'name': 'clay', 'label': 'Clay', 'field_capacity': 4.8, 'wilting_point': 3.4, 'awc': 1.4},
#    {'name': 'peat_mucks', 'label': 'Peat Mucks', 'field_capacity': 5.0, 'wilting_point': 2.6, 'awc': 2.4},
#]

def fms_get_soil_properties(soil_name):
    """
    Get the soil properties for a given soil name.
    """ 
    for soil in soilTable:
        if soil['name'] == soil_name:
            return soil
    return None

def fms_get_available_soils():
    """
    Get a list of all available soil names.
    """
    # return the soils.json file contents as a list of dictionaries
    
    with open('./fms/soils.json', 'r') as f:
        soilTable = json.load(f)
    
    return soilTable 
    
#################################################
# CROP PROPERTIES TABLE AND ACCESS FUNCTIONS
#################################################

###### Crop Parameters #################
# the following are FAO crop parameters for various crops based on FAO-56
# these parameters are used to initialize the UCDavid pyfao56 python Parameter class
# and are used to calculate crop coefficients, root depth, and other properties 

# NOTE THESE ARE NOT REAL PARAMETER VALUES, THEY ARE PLACEHOLDERS


def convert_fao_to_crop_params(fao_crop):
    """
    Convert FAO crop parameters to the crop_params format.
    """
    return {
        "code": fao_crop["code"],
        "label": fao_crop["label"],
        "init_crop_coeff": fao_crop["Kcbini"],
        "full_cover_coeff": fao_crop["Kcbmid"],
        "final_crop_coeff": fao_crop["Kcbend"],
        "emergence_doy": 0,  # Placeholder, as FAO does not provide this
        "cover_over_10pct_doy": fao_crop["Lini"],
        "cover_over_70pct_doy": fao_crop["Lini"] + fao_crop["Ldev"] + fao_crop["Lmid"] * 0.7,
        "maturation_doy": fao_crop["Lini"] + fao_crop["Ldev"] + fao_crop["Lmid"],
        "end_of_season_doy": fao_crop["Lini"] + fao_crop["Ldev"] + fao_crop["Lmid"] + fao_crop["Lend"],
        "root_depth_start": fao_crop["Zrini"],
        "max_managed_root_depth": fao_crop["Zrmax"],
        "management_allowed_depletion": 50,  # Placeholder value
    }
    
def convert_crop_params_to_fao(crop, soil):
    """
    Convert crop_params format to FAO crop parameters.
    """
    return {
        "code": crop["code"],
        "label": crop["label"],
        "Kcbini": crop["init_crop_coeff"],
        "Kcbmid": crop["full_cover_coeff"],
        "Kcbend": crop["final_crop_coeff"],
        "Lini": crop["cover_over_10pct_doy"],
        "Ldev": (crop["cover_over_70pct_doy"] - crop["cover_over_10pct_doy"]) / 2,  # Approximation
        "Lmid": (crop["maturation_doy"] - crop["cover_over_70pct_doy"]) / 2,  # Approximation
        "Lend": (crop["end_of_season_doy"] - crop["maturation_doy"]),
        "hini": 0.05,  # Placeholder value  Initial plant height in meters
        "hmax": 1.2,   # Placeholder value  Maximum plant height in meters (FAO-56 Table 12)

        # 'field_capacity': 1.2, 'wilting_point': 0.6, 'awc': 0.7
        "thetaFC": (soil.field_capacity * INCHES_PER_FT_TO_CM3_PER_CM3),  # Placeholder value  Field capacity (cm3/cm3)
        "thetaWP": (soil.wilting_point * INCHES_PER_FT_TO_CM3_PER_CM3),    # Placeholder value  Wilting point (cm3/cm3)
        "theta0": (soil.initial_water_content * INCHES_PER_FT_TO_CM3_PER_CM3),     # Placeholder value  Initial water content (cm3/cm3)
        "Zrini": crop["root_depth_start"],
        "Zrmax": crop["max_managed_root_depth"],
        "pbase": 0.65,     # Placeholder value Depletion Fraction (p) (FAO-56 Table 22)
        "Ze": 0.1143,      # Placeholder value Depth of surface evaporation layer (m) (FAO-56 Table 19 and Page 144)     "CN2": 70,            # Curve Number for AWC II (ASCE (2016), Table 14-3, p452)
        "CN2": 70,          # Curve Number for AWC II (ASCE (2016), Table 14-3, p452)
        "REW": 9.0         # Placeholder value Total depth Stage 1 evaporation (mm) (FAO-56 Table 19)
    }

agrimetCropTable = [
    {"code": "alfa", "label":"Alfalfa", "emergence_doy": 91, "cover_over_10pct_doy": 100, "cover_over_70pct_doy": 122, "maturation_doy": 139, "end_of_season_doy": 278, "init_crop_coeff": 0.33, "full_cover_coeff": 1.07, "final_crop_coeff": 0.95, "root_depth_start": 4.0, "max_managed_root_depth": 5.0, "management_allowed_depletion": 55},
    {"code": "appl", "label":"Apples", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 149, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.05, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "aprc", "label":"Apricots", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 149, "maturation_doy": 220, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.10, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "aspa", "label":"Asparagus", "emergence_doy": 120, "cover_over_10pct_doy": 130, "cover_over_70pct_doy": 214, "maturation_doy": 260, "end_of_season_doy": 278, "init_crop_coeff": 0.36, "full_cover_coeff": 1.00, "final_crop_coeff": 0.87, "root_depth_start": 3.5, "max_managed_root_depth": 5.0, "management_allowed_depletion": 55},
    {"code": "bndr", "label":"Beans (dry)", "emergence_doy": 146, "cover_over_10pct_doy": 156, "cover_over_70pct_doy": 191, "maturation_doy": 211, "end_of_season_doy": 242, "init_crop_coeff": 0.25, "full_cover_coeff": 0.95, "final_crop_coeff": 0.30, "root_depth_start": 0.4, "max_managed_root_depth": 2.5, "management_allowed_depletion": 50},
    {"code": "bngr", "label":"Beans (green)", "emergence_doy": 146, "cover_over_10pct_doy": 150, "cover_over_70pct_doy": 180, "maturation_doy": 200, "end_of_season_doy": 211, "init_crop_coeff": 0.25, "full_cover_coeff": 0.95, "final_crop_coeff": 0.80, "root_depth_start": 0.4, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "beet", "label":"Beets (table)", "emergence_doy": 117, "cover_over_10pct_doy": 135, "cover_over_70pct_doy": 195, "maturation_doy": 239, "end_of_season_doy": 276, "init_crop_coeff": 0.40, "full_cover_coeff": 0.88, "final_crop_coeff": 0.79, "root_depth_start": 0.2, "max_managed_root_depth": 2.5, "management_allowed_depletion": 35},
    {"code": "blby", "label":"Blackberries", "emergence_doy": 90, "cover_over_10pct_doy": 95, "cover_over_70pct_doy": 145, "maturation_doy": 190, "end_of_season_doy": 280, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.70, "root_depth_start": 3.5, "max_managed_root_depth": 4.0, "management_allowed_depletion": 50},
    {"code": "blub", "label":"Blueberries", "emergence_doy": 85, "cover_over_10pct_doy": 90, "cover_over_70pct_doy": 111, "maturation_doy": 195, "end_of_season_doy": 225, "init_crop_coeff": 0.25, "full_cover_coeff": 1.03, "final_crop_coeff": 0.90, "root_depth_start": 3.0, "max_managed_root_depth": 4.0, "management_allowed_depletion": 50},
    {"code": "blgs", "label":"Bluegrass Seed", "emergence_doy": 72, "cover_over_10pct_doy": 80, "cover_over_70pct_doy": 126, "maturation_doy": 155, "end_of_season_doy": 192, "init_crop_coeff": 0.25, "full_cover_coeff": 0.95, "final_crop_coeff": 0.25, "root_depth_start": 1.0, "max_managed_root_depth": 2.5, "management_allowed_depletion": 50},
    {"code": "broc", "label":"Broccoli", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 218, "end_of_season_doy": 243, "init_crop_coeff": 0.50, "full_cover_coeff": 0.87, "final_crop_coeff": 0.80, "root_depth_start": 0.2, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "brsp", "label":"Brussel Sprouts", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 218, "end_of_season_doy": 243, "init_crop_coeff": 0.58, "full_cover_coeff": 0.88, "final_crop_coeff": 0.79, "root_depth_start": 0.2, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "cabb", "label":"Cabbage", "emergence_doy": 91, "cover_over_10pct_doy": 92, "cover_over_70pct_doy": 160, "maturation_doy": 185, "end_of_season_doy": 243, "init_crop_coeff": 0.25, "full_cover_coeff": 1.00, "final_crop_coeff": 0.25, "root_depth_start": 0.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 40},
    {"code": "can", "label":"Canola", "emergence_doy": 76, "cover_over_10pct_doy": 83, "cover_over_70pct_doy": 122, "maturation_doy": 164, "end_of_season_doy": 183, "init_crop_coeff": 0.20, "full_cover_coeff": 1.05, "final_crop_coeff": 0.30, "root_depth_start": 0.5, "max_managed_root_depth": 4.0, "management_allowed_depletion": 55},
    {"code": "cant", "label":"Cantaloupe", "emergence_doy": 136, "cover_over_10pct_doy": 153, "cover_over_70pct_doy": 195, "maturation_doy": 229, "end_of_season_doy": 243, "init_crop_coeff": 0.42, "full_cover_coeff": 0.71, "final_crop_coeff": 0.50, "root_depth_start": 0.5, "max_managed_root_depth": 3.0, "management_allowed_depletion": 50},
    {"code": "carr", "label":"Carrots", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 220, "end_of_season_doy": 243, "init_crop_coeff": 0.70, "full_cover_coeff": 0.85, "final_crop_coeff": 0.75, "root_depth_start": 0.2, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "caul", "label":"Cauliflower", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 218, "end_of_season_doy": 243, "init_crop_coeff": 0.58, "full_cover_coeff": 0.87, "final_crop_coeff": 0.79, "root_depth_start": 0.2, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "celr", "label":"Celery", "emergence_doy": 127, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 186, "maturation_doy": 220, "end_of_season_doy": 253, "init_crop_coeff": 0.65, "full_cover_coeff": 0.80, "final_crop_coeff": 0.80, "root_depth_start": 0.2, "max_managed_root_depth": 1.5, "management_allowed_depletion": 40},
    {"code": "cher", "label":"Cherries", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 141, "maturation_doy": 220, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.12, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "clov", "label":"Clover", "emergence_doy": 91, "cover_over_10pct_doy": 95, "cover_over_70pct_doy": 117, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.33, "full_cover_coeff": 0.92, "final_crop_coeff": 0.75, "root_depth_start": 2.0, "max_managed_root_depth": 2.5, "management_allowed_depletion": 45},
    {"code": "crng", "label":"Corn (grain)", "emergence_doy": 129, "cover_over_10pct_doy": 151, "cover_over_70pct_doy": 201, "maturation_doy": 236, "end_of_season_doy": 259, "init_crop_coeff": 0.25, "full_cover_coeff": 1.00, "final_crop_coeff": 0.75, "root_depth_start": 0.4, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "crns", "label":"Corn (sweet)", "emergence_doy": 130, "cover_over_10pct_doy": 152, "cover_over_70pct_doy": 203, "maturation_doy": 230, "end_of_season_doy": 240, "init_crop_coeff": 0.25, "full_cover_coeff": 1.00, "final_crop_coeff": 0.86, "root_depth_start": 0.4, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "cran", "label":"Cranberries", "emergence_doy": 121, "cover_over_10pct_doy": 122, "cover_over_70pct_doy": 144, "maturation_doy": 277, "end_of_season_doy": 278, "init_crop_coeff": 0.33, "full_cover_coeff": 0.75, "final_crop_coeff": 0.42, "root_depth_start": 0.5, "max_managed_root_depth": 0.5, "management_allowed_depletion": 40},
    {"code": "cucu", "label":"Cucumbers", "emergence_doy": 136, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 174, "maturation_doy": 240, "end_of_season_doy": 278, "init_crop_coeff": 0.50, "full_cover_coeff": 0.70, "final_crop_coeff": 0.70, "root_depth_start": 0.5, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "garl", "label":"Garlic", "emergence_doy": 91, "cover_over_10pct_doy": 119, "cover_over_70pct_doy": 160, "maturation_doy": 218, "end_of_season_doy": 243, "init_crop_coeff": 0.58, "full_cover_coeff": 0.83, "final_crop_coeff": 0.57, "root_depth_start": 0.5, "max_managed_root_depth": 1.5, "management_allowed_depletion": 30},
    {"code": "grns", "label":"Grain (Spring)", "emergence_doy": 92, "cover_over_10pct_doy": 100, "cover_over_70pct_doy": 160, "maturation_doy": 195, "end_of_season_doy": 213, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.70, "root_depth_start": 0.3, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "grnw", "label":"Grain (Winter)", "emergence_doy": 66, "cover_over_10pct_doy": 85, "cover_over_70pct_doy": 128, "maturation_doy": 184, "end_of_season_doy": 196, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.90, "root_depth_start": 1.0, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "grpj", "label":"Grapes (juice)", "emergence_doy": 110, "cover_over_10pct_doy": 114, "cover_over_70pct_doy": 180, "maturation_doy": 277, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.90, "final_crop_coeff": 0.75, "root_depth_start": 3.0, "max_managed_root_depth": 3.0, "management_allowed_depletion": 40},
    {"code": "grpw", "label":"Grapes (wine)", "emergence_doy": 110, "cover_over_10pct_doy": 135, "cover_over_70pct_doy": 210, "maturation_doy": 277, "end_of_season_doy": 278, "init_crop_coeff": 0.15, "full_cover_coeff": 0.70, "final_crop_coeff": 0.70, "root_depth_start": 3.0, "max_managed_root_depth": 5.0, "management_allowed_depletion": 65},
    {"code": "grsh", "label":"Grass (Hay)", "emergence_doy": 80, "cover_over_10pct_doy": 90, "cover_over_70pct_doy": 120, "maturation_doy": 209, "end_of_season_doy": 278, "init_crop_coeff": 0.50, "full_cover_coeff": 0.90, "final_crop_coeff": 0.72, "root_depth_start": 1.0, "max_managed_root_depth": 3.0, "management_allowed_depletion": 55},
    {"code": "grsp", "label":"Grass (Pasture)", "emergence_doy": 80, "cover_over_10pct_doy": 87, "cover_over_70pct_doy": 118, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.70, "final_crop_coeff": 0.50, "root_depth_start": 2.0, "max_managed_root_depth": 3.0, "management_allowed_depletion": 55},
    {"code": "grst", "label":"Grass (Tall Pasture)", "emergence_doy": 80, "cover_over_10pct_doy": 87, "cover_over_70pct_doy": 118, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.80, "final_crop_coeff": 0.50, "root_depth_start": 2.0, "max_managed_root_depth": 3.0, "management_allowed_depletion": 55},
    {"code": "grtu", "label":"Grass (Turf)", "emergence_doy": 72, "cover_over_10pct_doy": 80, "cover_over_70pct_doy": 108, "maturation_doy": 244, "end_of_season_doy": 278, "init_crop_coeff": 0.80, "full_cover_coeff": 0.80, "final_crop_coeff": 0.80, "root_depth_start": 1.0, "max_managed_root_depth": 1.5, "management_allowed_depletion": 50},
    {"code": "hops", "label":"Hops", "emergence_doy": 110, "cover_over_10pct_doy": 158, "cover_over_70pct_doy": 230, "maturation_doy": 250, "end_of_season_doy": 274, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.20, "root_depth_start": 3.0, "max_managed_root_depth": 4.0, "management_allowed_depletion": 50},
    {"code": "lent", "label":"Lentils", "emergence_doy": 105, "cover_over_10pct_doy": 115, "cover_over_70pct_doy": 155, "maturation_doy": 182, "end_of_season_doy": 215, "init_crop_coeff": 0.25, "full_cover_coeff": 1.02, "final_crop_coeff": 0.30, "root_depth_start": 0.5, "max_managed_root_depth": 2.5, "management_allowed_depletion": 50},
    {"code": "lett", "label":"Lettuce", "emergence_doy": 95, "cover_over_10pct_doy": 96, "cover_over_70pct_doy": 110, "maturation_doy": 123, "end_of_season_doy": 125, "init_crop_coeff": 0.58, "full_cover_coeff": 0.83, "final_crop_coeff": 0.79, "root_depth_start": 0.2, "max_managed_root_depth": 1.5, "management_allowed_depletion": 25},
    {"code": "meln", "label":"Melons", "emergence_doy": 136, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 174, "maturation_doy": 240, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.80, "final_crop_coeff": 0.60, "root_depth_start": 0.5, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "must", "label":"Mustard", "emergence_doy": 76, "cover_over_10pct_doy": 83, "cover_over_70pct_doy": 122, "maturation_doy": 164, "end_of_season_doy": 183, "init_crop_coeff": 0.25, "full_cover_coeff": 0.85, "final_crop_coeff": 0.30, "root_depth_start": 0.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 55},
    {"code": "ondr", "label":"Onions (dry)", "emergence_doy": 90, "cover_over_10pct_doy": 122, "cover_over_70pct_doy": 162, "maturation_doy": 212, "end_of_season_doy": 239, "init_crop_coeff": 0.50, "full_cover_coeff": 1.07, "final_crop_coeff": 0.50, "root_depth_start": 0.2, "max_managed_root_depth": 1.5, "management_allowed_depletion": 35},
    {"code": "ongr", "label":"Onions (green)", "emergence_doy": 74, "cover_over_10pct_doy": 99, "cover_over_70pct_doy": 129, "maturation_doy": 139, "end_of_season_doy": 144, "init_crop_coeff": 0.50, "full_cover_coeff": 1.00, "final_crop_coeff": 1.00, "root_depth_start": 0.5, "max_managed_root_depth": 1.5, "management_allowed_depletion": 35},
    {"code": "peac", "label":"Peaches", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 145, "maturation_doy": 220, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.12, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "pear", "label":"Pears", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 149, "maturation_doy": 226, "end_of_season_doy": 278, "init_crop_coeff": 0.39, "full_cover_coeff": 1.15, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "peas", "label":"Peas", "emergence_doy": 90, "cover_over_10pct_doy": 97, "cover_over_70pct_doy": 163, "maturation_doy": 174, "end_of_season_doy": 198, "init_crop_coeff": 0.30, "full_cover_coeff": 1.00, "final_crop_coeff": 0.50, "root_depth_start": 0.5, "max_managed_root_depth": 2.5, "management_allowed_depletion": 40},
    {"code": "ppmt", "label":"Peppermint", "emergence_doy": 86, "cover_over_10pct_doy": 93, "cover_over_70pct_doy": 156, "maturation_doy": 270, "end_of_season_doy": 278, "init_crop_coeff": 0.25, "full_cover_coeff": 0.98, "final_crop_coeff": 0.85, "root_depth_start": 1.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 40},
    {"code": "pepr", "label":"Peppers", "emergence_doy": 136, "cover_over_10pct_doy": 153, "cover_over_70pct_doy": 195, "maturation_doy": 232, "end_of_season_doy": 243, "init_crop_coeff": 0.50, "full_cover_coeff": 0.85, "final_crop_coeff": 0.71, "root_depth_start": 0.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "plum", "label":"Plums", "emergence_doy": 110, "cover_over_10pct_doy": 112, "cover_over_70pct_doy": 149, "maturation_doy": 239, "end_of_season_doy": 278, "init_crop_coeff": 0.20, "full_cover_coeff": 1.05, "final_crop_coeff": 0.50, "root_depth_start": 3.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "pota", "label":"Potatoes", "emergence_doy": 127, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 186, "maturation_doy": 220, "end_of_season_doy": 253, "init_crop_coeff": 0.40, "full_cover_coeff": 0.85, "final_crop_coeff": 0.60, "root_depth_start": 1.0, "max_managed_root_depth": 2.0, "management_allowed_depletion": 35},
    {"code": "pmpk", "label":"Pumpkin", "emergence_doy": 136, "cover_over_10pct_doy": 161, "cover_over_70pct_doy": 212, "maturation_doy": 250, "end_of_season_doy": 278, "init_crop_coeff": 0.42, "full_cover_coeff": 0.83, "final_crop_coeff": 0.67, "root_depth_start": 0.5, "max_managed_root_depth": 3.0, "management_allowed_depletion": 45},
    {"code": "rdsh", "label":"Radishes", "emergence_doy": 95, "cover_over_10pct_doy": 96, "cover_over_70pct_doy": 110, "maturation_doy": 123, "end_of_season_doy": 125, "init_crop_coeff": 0.53, "full_cover_coeff": 0.72, "final_crop_coeff": 0.67, "root_depth_start": 0.5, "max_managed_root_depth": 1.0, "management_allowed_depletion": 40},
    {"code": "rasp", "label":"Raspberries", "emergence_doy": 90, "cover_over_10pct_doy": 95, "cover_over_70pct_doy": 144, "maturation_doy": 227, "end_of_season_doy": 278, "init_crop_coeff": 0.20, "full_cover_coeff": 1.08, "final_crop_coeff": 0.70, "root_depth_start": 3.5, "max_managed_root_depth": 4.0, "management_allowed_depletion": 50},
    {"code": "saff", "label":"Safflower", "emergence_doy": 90, "cover_over_10pct_doy": 98, "cover_over_70pct_doy": 143, "maturation_doy": 193, "end_of_season_doy": 220, "init_crop_coeff": 0.20, "full_cover_coeff": 1.08, "final_crop_coeff": 0.25, "root_depth_start": 0.5, "max_managed_root_depth": 5.0, "management_allowed_depletion": 55},
    {"code": "sorg", "label":"Sorghum", "emergence_doy": 130, "cover_over_10pct_doy": 150, "cover_over_70pct_doy": 185, "maturation_doy": 230, "end_of_season_doy": 260, "init_crop_coeff": 0.25, "full_cover_coeff": 0.90, "final_crop_coeff": 0.85, "root_depth_start": 0.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 55},
    {"code": "soyb", "label":"Soybeans", "emergence_doy": 121, "cover_over_10pct_doy": 140, "cover_over_70pct_doy": 175, "maturation_doy": 235, "end_of_season_doy": 260, "init_crop_coeff": 0.36, "full_cover_coeff": 0.96, "final_crop_coeff": 0.30, "root_depth_start": 0.5, "max_managed_root_depth": 3.0, "management_allowed_depletion": 55},
    {"code": "spmt", "label":"Spearmint", "emergence_doy": 110, "cover_over_10pct_doy": 124, "cover_over_70pct_doy": 165, "maturation_doy": 212, "end_of_season_doy": 243, "init_crop_coeff": 0.25, "full_cover_coeff": 1.03, "final_crop_coeff": 0.80, "root_depth_start": 1.5, "max_managed_root_depth": 2.0, "management_allowed_depletion": 40},
    {"code": "spin", "label":"Spinach", "emergence_doy": 88, "cover_over_10pct_doy": 120, "cover_over_70pct_doy": 168, "maturation_doy": 206, "end_of_season_doy": 215, "init_crop_coeff": 0.55, "full_cover_coeff": 0.80, "final_crop_coeff": 0.75, "root_depth_start": 0.5, "max_managed_root_depth": 1.5, "management_allowed_depletion": 25},
    {"code": "sqsh", "label":"Squash", "emergence_doy": 136, "cover_over_10pct_doy": 161, "cover_over_70pct_doy": 212, "maturation_doy": 250, "end_of_season_doy": 278, "init_crop_coeff": 0.40, "full_cover_coeff": 0.80, "final_crop_coeff": 0.60, "root_depth_start": 0.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50},
    {"code": "stbr", "label":"Strawberries", "emergence_doy": 80, "cover_over_10pct_doy": 93, "cover_over_70pct_doy": 164, "maturation_doy": 207, "end_of_season_doy": 278, "init_crop_coeff": 0.33, "full_cover_coeff": 0.70, "final_crop_coeff": 0.55, "root_depth_start": 1.0, "max_managed_root_depth": 1.5, "management_allowed_depletion": 30},
    {"code": "sugb", "label":"Sugar beets", "emergence_doy": 117, "cover_over_10pct_doy": 135, "cover_over_70pct_doy": 195, "maturation_doy": 239, "end_of_season_doy": 276, "init_crop_coeff": 0.25, "full_cover_coeff": 1.05, "final_crop_coeff": 0.70, "root_depth_start": 0.5, "max_managed_root_depth": 4.5, "management_allowed_depletion": 50},
    {"code": "sunf", "label":"Sunflowers", "emergence_doy": 105, "cover_over_10pct_doy": 130, "cover_over_70pct_doy": 165, "maturation_doy": 210, "end_of_season_doy": 234, "init_crop_coeff": 0.25, "full_cover_coeff": 0.92, "final_crop_coeff": 0.29, "root_depth_start": 0.5, "max_managed_root_depth": 4.5, "management_allowed_depletion": 65},
    {"code": "toma", "label":"Tomatoes", "emergence_doy": 136, "cover_over_10pct_doy": 153, "cover_over_70pct_doy": 195, "maturation_doy": 229, "end_of_season_doy": 243, "init_crop_coeff": 0.50, "full_cover_coeff": 0.95, "final_crop_coeff": 0.70, "root_depth_start": 0.5, "max_managed_root_depth": 3.0, "management_allowed_depletion": 40},
    {"code": "tubr", "label":"Tubers", "emergence_doy": 80, "cover_over_10pct_doy": 93, "cover_over_70pct_doy": 164, "maturation_doy": 207, "end_of_season_doy": 278, "init_crop_coeff": 0.42, "full_cover_coeff": 0.92, "final_crop_coeff": 0.79, "root_depth_start": 0.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 40},
    {"code": "watr", "label":"Watermelon", "emergence_doy": 105, "cover_over_10pct_doy": 130, "cover_over_70pct_doy": 165, "maturation_doy": 210, "end_of_season_doy": 234, "init_crop_coeff": 0.33, "full_cover_coeff": 0.85, "final_crop_coeff": 0.85, "root_depth_start": 0.5, "max_managed_root_depth": 3.5, "management_allowed_depletion": 50}
    ]

driCropTable = [
    {"code": "alfalfa", "label":"Alfalfa" }
]

def fms_get_crop_properties(crop_code):
    #for crop in cropFAOProps:
    for crop in agrimetCropTable:
        if crop["code"] == crop_code:
            return crop
    return None

def fms_get_available_crops(source=None):
    """
    Get a list of available crops with their properties.
    """
    if source == 'agrimet':
        return agrimetCropTable
    elif source == 'dri':
        return driCropTable
    else:
        # Add more sources as needed
        return []

#############################################################################
# USER MANAGEMENT
#############################################################################

def fms_register_user(
        username,
        password,
        confirm,
        name,
        email,
        receive_text,
        mobile):
    """
    Register a new user with form data validation and database storage.
    """
    try:
        # Generate a unique GUID for the user
        user_guid = str(uuid.uuid4())
        
        # Hash the password
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        # Database operations
        conn = get_db_connection("fms")
        if conn is None:
            return False, "Database connection error"
        
        try:
            cursor = conn.cursor()
            
            # Create Users table if it doesn't exist
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    user_guid TEXT UNIQUE NOT NULL,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    receive_text BOOLEAN DEFAULT FALSE,
                    mobile TEXT,
                    role TEXT DEFAULT 'user',
                    last_access TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Check if username or email already exists
            cursor.execute("SELECT username, email FROM users WHERE username = %s OR email = %s", 
                         (username, email))
            existing_user = cursor.fetchone()
            
            if existing_user:
                if existing_user[0] == username:
                    return False, "Username already exists"
                else:
                    return False, "Email already exists"
            
            # Insert new user with GUID
            cursor.execute("""
                INSERT INTO users (user_guid, username, password_hash, name, email, receive_text, mobile, role)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (user_guid, username, password_hash, name, email, receive_text, mobile, "user"))
            
            conn.commit()
            return True, user_guid

        except psycopg2.IntegrityError as e:
            conn.rollback()
            return False, f"Database integrity error: {str(e)}"
        except psycopg2.Error as e:
            conn.rollback()
            return False, f"Database error: {str(e)}"
        finally:
            conn.close()
        
    except Exception as e:
        return False, "Registration failed"


def fms_authenticate_user(username, password):
    """
    Authenticate a user by username and password.
    Returns user_guid if authentication is successful, otherwise None.
    """
    try:
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        conn = get_db_connection("fms")
        if conn is None:
            return False, "Database connection error"
        
        try:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT user_guid FROM users WHERE username = %s AND password_hash = %s",
                (username, password_hash)
            )
            result = cursor.fetchone()
            if result:
                return True, result[0]
            else:
                return False, "Invalid username or password"
        finally:
            conn.close()
    except Exception:
        return False, "An error occurred during authentication"
    
############################################################################
# USER FIELD MANAGEMENT
############################################################################

def fms_add_user_field(data):
    """
    Register a new field with form data validation and database storage.
    """
    globals.fms_logger.info(f"fms_add_user_field called with data: {data}")
    id = data.get("id", -1)  # default to -1 if not provided
    openET_id = data.get("openET_id")
    user_guid = data.get("user_guid")
    field_name = data.get("field_name")
    active_model = data.get("active_model")
    field_description = data.get("field_description")
    agrimet_station = data.get("agrimet_station")
    area_ac = data.get("area_ac")
    current_year = data.get("current_year")
    current_crop = data.get("current_crop")
    irrigation_type = data.get("irrigation_type")
    irrigation_strategy = data.get("irrigation_strategy")
    management_allowable_depletion = data.get("management_allowable_depletion")
    planting_date = data.get("planting_date")
    emergence_date = data.get("emergence_date")
    maturity_date = data.get("maturity_date")
    end_of_growing_season_date = data.get("end_of_growing_season_date")
    
    irrigation_schedule = data.get("irrigation_schedule")  # convert to JSONB before inserting into database
    irrigation_schedule = json.dumps(irrigation_schedule) if irrigation_schedule else None
    
    soil_layers = data.get("soil_layers")   # convert to JSONB before inserting into database
    soil_layers = json.dumps(soil_layers) if soil_layers else None
    
    model_parameters = data.get("model_parameters")
    model_parameters = json.dumps(model_parameters) if model_parameters else None
    
    geometry = data.get("geometry")  # text representation of geometry (e.g., WKT or GeoJSON)
    
    try:
        conn = get_db_connection("fms")
        if conn is None:
            return False, "Database connection error"
        
        try:
            cursor = conn.cursor()
            
            # Create Fields table if it doesn't exist
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS fields (
                    id SERIAL PRIMARY KEY,
                    openet_id TEXT,
                    user_guid TEXT NOT NULL,
                    field_name TEXT,
                    field_description TEXT,
                    agrimet_station TEXT,
                    area_ac REAL,
                    current_year INTEGER,
                    current_crop TEXT,
                    irrigation_type TEXT,
                    irrigation_strategy INTEGER DEFAULT 0,
                    management_allowable_depletion REAL,
                    planting_date TEXT,
                    emergence_date TEXT,
                    maturity_date TEXT,
                    end_of_growing_season_date TEXT,
                    soil_layers JSONB,
                    model_parameters JSONB,
                    active_model TEXT,
                    geometry TEXT
                )
            """)

            # Check if field already exists for this user
            existing_field = None
            if id is not None and id >= 0:
                cursor.execute("SELECT id FROM fields WHERE id = %s AND user_guid = %s", (id, user_guid))
                existing_field = cursor.fetchone()
                if existing_field:
                    globals.fms_logger.info(f"Field with id {id} already exists for user {user_guid}. Updating existing field.")
                    if len(existing_field) > 0:
                        id = existing_field[0] if existing_field else -1
            
            # if this field already exists, do an UPDATE, otherwise do an INSERT
            # Note that we are not updating the user_guid
            
            if existing_field:
                globals.fms_logger.info(f"Updating field for user {user_guid}: {field_name}")
                globals.fms_logger.info(f"Field data: id={id}, user_guid={user_guid},openET_id={openET_id}, field_name={field_name}, field_description={field_description}, agrimet_station={agrimet_station}, area_ac={area_ac}, current_year={current_year}, current_crop={current_crop}, irrigation_type={irrigation_type}, irrigation_strategy={irrigation_strategy}, management_allowable_depletion={management_allowable_depletion}, planting_date={planting_date}, emergence_date={emergence_date}, maturity_date={maturity_date}, end_of_growing_season_date={end_of_growing_season_date}, soil_layers={soil_layers}, model_parameters={model_parameters}, active_model={active_model}, geometry={geometry}")
                cursor.execute("""
                    UPDATE fields SET
                        field_name = %s, 
                        field_description = %s,
                        agrimet_station = %s,
                        area_ac = %s,
                        current_year = %s,
                        current_crop = %s, 
                        irrigation_type = %s,
                        irrigation_strategy = %s,
                        management_allowable_depletion = %s,
                        planting_date = %s,
                        emergence_date = %s,
                        maturity_date = %s,
                        end_of_growing_season_date = %s,
                        soil_layers = %s,
                        model_parameters = %s,
                        active_model = %s,
                        geometry = %s
                    WHERE id = %s
                    returning id
                """, (
                    field_name, field_description, agrimet_station, area_ac, current_year, current_crop, irrigation_type,
                    irrigation_strategy, management_allowable_depletion,
                    planting_date, emergence_date, maturity_date, end_of_growing_season_date,
                    soil_layers, model_parameters, active_model, geometry, id
                ))
                new_field_id = cursor.fetchone()[0]
            else:  # INSERT new field
                globals.fms_logger.info(f"Adding new field for user {user_guid}: {field_name}")
                globals.fms_logger.info(f"Field data: id={id}, user_guid={user_guid}, openET_id={openET_id}, field_name={field_name}, field_description={field_description}, agrimet_station={agrimet_station}, area_ac={area_ac}, current_year={current_year}, current_crop={current_crop}, irrigation_type={irrigation_type}, irrigation_strategy={irrigation_strategy}, management_allowable_depletion={management_allowable_depletion}, planting_date={planting_date}, emergence_date={emergence_date}, maturity_date={maturity_date}, end_of_growing_season_date={end_of_growing_season_date}, soil_layers={soil_layers}, model_parameters={model_parameters}, active_model={active_model}, geometry={geometry}")

                cursor.execute("""
                    INSERT INTO fields (
                        openet_id, user_guid, field_name, field_description, agrimet_station, area_ac, current_year,
                        current_crop, irrigation_type, irrigation_strategy, management_allowable_depletion,
                        planting_date, emergence_date, maturity_date, end_of_growing_season_date,
                        soil_layers, model_parameters, active_model, geometry
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    returning id
                """, (
                    openET_id,   user_guid, field_name, field_description, agrimet_station, area_ac, current_year,
                    current_crop, irrigation_type, irrigation_strategy, management_allowable_depletion,
                    planting_date, emergence_date, maturity_date, end_of_growing_season_date,
                    soil_layers, model_parameters, active_model, geometry
                ))
                new_field_id = cursor.fetchone()[0]
            
            conn.commit()

            # done with field, now add soil_layers
            #return True, new_field_id

            # Upsert soil layer information as well
            #for layer in soil_layers:
            #    layer_id = layer.get("id")
            #    if layer_id:
            #        cursor.execute("SELECT id FROM soil_layers WHERE id = %s AND field_id = %s", (layer_id, new_field_id))
            #        existing_layer = cursor.fetchone()
            #        if existing_layer:
            #            # Update existing soil layer
            #            cursor.execute("""
            #                UPDATE soil_layers SET
            #                    layer_index = %s,
            #                    field_capacity = %s,
            #                    wilting_point = %s,
            #                    porosity = %s,
            #                    frac_sand = %s,
            #                    frac_silt = %s,
            #                    frac_clay = %s,
            #                    depth_top = %s,
            #                    depth = %s,
            #                    soil_type = %s
            #                WHERE id = %s
            #            """, (
            #                layer.get("layer_index"), layer.get("field_capacity"), layer.get("wilting_point"),
            #                layer.get("porosity"), layer.get("frac_sand"), layer.get("frac_silt"),
            #                layer.get("frac_clay"), layer.get("depth_top"), layer.get("depth"),
            #                layer.get("soil_type"), existing_layer[0]
            #            ))
            #        else:
            #            # Insert new soil layer
            #            cursor.execute("""
            #                INSERT INTO soil_layers (
            #                    layer_index, field_id, field_capacity, wilting_point, porosity, 
            #                    frac_sand, frac_silt, frac_clay, depth_top, depth, soil_type
            #                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            #            """, (
            #                layer.get("layer_index"), new_field_id, layer.get("field_capacity"),
            #                layer.get("wilting_point"), layer.get("porosity"), layer.get("frac_sand"),
            #                layer.get("frac_silt"), layer.get("frac_clay"), layer.get("depth_top"),
            #                layer.get("depth"), layer.get("soil_type")
            #            ))

            conn.commit()
            return True, new_field_id

        except psycopg2.IntegrityError as e:
            conn.rollback()
            return False, f"Database integrity error: {str(e)}"
        except psycopg2.Error as e:
            conn.rollback()
            return False, f"Database error: {str(e)}"
        finally:
            conn.close()

    except Exception as e:
        return False, "Field registration failed: " + str(e)


def fms_delete_user_field(user_guid, field_id):
    """
    Delete a field associated with a user.
    """
    try:
        conn = get_db_connection("fms")
        if conn is None:
            return False, "Database connection error"
        
        try:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM fields WHERE user_guid = %s AND id = %s", (user_guid, field_id))
            conn.commit()
            return True, "Field deleted successfully"
        except psycopg2.Error as e:
            conn.rollback()
            return False, f"Database error: {str(e)}"
        finally:
            conn.close()
    except Exception as e:
        return False, "Error deleting field"
    
# get all fields associated with a user
def fms_get_user_fields(user_guid):
    """
    Get all fields associated with a user.
    """
    try:
        conn = get_db_connection("fms")
        if conn is None:
            return []
        
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM fields WHERE user_guid = %s", (user_guid,))
        fields = cursor.fetchall()
        conn.close()
        
        globals.fms_logger.info(f"Fetched {len(fields)} fields for user {user_guid}")
        globals.fms_logger.info(f"Fields data: {fields}")
        #globals.fms_logger.info(f"Fields data: {len(fields[0])}")

        # Map the database rows to a list of dictionaries
        field_list = []
        
        for row in fields:
            field = {
                "id": row[0],
                "openET_id": row[1],
                "user_guid": row[2],
                "field_name": row[3],
                "field_description": row[4],
                "agrimet_station": row[5],
                "area_ac": row[6],
                "current_year": row[7],
                "current_crop": row[8],
                "irrigation_type": row[9],
                "irrigation_strategy": row[10],
                "management_allowable_depletion": row[11],
                "planting_date": row[12],
                "emergence_date": row[13],
                "maturity_date": row[14],
                "end_of_growing_season_date": row[15],
                "soil_layers": row[16],  # Assuming soil_layers is stored as JSONB in the database
                "model_parameters": row[17],  # Assuming model_parameters is stored as JSONB in the database
                "active_model": row[18],
                "geometry": row[19]  # Assuming geometry is stored as text in the database
                }
           
            field_list.append(field)
        
        return field_list
    except Exception as e:
        #globals.fms_logger.error(f"Error fetching user fields: {str(e)}")
        return []
    except Exception as e:
        #globals.fms_logger.error(f"Error fetching user fields: {str(e)}")
        return []

# add or update field data for a specific field and date
def fms_add_user_field_data(field_id, data):
    try:
        conn = get_db_connection("fms")
        if conn is None:
            return False, "Database connection error"
        
        cursor = conn.cursor()
        
        # Create table...
        cursor.execute("""...""")
        
        success, message, operation = fms_upsert_data(
            conn=conn,
            table="field_conditions",
            data={
                "field_id": field_id,
                "date": data["date"],
                "t_min_c": data["t_min_c"],
                "t_max_c": data["t_max_c"],
                "wind_km_hr": data["wind_km_hr"],
                "solar_lg_day": data["solar_lg_day"],
                "soil_moisture": data["soil_moisture"],
                "soil_temp_c": data["soil_temp_c"],
                "precip_in_day": data["precip_in_day"],
                "irrig_in_day": data["irrig_in_day"],
                "biomass_km_ha": data["biomass_km_ha"],
                "cover_pct": data["cover_pct"]
            },
            where={"field_id": field_id, "date": data["date"]}
        )
        
        if success:
            conn.commit()
            return True, f"Field data {operation.lower()}d successfully"
        else:
            conn.rollback()
            return False, message
            
    except Exception as e:
        if conn:
            conn.rollback()
        return False, f"Error adding or updating field data: {str(e)}"
    finally:
        if conn:
            conn.close()

def fms_get_user_field_data(fid, station_id, soil_name, crop_name, startDate, endDate):
    """
    Get all data for a specific field.
    """
    _startDate = datetime.strptime(startDate, "%Y-%m-%d")
    _endDate = datetime.strptime(endDate, "%Y-%m-%d")
    if _startDate > _endDate:
        return []

    totalDays = (_endDate - _startDate).days + 1

    try:
        conn = get_db_connection("fms")
        if conn is None:
            return []
        
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM field_conditions WHERE id = %s AND date BETWEEN %s AND %s ORDER BY date DESC", (fid, startDate, endDate))
        fieldData = cursor.fetchall()
        conn.close()
        
        # fieldData is an array of dictionaries, each representing a row in the field_conditions table
        if len(fieldData) == totalDays:
            # If we have all the data for the range, return it directly
            #return [dict(row) for row in fieldData]
            return fieldData
        
        # add any missing data for the dates in the range
        dateMap = {}
        for data in fieldData:
            date = data["date"]
            dateMap[date] = True

        # Get the station data for the given station_id  
        stationRows, stationCols = fms_get_station_data(station_id, startDate, endDate)


        # the fieldData is sorted by date in descending order (most recent date first)
        # stationRows (weather station data) is sorted by date in descending order (most recent date first)
        _currentDate = _endDate
        srIndex = len(stationRows) - 1  # start from the last (most recent) station row
        fdExistIndex = len(fieldData) - 1  # start from the last (most recent) field data row
        dataset = []  # this is an array of dictionaries that will hold the final data, ordered most recent first
        sources = []  # this is an array of dictionaries that will hold the source data for each record
        # iterate backwards from the end date to the start date
        # and fill in any missing dates with default values
        while _currentDate >= _startDate:
            currentDate = _currentDate.strftime("%Y-%m-%d")
            if currentDate not in dateMap:  # are we missing a record for this date?
                # If so, fill in missing dates with default values
                # for station data, we work from the back of the list since it is sorted by date descending order
                data = {}
                data["date"] = currentDate
                data["t_min_c"] = FtoC(stationRows[srIndex]["min_tmp_f"]) if srIndex < len(stationRows) else 0
                data["t_max_c"] = FtoC(stationRows[srIndex]["max_tmp_f"]) if srIndex < len(stationRows) else 0
                data["wind_km_hr"] = stationRows[srIndex]["av_wspd_mph"] * 1.60934 if srIndex < len(stationRows) else 0
                data["solar_lg_day"] = stationRows[srIndex]["solar_langley_day"] if srIndex < len(stationRows) else 0
                data["soil_moisture"] = 0
                data["soil_temp_c"] = 0
                data["precip_in_day"] = stationRows[srIndex]["precip_in_day"] if srIndex < len(stationRows) else 0
                data["irrig_in_day"] = 0
                data["biomass_km_ha"] = 0
                data["cover_pct"] = 0
                dataset.append(data)
                sources.append(SOURCE_AGRIMET)
            else:
                # Use existing data
                dataset.append(fieldData[fdExistIndex])
                fdExistIndex -= 1
                sources.append(SOURCE_EXISTING)

            _currentDate -= timedelta(days=1)
            srIndex -= 1    # always decrement this index since we are going backwards in time

        #######################################################
        # run a soil water balance model to fill in the missing soil moisture
        # This is a simple model that estimates soil moisture based on previous day's data
        # and the current day's precipitation and irrigation.
        #######################################################
        soilProps = fms_get_soil_properties(soil_name)

        last = len(dataset) - 1

        dataset[last]['soil_moisture'] = soilProps["field_capacity"]  # use field capacity as initial value

        # run a soil water balance
        '''
        for i in range(len(dataset) - 2, -1, -1):
            # Calculate soil moisture for the current day based on previous day's data
            prev_soil_moisture = dataset[i + 1]['soil_moisture']
            precip = dataset[i]['precip_in_day']
            irrig = dataset[i]['irrig_in_day']
            
            # Simple water balance: previous moisture + precipitation + irrigation
            new_soil_moisture = prev_soil_moisture + precip + irrig
            
            # Ensure soil moisture does not exceed field capacity
            if new_soil_moisture > soilProps["field_capacity"]:
                new_soil_moisture = soilProps["field_capacity"]
            
            dataset[i]['soil_moisture'] = new_soil_moisture
           '''                      
        # Return the data as a dictionary of lists
        return dataset, sources

    except Exception as e:
        globals.fms_logger.error(f"Error fetching field data: {str(e)}")
        return [], []

def fms_get_user_field_data2(fid, station_id, soil_name, crop_name, startDate, endDate):
    """
    Get all data for a specific field.
        result = fms_get_user_field_data2(5, 'crvo', 'loam', 'cttn', '2025-03-01', '2025-03-31')

    """
    _startDate = datetime.strptime(startDate, "%Y-%m-%d")
    _endDate = datetime.strptime(endDate, "%Y-%m-%d")
    if _startDate > _endDate:
        return []

    totalDays = (_endDate - _startDate).days + 1

    try:
        conn = get_db_connection("fms")
        if conn is None:
            return []
        
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM field_conditions WHERE id = %s AND date BETWEEN %s AND %s ORDER BY date DESC", (fid, startDate, endDate))
        fieldData = cursor.fetchall()
        conn.close()
        
        # fieldData is an array of dictionaries, each representing a row in the field_conditions table
        if len(fieldData) == totalDays:
            # If we have all the data for the range, return it directly
            #return [dict(row) for row in fieldData]
            return fieldData
        
        # add any missing data for the dates in the range
        dateMap = {}
        for data in fieldData:
            date = data["date"]
            dateMap[date] = True

        # Get the station data for the given station_id  
        stationRows, stationCols = fms_get_station_data(station_id, startDate, endDate)


        # the fieldData is sorted by date in descending order (most recent date first)
        # stationRows (weather station data) is sorted by date in descending order (most recent date first)
        _currentDate = _endDate
        srIndex = len(stationRows) - 1  # start from the last (most recent) station row
        fdExistIndex = len(fieldData) - 1  # start from the last (most recent) field data row
        sources = []  # this is an array of dictionaries that will hold the source data for each record
        dataset = []  # this is an array of dictionaries that will hold the final data, ordered most recent first
        index = []  # - Year and day of year as string ('yyyy-ddd')

        # iterate backwards from the end date to the start date and fill in any missing dates with default values
        while _currentDate >= _startDate:
            currentDate = _currentDate.strftime("%Y-%m-%d")
            index.append(f"{_currentDate.year}-{_currentDate.timetuple().tm_yday:03d}")
            if currentDate not in dateMap:  # are we missing a record for this date?

                # for the pyfao56 model, we need to convert the date to year and day of year and set up other climate variables
                tAvgC = FtoC(stationRows[srIndex]["avg_tmp_f"])
                tDewC = FtoC(stationRows[srIndex]["avg_dew_f"])
                actual_vapr, _ = fms_get_vapor_pressure_kpa(tAvgC, tDewC)
                
                rhMax = stationRows[srIndex]["avg_rel_hum_pct"] + 10  # TEMPORARY Daily maximum relative humidity (%)
                rhMin = stationRows[srIndex]["avg_rel_hum_pct"] - 10  # Daily minimum relative humidity (%)
                rhMin = max(0, rhMin)  # Ensure relative humidity is not negative
                rhMax = min(100, rhMax)  # Ensure relative humidity does not exceed 100%
                
                # Create a data dictionary for the missing date  
                data = {}
                data['Date'] = f"{_currentDate.year}-{_currentDate.timetuple().tm_yday:03d}"  # convert to day of year format
                data['Srad'] = stationRows[srIndex]["solar_langley_day"] * 0.04184  # convert Incoming solar radiation to (MJ/m2/day)
                data['Tmax'] = FtoC(stationRows[srIndex]["max_tmp_f"])  # Daily maximum air temperature (deg C)
                data['Tmin'] = FtoC(stationRows[srIndex]["min_tmp_f"])  # Daily minimum air temperature (deg C)
                data['Tdew'] = tDewC  # Daily average dew point temperature (deg C)
                data['Vapr'] = actual_vapr       # Daily average vapor pressure (kPa)
                data['RHmax'] = rhMax  # TEMPORARY Daily maximum relative humidity (%)
                data['RHmin'] = rhMin  # Daily minimum relative humidity (%)
                data['Wndsp'] = stationRows[srIndex]["avg_wspd_mph"] * 1.60934  # Daily average wind speed (m/s)
                data['Rain'] = stationRows[srIndex]["precip_in_day"] * 25.4  # Daily precipitation (mm/day)
                data['ETref'] = stationRows[srIndex]["penman_et_in_day"] * 25.4  # Daily reference evapotranspiration (mm/day)
                data['MorP'] = 'M'  # Measured ('M') or Predicted ('P') data
                
                dataset.append(data)
                sources.append(SOURCE_AGRIMET)
            else:
                # Use existing data
                dataset.append(fieldData[fdExistIndex])
                fdExistIndex -= 1
                sources.append(SOURCE_EXISTING)

            _currentDate -= timedelta(days=1)
            srIndex -= 1    # always decrement this index since we are going backwards in time

        #######################################################
        # run a soil water balance model to fill in the missing soil moisture
        # This is a simple model that estimates soil moisture based on previous day's data
        # and the current day's precipitation and irrigation.
        #######################################################
        soilProps = fms_get_soil_properties(soil_name)

        # run a soil water balance
       
        # Create a Parameters object with the crop and soil properties
        faoParams = fms_get_crop_properties(crop_name)
        cropSoilParams = fao56.Parameters(
            Kcmini=faoParams['Kcmini'], 
            Kcmmid=faoParams['Kcmmid'], 
            Kcmend=faoParams['Kcmend'],
            Kcbini=faoParams['Kcbini'],
            Kcbmid=faoParams['Kcbmid'], 
            Kcbend=faoParams['Kcbend'], 
            Lini=faoParams['Lini'],
            Ldev=faoParams['Ldev'], 
            Lmid=faoParams['Lmid'], 
            Lend=faoParams['Lend'], 
            hini=faoParams['hini'], 
            hmax=faoParams['hmax'],
            thetaFC=faoParams['thetaFC'], 
            thetaWP=faoParams['thetaWP'], 
            theta0=faoParams['theta0'], 
            Zrini=faoParams['Zrini'],
            Zrmax=faoParams['Zrmax'], 
            pbase=faoParams['pbase'], 
            Ze=faoParams['Ze'], 
            REW=faoParams['REW'], 
            CN2=faoParams['CN2'],
            comment='')

        # Create a Weather object with the weather data
        # Note: The weather data must be in the format expected by pyfao56
        #        index.append(f"{_currentDate.year}-{_currentDate.timetuple().tm_yday:03d}")
        
        weather = AgWaterWeather(rfcrp='S', elev=100, latitude=33.069, longitude=-111, wndht=3.0, data=dataset, index=index, usefc=True)  # Create a weather data object from the dataset

        globals.fms_logger.info(f"Weather data for FAO-56 model: {weather.data.head()}")
        startDOY = f"{_startDate.year}-{_startDate.timetuple().tm_yday:03d}"  # Use the first date in the dataset as the start date
        endDOY = f"{_endDate.year}-{_endDate.timetuple().tm_yday:03d}"  # Use the last date in the dataset as the end date


        # Specify the irrigation management information
        irrigation = fao56.Irrigation()

        irrigation.addevent(2025, 80, 28.3, 1.00)
        # Optionally, add an irrigation efficiency (default = 100.0%): irr.addevent(2019, 249, 28.3, 1.00, 95.0%)

        # Instantiate a Model class (provide starting yyyy-ddd, ending yyyy-ddd, and classes for 
        # Parameters, Weather, and optionally Irrigation): 
        
        faoModel = fao56.Model(startDOY, endDOY, cropSoilParams, weather, irr=irrigation, roff=True, aq_Ks=True)
        faoModel.run()
        # To print the output: print(faoModel)
        # To save the output to file: faoModel.savefile('myoutputfile.out')


        #vis = Visualization(faoModel)
        #vis.plot_Dr()
        #input("Press Enter to continue...")
        #vis.plot_ET()
        #input("Press Enter to continue...")
        #vis.plot_Kc()
        #input("Press Enter to continue...")

        fields = {
            #'Year': '4-digit year (yyyy)',
            #'DOY': 'Day of year (ddd)',
            #'DOW': 'Day of week',
            #'Date': 'Month/Day/Year (mm/dd/yy)',
            'ETref': 'Daily reference evapotranspiration (mm)',
            'Kcm': 'Single (mean) crop coefficient, FAO-56 Eq. 56',
            'ETcm': 'Single (mean) non-stressed ET (mm), FAO-56 Eq. 56',
            'tKcb': 'Basal crop coefficient, trapezoidal from FAO-56',
            'Kcb': 'Basal crop coefficient, considering updates',
            'ETcb': 'Basal evapotranspiration (mm)',
            'h': 'Plant height (m)',
            #'Kcmax': 'Maximum crop coefficient, FAO-56 Eq. 72',
            #'ETmax': 'Maximum evapotranspiration (mm)',
            'fc': 'Canopy cover fraction, FAO-56 Eq. 76',
            #'fw': 'Fraction soil surface wetted, FAO-56 Table 20',
            #'few': 'Exposed & wetted soil fraction, FAO-56 Eq. 75',
            #'De': 'Cumulative depth of evaporation, FAO-56 Eqs. 77&78',
            #'Kr': 'Evaporation reduction coefficient, FAO-56 Eq. 74',
            #'Ke': 'Evaporation coefficient, FAO-56 Eq. 71',
            'E': 'Soil water evaporation (mm), FAO-56 Eq. 69',
            #'DPe': 'Percolation under exposed soil (mm), FAO-56 Eq. 79',
            'Kc': 'Dual non-stressed crop coefficient, FAO-56 Eq. 69',
            'ETc': 'Dual non-stressed ET (mm), FAO-56 Eq. 69',
            'TAW': 'Total available water (mm), FAO-56 Eq. 82',
            'TAWrmax': 'Total available water for max root depth (mm)',
            'TAWb': 'Total available water in bottom layer (mm)',
            'Zr': 'Root depth (m), FAO-56 page 279',
            'p': 'Fraction depleted TAW, FAO-56 p162 and Table 22',
            'RAW': 'Readily available water (mm), FAO-56 Equation 83',
            'Ks': 'Stress coefficient, FAO-56 Eq. 84',
            'Ka': 'Actual crop coefficient, FAO-56 Eq. 80',
            'ETa': 'Actual evapotranspiration (mm), FAO-56 Eq. 80',
            'T': 'Actual plant transpiration (mm)',
            'DP': 'Deep percolation (mm), FAO-56 Eq. 88',
            #'Dinc': 'Depletion increment due to root growth (mm)',
            'Dr': 'Soil water depletion (mm), FAO-56 Eqs. 85 & 86',
            'fDr': 'Fractional root zone soil water depletion (mm/mm)',
            #'Drmax': 'Soil water depletion for max root depth (mm)',
            #'fDrmax': 'Fractional depletion for max root depth (mm/mm)',
            #'Db': 'Soil water depletion in the bottom layer (mm)',
            #'fDb': 'Fractional depletion in the bottom layer (mm/mm)',
            'Irrig': 'Depth of applied irrigation (mm)',
            'IrrLoss': 'Depth of irrigation loss due to inefficiency (mm)',
            'Rain': 'Depth of precipitation (mm)',
            'Runoff': 'Surface runoff (mm)',
        }
        
        columns = fields.keys()
        labels = fields.values()

        model_dataset = faoModel.odata[columns]  # This is a list of dictionaries with the model outputs
        columns = model_dataset.columns
        index = model_dataset.index  # This is a list of strings with the index (yyyy-ddd) for each record
        jsond = model_dataset.to_json(orient='records')  # Convert the dataset to JSON format
                      
        # Return the data as a dictionary of lists
        return jsond, index.values, sources.values, labels

    except Exception as e:
        globals.fms_logger.error(f"Error fetching field data: {str(e)}")
        return [], []




def fms_get_station_data(station_id, start_date, end_date):

    try:
        conn = get_db_connection("agrimet")
        if conn is None:
            return None

        # get station 
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        sql = "SELECT * FROM daily_station_data WHERE station = %s AND date BETWEEN %s AND %s ORDER BY date DESC"
        cursor.execute(sql, (station_id, start_date, end_date))
        rows = cursor.fetchall()

        if not rows:
            return None, None
        
    except psycopg2.Error as e:
        #globals.fms_logger.error(f"PostgreSQL error: {str(e)}")
        return None, None
    except Exception as e:
        #globals.fms_logger.error(f"Error fetching summary data for station {station_id}: {str(e)}")
        return None, None
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
            
    cols = [
        'station', 'date', 'et_alfalfa_in_day', 'et_grass_in_day', 'avg_tmp_f', 
        'min_tmp_f', 'max_tmp_f', 'precip_in_day', 'precip_water_yr', 
        'solar_langley_day', 'avg_hum_pct', 'gdds_50f', 'av_wspd_mph', 
        'av_wdir', 'windgst_mph', 'windrun_mi_day', 'avg_dew_f'
    ]

    return rows, cols

def fms_available_aquacrop_crops():
    #globals.fms_logger.info("Fetching available crops for simulation")
    #sys.path.append(AQUACROP_SOURCE_FOLDER)

    # This endpoint will return a list of available crops for simulation
    available_crops = list(crop_params.keys())

    # remove any crops containing the string 'GDD" from the list
    available_crops = [crop for crop in available_crops if "GDD" not in crop]

    # remove any crop contained in the exclusion list
    exclusion_list = ["Cotton", "PaddyRice", "Quinoa", "Sorghum", "SugarCane", "localpaddy", "Tef", "Cassava"]
    available_crops = [crop for crop in available_crops if not any(exclusion in crop for exclusion in exclusion_list)] 

    return available_crops

def fms_get_soil_water_chart_data(
        user_guid,
        field_id,
        agrimet_station,
        field_name,
        field_description,
        area_ac,
        year,
        current_crop,
        irrigation_type,
        soil_type,
        field_capacity,  # inches water/ft, float
        water_holding_capacity,  # inches water/ft, float
        permanent_wilting_point,  # inches water/ft, float
        management_allowable_depletion,
        emergence_date,   # datetime
        cover_over_10pct_date,
        cover_over_70pct_date,
        maturity_date,
        end_of_growing_season_date,
        root_depth_start,  # inches
        max_managed_root_depth,  # inches
        init_crop_coeff,
        full_cover_coeff,
        final_crop_coeff,
        current_date
    ):
    
    date = emergence_date
    dates = []
    
    while date <= end_of_growing_season_date and date <= current_date:
   
        rootzone_depth = fms_get_rootzone_depth(    # inches
            root_depth_start,
            max_managed_root_depth,
            emergence_date,
            cover_over_70pct_date,
            end_of_growing_season_date,
            current_date
            )
        
        soil_water_content = rootzone_depth * water_holding_capacity / INCHES_PER_FOOT  # inches water


        ETrs, ETos = fms_get_refET(current_date, tmaxf, tminf, rs, wind, et_type)  # short, tall ref ETs

        Kc = fms_get_crop_coefficients(
            init_crop_coeff,
            full_cover_coeff,
            final_crop_coeff,
            emergence_date,
            cover_over_10pct_date,
            cover_over_70pct_date,
            maturity_date,
            end_of_growing_season_date,
            current_date
            )
    
        ETcrop = ETrs * Kc  # inches/day

        pct_available_water = soil_water_content / (water_holding_capacity * rootzone_depth) * 100  # percentage  CHECK THIS CALCULATION
        if pct_available_water < 0:
            pct_available_water = 0

        # get the yield reduction factor based on available water and management allowable depletion
        water_stress_reduction_factor = fms_get_water_stress_reduction_factor(
            pct_available_water,
            management_allowable_depletion
            )
        
        dates.append(date)
        
        
        # Increment the date
        date += timedelta(days=1)


    return

def fms_get_rootzone_depth(
    root_depth_start,  # float
    max_managed_root_depth,  # float
    emergence_date,   # datetime
    cover_over_70pct_date,
    end_of_growing_season_date,
    current_date
    ):
    """
    Get root zone depth for a given day (units= inches).
    """
    if current_date < emergence_date or current_date > end_of_growing_season_date:
        return 0
    elif current_date < cover_over_70pct_date:
        # interpolate between emergence_date and cover_over_70pct_date
        days_since_emergence = (current_date - emergence_date).days
        depth = root_depth_start + days_since_emergence * (max_managed_root_depth - root_depth_start) / (cover_over_70pct_date - emergence_date).days
        return depth
    else:
        return max_managed_root_depth

def fms_get_crop_coefficients(
    init_crop_coeff,
    full_cover_coeff,
    final_crop_coeff,
    emergence_date,   # datetime
    cover_over_10pct_date,
    cover_over_70pct_date,
    maturity_date,
    end_of_growing_season_date,
    current_date
    ):
    """
    Get crop coefficient for a given day.
    """
    # interpolate the crop coefficients based on the provided dates
    if not emergence_date or not cover_over_10pct_date or not cover_over_70pct_date or not maturity_date or not end_of_growing_season_date:
        return {"error": "Missing required crop coefficient dates"}, 400
    if not init_crop_coeff or not full_cover_coeff or not final_crop_coeff:
        return {"error": "Missing required crop coefficients"}, 400

    if current_date < emergence_date or current_date > end_of_growing_season_date:
        return 0
    elif current_date < cover_over_10pct_date:
        return init_crop_coeff
    elif current_date < cover_over_70pct_date:
        # interpolate between init_crop_coeff and full_cover_coeff
        days_since_emergence = (current_date - cover_over_10pct_date).days
        coeff = init_crop_coeff + days_since_emergence * (full_cover_coeff - init_crop_coeff) / (cover_over_70pct_date - cover_over_10pct_date).days
        return coeff
    elif current_date < maturity_date:
        # interpolate between full_cover_coeff and final_crop_coeff
        return full_cover_coeff
    else:
        # interpolate between final_crop_coeff and the end of growing season
        days_since_maturity = (current_date - maturity_date).days
        coeff = full_cover_coeff - days_since_maturity * (full_cover_coeff - final_crop_coeff) / (end_of_growing_season_date - maturity_date).days
        return coeff
    
def fms_get_water_stress_reduction_factor(
    pct_available_water,
    management_allowed_depletion
    ):
    """
    Get the water stress reduction factor based on available water and management allowed depletion.
    """
    if pct_available_water > management_allowed_depletion:
        return 1.0
    else:
        return pct_available_water / management_allowed_depletion

"""
Simplified Penman-Monteith ET calculation function
Direct Python translation of the Fortran ETS subroutine
"""

def fms_get_refET( currentDate: datetime, tmaxf: float, 
        tminf: float, tavgf: float, rlangley: float, wrun: float, 
        tdewf: float, elev: float, latdeg: float) -> Tuple[float, float]:
    """
    Program development from "Penman-Monteith daily (24 hour) Reference Evapotranspiration Equations for Estimating ETo, ETr,
    and HS ETo with Daily Data" by Snyder, R.L., University of California Davis, and Eching, S., California Department of
    Water Resources. January 6, 2002, Revised February 2007. This document describes the implementation of the "ASCE
    Standardized Reference Evapotranspiration Equation", (ASCE-EWRI, 2004).
    Calculate reference evapotranspiration using ASCE standardized equations.
    Direct translation of the Fortran ETS subroutine from Agrimet
    (see https://www.usbr.gov/pn/agrimet/aginfo/ASCE-EWRI%20Standardized%20Equation%20for%20AgriMet.pdf).
    
    Args:
        currentDate: Current date
        tmaxf: Maximum daily air temperature (Fahrenheit)
        tminf: Minimum daily air temperature (Fahrenheit)
        tavgf: Average daily air temperature (Fahrenheit)
        rlangley: Observed solar radiation (Langleys/day)
        wrun: Total wind run at 2 meters (miles/day)
        tdewf: Mean dew point temperature (Fahrenheit)
        elev: Elevation of the station (meters)
        latdeg: Latitude of the station (degrees)
    
    Returns:
        Tuple of (ETrs, ETos) in inches
        ETrs: ASCE Standardized ET (Tall Crop Reference)
        ETos: ASCE Standardized ET (Short Crop Reference)
    """
    
    # Convert temperatures from Fahrenheit to Celsius
    tmax = 5.0 * (tmaxf - 32.0) / 9.0
    tmin = 5.0 * (tminf - 32.0) / 9.0
    tavg = 5.0 * (tavgf - 32.0) / 9.0
    tdew = 5.0 * (tdewf - 32.0) / 9.0
    
    # Convert wind run (miles/day) to average wind speed (m/s)
    ws_avg = wrun / 24.0 / 2.236936
    
    # Compute Julian Day of the Year (1-366)
    jday = currentDate.timetuple().tm_yday
    
    # Limit solar radiation and convert from langleys to MJ/m2/day
    if rlangley > 900.0:
        rlangley = 800.0
    rs = rlangley * 0.041855
    
    # Compute Extraterrestrial Radiation (Ra)
    PI = math.pi
    gsc = 0.082  # Solar constant
    ecc_cor = 1 + (0.033 * math.cos(2 * PI / 365 * jday))
    lat_rad = (PI * latdeg) / 180
    sun_dec = 0.409 * math.sin(2 * PI / 365 * jday - 1.39)
    sun_angle = math.acos(-math.tan(lat_rad) * math.tan(sun_dec))
    ra = (24 * 60 / PI * gsc * ecc_cor * 
          (sun_angle * math.sin(sun_dec) * math.sin(lat_rad) + 
           math.cos(lat_rad) * math.cos(sun_dec) * math.sin(sun_angle)))
    
    # Compute Net Radiation (Rn)
    rso = ra * (0.75 + 0.00002 * elev)
    rns = (1 - 0.23) * rs
    cloudf = (1.35 * rs / rso) - 0.35
    svp_tmax = 0.6108 * math.exp(17.27 * tmax / (tmax + 237.3))
    svp_tmin = 0.6108 * math.exp(17.27 * tmin / (tmin + 237.3))
    svp_tavg = 0.6108 * math.exp(17.27 * tavg / (tavg + 237.3))
    svp_tdew = 0.6108 * math.exp(17.27 * tdew / (tdew + 237.3))
    svp_avg = (svp_tmax + svp_tmin) / 2
    emis_sky = 0.34 - (0.14 * math.sqrt(svp_tdew))
    sb_const = 4.90e-9
    rnl = (-cloudf * emis_sky * sb_const * 
           (((tmax + 273.15)**4 + (tmin + 273.15)**4) / 2))
    rn = rns + rnl
    
    # Compute Mean Atmospheric Pressure
    atm_press = 101.3 * ((293 - 0.0065 * elev) / 293)**5.26
    
    # Compute Psychrometric Constant
    lhvap = 2.45
    psy_con = 0.00163 * (atm_press / lhvap)
    
    # Compute slope of Saturation Vapor Pressure Curve
    svp_slope = (4099 * svp_tavg) / ((tavg + 237.3)**2)
    
    # Compute ETrs (tall canopy reference ET)
    g = 0.0  # Soil heat flux
    radr = (0.408 * svp_slope * (rn - g)) / (svp_slope + psy_con * (1 + 0.38 * ws_avg))
    ar = ((1600 * psy_con) / (tavg + 273)) * ws_avg * (svp_avg - svp_tdew) / (svp_slope + psy_con * (1 + 0.38 * ws_avg))
    etrs = radr + ar
    
    # Compute ETos (short canopy reference ET)
    rado = (0.408 * svp_slope * (rn - g)) / (svp_slope + psy_con * (1 + 0.34 * ws_avg))
    ao = ((900 * psy_con) / (tavg + 273)) * ws_avg * (svp_avg - svp_tdew) / (svp_slope + psy_con * (1 + 0.34 * ws_avg))
    etos = rado + ao
    
    # Convert from mm to inches
    etrs = etrs / 25.4
    etos = etos / 25.4
    
    # Print calculation details (matching Fortran output)
    #_print_calculation_details(
    #    jday, elev, latdeg, lat_rad, tmaxf, tminf, tavgf, tdewf, rlangley, wrun,
    #    tmax, tmin, tavg, tdew, ws_avg, PI, gsc, ecc_cor, sun_dec, sun_angle,
    #    cloudf, emis_sky, sb_const, rs, ra, rso, rns, rn, rnl, svp_tmax, svp_tmin,
    #    svp_tavg, svp_tdew, svp_avg, svp_slope, atm_press, lhvap, psy_con, g,
    #    radr, ar, rado, ao, etrs, etos
    #)
    
    return etrs, etos



#def fms_get_crop_coefficients_dri(crop_name=None):
#    return None



def fms_run_simulation(input_data):
    if not input_data:
        return {"success": False, "message": "No model parameters provided"}
        
    model = input_data.get('model', None)
    
    if model is None:
        return {"success": False, "message": "Model not specified"}
    else:
        model = model.lower()

    try:
        if model == 'aquacrop':
            weather_file_path = get_filepath('tunis_climate.txt')
            model_os = AquaCropModel(
                sim_start_time=f"{1991}/10/01",
                sim_end_time=f"{1992}/05/30",
                weather_df=prepare_weather(weather_file_path),
                soil=Soil(soil_type='SandyLoam'),
                crop=Crop('Wheat', planting_date='10/01'),
                initial_water_content=InitialWaterContent(value=['FC']),
                )

            model_os.run_model(till_termination=True)
            model_results = model_os.get_simulation_results().head()
            # print(model_results)
            return {"success": True, "message": "Simulation run successfully.", "simData": model_results.to_dict(orient='records')}
        
        elif model == 'fao56':
           ok, resultData = run_pyfao56_simulation(input_data.get('parameters', {}))
           return { "success": ok, "message": "Simulation run successfully." if ok else "Simulation failed.", "results_data": resultData }
        
        else:
            return {"success": False, "message": f"Model '{model}' not supported"}
    except Exception as e:
        return {"success": False, "message": str(e)}



def run_pyfao56_simulation(model_parameters):
    """
       ########################################################################
       The cornE12FF2022.py module contains a function to setup and run pyfao56
       for the (fully irrigated) E12 plot in a 2022 corn field study at the
       Limited Irrigation Research Farm (LIRF) in Greeley, Colorado. Routines
       related to the SoilProfile classes were also tested.
       ########################################################################
    """
    import pyfao56 as fao
    import pyfao56.custom as custom
    import os
    import json
    from pathlib import Path
    
    '''
       Parameters
        ----------
        See Parameters class docstring for parameter definitions.
        Kcmini  : float, optional, default = 0.35
        Kcmmid  : float, optional, default = 1.15
        Kcmend  : float, optional, default = 0.60
        Kcbini  : float, optional, default = 0.15
        Kcbmid  : float, optional, default = 1.10
        Kcbend  : float, optional, default = 0.50
        Lini    : int  , optional, default = 25
        Ldev    : int  , optional, default = 50
        Lmid    : int  , optional, default = 50
        Lend    : int  , optional, default = 25
        hini    : float, optional, default = 0.010
        hmax    : float, optional, default = 1.20
        thetaFC : float, optional, default = 0.250
        thetaWP : float, optional, default = 0.100
        theta0  : float, optional, default = 0.100
        Zrini   : float, optional, default = 0.20
        Zrmax   : float, optional, default = 1.40
        pbase   : float, optional, default = 0.50
        Ze      : float, optional, default = 0.10
        REW     : float, optional, default = 8.0
        CN2     : int  , optional, default = 70
        comment : str  , optional, default = ''
        """
    '''
    globals.fms_logger.info("PAR")
    par = fao.Parameters(
        Kcmini = model_parameters['Kcmini'] if 'Kcmini' in model_parameters else 0.35,
        Kcmmid = model_parameters['Kcmmid'] if 'Kcmmid' in model_parameters else 1.15,
        Kcmend = model_parameters['Kcmend'] if 'Kcmend' in model_parameters else 0.60,
        Kcbini = model_parameters['Kcbini'] if 'Kcbini' in model_parameters else 0.15,
        Kcbmid = model_parameters['Kcbmid'] if 'Kcbmid' in model_parameters else 1.10,
        Kcbend = model_parameters['Kcbend'] if 'Kcbend' in model_parameters else 0.50,
        Lini    = model_parameters['Lini'] if 'Lini' in model_parameters else 25,
        Ldev    = model_parameters['Ldev'] if 'Ldev' in model_parameters else 50,
        Lmid    = model_parameters['Lmid'] if 'Lmid' in model_parameters else 50,
        Lend    = model_parameters['Lend'] if 'Lend' in model_parameters else 25,
        hini    = model_parameters['hini'] if 'hini' in model_parameters else 0.010,
        hmax    = model_parameters['hmax'] if 'hmax' in model_parameters else 1.20,
        thetaFC = model_parameters['thetaFC'] if 'thetaFC' in model_parameters else 0.250,
        thetaWP = model_parameters['thetaWP'] if 'thetaWP' in model_parameters else 0.100,
        theta0  = model_parameters['theta0'] if 'theta0' in model_parameters else 0.100,
        Zrini   = model_parameters['Zrini'] if 'Zrini' in model_parameters else 0.20,
        Zrmax   = model_parameters['Zrmax'] if 'Zrmax' in model_parameters else 1.40,
        pbase   = model_parameters['pbase'] if 'pbase' in model_parameters else 0.50,
        Ze      = model_parameters['Ze'] if 'Ze' in model_parameters else 0.10,
        REW     = model_parameters['REW'] if 'REW' in model_parameters else 8.0,
        CN2     = model_parameters['CN2'] if 'CN2' in model_parameters else 70,
    )

    # Get the module directory
    #module_dir = os.path.dirname(os.path.abspath(__file__))
    # get directory where 'agwater.par', 'agwater.wth', 'agwater.irr', 'agwater.sol', and 'agwater.upd' files are located
    #path = Path(module_dir).parent / 'fms' / 'pyFAO56'
    #globals.fms_logger.info(f"Running pyfao56 simulation with files from: {path}")
    # Specify the model parameters from parameters file
    #par_file = os.path.join(path, 'agwater.par')
    #par.loadfile(par_file)
    
    # WEATHER DATA
    #wth_file = os.path.join(path, 'agwater.wth')
    #wth = fao.Weather(wth_file)
    globals.fms_logger.info("WTH")
    wth = AgrimetWeather(comment = 'agwater')  
    wth.customload(input_data = model_parameters)    # self,rfcrp='S',usefc=True, input_data=None
    
    wthStartDate = wth.wdata.index[0]   # YYYY-DDD format
    wthEndDate = wth.wdata.index[-1]
    globals.fms_logger.info(f"Weather data loaded for FAO-56 model from {wthStartDate} to {wthEndDate} (current date: {datetime.now().date().strftime('%Y-%m-%d')})")

    # IRRIGATION EVENTS
    # Specify the irrigation schedule from irrigation file
    #irr_file = os.path.join(path, 'agwater.irr')
    #irr = fao.Irrigation(irr_file)
    
    irrigation_events = model_parameters.get('irrigation_events', [])
    airr = None
    irr = None
    if len(irrigation_events) == 0:
        globals.fms_logger.warning("No irrigation events provided in model parameters. Assuming autoIrrigation.")
        # AutoIrrigation setup
        airr = fao.AutoIrrigate()
        
        # Add one (or more) autoirrigation parameter set(s): airr.addset('2018-108','2018-250',mad=0.4)
        # Instantiate a Model class with autoirrigation enabled: mdl = fao.Model('2018-108','2018-303', par, wth, autoirr=airr)
    else:
        globals.fms_logger.info("IRR")
        irr = fao.Irrigation(comment = 'agwater')
        for event in irrigation_events:
            year = event.get('year')
            doy = event.get('doy')
            depth = event.get('depth')
            efficiency = event.get('efficiency', 1.0)
            irr.addevent(year, doy, depth, efficiency)
            #irr.addevent(2019, 172, 20.2, 1.00)

    globals.fms_logger.info("SOL")
    # Use AgWaterSoil class to customload soil profile information
    soil_layers = model_parameters.get('soil_layers', [])
    
    globals.fms_logger.info(f"soil_layers: {soil_layers}")
    sol = AgWaterSoilProfile(comment = 'agwater')
    sol.customload(soil_layers)  #depths,thetaFC,thetaWP,thetaIN)    
    
    
    
    #sol.savefile(os.path.join(path, 'agwater.sol'))

    # Specify Kcb from overhead canopy images via an update file
    #Year-DOY    Kcb      h     fc
    #2022-125 0.1500    NaN    NaN
    #2022-126 0.1513    NaN    NaN
    #2022-127 0.1525    NaN    NaN
    #2022-128 0.1538    NaN    NaN
    # columns - ['Kcb','h','fc']
    #        Kcb - Basal crop coefficient (Kcb)
    #        h   - Plant height (h, m)
    #        fc  - Crop cover (fc, m)
    #    upd_file = os.path.join(path, 'agwater.upd')
    #    upd = fao.Update(upd_file)
    update_data = model_parameters.get('update_data', [])
    if update_data is not None and len(update_data) > 0:
        upd = AgWaterUpdate(comment = 'agwater')
        globals.fms_logger.info(f"UPD: update_data: {update_data}")
        upd.customload(update_data)  # columns - ['Kcb','h','fc']
    else:
        upd = None
        
    globals.fms_logger.info(f"Zrmax: {par.Zrmax}")
    globals.fms_logger.info(f"layer 0 depth: {sol.sdata.index[0]}")

    ##########################################################################################
    # Run the model with Update and SoilProfile classes
    # cons_p=True is used to conserve the soil water content at the end of the simulation
    # aq_Ks=True uses curvilinear crop coefficients, False=linear
    ##########################################################################################
    globals.fms_logger.info("MDL")
    # convert start_date, end_date from 'YYYY-MM-DD' to 'YYYY-DDD' format
    #start_date = model_parameters.get('start_date', None)
    #end_date = model_parameters.get('end_date', None)
    #if start_date is None or end_date is None:
    #    return {"success": False, "message": "Start date and end date must be provided in 'YYYY-MM-DD' format."}

    #try:
    #    start_date = datetime.strptime(start_date, "%Y-%m-%d").strftime("%Y-%j")
    #    end_date = datetime.strptime(end_date, "%Y-%m-%d").strftime("%Y-%j")
    #except ValueError as e:
    #    return {"success": False, "message": f"Invalid date format: {str(e)}"}
    
    globals.fms_logger.info(f"Running pyfao56 simulation from {wthStartDate} to {wthEndDate}")


    mdl_all = fao.Model(wthStartDate, wthEndDate, par, wth, irr=irr,
                        sol=sol, upd=upd, aq_Ks=True, cons_p=True)
    mdl_all.run()
    odata = mdl_all.odata.iloc[:,:-4]
    odata = odata.reset_index(drop=True).drop_duplicates()
    #cnames = odata.columns.tolist()
    odata = odata.to_dict(orient='records')
    swbdata = mdl_all.swbdata
    
    colInfos = {
        "Year": {"label": "4-digit year (yyyy)", "categories": ["env", "crop", "soil"], "units": "years"},
        "DOY": {"label": "Day of year (ddd)", "categories": ["env", "crop", "soil"], "units": ""},
        "DOW": {"label": "Day of week", "categories": ["env", "crop", "soil"], "units": ""},
        "Date": {"label": "Month/Day/Year (mm/dd/yy)", "categories": ["env", "crop", "soil"], "units": ""},
        "ETref": {"label": "Daily reference evapotranspiration", "categories": ["env", "crop", "soil"], "units": "mm"},
        "Kcm": {"label": "Single (mean) crop coefficient, FAO-56 Eq. 56", "categories": ["crop"], "units": ""},
        "ETcm": {"label": "Single (mean) non-stressed ET, FAO-56 Eq. 56", "categories": ["crop"], "units": "mm"},
        "tKcb": {"label": "Basal crop coefficient, trapezoidal from FAO-56", "categories": ["crop"], "units": ""},
        "Kcb": {"label": "Basal crop coefficient, considering updates", "categories": ["crop"], "units": ""},
        "ETcb": {"label": "Basal evapotranspiration", "categories": ["crop"], "units": "mm"},
        "h": {"label": "Plant height", "categories": ["crop"], "units": "m"},
        "Kcmax": {"label": "Maximum crop coefficient, FAO-56 Eq. 72", "categories": ["crop"], "units": ""},
        "ETmax": {"label": "Maximum evapotranspiration", "categories": ["crop"], "units": "mm"},
        "fc": {"label": "Canopy cover fraction, FAO-56 Eq. 76", "categories": ["crop"], "units": ""},
        "fw": {"label": "Fraction soil surface wetted, FAO-56 Table 20", "categories": ["crop", "soil"], "units": ""},
        "few": {"label": "Exposed & wetted soil fraction, FAO-56 Eq. 75", "categories": ["crop", "soil"], "units": ""},
        "De": {"label": "Cumulative depth of evaporation, FAO-56 Eqs. 77&78", "categories": ["env", "crop", "soil"], "units": "mm"},
        "Kr": {"label": "Evaporation reduction coefficient, FAO-56 Eq. 74", "categories": ["env", "crop", "soil"],"units": ""},
        "Ke": {"label": "Evaporation coefficient, FAO-56 Eq. 71", "categories": ["env", "crop", "soil"], "units": ""},
        "Kc": {"label": "Dual non-stressed crop coefficient, FAO-56 Eq. 69", "categories": ["crop"], "units": ""},
        "ETc": {"label": "Dual non-stressed ET, FAO-56 Eq. 69", "categories": ["crop"], "units": "mm"},
        "TAW": {"label": "Total available water, FAO-56 Eq. 82", "categories": ["crop", "soil"], "units": "mm"},
        "TAWrmax": {"label": "Total available water for max root depth", "categories": ["soil"], "units": "mm"},
        "TAWb": {"label": "Total available water in bottom layer", "categories": ["soil"], "units": "mm"},
        "Zr": {"label": "Root depth (m), FAO-56 page 279", "categories": ["crop", "soil"], "units": "m"},
        "p": {"label": "Fraction depleted TAW, FAO-56 p162 and Table 22", "categories": ["soil"],"units": ""},
        "RAW": {"label": "Readily available water, FAO-56 Equation 83","categories": ["soil"],"units": "mm"},
        "Ks": {"label": "Stress coefficient, FAO-56 Eq. 84", "categories": ["crop"],"units": ""},
        "Ka": {"label": "Actual crop coefficient, FAO-56 Eq. 80", "categories": ["crop"], "units": ""},
        "ETa": {"label": "Actual evapotranspiration, FAO-56 Eq. 80", "categories": ["crop"], "units": "mm"},
        "T": {"label": "Actual plant transpiration", "categories": ["crop"], "units": "mm"},
        "DP": {"label": "Deep percolation, FAO-56 Eq. 88", "categories": ["soil"], "units": "mm"},
        "Dinc": {"label": "Depletion increment due to root growth", "categories": ["soil"], "units": "mm"},
        "Dr": {"label": "Soil water depletion, FAO-56 Eqs. 85 & 86", "categories": ["soil"], "units": "mm"},
        "fDr": {"label": "Fractional root zone soil water depletion", "categories": ["soil"], "units": "mm/mm"},
        "Db": {"label": "Soil water depletion in the bottom layer", "categories": ["soil"], "units": "mm"},
        "fDb": {"label": "Fractional depletion in the bottom layer", "categories": ["soil"], "units": "mm/mm"},
        "Ksend": {"label": "Stress coefficient, timestep end, FAO-56, Eq. 84", "categories": ["crop"], "units": ""},
        "Irrig": {"label": "Depth of applied irrigation", "categories": ["env", "crop", "soil"], "units": "mm"},
        "IrrLoss": {"label": "Depth of irrigation loss due to inefficiency", "categories": ["env", "crop", "soil"], "units": "mm"},
        "Rain": {"label": "Depth of precipitation", "categories": ["env", "crop", "soil"], "units": "mm"},
        "Runoff": {"label": "Surface runoff", "categories": ["env", "crop", "soil"], "units": "mm"}
    }

    globals.fms_logger.info(f"pyfao56 simulation completed successfully. Output data: {swbdata}")
    return True, {"output_column_defs": colInfos, "output_data": odata, "swb_data": swbdata}

'''

def fms_copy_sqlite_to_postgres():
    """
    Copy all tables and data from the SQLite 'fms' database to a PostgreSQL database.

        Args:
            sqlite_db_path (str): Path to the SQLite database file.
            postgres_conn_params (dict): Dictionary with keys: dbname, user, password, host, port.

        Returns:
            (bool, str): Success status and message.
        """
    import psycopg2.extras
    
    postgres_conn_params = {
        'dbname': 'AgWater',
        'user': 'agwater',
        'password': '*agwater!',
        'host': 'localhost',
        'port': 5433,
    }

    try:
        # Connect to SQLite
        sqlite_conn = sqlite3.connect("d:/Websites/AgWaterAPI/sqliteDBs/agwater.db")
        sqlite_cursor = sqlite_conn.cursor()

        # Connect to Postgres
        pg_conn = psycopg2.connect(**postgres_conn_params)
        pg_cursor = pg_conn.cursor()

        # Get all table names from SQLite
        sqlite_cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in sqlite_cursor.fetchall()]
        tables = ['articles','llm_ratings','llm_sources']
        for table in tables:  # Skip the first table (usually 'sqlite_sequence')
            # Get schema from SQLite
            sqlite_cursor.execute(f"PRAGMA table_info({table});")
            columns = sqlite_cursor.fetchall()
            col_names = [col[1] for col in columns]
            col_types = [col[2] for col in columns]

            # Build CREATE TABLE statement for Postgres
            type_map = {
                "INTEGER": "INTEGER",
                "REAL": "DOUBLE PRECISION",
                "TEXT": "TEXT",
                "BOOLEAN": "BOOLEAN",
                "DATETIME": "TIMESTAMP",
                "BLOB": "BYTEA"
            }
            pg_columns = []
            for name, typ in zip(col_names, col_types):
                pg_type = type_map.get(typ.upper(), "TEXT")
                pg_columns.append(f'"{name}" {pg_type}')
            create_stmt = f'CREATE TABLE IF NOT EXISTS "{table}" ({", ".join(pg_columns)});'
            pg_cursor.execute(create_stmt)

            # Copy data
            sqlite_cursor.execute(f"SELECT * FROM {table};")
            rows = sqlite_cursor.fetchall()
            if rows:
                placeholders = ','.join(['%s'] * len(col_names))
                col_names_quoted = [f'"{c}"' for c in col_names]
                insert_stmt = 'INSERT INTO "{}" ({}) VALUES ({})'.format(
                    table, ",".join(col_names_quoted), placeholders
                )
                psycopg2.extras.execute_batch(pg_cursor, insert_stmt, rows)

        pg_conn.commit()
        sqlite_conn.close()
        pg_cursor.close()
        pg_conn.close()
        return True, "Database copied successfully."
    
    except Exception as e:
        return False, f"Error copying database: {str(e)}"

'''


if __name__ == "__main__":
    
    '''
    user_guid = "e566caa1-0527-4b4e-9be3-c0b2321980ad"
    field_id = "ORx_101843"
    agrimet_station = "crvo"
    field_name = "Field 1"
    field_description = ""
    area_ac = 163.78743384576916
    year = 2025
    current_crop = ""
    irrigation_type = ""
    soil_type = ""
    field_capacity = 0
    water_holding_capacity = 0
    management_allowable_depletion = 0.5
    emergence_date = "2025-03-15"
    root_depth_start = 10
    max_managed_root_depth = 40
    init_crop_coeff = 0.1
    final_crop_coeff = 0.9
    geometry = "{\"type\":\"Polygon\",\"coordinates\":[[[-123.244217807375,44.5747655686329],[-123.244915480898,44.5745677499117],[-123.24606060924,44.5742472789269],[-123.246264379195,44.5741137317823],[-123.24626391509,44.5740842238071],[-123.246529733939,44.5739957037604],[-123.246462266782,44.5734061604982],[-123.246376796255,44.5725702463136],[-123.246388898546,44.5720895801702],[-123.246450010197,44.5718430559747],[-123.24660174173,44.5716448248503],[-123.246680078327,44.5714629021356],[-123.246786402592,44.571216297553],[-123.247146069828,44.5688801096384],[-123.247288677811,44.5688462451821],[-123.247843266807,44.5686430564483],[-123.248160175087,44.5683834251945],[-123.248144331719,44.5681802333706],[-123.24711438538,44.5681237885596],[-123.24703518051,44.5657418749423],[-123.246833679886,44.5656947780688],[-123.245276353439,44.5652451552694],[-123.245260516621,44.5642065570177],[-123.246765822153,44.5643871883487],[-123.247066882012,44.5645452370601],[-123.247415477684,44.5646355512154],[-123.248239434902,44.5647258668586],[-123.248794019225,44.5648952047075],[-123.2499031918,44.5649629420191],[-123.250331016654,44.564748450312],[-123.250742995132,44.5646920050284],[-123.251868007671,44.5648839221542],[-123.251963079563,44.5649629455963],[-123.253753588901,44.5657306004623],[-123.254273495987,44.566364693406],[-123.254133862695,44.5672094308084],[-123.254355693497,44.5675368009188],[-123.254450760651,44.5681125149853],[-123.254007083778,44.5691510434369],[-123.253991236069,44.5693090784946],[-123.253753546474,44.5705507692233],[-123.252755279279,44.5721310642376],[-123.251899625841,44.573101795255],[-123.250394314111,44.5741740936693],[-123.247130163586,44.5757994314971],[-123.241418071215,44.5774743438897],[-123.241412473431,44.577246038349],[-123.24141624274,44.5768339829228],[-123.241455881687,44.5754888930999],[-123.242418668078,44.575490413419],[-123.242546509696,44.575490614846],[-123.243485744463,44.5750093293247],[-123.244217807375,44.5747655686329]]]}"
    '''

    #result = fms_get_station_data('crvo', '2025-03-01', '2025-03-31')
    #print(result)
    
    result = fms_get_user_field_data2(5, 'crvo', 'loam', 'cttn', '2025-03-01', '2025-03-31')
    print(result)
    


    '''
    result = fms_add_user_field(
        user_guid,
        field_id,
        field_name,
        field_description,
        agrimet_station,
        area_ac,
        year,
        current_crop,
        irrigation_type,
        soil_type,
        field_capacity,
        water_holding_capacity,
        management_allowable_depletion,
        emergence_date,
        cover_over_10pct_date,
        cover_over_70pct_date,
        maturity_date,
        end_of_growing_season_date,
        root_depth_start,
        max_managed_root_depth,
        init_crop_coeff,
        final_crop_coeff,
        geometry)
    '''


    #result = fms_get_user_fields("e566caa1-0527-4b4e-9be3-c0b2321980ad")
    #print(result)
