from flask import Blueprint, app, request, current_app
#from apiflask import APIBlueprint
import json
import sys
import os
import globals
import requests
import gzip
import pyfao56

from routes import data
from services.fms_service import *

#bp = APIBlueprint('fms', __name__, tag='Farm Management System (FMS) Services')
bp = Blueprint('fms', __name__)

authorized_routes = []

@bp.route("/fms/register", methods=["POST"])
def fms_register_user_route():
    """
    Register a new user with form data validation and database storage.
    """
    globals.fms_logger.info("User registration request received")
    
    try:
        # Get JSON data from request
        data = request.get_json()
        
        if not data:
            return json.dumps({"success": False, "error": "No data provided"}), 400
        
        # Extract and validate required fields
        username = data.get('username', '').strip()
        password = data.get('password', '')
        confirm = data.get('confirm', '')
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        receive_text = data.get('receiveText', False)
        mobile = data.get('mobile', '').strip()
        
        # Validation
        if not all([username, password, confirm, name, email]):
            return json.dumps({"success": False, "error": "All required fields must be provided"}), 400
        
        if password != confirm:
            return json.dumps({"success": False, "error": "Passwords do not match"}), 400
        
        if len(password) < 6:
            return json.dumps({"success": False, "error": "Password must be at least 6 characters long"}), 400
        
        # Basic email validation
        if '@' not in email or '.' not in email:
            return json.dumps({"success": False, "error": "Invalid email format"}), 400
        
        # If receiveText is true, mobile is required
        if receive_text and not mobile:
            return json.dumps({"success": False, "error": "Mobile number is required when text notifications are enabled"}), 400

        ok, result = fms_register_user(username, password, confirm, name, email, receive_text, mobile)        # Check if username or email already exists
        if ok:
            globals.fms_logger.info(f"User registration successful for username: {username}")
            return json.dumps({"success": True, "message": "User registered successfully", "user_guid": result}), 201
        else:
            globals.fms_logger.error(f"User registration failed: {result}")
            return json.dumps({"success": False, "error": result}), 409
        
    except Exception as e:
        globals.fms_logger.error(f"Error during user registration: {str(e)}")
        return json.dumps({"success": False, "error": "An error occurred during registration"}), 500

    
@bp.route("/fms/authenticate", methods=["POST"])
def fms_authenticate_user_route():
    """
    Authenticate a user with username and password.
    """
    try:
        data = request.get_json()
        if not data:
            return json.dumps({"success": False, "error": "No data provided"}), 400

        username = data.get('username', '').strip()
        password = data.get('password', '').strip()

        if not username or not password:
            return json.dumps({"success": False, "error": "Username and password are required"}), 400

        globals.fms_logger.info(f"User authentication request received for username: {username}")
        ok, result = fms_authenticate_user(username, password)
        globals.fms_logger.info(f"Authentication result for username {username}: {ok}, {result}")
        if ok:
            globals.fms_logger.info(f"User authenticated: {username}")
            return json.dumps({"success": True, "message": "Authentication successful", "user_guid": result}), 200
        else:
            globals.fms_logger.warning(f"Authentication failed for username: {username} - {result}")
            return json.dumps({"success": False, "error": result}), 401

    except Exception as e:
        globals.fms_logger.error(f"Error during authentication: {str(e)}")
        return json.dumps({"success": False, "error": "An error occurred during authentication"}), 500


@bp.route("/fms/soil/props", methods=["GET"])
def fms_soils_props_route():
    globals.fms_logger.info("Fetching soil properties")
    soilName = request.args.get('soil_name', None)
    if not soilName:
        return json.dumps({"success": False, "error": "Soil name is required"}), 400

    soil_props = fms_get_soil_properties(soilName)
    if not soil_props:
        return json.dumps({"success": False, "error": "Soil properties not found"}), 404

    globals.fms_logger.info(f"Fetched soil properties for {soilName}: {soil_props}")
    # Return the soil properties as a JSON response
    return json.dumps({"success": True, "soil_properties": soil_props}), 200


