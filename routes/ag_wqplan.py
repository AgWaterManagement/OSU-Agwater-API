from flask import request, send_file
from apiflask import APIBlueprint
from pydantic import BaseModel, Field
import json
from datetime import date, datetime
import os
from pathlib import Path
import globals

from services.ag_wqplan_service import *
from services.ag_wqplan_calc_service import *

from werkzeug.utils import secure_filename

bp = APIBlueprint('Ag Water Quality Services', __name__)
#bp = Blueprint('ag_wqplan', __name__)

authorized_routes = []


def _json_serializer(obj):
    """Serialize non-JSON-native values for route responses."""
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    raise TypeError(f"Type {type(obj).__name__} is not JSON serializable")


SITE_PHOTOS_DIR = Path(r"d:/Websites/AgWaterAPI/ag_wqplan/site_photos")
IMAGES_DIR = Path(r"d:/Websites/AgWaterAPI/ag_wqplan/images")

def _save_site_photo(photo_file):
    """Save an uploaded site photo and return the stored filename and path."""
    SITE_PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

    original_name = secure_filename(photo_file.filename or "")
    if not original_name:
        original_name = "site_photo"
        
    # Append a timestamp to the filename to ensure uniqueness
    timestamp = datetime.now().strftime("%Y_%m_%d")
    
    filename = os.path.splitext(original_name)[0]  # Get the filename without extension
    extension = os.path.splitext(original_name)[1]  # Get the file extension
    saved_filename = f"{filename}_{timestamp}{extension}"

    saved_path = SITE_PHOTOS_DIR / saved_filename
    photo_file.save(saved_path)
    return saved_filename, saved_path

def _save_image(photo_file):
    """Save an uploaded image and return the stored filename and path."""
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    original_name = secure_filename(photo_file.filename or "")
    if not original_name:
        original_name = "image"
        
    # Append a timestamp to the filename to ensure uniqueness
    #timestamp = datetime.now().strftime("%Y_%m_%d")
    
    filename = os.path.splitext(original_name)[0]  # Get the filename without extension
    extension = os.path.splitext(original_name)[1]  # Get the file extension
    saved_filename = f"{filename}{extension}"

    saved_path = IMAGES_DIR / saved_filename
    photo_file.save(saved_path)
    return saved_filename, saved_path

#### COMMODITIES

authorized_routes.append("/agwqplan/commodities")
@bp.route("/agwqplan/commodities", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_commodities():
    if request.method == "PUT":
        try:
            payload = request.get_json(silent=True)
            ok, result, count, inserted_record_ids = awp_upsert_commodities(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Commodities upserted successfully", "result": result, "count": count, "inserted_record_ids": inserted_record_ids}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_commodities PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert commodities"}), 500

    if request.method == "DELETE":
        try:
            payload = request.get_json(silent=True)
            ok, result, count = awp_delete_commodities(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Commodities deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_commodities DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete commodities"}), 500

    try:
        globals.ag_wqplan_logger.info("Fetching commodity types")
        commodities = awp_get_commodities()
        return json.dumps({"success": True, "data": commodities}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"get_commodities route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to fetch commodities"}), 500


#### SITES

authorized_routes.append("/agwqplan/sites")
@bp.route("/agwqplan/sites", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_sites():
    if request.method == "PUT":
        try:
            payload = request.get_json(silent=True)
            ok, result, count, inserted_record_ids = awp_upsert_sites(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Sites upserted successfully", "result": result, "count": count, "inserted_record_ids": inserted_record_ids}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_sites PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert sites"}), 500

    if request.method == "DELETE":
        try:
            payload = request.get_json(silent=True)  # eg [{ id: siteID }])
            globals.ag_wqplan_logger.info(f"Deleting sites with payload: {payload}")
            ok, result, count = awp_delete_sites(payload)
            if not ok:
                globals.ag_wqplan_logger.error(f"Error deleting sites: {result}")
                return json.dumps({"success": False, "error": result}), 400
            globals.ag_wqplan_logger.info(f"Sites deleted successfully: {result}")
            return json.dumps({"success": True, "message": "Sites deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_sites DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete sites"}), 500

    try:
        globals.ag_wqplan_logger.info("Fetching sites")
        owner_id = request.args.get("owner_id")
        sites = awp_get_sites(owner_id)
        return json.dumps({"success": True, "sites": sites}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"get_sites route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to fetch sites"}), 500


