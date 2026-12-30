import sys

from flask import Blueprint, request, send_file
#from apiflask import APIBlueprint
import json
import os
from pathlib import Path
import globals

#bp = APIBlueprint('misc', __name__)
bp = Blueprint('misc', __name__)

authorized_routes = []

authorized_routes.append("/tags")
@bp.route("/tags")
def get_tags():
    availableTags = [
        "agriculture", "irrigation", "crop water use",
        "groundwater", "surface water", "water rights",
        "soil management", "erosion", "fertilization", "pesticides",
        "water quality", "riparian management","fish habitat",
        "climate", "drought",
        "economics", "policy", "regulations",
        "technology", "sensors",
        "spanish"
    ]
    return json.dumps({"success": True, "tags": availableTags}), 200

authorized_routes.append("/json")
@bp.route("/json")
def get_json():
    file=request.args.get('file', None)
    path = request.args.get('path', None)
    raw = request.args.get('raw', None)
    
    if file is None:
        return json.dumps({"success": False, "message": "No file parameter provided"}), 400 
    
    # if path contains '\', replace it with '/'
    if path is not None:
        path = path.replace('|', '/')
    else:
        path = ''
    
    # does the file exist on the server?
    data = None
    
    # Is there a file extension provided?  If not, assume .json
    if not file.endswith('.json') and not file.endswith('.geojson'):
        file += '.json'
    
    try:
        with open('D:/Websites/AgWaterAPI/' + path + '/' + file, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        return json.dumps({"success": False, "message": f"File {file} not found"}), 404
    except json.JSONDecodeError:
        return json.dumps({"success": False, "message": f"File {file} is not valid JSON"}), 400
    
    if raw is not None and raw.lower() == 'true':
        return json.dumps(data), 200
    else:
        return json.dumps({"success": True, "data": data}), 200

# IMPORTANT: Consider adding a route that retrieves data from Parquet files to be used by Recharts.
#   Review the /json route.

authorized_routes.append("/image")
@bp.route("/image")
def get_image():
    file = request.args.get('file', None)
    path = request.args.get('path', None)
    
    if file is None:
        return json.dumps({"success": False, "message": "No file parameter provided"}), 400 
    
    #globals.app_logger.info(f"get_image called with file={file} and path={path}")
    # if path contains '|', replace it with '/'
    if path is not None:
        path = path.replace('|', '/')
    else:
        path = ''
    
    # construct full file path
    full_path = os.path.join('D:/Websites/AgWaterAPI/', path, file)
    
    # does the file exist on the server?
    try:
        if not os.path.exists(full_path):
            return json.dumps({"success": False, "message": f"File {file} not found"}), 404
        
        # send the image file with appropriate MIME type
        return send_file(full_path, mimetype=_get_mimetype(full_path))
    except Exception as e:
        #globals.app_logger.error(f"Error serving image: {str(e)}")
        return json.dumps({"success": False, "message": f"Error serving image: {str(e)}"}), 500


def _get_mimetype(filepath):
    
    """Determine MIME type based on file extension"""
    ext = Path(filepath).suffix.lower()
    mime_types = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.gif': 'image/gif',
        '.webp': 'image/webp',
        '.svg': 'image/svg+xml',
        '.ico': 'image/x-icon'
    }
    return mime_types.get(ext, 'application/octet-stream')

authorized_routes.append("/python_version")
@bp.route("/python_version")
def get_python_version():
    return json.dumps({"success": True, "version": sys.version}), 200

