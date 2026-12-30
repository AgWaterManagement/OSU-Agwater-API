from flask import current_app
import os
import json
import xml.etree.ElementTree as ET
#from utils.helpers import sort_list_of_dicts
import config

import psycopg2
from psycopg2.extras import RealDictCursor, execute_batch
import globals
import datetime as dt

 
def get_survey_db_connection():
    """
    Get a connection to the Survey PostgreSQL database.
    """
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': 'survey',
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }
    try:
        conn = psycopg2.connect(**db_config)
        return conn
    except psycopg2.Error as e:
        globals.survey_logger.error(f"Database connection error: {str(e)}")
        return None


def survey_upsert_data(conn, table, data, where):
    """
    Upsert (insert or update) data into a PostgreSQL table.
    
    Args:
        conn: Active PostgreSQL connection object
        table (str): Name of the table to upsert into
        data (dict): Dictionary of column names and values to insert/update
        where (dict): Dictionary of column names and values for the WHERE clause
                     Used to determine if record exists for update
    
    Returns:
        tuple: (success: bool, message: str, operation: str)
        operation is either 'INSERT' or 'UPDATE'
    
    Example:
        >>> conn = get_fms_db_connection()
        >>> success, message, operation = fms_upsert_data(
        ...     conn=conn,
        ...     table="field_conditions",
        ...     data={
        ...         "field_id": 1,
        ...         "date": "2025-01-15",
        ...         "t_min_c": 10.5,
        ...         "t_max_c": 25.3,
        ...         "soil_moisture": 45.2
        ...     },
        ...     where={"field_id": 1, "date": "2025-01-15"}
        ... )
    """
    try:
        cursor = conn.cursor()
        
        # Validate table name (security check)
        if not table.replace('_', '').replace('-', '').isalnum():
            return False, "Invalid table name - only alphanumeric characters, underscores, and hyphens allowed", None
        
        # Build WHERE clause for checking existence
        where_conditions = []
        where_values = []
        for key, value in where.items():
            where_conditions.append(f'"{key}" = %s')
            where_values.append(value)
        
        where_clause = " AND ".join(where_conditions)
        
        # Check if record exists
        check_query = f'SELECT COUNT(*) FROM "{table}" WHERE {where_clause}'
        cursor.execute(check_query, where_values)
        exists = cursor.fetchone()[0] > 0
        
        if exists:
            # UPDATE existing record
            update_fields = []
            update_values = []
            
            for key, value in data.items():
                update_fields.append(f'"{key}" = %s')
                update_values.append(value)
            
            # Combine update values with where values
            all_values = update_values + where_values
            
            update_query = f'UPDATE "{table}" SET {", ".join(update_fields)} WHERE {where_clause}'
            cursor.execute(update_query, all_values)
            
            operation = "UPDATE"
            message = f"Successfully updated record in {table}"
            
        else:
            # INSERT new record
            # Combine data and where dictionaries for insert (where conditions should be part of the insert)
            insert_data = {**data, **where}
            
            columns = list(insert_data.keys())
            values = list(insert_data.values())
            
            column_names = ', '.join([f'"{col}"' for col in columns])
            placeholders = ', '.join(['%s'] * len(values))
            
            insert_query = f'INSERT INTO "{table}" ({column_names}) VALUES ({placeholders})'
            cursor.execute(insert_query, values)
            
            operation = "INSERT"
            message = f"Successfully inserted new record into {table}"
        
        # Note: We don't commit here - let the calling function handle transaction management
        return True, message, operation
        
    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error during upsert operation: {str(e)}"
        return False, error_msg, None
        
    except Exception as e:
        error_msg = f"Error during upsert operation: {str(e)}"
        return False, error_msg, None
    
    finally:
        if cursor:
            cursor.close()


