# import Blueprints
from .articles import bp as articles_bp
from .data import bp as data_bp
from .energy import bp as energy_bp
from .email import bp as email_bp
from .llm import bp as llm_bp
from .misc import bp as misc_bp
from .fms import bp as fms_bp
from .agrimet import bp as agrimet_bp
from .agrivoltaics import bp as agrivoltaics_bp
from .sensor import bp as sensor_bp
from .survey import bp as survey_bp
from .wotus import bp as wotus_bp
from .crop_management import bp as crop_management_bp
from .ag_wqplan import bp as ag_wqplan_bp
from .drought import bp as drought_bp
from .smarttap_relay import bp as smarttap_relay_bp


# Import all of the authrized routes from each blueprint
from .articles import authorized_routes as articles_authorized_routes
from .data import authorized_routes as data_authorized_routes
#from .energy import authorized_routes as energy_authorized_routes
#from .email import authorized_routes as email_authorized_routes
from .llm import authorized_routes as llm_authorized_routes
from .misc import authorized_routes as misc_authorized_routes
from .fms import authorized_routes as fms_authorized_routes
from .agrivoltaics import authorized_routes as agrivoltaics_authorized_routes
from .agrimet import authorized_routes as agrimet_authorized_routes
from .sensor import authorized_routes as sensor_authorized_routes
#from .survey import authorized_routes as survey_authorized_routes
from .wotus import authorized_routes as wotus_authorized_routes
#from .smarttap_relay import authorized_routes as smarttap_relay_authorized_routes

from .crop_management import authorized_routes as crop_management_authorized_routes
from .ag_wqplan import authorized_routes as ag_wqplan_authorized_routes
from .drought import authorized_routes as drought_authorized_routes


# Expose blueprints for easy import in app.py
__all__ = ['articles_bp', 'data_bp', 'energy_bp', 'data_bp', 'email_bp', 'llm_bp', 'misc_bp', 'fms_bp', 'agrivoltaics_bp', 'agrimet_bp', 'sensor_bp', 'survey_bp', 'wotus_bp', 'crop_management_bp', 'ag_wqplan_bp', 'drought_bp', 'smarttap_relay_bp']
# Combine all authorized routes into a single list
authorized_routes = (
    articles_authorized_routes +
    data_authorized_routes +
    #energy_authorized_routes +
    #email_authorized_routes +
    llm_authorized_routes +
    misc_authorized_routes +
    fms_authorized_routes +
    agrivoltaics_authorized_routes +
    agrimet_authorized_routes +
    sensor_authorized_routes +
    #survey_authorized_routes +
    wotus_authorized_routes +
    crop_management_authorized_routes +
    ag_wqplan_authorized_routes +
    drought_authorized_routes
)
# Now authorized_routes can be used in app.py for authentication checks
__all__ += ['authorized_routes']