@bp.route("/fms/soils", methods=["GET"])
def fms_soils_route():
    globals.fms_logger.info("Fetching all soil properties")
    soils = fms_get_available_soils()
    if not soils:
        return json.dumps({"success": False, "error": "No soils found"}), 404

    globals.fms_logger.info(f"Fetched all soil properties")
    return json.dumps({"success": True, "soils": soils}), 200


@bp.route("/fms/crop/props", methods=["GET"])
def fms_crop_props_route():
    globals.fms_logger.info("Fetching crop properties")
    crop_code = request.args.get('crop_code', None)
    if not crop_code:
        return json.dumps({"success": False, "error": "Crop code is required"}), 400

    crop_props = fms_get_crop_properties(crop_code)
    if not crop_props:
        return json.dumps({"success": False, "error": "Crop properties not found"}), 404

    globals.fms_logger.info(f"Fetched crop properties for {crop_code}: {crop_props}")
    # Return the crop properties as a JSON response
    return json.dumps({"success": True, "crop_properties": crop_props}), 200


@bp.route("/fms/crops/agrimet", methods=["GET"])
def fms_crops_agrimet_route():
    globals.fms_logger.info("Fetching all crop properties")
    crops = fms_get_available_crops( 'agrimet')
    if not crops:
        return json.dumps({"success": False, "error": "No crops found"}), 404

    globals.fms_logger.info(f"Fetched all crop properties")
    return json.dumps({"success": True, "crops": crops}), 200


@bp.route("/fms/crops/dri", methods=["GET"])
def fms_crops_dri_route():
    globals.fms_logger.info("Fetching all crop properties")
    crops = fms_get_available_crops( 'dri')
    if not crops:
        return json.dumps({"success": False, "error": "No crops found"}), 404

    globals.fms_logger.info(f"Fetched all crop properties")
    return json.dumps({"success": True, "crops": crops}), 200


@bp.route("/fms/cropCoefficients/dri", methods=["GET"])
def fms_cropCoefficients_dri_route():
    globals.fms_logger.info("Fetching crop coefficients for DRI crops")
    crops = fms_get_crop_coefficients_dri()
    if not crops:
        return json.dumps({"success": False, "error": "No crop coefficients found"}), 404

    globals.fms_logger.info(f"Fetched all crop coefficients for DRI data")
    return json.dumps({"success": True, "crops": crops}), 200


# not used, replaced with direct call to ArcOnline
@bp.route("/fms/available_fields", methods=["POST"])
def fms_available_fields_route():
    try:
        data = request.get_json()
        if not data:
            return json.dumps({"success": False, "error": "No data provided"}), 400
        
        # Extract and validate required fields
        points = data.get('geometry', [])
        if len(points) == 0:
            return json.dumps({'error': 'Points parameter is required'}), 400

        globals.fms_logger.info(f"Fetching Fields from Points: {points}")

        # set your API key before making the request
        apiKey = current_app.config.get('OPENET_API_KEY', '')
        if not apiKey:
            return json.dumps({'error': 'API key is not configured'}), 500
        
        header = {"Authorization": apiKey}
        args = {
            "geometry": points
        }

        # Make the request to the OpenET API
        resp = requests.post(
            headers=header,
            json=args,
            url="https://openet-api.org/geodatabase/metadata/ids"
        )

        # unzip the data
        fieldIDs = eval(gzip.decompress(resp.content).decode())

        if not fieldIDs:
            return json.dumps({"success": False, "error": "No data found"}), 404
        globals.fms_logger.info(f"Fields fetched successfully: {fieldIDs}, getting boundaries")

        # Get boundaries and other info for the fields        
        resp = requests.post(
            headers=header,
            json={"field_ids": fieldIDs},
            url="https://openet-api.org/geodatabase/metadata/boundaries"
        )
        # unzip the data
        fields = eval(gzip.decompress(resp.content).decode())
        if not fields:
            return json.dumps({"success": False, "error": "No boundaries found"}), 404
        globals.fms_logger.info(f"Boundaries fetched successfully: {fields}")

        return json.dumps({"success": True, "fieldIDs": fieldIDs, "features": fields['features']}), 200

    except requests.RequestException as e:
        globals.fms_logger.error(f"Error fetching fields: {str(e)}")
        return json.dumps({"success": False, "error": str(e)}), 500

    except Exception as e:
        globals.fms_logger.error(f"Unexpected error fetching fields: {str(e)}")
        return json.dumps({"success": False, "error": "Unexpected error occurred"}), 500


