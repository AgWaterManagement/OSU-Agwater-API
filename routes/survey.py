from flask import Blueprint, request
#from apiflask import APIBlueprint
#import psycopg2
from psycopg2.extras import RealDictCursor
import globals
import requests
import json
from datetime import datetime
from services.survey_service import *

#bp = APIBlueprint('survey', __name__)
bp = Blueprint('survey', __name__)

authorized_routes = []



@bp.route("/survey/data", methods=["GET", "POST"])
def survey_data_route():
    """
    Handle survey data operations.

    GET Method:
    -----------
    Retrieve survey data from the database with optional filtering.
    
    Query Parameters:
    - survey_id (int, optional): Specific survey ID to retrieve
    - session_id (str, optional): Filter by specific session ID
    - question (str, optional): Filter by specific question (case-insensitive partial match)
    - description (str, optional): Filter by description (case-insensitive partial match)
    
    Returns (GET):
    {
        "success": bool,
        "message": str,
        "data": [
            {
                "survey_id": int,
                "session_id": str,
                "question": str,
                "response": str,
                "submitted_at": str (ISO 8601 timestamp with timezone)
            }
        ]
    }

    POST Method:
                "start_date": str (ISO 8601 timestamp with timezone),
                "end_date": str (ISO 8601 timestamp with timezone),
                "active": bool,
                "poll_interval": int (seconds),
                "description": str
            }
        ]
    }
    
    POST Method:
    ------------
    Add new experiment data to the database.
    
    Request Body (JSON):
    {
        "survey_id": integer (required) - ID of the survey,
        "session_id": integer (required) - ID of the session,
        "data": list of {
            "question": str (required) - The survey question,
            "response": str (required) - The response to the question
        } (required) - List of question-response pairs
    }
    
    Returns (POST):
    {
        "success": bool,
        "message": str,
        "exp_id": int (ID of the newly created experiment)
    }
    
    Table Schema:
    -------------
    - survey_id: integer
    - session_id: integer
    - question: text
    - response: text
    """
    if request.method == "GET":
        # GET method - retrieve the experiment data to filter the results by
        try:
            survey_id = request.args.get("survey_id")       
            sessionID = request.args.get("session_id")
            question = request.args.get("question")
            success, msg, data = survey_get_data(survey_id, session_id=sessionID, question=question)
            if success:
                return {
                    'success': True,
                    'message': 'Survey data retrieved successfully',
                    'data': data
                }
            else:
             return {'success': False, 'message': msg}, 500  # Internal Server Error
        except Exception as e:
            #globals.fms_logger.error(f"Error fetching user fields: {str(e)}")
            return {'success': False, 'message': str(e)}, 500  # Internal Server Error

        
    elif request.method == "POST":
        #globals.survey_logger.info("Received POST request to add survey data")
        # POST method - add new experiment data
        body = request.get_json()
        if not body:
            globals.survey_logger.error("No data provided in POST request")
            return {'success': False, 'message': 'No data provided'}, 400
        
        # Validate required fields
        if not body.get('survey_id'):
            globals.survey_logger.error("survey_id is required in POST data")
            return {'success': False, 'message': 'Survey ID is required'}, 400
        if not body.get('session_id'):
            globals.survey_logger.error("session_id is required in POST data")
            return {'success': False, 'message': 'Session ID is required'}, 400
        if not body.get('data'):
            globals.survey_logger.error("data is required in POST data")
            return {'success': False, 'message': 'Data is required'}, 400

        survey_id = body.get('survey_id')
        session_id = body.get('session_id')
        #globals.survey_logger.info(f"POST data includes survey_id: {survey_id}, session_id: {session_id}")

        try:
            data = body.get('data')  # Expecting a list of {question, response} dicts
            datastr = json.dumps(data)  # Convert data list to JSON string for logging
            #globals.survey_logger.info(f"Received POST request to add survey data: {datastr}")

        except Exception as e:
            error_msg = f"Error parsing POST data: {str(e)}"
            globals.survey_logger.error(error_msg)
            return {'success': False, 'message': error_msg}, 400
        
        try:
            # Use the sensor_service function to add the experiment
            globals.survey_logger.info(f"Attempting to add survey results for survey_id: {survey_id}, session_id: {session_id}")
            success, message = survey_add_response(survey_id, session_id, data)
             
            if success:
                globals.survey_logger.info(f"Successfully added survey results ID: {survey_id}")
                return {
                    'success': True,
                    'message': 'Survey results added successfully',
                    'survey_id': survey_id
                }
            else:
                globals.survey_logger.error(f"Failed to add survey results: {message}")
                return {'success': False, 'message': message}, 500
                
        except Exception as e:
            error_msg = f"Error adding survey results: {str(e)}"
            globals.survey_logger.error(error_msg)
            return {'success': False, 'message': error_msg}, 500



authorized_routes.append("/survey/summary")
@bp.route("/survey/summary", methods=["GET"])
def survey_summary_route():
    if request.method == "GET":
        # Handle GET request
        survey_id = request.args.get("survey_id")
        if not survey_id:
            return {'success': False, 'message': 'Survey ID is required'}, 400

        success, message, data = survey_get_summary(survey_id)
        if success:
            return {
                'success': True,
                'message': 'Survey sessions summary retrieved successfully',
                'data': data
            }
        else:
            return {'success': False, 'message': message}, 500


authorized_routes.append("/survey/results")
@bp.route("/survey/results", methods=["GET"])
def survey_results_route():
    survey_id = request.args.get("survey_id")
    if not survey_id:
        return {'success': False, 'message': 'Survey ID is required'}, 400

    success, message, data = get_survey_results(survey_id)
    if success:
        return {
            'success': True,
            'message': message,
            'data': data
        }
    else:
        return {'success': False, 'message': message}, 500


authorized_routes.append("/survey/list")
@bp.route("/survey/list", methods=["GET"])
def survey_list_route():
    success, message, data = get_surveys()
    if success:
        return {
            'success': True,
            'message': message,
            'data': data
        }
    else:
        return {'success': False, 'message': message}, 500


authorized_routes.append("/survey/questions")
@bp.route("/survey/questions/<survey_id>", methods=["GET"])
def suvey_get_questions(survey_id):
    if not survey_id:
        return {'success': False, 'message': 'Survey ID is required'}, 400

    success, message, data = get_survey_questions(survey_id)
    if success:
        return {
            'success': True,
            'message': message,
            'data': data
        }
    else:
        return {'success': False, 'message': message}, 500
