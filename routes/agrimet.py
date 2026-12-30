from configparser import Error

from flask import jsonify, request
from apiflask import APIBlueprint
from pydantic import BaseModel, Field
import requests
import globals
from datetime import datetime, timedelta
from services.agrimet_service import *
from agrimet.crop_coefficients import CropCoefficients

bp = APIBlueprint('Agrimet Services', __name__)

authorized_routes = []


authorized_routes.append("/agrimet")
@bp.route("/agrimet")
def agrimet_index():
    """
    Agrimet API index route.

    This endpoint serves as the index for the Agrimet API, providing a welcome message and basic information about available routes. No inputs are required.
    """
    return jsonify({'message': 'Welcome to the Agrimet API!'}), 200

# Define Pydantic model for NWS forecast input and response
class NWSForecastQuery(BaseModel):
    latitude: str = Field(..., description="The latitude of the station.")
    longitude: str = Field(..., description="The longitude of the station.")

class NWSForecastResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the request was successful.")
    forecast: dict = Field(..., description="The forecast data returned by the National Weather Service.")

authorized_routes.append("/agrimet/nws_forecast")
@bp.route("/agrimet/nws_forecast")
@bp.input(NWSForecastQuery, location="query")
# @bp.output(NWSForecastResponse)
def agrimet_nws_forecast_route(query_data):
    """
    Retrieve the National Weather Service forecast for a given station.

    This endpoint retrieves the National Weather Service forecast for a given station based on the provided latitude and longitude.

    Query Parameters:
    - latitude (str): The latitude of the station (required).
    - longitude (str): The longitude of the station (required).
    """
    try:
        # lat = request.args.get('latitude', '')
        # lon = request.args.get('longitude', '')

        lat = query_data.latitude
        lon = query_data.longitude

        if lat == '' or lon == '':
            return jsonify({'success': False, 'error': 'latitude and longitude parameters are required'}), 400

        forecast = get_nws_forecast(lat, lon)
        return jsonify({'success': True, 'forecast': forecast['forecast']}), 200

    except requests.RequestException as e:
        globals.agrimet_logger.error(f"HTTP error fetching NWS forecast: {str(e)}")
        return {"success": False, "error": f"HTTP error: {str(e)}"}
    except KeyError as e:
        globals.agrimet_logger.error(f"Missing expected data in NWS response: {str(e)}")
        return {"success": False, "error": f"Invalid response format: {str(e)}"}
    except Exception as e:
        globals.agrimet_logger.error(f"Unexpected error fetching NWS forecast: {str(e)}")
        return {"success": False, "error": f"Unexpected error: {str(e)}"}



# Define Pydantic model for crop dates query
class CropDatesQuery(BaseModel):
    station: str = Field(..., description="The station identifier.")
    crop: str = Field(..., description="The crop type.")

authorized_routes.append("/agrimet/crop_dates")
@bp.route("/agrimet/crop_dates")
@bp.input(CropDatesQuery, location="query")
def agrimet_crop_dates_route(query_data):
    """
    This endpoint retrieves crop dates for a specific crop at a given station, including the planting, full cover, and termination dates.

    Query Parameters:
    - station (str): The station identifier (required).
    - crop (str): The crop type (required).
    """    
    try:
        # station = request.args.get('station', '')
        station = query_data.station
        if station == '':
            return jsonify({'success': False, 'error': 'station parameter is required'}), 400

        # crop = request.args.get('crop', '')
        crop = query_data.crop
        if crop == '':
            return jsonify({'success': False, 'error': 'crop parameter is required'}), 400

        dates = get_crop_dates(station, crop)
        if not dates:
            return jsonify({'success': False, 'error': 'No crop dates found for the specified station and crop'}), 404

        return jsonify({'success': True, 'dates': dates}), 200

    except requests.RequestException as e:
        return jsonify({'success': False, 'error': str(e)}), 500


# Define Pydantic model for crop coefficients output
class CropCoefficientsResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the request was successful.")
    data: dict = Field(..., description="The crop coefficients data.")