#### SITE IMAGES

authorized_routes.append("/agwqplan/site/images")
@bp.route("/agwqplan/site/images", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_site_images():
    if request.method == "PUT":
        try:
            photo_file = request.files.get("file")
            globals.ag_wqplan_logger.info(f"Received photo file: {photo_file.filename if photo_file else 'No file'}")   
            if photo_file is not None:
                #plan_id = request.form.get("plan_id")
                #description = request.form.get("description", "")

                #if not plan_id:
                #    return json.dumps({"success": False, "error": "Missing plan_id"}), 400

                if not photo_file.filename:
                    return json.dumps({"success": False, "error": "Missing photo file"}), 400

                saved_filename, saved_path = _save_site_photo(photo_file)

                '''
                payload = request.form.to_dict(flat=True)
                payload["plan_id"] = plan_id
                payload["description"] = description
                payload["file_name"] = saved_filename
                payload["file_path"] = str(saved_path)

                ok, result, count, inserted_record_ids = awp_upsert_site_images(payload)
                if not ok:
                    return json.dumps({"success": False, "error": result}), 400
                '''
                return json.dumps(
                    {
                        "success": True,
                        "message": "Site image uploaded successfully",
                        #"result": result,
                        #"count": count,
                        #"inserted_record_ids": inserted_record_ids,
                        "file_name": saved_filename,
                        "url_path": '/agwq_plan/site_photos/' + saved_filename,
                    },
                    default=_json_serializer,
                ), 200

                '''
            elif request.form.get('id') is not None:  # update description for existing image
                id = request.form.get('id')
                description = request.form.get("description", "")
                payload = [{ 'id': id, 'description': description }]
                
                ok, result, count, inserted_record_ids = awp_upsert_site_images(payload)
                if not ok:
                    return json.dumps({"success": False, "error": result}), 400

                return json.dumps(
                    {
                        "success": True,
                        "message": "Site image details updated successfully",
                        "result": result,
                        "count": count,
                        "inserted_record_ids": inserted_record_ids,
                    },
                    default=_json_serializer,
                ), 200
                '''
            else:
                #payload = request.get_json(silent=True)
                #ok, result, count = awp_upsert_site_images(payload)
                #if not ok:
                #    return json.dumps({"success": False, "error": result}), 400
                return json.dumps({"success": False, "message": "Photo file or id is required", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_site_images PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert site images"}), 500

    if request.method == "DELETE":
        try:

            '''    payload = request.form.to_dict(flat=True)
                payload["site_id"] = site_id
                payload["description"] = description
                payload["file_name"] = saved_filename
                payload["file_path"] = str(saved_path)
            '''
            photo_id = request.args.get("id")
            file_name = request.args.get("file_name")
            if not photo_id:
                return json.dumps({"success": False, "error": "Missing id parameter"}), 400
            if not file_name:
                return json.dumps({"success": False, "error": "Missing file_name parameter"}), 400
            ok, result, count = awp_delete_site_image(photo_id, file_name)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Site images deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_site_images DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete site images"}), 500

    if request.method == "GET":
        try:
            # DEFAULT: GET request to fetch site images
            globals.ag_wqplan_logger.info("Fetching site images")
        
            # get the plan_id from the query parameters
            plan_id = request.args.get("plan_id")
            if not plan_id:
                return json.dumps({"success": False, "error": "Missing plan_id parameter"}), 400
        
            site_images = awp_get_site_images(plan_id)
            return json.dumps({"success": True, "images": site_images}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_site_images route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to fetch site images"}), 500

    return json.dumps({"success": False, "error": "Failed to fetch site images"}), 500


#### CATEGORIES

authorized_routes.append("/agwqplan/categories")
@bp.route("/agwqplan/categories", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_categories():
    if request.method == "PUT":
        try:
            payload = request.get_json(silent=True)
            ok, result, count, inserted_record_ids = awp_upsert_categories(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Categories upserted successfully", "result": result, "count": count, "inserted_record_ids": inserted_record_ids}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_categories PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert categories"}), 500

    if request.method == "DELETE":
        try:
            payload = request.get_json(silent=True)
            ok, result, count = awp_delete_categories(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Categories deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_categories DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete categories"}), 500

    try:
        globals.ag_wqplan_logger.info("Fetching categories")
        categories = awp_get_categories()
        return json.dumps({"success": True, "data": categories}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"get_categories route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to fetch categories"}), 500


#### PRACTICES

authorized_routes.append("/agwqplan/practices")
@bp.route("/agwqplan/practices", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_practices():
    if request.method == "PUT":
        try:
            payload = request.get_json(silent=True)
            ok, result, count, inserted_record_ids = awp_upsert_practices(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Practices upserted successfully", "result": result, "count": count, "inserted_record_ids": inserted_record_ids}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_practices PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert practices"}), 500

    if request.method == "DELETE":
        try:
            payload = request.get_json(silent=True)
            ok, result, count = awp_delete_practices(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Practices deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_practices DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete practices"}), 500

    try:
        globals.ag_wqplan_logger.info("Fetching practices")
        practices = awp_get_practices()
        return json.dumps({"success": True, "data": practices}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"get_practices route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to fetch practices"}), 500
    
    
#### CONCERNS

authorized_routes.append("/agwqplan/concerns")
@bp.route("/agwqplan/concerns", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_concerns():
    if request.method == "PUT":
        try:
            payload = request.get_json(silent=True)
            ok, result, count, inserted_record_ids = awp_upsert_concerns(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Concerns upserted successfully", "result": result, "count": count, "inserted_record_ids": inserted_record_ids}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_concerns PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert concerns"}), 500

    if request.method == "DELETE":
        try:
            payload = request.get_json(silent=True)
            ok, result, count = awp_delete_concerns(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Concerns deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_concerns DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete concerns"}), 500

    try:
        globals.ag_wqplan_logger.info("Fetching concerns")
        concerns = awp_get_concerns()
        return json.dumps({"success": True, "data": concerns}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"get_concerns route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to fetch concerns"}), 500    


#### CONCERN QUESTIONS

authorized_routes.append("/agwqplan/concernQuestions")
@bp.route("/agwqplan/concernQuestions", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_concern_questions():
    if request.method == "PUT":
        try:
            payload = request.get_json(silent=True)
            ok, result, count, inserted_record_ids = awp_upsert_concern_questions(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Concern questions upserted successfully", "result": result, "count": count, "inserted_record_ids": inserted_record_ids}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_concern_questions PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert concern questions"}), 500

    if request.method == "DELETE":
        try:
            payload = request.get_json(silent=True)
            ok, result, count = awp_delete_concern_questions(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Concern questions deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_concern_questions DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete concern questions"}), 500

    try:
        globals.ag_wqplan_logger.info("Fetching concern questions")
        concern_questions = awp_get_concern_questions()
        return json.dumps({"success": True, "data": concern_questions}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"get_concern_questions route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to fetch concern questions"}), 500


#### GOALS

authorized_routes.append("/agwqplan/goals")
@bp.route("/agwqplan/goals", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_goals():
    if request.method == "PUT":
        try:
            payload = request.get_json(silent=True)
            ok, result, count, inserted_record_ids = awp_upsert_goals(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Goals upserted successfully", "result": result, "count": count, "inserted_record_ids": inserted_record_ids}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_goals PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert goals"}), 500

    if request.method == "DELETE":
        try:
            payload = request.get_json(silent=True)
            ok, result, count = awp_delete_goals(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Goals deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_goals DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete goals"}), 500

    try:
        globals.ag_wqplan_logger.info("Fetching goals")
        goals = awp_get_goals()
        return json.dumps({"success": True, "data": goals}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"get_goals route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to fetch goals"}), 500





#### Area Rules

authorized_routes.append("/agwqplan/areaRules")
@bp.route("/agwqplan/areaRules", methods=["GET", "PUT", "DELETE"])
def get_area_rules():
    try:
        globals.ag_wqplan_logger.info("Fetching area rules")
        #area_rules = awp_get_area_rules()
        # load the area rules from the area_rules.json file
        with open('./ag_wqplan/area_rules.json', 'r', encoding='utf-8') as f:
            area_rules = json.load(f)
            
        return json.dumps({"success": True, "data": area_rules}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"get_area_rules route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to fetch area rules"}), 500





#### PLANS/REPORTS
#authorized_routes.append("/agwqplan/plans")
@bp.route("/agwqplan/plans", methods=["GET", "PUT", "DELETE"])
@bp.doc(hide=True)
def get_reports():
    if request.method == "PUT":
        try:
            #request_header = request.headers.get("Authorization", "")
            
            globals.ag_wqplan_logger.info("Upserting reports")
            payload = request.get_json(silent=True)
            globals.ag_wqplan_logger.info(f"Payload for upserting reports: {payload}")
            ok, result, count, inserted_record_ids = awp_upsert_reports(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Reports upserted successfully", "result": result, "count": count, "inserted_record_ids": inserted_record_ids}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_reports PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert reports"}), 500

    if request.method == "DELETE":
        try:
            globals.ag_wqplan_logger.info("Deleting reports")
            payload = request.get_json(silent=True)
            ok, result, count = awp_delete_reports(payload)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Reports deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_reports DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete reports"}), 500

    if request.method == "GET":
        try:
            user_name = request.args.get("user_name", None)
            globals.ag_wqplan_logger.info(f"Fetching reports for user_name: {user_name}")
            reports = awp_get_reports(user_id=user_name)
            return json.dumps({"success": True, "reports": reports}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_reports route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to fetch reports"}), 500
        
    return json.dumps({"success": False, "error": "Failed to fetch reports"}), 500




#### PRACTICE IMAGES

authorized_routes.append("/agwqplan/images")
@bp.route("/agwqplan/images", methods=["GET", "PUT", "POST", "DELETE"])
@bp.doc(hide=True)
def get_images():
    if request.method == "POST":
        try:
            photo_file = request.files.get("file") or request.files.get("image")
            globals.ag_wqplan_logger.info(f"Received photo file: {photo_file.filename if photo_file else 'No file'}")

            if photo_file is None or not photo_file.filename:
                return json.dumps({"success": False, "error": "Missing photo file"}), 400

            saved_filename, saved_path = _save_image(photo_file)

            title = (request.form.get("title") or os.path.splitext(saved_filename)[0]).strip()
            description = (request.form.get("description") or "").strip()
            source = (request.form.get("source") or "").strip()
            raw_keywords = request.form.get("keywords", "")

            keywords = []
            if raw_keywords:
                try:
                    parsed_keywords = json.loads(raw_keywords)
                    if isinstance(parsed_keywords, list):
                        keywords = [str(keyword).strip() for keyword in parsed_keywords if str(keyword).strip()]
                except json.JSONDecodeError:
                    keywords = [
                        keyword.strip()
                        for keyword in raw_keywords.replace(";", ",").split(",")
                        if keyword.strip()
                    ]

            record = {
                "filename": saved_filename,
                "title": title,
                "description": description,
                "keywords": keywords,
                "source": source,
            }
            ok, result, count, record_ids = awp_upsert_images(record, conflict_columns=("filename",))
            if not ok:
                return json.dumps({"success": False, "error": result}), 400

            return json.dumps(
                {
                    "success": True,
                    "message": "Practice image uploaded successfully",
                    "file_name": saved_filename,
                    "url_path": '/agwq_plan/images/practices/' + saved_filename,
                    "count": count,
                    "record_ids": record_ids,
                },
                default=_json_serializer,
            ), 200

        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_images POST route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to save practice image"}), 500


    if request.method == "PUT":  # updates description, tags for existing image
        try:
            payload = request.get_json(silent=True)
            globals.ag_wqplan_logger.info(f"Received payload for upserting image: {payload}")

            if isinstance(payload, dict):
                payload = [payload]
            if not isinstance(payload, list) or not payload:
                return json.dumps({"success": False, "error": "Expected a non-empty JSON array"}), 400

            id = payload[0].get("id")
            if not id:
                return json.dumps({"success": False, "error": "Missing image ID"}), 400
            #filename = payload.get("filename")
            #if not filename:
            #    return json.dumps({"success": False, "error": "Missing filename"}), 400
            title = payload[0].get("title")
            if not title:
                return json.dumps({"success": False, "error": "Missing title"}), 400
            description = payload[0].get("description")
            if not description:
                return json.dumps({"success": False, "error": "Missing description"}), 400
            source = payload[0].get("source")
            if not source:
                return json.dumps({"success": False, "error": "Missing source"}), 400
            keywords = payload[0].get("keywords",[])
            #if not keywords:
            #    return json.dumps({"success": False, "error": "Missing keywords"}), 400
            
            globals.ag_wqplan_logger.info(f"Upserting image with ID: {id}, title: {title}, description: {description}, keywords: {keywords}")

            records = [{
                "id": id,
                "title": title,
                "description": description,
                "source": source,
                "keywords": keywords
            }]

            globals.ag_wqplan_logger.info(f"Upserting image records: {records}")
            ok, result, count, record_ids = awp_upsert_images(records, conflict_columns=("id",))
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({
                "success": True,
                "upserted": len(records),
                "count": len(records),
                "record_ids": record_ids,
            }, default=_json_serializer), 200

        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_site_images PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert site images"}), 500

    if request.method == "DELETE":
        try:
            photo_id = request.args.get("id")
            file_name = request.args.get("file_name")
            if not photo_id:
                return json.dumps({"success": False, "error": "Missing id parameter"}), 400
            if not file_name:
                return json.dumps({"success": False, "error": "Missing file_name parameter"}), 400
            ok, result, count = awp_delete_site_image(photo_id, file_name)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "message": "Site images deleted successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_site_images DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to delete site images"}), 500

    if request.method == "GET":
        try:
            # DEFAULT: GET request to fetch site images
            globals.ag_wqplan_logger.info("Fetching  images")
        
            # get the plan_id from the query parameters
            keywords = request.args.get("keywords")
            #if not keywords:
            #    return json.dumps({"success": False, "error": "Missing keywords parameter"}), 400
        
            images = awp_get_images(keywords)
            return json.dumps({"success": True, "images": images}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_practice_images route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to fetch practice images"}), 500

    return json.dumps({"success": False, "error": "Failed to fetch practice images"}), 500


'''
authorized_routes.append("/agwqplan/images/init")
@bp.route("/agwqplan/images/init", methods=[ "GET"])
@bp.doc(hide=True)
def init_images():
    if request.method == "GET":
        try:
            result, msg,inserted, inserted_ids = awp_init_image_table()
            return json.dumps(
                    {
                        "success": result,
                        "message": msg,
                        "inserted": inserted,
                        "inserted_ids": inserted_ids
                    },
                    default=_json_serializer,
                ), 200

        except Exception as e:
            globals.ag_wqplan_logger.error(f"get_site_images PUT route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to upsert site images"}), 500

    return json.dumps({"success": False, "error": "Failed to fetch practice images"}), 500

'''



#### USERS AND AUTH
'''
authorized_routes.append("/agwqplan/auth/users/init")
@bp.route("/agwqplan/auth/users/init", methods=["POST"])
@bp.doc(hide=True)
def init_users_table():
    try:
        ok, result = awp_init_users_table()
        if not ok:
            return json.dumps({"success": False, "error": result}), 500
        return json.dumps({"success": True, "message": result}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"init_users_table route error: {str(e)}")
        return json.dumps({"success": False, "error": "Failed to initialize users table"}), 500
'''

@bp.route("/agwqplan/auth/users", methods=["GET","POST", "DELETE"])
@bp.doc(hide=True)
def manage_users():
    if request.method == "POST":  # creates a new user
        try:
            payload = request.get_json(silent=True) or {}
            username = payload.get("username")
            password = payload.get("password")
            role = payload.get("role")
            email = payload.get("email")

            ok, result = awp_add_user(username, password, role, email)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400

            return json.dumps({"success": True, "message": "User created successfully", "result": result}, default=_json_serializer), 201
        except Exception as e:
            globals.ag_wqplan_logger.error(f"manage_users POST route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to create user"}), 500

    if request.method == "DELETE":  # deletes an existing user
        try:
            payload = request.get_json(silent=True) or {}
            user_id = payload.get("id")
            username = payload.get("username")

            ok, result, count = awp_remove_user(user_id=user_id, username=username)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400

            return json.dumps({"success": True, "message": "User removed successfully", "result": result, "count": count}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"manage_users DELETE route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to remove user"}), 500

    if request.method == "GET":  # deletes an existing user
        try:
            #payload = request.get_json(silent=True) or {}
            #user_id = payload.get("id")
            #username = payload.get("username")
            apikey = request.args.get("apiKey", '')
            ok, records = awp_get_user_list(secret_key=apikey)
            if not ok:
                return json.dumps({"success": False, "error": result}), 400
            return json.dumps({"success": True, "users": records}, default=_json_serializer), 200
        except Exception as e:
            globals.ag_wqplan_logger.error(f"manage_users GET route error: {str(e)}")
            return json.dumps({"success": False, "error": "Failed to fetch users"}), 500


