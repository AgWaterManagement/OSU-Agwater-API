import os
#import pyogrio
import geopandas as gpd
import pandas as pd
import numpy as np
import globals
#import psycopg2
import json
from netCDF4 import Dataset

# Parquet files for wetland statistics
#WOTUS_WETLANDS_PARQUET = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\parquet\\wetlands\\All_States_WOTUS_Wetlands.parquet'
WOTUS_WETLANDS_REDUCED_PARQUET = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\parquet\\wetlands_reduced\\All_States_WOTUS_Wetlands_reduced.parquet'
WOTUS_STREAMS_PARQUET = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\parquet\\streams\\All_States_NHD_Flowlines.parquet'

# netCDF files for ET and percipitation data at a specific lat-lon location. Provides the long term average monthly values,
# and the twelve grids represent the twelve months of the year.
WOTUS_POTENTIAL_ET_NETCDF = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\climate\\pet_1995-2025.nc'
WOTUS_ACTUAL_ET_NETCDF = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\climate\\aet_2000-2018.nc'
WOTUS_PR_NETCDF = 'D:\\Websites\\AgWaterAPI\\WOTUS\\Data\\climate\\pr_1995-2025.nc'


def retrieve_wotus_data(columns: list[str] = None, filters: list[list[str]] = None, data_type: str='streams') -> pd.DataFrame:
    """
    Retrieve WOTUS stream data from the database and return it in a structured format
    to be used by the API endpoint and displayed by a React frontend.
    Uses Pandas to read Parquet file.

    Arguments:
        columns (list[str]): A list of the columns to retrieve from the WOTUS streams dataset.
        filters (list[tuple] or list[list[tuple]]): A list of filter conditions to apply to the dataset.
                The filters can be a list of tuples for simple AND conditions (e.g., [('StreamOrder', '<=', 3), ('TotDASqkm', '>', 100)])
                while each list of conditions in a lists of tuples will be treated as OR conditions (e.g., [[('StreamOrder', '<=', 3), ('TotDASqkm', '>', 100)], [('StreamOrder', '<=', 2), ('TotDASqkm', '>', 200)]]).
        data_type (str): The type of WOTUS data to retrieve. Options are 'streams' or 'wetlands'. Defaults to 'streams'.

    Returns:
        data (pd.DataFrame): DataFrame containing the retrieved WOTUS stream data.
    """
    globals.wotus_logger.info(f" - retrieve_wotus_data: Retrieving WOTUS {data_type} data using Pandas")
    #print(" - retrieve_wotus_data: Retrieving WOTUS data using Pandas")

    # Determine which Parquet file to read based on the data_type argument
    if data_type == 'wetlands':
        parquet_file = WOTUS_WETLANDS_REDUCED_PARQUET
    elif data_type == 'streams':
        parquet_file = WOTUS_STREAMS_PARQUET
    else:
        raise ValueError("Invalid data_type specified. Must be 'streams' or 'wetlands'.")
    
    globals.wotus_logger.info(f" - retrieve_wotus_data: Reading Parquet file from: {parquet_file}")
    #print(f" - retrieve_wotus_data: Reading columns: {columns}")

    # If an empty list is passed for either the columns or filters, set them to None
    if columns == []:
        columns = None
    if filters == []:
        filters = None

    globals.wotus_logger.info(f" - retrieve_wotus_data: Applying filters: {filters}")
    #start_time = pd.Timestamp.now()
    wotus_data = pd.read_parquet(parquet_file, columns=columns, filters=filters)
    #end_time = pd.Timestamp.now()
    #duration = (end_time - start_time).total_seconds()

    #globals.wotus_logger.info(f" - retrieve_wotus_data: Columns: {wotus_data.columns.tolist()}")
    globals.wotus_logger.info(f" - retrieve_wotus_data: WOTUS {data_type} data retrieved: {wotus_data.shape[0]} records")
    globals.wotus_logger.info(f" - retrieve_wotus_data: Data preview:\n{wotus_data.head()}")

    #print(f" - retrieve_wotus_data: WOTUS data retrieved: {wotus_data.shape[0]} records in {duration:.2f} seconds")
    return wotus_data