authorized_routes.append("/agrimet/crop_coefficients")
@bp.route("/agrimet/crop_coefficients", methods=["GET"])
@bp.output(CropCoefficientsResponse)
def agrimet_crop_coefficients_route():
    """
    This endpoint retrieves crop coefficients for all crop types.

    Retrieves crop coefficients for all crop types and returns a list of coefficient data for each crop.
    """
    try:
        #crop_type = request.args.get('crop_type', '')
        #if crop_type == '':
        #    return jsonify({'success': False, 'error': 'crop_type parameter is required'}), 400

        globals.agrimet_logger.info(f"Fetching Agrimet Crop Coefficients")
        data = get_agrimet_crop_coefficients()
        if data is None:
            return jsonify({'success': False, 'error': 'No coefficients found'}), 404
        return jsonify({'success': True, 'data': data}), 200
    
    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching Agrimet Crop Coefficients: {str(e)}")
        return jsonify({'success': False, 'error': f'An error occurred - {str(e)}'}), 500


# Define Pydantic model for crop coefficient input and output for a specific crop
class CropCoefficientRequest(BaseModel):
    crop_code: str = Field(..., description="The crop code for which to retrieve coefficients.")

class CropCoefficientResponse(BaseModel):
    success: bool = Field(..., description="Indicates if the request was successful.")
    data: dict = Field(..., description="The crop coefficient data for the specified crop.")

authorized_routes.append("/agrimet/crop/coefficients")
@bp.route("/agrimet/crop/coefficients", methods=["GET"])
@bp.input(CropCoefficientRequest)
@bp.output(CropCoefficientResponse)
def agrimet_crop_coefficient_route(query_data):
    """
    This endpoint retrieves crop coefficients for a specific crop type.

    Query Parameters:
    - crop_code (str): The crop code for which to retrieve coefficients (required).
    """
    try:
        # crop_code = request.args.get('crop_code', '')
        crop_code = query_data.crop_code
        if crop_code == '':
            return jsonify({'success': False, 'error': 'crop_code parameter is required'}), 400

        globals.agrimet_logger.info(f" - agrimet: Fetching Agrimet Crop Coefficients")
        data = get_agrimet_crop_coefficient(crop_code)
        if data is None:
            return jsonify({'success': False, 'error': 'No coefficients found'}), 404
        
        return jsonify({'success': True, 'data': data}), 200
    
    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching Agrimet Crop Coefficients: {str(e)}")
        return jsonify({'success': False, 'error': f'An error occurred - {str(e)}'}), 500


authorized_routes.append("/agrimet/station_crop_info")
@bp.route("/agrimet/station_crop_info")
def agrimet_station_crop_info_route():
    """
    Retrieves crop information for a specific station.
    """
    try:
        station = request.args.get('station', '')
        if not station:
            return jsonify({'success': False, 'error': 'station parameter is required'}), 400

        globals.agrimet_logger.info(f" - agrimet:Fetching crop data for station {station}")

        crop_data = get_agrimet_station_crop_data(station)
        
        if not crop_data:
            return jsonify({'success': False, 'error': f'No crop data found for station {station}'}), 404

        return jsonify({'success': True, 'crop_codes': crop_data['crop_codes'], 'etrefs': crop_data['etrefs'], 'crop_data': crop_data['crop_data']}), 200

    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching Agrimet Station Crop Information: {str(e)}")
        return jsonify({'success': False, 'error': 'An error occurred'}), 500


