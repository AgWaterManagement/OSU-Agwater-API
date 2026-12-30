from flask import Blueprint, request
from services.crop_management_service import *
import globals
from datetime import datetime
from datetime import timedelta


bp = Blueprint('crop_management', __name__)

authorized_routes = []

authorized_routes.append('/crop_management/drought/data')
@bp.route("/crop_management/drought/data")
def drought_data_route():

    globals.crop_management_logger.info(f"drought_data_route called")
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=60)
    end_date_str = end_date.strftime("%m/%d/%Y")
    start_date_str = start_date.strftime("%m/%d/%Y")

    area = request.args.get('area', 'StateStatistics')
    statisticsType = request.args.get('statisticsType', 'GetDroughtSeverityStatisticsByAreaPercent')
    aoi = request.args.get('aoi', '41')
    startdate = request.args.get('startdate', start_date_str)
    enddate = request.args.get('enddate', end_date_str)

    return cm_get_drought_data(area, statisticsType, aoi, startdate, enddate)


authorized_routes.append('/crop_management/crops/cwu_summary_data')
@bp.route("/crop_management/crops/cwu_summary_data")
def crop_management_cwu_summary_data_route():
    
    geometry = request.args.get('geometry', 'WMD')
    featureID = int(request.args.get('featureID', '1'))
    crop = int(request.args.get('crop', '176'))
    globals.crop_management_logger.info(f"crop_management_cwu_summary_data_route called with geometry {geometry}, featureID {featureID} and crop {crop}")
    
    return cm_get_et_summary_data(geometry,featureID, crop)


authorized_routes.append('/crop_management/crops')
@bp.route("/crop_management/crops")
def get_district_crops():
    geometry = request.args.get('geometry', 'WMD')
    #if geometry in ['WMD', 'HUC8', ]:
    #    featureID = int(request.args.get('featureID', '1'))
    #else:
    #    featureID = request.args.get('featureID', 'DESCHUTES')
    featureID = int(request.args.get('featureID', '1'))
    min_level = int(request.args.get('min_level', 500))
    globals.crop_management_logger.info(f"cm_get_district_crops called with geometry {geometry}, featureID {featureID} and min_level {min_level}")
    
    return cm_get_crops(geometry, featureID, min_level)

