from flask import Flask, request, jsonify
from apiflask import APIFlask, APIKeyHeaderAuth
#from flask_cors import CORS
import os
from routes import misc_bp, email_bp, agrivoltaics_bp, agrimet_bp, llm_bp, articles_bp, data_bp, fms_bp, sensor_bp, survey_bp, wotus_bp, crop_management_bp, ag_wqplan_bp, drought_bp, smarttap_relay_bp
from routes import authorized_routes
from config import config_by_name
## NO LONGER USING .ENV, moved to config.py for security reasons.  The .env file is no longer used in this project.
#from dotenv import load_dotenv
import globals


# Load environment variables from .env file
#load_dotenv()

# Initialize Flask app
#app = Flask(__name__)

# Set up the API Flask app, including the specifications for the Swagger UI
# documentation for the API endpoints.
# This allows for automatic generation of API documentation and testing
app = APIFlask(__name__, title="Ag Water API", version="0.2.0")

# Load configuration based on the environment
env = os.environ.get('FLASK_ENV', 'development')
app.config.from_object(config_by_name[env])

# set a config for the description of the API
app.config['DESCRIPTION'] = 'Ag Water API - Provides access to agricultural water data and services.'


# IMPORTANT: Restrict the APIFlask Swagger UI to only allow users to
# 'Try It Out' for specific endpoints that are deemed safe for public testing.
# This is crucial to prevent unauthorized access to sensitive operations that can
# modify data or system state.
# See https://swagger.io/docs/open-source-tools/swagger-ui/usage/configuration/ for more configuration options.
app.config["SWAGGER_UI_CONFIG"] = {
    "supportedSubmitMethods": ["get"]   # Only allow GET requests to be tested via Swagger UI doc page
}


# Define security schemes for API key authentication
# Also adds a field where an endpoint user can enter their API key in Swagger UI
# for testing the endpoints.
auth = APIKeyHeaderAuth(
    security_scheme_name='ApiKeyAuth',
    param_name='X-API-Key',  # the header name actually sent and checked by validate_api_key()
    description='API Key required to access the AgWater API endpoints.',
)

# Authentication is enforced in authenticate_request(), not via @app.auth_required,
# so APIFlask never links the scheme to any operation. Without a `security`
# requirement in the spec, Swagger UI's Authorize dialog stores the key but never
# sends it. Declare the scheme and apply it globally.
app.security_schemes = {'ApiKeyAuth': auth.get_security_scheme()}


@app.spec_processor
def add_global_security(spec):
    spec['security'] = [{'ApiKeyAuth': []}]
    return spec

# Configure CORS to restrict access to specific domains
allowed_origins = app.config['ALLOWED_ORIGINS']
#CORS(app, origins=allowed_origins)


app.servers = [
    {"name": "Production Server", "url": "https://agwater.org:5556"},
    {"name": "Development Server", "url": "http://localhost:5000"}
]

# Initialize globals (including loggers)
globals.init()

# Define API keys for different domains/applications
API_KEYS = app.config['API_KEYS']


