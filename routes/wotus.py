import os
import json
from flask import Blueprint, request, Response
from apiflask import APIBlueprint
from pydantic import BaseModel, Field
import globals
import pandas as pd

from services.wotus_service import retrieve_wotus_data, wotus_continuous_us_stats, retrieve_wotus_et_precipitation, retrieve_wotus_geospatial_data

#bp = Blueprint('wotus', __name__)
bp = APIBlueprint('wotus', __name__, tag='Wetlands of the United States (WOTUS) Services')

WETLAND_STATS_FILE = "D:\\Websites\\AgWaterAPI\\services\\wetland_stats.json"
STREAM_STATS_FILE = "D:\\Websites\\AgWaterAPI\\services\\stream_stats.json"

authorized_routes = []


authorized_routes.append("/wotus/data")
@bp.route("/wotus/data", methods=["GET"])
def wotus_data():
    """
    Endpoint to retrieve WOTUS data based on provided parameters. Currently a placeholder endpoint that returns static data.
    ---
    get:
        summary: Retrieve WOTUS data. Currently a placeholder endpoint that returns static data.

    responses:
        200:
            description: Successful retrieval of WOTUS data.
        400:
            description: Invalid input parameters.
    """
    #globals.wotus_logger.info("Received request for WOTUS data")
    print(" - wotus_data: Received request for WOTUS data")
    stream_data = retrieve_wotus_data()
    return {"data": stream_data}, 200


# @bp.route("/wotus/statistics", methods=["GET"])
# def wotus_statistics():
#     """
#     Docstring for wotus_statistics
#     """
#     state = request.args.get("state", "ALL")
#     stream_order = request.args.get("stream_order", 3)  # Default to 3rd order streams and below
#     protection_distance = request.args.get("protection_distance", 150) # Default to 150 meters distance between the streams and the wetlands to consider
#     wetland_type = request.args.get("wetland_type", None)

#     #globals.wotus_logger.info(f" - wotus_statistics: Received request with state={state}, stream_order={stream_order}, protection_distance={protection_distance}, wetland_type={wetland_type}")
#     print(f" - wotus_statistics: Received request with state={state}, stream_order={stream_order}, protection_distance={protection_distance}, wetland_type={wetland_type}")


# Define the Pydantic model for the WOTUS streams query input.
# Used with the /wotus/streams endpoint to define the query parameters.
class WOTUSStreamsQuery(BaseModel):
    state: str = Field('OR', description="The state code (e.g., 'OR') to query streams for.")
    stream_order: int = Field(3, description="The maximum stream order to query for.")
    drainage_area_threshold: float = Field(1.0, description="The minimum total upstream drainage area to query for. In square kilometers.")
    stream_type_codes: str = Field(None, description="The stream type codes to query for, provided as a comma seperated list. Defaults to all types if not specified.")

# Define the Pydantic model for WOTUS stream order statistics.
class WOTUSStreamOrderStats(BaseModel):
    # stream_order: int = Field(..., description="The stream order for which the statistics are provided.")
    total_stream_order_length: float = Field(..., description="The total length of streams of a given order.")
    query_stream_order_length: float = Field(..., description="The length of streams of a given order matching the query.")
    total_stream_order_count: int = Field(..., description="The total count of streams of this order.")
    query_stream_order_count: int = Field(..., description="The count of streams of this order matching the query.")

# Define the Pydantic model for WOTUS all stream order statistics.
class WOTUStreamFullSummary(BaseModel):
    total_stream_length: float = Field(..., description="The total length of all streams.")
    query_stream_length: float = Field(..., description="The total length of streams matching the query.")
    total_stream_count: int = Field(..., description="The total count of all streams.")
    query_stream_count: int = Field(..., description="The total count of streams matching the query.")
    by_stream_order: dict[str, WOTUSStreamOrderStats] = Field(..., description="A list of stream order statistics for all stream orders.")

# Define the Pydantic model for WOTUS stream summaries and statistics based on stream order.
# Used with the /wotus/streams endpoint to define the structure of the output data.
class WOTUSStreamsResponse(BaseModel):
    success: bool = Field(..., description="Indicates whether the query was successful.")
    message: str = Field(..., description="A message providing additional information about the query result.")
    data: WOTUStreamFullSummary = Field(..., description="The data returned by the query, structured as stream order statistics.")

