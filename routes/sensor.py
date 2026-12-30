from textwrap import indent
from flask import Blueprint, request
from apiflask import APIBlueprint
#from apiflask.fields import Integer, String, Boolean, Float, DateTime, List
#from apiflask.validators import Length, OneOf
from pydantic import BaseModel, Field

from services.sensor_service import check_bed_index_conflict, sensor_add_bulk_observations_fast, sensor_add_observation, sensor_get_observations, sensor_get_experiment_cards, sensor_update_observation, sensor_delete_observation, sensor_add_new_experiment  # get_sites, get_authors, search_articles, update_articles, search_resources, get_article_list
#import psycopg2
#from psycopg2.extras import RealDictCursor
import globals
import requests
import json
from datetime import datetime

#bp = Blueprint('sensor', __name__)
bp = APIBlueprint('sensor', __name__, tag='Sensor Data Management')

# Keep track of all of the API routes defined in this file that we want users
# to be able to access with valid API keys and authorized domains.  This list
# will be used in the app.py file to check if the requested route is authorized.
authorized_routes = []

class RouteResponseSchema(BaseModel):
    success: bool = Field(..., description="Indicates if the operation was successful")
    message: str = Field(..., description="A message providing additional information about the operation")
    data: list[dict] = Field([], description="The data returned by the operation, if any")


class SensorBedInputSchema(BaseModel):
    bed_index: int = Field(None, description="Bed index (0-7)", ge=0, le=7)
    name: str = Field(None, description="Name of the bed")


# exampleBedGETOutput = {
#     "success": True,
#     "message": "Retrieved 8 bed records",
#     "data": [
#         {
#             "bed_index": 0,
#             "name": "Archimedes"
#         },
#         {
#             "bed_index": 1,
#             "name": "Bohr"
#         },
#         {
#             "bed_index": 2,
#             "name": "Curie"
#         },
#         {
#             "bed_index": 3,
#             "name": "Darwin"
#         },
#         {
#             "bed_index": 4,
#             "name": "Einstein"
#         },
#         {
#             "bed_index": 5,
#             "name": "Franklin"
#         },
#         {
#             "bed_index": 6,
#             "name": "Galileo"
#         },
#         {
#             "bed_index": 7,
#             "name": "Hopper"
#         }
#     ]
# }

authorized_routes.append("/sensor/beds")


@bp.get("/sensor/beds")
@bp.input(SensorBedInputSchema, location='query') # GET route input schema
# @bp.output(RouteResponseSchema, example=exampleBedGETOutput)
def beds_route_get(query_data):
    """
    Route to retrieve bed data from the database with optional filtering.
    
    Query Parameters:
    - bed_index (int, optional): Specific bed index to retrieve (0-7)
    - name (str, optional): Filter by bed name (case-insensitive partial match)
    """
    # GET method - retrieve bed data
    # bed_index = request.args.get("bed_index", type=int)
    # name = request.args.get("name", type=str)
    bed_index = query_data.bed_index
    name = query_data.name
    
    globals.sensor_logger.info(f"Received GET request for beds: bed_index={bed_index}, name={name}")
    
    # Build WHERE conditions for the sensor_get_observations function
    where_conditions = []
    where_params = []
    
    if bed_index is not None:
        where_conditions.append("bed_index = %s")
        where_params.append(bed_index)  # Ensure bed_index is an integer

    if name is not None:
        where_conditions.append("name ILIKE %s")
        where_params.append(f"%{name}%")

    try:        
        # Use the sensor_service function to get beds
        success, message, data = sensor_get_observations(
            'beds', 
            where_conditions=where_conditions if where_conditions else None,
            where_params=where_params if where_params else None
        )
        
        if success:
            globals.sensor_logger.info(f"Retrieved {len(data)} bed records")
            return {
                'success': True, 
                'message': f"Retrieved {len(data)} bed records", 
                'data': data
            }
        else:
            globals.sensor_logger.error(f"Failed to retrieve beds: {message}")
            return {'success': False, 'message': message, 'data': None}, 500
        
    except Exception as e:
        error_msg = f"Error retrieving beds: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg, 'data': None}, 500


class SensorBulkBedInputSchema(BaseModel):
    beds: list[SensorBedInputSchema] = Field(..., description="List of bed records to add in bulk")


@bp.post("/sensor/beds")
@bp.input(SensorBulkBedInputSchema, location='json')
@bp.output(RouteResponseSchema)
def beds_route_post(json_data):
    """
    Handle fast bulk bed data uploads using execute_batch for better performance.

    Add multiple bed records to the database at once using optimized batch processing
    
    Note: All beds must have the same structure (identical keys) for optimal performance. This
    is managed by the Pydantic schema enforcement.
    """
    #data = request.get_json()
    data = json_data.dict()
    if not data:
        return {'success': False, 'message': 'No data provided'}, 400
    
    beds_list = data.get('beds')
    if not beds_list:
        return {'success': False, 'message': 'No beds array provided'}, 400
    
    if not isinstance(beds_list, list):
        return {'success': False, 'message': 'Beds must be provided as an array'}, 400
    
    if len(beds_list) == 0:
        return {'success': False, 'message': 'Empty beds array provided'}, 400
    
    globals.sensor_logger.info(f"Received POST request to fast bulk upload {len(beds_list)} beds")
    
    # Validate that all beds have the same structure for fast batch processing
    first_keys = set(beds_list[0].keys()) if beds_list else set()
    for i, bed in enumerate(beds_list):
        if not isinstance(bed, dict):
            return {'success': False, 'message': f'Bed entry {i} is not a valid object'}, 400
        
        if set(bed.keys()) != first_keys:
            return {'success': False, 'message': f'Bed entry {i} has different structure than first bed. All beds must have identical keys for fast bulk processing.'}, 400
        
        # Validate required bed_index field
        if 'bed_index' not in bed or bed['bed_index'] is None:
            return {'success': False, 'message': f'Bed entry {i} is missing required field: bed_index'}, 400

        # Validate bed_index field
        try:
            index_value = int(bed['bed_index'])
            if index_value < 0 or index_value > 7:
                return {'success': False, 'message': f'Bed entry {i} has invalid bed_index value - must be between 0 and 7'}, 400
            bed['bed_index'] = index_value

            # Check for index conflicts (simplified - no experiment dependency)
            has_conflict, conflict_message = check_bed_index_conflict(index_value)
            if has_conflict:
                globals.sensor_logger.warning(f"Bed index conflict detected for bed entry {i}: {conflict_message}")
                return {'success': False, 'message': f'Bed entry {i}: Index conflict - {conflict_message}'}, 409
                
        except (ValueError, TypeError):
            return {'success': False, 'message': f'Bed entry {i} has invalid bed_index value - must be an integer between 0 and 7'}, 400

    try:
        # Use the fast sensor_service function to add bulk beds
        success, message, record_ids = sensor_add_bulk_observations_fast('beds', beds_list)
        
        if success:
            globals.sensor_logger.info(f"Fast bulk bed upload completed successfully: {len(beds_list)} beds processed")
            
            return {
                'success': True,
                'message': message,
                'data': [
                    {
                        'total_processed': len(beds_list),
                        'record_ids': [record_id[0] if isinstance(record_id, (list, tuple)) else record_id for record_id in record_ids] if record_ids else []
                    }
                ]
            }
        else:
            globals.sensor_logger.error(f"Failed to upload fast bulk beds: {message}")
            return {'success': False, 'message': message}, 500
            
    except Exception as e:
        error_msg = f"Error during fast bulk bed upload: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg}, 500