@bp.route("/fms/availableCrops", methods=["GET"])
def fms_available_crops_route():
    globals.fms_logger.info("Fetching available crops for simulation")
    available_crops = fms_available_aquacrop_crops()
    return json.dumps({"success": True, "available_crops": available_crops}), 200


@bp.route("/fms/userField", methods=["PUT", "DELETE"])
def fms_user_field_route():
    if request.method == 'DELETE':
        globals.fms_logger.info("Deleting user field")
        try:
            user_guid = request.args.get("user_guid")
            if not user_guid:
                return json.dumps({"success": False, "error": "No user GUID provided"}), 400

            field_id = request.args.get("field_id")
            if not field_id:
                return json.dumps({"success": False, "error": "No field ID provided"}), 400
            ok, msg = fms_delete_user_field(user_guid, field_id)
            if ok:
                globals.fms_logger.info(f"Field deleted successfully for user {user_guid} with field ID {field_id}")
                return json.dumps({"success": True, "message": "Field deleted successfully"}), 200
            else:
                globals.fms_logger.error(f"Failed to delete field for user {user_guid} with field ID {field_id}")
                return json.dumps({"success": False, "error": 'Failed to delete field'}), 400

        except requests.RequestException as e:
            globals.fms_logger.error(f"Error deleting field: {str(e)}")
            return json.dumps({"success": False, "error": str(e)}), 500

        except Exception as e:
            globals.fms_logger.error(f"Unexpected error deleting field: {str(e)}")
            return json.dumps({"success": False, "error": "Unexpected error occurred"}), 500
    
    if request.method == 'PUT':    
        try: 
            data = request.get_json()
            if not data:
                return json.dumps({"success": False, "error": "No data provided"}), 400

            user_guid = data.get("user_guid")
            field_name = data.get("field_name")

            ok, field_id = fms_add_user_field(data)
        
            if ok:
                globals.fms_logger.info(f"Field added successfully for user {user_guid} with field name {field_name}, row: {field_id}")
                return json.dumps({"success": True, "message": "Field added successfully", "id": field_id}), 201
            else:
                globals.fms_logger.error(f"Failed to add field for user {user_guid} with field ID {field_id}")
                return json.dumps({"success": False, "error": "Failed to add field"}), 400
            
        except requests.RequestException as e:
            globals.fms_logger.error(f"Error adding fields: {str(e)}")
            return json.dumps({"success": False, "error": str(e)}), 500

        except Exception as e:
            globals.fms_logger.error(f"Unexpected error adding fields: {str(e)}")
            return json.dumps({"success": False, "error": "Unexpected error occurred"}), 500


@bp.route("/fms/userFields", methods=["GET"])
def fms_user_fields_route():
    globals.fms_logger.info("Fetching user fields")
    try:
        user_guid = request.args.get('user_guid')
        if not user_guid:
            return json.dumps({"success": False, "error": "User GUID is required"}), 400
            
        fields = fms_get_user_fields(user_guid)
        if fields:
            globals.fms_logger.info(f"Fields fetched {len(fields)} successfully for user {user_guid}")
            return json.dumps({"success": True, "fields": fields}), 200
        else:
            globals.fms_logger.warning(f"No fields found for user {user_guid}")
            return json.dumps({"success": True, "fields": []}), 404

    except Exception as e:
        globals.fms_logger.error(f"Error fetching user fields: {str(e)}")
        return json.dumps({"success": False, "error": "An error occurred while fetching fields"}), 500
    