@bp.route("/wotus/streams", methods=["GET"])
@bp.input(WOTUSStreamsQuery, location="query")
@bp.output(WOTUSStreamsResponse)
def wotus_streams(query_data):
    """
    Route to retrieve WOTUS stream data.

    This API endpoint retrieves WOTUS stream data based on provided parameters. Specifically,
    it can filter for potentially protected streams in each state based on stream order and
    total upstream drainage area.

    The stream data file that this API is retrieving data from has the following columns:
        ['State', 'streamorde', 'totdasqkm', 'ftype', 'fcode', 'hwtype', 'lengthkm']

    To use this route, the user must provide the necessary query parameters as described below.
     - state (str): The US state code (e.g., 'OR' for Oregon) to filter streams data. If no state is provided,
        data for all states will be returned. However, returning data for all states is very time-consuming,
        so it is recommended to specify a state. The default value is 'OR' (Oregon).
     - stream_order (int, optional): An integer value representing the maximum stream order to filter the data.
        Streams with an order less than or equal to this value will be included. The default value is 3.
     - drainage_area_threshold (float, optional): A float value representing the minimum total upstream drainage area
        (in square kilometers) to filter the data. Streams with a drainage area greater than or equal to this
        threshold will be included. The default value is 1.0 square kilometers.
     - stream_type_codes (str, optional): A comma-separated string of stream type codes to filter the data.
        Only streams with matching type codes will be included. The default value is None, which includes all stream types.
    
    Returns:
        Response: A JSON response containing the filtered streams data based on the provided parameters.

            {
                'success': True,
                'message': 'WOTUS streams data retrieved successfully.',
                'data': {
                    'total_stream_length': float,
                    'query_stream_length': float,
                    'total_stream_count': int,
                    'query_stream_count': int,
                    'by_stream_order': {
                        '1': {
                            'total_stream_order_length': float,
                            'query_stream_order_length': float,
                            'total_stream_order_count': int,
                            'query_stream_order_count': int
                        },
                        '2': {
                            'total_stream_order_length': float,
                            'query_stream_order_length': float,
                            'total_stream_order_count': int,
                            'query_stream_order_count': int
                        },
                        ...
                    }
                }
            }
    """
    globals.wotus_logger.info(" - wotus_streams: Received request for WOTUS streams data")
    # state = request.args.get("state", None)
    # stream_order = request.args.get("stream_order", None)  # Default to 3rd order streams
    # stream_type_codes = request.args.get("stream_type_code", None)
    # drainage_area_threshold = request.args.get("drainage_area_threshold", None)
    state = query_data.state
    stream_order = query_data.stream_order
    stream_type_codes = query_data.stream_type_codes
    drainage_area_threshold = query_data.drainage_area_threshold

    globals.wotus_logger.info(f" - wotus_streams: Received request with state={state}, stream_order={stream_order}, drainage_area_threshold={drainage_area_threshold}, stream_type_codes={stream_type_codes}")

    # IMPORTANT: If the value of CONUS is provided for the state argument, we need to
    # return the data for all states. Thus, we need to set state to None in that case.
    if state and state.lower() == 'conus':
        state = None

    # With the parameters retrieved from the request, we first need to create the filters list so that it can be properly passed
    # A stream reach is "protected" if:
    # (StreamOrder >= X) OR (TOTAL_UPSTREAM_DRAINAGE_AREA > Y), where X and Y are user-defined thresholds (e.g., X=[1,2,3,4], Y=100)
    # Thus, we need to create the filters list accordingly.
    total_stream_filters = []
    #protected_stream_filters = []
    # if stream_order and state:
    #     filters.append([("State", "==", state), ("streamorde", ">=", int(stream_order))])
    # elif stream_order:
    #     filters.append([("streamorde", ">=", int(stream_order))])
    
    # if drainage_area_threshold and state:
    #     filters.append([("State", "==", state), ("totdasqkm", ">", float(drainage_area_threshold))])
    # elif drainage_area_threshold:
    #     filters.append([("totdasqkm", ">", float(drainage_area_threshold))])

    if stream_type_codes and state:
        total_stream_filters.append([("State", "==", state), ("fcode", "in", [int(code) for code in stream_type_codes.split(",")])])
    elif stream_type_codes:
        total_stream_filters.append([("fcode", "in", [int(code) for code in stream_type_codes.split(",")])])


    # if stream_order:
    #     protected_stream_filters.append([("streamorde", ">=", int(stream_order))])
    # if drainage_area_threshold:
    #     protected_stream_filters.append([("totdasqkm", ">", float(drainage_area_threshold))])

    globals.wotus_logger.info(f" - wotus_streams: Constructed filters: {total_stream_filters}")
    #globals.wotus_logger.info(f" - wotus_streams: Constructed protected filters: {protected_stream_filters}")

    # With the filters list created, we can now call the retrieve_wotus_data function to get the data from the streams file.
    try:
        total_stream_data_raw = retrieve_wotus_data(filters=total_stream_filters, data_type="streams")
        globals.wotus_logger.info(f" - wotus_streams: Retrieved {len(total_stream_data_raw)} records for WOTUS streams data")
        # Once the raw data is retrieved, we need to process it to get the statistics we want to return to the user.
        # In this case, we want to return the total length and count of streams, as well as the length and count of streams
        # that meet the query criteria, both overall and broken down by stream order. To do this, we can use pandas to
        # directly manipulate the data, as the retrieve_wotus_data function returns the data directly as a pandas DataFrame.

        # First, we want to calculate the overall length and count of the streams across all of the stream orders specified.
        # This will give us the "query" statistics for the overall request/
        total_stream_length = total_stream_data_raw['lengthkm'].sum()
        total_stream_count = len(total_stream_data_raw)

        globals.wotus_logger.info(f" - wotus_streams: Total statistics - Length: {total_stream_length}, Count: {total_stream_count}")

        # Load pre-calculated total statistics from the stream stats file.
        # IMPORTANT: We are only interested in the statistics for the specific state requested.
        # with open(STREAM_STATS_FILE, 'r') as f:
        #     # IMPORTANT: If a state is specified, load the stats for that specific state ONLY
        #     if state:
        #         stream_stats = json.load(f)[state]
        #     # If no state is specified, or CONUS (Continental United States) is specified, then we want to return the data across ALL the states.
        #     else:
        #         stream_stats = json.load(f)['CONUS']

        # Next, we need to apply the additional filters specified by the user directly to the DataFrame to get the more specific results requested.
        # IMPORTANT: The data should be returned as an OR of the provided filters.
        #stream_data_filtered = total_stream_data_raw.copy()
        # If both stream_order and drainage_area_threshold are specified, apply the filters with an OR argument.
        if stream_order and drainage_area_threshold:
            stream_data_filtered = total_stream_data_raw[(total_stream_data_raw['streamorde'] >= int(stream_order)) | (total_stream_data_raw['totdasqkm'] > float(drainage_area_threshold))]
        # If ONLY stream_order is provided and not drainage_area_threshold, only apply the stream_order filter.
        elif stream_order:
            stream_data_filtered = total_stream_data_raw[total_stream_data_raw['streamorde'] >= int(stream_order)]
        # If ONLY drainage_area_threshold is provided and not stream_order, only apply the drainage_area_threshold filter.
        elif drainage_area_threshold:
            stream_data_filtered = total_stream_data_raw[total_stream_data_raw['totdasqkm'] > float(drainage_area_threshold)]
        # If NONE of the other filters are provided, use the raw data as is.
        else:
            stream_data_filtered = total_stream_data_raw

        # for column, operation, value in protected_stream_filters:
        #     if operation == ">":
        #         stream_data_filtered = stream_data_filtered[stream_data_filtered[column] > value]
        #     elif operation == ">=":
        #         stream_data_filtered = stream_data_filtered[stream_data_filtered[column] >= value]
        #     elif operation == "<":
        #         stream_data_filtered = stream_data_filtered[stream_data_filtered[column] < value]
        #     elif operation == "<=":
        #         stream_data_filtered = stream_data_filtered[stream_data_filtered[column] <= value]
        #     elif operation == "==":
        #         stream_data_filtered = stream_data_filtered[stream_data_filtered[column] == value]
        #     elif operation == "!=":
        #         stream_data_filtered = stream_data_filtered[stream_data_filtered[column] != value]

        # For sanity checking, we can also calculate the area and count of the protected wetlands using the filtered DataFrame directly.
        protected_stream_length = stream_data_filtered['lengthkm'].sum()
        protected_stream_count = len(stream_data_filtered)

        globals.wotus_logger.info(f" - wotus_streams: Loaded stream statistics for state: {state if state else 'CONUS'}")
        # Calculate statistics by stream order.
        by_stream_order = {}
        for order, group in total_stream_data_raw.groupby('streamorde'):
            globals.wotus_logger.info(f" - wotus_streams: Calculating statistics for stream order: {order}")
            total_stream_order_length = group['lengthkm'].sum()
            total_stream_order_count = len(group)

            # Now, we need to calculate the length and count of ONLY the protected streams for this specific stream order.
            order_filtered = stream_data_filtered[stream_data_filtered['streamorde'] == order]
            protected_stream_order_length = order_filtered['lengthkm'].sum()
            protected_stream_order_count = len(order_filtered)

            by_stream_order[str(order)] = {
                # Retrieve total statistics from the pre-calculated stats file
                'total_stream_order_length': total_stream_order_length,
                'total_stream_order_count': total_stream_order_count,
                'query_stream_order_length': protected_stream_order_length,
                'query_stream_order_count': protected_stream_order_count
            }

        globals.wotus_logger.info(f" - wotus_streams: Calculated statistics by stream order for state: {state if state else 'CONUS'}")

        stream_data = {
            'total_stream_length': total_stream_length,
            'total_stream_count': total_stream_count,
            'query_stream_length': protected_stream_length,
            'query_stream_count': protected_stream_count,
            'by_stream_order': by_stream_order
        }

        globals.wotus_logger.info(f" - wotus_streams: Prepared final stream data for state: {state if state else 'CONUS'}")

        return {
            'success': True,
            'message': 'WOTUS streams data retrieved successfully.',
            'data': stream_data
        }, 200
    
    except Exception as e:
        globals.wotus_logger.error(f" - wotus_streams: Error retrieving WOTUS streams data: {e}")
        return {
            'success': False,
            'message': f"Error retrieving WOTUS streams data: {str(e)}"
        }, 500