class SensorInputSchema(BaseModel):
    sensor_id: int = Field(None, description="ID of the sensor")
    name: str = Field(None, description="Name of the sensor")

authorized_routes.append("/sensor/sensors")

@bp.get("/sensor/sensors")
@bp.input(SensorInputSchema, location='query')
@bp.output(RouteResponseSchema)
def sensors_route_get(query_data):
    """
    Route to retrieve sensor metadata, such as sensor ID and name, from the database with optional filtering.
    
    Query Parameters:
    - sensor_id (int, optional): Specific sensor ID to retrieve
    - name (str, optional): Filter by sensor name (case-insensitive partial match)
    """
    # GET method - retrieve sensor data
    # sensor_id = request.args.get("sensor_id")
    # name = request.args.get("name")
    sensor_id = query_data.sensor_id
    name = query_data.name
    
    globals.sensor_logger.info(f"Received GET request for sensors: sensor_id={sensor_id}, name={name}")
    
    try:
        # Build WHERE conditions for the sensor_get_observations function
        where_conditions = []
        where_params = []
        
        if sensor_id is not None:
            where_conditions.append("sensor_id = %s")
            where_params.append(sensor_id)  # Ensure sensor_id is an integer
        
        if name is not None:
            where_conditions.append("name ILIKE %s")
            where_params.append(f"%{name}%")
        
        # Use the sensor_service function to get sensors
        success, message, data = sensor_get_observations(
            'sensors', 
            where_conditions=where_conditions if where_conditions else None,
            where_params=where_params if where_params else None
        )
        
        if success:
            globals.sensor_logger.info(f"Retrieved {len(data)} sensor records")
            return {
                'success': True, 
                'message': f"Retrieved {len(data)} sensor records", 
                'data': data
            }
        else:
            globals.sensor_logger.error(f"Failed to retrieve sensors: {message}")
            return {'success': False, 'message': message}, 500
        
    except Exception as e:
        error_msg = f"Error retrieving sensors: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg}, 500


# class BulkSensorInputSchema(BaseModel):
#     sensors: list[SensorInputSchema] = Field(..., description="List of sensor records to add")

@bp.post("/sensor/sensors")
# @bp.input(BulkSensorInputSchema, location='json')
# @bp.output(RouteResponseSchema)
def sensors_route_post(json_data):
    """
    Handle fast bulk sensor data uploads using batch processing for better performance.
    
    Note: All sensors must have the same structure (identical keys) for optimal performance.
    """
    data = request.get_json()
    #data = json_data.dict()
    if not data:
        return {'success': False, 'message': 'No data provided', 'data': None}, 400
    
    sensors_list = data.get('sensors')
    if not sensors_list:
        return {'success': False, 'message': 'No sensors array provided', 'data': None}, 400
    
    if not isinstance(sensors_list, list):
        return {'success': False, 'message': 'Sensors must be provided as an array', 'data': None}, 400
    
    if len(sensors_list) == 0:
        return {'success': False, 'message': 'Empty sensors array provided', 'data': None}, 400
    
    globals.sensor_logger.info(f"Received POST request to fast bulk upload {len(sensors_list)} sensors")
    
    # Validate that all sensors have the same structure for fast batch processing
    first_keys = set(sensors_list[0].keys()) if sensors_list else set()
    for i, sensor in enumerate(sensors_list):
        if not isinstance(sensor, dict):
            return {'success': False, 'message': f'Sensor entry {i} is not a valid object', 'data': None}, 400
        
        if set(sensor.keys()) != first_keys:
            return {'success': False, 'message': f'Sensor entry {i} has different structure than first sensor. All sensors must have identical keys for fast bulk processing.', 'data': None}, 400

    try:
        # Use the fast sensor_service function to add bulk sensors
        success, message, record_ids = sensor_add_bulk_observations_fast('sensors', sensors_list)
        
        if success:
            globals.sensor_logger.info(f"Fast bulk sensor upload completed successfully: {len(sensors_list)} sensors processed")
            
            return {
                'success': True,
                'message': message,
                'data': [
                    {
                        'total_processed': len(sensors_list),
                        'record_ids': [record_id[0] if isinstance(record_id, (list, tuple)) else record_id for record_id in record_ids] if record_ids else []
                    }
                ]
            }
        else:
            globals.sensor_logger.error(f"Failed to upload fast bulk sensors: {message}")
            return {'success': False, 'message': message, 'data': None}, 500
            
    except Exception as e:
        error_msg = f"Error during fast bulk sensor upload: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg, 'data': None}, 500


class SensorConfigurationInputSchema(BaseModel):
    exp_id: int = Field(None, description="Associated experiment ID")
    sensor_id: int = Field(None, description="Associated sensor ID")
    depth: float = Field(None, description="Sensor depth measurement")
    address: str = Field(None, description="Sensor address (e.g., IP address, hardware address)")

sensorConfigurationExample = {
    "exp_id": 1,
    "sensor_id": 2,
    "depth": 10.5,
    "address": "a"
}