@bp.route("/agwqplan/auth/login", methods=["POST"])
@bp.doc(hide=True)
def authenticate_user():
    try:
        payload = request.get_json(silent=True) or {}
        username = payload.get("username")
        password = payload.get("password")
        otp_code = payload.get("otp_code")

        ok, result = awp_authenticate_user_2fa(username, password, otp_code)
        if not ok:
            return json.dumps({"success": False, "error": result}), 401

        return json.dumps({"success": True, "message": "Authentication successful", "result": result}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"authenticate_user route error: {str(e)}")
        return json.dumps({"success": False, "error": "Authentication failed"}), 500
    
    
    
########################################################################################################
# CALCULATORS
########################################################################################################

# Define the Pydantic model for grassed waterway request parameters
class AgWqPlanGrassedWaterwayRequest(BaseModel):
    Q: float = Field(..., description="The flow rate.")
    slope: float = Field(..., description="The slope of the channel.")
    channel_type: str = Field("trapezoidal", description="The type of channel.")
    side_slope: float = Field(4.0, description="The side slope of the channel.")
    soil_category: str = Field("erodible", description="The soil category.")
    allowable_soil_stress: float = Field(..., description="The allowable soil stress.")
    d75: float | None = Field(None, description="The d75 value.")
    CF: float = Field(0.75, description="The CF value.")
    CI_stability: float = Field(4.44, description="The CI stability value.")
    CI_capacity: float = Field(5.60, description="The CI capacity value.")
    vegetation_height: float | None = Field(None, description="The vegetation height.")
    stem_density: float | None = Field(None, description="The stem density.")
    min_bottom_width: float = Field(0.0, description="The minimum bottom width.")
    freeboard: float = Field(0.0, description="The freeboard.")
    width_rounding: float = Field(0.0, description="The width rounding.")
    depth_rounding: float = Field(0.0, description="The depth rounding.")
    max_depth: float = Field(10.0, description="The maximum depth.")
    max_width: float = Field(200.0, description="The maximum width.")