# Define the Pydantic model for WOTUS wetland query input.
class WOTUSWetlandsQuery(BaseModel):
    state: str = Field('OR', description="The state code (e.g., 'OR') to query wetlands for.")
    wetland_class: list[str] = Field(None, description="The wetland classes to query for, provided as a list. Defaults to all classes if not specified.")
    wetland_type_code: list[int] = Field(None, description="The wetland type codes to query for, provided as a comma separated list. Defaults to all types if not specified.")
    include_human_impacted: bool = Field(False, description="Whether to include human-impacted wetlands in the query.")
    water_regime_code: list[int] = Field(None, description="The water regime codes to query for, provided as a comma separated list. Defaults to all codes if not specified.")
    state_wetland_protection: list[int] = Field(None, description="The state wetland protection codes to query for, provided as a comma separated list. The values are 1, 2, and 3. Defaults to all codes if not specified.")
    near_order: int = Field(None, description="The order of the nearest PROTECTED stream to consider when filtering wetlands based on proximity.")
    near_distance_threshold: int = Field(None, description="The distance threshold in meters to consider a wetland as potentially protected based on its proximity to the nearest protected streams.")


# Define the Pydantic model for WOTUS wetland summaries and statistics based on wetland type.
# Used with the /wotus/wetlands endpoint.
class WOTUSWetlandTypeStats(BaseModel):
    total_wetlands_type_area: float = Field(..., description="The total area of wetlands of this type.")
    query_wetlands_type_area: float = Field(..., description="The area of wetlands of this type matching the query.")
    total_wetlands_type_count: int = Field(..., description="The total count of wetlands of this type.")
    query_wetlands_type_count: int = Field(..., description="The count of wetlands of this type matching the query.")

class WOTUSWetlandFullSummary(BaseModel):
    total_wetlands_area: float = Field(..., description="The total area of all wetlands.")
    query_wetlands_area: float = Field(..., description="The area of wetlands matching the query.")
    total_wetlands_count: int = Field(..., description="The total count of all wetlands.")
    query_wetlands_count: int = Field(..., description="The count of wetlands matching the query.")
    by_wetland_type: dict[str, WOTUSWetlandTypeStats] = Field(..., description="A dictionary containing wetland summaries categorized by wetland type.")

class WOTUSWetlandsResponse(BaseModel):
    success: bool = Field(..., description="Indicates whether the API call was successful.")
    message: str = Field(..., description="A message providing additional information about the API call.")
    data: WOTUSWetlandFullSummary = Field(..., description="The retrieved WOTUS wetlands data.")