#authorized_routes.append("/sensor/sensor_configuration")

@bp.get("/sensor/sensor_configuration")
@bp.input(SensorConfigurationInputSchema, location='query', example=sensorConfigurationExample) # GET route input schema
@bp.output(RouteResponseSchema)
def sensor_config_route_get(query_data):
    """
    Route to retrieve sensor configuration data from the database with optional filtering.
    
    Query Parameters:
    - exp_id (int, optional): Filter by experiment ID
    - sensor_id (int, optional): Filter by sensor ID
    - depth (float, optional): Filter by exact depth value
    - address (str, optional): Filter by sensor address (case-insensitive partial match)
    """
    # GET method - retrieve sensor configuration data
    # exp_id = request.args.get("exp_id")
    # sensor_id = request.args.get("sensor_id")
    # depth = request.args.get("depth")
    # address = request.args.get("address")
    exp_id = query_data.exp_id
    sensor_id = query_data.sensor_id
    depth = query_data.depth
    address = query_data.address
    
    globals.sensor_logger.info(f"Received GET request for sensor_configuration: exp_id={exp_id}, sensor_id={sensor_id}, depth={depth}, address={address}")
    
    try:
        # Build WHERE conditions for the sensor_get_observations function
        where_conditions = []
        where_params = []
        
        if exp_id:
            where_conditions.append("exp_id = %s")
            where_params.append(int(exp_id))  # Ensure exp_id is an integer
        
        if sensor_id:
            where_conditions.append("sensor_id = %s")
            where_params.append(int(sensor_id))  # Ensure sensor_id is an integer
        
        if depth:
            try:
                depth_value = float(depth)
                where_conditions.append("depth = %s")
                where_params.append(depth_value)
            except ValueError:
                return {'success': False, 'message': 'Invalid depth value - must be a number'}, 400
        
        if address:
            where_conditions.append("address ILIKE %s")
            where_params.append(f"%{address}%")
        
        # Use the sensor_service function to get sensor configurations
        success, message, data = sensor_get_observations(
            'sensor_configuration', 
            where_conditions=where_conditions if where_conditions else None,
            where_params=where_params if where_params else None
        )
        
        if success:
            globals.sensor_logger.info(f"Retrieved {len(data)} sensor configuration records")
            return {
                'success': True, 
                'message': f"Retrieved {len(data)} sensor configuration records", 
                'data': data
            }
        else:
            globals.sensor_logger.error(f"Failed to retrieve sensor configurations: {message}")
            return {'success': False, 'message': message}, 500
        
    except Exception as e:
        error_msg = f"Error retrieving sensor configurations: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg}, 500
    

# class BulkSensorConfigurationInputSchema(BaseModel):
#     sensor_configurations: list[SensorConfigurationInputSchema] = Field(..., description="List of sensor configuration records to add")

@bp.post("/sensor/sensor_configuration")
# @bp.input(BulkSensorConfigurationInputSchema, location='json')
# @bp.output(RouteResponseSchema)
def sensor_config_route_post(json_data):
    """
    Handle fast bulk sensor configuration data uploads using batch processing for better performance.
    
    Note: All sensor configurations must have the same structure (identical keys) for optimal performance.
    """
    data = request.get_json()
    #data = json_data.dict()
    if not data:
        return {'success': False, 'message': 'No data provided', 'data': None}, 400
    
    configurations_list = data.get('sensor_configurations')
    if not configurations_list:
        return {'success': False, 'message': 'No sensor_configurations array provided', 'data': None}, 400
    
    if not isinstance(configurations_list, list):
        return {'success': False, 'message': 'Sensor configurations must be provided as an array', 'data': None}, 400
    
    if len(configurations_list) == 0:
        return {'success': False, 'message': 'Empty sensor_configurations array provided', 'data': None}, 400
    
    globals.sensor_logger.info(f"Received POST request to fast bulk upload {len(configurations_list)} sensor configurations")
    
    # Validate that all sensor configurations have the same structure for fast batch processing
    first_keys = set(configurations_list[0].keys()) if configurations_list else set()
    for i, config in enumerate(configurations_list):
        if not isinstance(config, dict):
            return {'success': False, 'message': f'Sensor configuration entry {i} is not a valid object', 'data': None}, 400
        
        if set(config.keys()) != first_keys:
            return {'success': False, 'message': f'Sensor configuration entry {i} has different structure than first configuration. All configurations must have identical keys for fast bulk processing.', 'data': None}, 400
        
        # Validate required fields
        if not config.get('exp_id'):
            return {'success': False, 'message': f'Sensor configuration entry {i} is missing required field: exp_id', 'data': None}, 400
        
        if not config.get('sensor_id'):
            return {'success': False, 'message': f'Sensor configuration entry {i} is missing required field: sensor_id', 'data': None}, 400
        
        # Validate numeric fields if provided
        if 'exp_id' in config and config['exp_id'] is not None:
            try:
                exp_id_value = int(config['exp_id'])
                config['exp_id'] = exp_id_value
            except (ValueError, TypeError):
                return {'success': False, 'message': f'Sensor configuration entry {i} has invalid exp_id value - must be an integer', 'data': None}, 400
        
        if 'sensor_id' in config and config['sensor_id'] is not None:
            try:
                sensor_id_value = int(config['sensor_id'])
                config['sensor_id'] = sensor_id_value
            except (ValueError, TypeError):
                return {'success': False, 'message': f'Sensor configuration entry {i} has invalid sensor_id value - must be an integer', 'data': None}, 400
        
        if 'depth' in config and config['depth'] is not None:
            try:
                depth_value = float(config['depth'])
                config['depth'] = depth_value
            except (ValueError, TypeError):
                return {'success': False, 'message': f'Sensor configuration entry {i} has invalid depth value - must be a number', 'data': None}, 400
    
    try:
        # Use the fast sensor_service function to add bulk sensor configurations
        success, message, record_ids = sensor_add_bulk_observations_fast('sensor_configuration', configurations_list)
        
        if success:
            globals.sensor_logger.info(f"Fast bulk sensor configuration upload completed successfully: {len(configurations_list)} configurations processed")
            
            return {
                'success': True,
                'message': message,
                'data': [
                    {
                        'total_processed': len(configurations_list),
                        'record_ids': record_ids if record_ids else []
                    }
                ]
            }
        else:
            globals.sensor_logger.error(f"Failed to upload fast bulk sensor configurations: {message}")
            return {'success': False, 'message': message, 'data': None}, 500
            
    except Exception as e:
        error_msg = f"Error during fast bulk sensor configuration upload: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg, 'data': None}, 500