def validate_api_key():
    """Validate API key and associated domain"""
    api_key = request.headers.get('X-API-Key') or request.args.get('api_key')
    globals.main_logger.info(f"validate_api_key: Received API key: {api_key}")

    if not api_key:
        globals.main_logger.warning("validate_api_key: API key missing in request")
        globals.main_logger.info("validate_api_key: Request path: " + request.path)
        # If no API key is provided, but the user is trying to access the public '/docs' endpoint, allow it
        if request.path == '/docs':
            return True, "Public docs access"
        return False, "API key required"
    
    globals.main_logger.info(f"validate_api_key: Validating API key: {api_key}")

    # Find matching API key
    for app_name, config in API_KEYS.items():
        if config['key'] == api_key:
            # Check if origin domain is allowed for this API key
            origin = request.headers.get('Origin')
            referer = request.headers.get('Referer')
            
            allowed_domains = config['domains']
            globals.main_logger.info(f"validate_api_key: Allowed domains for {app_name}: {allowed_domains}")
            globals.main_logger.info(f"validate_api_key: Request origin: {origin}, referer: {referer}")
            
            # Check origin
            if origin:
                from urllib.parse import urlparse
                domain = urlparse(origin).netloc.lower()
                if ':' in domain:
                    domain = domain.split(':')[0]
                    
                #globals.main_logger.info(f"Checking origin domain: {domain} against allowed domains: {allowed_domains}")
                if domain in allowed_domains:
                    return True, f"Valid API key for {app_name}"
            
            # Check referer
            if referer:
                from urllib.parse import urlparse
                domain = urlparse(referer).netloc.lower()
                if ':' in domain:
                    domain = domain.split(':')[0]   # no port number in domain

                #globals.main_logger.info(f"Checking referer domain: {domain} against allowed domains: {allowed_domains}")
                if domain in allowed_domains:
                    return True, f"Valid API key for {app_name}"
            
            # For localhost/development, allow without strict domain checking
            if any(d in ['localhost', '127.0.0.1'] for d in allowed_domains):
                return True, f"Valid API key for {app_name}"
            
            return False, f"API key valid but domain not authorized for {app_name}"
    
    return False, "Invalid API key"

@app.before_request
def authenticate_request():
    """Authenticate each request"""
    # Skip authentication for certain endpoints
    public_endpoints = ['/health', '/status', '/', '/docs', '/openapi.json']
    public_endpoints.extend(authorized_routes)  # Add any authorized routes that are public
    
    globals.main_logger.info(f"authenticate_request: Incoming request path: {request.path}")

    if request.path in public_endpoints:
        globals.main_logger.info(f"authenticate_request: Public endpoint accessed: {request.path}")
        return
       
    # Validate  API key
    is_valid, message = validate_api_key()
    
    # Log the request
    globals.main_logger.info(
        f"API Call: {request.method} {request.path} | "
        f"Auth: {message} | "
        f"Origin: {request.headers.get('Origin', 'None')} | "
        f"Parameters: {request.args.to_dict()}"
    )
    
    if not is_valid:
        globals.main_logger.warning(f"Unauthorized API access: {message}")
        return jsonify({
            'success': False,
            'message': 'Unauthorized access',
            'error': message
        }), 401


# Register blueprints (IMPORTANT: In order to fully migrate to APIFlask,
# each blueprint must be converted to use APIBlueprint as well. This is a
# simple replacement step of Blueprint -> APIBlueprint, but each route
# must also include proper request and response schemas for full API. Double-check
# each route's documentation and functionality after conversion.)
app.register_blueprint(data_bp)
#app.register_blueprint(energy_bp)
app.register_blueprint(llm_bp)
app.register_blueprint(drought_bp)
app.register_blueprint(agrimet_bp)
app.register_blueprint(wotus_bp)
app.register_blueprint(ag_wqplan_bp) # Need to double-check the PostgreSQL connection settings and credentials in ag_wqplan_service.py and import_ag_wqplan_practices.py

app.register_blueprint(misc_bp)
app.register_blueprint(fms_bp)
app.register_blueprint(agrivoltaics_bp) # Need to double-check the Parquet file paths being used in agrivoltaics_service.py
app.register_blueprint(sensor_bp)
app.register_blueprint(survey_bp)
app.register_blueprint(crop_management_bp) # Need to double-check the Oregon ET and PPT Parquet file paths being used in crop_management_service.py
app.register_blueprint(smarttap_relay_bp) # Need to double-check the SmartTap API endpoint paths and request/response handling in smarttap_relay.py
app.register_blueprint(articles_bp)
app.register_blueprint(email_bp)


@app.route('/')
def index():
    return "Welcome to the Ag Water API!"

if __name__ == "__main__":
    app.run(debug=False)