@bp.route("/wotus/wetlands", methods=["GET"])
@bp.input(WOTUSWetlandsQuery, location="query")
@bp.output(WOTUSWetlandsResponse)
def wotus_wetlands(query_data):
    """
    Route to retrieve WOTUS wetlands data.

    This API endpoint retrieves WOTUS wetlands data based on provided parameters. Specifically,
    it can filter for potentially protected wetlands in each state based on many different parameters
    provided by the user as part of the GET request.

    The reduced wetlands data file that this API is retrieving data from has the following columns:
        ['ATTRIBUTE', 'WETLAND_TYPE', 'ACRES', 'Near_FID', 'Near_Dist',
       'Near_Order', 'HUC12', 'HUCFlag', 'State', 'Wetland_Class',
       'Wetland_Type_Code', 'Human_Impact', 'Likely_Unprotected',
       'HUCFlag_Code', 'Water_Regime_Code', 'State_Wetland_Protection']

    To use this API endpoint, the user must provide the following query parameters:
     - state (str): The US state code (e.g., 'CA' for California) to filter wetlands data. If no state is provided,
        data for all states will be returned. However, returning data for all states is very time-consuming,
        so it is recommended to specify a state. The default value is 'OR' (Oregon).
     - wetland_class (list[str], optional): A list of wetland classes to filter the data, with each wetland class represented
        as a character. If not provided, all wetland classes will be included.
     - wetland_type_code (list[int], optional): A list of wetland type codes to filter the data. Each code is an integer representing a specific
        wetland type. If not provided, all wetland types will be included.
     - include_human_impacted (int, optional): An integer value representing if human activity has an impact on the wetlands to filter the
        data. The values are 0 for returning only wetlands with NO human impact, and 1 for returning ALL wetlands, including those impacted by human activity.
     - water_regime_code (list[int], optional): A list of water regime codes to filter the data. Each code is an integer representing a specific
        water regime. If not provided, all water regimes will be included.
     - state_wetland_protection (list[int], optional): A list of integers representing the level of state wetland protection to filter the data.
        The values are 1, 2, and 3. If not provided, wetlands with any protection status will be included.
     - near_order (int, optional): An integer value representing the order of the nearest PROTECTED stream to consider when filtering wetlands based on proximity.
     - near_distance_threshold (int, optional): An integer value representing the distance threshold (in meters) to consider a wetland as
        potentially protected based on its proximity to the nearest PROTECTED stream.
    """

    globals.wotus_logger.info(" - wotus_wetlands: Received request for WOTUS wetlands data")
    # state = request.args.get("state", None)
    # wetland_class = request.args.get("wetland_class", None)
    # wetland_type_code = request.args.get("wetland_type_code", None)
    # include_human_impacted = request.args.get("include_human_impacted", 0, type=int)    # Default to NO human impacted wetlands returned.
    # water_regime_code = request.args.get("water_regime_code", None)
    # state_wetland_protection = request.args.get("state_wetland_protection", None)

    state = query_data.state
    wetland_class = query_data.wetland_class
    wetland_type_code = query_data.wetland_type_code
    include_human_impacted = query_data.include_human_impacted
    water_regime_code = query_data.water_regime_code
    state_wetland_protection = query_data.state_wetland_protection
    
    near_order = query_data.near_order
    near_distance_threshold = query_data.near_distance_threshold

    # near_order = request.args.get("near_order", None)
    # near_distance_threshold = request.args.get("near_distance_threshold", None)

    globals.wotus_logger.info(f" - wotus_wetlands: Received request with state={state}, wetland_class={wetland_class}, wetland_type_code={wetland_type_code}, include_human_impacted={include_human_impacted}, water_regime_code={water_regime_code}, state_wetland_protection={state_wetland_protection}, near_order={near_order}, near_distance_threshold={near_distance_threshold}")
    
    # IMPORTANT: If the value of CONUS is provided for the state argument, we need to
    # return the data for all states. Thus, we need to set state to None in that case.
    if state and state.lower() == 'conus':
        state = None

    # With the parameters retrieved from the request, we first need to create the filters list so that it can be properly passed
    # to the wotus_service.retrieve_wotus_data function.

    # IMPORTANT: For ease of understanding, we want to return information about all of the desired wetland classes, which can then
    # be used for comparison to the more filtered results based on the other parameters. Thus, we will always filter by state and wetland class first,
    # and once all of the results for those specified wetland classes for that state have been returned as a DataFrame, we can then apply the other filters
    # to the DataFrame directly using pandas to get the more specific results requested by the user.
    total_wetland_filters = []
    protected_wetland_filters = []
    if state:
        total_wetland_filters.append(("State", "==", state))
        #protected_wetland_filters.append(("State", "==", state))
    if wetland_class:
        total_wetland_filters.append(("Wetland_Class", "in", wetland_class.split(",")))
        #protected_wetland_filters.append(("Wetland_Class", "in", wetland_class.split(",")))
    if wetland_type_code:
        total_wetland_filters.append(("Wetland_Type_Code", "in", [int(code) for code in wetland_type_code.split(",")]))
        #protected_wetland_filters.append(("Wetland_Type_Code", "in", [int(code) for code in wetland_type_code.split(",")]))

    # Include near_order (i.e., Near_Order) and near_distance_threshold (either ACRES or Near_Dist).
    # IMPORTANT: If near_order is provided, than near_distance_threshold MUST be provided as well.
    if near_order and not near_distance_threshold:
        #raise ValueError("If near_order is provided, near_distance_threshold must also be provided.")
        globals.wotus_logger.info(" - wotus_wetlands: near_order provided without near_distance_threshold")
        return {
            'success': False,
            'message': "near_order provided without near_distance_threshold"
        }, 500
    elif near_distance_threshold and not near_order:
        #raise ValueError("If near_distance_threshold is provided, near_order must also be provided.")
        globals.wotus_logger.info(" - wotus_wetlands: near_distance_threshold provided without near_order")
        return {
            'success': False,
            'message': "near_distance_threshold provided without near_order"
        }, 500 
    elif near_order and near_distance_threshold:
        protected_wetland_filters.append(("Near_Order", ">=", int(near_order)))
        protected_wetland_filters.append(("Near_Dist", "<=", float(near_distance_threshold)))

    # Now, we can include the additional filters based on the other parameters provided by the user to
    # retrieve the more specific results requested.
    # First, we need to see if the provided value for include_human_impacted==1. If so, that means
    # we want to return ALL wetlands, including those impacted by humans. The only way to do that is to
    # make sure we aren't filtering based on Human_Impact. We can do this by setting the variable
    # of include_human_impacted to None.
    if include_human_impacted == 1:
        include_human_impacted = None
    
    if include_human_impacted is not None:
        protected_wetland_filters.append(("Human_Impact", "==", int(include_human_impacted)))
    if water_regime_code:
        protected_wetland_filters.append(("Water_Regime_Code", "in", [int(code) for code in water_regime_code.split(",")]))
    if state_wetland_protection:
        protected_wetland_filters.append(("State_Wetland_Protection", "in", [int(protection) for protection in state_wetland_protection.split(",")]))

    globals.wotus_logger.info(f" - wotus_wetlands: Constructed filters for querying all data: {total_wetland_filters}")
    globals.wotus_logger.info(f" - wotus_wetlands: Constructed dataframe filters for further filtering the DataFrame to return only protected wetlands: {protected_wetland_filters}")
    # With the filters list created, we can now call the retrieve_wotus_data function to get the data from the wetlands file.
    try:
        total_wetlands_data_raw = retrieve_wotus_data(filters=total_wetland_filters, data_type="wetlands")
        # Once the raw data is retrieved, we need to process it to get the statistics we want to return to the user.
        # In this case, we want to return the total area and count of wetlands that have the specified wetland classes in the specified state,
        # as well as the area and count of wetlands that meet the additional query criteria, both overall and broken down by wetland type. To do this, we can use pandas to
        # directly manipulate the data, as the retrieve_wotus_data function returns the data directly as a pandas DataFrame.

        # First, we want to calculate the overall area and count of the wetlands across all of the wetland classes specified by the user.
        # This will give us the "query" statistics for the overall request.
        total_wetlands_area = total_wetlands_data_raw['ACRES'].sum()
        total_wetlands_count = len(total_wetlands_data_raw)

        # Next, we need to apply the additional filters specified by the user directly to the DataFrame to get the more specific results requested.
        # To filter the DataFrame based on the additional criteria, we can apply each filter in the dataframe_filters list using Pandas'
        # column filtering techniques, such as .loc(), .isin(), and Boolian filtering.
        # IMPORTANT: Since we are only interested in the statistics of the total wetland area and count after applying the filters, we do not need to store the filtered DataFrame.
        wetlands_data_filtered = total_wetlands_data_raw.copy()
        for column, operation, value in protected_wetland_filters:
            if operation == "in":
                wetlands_data_filtered = wetlands_data_filtered[wetlands_data_filtered[column].isin(value)]
            elif operation == "==":
                wetlands_data_filtered = wetlands_data_filtered[wetlands_data_filtered[column] == value]
            elif operation == "<=":
                wetlands_data_filtered = wetlands_data_filtered[wetlands_data_filtered[column] <= value]
            elif operation == ">=":
                wetlands_data_filtered = wetlands_data_filtered[wetlands_data_filtered[column] >= value]
            # Add more operations as needed

        # For testing the logic of this API, I will just be making another call to retrieve_wotus_data with the protected_wetland_filters
        # protected_wetlands_data_raw = retrieve_wotus_data(filters=protected_wetland_filters, data_type="wetlands")
        # # Calculate the total area and count of the protected wetlands based on the additional filters applied.
        # protected_wetlands_area = protected_wetlands_data_raw['ACRES'].sum()
        # protected_wetlands_count = len(protected_wetlands_data_raw)

        # For sanity checking, we can also calculate the area and count of the protected wetlands using the filtered DataFrame directly.
        protected_wetlands_area = wetlands_data_filtered['ACRES'].sum()
        protected_wetlands_count = len(wetlands_data_filtered)

        # Sanity check to ensure that the two methods of filtering the data give the same results.
        # globals.wotus_logger.info(f" - wotus_wetlands: Sanity Check - Protected Wetlands Area from direct DataFrame filtering: {wetlands_data_filtered_area}, from retrieve_wotus_data call: {protected_wetlands_area}")
        # globals.wotus_logger.info(f" - wotus_wetlands: Sanity Check - Protected Wetlands Count from direct DataFrame filtering: {wetlands_data_filtered_count}, from retrieve_wotus_data call: {protected_wetlands_count}")

        # # Retrieve the specific wetlands statistics from the pre-calculated stats file.
        # with open(WETLAND_STATS_FILE, 'r') as f:
        #     wetland_stats = json.load(f)[state]  # Load stats for the specific state ONLY

        # Calculate the statistics of wetland count and area, both protected and all wetlands, by wetland type.
        by_wetland_type = {}
        #for wetland_type, group in wetlands_data_raw.groupby('Wetland_Type_Code'):
        for wetland_type, group in total_wetlands_data_raw.groupby('Wetland_Type_Code'):
            # Calculate the area and count of ALL of the wetlands for this specific wetland type.
            total_wetlands_type_area = group['ACRES'].sum()
            total_wetlands_type_count = len(group)

            # Now, we need to calculate the area and count of ONLY the protected wetlands for this specific wetland type.
            # type_filtered = protected_wetlands_data_raw[protected_wetlands_data_raw['Wetland_Type_Code'] == wetland_type]
            # type_area = type_filtered['ACRES'].sum()
            # type_count = len(type_filtered)

            # Calculate the area and count of ONLY the protected wetlands for this specific wetland type using the filtered DataFrame directly.
            type_filtered = wetlands_data_filtered[wetlands_data_filtered['Wetland_Type_Code'] == wetland_type]
            type_area = type_filtered['ACRES'].sum()
            type_count = len(type_filtered)

            # Sanity check to ensure that the two methods of filtering the data give the same results.
            # globals.wotus_logger.info(f" - wotus_wetlands: Sanity Check - Wetland Type {wetland_type} - Protected Wetlands Area from direct DataFrame filtering: {type_area_df}, from retrieve_wotus_data call: {type_area}")
            # globals.wotus_logger.info(f" - wotus_wetlands: Sanity Check - Wetland Type {wetland_type} - Protected Wetlands Count from direct DataFrame filtering: {type_count_df}, from retrieve_wotus_data call: {type_count}")

            by_wetland_type[str(wetland_type)] = {
                # Retrieve total statistics for each wetland type from the pre-calculated stats file
                'total_wetlands_type_area': total_wetlands_type_area,
                'total_wetlands_type_count': total_wetlands_type_count,
                'query_wetlands_type_area': type_area,
                'query_wetlands_type_count': type_count
            }

        wetlands_data = {
            # Retrieve overall total statistics for the specified state from the pre-calculated stats file
            'total_wetlands_area': total_wetlands_area,         # The total wetland area across all wetland classes specified
            'total_wetlands_count': total_wetlands_count,       # The total wetland count across all wetland classes specified
            'query_wetlands_area': protected_wetlands_area,     # The total protected wetland area across all wetland classes specified after applying all of the additional filters
            'query_wetlands_count': protected_wetlands_count,   # The total count of protected wetlands across all wetland classes specified after applying all of the additional filters
            'by_wetland_type': by_wetland_type
        }

        
        return {
            'success': True,
            'message': 'WOTUS wetlands data retrieved successfully.',
            'data': wetlands_data
        }, 200

    except Exception as e:
        globals.wotus_logger.error(f" - wotus_wetlands: Error retrieving WOTUS wetlands data: {e}")
        return {
            'success': False,
            'message': f"Error retrieving WOTUS wetlands data: {str(e)}"
        }, 500