class SensorObservationInputSchema(BaseModel):
    obs_id: int = Field(None, description="Observation ID")
    exp_id: int = Field(None, description="Experiment ID")
    bed_index: int = Field(None, description="Bed index")
    sensor_id: int = Field(None, description="Sensor ID")
    measurement: str = Field(None, description="Measurement type")
    isIrrigating: bool = Field(None, description="Irrigation status")
    timestamp_start: str = Field(None, description="Start timestamp (ISO 8601 format)")
    timestamp_end: str = Field(None, description="End timestamp (ISO 8601 format)")
    limit: int = Field(None, description="Maximum number of records to return", ge=1, le=999)
    offset: int = Field(None, description="Number of records to skip (for pagination)", ge=0)


#authorized_routes.append("/sensor/observations")
@bp.route("/sensor/observations", methods=["GET"])
@bp.input(SensorObservationInputSchema, location='query') # GET route input schema
@bp.output(RouteResponseSchema)
def observations_route_get(query_data):
    """
    Retrieve observation data from the database with optional filtering.
    
    Query Parameters:
    - obs_id (int, optional): Specific observation ID to retrieve
    - exp_id (int, optional): Filter by experiment ID
    - bed_index (int, optional): Filter by bed index
    - sensor_id (int, optional): Filter by sensor ID
    - measurement (str, optional): Filter by measurement type (case-insensitive partial match)
    - isIrrigating (bool, optional): Filter by irrigation status
    - timestamp_start (str, optional): Filter observations after this timestamp (ISO 8601 format)
    - timestamp_end (str, optional): Filter observations before this timestamp (ISO 8601 format)
    - limit (int, optional): Maximum number of records to return
    - offset (int, optional): Number of records to skip (for pagination)
    """
    # GET method - retrieve observation data
    # exp_id = request.args.get("exp_id")
    # bed_index = request.args.get("bed_index")
    # sensor_id = request.args.get("sensor_id")
    # obs_id = request.args.get("obs_id")
    # measurement = request.args.get("measurement")
    # isIrrigating = request.args.get("isIrrigating")
    # timestamp_start = request.args.get("timestamp_start")
    # timestamp_end = request.args.get("timestamp_end")
    exp_id = query_data.exp_id
    bed_index = query_data.bed_index
    sensor_id = query_data.sensor_id
    obs_id = query_data.obs_id
    measurement = query_data.measurement
    isIrrigating = query_data.isIrrigating
    timestamp_start = query_data.timestamp_start
    timestamp_end = query_data.timestamp_end

    # limit = request.args.get("limit", type=int)
    # offset = request.args.get("offset", type=int)
    limit = query_data.limit
    offset = query_data.offset

    # if limit is not None and (limit <= 0 or limit > 1000):
    #     return {'success': False, 'message': 'Limit must be between 1 and 1000'}, 400
    # if offset is not None and offset < 0:
    #     return {'success': False, 'message': 'Offset must be 0 or greater'}, 400

    globals.sensor_logger.info(f"observations_route_get: Received GET request for observations: exp_id={exp_id}, bed_index={bed_index}, sensor_id={sensor_id}, obs_id={obs_id}, measurement={measurement}")
    if limit is not None:
        globals.sensor_logger.info(f"observations_route_get: Applying limit: {limit}")
    if offset is not None:
        globals.sensor_logger.info(f"observations_route_get: Applying offset: {offset}")

    # Build WHERE conditions for the sensor_get_observations function
    where_conditions = []
    where_params = []
    
    if exp_id:
        where_conditions.append("exp_id = %s")
        where_params.append(int(exp_id))  # Ensure exp_id is an integer

    if bed_index:
        where_conditions.append("bed_index = %s")
        where_params.append(int(bed_index))  # Ensure bed_index is an integer
    
    if sensor_id:
        where_conditions.append("sensor_id = %s")
        where_params.append(int(sensor_id))  # Ensure sensor_id is an integer
    
    if obs_id:
        where_conditions.append("obs_id = %s")
        where_params.append(int(obs_id))  # Ensure obs_id is an integer

    if measurement:
        where_conditions.append("measurement ILIKE %s")
        where_params.append(f"%{measurement}%")

    if isIrrigating is not None:
        where_conditions.append("isIrrigating = %s")
        where_params.append(bool(isIrrigating))
    
    if timestamp_start:
        where_conditions.append("timestamp >= %s")
        where_params.append(timestamp_start)
    
    if timestamp_end:
        where_conditions.append("timestamp <= %s")
        where_params.append(timestamp_end)

    try:        
        # Use the sensor_service function to get observations
        globals.sensor_logger.info(f"observations_route_get: Retrieving observations with conditions: {where_conditions}, params: {where_params}")
        success, message, data = sensor_get_observations(
            'observations', 
            where_conditions=where_conditions if where_conditions else None,
            where_params=where_params if where_params else None,
            limit=limit,
            offset=offset
        )
        
        if success:
            globals.sensor_logger.info(f"Retrieved {len(data)} observation records")
            return {
                'success': True, 
                'message': f"Retrieved {len(data)} observation records", 
                'data': data
            }
        else:
            globals.sensor_logger.error(f"Failed to retrieve observations: {message}")
            return {'success': False, 'message': message}, 500
        
    except Exception as e:
        error_msg = f"Error retrieving observations: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg}, 500


# class ObservationInputSchema(BaseModel):
#     exp_id: int = Field(..., description="Associated experiment ID")
#     sensor_id: int = Field(..., description="Associated sensor ID")
#     bed_index: int = Field(..., description="Associated bed index", ge=0, le=7)
#     timestamp: datetime = Field(..., description="Observation timestamp in ISO 8601 format")
#     measurement: str = Field(..., description="Type of measurement (e.g., temperature, humidity)")
#     isIrrigating: bool = Field(..., description="Indicates if irrigation was active during measurement")
#     value: float = Field(..., description="Measured value")
#     units: str = Field(..., description="Units of measurement (e.g., °C, %, ppm)")


