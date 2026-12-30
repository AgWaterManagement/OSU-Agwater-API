from flask import request, jsonify
import requests

from apiflask import APIBlueprint
from pydantic import BaseModel, Field
from services.data_service import *

from services.rusle_service import calculate_rusle2
#bp = Blueprint('data', __name__)
bp = APIBlueprint('Data Services', __name__)

authorized_routes = []

@bp.route("/IrrigUseData")
@bp.doc(hide=True)
def irrig_use_data_route():
    params = {
        'left': float(request.args.get('left', '0')),
        'right': float(request.args.get('right', '0')),
        'top': float(request.args.get('top', '0')),
        'bottom': float(request.args.get('bottom', '0')),
        'field': request.args.get('field', 'SWW'),
        'crop': request.args.get('crop', 'corn'),
        'year': int(request.args.get('year', '2008'))
    }
    return get_irrigation_data(params)


# Define the Pydantic model for soils ssurgo point request parameters
class SSURGOPointRequest(BaseModel):
    latitude: float = Field(..., description="The latitude of the point.")
    longitude: float = Field(..., description="The longitude of the point.")


authorized_routes.append('/data/soils/ssurgo/point')
@bp.route("/data/soils/ssurgo/point", methods=["GET"])
@bp.input(SSURGOPointRequest, location='query')
def soil_api(query_data):
    try:
        # latitude = float(request.args.get("latitude"))
        # longitude = float(request.args.get("longitude"))
        latitude = query_data.latitude
        longitude = query_data.longitude
    except (TypeError, ValueError):
        return jsonify({
            "error":
                "Valid lat and lon parameters are required."
        }), 400
        
    try:
        result = get_ssurgo_soil(latitude,longitude)
        return jsonify(result)

    except requests.RequestException as e:
        return jsonify({ "error":"Unable to contact USDA Soil Data Access.","details": str(e)}), 502

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

authorized_routes.append('/data/weather/precip/event')
@bp.route("/data/weather/precip/event", methods=["GET"])
def precip_event():
    try:
        lat = request.args.get("latitude", type=float)
        lng = request.args.get("longitude", type=float)
        period = request.args.get("period", type=float)
        if lat is None or lng is None:
            return jsonify({
                "error": "Required query parameters: lat and lng",
            }), 400
            
        if period != None and period != 1 and period != 2 and period != 10 and period != 25 and period != 50 and period != 100:
            return jsonify({
                "error": "Invalid period value. Must be one of: 2, 10, 25, 50, 100",
            }), 400

        precipitation_mm = get_precip_event(lat, lng, period_years=period)
        return jsonify({
            "latitude": lat,
            "longitude": lng,
            "return_period_years": [period] if period is not None else [2,5,10,25,50,100],
            "precipitation_mm": precipitation_mm,
        }), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({
            "error": "Unable to retrieve precipitation event",
            "details": str(e),
        }), 500


authorized_routes.append('/data/soils/ssurgo/mapunits')
@bp.route("/data/soils/ssurgo/mapunits", methods=["GET"]) 
def soil_mapunits(): 
    try:
        min_lon = float(request.args["min_longitude"])
        min_lat = float(request.args["min_latitude"]) 
        max_lon = float(request.args["max_longitude"]) 
        max_lat = float(request.args["max_latitude"]) 
        geojson = get_ssurgo_mapunits_geojson( min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat ) 
        return jsonify(geojson) 
    except KeyError: 
        return jsonify({ "error": ( "Required parameters: " "min_longitude, min_latitude, max_longitude, max_latitude" ) }), 400 
    except ValueError as e: 
        return jsonify({ "error": str(e) }), 400 
    except requests.RequestException as e: 
        return jsonify({ "error": "USDA Soil Data Access request failed", "details": str(e) }), 502 
    except Exception as e: 
        return jsonify({ "error": "Unable to retrieve soil map units", "details": str(e) }), 500
    
    
authorized_routes.append('/data/soils/rusle2')
@bp.route("/data/soils/rusle2", methods=["POST"]) 
def rusle2():
    """
    POST /api/rusle2
    """
    try:
        data = request.get_json(silent=True)

        if not data:
            return jsonify({"error": ("Request body must contain JSON.")}), 400

        result = calculate_rusle2(data)
        return jsonify(result), 200

    except ValueError as exc:
        return jsonify({
            "error": str(exc)
        }), 400

    except requests.HTTPError as exc:
        return jsonify({
            "error": ("External service request failed."),
            "details": str(exc)
        }), 502

    except requests.RequestException as exc:
        return jsonify({
            "error": "Unable to connect to an external data service.",
            "details": str(exc)
        }), 502

    except Exception as exc:

        #app.logger.exception(
        #    "RUSLE calculation failed"
        #)

        return jsonify({
            "error": (
                "RUSLE calculation failed."
            ),
            "details": str(exc)
        }), 500
        