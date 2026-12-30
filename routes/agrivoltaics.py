from configparser import Error

from flask import Blueprint, jsonify, request
import requests
import globals
from datetime import datetime, timedelta
from services.agrimet_service import *
from services.agrivoltaics_service import *

bp = Blueprint('agrivoltaics', __name__)

authorized_routes = []


authorized_routes.append("/agrivoltaics")
@bp.route("/agrivoltaics")
def agrivoltaics_index():
    """
    Agrivoltaics API index route.
    """
    return jsonify({'message': 'Welcome to the Agrivoltaics API!'}), 200


authorized_routes.append("/agrivoltaics/field")
@bp.route("/agrivoltaics/field")
def get_field_data():
    """
    Retrieve data for a specific agricultural field.
    """
    openETID = request.args.get("openETID")
    if not openETID:
        return jsonify({'error': 'Missing openETID parameter'}), 400

    try:
        globals.agrivoltaics_logger.info(f"Calling get_response for openETID: {openETID}")
        #field_data = get_response(openETID)
        field_data = get_field_data2(openETID)
        return jsonify(field_data), 200
    except Exception as e:
        globals.agrivoltaics_logger.error(f"Error occurred while fetching field data: {str(e)}")
        return jsonify({'error': str(e)}), 500