# class BulkObservationInputSchema(BaseModel):
#     observations: list[ObservationInputSchema] = Field(..., description="List of observation records to add")

@bp.route("/sensor/observations", methods=["POST"])
# @bp.input(BulkObservationInputSchema, location='json')  # POST route input schema
# @bp.output(RouteResponseSchema)
def observations_route_post(json_data):
    """
    Handle fast bulk observation data uploads using execute_batch for better performance.
    
    Add multiple observation records to the database at once using optimized batch processing
    
    Note: All observations must have the same structure (identical keys) for optimal performance.
    This is handled by the Pydantic schema, which will enforce the same structure and output errors if not.
    """
    data = request.get_json()
    #data = json_data.dict()
    if not data:
        return {'success': False, 'message': 'No data provided'}, 400
    
    observations_list = data.get('observations')
    if not observations_list:
        return {'success': False, 'message': 'No observations array provided'}, 400
    
    if not isinstance(observations_list, list):
        return {'success': False, 'message': 'Observations must be provided as an array'}, 400
    
    if len(observations_list) == 0:
        return {'success': False, 'message': 'Empty observations array provided'}, 400
    
    globals.sensor_logger.info(f"Received POST request to fast bulk upload {len(observations_list)} observations")
    
    # Validate that all observations have the same structure for fast batch processing
    # IMPORTANT: All of the fields provided via the ObservationInputSchema are validated by Pydantic already.
    # Keeping this here for extra safety in case the input schema changes in the future.
    first_keys = set(observations_list[0].keys()) if observations_list else set()
    for i, observation in enumerate(observations_list):
        if not isinstance(observation, dict):
            return {
                'success': False,
                'message': f'Observation entry {i} is not a valid object',
                'data': None
                }, 400
        
        if set(observation.keys()) != first_keys:
            return {
                'success': False,
                'message': f'Observation entry {i} has different structure than first observation. All observations must have identical keys for fast bulk processing.',
                'data': None
                }, 400
        
        # Validate required fields
        if not observation.get('exp_id'):
            globals.sensor_logger.error(f"Observation entry {i} has exp_id: {observation.get('exp_id')}")
            return {'success': False, 'message': f'Observation entry {i} is missing required field: exp_id', 'data': None}, 400

        # The bed_index value must be in the range of 0-7.
        if (observation.get('bed_index') is None or
            observation.get('bed_index') < 0 or
            observation.get('bed_index') > 7):
            globals.sensor_logger.error(f"Observation entry {i} has bed_index: {observation.get('bed_index')}")
            return {'success': False, 'message': f'Observation entry {i} is missing required field: bed_index', 'data': None}, 400

        if not observation.get('sensor_id'):
            globals.sensor_logger.error(f"Observation entry {i} has sensor_id: {observation.get('sensor_id')}")
            return {'success': False, 'message': f'Observation entry {i} is missing required field: sensor_id', 'data': None}, 400
        
        # Validate numeric fields if provided
        if 'exp_id' in observation and observation['exp_id'] is not None:
            try:
                exp_id_value = int(observation['exp_id'])
                observation['exp_id'] = exp_id_value
            except (ValueError, TypeError):
                return {'success': False, 'message': f'Observation entry {i} has invalid exp_id value - must be an integer', 'data': None}, 400
        
        if 'bed_index' in observation and observation['bed_index'] is not None:
            try:
                bed_id_value = int(observation['bed_index'])
                observation['bed_index'] = bed_id_value
            except (ValueError, TypeError):
                return {'success': False, 'message': f'Observation entry {i} has invalid bed_index value - must be an integer', 'data': None}, 400

        if 'sensor_id' in observation and observation['sensor_id'] is not None:
            try:
                sensor_id_value = int(observation['sensor_id'])
                observation['sensor_id'] = sensor_id_value
            except (ValueError, TypeError):
                return {'success': False, 'message': f'Observation entry {i} has invalid sensor_id value - must be an integer', 'data': None}, 400

        if 'value' in observation and observation['value'] is not None:
            try:
                value_float = float(observation['value'])
                observation['value'] = value_float
            except (ValueError, TypeError):
                return {'success': False, 'message': f'Observation entry {i} has invalid value - must be a number', 'data': None}, 400
    
    try:
        # Use the fast sensor_service function to add bulk observations
        success, message, record_ids = sensor_add_bulk_observations_fast('observations', observations_list)
        
        if success:
            globals.sensor_logger.info(f"Fast bulk observation upload completed successfully: {len(observations_list)} observations processed")
            
            return {
                'success': True,
                'message': message,
                'data': [
                    {
                        'total_processed': len(observations_list),
                        'record_ids': [record_id[0] if isinstance(record_id, (list, tuple)) else record_id for record_id in record_ids] if record_ids else []
                    }
                ]
            }
        else:
            globals.sensor_logger.error(f"Failed to upload fast bulk observations: {message}")
            return {'success': False, 'message': message, 'data': None}, 500
            
    except Exception as e:
        error_msg = f"Error during fast bulk observation upload: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg, 'data': None}, 500


class SensorSoilTypeGETDELETEInputSchema(BaseModel):
    soil_type_id: int = Field(None, description="ID of the soil type to retrieve")

class SensorSoilTypePOSTPUTInputSchema(BaseModel):
    name: str = Field(..., description="Name of the soil type")
    description: str = Field(None, description="Description of the soil type")

@bp.route("/sensor/soil_types", methods=["GET"])
@bp.input(SensorSoilTypeGETDELETEInputSchema, location='query')
@bp.output(RouteResponseSchema)
def soil_types_route_get(query_data):
    """
    Route to retrieve soil types based on the provided soil_type_id.

    Query Parameter:
        - soil_type_id (int, optional): ID of the soil type to retrieve. If not provided, all soil types will be retrieved.
    
    Returns a JSON response with success status, message, and data containing the soil type records.
    """
    #soil_type_id = request.args.get("soil_type_id", type=int)
    soil_type_id = query_data.soil_type_id
    if soil_type_id:
        # Retrieve specific soil type data using the fast sensor service function to retrieve observations
        success, message, data = sensor_get_observations(
            table_name='soil_types',
            where_conditions=[f"soil_type_id = %s"],
            where_params=[soil_type_id],
            limit=1
        )
    else:
        # Retrieve all soil types
        success, message, data = sensor_get_observations(
            table_name='soil_types',
            where_conditions=None,
            where_params=None,
            limit=None
        )

    return {"success": success, "message": message, "data": data}