# Define the Pydantic model for WOTUS precipitation and ET query input.
class WOTUSPrecipitationETQuery(BaseModel):
    lat: float = Field(..., description="The latitude coordinate for which to retrieve the precipitation and ET values.")
    lon: float = Field(..., description="The longitude coordinate for which to retrieve the precipitation and ET values.")

class WOTUSPrecipitationETData(BaseModel):
    Actual_ET: list[float] = Field(..., description="The list of actual ET values for each month.")
    Potential_ET: list[float] = Field(..., description="The list of potential ET values for each month.")
    Precipitation: list[float] = Field(..., description="The list of precipitation values for each month.")

class WOTUSPrecipitationETResponse(BaseModel):
    success: bool = Field(..., description="Indicates whether the request was successful.")
    message: str = Field(..., description="A message describing the result of the request.")
    data: WOTUSPrecipitationETData = Field(..., description="The precipitation and ET data for the specified location.")


@bp.route("/wotus/precipitation_et_stats", methods=["GET"])
@bp.input(WOTUSPrecipitationETQuery, location="query")
@bp.output(WOTUSPrecipitationETResponse)
def wotus_precipitation_et_stats(query_data):
    """
    Route to retrieve the precipitation and ET statistics for a specified location.
    
    This route retrieves the precipitation and ET values of a stream or wetland area based on its latitude and longitude, returning the monthly averages of each value for the past 12 months.
    """
    # Get the arguments from the GET request.
    # latitude = request.args.get("lat", type=float)
    # longitude = request.args.get("lon", type=float)
    latitude = query_data.lat
    longitude = query_data.lon

    try:
        globals.wotus_logger.info(f" - wotus_precipitation_et_stats: Received request for ET and precipitation data with lat={latitude}, lon={longitude}")
        et_precipitation_data = retrieve_wotus_et_precipitation(latitude, longitude)

        globals.wotus_logger.info(f" - wotus_precipitation_et_stats: Retrieved potential ET, actual ET, and precipitation data for lat={latitude}, lon={longitude}: {et_precipitation_data}")
        
        return {
            "success": True,
            "message": f"ET and precipitation data retrieved successfully for lat={latitude}, lon={longitude}.",
            "data": et_precipitation_data
        }, 200
    
    except Exception as e:
        globals.wotus_logger.error(f" - wotus_precipitation_et_stats: Error retrieving ET and precipitation data: {e}")
        return {
            "success": False,
            "message": f"Error retrieving ET and precipitation data: {str(e)}"
        }, 500


