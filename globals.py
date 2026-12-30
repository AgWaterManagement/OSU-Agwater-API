import logging

# Global logger variables
main_logger = None
llm_logger = None
agrivoltaics_logger = None
agrimet_logger = None
articles_logger = None
fms_logger = None
sensor_logger = None
survey_logger = None
email_logger = None
wotus_logger = None
ag_wqplan_logger = None
drought_logger = None
crop_management_logger = None
et_ml_model_logger = None
et_sensor_logger = None
smarttap_logger = None
data_logger = None  # Added for data service logging

def init():
    global main_logger, llm_logger, agrivoltaics_logger, agrimet_logger, articles_logger, fms_logger, sensor_logger, survey_logger, email_logger, wotus_logger, crop_management_logger, et_ml_model_logger, ag_wqplan_logger, drought_logger, smarttap_logger, et_sensor_logger, data_logger

    # Set up main logging
    logging.basicConfig(
        filename='./logfiles/app.log',
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    main_logger = logging.getLogger(__name__)
    main_logger.info("Main logger initialized.")

    # Set up LLM-specific logging
    llm_logger = logging.getLogger('llm')
    llm_handler = logging.FileHandler('./logfiles/llm.log')
    llm_handler.setLevel(logging.INFO)
    llm_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    llm_handler.setFormatter(llm_formatter)
    llm_logger.addHandler(llm_handler)
    llm_logger.setLevel(logging.INFO)
    
    # Set up Agrivoltaics-specific logging
    agrivoltaics_logger = logging.getLogger('agrivoltaics')
    agrivoltaics_handler = logging.FileHandler('./logfiles/agrivoltaics.log')
    agrivoltaics_handler.setLevel(logging.INFO)
    agrivoltaics_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    agrivoltaics_handler.setFormatter(agrivoltaics_formatter)
    agrivoltaics_logger.addHandler(agrivoltaics_handler)
    agrivoltaics_logger.setLevel(logging.INFO)

    # Set up Agrimet-specific logging
    agrimet_logger = logging.getLogger('agrimet')
    agrimet_handler = logging.FileHandler('./logfiles/agrimet.log')
    agrimet_handler.setLevel(logging.INFO)
    agrimet_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    agrimet_handler.setFormatter(agrimet_formatter)
    agrimet_logger.addHandler(agrimet_handler)
    agrimet_logger.setLevel(logging.INFO)

    # Set up Articles-specific logging
    articles_logger = logging.getLogger('articles')
    articles_handler = logging.FileHandler('./logfiles/articles.log')
    articles_handler.setLevel(logging.INFO)
    articles_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    articles_handler.setFormatter(articles_formatter)
    articles_logger.addHandler(articles_handler)
    articles_logger.setLevel(logging.INFO)

    # Set up FMS-specific logging
    fms_logger = logging.getLogger('fms')
    fms_handler = logging.FileHandler('./logfiles/fms.log')
    fms_handler.setLevel(logging.INFO)
    fms_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    fms_handler.setFormatter(fms_formatter)
    fms_logger.addHandler(fms_handler)
    fms_logger.setLevel(logging.INFO)

    # Set up SensorData-specific logging
    sensor_logger = logging.getLogger('sensor')
    sensor_handler = logging.FileHandler('./logfiles/sensor.log')
    sensor_handler.setLevel(logging.INFO)
    sensor_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    sensor_handler.setFormatter(sensor_formatter)
    sensor_logger.addHandler(sensor_handler)
    sensor_logger.setLevel(logging.INFO)

    # Set up Survey-specific logging
    survey_logger = logging.getLogger('survey')
    survey_handler = logging.FileHandler('./logfiles/survey.log')
    survey_handler.setLevel(logging.INFO)
    survey_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    survey_handler.setFormatter(survey_formatter)
    survey_logger.addHandler(survey_handler)
    survey_logger.setLevel(logging.INFO)

    # Set up Email-specific logging
    email_logger = logging.getLogger('email')
    email_handler = logging.FileHandler('./logfiles/email.log')
    email_handler.setLevel(logging.INFO)
    email_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    email_handler.setFormatter(email_formatter)
    email_logger.addHandler(email_handler)
    email_logger.setLevel(logging.INFO)

    # Set up WOTUS-specific logging
    wotus_logger = logging.getLogger('wotus')
    wotus_handler = logging.FileHandler('./logfiles/wotus.log')
    wotus_handler.setLevel(logging.INFO)
    wotus_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    wotus_handler.setFormatter(wotus_formatter)
    wotus_logger.addHandler(wotus_handler)
    wotus_logger.setLevel(logging.INFO)

    # Set up ET-ML-specific logging
    et_ml_model_logger = logging.getLogger('et_ml_model')
    et_ml_model_handler = logging.FileHandler('./logfiles/et_ml_model.log')
    et_ml_model_handler.setLevel(logging.INFO)
    et_ml_model_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    et_ml_model_handler.setFormatter(et_ml_model_formatter)
    et_ml_model_logger.addHandler(et_ml_model_handler)
    et_ml_model_logger.setLevel(logging.INFO)

    # Set up crop_management-specific logging
    crop_management_logger = logging.getLogger('crop_management')
    crop_management_handler = logging.FileHandler('./logfiles/crop_management.log')
    crop_management_handler.setLevel(logging.INFO)
    crop_management_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    crop_management_handler.setFormatter(crop_management_formatter)
    crop_management_logger.addHandler(crop_management_handler)
    crop_management_logger.setLevel(logging.INFO)
    
    
    # Set up ag_wqplan-specific logging
    ag_wqplan_logger = logging.getLogger('ag_wqplan')
    ag_wqplan_handler = logging.FileHandler('./logfiles/ag_wqplan.log')
    ag_wqplan_handler.setLevel(logging.INFO)
    ag_wqplan_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    ag_wqplan_handler.setFormatter(ag_wqplan_formatter)
    ag_wqplan_logger.addHandler(ag_wqplan_handler)
    ag_wqplan_logger.setLevel(logging.INFO)

    # Set up drought-specific logging
    drought_logger = logging.getLogger('drought')
    drought_handler = logging.FileHandler('./logfiles/drought.log')
    drought_handler.setLevel(logging.INFO)
    drought_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    drought_handler.setFormatter(drought_formatter)
    drought_logger.addHandler(drought_handler)
    drought_logger.setLevel(logging.INFO)

    # Set up et_sensor-specific logging
    et_sensor_logger = logging.getLogger('et_sensor')
    et_sensor_handler = logging.FileHandler('./logfiles/et_sensor.log')
    et_sensor_handler.setLevel(logging.INFO)
    et_sensor_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    et_sensor_handler.setFormatter(et_sensor_formatter)
    et_sensor_logger.addHandler(et_sensor_handler)
    et_sensor_logger.setLevel(logging.INFO)

    # Set up smarttap-specific logging
    smarttap_logger = logging.getLogger('smarttap')
    smarttap_handler = logging.FileHandler('./logfiles/smarttap.log')
    smarttap_handler.setLevel(logging.INFO)
    smarttap_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    smarttap_handler.setFormatter(smarttap_formatter)
    smarttap_logger.addHandler(smarttap_handler)
    smarttap_logger.setLevel(logging.INFO)

    # Set up data-specific logging
    data_logger = logging.getLogger('data')
    data_handler = logging.FileHandler('./logfiles/data.log')
    data_handler.setLevel(logging.INFO)
    data_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
    data_handler.setFormatter(data_formatter)
    data_logger.addHandler(data_handler)
    data_logger.setLevel(logging.INFO)

    main_logger.info("All loggers initialized.")
    
    # Example: Initialize a global variable

    #globals.some_global_variable = "Initialized"
    # Add any other initialization logic here
    #print("Globals initialized.")
    