@bp.route("/sensor/soil_types", methods=["POST"])
@bp.input(SensorSoilTypePOSTPUTInputSchema, location='json')
@bp.output(RouteResponseSchema)
def soil_types_route_post(json_data):
    """
    Route to add a new soil type to the soil types database table.

    Expects a JSON payload with the soil type details, including the name and description.
        - name (str): Name of the soil type (required)
        - description (str, optional): Description of the soil type

    Returns a JSON response with success status, message, and the ID of the newly added soil type.
    """
    #new_soil_type = request.json
    new_soil_type = json_data.dict()
    success, message, soil_type_id = sensor_add_observation(
        table_name='soil_types',
        data=new_soil_type
    )
    return {"success": success, "message": message, "soil_type_id": soil_type_id}


@bp.route("/sensor/soil_types", methods=["PUT"])
@bp.input(SensorSoilTypePOSTPUTInputSchema, location='json')
@bp.output(RouteResponseSchema)
def soil_types_route_put(json_data, query_data):
    """
    Route to update an existing soil type in the soil types database table.

    Query Parameter:
        - soil_type_id (int): ID of the soil type to update (required)

    Expects a JSON payload with the updated soil type details, including the name and description.
        - name (str): Name of the soil type (required)
        - description (str, optional): Description of the soil type

    Returns a JSON response with success status, message, and the number of updated records.
    """
    #soil_type_id = request.args.get("soil_type_id")
    soil_type_id = query_data.soil_type_id
    #updated_soil_type = request.json
    updated_soil_type = json_data.dict()
    success, message, updated_records = sensor_update_observation(
        table_name='soil_types',
        update_data=updated_soil_type,
        where_conditions=["soil_type_id = %s"],
        where_params=[soil_type_id]
    )
    return {"success": success, "message": message, "updated_records": updated_records}


@bp.route("/sensor/soil_types", methods=["DELETE"])
@bp.input(SensorSoilTypeGETDELETEInputSchema, location='json')
@bp.output(RouteResponseSchema)
def soil_types_route_delete(json_data):
    """
    Route to delete an existing soil type from the soil types database table.

    Expects a JSON payload with the soil type ID to delete.
        - soil_type_id (int): ID of the soil type to delete (required)

    Returns a JSON response with success status, message, and the number of deleted records.
    """
    #soil_type_id = request.args.get("soil_type_id")
    soil_type_id = json_data.soil_type_id
    success, message, deleted_records = sensor_delete_observation(
        table_name='soil_types',
        where_conditions=["soil_type_id = %s"],
        where_params=[soil_type_id]
    )
    return {"success": success, "message": message, "deleted_records": deleted_records}



class ExperimentCardQuerySchema(BaseModel):
    exp_id: int = Field(None, description="Specific experiment ID to retrieve")
    name: str = Field(None, description="Filter by experiment name")
    active: bool = Field(None, description="Filter by active status (true/false)")
    description: str = Field(None, description="Filter by experiment description")

authorized_routes.append("/sensor/experiment_card")
@bp.get("/sensor/experiment_card")
@bp.input(ExperimentCardQuerySchema, location='query')
@bp.output(RouteResponseSchema)
def experiment_card_route(query_data):
    """
    Retrieve comprehensive experiment data including beds, soil types, sensors, sensor configurations, and the latest observations
    
    Database Schema Support:
    - experiments: exp_id (PK), name, start_date, end_date, active, poll_interval, description
    - beds: bed_index (PK, 0-7), name
    - bed_configuration: exp_id (FK), bed_index (FK), soil_type_id (FK), irrig_mode, irrig_rate, irrig_total, irrig_start, irrig_stop
    - sensors: sensor_id (PK), name, description
    - sensor_configuration: exp_id (FK), bed_index (FK), sensor_id (FK), depth, address
    - observations: obs_id (PK), exp_id (FK), bed_index (FK), sensor_id (FK), timestamp, measurement, value, units

    Query Parameters:
    - exp_id (optional): Specific experiment ID to retrieve. If not provided, returns all experiments.
    - active (optional): Filter by active status (true/false). If not provided, returns all experiments regardless of active status.
    
    Notes:
    - Sensors are nested under beds rather than at the experiment level
    - Bed configuration data comes from bed_configuration table
    - Sensor address and depth data comes from sensor_configuration table
    - Observations use composite foreign key (exp_id, bed_index, sensor_id) from sensor_configuration
    - Latest observations are grouped by measurement type for each sensor
    - Bed index field included (0-7 range constraint)
    - All timestamps returned in ISO 8601 format
    """
    # exp_id = request.args.get("exp_id")
    # name = request.args.get("name")
    # active = request.args.get("active")
    # description = request.args.get("description")
    exp_id = query_data.exp_id
    name = query_data.name
    active = query_data.active
    description = query_data.description

    globals.sensor_logger.info(f"Received GET request for experiment_card: exp_id={exp_id}, active={active}")

    # Convert exp_id to int if provided
    exp_id_int = None
    if exp_id:
        try:
            exp_id_int = int(exp_id)
        except ValueError:
            return {'success': False, 'message': 'Invalid exp_id - must be an integer'}, 400
        
    # Convert active to boolean if provided
    if active is not None:
        if active.lower() in ['true', '1', 'yes']:
            active = True
        elif active.lower() in ['false', '0', 'no']:
            active = False
        else:
            return {'success': False, 'message': 'Invalid active value - must be true or false'}, 400
    

    try:
        # Use the new nested service layer function to get experiment cards
        success, message, data = sensor_get_experiment_cards(exp_id=exp_id_int, name=name, active=active, description=description)
        
        if success:
            return {
                'success': True,
                'message': message,
                'data': data['experiments']
                }
        else:
            globals.sensor_logger.error(f"Failed to retrieve experiment cards: {message}")
            return {'success': False, 'message': message}, 500
            
    except Exception as e:
        error_msg = f"Error retrieving experiment cards: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return {'success': False, 'message': error_msg}, 500