authorized_routes.append("/agwqplan/calc/grassed_waterway")
@bp.route("/agwqplan/calc/grassed_waterway", methods=["POST"])
def grassed_waterway():
    try:
        payload = request.get_json(silent=True) or {}

        ok, result = awc_design_grassed_waterway(
           Q = payload.get("Q"),
           slope = payload.get("slope"),
           channel_type= payload.get("channel_type") or "trapezoidal",
           side_slope= payload.get("side_slope") or 4.0,
           soil_category= payload.get("soil_category") or "erodible",
           allowable_soil_stress=payload.get("allowable_soil_stress"),
           d75=payload.get("d75") or None,
           CF=payload.get("CF") or 0.75,
           CI_stability= payload.get("CI_stability") or 4.44,
           CI_capacity= payload.get("CI_capacity") or 5.60,
           vegetation_height=payload.get("vegetation_height") or None,
           stem_density=payload.get("stem_density") or None,
           min_bottom_width=payload.get("min_bottom_width") or 0.0,
           freeboard=payload.get("freeboard") or 0.0,
           width_rounding=payload.get("width_rounding") or 0.0,
           depth_rounding=payload.get("depth_rounding") or 0.0,
           max_depth=payload.get("max_depth") or 10.0,
           max_width=payload.get("max_width") or 200.0
        )
        
        if not ok:
            return json.dumps({"success": False, "error": result}), 401

        return json.dumps({"success": True, "message": "Authentication successful", "result": result}, default=_json_serializer), 200
    except Exception as e:
        globals.ag_wqplan_logger.error(f"authenticate_user route error: {str(e)}")
        return json.dumps({"success": False, "error": "Authentication failed"}), 500