@bp.route("/fms/userField/data", methods=["GET"])
def fms_user_field_data_route():
    globals.fms_logger.info("Fetching user field data")
    try:
        fid = request.args.get('field_id')
        if not fid:
            return json.dumps({"success": False, "error": "Field ID is required"}), 400

        station_id = request.args.get('station_id')
        if not station_id:
            return json.dumps({"success": False, "error": "Station ID is required"}), 400

        soil_name = request.args.get('soil_name', None)  # Optional parameter
        if not soil_name:
            return json.dumps({"success": False, "error": "Soil name is required"}), 400        

        crop_name = request.args.get('crop_name', None)  # Optional parameter
        if not crop_name:
            return json.dumps({"success": False, "error": "Crop name is required"}), 400

        startDate = request.args.get('startDate')
        endDate = request.args.get('endDate')

        field_data, index, sources, labels = fms_get_user_field_data2(fid, station_id, soil_name, crop_name, startDate, endDate)
        globals.fms_logger.info(f"Field data fetched for field {fid} with startDate {startDate} and endDate {endDate}")

        # If field_data is empty, return an empty list with success status
        # This allows the frontend to handle the case where no data is available without showing an error
        if field_data:
            globals.fms_logger.info(f"Field data fetched successfully for field {fid}")
            return json.dumps({"success": True, "field_data": field_data, "sources": sources, "index": index, "labels": labels}), 200
        else:
            globals.fms_logger.warning(f"No field data found for field {fid}")
            return json.dumps({"success": True, "field_data": [], "sources": [], "index": [], "labels": []}), 200

    except Exception as e:
        globals.fms_logger.error(f"Error fetching user fields: {str(e)}")
        return json.dumps({"success": False, "error": "An error occurred while fetching fields"}), 500
  

authorized_routes.append('/fms/userfield/weather/data')
@bp.route("/fms/userfield/weather/data", methods=["GET"])
def fms_userfield_weather_data_route():
    globals.fms_logger.info("Fetching weather forecast data")
    try:
        lat = request.args.get('lat')
        if not lat:
            return json.dumps({"success": False, "error": "Latitude is required"}), 400

        lon = request.args.get('long')
        if not lon:
            return json.dumps({"success": False, "error": "Longitude is required"}), 400

        startDate = request.args.get('start_date')
        if not startDate:
            return json.dumps({"success": False, "error": "Start date is required"}), 400
        
        endDate = request.args.get('end_date')
        if not endDate:
            return json.dumps({"success": False, "error": "End date is required"}), 400

        vars_list = request.args.getlist('var')
        if not vars_list:
            vars_list = ['ET']

        # Also support comma-separated values in a single var query parameter.
        vars_list = [item.strip() for value in vars_list for item in value.split(',') if item.strip()]
        if not vars_list:
            vars_list = ['ET']

        invalid_vars = [v for v in vars_list if v not in ['ET', 'ETo', 'ETr']]
        if invalid_vars:
            return json.dumps({"success": False, "error": "Invalid var values. Allowed values are 'ET', 'ETo', and 'ETr'."}), 400

        # endpoint arguments
        for var in vars_list:
            args = {
              "date_range": [ startDate, endDate],  # "2026-12-31"
              "file_format": "JSON",
              "geometry": [lon,lat], # -121.36322, 38.87626
              "interval": "daily",
              "model": "Ensemble",
              "reference_et": "gridmet",
              "units": "mm",
              "variable": var,
              "version": 2.1
            }

            # set your API key before making the request
            # header = {"Authorization":app.config['OPENET_API_KEY']}
            header = {"Authorization": current_app.config['OPENET_API_KEY']}

            # query the api 
            resp = requests.post(
                headers=header,
                json=args,
                url="https://openet-api.org/raster/timeseries/point"
            )

            data = resp.content  # binary string
            data = json.loads(data)  # dict

        #print(content)
        return json.dumps({"success": True, "data": data}), 200

    except requests.RequestException as e:
        globals.fms_logger.error(f"Error fetching weather data: {str(e)}")
        return json.dumps({"success": False, "error": str(e)}), 500

    except Exception as e:
        globals.fms_logger.error(f"Unexpected error fetching weather data: {str(e)}")
        return json.dumps({"success": False, "error": "Unexpected error occurred"}), 500