# class SensorConfigurationInputSchema(BaseModel):
#     sensor_id: int = Field(None, description="ID of the sensor (if existing)")
#     name: str = Field(None, description="Name of the sensor (for new sensors)")
#     description: str = Field(None, description="Description of the sensor (for new sensors)")
#     address: str = Field(..., description="Address of the sensor")
#     depth: float = Field(..., description="Depth of the sensor in cm")

# class BedConfigurationInputSchema(BaseModel):
#     bed_index: int = Field(..., description="Index of the bed (0-7)", ge=0, le=7)
#     soil_type_id: int = Field(..., description="Soil type ID associated with the bed")
#     irrig_mode: str = Field(..., description="Irrigation mode for the bed")
#     irrig_rate: float = Field(..., description="Irrigation rate for the bed")
#     irrig_total: float = Field(..., description="Total irrigation amount for the bed")
#     irrig_profile: list[datetime] = Field(..., description="Irrigation profile timestamps for the bed")
#     sensor_configurations: list[SensorConfigurationInputSchema] = Field(..., description="List of sensor configurations for the bed. Each sensor configuration includes sensor ID (if existing) or name/description (for new sensors), address, and depth.")

# class ExperimentInputSchema(BaseModel):
#     name: str = Field(..., description="Name of the experiment")
#     description: str = Field(None, description="Description of the experiment")
#     start_date: datetime = Field(..., description="Start date of the experiment in ISO 8601 format")
#     end_date: datetime = Field(..., description="End date of the experiment in ISO 8601 format")
#     active: bool = Field(..., description="Whether the experiment is active")
#     poll_interval: int = Field(..., description="Polling interval in seconds")
#     bed_configurations: list[BedConfigurationInputSchema] = Field(..., description="List of bed configurations associated with the experiment. Each bed configuration includes soil type, irrigation settings, and a list of sensor configurations.")


@bp.route("/sensor/new_experiment", methods=["POST"])
#@bp.input(ExperimentInputSchema, location='json')
def new_experiment_route(json_data):
    """
    Handle adding a new experiment, including all of the beds, sensors and their configurations associated with the experiment.
    
    Database Schema:
    - experiments: exp_id (PK), name, start_date, end_date, active, poll_interval, description
    - beds: bed_index (PK, 0-7), name
    - soil_types: soil_type_id (PK), name, description
    - bed_configuration: exp_id (FK), bed_index (FK), soil_type_id (FK), irrig_mode, irrig_rate, irrig_total, irrig_start, irrig_stop (composite PK)
    - sensors: sensor_id (PK), name, description
    - sensor_configuration: exp_id (FK), bed_index (FK), sensor_id (FK), depth, address (composite PK)
    
    Notes:
    - Bed index must be between 0-7 (inclusive)
    - Sensors are created in sensors table with name/description only
    - Sensor configuration (address/depth) stored in sensor_configuration table
    - All operations are performed in a single database transaction
    - Foreign key relationships automatically established between all tables
    """
    globals.sensor_logger.info("new_experiment_route: Received POST request to add new experiment with beds and sensors")
    experiment_data = request.get_json()
    #experiment_data = json_data.dict()

    globals.sensor_logger.debug(f"new_experiment_route: Experiment data received: {experiment_data}")

    # Validate the incoming data
    if not experiment_data:
        return {'success': False, 'message': 'No experiment data provided'}, 400

    # Call the service layer to add the new experiment
    success, message, exp_id = sensor_add_new_experiment(experiment_data)

    globals.sensor_logger.info(f"new_experiment_route: New experiment addition result: success={success}, message={message}, exp_id={exp_id}")

    if success:
        return {'success': True, 'message': message, 'experiment_id': exp_id}, 201
    else:
        globals.sensor_logger.error(f"Failed to add new experiment: {message}")
        return {'success': False, 'message': message}, 500