# Add survey response data
# data is expected to be a list of {question, response} dicts
def survey_add_response(survey_id, session_id, data):
    try:
        conn = get_survey_db_connection()
        if conn is None:
            return False, "Database connection error"
        
        cursor = conn.cursor()
        
        # Create table...
        #cursor.execute("""...""")
        
        # get current timestamp
        #cursor.execute("SELECT NOW()")
        #current_time = cursor.fetchone()[0] # current timestamp
        
        # get the current time in ISO format
        now = dt.datetime.now()
        
        #print(f"Adding survey response data for survey_id: {survey_id}, session_id: {session_id} at {now.isoformat()}")

        # Upsert data
        operation = None
        for d in data:
            question = d["question"]
            response = d.get("response")
            weight = d.get("weight", -1)

            if isinstance(response, list):
                responses_to_record = response
            else:
                responses_to_record = [response]

            for response_item in responses_to_record:
                if isinstance(response_item, (dict, list)):
                    response_value = json.dumps(response_item)
                else:
                    response_value = response_item

                #print(f"Upserting survey response data for survey_id: {survey_id}, session_id: {session_id} at {now.isoformat()}")
                success, message, operation = survey_upsert_data(
                    conn=conn,
                    table="results",
                    data={
                        "survey_id": survey_id,
                        "session_id": session_id,
                        "question": question,
                        "response": response_value,
                        "weight": weight,
                        "submitted_at": now.isoformat(),
                    },
                    where={"survey_id": survey_id, "session_id": session_id, "question": question, "response": response_value}
                )

                if not success:
                    conn.rollback()
                    return False, message
        
        if success:
            conn.commit()
            return True, f"Survey response data {operation.lower()}d successfully"
        else:
            conn.rollback()
            return False, message
            
    except Exception as e:
        if conn:
            conn.rollback()
        return False, f"Error adding or updating survey response data: {str(e)}"
    finally:
        if conn:
            conn.close()


def survey_get_data(survey_id, session_id=None, question=None):
    """
    Get survey response data from the database.
    
    Args:
        survey_id (int): Required survey ID to filter by
        session_id (str, optional): Filter by specific session ID
        question (str, optional): Filter by specific question (case-insensitive partial match)
    
    Returns:
        tuple: (success: bool, message: str, data: list)
        
    Example:
        >>> success, message, data = survey_get_data(survey_id=1)
        >>> success, message, data = survey_get_data(survey_id=1, session_id="session_001")
        >>> success, message, data = survey_get_data(survey_id=1, question="satisfaction")
    """
    try:
        conn = get_survey_db_connection()
        if conn is None:
            return False, "Database connection error", []
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        # Build query with conditions
        query = 'SELECT * FROM "results"'
        params = []
        conditions = []
        
        # Always filter by survey_id (required)
        conditions.append('"survey_id" = %s')
        params.append(survey_id)
        
        # Optional session_id filter
        if session_id:
            conditions.append('"session_id" = %s')
            params.append(session_id)
        
        # Optional question filter (case-insensitive partial match)
        if question:
            conditions.append('"question" ILIKE %s')
            params.append(f"%{question}%")
        
        # Combine conditions
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        # Order by submission time and question
        query += ' ORDER BY "submitted_at" DESC, "question"'
        
        globals.survey_logger.info(f"Executing query: {query} with params: {params}")
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        # Convert to list of dictionaries and parse JSON responses
        data = []
        for row in rows:
            row_dict = dict(row)
            
            # Try to parse JSON responses back to objects
            if row_dict.get('response'):
                try:
                    # Try to parse as JSON
                    parsed_response = json.loads(row_dict['response'])
                    row_dict['response'] = parsed_response
                except (json.JSONDecodeError, TypeError):
                    # If it's not JSON, keep as string
                    pass
            
            data.append(row_dict)
        
        globals.survey_logger.info(f"Retrieved {len(data)} survey response records for survey_id: {survey_id}")
        
        return True, f"Retrieved {len(data)} survey response records", data
        
    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error retrieving survey data: {str(e)}"
        globals.survey_logger.error(error_msg)
        return False, error_msg, []
        
    except Exception as e:
        error_msg = f"Error retrieving survey data: {str(e)}"
        globals.survey_logger.error(error_msg)
        return False, error_msg, []
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()