authorized_routes.append("/agrimet/station/daily_weather")
@bp.route("/agrimet/station/daily_weather")
def agrimet_station_daily_weather_route():
    """
    Retrieves daily weather information for a specific station.
    """
    try:
        station = request.args.get('station')
        if not station:
            return jsonify({'success': False, 'error': 'station parameter is required'}), 400

        startDate = request.args.get('start')
        if not startDate:
            startDate = f'01-01-{datetime.now().year}'  # MM-DD-YYYY format for Jan 1 of the current year
            return jsonify({'success': False, 'error': 'start parameter is required'}), 400 
        
        endDate = request.args.get('end')
        if not endDate:
            endDate = f'{datetime.now().strftime("%m-%d-%Y")}'  # MM-DD-YYYY format for Dec 31 of the current year
        
        globals.agrimet_logger.info(f"Fetching Agrimet Station Daily Weather for station {station}, start {startDate}, end {endDate}")

        weather_data = get_agrimet_station_daily_weather_data(station, startDate, endDate)
        
        if not weather_data:
            return jsonify({'success': False, 'error': f'No daily weather data found for station {station}'}), 404

        weather_data['success'] = True
        return jsonify(weather_data), 200

    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching Agrimet Station Daily Weather: {str(e)}")
        return jsonify({'success': False, 'error': f'An error occurred - {str(e)}'}), 500




authorized_routes.append("/agrimet/station/daily_et")
@bp.route("/agrimet/station/daily_et")
def agrimet_station_daily_et_route():
    """
    Retrieves daily ET information for a specific station.
    """
    try:
        station = request.args.get('station', '')
        if not station:
            return jsonify({'success': False, 'error': 'station parameter is required'}), 400

        year = request.args.get('year', '')
        if not year:   # if year is not provided, use the current year
            year = datetime.now().year
            
        globals.agrimet_logger.info(f"Fetching Agrimet Station Daily ET for station {station}, year {year}")

        et_data = get_agrimet_station_daily_et_data(station, year)
        
        if not et_data:
            return jsonify({'success': False, 'error': f'No daily ET data found for station {station}'}), 404

        et_data['success'] = True
        return jsonify(et_data), 200

    except Exception as e:
        globals.agrimet_logger.error(f"Error fetching Agrimet Station Daily ET: {str(e)}")
        return jsonify({'success': False, 'error': f'An error occurred - {str(e)}'}), 500


'''
@bp.route("/agrimet/cwu_chart_data")
def agrimet_crop_water_use_chart_data_route():
    """
    Retrieves the past five days of Crop ET for the given station (all crops for that station).
    """
    try:
        station = request.args.get('station', '')
        if station == '':
            return jsonify({'error': 'Station parameter is required'}), 400

        globals.agrimet_logger.info(f"Fetching Agrimet Crop Water Use chart data for station {station}")
 
        dates = [ (datetime.now()-timedelta(days=i)).strftime('%Y-%m-%d') for i in range(6,1,-1)]
        
        start_date = dates[0]
        end_date = dates[-1]
        data = get_crop_water_use_chart_data(station, start_date, end_date)
        # data is a dictionary of column names with associated data for each date
       
        # Check if data is empty
        if not data or not data.get('crop_codes') or not data.get('station_crop_data') or not data.get('data') or not data.get('nws_forecast'):
            globals.agrimet_logger.info(f"No data found for station {station}")
            return jsonify({'success': False, 'error': 'No data found for the specified station'}), 404
        

        return jsonify({
            'success': True, 
            'dates': dates, 
            'crop_codes': data['crop_codes'], 
            'station_crop_data': data['station_crop_data'], 
            'chart_data': data['data'],
            'nws_forecast': data['nws_forecast'],
        }), 200

    except requests.RequestException as e:
        return jsonify({'success': False, 'error': str(e)}), 500
'''




@bp.route("/agrimet/histET")
def agrimet_histET_route():
    """
    Retrieves summary ET data for a station within a specified date range.
    """
    try:
        station_id = request.args.get('station_id', '')
        start_date = request.args.get('start_date', '')
        end_date = request.args.get('end_date', '')

        globals.agrimet_logger.info(f"Fetching Agrimet Historical ET data for station {station_id}")

        if not station_id or not start_date or not end_date:
            return jsonify({'error': 'station_id, start_date, and end_date parameters are required'}), 400

        data = get_station_summary_data(station_id, start_date, end_date)
        if not data:
            return jsonify({'error': 'No data found for the specified parameters'}), 404
        data['success'] = True
        return jsonify(data), 200

    except requests.RequestException as e:
        return jsonify({'error': str(e)}), 500