authorized_routes.append('/fms/userfield/weather/forecast')
@bp.route("/fms/userfield/weather/forecast", methods=["GET"])
def fms_userfield_weather_forecast_route():
    globals.fms_logger.info("Fetching weather forecast data")
    try:
        lat = request.args.get('lat')
        if not lat:
            return json.dumps({"success": False, "error": "Latitude is required"}), 400

        lon = request.args.get('long')
        if not lon:
            return json.dumps({"success": False, "error": "Longitude is required"}), 400

        startDate = request.args.get('start_date')
        if not startDate:
            # use now if not specified
            startDate = datetime.now().strftime("%Y-%m-%d")
            #return json.dumps({"success": False, "error": "Start date is required"}), 400
        
        endDate = request.args.get('end_date')
        if not endDate:
            # use 7 days from now if not specified
            endDate = (datetime.now() + timedelta(days=7)).strftime("%Y-%m-%d")
            #return json.dumps({"success": False, "error": "End date is required"}), 400

        variable = request.args.get('variable', 'ETo')
        if variable not in ['ETo']:
            return json.dumps({"success": False, "error": "Invalid variable. Must be 'ETo'."}), 400

        # endpoint arguments
        args = {
          "date_range": [ startDate, endDate],  # "2026-12-31"
          "file_format": "JSON",
          "geometry": [lon, lat], # -121.36322, 38.87626
          "interval": "daily",
          "model": "Ensemble",
          "reference_et": "fret",
          "units": "mm",
          "variable": variable,
          "version": 2.1
        }

        # set your API key before making the request
        # header = {"Authorization":app.config['OPENET_API_KEY']}
        header = {"Authorization": current_app.config['OPENET_API_KEY']}

        # query the api 
        resp = requests.post(
            headers=header,
            json=args,
            url="https://openet-api.org/raster/timeseries/point"
        )

        data = resp.content  # binary string
        #data = content.decode()  # string
        data = json.loads(data)  # dict
        #print(content)
        return json.dumps({"success": True, "data": data}), 200

    except requests.RequestException as e:
        globals.fms_logger.error(f"Error fetching weather forecast data: {str(e)}")
        return json.dumps({"success": False, "error": str(e)}), 500

    except Exception as e:
        globals.fms_logger.error(f"Unexpected error fetching weather forecast data: {str(e)}")
        return json.dumps({"success": False, "error": "Unexpected error occurred"}), 500



