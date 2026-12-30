import os

class Config:
    """Base configuration with default settings."""
    DEBUG = False
    TESTING = False
    FLASK_ENV = os.environ.get('FLASK_ENV', 'production')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    OPENET_API_KEY = 'z89QuHGWmA9hvQiWczbIVyS9UGChEcPanjtGzJfuWplvhUv0a7rEpy0oprSw'

    # IMPORTANT: The Climate Engine API key is no longer returning data from the Climate Engine API,
    #   instead returning an error about an invalid API key. This current API key might need to be updated or replaced with a valid key.
    #   Please check the Climate Engine API documentation for the latest information on obtaining a valid API key.
    # The Climate Engine API key is scheduled to expire 60 days after it is issued.
    # Consider switching to the National Weather Service (NWS), which provides ET forcasts. However, their calculations do not include solar information, which is very important.
    CLIMATE_ENGINE_API_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJmcmVzaCI6ZmFsc2UsImlhdCI6MTc4NzMzOTU1NCwianRpIjoiM2M4NDY5YmUtMDdiZi00NzU5LTk4ZDQtYmZkNjQxMThmMDAzIiwibmJmIjoxNzg3MzM5NTU0LCJ0eXBlIjoiYWNjZXNzIiwic3ViIjoiVjN1UWFjZDA4b1h4QU5XMHpuU1A1U3Mxb2I5MiIsImV4cCI6MTc5MjUyMzU1NCwicm9sZXMiOiJ1c2VyIiwidXNlcl9pZCI6IlYzdVFhY2QwOG9YeEFOVzB6blNQNVNzMW9iOTIifQ.At_zWo1DOIpwys9Vn8-NuavJrz0idYo_SJciOHcfyHU"

    # API key for the AgWQPlan admin API
    AGWQPLAN_API_ADMIN_KEY = '12KDmsLlw34'

    # EPA LEW KEY (for accessing the EPA LEW API)
    EPA_LEW_API_KEY = 'tqpGBQNm97kFKqB6f7FJL8btGFLwcftLtGPqj7Qm'

    # Paths
    AG_WATER_PATH = os.environ.get('AG_WATER_PATH', 'd:/Websites/AgWaterWebsite')
    IRRIGATION_DB_PATH = os.environ.get('IRRIGATION_DB_PATH', 'D:/Websites/AgWaterWebsite/src/pages/IrrigUseNW/Data/IrrigUse.sqlite')

    # Email settings
    # The config file is having trouble reading environment variables from .env for some reason
    SMTP_SERVER = os.environ.get('SMTP_SERVER', 'mail.engr.oregonstate.edu')
    SMTP_PORT = int(os.environ.get('SMTP_PORT', 25))
    SMTP_USERNAME = os.environ.get('SMTP_USERNAME', 'ag-water')
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', 'E#1n$JHZ*OaQdF1W')
       
    CAMPBELL_CLOUD_ORG_ID='094dae51-b33b-44ec-962b-5adeb738708e'
    CAMPBELL_CLOUD_USERNAME='higgisea@oregonstate.edu'
    CAMPBELL_CLOUD_PASSWORD='Lucy|Nyuu/Kouta2004'

    # PostgreSQL database configuration
    POSTGRESQL_HOST = os.environ.get('POSTGRESQL_HOST', 'localhost')
    #POSTGRESQL_DATABASE = os.environ.get('POSTGRESQL_DATABASE', 'ag_wqplan')
    POSTGRESQL_USER = os.environ.get('POSTGRESQL_USER', 'agwater')
    POSTGRESQL_PASSWORD = os.environ.get('POSTGRESQL_PASSWORD', '*agwater!')
    POSTGRESQL_PORT = int(os.environ.get('POSTGRESQL_PORT', 5433))
    
    API_KEYS = {
        "agwater-web-app": {
            "key": os.environ.get('AGWATER_WEB_API_KEY', 'agwater-web-app'),
            "domains": ["agwater.org", "www.agwater.org", "agwater.oregonstate.edu", "localhost", "127.0.0.1"]
        },
        "irrig-sensor-app": {
            "key": os.environ.get('AGWATER_IRRIG_SENSOR_API_KEY', 'irrig-sensor-app'),
            "domains": ["agwater.org", "www.agwater.org", "agwater.oregonstate.edu", "localhost", "127.0.0.1"]
        },
        "fms-web-app": {
            "key": os.environ.get('FMS_WEB_API_KEY', 'fms-web-app'),
            "domains": ["agwater.org", "www.agwater.org", "agwater.oregonstate.edu", "localhost", "127.0.0.1"]
        },
        "survey-web-app": {
            "key": os.environ.get('SURVEY_WEB_API_KEY', 'survey-web-app'),
            "domains": ["agwater.org", "www.agwater.org", "agwater.oregonstate.edu", "localhost", "127.0.0.1"]
        }
    }
    
    ALLOWED_ORIGINS = [
    "https://agwater.org",
    "https://www.agwater.org",
    "https://agwater.oregonstate.edu",
    "http://localhost:3000",  # For development
    "http://localhost:3001"   # For testing
]

        

class DevelopmentConfig(Config):
    """Development-specific configuration."""
    DEBUG = True
    FLASK_ENV = 'development'

class TestingConfig(Config):
    """Testing-specific configuration."""
    TESTING = True
    DEBUG = True
    FLASK_ENV = 'testing'

class ProductionConfig(Config):
    """Production-specific configuration."""
    DEBUG = False
    FLASK_ENV = 'production'

# Map environment names to configuration classes
config_by_name = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig
}

'''
1. Access Configuration in Your Code:
    You can access the configuration values using app.config
    in your routes or services.

from flask import current_app

def get_database_path():
    return current_app.config['IRRIGATION_DB_PATH']

2. Set Environment Variables: Use environment variables
        to override default values in config.py. For example, in a .env
       file or your deployment environment

'''   