authorized_routes.append("/agwqplan/calc/filter_strip")
@bp.route("/agwqplan/calc/filter_strip", methods=["POST"])
def filter_strip():
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
           return json.dumps({
               "success": False,
               "error": "Request body must be a JSON object",
           }), 400

        ok, result = awc_design_filter_strip(
           sediment_delivery_rate_t_ac_yr=payload.get(
               "sediment_delivery_rate_t_ac_yr"
           ),
           contributing_area_ac=payload.get("contributing_area_ac"),
           filter_strip_length_ft=payload.get("filter_strip_length_ft"),
           trapping_efficiency=payload.get("trapping_efficiency"),
           sediment_leaving_rate_t_ac_yr=payload.get(
               "sediment_leaving_rate_t_ac_yr"
           ),
           filter_strip_width_ft=payload.get("filter_strip_width_ft"),
           entering_slope_percent=payload.get("entering_slope_percent", 1.0),
           vegetation_stem_spacing_in=payload.get(
               "vegetation_stem_spacing_in", 0.9
           ),
           has_concentrated_flow=payload.get("has_concentrated_flow", False),
           concentrated_flow_converted=payload.get(
               "concentrated_flow_converted", False
           ),
           leading_edge_on_contour=payload.get(
               "leading_edge_on_contour", True
           ),
           target_life_years=payload.get("target_life_years", 10.0),
           max_sediment_accumulation_in=payload.get(
               "max_sediment_accumulation_in", 6.0
           ),
        )

        if not ok:
           return json.dumps({"success": False, "error": result}), 400

        return json.dumps({
           "success": True,
           "message": "Filter strip design calculated successfully",
           "result": result,
        }, default=_json_serializer), 200
    except (TypeError, ValueError) as e:
        return json.dumps({"success": False, "error": str(e)}), 400
    except Exception as e:
        globals.ag_wqplan_logger.error(f"filter_strip route error: {str(e)}")
        return json.dumps({
           "success": False,
           "error": "Failed to calculate filter strip design",
        }), 500