def survey_get_summary(survey_id):
    """
    Get a summary of sessions for a survey (unique session IDs and response counts).
    
    Args:
        survey_id (int): Survey ID to get session summary for
    
    Returns:
        tuple: (success: bool, message: str, data: list)
    """
    try:
        conn = get_survey_db_connection()
        if conn is None:
            return False, "Database connection error", []
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        query = '''
            SELECT 
                "session_id",
                COUNT(*) as response_count,
                MIN("submitted_at") as first_response,
                MAX("submitted_at") as last_response
            FROM "results" 
            WHERE "survey_id" = %s 
            GROUP BY "session_id" 
            ORDER BY "first_response" DESC
        '''
        
        cursor.execute(query, [survey_id])
        rows = cursor.fetchall()
        
        data = [dict(row) for row in rows]
        
        #globals.survey_logger.info(f"Retrieved session summary for {len(data)} sessions for survey_id: {survey_id}")
        
        return True, f"Retrieved summary for {len(data)} sessions", data
        
    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error retrieving session summary: {str(e)}"
        #globals.survey_logger.error(error_msg)
        return False, error_msg, []
        
    except Exception as e:
        error_msg = f"Error retrieving session summary: {str(e)}"
        #globals.survey_logger.error(error_msg)
        return False, error_msg, []
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def survey_get_summary(survey_id):
    """
    Get a summary of sessions for a survey (unique session IDs and response counts).
    
    Args:
        survey_id (int): Survey ID to get session summary for
    
    Returns:
        tuple: (success: bool, message: str, data: list)
    """
    try:
        conn = get_survey_db_connection()
        if conn is None:
            return False, "Database connection error", []
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        query = '''
            SELECT 
                "session_id",
                COUNT(*) as response_count,
                MIN("submitted_at") as first_response,
                MAX("submitted_at") as last_response
            FROM "results" 
            WHERE "survey_id" = %s 
            GROUP BY "session_id" 
            ORDER BY "first_response" DESC
        '''
        
        cursor.execute(query, [survey_id])
        rows = cursor.fetchall()
        
        data = [dict(row) for row in rows]
        
        #globals.survey_logger.info(f"Retrieved session summary for {len(data)} sessions for survey_id: {survey_id}")
        
        return True, f"Retrieved summary for {len(data)} sessions", data
        
    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error retrieving session summary: {str(e)}"
        #globals.survey_logger.error(error_msg)
        print(error_msg)
        return False, error_msg, []
        
    except Exception as e:
        error_msg = f"Error retrieving session summary: {str(e)}"
        #globals.survey_logger.error(error_msg)
        print(error_msg)
        return False, error_msg, []
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def get_survey_results(survey_id):
    """
    Get per-question survey results statistics for a survey.

    Aggregates response statistics from the "results" table in the
    survey PostgreSQL database.

    Args:
        survey_id (int | str): Survey ID.

    Returns:
        tuple: (success: bool, message: str, data: dict)
    """
    conn = None
    cursor = None

    def _normalize_responses(value):
      def _as_readable(item):
        if item is None:
          return ""

        if isinstance(item, str):
          stripped = item.strip()
          if not stripped:
            return ""
          json_like = (
            stripped[0] in ("{", "[", '"')
            or stripped in ("true", "false", "null")
            or stripped[0] in "-0123456789"
          )
          if json_like:
            try:
              decoded = json.loads(stripped)
              if decoded != item:
                if isinstance(decoded, list):
                  decoded_items = [
                    _as_readable(entry) for entry in decoded
                    if _as_readable(entry) is not None
                  ]
                  return ", ".join([entry for entry in decoded_items if entry])
                return _as_readable(decoded)
            except Exception:
              return stripped
          return stripped

        if isinstance(item, dict):
          for key in ("label", "name", "text", "value"):
            if key in item and item[key] is not None:
              return _as_readable(item[key])

          parts = []
          for key in sorted(item.keys()):
            value_text = _as_readable(item[key])
            if value_text != "":
              parts.append(f"{key}: {value_text}")
          return "; ".join(parts)

        if isinstance(item, list):
          flattened = [_as_readable(entry) for entry in item]
          flattened = [entry for entry in flattened if entry]
          return ", ".join(flattened)

        return str(item)

      if value is None:
        return [""]

      parsed_value = value
      if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
          return [""]

        json_like = (
          stripped[0] in ("{", "[", '"')
          or stripped in ("true", "false", "null")
          or stripped[0] in "-0123456789"
        )
        if json_like:
          try:
            parsed_value = json.loads(stripped)
          except Exception:
            parsed_value = stripped
        else:
          parsed_value = stripped

      if isinstance(parsed_value, list):
        normalized_items = []
        for item in parsed_value:
          if isinstance(item, list):
            normalized_items.extend(_normalize_responses(item))
          else:
            normalized_items.append(_as_readable(item))

        normalized_items = [item for item in normalized_items if item is not None]
        return normalized_items or [""]

      return [_as_readable(parsed_value)]

    try:
        conn = get_survey_db_connection()
        if conn is None:
            return False, "Database connection error", {}

        cursor = conn.cursor(cursor_factory=RealDictCursor)

        cursor.execute(
            '''
          SELECT "question", "response", "submitted_at", "session_id", "weight"
            FROM "results"
            WHERE "survey_id" = %s
            ORDER BY "submitted_at"
            ''',
            [survey_id]
        )
        response_rows = cursor.fetchall()

        question_buckets = {}
        unique_session_ids = set()
        for row in response_rows:
          session_id = row.get("session_id")
          if session_id is not None and str(session_id).strip() != "":
            unique_session_ids.add(str(session_id))

            question_text = (row.get("question") or "").strip()
            if not question_text:
                continue

            if question_text not in question_buckets:
                question_buckets[question_text] = {
                    "question": question_text,
                    "total_answers": 0,
                    "unique_answers": 0,
                    "first_answered_at": None,
                    "last_answered_at": None,
                    "answers": {},
                }

            bucket = question_buckets[question_text]

            submitted_at = row.get("submitted_at")
            if bucket["first_answered_at"] is None or (
                submitted_at is not None and submitted_at < bucket["first_answered_at"]
            ):
                bucket["first_answered_at"] = submitted_at
            if bucket["last_answered_at"] is None or (
                submitted_at is not None and submitted_at > bucket["last_answered_at"]
            ):
                bucket["last_answered_at"] = submitted_at

            _response = row.get("response")
            normalized_answers = _normalize_responses(_response)
            bucket["total_answers"] += len(normalized_answers)

            weight = row.get("weight", -1)
            for normalized_answer in normalized_answers:
              if normalized_answer not in bucket["answers"]:
                bucket["answers"][normalized_answer] = {"count": 0, "weights": []}
              bucket["answers"][normalized_answer]["count"] += 1
              bucket["answers"][normalized_answer]["weights"].append(weight)

        #ordered_questions = sorted(question_buckets.keys())
        ordered_questions = question_buckets.keys()

        question_results = []
        for question_text in ordered_questions:
            bucket = question_buckets[question_text]
            total_answers = bucket["total_answers"]
            answers_sorted = sorted(bucket["answers"].items(), key=lambda item: item[1]["count"], reverse=True)

            answers = []
            for answer_value, answer_data in answers_sorted:
                count = answer_data["count"]
                weights = answer_data["weights"]
                percent = round((count / total_answers) * 100, 2) if total_answers else 0.0
                answers.append({
                    "answer": answer_value,
                    "count": count,
                    "percent": percent,
                    "weights": weights,
                })

            most_common_answer = answers[0]["answer"] if answers else None
            most_common_count = answers[0]["count"] if answers else 0

            question_results.append({
                "question_name": question_text,
                "question_column": question_text,
                "total_answers": total_answers,
                "unique_answers": len(bucket["answers"]),
                "most_common_answer": most_common_answer,
                "most_common_count": most_common_count,
                "first_answered_at": bucket["first_answered_at"],
                "last_answered_at": bucket["last_answered_at"],
                "answers": answers,
            })


        result_questions, questions_message, payload_questions = get_survey_questions(survey_id)
        questions = payload_questions.get("questions", {}) if result_questions and payload_questions else {}

        # order the question_results according to the order of questions in the survey definition 
        # if possible
        if isinstance(questions, list):
            question_order = {}
            question_metadata = {}
            for idx, question_def in enumerate(questions):
                if not isinstance(question_def, dict):
                    continue

                name_value = question_def.get("name")
                if not isinstance(name_value, str):
                    continue

                name_key = name_value.strip()
                if name_key and name_key not in question_order:
                    question_order[name_key] = idx

                if name_key and name_key not in question_metadata:
                    question_metadata[name_key] = {
                        "label": question_def.get("label"),
                        "type": question_def.get("type")
                    }

            question_results.sort(
                key=lambda result: question_order.get(
                    (result.get("question_name") or "").strip(),
                    float('inf')
                )
            )

            for result in question_results:
                result_key = (result.get("question_name") or "").strip()
                metadata = question_metadata.get(result_key, {})
                result["question_label"] = metadata.get("label")
                result["question_type"] = metadata.get("type")
        else:
            for result in question_results:
                result["question_label"] = None
                result["question_type"] = None
            
        payload = {
            "survey_id": survey_id,
            "unique_sessions": len(unique_session_ids),
            "question_count": len(question_results),
            "questions": questions,
            "question_results": question_results,
        }

        return True, f"Retrieved survey results for {len(question_results)} questions", payload

    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error retrieving survey results: {str(e)}"
        print(error_msg)
        return False, error_msg, {}

    except Exception as e:
        error_msg = f"Error retrieving survey results: {str(e)}"
        print(error_msg)
        return False, error_msg, {}

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def get_surveys():
    """
    Get all survey records from the surveys table.

    Returns:
        tuple: (success: bool, message: str, data: list)
    """
    conn = None
    cursor = None

    try:
        conn = get_survey_db_connection()
        if conn is None:
            return False, "Database connection error", []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        query = 'SELECT * FROM "surveys" ORDER BY "id" DESC'
        cursor.execute(query)
        rows = cursor.fetchall()

        data = [dict(row) for row in rows]
        return True, f"Retrieved {len(data)} surveys", data

    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error retrieving surveys: {str(e)}"
        globals.survey_logger.error(error_msg)
        return False, error_msg, []

    except Exception as e:
        error_msg = f"Error retrieving surveys: {str(e)}"
        globals.survey_logger.error(error_msg)
        return False, error_msg, []

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def get_survey_questions(survey_id):
    """
    Get the questions field from surveys table for a specific survey.

    The questions field is expected to contain a stringified JSON object.

    Args:
        survey_id (int | str): Survey identifier.

    Returns:
        tuple: (success: bool, message: str, data: dict)
    """
    conn = None
    cursor = None

    try:
        conn = get_survey_db_connection()
        if conn is None:
            return False, "Database connection error", {}

        cursor = conn.cursor(cursor_factory=RealDictCursor)

        cursor.execute(
            '''
            SELECT "column_name"
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'surveys'
              AND column_name IN ('survey_id', 'id')
            '''
        )
        id_columns = {row["column_name"] for row in cursor.fetchall()}

        if "survey_id" in id_columns:
            id_column = "survey_id"
        elif "id" in id_columns:
            id_column = "id"
        else:
            return False, "Neither survey_id nor id column exists on surveys table", {}

        query = f'SELECT "questions" FROM "surveys" WHERE "{id_column}" = %s LIMIT 1'
        cursor.execute(query, [survey_id])
        row = cursor.fetchone()

        if not row:
            return False, f"Survey not found for {id_column}={survey_id}", {}

        raw_questions = row.get("questions")
        parsed_questions = raw_questions

        if isinstance(raw_questions, str):
            stripped_questions = raw_questions.strip()
            if stripped_questions:
                try:
                    parsed_questions = json.loads(stripped_questions)
                except (json.JSONDecodeError, TypeError):
                    parsed_questions = raw_questions

        payload = {
            "survey_id": survey_id,
            "questions": parsed_questions
        }

        return True, "Retrieved survey questions successfully", payload

    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error retrieving survey questions: {str(e)}"
        globals.survey_logger.error(error_msg)
        return False, error_msg, {}

    except Exception as e:
        error_msg = f"Error retrieving survey questions: {str(e)}"
        globals.survey_logger.error(error_msg)
        return False, error_msg, {}

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# if main
if __name__ == "__main__":
    
    data = {
    "survey_id": 3,
    "session_id": "2f17ebb2-55b6-4b37-9ab6-819a12c7b0f9",
    "data": [
        {
            "question": "Q1. Primary Role",
            "response": [
                "Teaching"
            ]
        },
        {
            "question": "Q2. Primary Role Regions",
            "response": ""
        },
        {
            "question": "Q3. Stakeholder Level of Concern",
            "response": "Not concerned"
        },
        {
            "question": "Q4. Priorities",
            "response": {
                "Short Term Drought Forecasts": 0,
                "Long Term Drought Forecasts": 0,
                "Prior Year Water Use": 0,
                "Crop Switching for Water Savings": 0,
                "Irrigation Technologies": 0,
                "Financial Assistance Info": 0
            }
        },
        {
            "question": "Q5. Challenges",
            "response": [
                "Reduced irrigation water allocations"
            ]
        },
        {
            "question": "Q6. Other Challenges",
            "response": ""
        },
        {
            "question": "Q7. Reporting Scales",
            "response": [
                "Field/Farm-scale"
            ]
        },
        {
            "question": "Q8. Water Budget Meetings",
            "response": "Frequently"
        },
        {
            "question": "Additional Drought Information",
            "response": ""
        },
        {
            "question": "Q10. Information Delivery Types",
            "response": {
                "Online Tools": 0,
                "Online Factsheets": 0,
                "Paper Factsheets": 0,
                "Field Days": 0
            }
        },
        {
            "question": "Q11. Additional Outreach Strategies",
            "response": ""
        },
        {
            "question": "Q12. Email",
            "response": "john.bolte@oregonstate.edu"
        }
    ]
}
    
    
    
    
    
    
    
    
    
    
    # Test adding survey response
    survey_id = 3
    
    
    
    
    
    
    
    
    
    # Add responses
    success, msg, session_summary = get_survey_results(survey_id)
    if success:
        print(json.dumps(session_summary, indent=2, default=str))
    else:
        print(f"Error: {msg}")