def wotus_continuous_us_stats(stream_columns: list[str] = ['State', 'lengthkm'], stream_filters: list[list[tuple]] = None, wetlands_columns: list[str] = ['State', 'ACRES'], wetlands_filters: list[list[tuple]] = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    This function computes state-level WOTUS statistics for all states in the Continuous United States (CONUS) based
    on the specified protected stream filters.

    The returned data includes both stream and wetland statistics, and the data can then be displayed on a map or used
    for further analysis.

    Arguments:
        stream_columns (list[str], optional): A list of columns to retrieve from the WOTUS stream datasets. If no extra columns
            are specified, then only the default columns of 'State' and 'lengthkm' will be returned.
        stream_filters (list[list[tuple]], optional): A list of filter conditions to apply to the WOTUS stream datasets.
        wetland_columns (list[str], optional): A list of columns to retrieve from the WOTUS wetlands datasets. If no extra columns
            are specified, then only the default columns of 'State' and 'ACRES' will be returned.
        wetlands_filters (list[list[tuple]], optional): A list of filter conditions to apply to the WOTUS wetlands datasets.

    Returns:
        tuple: A tuple containing state-level WOTUS statistics dataframes for streams and wetlands.
    """
    # Since we are only interested in calculating the state-level statistics, we can limit
    # the columns we read from the Parquet files to just those needed for the calculations.
    # In this case, lengthkm is needed for streams, and ACRES is needed for wetlands.

    globals.wotus_logger.info(" - wotus_continuous_us_stats: Starting WOTUS CONUS statistics calculation for streams and wetlands")

    #print(" - Retrieving wetlands data for all states with filters")
    globals.wotus_logger.info(" - wotus_continuous_us_stats: Retrieving wetlands data for all states with filters")
    
    start = pd.Timestamp.now()
    wetlands_data = retrieve_wotus_data(columns=wetlands_columns, filters=wetlands_filters, data_type='wetlands')
    #print(wetlands_data.head())

    # With the data retrieved, we can now calculate state-level statistics on the extent of protected wetlands.
    #print(" - Calculating state-level wetland statistics")
    # Calculate the total protected wetland over the entire dataset and store it with State value of 'ALL'
    wetland_stats = wetlands_data.groupby('State')['ACRES'].sum().reset_index().rename(columns={'ACRES': 'Protected_Wetland_Acres'})
    # Insert a new row for the total across all states using loc
    wetland_stats.loc[len(wetland_stats)] = ['CONUS', wetlands_data['ACRES'].sum()]
    #print(wetland_stats.head())
    
    end = pd.Timestamp.now()
    wetland_stats_duration = (end - start).total_seconds()
    #print(f" - Total time to retrieve data and calculate wetland stats: {wetland_stats_duration:.2f} seconds")

    #print(" - Retrieving stream data for all states with filters")
    globals.wotus_logger.info(" - wotus_continuous_us_stats: Retrieving stream data for all states with filters")
    start = pd.Timestamp.now()
    stream_data = retrieve_wotus_data(columns=stream_columns, filters=stream_filters, data_type='streams')

    # With the data retrieved, we can now calculate state-level statistics on the extent of protected streams.
    #print(" - Calculating state-level stream statistics")

    stream_stats = stream_data.groupby('State')['lengthkm'].sum().reset_index().rename(columns={'lengthkm': 'Protected_Stream_Length_km'})
    # Insert a new row for the total across all states
    stream_stats.loc[len(stream_stats)] = ['CONUS', stream_data['lengthkm'].sum()]
    end = pd.Timestamp.now()
    stream_stats_duration = (end - start).total_seconds()

    #print(f" - Total time to retrieve data and calculate stream stats: {stream_stats_duration:.2f} seconds")

    #print(f" - Total WOTUS Statistics Calculation Duration: {wetland_stats_duration + stream_stats_duration:.2f} seconds") 
    globals.wotus_logger.info(f" - wotus_continuous_us_stats: Total WOTUS Statistics Calculation Duration: {wetland_stats_duration + stream_stats_duration:.2f} seconds")

    return stream_stats, wetland_stats


def retrieve_wotus_geospatial_data():
    """
    Retrieve WOTUS geospatial data using GeoPandas to be mapped in the frontend React application using Leaflet.
    """
    pass


def get_variable_at_latlon(netCDF_file, variable_name, target_lat, target_lon):
    """
    This helper function retrieves the value of a variable from a NetCDF file at the closest lat/lon point.

    Parameters:
        netCDF_file (str): Path to the NetCDF file.
        variable_name (str): Name of the variable to extract.
        target_lat (float): Target latitude.
        target_lon (float): Target longitude.

    Returns:
        dict: Contains the value, nearest lat/lon, and indices.
    """
    try:
        # Open NetCDF file
        ds = Dataset(netCDF_file, 'r')

        # Read latitude and longitude arrays
        latitudes = ds.variables['latitude'][:] if 'latitude' in ds.variables else ds.variables['lat'][:]
        longitudes = ds.variables['longitude'][:] if 'longitude' in ds.variables else ds.variables['lon'][:]

        # Handle longitude wrap-around (e.g., -180 to 180 vs 0 to 360)
        if np.any(longitudes > 180) and target_lon < 0:
            target_lon += 360
        elif np.any(longitudes < 0) and target_lon > 180:
            target_lon -= 360

        # Find nearest indices
        lat_idx = np.abs(latitudes - target_lat).argmin()
        lon_idx = np.abs(longitudes - target_lon).argmin()

        # Extract variable into a NumPy array
        var_data = ds.variables[variable_name][:]
        
        # Handle time dimension if present
        if var_data.ndim == 3:  # (time, lat, lon)
            value = var_data[:, lat_idx, lon_idx]  # all times
        elif var_data.ndim == 2:  # (lat, lon)
            value = var_data[lat_idx, lon_idx]
        else:
            globals.wotus_logger.info(" - get_variable_at_latlon: Unsupported variable dimensions.")

        # Close dataset
        ds.close()

        # return {
        #     "value": value,
        #     "nearest_lat": float(latitudes[lat_idx]),
        #     "nearest_lon": float(longitudes[lon_idx]),
        #     "lat_index": lat_idx,
        #     "lon_index": lon_idx
        # }
        globals.wotus_logger.info(f" - get_variable_at_latlon: Retrieved value for variable '{variable_name}' at lat={target_lat}, lon={target_lon}: {value}")

        return value.tolist()   # Convert the NumPy array into a Python list

    except FileNotFoundError:
        globals.wotus_logger.info(f" - get_variable_at_latlon: NetCDF file '{netCDF_file}' not found.")
    except KeyError:
        globals.wotus_logger.info(f" - get_variable_at_latlon: Variable '{variable_name}' not found in the NetCDF file.")
    except Exception as e:
        globals.wotus_logger.info(f" - get_variable_at_latlon: Error reading NetCDF file: {e}")


def retrieve_wotus_et_precipitation(lat: float, lon: float) -> dict[list, list]:
    """
    This function retrieves evapotranspiration (ET) and precipitation data for a given latitude and longitude
    from the WotUS climate netCDF files.

    Arguments:
        lat (float): Latitude of the location to retrieve data for.
        lon (float): Longitude of the location to retrieve data for.

    Returns:
        data (dict): A dictionary containing the ET and precipitation data for the specified location.
    """
    globals.wotus_logger.info(f" - retrieve_wotus_et_precipitation: Retrieving ET and Percipitation data for location lat={lat}, lon={lon}")

    # First, retrieve the percipitation data for the specified location using netCDF
    # Use the get_variable_at_latlon function
    precipitation = get_variable_at_latlon(WOTUS_PR_NETCDF, "precipitation_amount_monthly_mean_climatology", lat, lon)
    globals.wotus_logger.info(f" - retrieve_wotus_et_precipitation: Retrieved precipitation data for location lat={lat}, lon={lon}: {precipitation}")

    potential_et = get_variable_at_latlon(WOTUS_POTENTIAL_ET_NETCDF, "potential_evapotranspiration_monthly_mean_climatology", lat, lon)
    globals.wotus_logger.info(f" - retrieve_wotus_et_precipitation: Retrieved potential evapotranspiration data for location lat={lat}, lon={lon}: {potential_et}")

    actual_et = get_variable_at_latlon(WOTUS_ACTUAL_ET_NETCDF, "AET", lat, lon)
    globals.wotus_logger.info(f" - retrieve_wotus_et_precipitation: Retrieved actual evapotranspiration data for location lat={lat}, lon={lon}: {actual_et}")


    # With the data retrieved, return the data as a JSON dictionary.
    return {"Potential_ET": potential_et, "Actual_ET": actual_et, "Precipitation": precipitation}


if __name__ == "__main__":
    # Testing the retrieve_wotus_data function independently

    # The columns to read from the Parquet file CAN be specified to optimize performance.
    #columns = ['ATTRIBUTE', 'WETLAND_TYPE', 'ACRES', 'StreamOrder', 'State', 'Near_FID', 'Near_Dist', 'Near_Order', 'Near_TotDASqkm', 'HUC12', 'HUCFlag']
    
    # Filters are ordered as a list of lists, where each inner list represents an AND condition
    # and the outer list represents OR conditions between those sets. This is an important detail to keep in mind.
    #filters = [[('Near_Order', '<=', 3), ('Near1_Dist', '<=', 5), ('Near2_Dist', '<=', 10), ('Near3_Dist', '<=', 15)]]

    # A stream reach is "protected" if:
    # (StreamOrder >= X) OR (TOTAL_UPSTREAM_DRAINAGE_AREA > Y), where X and Y are user-defined thresholds (e.g., X=3, Y=100)

    # A wetland is considered "protected" if:
    # ('Near_FID', 'in', [Protected_Stream_FIDs]) AND ('Near_Dist', '<=', Z) AND ('WETLAND_TYPE', 'in', [specified wetlands])
    #  AND ('Human_Impacted', '==', A) AND ('Hydrologic_Regime', 'in', [specified regimes])
    # where Z is a user-defined distance threshold (e.g., Z=150 meters) and A is a boolean indicating whether to include only human-impacted wetlands.
    
    # Filter 1: Wetland Class
    # The ATTRIBUTE field contains the NWI code attributes for the wetlands. The first letter of
    # the ATTRIBUTE code indicates the wetland class. These codes are as follows:
    #   'M' = Marine, 'E' = Estuarine, 'R' = Riverine, 'L' = Lacustrine, 'P' = Palustrine
    # The classes of Marine and Estuarine wetlands are typically considered for protection by default based on their
    # proximity to the coastline, as opposed to streams. As such, by default, we will focus on the Riverine, Lacustrine, and Palustrine wetlands.
    
    # IMPORTANT: The pandas.read_parquet function does not support filtering by a single character pattern match (e.g., 'like' operator).
    # Therefore, once the data is retrieved, further filtering by wetland class may need to be applied in code to the resulting dataframe
    # using regex.
    # Examples of filtering by wetland class:
    # regex_pattern = '^(R|L|P)'  # Keep only Riverine, Lacustrine, Palustrine wetlands
    # data = data[data['ATTRIBUTE'].str.contains(regex_pattern, na=False)]
    #regex_pattern = '^(R|L|P)'  # Keep only Riverine, Lacustrine, Palustrine wetlands. To be applied after data retrieval.
    #regex_pattern = '^(M|E)'  # Keep only Marine and Estuarine wetlands. To be applied after data retrieval.


    # Filter 2: Wetland Type
    # The WETLAND_TYPE field contains descriptive types for the wetlands stored as strings. The intent is that
    # users can specify a list of wetland types to include in the results.
    # The wetland types include:
    #    'Estuarine and Marine Deepwater'
    #    'Estuarine and Marine Wetland'
    #    'Freshwater Emergent Wetland'
    #    'Freshwater Forested/Shrub Wetland'
    #    'Freshwater Pond'
    #    'Lake'
    #    'Other'
    #    'Riverine'
    # Example filter to include only Freshwater wetlands:
    # filters.append([('WETLAND_TYPE', 'in', ['Freshwater Emergent Wetland', 'Freshwater Forested/Shrub Wetland', 'Freshwater Pond'])])

    # Filter 3: Human Impacted
    # In ATTRIBUTE field, if the wetland's NWI code contains any of the following characters, we consider it
    # to be sufficiently 'artificial' or 'human-impacted' that it does not meet the definition of a wetland
    # that federal agencies have established. These characters are:
    #    'h' = diked/impounded
    #    's' = spoil
    #    'K' = artificially flooded
    #    'x' = excavated
    # Therefore, we can filter out wetlands that contain any of these characters in their ATTRIBUTE code.
    # IMPORTANT: Capitalization matters in this case, as 'K' is different from 'k'.

    # Filter 4: Classes Unlikely to be Protected
    # Not all wetlands will actually meet the definition of “wetland” (as unintuitive as that statement sounds).
    # Past work has established that we should remove wetlands if their ATTRIBUTE code contains any of the following strings:
    #    'AB' = Aquatic Bed
    #    'RB' = Rock Bottom
    #    'RF' = Reef
    #    'SB' = Streambed
    #    'UB' = Unconsolidated Bottom
    #    'US' = Unconsolidated Shore
    # Again, capitals matter here, and these could be at any location in the attribute code. For example, we care if there is
    # an “RB” as the first two characters, last two characters, or anywhere in the middle - meaning we want to identify cases
    # inclusive of strings like RBxA, PRBj, and MhxRB. However, we do not care if there is an “R” and a “B” that are not adjacent
    # to one another (as in ERAB).

    # Filter 5: Exclute Coastal and International Border HUCs
    # Some HUC12s are located along the coast or international borders where wetlands may not be accurately represented. These
    # wetlands can be excluded based on their HUCFlag value, which is stored in the HUCFlag field. The HUCFlag values read either
    # “interior”, “boarder”, or “coastal”.
    # Users may want to retain all of these, or may want to remove “coastal” or “border” (or both) because we know that there will
    # be errors in the stream network and wetland coverage in these basins (e.g., the underlying stream and wetland data do not
    # extend beyond US borders, and we know the marine/estuarine wetlands will be an issue so we’ve already dumped them).
    # Example filter to exclude coastal and border HUCs, only return interior HUCs:
    # filters.append([('HUCFlag', 'in', ['interior'])])

    # Filter 6: Water Regime
    # We basically want to classify wetlands based on their attributes in the ATTRIBUTES field. They will fall into one of the following ‘graduations of wetness’,
    # ordered below from driest to wettest.
    #   1 - XXX - indicates no water regime was reported
    #   2 - J | A | S (combined J + A after Gold (Science))
    #   3 - B
    #   4 - D
    #   5 - C | R
    #   6 - E | P
    #   7 - F | N | Q
    #   8 - G | M | T
    #   9 - H | L | V
    # These characters will be the last capital letter in the ATTRIBUTE code, and not all wetlands will have a water regime reported.
    # IMPORTANT: The pandas.read_parquet function does not support filtering by a single character pattern match (e.g., 'like' operator).
    # Therefore, once the data is retrieved, further filtering by water regime will need to be applied in code to the resulting dataframe.
    # Example filter to include only wetlands with water regimes of level 5 or wetter (C/R and wetter) using regex:
    # regex_pattern = '[CREPFNQGMTHLV]$'
    # data = data[data['ATTRIBUTE'].str.contains(regex_pattern, na=False)]

    # Filter 7: State Level Wetlands Protection
    # Some states have wetland protections, coded as:
    #    0 = no protection
    #    1 = some protection
    #    2 = comprehensive protection
    # We may want to enable users to add ‘hatching’ to a CONUS map showing these. Or, at some future time,
    # we may want to add up wetlands across the nation to classify as “only federally protected (0)”,
    # “primarily federally protected (1)”, or “state and federally protected (2)”. This won’t be used for
    # any calculations or filtering in real-time, but is a nice thing to toggle on and off.


    # Testing the Pandas implementation of data retrieval
    # print("Testing retrieve_wotus_data function to retrieve stream data:")
    # TEST 1: Retriving all data with no restricted columns or filters
    # print(" - TEST 1: Retrieving stream data with no specified columns and filters")
    # stream_data = retrieve_wotus_data(data_type='streams')
    # print(stream_data.head())

    # # TEST 2: Retrieving data with specified columns, no filters.
    # # The stream data has the following columns:
    # #   'State' – state code
    # #   'streamorde' - stream order for the given reach
    # #   'totdasqkm' – total upstream drainage area (for the area threshold)
    # #   'ftype', 'fcode' – stream types, ignored for now
    # #   'hwtype' – headwater type, ignored for now
    # stream_columns = ['State', 'streamorde', 'totdasqkm']
    # print("\n - TEST 2: Retrieving stream data with specified columns, no filters")
    # stream_data = retrieve_wotus_data(columns=stream_columns, data_type='streams')
    # print(stream_data.head())

    # TEST 3: Retrieving data with no specified columns, with filters
    # As defined above, a stream reach is "protected" if:
    # (StreamOrder >= X) OR (TOTAL_UPSTREAM_DRAINAGE_AREA > Y), where X and Y are user-defined thresholds (e.g., X=3, Y=100)
    # stream_filters = [[('State', 'in', ['OR', 'WA']), ('streamorde', '>=', 3)], [('State', 'in', ['OR', 'WA']), ('totdasqkm', '>', 100)]]
    # print("\n - TEST 3: Retrieving stream data with no specified columns, with filters")
    # stream_data = retrieve_wotus_data(filters=stream_filters, data_type='streams')
    # print(stream_data.head())

    # # TEST 4: Retrieving data with specified columns and filters
    # print("\n - TEST 4: Retrieving stream data with specified columns and filters")
    # stream_data = retrieve_wotus_data(columns=stream_columns, filters=stream_filters, data_type='streams')
    # print(stream_data.head())

    # print("Testing retrieve_wotus_data function to retrieve wetlands data:")
    # # TEST 5: Retriving all wetlands data with no restricted columns or filters
    # print(" - TEST 5: Retrieving wetlands data with no specified columns and filters")
    # wetlands_data = retrieve_wotus_data(data_type='wetlands')
    # print(wetlands_data.head())

    # # TEST 6: Retrieving wetlands data with specified columns, no filters.
    # # The wetlands data has the following columns:
    # #   'ATTRIBUTE' – NWI attribute code
    # #   'WETLAND_TYPE' – descriptive wetland type
    # #   'ACRES' – wetland area in acres
    # #   'Near_FID' – FID of the nearest stream reach
    # #   'Near_Dist' – distance to the nearest stream reach (in meters)
    # #   'Near_Order' – stream order of the nearest stream reach
    # #   'HUC12' – HUC12 code of the wetland's location
    # #   'HUCFlag' – indicates if the wetland is in a coastal, border, or interior HUC
    # #   'State' - state code of the wetland
    # #   'Wetland_Class' - class of the wetland (Marine, Estuarine, Riverine, Lacustrine, Palustrine). Represented by 
    # #   'Wetland_Type_Code' - descriptive wetland type code (easier to search than WETLAND_TYPE)
    # #   'Human_Impact' – indicates if the wetland is human-impacted
    # #   'Likely_Unprotected' – indicates if the wetland is likely unprotected based on its attributes
    # #   'HUCFlag_Code' – code for the HUCFlag field
    # #   'Water_Regime_Code' – code for the water regime of the wetland
    # #   'State_Wetland_Protection' – indicates the level of state wetland protection
    #wetland_columns = ['ATTRIBUTE', 'State', 'Wetland_Class', 'Wetland_Type_Code', 'Human_Impact', 'Water_Regime_Code', 'State_Wetland_Protection', 'Near_Dist']
    # print("\n - TEST 6: Retrieving wetlands data with specified columns, no filters")
    # wetlands_data = retrieve_wotus_data(columns=wetland_columns, data_type='wetlands')
    # print(wetlands_data.head())

    # TEST 7: Retrieving wetlands data with no specified columns, with filters
    # A wetland is considered "protected" if:
    # ('Near_FID', 'in', [Protected_Stream_FIDs]) AND ('Near_Dist', '<=', Z) AND ('Human_Impact', '==', 1) AND ('WETLAND_TYPE', 'in', [specified wetlands])
    # print("\n - TEST 7: Retrieving wetlands data with no specified columns, with filters")
    # wetlands_filters = [[('State', '==', 'OR'),
    #                      ('Wetland_Class', 'in', ['M', 'S']),
    #                      ('Wetland_Type_Code', 'in', [1,2]),
    #                      ('Human_Impact', '==', 0),
    #                      ('Water_Regime_Code', 'in', [3,4,8]),
    #                      #('State_Wetland_Protection', 'in', [1,2,3]),
    #                      ('Near_Dist', '<=', 100)]]
    # wetlands_data = retrieve_wotus_data(filters=wetlands_filters, data_type='wetlands')
    # print(wetlands_data.head())

    # TEST 8: Retrieving wetlands data with specified columns and filters
    # print("\n - TEST 8: Retrieving wetlands data with specified columns and filters")
    # wetlands_data = retrieve_wotus_data(columns=wetland_columns, filters=wetlands_filters, data_type='wetlands')
    # print(wetlands_data.head())

    print("Testing the speed to retrieve WOTUS stream and wetland data for all states with filters:")
    #wetlands_columns = ['State', 'ACRES']    # We are only calculating the statistics based on wetland area per state
    #stream_columns = ['State', 'lengthkm']    # We are only calculating the statistics based on stream length per state

    # The filters below are designed to retrieve only the wetlands and streams that would be considered "protected"
    # based on the definitions provided earlier. The resulting protected wetlands and streams can then be used to calculate
    # state-level statistics on the extent of protected wetlands and streams.
    wetlands_filters = [('Wetland_Class', 'in', ['M', 'S']), ('Wetland_Type_Code', 'in', [1,2]), ('Water_Regime_Code', 'in', [3,4,8]), ('Near_Dist', '<=', 100)]
    stream_filters = [[('streamorde', '<=', 3)], [('totdasqkm', '>', 100)]]

    print(" - Retrieving wetlands data for all states with filters")
    start = pd.Timestamp.now()
    wetlands_data = retrieve_wotus_data(filters=wetlands_filters, data_type='wetlands')
    print(wetlands_data.head())
    print(wetlands_data.columns)

    # With the data retrieved, we can now calculate state-level statistics on the extent of protected wetlands.
    print(" - Calculating state-level wetland statistics")
    # Calculate the total protected wetland over the entire dataset and store it with State value of 'ALL'
    wetland_stats = wetlands_data.groupby('State')['ACRES'].sum().reset_index().rename(columns={'ACRES': 'Protected_Wetland_Acres'})
    # Insert a new row for the total across all states using loc
    wetland_stats.loc[len(wetland_stats)] = ['ALL', wetlands_data['ACRES'].sum()]
    #print(wetland_stats.head())
    
    end = pd.Timestamp.now()
    wetland_stats_duration = (end - start).total_seconds()
    print(f" - Total time to retrieve data and calculate wetland stats: {wetland_stats_duration:.2f} seconds")
    print(" - Wetland Statistics:")
    print(wetland_stats.head())
    print(wetland_stats.tail())

    print(" - Retrieving stream data for all states with filters")
    start = pd.Timestamp.now()
    stream_data = retrieve_wotus_data(filters=stream_filters, data_type='streams')
    print(stream_data.head())
    print(stream_data.columns)

    # With the data retrieved, we can now calculate state-level statistics on the extent of protected streams.
    #print(" - Calculating state-level stream statistics")

    stream_stats = stream_data.groupby('State')['lengthkm'].sum().reset_index().rename(columns={'lengthkm': 'Protected_Stream_Length_km'})
    # Insert a new row for the total across all states
    stream_stats.loc[len(stream_stats)] = ['ALL', stream_data['lengthkm'].sum()]
    end = pd.Timestamp.now()
    stream_stats_duration = (end - start).total_seconds()

    print(f" - Total time to retrieve data and calculate stream stats: {stream_stats_duration:.2f} seconds")
    print(" - Stream Statistics:")
    print(stream_stats.head())
    print(stream_stats.tail())

    print(f" - Total WOTUS Statistics Calculation Duration: {wetland_stats_duration + stream_stats_duration:.2f} seconds") 