if __name__ == "__main__":
    # Example usage of the experiment routes
    #import requests
    
    # GET Examples for experiments
    print("=== EXPERIMENT GET EXAMPLES ===")
    
    # Get all experiments
    print("\n1. Get all experiments:")
    response = requests.get("https://agwater.org:5556/sensor/experiments")
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Success: {data['success']}")
        print(f"Message: {data['message']}")
        print(f"Data count: {len(data.get('data', []))}")

    # Get specific experiment by ID
    print("\n2. Get experiment by ID (exp_id=1):")
    response = requests.get("https://agwater.org:5556/sensor/experiments?exp_id=1")
    print(f"Status: {response.status_code}")

    # Search experiments by name
    print("\n3. Search experiments by name (name='greenhouse'):")
    response = requests.get("https://agwater.org:5556/sensor/experiments?name=greenhouse")
    print(f"Status: {response.status_code}")

    # Filter by active status
    print("\n4. Get only active experiments:")
    response = requests.get("https://agwater.org:5556/sensor/experiments?active=true")
    print(f"Status: {response.status_code}")

    # Search experiments by description
    print("\n5. Search experiments by description:")
    response = requests.get("https://agwater.org:5556/sensor/experiments?description=greenhouse")
    print(f"Status: {response.status_code}")

    # Combine multiple filters
    print("\n6. Search active experiments with name containing 'test':")
    response = requests.get("https://agwater.org:5556/sensor/experiments?active=true&name=test")
    print(f"Status: {response.status_code}")

    # POST Examples for experiments
    print("\n\n=== EXPERIMENT POST EXAMPLES ===")
    
    # Add a new experiment
    print("\n1. Add a new experiment:")
    experiment_data = {
        "name": "Automated Greenhouse Study",
        "description": "Long-term study of automated irrigation systems in greenhouse environments",
        "start_date": "2025-08-12T08:00:00Z",
        "end_date": "2025-12-31T18:00:00Z",
        "active": True,
        "poll_interval": 300  # 5 minutes
    }
    
    headers = {"Content-Type": "application/json"}
    response = requests.post("https://agwater.org:5556/sensor/experiments", json=experiment_data, headers=headers)
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Success: {data['success']}")
        print(f"Message: {data['message']}")
        print(f"New Experiment ID: {data.get('exp_id')}")
    
    # Add experiment with minimal data (only name)
    print("\n2. Add experiment with minimal data:")
    minimal_experiment = {
        "name": "Simple Test Experiment",
        "description": "Basic test experiment for validation"
    }
    
    response = requests.post("https://agwater.org:5556/sensor/experiments", json=minimal_experiment, headers=headers)
    print(f"Status: {response.status_code}")
    
    # Add experiment with all fields
    print("\n3. Add experiment with all fields:")
    complete_experiment = {
        "name": "Complete Field Study",
        "description": "Comprehensive field study examining soil moisture and plant growth under various irrigation schedules",
        "start_date": "2025-09-01T06:00:00Z",
        "end_date": "2025-11-30T20:00:00Z",
        "active": False,
        "poll_interval": 1800  # 30 minutes
    }
    
    response = requests.post("https://agwater.org:5556/sensor/experiments", json=complete_experiment, headers=headers)
    print(f"Status: {response.status_code}")

    # Add experiment focusing on description field
    print("\n4. Add experiment with detailed description:")
    descriptive_experiment = {
        "name": "pH Monitoring Study",
        "description": "Multi-season study tracking soil pH changes in response to different fertilizer applications and irrigation water quality",
        "active": True,
        "poll_interval": 600  # 10 minutes
    }
    
    response = requests.post("https://agwater.org:5556/sensor/experiments", json=descriptive_experiment, headers=headers)
    print(f"Status: {response.status_code}")
    

    print("\n=== BED GET EXAMPLES ===")

    # Get all beds
    response = requests.get("https://agwater.org:5556/sensor/beds")

    # Get specific bed by ID
    response = requests.get("https://agwater.org:5556/sensor/beds?bed_index=1")

    # Search beds by name
    response = requests.get("https://agwater.org:5556/sensor/beds?name=greenhouse")

    # Filter by irrigation mode
    response = requests.get("https://agwater.org:5556/sensor/beds?irrig_mode=drip")


    print("\n=== BED POST EXAMPLE ===")
    
    # Add a new bed
    bed_data = {
        "name": "Greenhouse Bed 1",
        "start_date": "2025-01-15T08:00:00Z",
        "end_date": "2025-12-15T18:00:00Z",
        "irrig_mode": "drip",
        "irrig_rate": 2.5,
        "irrig_total": 150.0
    }

    response = requests.post("https://agwater.org:5556/sensor/beds", json=bed_data)



    print("\n=== SENSOR GET EXAMPLES ===")

    # Get all sensors
    response = requests.get("https://agwater.org:5556/sensor/sensors")

    # Get specific sensor by ID
    response = requests.get("https://agwater.org:5556/sensor/sensors?sensor_id=1")

    # Search sensors by name
    response = requests.get("https://agwater.org:5556/sensor/sensors?name=temperature")

    # Search sensors by address
    response = requests.get("https://agwater.org:5556/sensor/sensors?address=192.168.1")

    # Search sensors by depth
    response = requests.get("https://agwater.org:5556/sensor/sensors?depth=15.0")

    # Search sensors with multiple criteria
    response = requests.get("https://agwater.org:5556/sensor/sensors?name=temp&depth=10")


    print("\n=== SENSOR POST EXAMPLES ===")

    # Add a new sensor with minimal data
    basic_sensor_data = {
        "name": "Temperature Sensor 1",
        "description": "Basic temperature sensor"
    }
    response = requests.post("https://agwater.org:5556/sensor/sensors", json=basic_sensor_data)

    # Add a new sensor with complete data including new fields
    complete_sensor_data = {
        "name": "Advanced Moisture Sensor",
        "description": "High-precision soil moisture sensor with temperature compensation",
        "address": "192.168.1.150",
        "depth": 15.5
    }
    response = requests.post("https://agwater.org:5556/sensor/sensors", json=complete_sensor_data)

    # Add sensor with address but no depth
    network_sensor_data = {
        "name": "Wireless pH Sensor",
        "description": "Wireless pH monitoring sensor",
        "address": "192.168.1.200"
    }
    response = requests.post("https://agwater.org:5556/sensor/sensors", json=network_sensor_data)

    # Add sensor with depth but no address (for non-networked sensors)
    physical_sensor_data = {
        "name": "Deep Soil Thermometer",
        "description": "Deep soil temperature measurement",
        "depth": 30.0
    }
    response = requests.post("https://agwater.org:5556/sensor/sensors", json=physical_sensor_data)


    print("\n=== OBSERVATION GET EXAMPLES ===")

    # Get all observations
    response = requests.get("https://agwater.org:5556/sensor/observations")

    # Get observations by sensor ID
    response = requests.get("https://agwater.org:5556/sensor/observations?sensor_id=1")

    # Get observations by measurement type
    response = requests.get("https://agwater.org:5556/sensor/observations?measurement=temperature")

    # Get observations by date range
    response = requests.get("https://agwater.org:5556/sensor/observations", params={
        "timestamp_start": "2025-01-01T00:00:00Z",
        "timestamp_end": "2025-01-31T23:59:59Z"
    })

    print("\n=== OBSERVATION POST EXAMPLE ===")

    # Add a new observation
    new_observation_data = {
        "exp_id": 1,
        "sensor_id": 1,
        "timestamp": "2025-01-15T10:00:00Z",
        "measurement": "temperature",
        "value": 22.5,
        "units": "°C"
    }

    response = requests.post("https://agwater.org:5556/sensor/observations", json=new_observation_data)


    print("\n=== EXPERIMENT CARD GET EXAMPLES ===")

    # Get all experiment cards
    print("\n1. Get all experiment cards:")
    response = requests.get("https://agwater.org:5556/sensor/experiment_card")
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Success: {data['success']}")
        print(f"Message: {data['message']}")
        print(f"Experiments count: {len(data.get('data', {}).get('experiments', []))}")
        
        # Show structure of first experiment if available
        experiments = data.get('data', {}).get('experiments', [])
        if experiments:
            exp = experiments[0]
            print(f"First experiment: {exp.get('name', 'Unknown')}")
            print(f"  - Active: {exp.get('active', False)}")
            print(f"  - Beds count: {len(exp.get('beds', []))}")
            if exp.get('beds'):
                bed = exp['beds'][0]
                print(f"  - First bed: {bed.get('name', 'Unknown')}")
                print(f"    - Sensors count: {len(bed.get('sensors', []))}")

    # Get specific experiment card by ID
    print("\n2. Get experiment card by ID (exp_id=1):")
    response = requests.get("https://agwater.org:5556/sensor/experiment_card?exp_id=1")
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Success: {data['success']}")
        print(f"Message: {data['message']}")