# Define the Pydantic model for WOTUS CONUS statistics query input.
class WOTUSConusStatsQuery(BaseModel):
    # Stream specific filters
    stream_order: int = Field(3, description="The maximum stream order to filter the data. Streams with an order less than or equal to this value will be included.")
    drainage_area_threshold: float = Field(1.0, description="The minimum total upstream drainage area (in square kilometers) to filter the data. Streams with a drainage area greater than or equal to this threshold will be included.")

    # Wetland specific filters
    wetland_class: list[str] = Field(None, description="The wetland classes to filter the data, provided as a list. Defaults to all classes if not specified.")
    wetland_type_code: list[int] = Field(None, description="The wetland type codes to filter the data, provided as a list. Defaults to all types if not specified.")
    include_human_impacted: int = Field(0, description="Whether to include human-impacted wetlands in the query. 0 for only wetlands with NO human impact, 1 for all wetlands including those impacted by human activity.")
    water_regime_code: list[int] = Field(None, description="The water regime codes to filter the data, provided as a list. Defaults to all codes if not specified.")
    state_wetland_protection: list[int] = Field(None, description="The state wetland protection codes to filter the data, provided as a list. Valid values are 1, 2, and 3. Defaults to all codes if not specified.")
    near_order: int = Field(1, description="The maximum near order to filter the data. Wetlands with a near order less than or equal to this value will be included. Uses the same value as provided for filtering protected stream information.")
    near_distance_threshold: float = Field(150, description="The maximum near distance to filter the data. Wetlands with a near distance less than or equal to this value will be included. Uses the same value as provided for filtering protected stream information.")