# climate engine forecast with FRET reference ET and only ETo variable, which is more stable for
# forecasting than the OpenET data used in the other endpoint. This is the recommended endpoint
# for forecasts
authorized_routes.append('/fms/userfield/weather/forecast/v2')
@bp.route("/fms/userfield/weather/forecast/v2", methods=["GET"])
def fms_userfield_weather_forecast_v2_route():
    globals.fms_logger.info(" - fms_userfield_weather_forecast_v2_route: Fetching weather forecast data")
    try:
        lat = request.args.get('lat')
        if not lat:
            return json.dumps({"success": False, "error": "Latitude is required"}), 400

        lon = request.args.get('long')
        if not lon:
            return json.dumps({"success": False, "error": "Longitude is required"}), 400

        globals.fms_logger.info(f" - fms_userfield_weather_forecast_v2_route: Requesting forecast data for coordinates: lat={lat}, lon={lon}")

        # headers = {'Authorization': app.config['CLIMATE_ENGINE_API_KEY']}
        headers = {'Authorization': current_app.config['CLIMATE_ENGINE_API_KEY']}
        globals.fms_logger.info(f" - fms_userfield_weather_forecast_v2_route: Using Climate Engine API key from config: {headers['Authorization'][:4]}... (truncated for security)")
        url = f'https://api.climateengine.org/timeseries/native/forecasts/coordinates?coordinates=%5B%5B{lon}%2C{lat}%5D%5D&area_reducer=mean&dataset=FRET&variable=eto'

        globals.fms_logger.info(f" - fms_userfield_weather_forecast_v2_route: Requesting forecast data from Climate Engine API with URL: {url}")
        response = requests.get(url, headers=headers)

        globals.fms_logger.info(f" - fms_userfield_weather_forecast_v2_route: Climate Engine API response status: {response.status_code}")

        # Check if the response was successful
        if response.status_code != 200:
            globals.fms_logger.error(f" - fms_userfield_weather_forecast_v2_route: Climate Engine API request failed with status code {response.status_code}: {response.text}")
            return json.dumps({"success": False, "error": f"Climate Engine API request failed with status code {response.status_code}"}), response.status_code

        data = response.json()

        globals.fms_logger.info(f" - fms_userfield_weather_forecast_v2_route: Climate Engine API response data: {data}")
        fretData = data['Data'][0]['Data']

        #for item in fretData:
        #    print("Date:", item['Date'], "Value:", item['eto (mm)'])
        return json.dumps({"success": True, "data": fretData}), 200

    except requests.RequestException as e:
        globals.fms_logger.error(f"Error fetching weather forecast data: {str(e)}")
        return json.dumps({"success": False, "error": str(e)}), 500

    except Exception as e:
        globals.fms_logger.error(f"Unexpected error fetching weather forecast data: {str(e)}")
        return json.dumps({"success": False, "error": "Unexpected error occurred"}), 500




####################################################
# pyfao56 wrappers
####################################################

authorized_routes.append('/fms/fao56/crops')
@bp.route("/fms/fao56/crops", methods=["GET"])
def fms_fao56_crops_route():
    globals.fms_logger.info("Fetching fao56 crop data")
    try:
        tables = pyfao56.tools.tables.FAO56Tables()
        crops = set()

        for df in (tables.table11, tables.table12, tables.table17, tables.table22):
            if "Crop" in df.columns:
                for value in df["Crop"].dropna().astype(str):
                    crop = value.strip()
                    if crop:
                        crops.add(crop)
        return json.dumps({"success": True, "data": sorted(list(crops))}), 200
    
    except Exception as e:
        globals.fms_logger.error(f"Error fetching fao56 crop data: {str(e)}")
        return json.dumps({"success": False, "error": str(e)}), 500


@bp.route("/fms/runSimulation", methods=["POST"])
def fms_run_simulation_route():
    globals.fms_logger.info("Running simulation")
    
    inputData = request.get_json()
    if not inputData:
        return json.dumps({"success": False, "error": "No data provided"}), 400
    
    globals.fms_logger.info(f"FMS Simulation data received: {json.dumps(inputData)}")
    
    try:
        result = fms_run_simulation(inputData)
        # { "success": ok, "message": "Simulation run successfully." if ok else "Simulation failed.", "results_data": resultData }

        if result["success"]:
            globals.fms_logger.info("Simulation run successfully")
            return json.dumps({"success": True, "message": result["message"], "results_data": result["results_data"]}), 200
        else:
            globals.fms_logger.error(f"Simulation run failed: {result['message']}")
            return json.dumps({"success": False, "message": result["message"], "results_data": result["results_data"]}), 500

    except Exception as e:
        globals.fms_logger.error(f"Error occurred while running simulation: {str(e)}")
        return json.dumps({"success": False, "message": f"Simulation failed: {str(e)}", "results_data": result}), 500