authorized_routes.append("/agwqplan/calc/filter_strip_event")
@bp.route("/agwqplan/calc/filter_strip_event", methods=["POST"])
def filter_strip_event():
    # For direct calculations, provide R_factor and either K_factor or soil_components.
    try:
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
           return json.dumps({
               "success": False,
               "error": "Request body must be a JSON object",
           }), 400

        required_fields = (
           "field_area_ha",
           "field_slope_pct",
           "field_slope_length_m",
           "C_factor",
        )
        missing_fields = [
           field for field in required_fields
           if payload.get(field) is None
        ]
        if missing_fields:
           return json.dumps({
               "success": False,
               "error": "Missing required fields: " + ", ".join(missing_fields),
           }), 400
        if (
           payload.get("R_factor") is None
           and payload.get("soil_components") is None
           and payload.get("K_factor") is None
        ):
           return json.dumps({
               "success": False,
               "error": (
                   "Provide R_factor and one of K_factor or soil_components. "
                   "For data-backed lookups, use an application-configured "
                   "lookup adapter."
               ),
           }), 400

        result = design_filter_strip_event(
           field_area_ha=payload.get("field_area_ha"),
           field_slope_pct=payload.get("field_slope_pct"),
           field_slope_length_m=payload.get("field_slope_length_m"),
           C_factor=payload.get("C_factor"),
           P_factor=payload.get("P_factor", 1.0),
           R_factor=payload.get("R_factor"),
           K_factor=payload.get("K_factor"),
           soil_components=payload.get("soil_components"),
           latitude=payload.get("latitude"),
           longitude=payload.get("longitude"),
           field_aoi=payload.get("field_aoi"),
           vfs_width_m=payload.get("vfs_width_m"),
           vfs_length_m=payload.get("vfs_length_m"),
           vfs_slope_pct=payload.get("vfs_slope_pct"),
           sediment_delivery_ratio=payload.get("sediment_delivery_ratio", 0.50),
           target_sediment_removal=payload.get("target_sediment_removal", 0.70),
           dissolved_pollutants=payload.get("dissolved_pollutants", False),
           design_storm_mm=payload.get("design_storm_mm"),
           design_storm_recurrence_years=payload.get(
               "design_storm_recurrence_years", 10
           ),
           curve_number=payload.get("curve_number"),
           storm_duration_hr=payload.get("storm_duration_hr", 24.0),
           initial_abstraction_ratio=payload.get(
               "initial_abstraction_ratio", 0.2
           ),
           saturated_hydraulic_conductivity_mm_hr=payload.get(
               "saturated_hydraulic_conductivity_mm_hr"
           ),
           wetting_front_suction_mm=payload.get("wetting_front_suction_mm"),
           initial_moisture_content=payload.get("initial_moisture_content"),
           saturated_moisture_content=payload.get("saturated_moisture_content"),
           moisture_deficit=payload.get("moisture_deficit"),
           manning_n=payload.get("manning_n", 0.24),
           vegetation_type=payload.get(
               "vegetation_type", "Dense perennial grasses/sedges"
           ),
           vegetation_cover_pct=payload.get("vegetation_cover_pct", 90.0),
           sheet_flow=payload.get("sheet_flow", True),
           allowable_shear_stress_pa=payload.get("allowable_shear_stress_pa"),
           max_hydraulic_loading_mm=payload.get("max_hydraulic_loading_mm"),
           pollutant_concentrations=payload.get("pollutant_concentrations"),
           dissolved_infiltration_removal_efficiency=payload.get(
               "dissolved_infiltration_removal_efficiency", 0.50
           ),
           dissolved_vegetation_uptake_efficiency=payload.get(
               "dissolved_vegetation_uptake_efficiency", 0.10
           ),
           min_sediment_width_m=payload.get(
               "min_sediment_width_m", 20 * 0.3048
           ),
           min_dissolved_width_m=payload.get(
               "min_dissolved_width_m", 30 * 0.3048
           ),
           min_vfs_slope_pct=payload.get("min_vfs_slope_pct", 1.0),
           max_vfs_slope_pct=payload.get("max_vfs_slope_pct", 5.0),
           minimum_vegetation_cover_pct=payload.get(
               "minimum_vegetation_cover_pct", 80.0
           ),
           location=payload.get("location"),
        )

        return json.dumps({
           "success": True,
           "message": "Event-based filter strip design calculated successfully",
           "result": result,
        }, default=_json_serializer), 200
    except (TypeError, ValueError) as e:
        return json.dumps({"success": False, "error": str(e)}), 400
    except Exception as e:
        globals.ag_wqplan_logger.error(
           f"filter_strip_event route error: {str(e)}"
        )
        return json.dumps({
           "success": False,
           "error": "Failed to calculate event-based filter strip design",
        }), 500

      
     