class WOTUSConusStreamStatsEntry(BaseModel):
    State: str = Field(..., description="The name of the state.")
    Protected_Stream_Length_km: float = Field(..., description="The total length of protected streams in the state (in kilometers).")
    Total_Stream_Length_km: float = Field(..., description="The total length of all streams in the state (in kilometers).")

class WOTUSConusWetlandStatsEntry(BaseModel):
    State: str = Field(..., description="The name of the state.")
    Protected_Wetland_Acres: float = Field(..., description="The total area of protected wetlands in the state (in acres).")
    Total_Wetland_Acres: float = Field(..., description="The total area of all wetlands in the state (in acres).")

class WOTUSConusData(BaseModel):
    stream_stats: list[WOTUSConusStreamStatsEntry] = Field(..., description="List of state-level stream statistics entries.")
    wetland_stats: list[WOTUSConusWetlandStatsEntry] = Field(..., description="List of state-level wetland statistics entries.")

# Define the Pydantic model for the WOTUS CONUS statistics query output.
class WOTUSConusStatsOutput(BaseModel):
    success: bool = Field(..., description="Indicates whether the query was successful.")
    message: str = Field(..., description="A message providing additional information about the query result.") 
    data: WOTUSConusData = Field(..., description="The query result data, organized by state.")

@bp.route("/wotus/conus_stats", methods=["GET"])
@bp.input(WOTUSConusStatsQuery, location="query")
@bp.output(WOTUSConusStatsOutput)
def wotus_conus_stats(query_data):
    """
    Route to compute state-level WOTUS statistics for protected streams and wetlands for all states in the Continuous United States (CONUS).
    
    First, this route retrieves WOTUS stream and wetland data for all states
    based on the provided filters, and then calculates statistics such as
    protected stream length and protected wetland area based on each state.

    Stream Specific Arguments
     - stream_order (int, optional): An integer value representing the maximum stream order to filter the data.
        Streams with an order less than or equal to this value will be included. The default value is 3.
     - drainage_area_threshold (float, optional): A float value representing the minimum total upstream drainage area
        (in square kilometers) to filter the data. Streams with a drainage area greater than or equal to this
        threshold will be included. The default value is 1.0 square kilometers.

    Wetland Specific Arguments
     - wetland_class (list[str], optional): A list of wetland classes to filter the data, with each wetland class represented
        as a character. If not provided, all wetland classes will be included.
     - wetland_type_code (list[int], optional): A list of wetland type codes to filter the data. Each code is an integer representing a specific
        wetland type. If not provided, all wetland types will be included.
     - include_human_impacted (int, optional): An integer value representing if human activity has an impact on the wetlands to filter the
        data. The values are 0 for returning only wetlands with NO human impact, and 1 for returning ALL wetlands, including those impacted by human activity.
     - water_regime_code (list[int], optional): A list of water regime codes to filter the data. Each code is an integer representing a specific
        water regime. If not provided, all water regimes will be included.
     - state_wetland_protection (list[int], optional): A list of integers representing the level of state wetland protection to filter the data.
        The values are 1, 2, and 3. If not provided, wetlands with any protection status will be included.
     - near_order (int, optional): An integer value representing the maximum nearest stream order to filter the data. Uses the same value as provided for
        filtering protected stream information.
     - near_distance_threshold (float, optional): A float value representing the distance threshold (in meters) to consider a wetland as
        potentially protected based on its proximity to the nearest PROTECTED stream. The default value is 150 meters.
    """
    globals.wotus_logger.info(" - wotus_conus: Received request for WOTUS CONUS data")

    # Get the parameters from the request
    # Parameters for finding protected streams.
    # stream_order = request.args.get("stream_order", None)
    # drainage_area_threshold = request.args.get("drainage_area_threshold", None)
    stream_order = query_data.stream_order
    drainage_area_threshold = query_data.drainage_area_threshold

    # Parameters for finding protected wetlands. Include stream_order above, using it with
    # stream_distance_threshold.
    # wetland_class = request.args.get("wetland_class", None)
    # wetland_type_code = request.args.get("wetland_type_code", None)
    # include_human_impacted = request.args.get("include_human_impacted", 0, type=int)  # Default to NO human impacted wetlands returned
    # water_regime_code = request.args.get("water_regime_code", None)
    # state_wetland_protection = request.args.get("state_wetland_protection", None)
    wetland_class = query_data.wetland_class
    wetland_type_code = query_data.wetland_type_code
    include_human_impacted = query_data.include_human_impacted
    water_regime_code = query_data.water_regime_code
    state_wetland_protection = query_data.state_wetland_protection

    # near_order = request.args.get("near_order", None)
    # near_distance_threshold = request.args.get("near_distance_threshold", None)
    near_order = query_data.near_order
    near_distance_threshold = query_data.near_distance_threshold

    globals.wotus_logger.info(f" - wotus_conus: Received request with stream_order={stream_order}, drainage_area_threshold={drainage_area_threshold}, wetland_class={wetland_class}, wetland_type_code={wetland_type_code}, include_human_impacted={include_human_impacted}, water_regime_code={water_regime_code}, state_wetland_protection={state_wetland_protection}, near_order={near_order}, near_distance_threshold={near_distance_threshold}")

    # Parse the parameters and create filters for the streams and wetlands data retrieval
    # (Stream Columns and Filters)
    #stream_columns = ['State', 'lengthkm']
    stream_filters = []
    if stream_order:
        #stream_columns.append("streamorde")
        stream_filters.append([("streamorde", ">=", int(stream_order))])
    if drainage_area_threshold:
        #stream_columns.append("totdasqkm")
        stream_filters.append([("totdasqkm", ">", float(drainage_area_threshold))])

    # (Wetland Columns and Filters)
    #wetland_columns = ['State', 'ACRES']
    #total_wetlands_filters = []     # Used to retrieve ALL of the wetlands of a specified class and code.
    protected_wetland_filters = []  # Used to filter the total data to return only the protected wetlands based on stream proximity.
    if wetland_class:
        #wetland_columns.append("Wetland_Class")
        #total_wetlands_filters.append(("Wetland_Class", "in", wetland_class.split(",")))
        protected_wetland_filters.append(("Wetland_Class", "in", wetland_class.split(",")))
    if wetland_type_code:
        #wetland_columns.append("Wetland_Type_Code")
        #total_wetlands_filters.append(("Wetland_Type_Code", "in", [int(code) for code in wetland_type_code.split(",")]))
        protected_wetland_filters.append(("Wetland_Type_Code", "in", [int(code) for code in wetland_type_code.split(",")]))
    
    # IMPORTANT: If the wetland's near_order is provided, than near_distance_threshold MUST be provided as well.
    if near_order and not near_distance_threshold:
        #raise ValueError("If near_order is provided, near_distance_threshold must also be provided.")
        globals.wotus_logger.info(" - wotus_conus: near_order provided without near_distance_threshold")
        return {
            'success': False,
            'message': "near_order provided without near_distance_threshold"
        }, 500
    elif near_distance_threshold and not near_order:
        #raise ValueError("If near_distance_threshold is provided, near_order must also be provided.")
        globals.wotus_logger.info(" - wotus_conus: near_distance_threshold provided without near_order")
        return {
            'success': False,
            'message': "near_distance_threshold provided without near_order"
        }, 500 
    elif near_order and near_distance_threshold:
        #wetland_columns.append("Near_Order")
        #wetland_columns.append("Near_Dist")
        protected_wetland_filters.append(("Near_Order", ">=", int(near_order)))
        protected_wetland_filters.append(("Near_Dist", "<=", float(near_distance_threshold)))

    # First, we need to see if the provided value for include_human_impacted==1. If so, that means
    # we want to return ALL wetlands, including those impacted by humans. The only way to do that is to
    # make sure we aren't filtering based on Human_Impact. We can do this by setting the variable
    # of include_human_impacted to None.
    if include_human_impacted == 1:
        include_human_impacted = None
    
    if include_human_impacted is not None:
        protected_wetland_filters.append(("Human_Impact", "==", int(include_human_impacted)))
    if water_regime_code:
        #wetland_columns.append("Water_Regime_Code")
        protected_wetland_filters.append(("Water_Regime_Code", "in", [int(code) for code in water_regime_code.split(",")]))
    if state_wetland_protection:
        #wetland_columns.append("State_Wetland_Protection")
        protected_wetland_filters.append(("State_Wetland_Protection", "in", [int(protection) for protection in state_wetland_protection.split(",")]))

    globals.wotus_logger.info(f" - wotus_conus: Constructed stream_filters: {stream_filters}")
    #globals.wotus_logger.info(f" - wotus_conus: Constructed total wetlands_filters: {total_wetlands_filters}")
    globals.wotus_logger.info(f" - wotus_conus: Constructed wetlands_filters: {protected_wetland_filters}")

    # With the filters created, we can now call the wotus_service.wotus_continuous_us_stats function

    try:
        stream_stats_raw, wetland_stats_raw = wotus_continuous_us_stats(stream_filters=stream_filters, wetlands_filters=protected_wetland_filters)

        # Once the data for the protected stream length and wetland area has been returned,
        # we also want to include the TOTAL stream length and wetland area for each state.
        # This data for the total stream stats and the total wetland stats can be found in
        # stream_stats.json and wetland_stats.json respectively.

        # Read the total_stream_length for each state from the stream_stats.json file
        with open(STREAM_STATS_FILE, 'r') as f:
            total_stream_stats = json.load(f)
        
        # Convert the resulting dataframes to dictionaries for JSON serialization
        stream_stats = stream_stats_raw.to_dict(orient='records')

        # Finally, we want to combine the total and protected stream lengths for each state
        # into a single dictionary
        for record in stream_stats:
            # There is a one to one mapping of state records between the total_stream_stats
            # and the protected stream_stats that were found. Thus, we just need to gather the
            # total stream length for each state and add it to the corresponding record.
            record['Total_Stream_Length_km'] = total_stream_stats[record['State']]['total_stream_length']

        globals.wotus_logger.info(f" - wotus_conus: Combined total and protected stream lengths for each state. Example: {stream_stats[0]}")

        # Similar process as above
        with open(WETLAND_STATS_FILE, 'r') as f:
            total_wetland_stats = json.load(f)
        
        wetland_stats = wetland_stats_raw.to_dict(orient='records')

        # globals.wotus_logger.info(f" - wotus_conus: Processing wetland records")
        for record in wetland_stats:
            # globals.wotus_logger.info(f" - wotus_conus: Processing wetland record for state: {record['State']}")
            # globals.wotus_logger.info(f" - wotus_conus: Protected wetland record: {record}")
            # globals.wotus_logger.info(f" - wotus_conus: Total wetland record for this state: {total_wetland_stats[record['State']]}")
            record['Total_Wetland_Acres'] = total_wetland_stats[record['State']]['total_wetlands_area']

        globals.wotus_logger.info(f" - wotus_conus: Combined total and protected wetland areas for each state. Example: {wetland_stats[0]}")

        return {
            'success': True,
            'message': 'WOTUS CONUS statistics calculated successfully.',
            'data': {
                'wetland_stats': wetland_stats,
                'stream_stats': stream_stats
            }
        }, 200
    
    except Exception as e:
        globals.wotus_logger.error(f" - wotus_conus: Error calculating WOTUS CONUS statistics: {e}")
        return {
            'success': False,
            'message': f"Error calculating WOTUS CONUS statistics: {str(e)}"
        }, 500