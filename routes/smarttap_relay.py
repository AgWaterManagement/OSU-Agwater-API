import logging
import httpx
import re
import globals
# from globals import smarttap_relay_logger as logger
from flask import Blueprint, Response, jsonify, request
from services.smarttap_services import smarttap_add_user, smarttap_authenticate_user_2fa, smarttap_update_last_response
from services.email_service import send_email

# smarttap_relay.py: This module acts as a relay for requests to the SmartTap API.
#   It validates incoming requests against a predefined set of allowed methods and paths,
#   forwards valid requests to the SmartTap upstream server, and returns the response back to the client.
#   Unauthorized requests are logged and responded to with an error message.


bp = Blueprint("smarttap_relay", __name__)
SMARTTAP_UPSTREAM = {
    "pilot1": "http://127.0.0.1:8000",
    "pilot3": "http://127.0.0.1:8001",
}

# Add the exact paths from SmartTap's openapi.json.
ALLOWED_REQUESTS = {
    "pilot1": {
        ("GET", "/api/health"),
        ("GET", "/api/ready"),
        ("POST", "/api/query"),
        ("POST", "/api/followup"),
        # ("POST", "/api/confirmation"),
        ("POST", "/api/confirmation/edit"),
        ("POST", "/api/confirmation/confirm"),
    },
    "pilot3": {
        ("GET", "/api/health"),
        ("GET", "/api/ready"),
        ("GET", "/api/config"),
        ("POST", "/api/jobs"),
        ("GET", "/api/jobs"),
        ("GET", "/api/jobs/latest"),
    }
}

PILOT3_JOB_PATH = re.compile(
    r"^/api/jobs/"
    r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}"
    r"(?:/(?:digest|results|map|manifest))?$"
)
 
 
def is_allowed_request(pilot: str, method: str, path: str) -> bool:
    if pilot not in ALLOWED_REQUESTS:
        return False
 
    if (method, path) in ALLOWED_REQUESTS[pilot]:
        return True
 
    return (
        pilot == "pilot3"
        and method == "GET"
        and PILOT3_JOB_PATH.fullmatch(path) is not None
    )

@bp.route("/smarttap/<pilot>/<path:smarttap_path>", methods=["GET", "POST"])
def relay_smarttap(pilot: str, smarttap_path: str):
    upstream_path = "/" + smarttap_path.lstrip("/")
    request_key = (request.method.upper(), upstream_path)
    globals.smarttap_logger.info(f"smarttap_relay: SmartTap relay request: {request.method} {pilot} {upstream_path}")

    # Check to make sure the request is allowed based on method and path.
    # Uses the is_allowed_request helper function to validate the request against the ALLOWED_REQUESTS dictionary.
    if not is_allowed_request(pilot, request.method.upper(), upstream_path):
        globals.smarttap_logger.warning(f"smarttap_relay: Unauthorized SmartTap request: {request.method} {pilot} {upstream_path}")
        return jsonify({
            "error": "SmartTap endpoint is not allowed",
            "method": request.method,
            "path": upstream_path,
        }), 404

    
    upstream_url = f"{SMARTTAP_UPSTREAM[pilot]}{upstream_path}"
    # globals.smarttap_relay_logger.info(f"smarttap_relay: Relaying request to SmartTap {pilot} upstream URL: {upstream_url}")

    request_headers = {
        "Accept": request.headers.get("Accept", "application/json"),
        "Content-Type": request.headers.get(
            "Content-Type",
            "application/json",
        ),
    }
    # globals.smarttap_relay_logger.info(f"smarttap_relay: Request headers for {pilot} upstream request: {request_headers}")

    try:
        with httpx.Client(
            timeout=httpx.Timeout(300.0, connect=5.0)
        ) as client:
            upstream_response = client.request(
                method=request.method,
                url=upstream_url,
                params=request.args,
                content=request.get_data(),
                headers=request_headers,
            )
    except httpx.RequestError as exc:
        globals.smarttap_logger.exception(f"smarttap_relay: SmartTap upstream request to {pilot} {upstream_path} failed")

        return jsonify({
            "error": "SmartTap backend is unavailable",
            "detail": str(exc),
        }), 502
    
    response_headers = {}

    for header_name in (
        "Content-Type",
        "Content-Disposition",
        "Cache-Control",
        "X-Request-ID",
    ):
        value = upstream_response.headers.get(header_name)

        if value:
            response_headers[header_name] = value

    globals.smarttap_logger.info(f"smarttap_relay: Upstream {pilot} response status: {upstream_response.status_code}")
    # globals.smarttap_logger.info(f"smarttap_relay: Upstream {pilot} response headers: {response_headers}")
    # globals.smarttap_logger.info(f"smarttap_relay: Upstream {pilot} response content: {upstream_response.content.decode('utf-8', errors='replace')}")

    return Response(
        upstream_response.content,
        status=upstream_response.status_code,
        headers=response_headers,
    )


# The following routes are related to user authentication and login
# ("POST", "/auth/users"),
# ("POST", "/auth/users/init"),
# ("POST", "/auth/users/login"),

# The following routes are for handling the SmartTAP Pilot 3 user account login and authentication.
@bp.route("/smarttap/pilot3/auth/users", methods=["POST"])
def pilot_3_auth_users():
    # Implement the logic for handling the SmartTAP Pilot 3 user account creation here.
    return jsonify({
        "message": "Pilot 3 user account creation endpoint"
    }), 200


@bp.route("/smarttap/pilot3/auth/users/init", methods=["POST"])
def pilot_3_auth_users_init():
    # Call the smarttap_add_user function from the smarttap_services module here.
    data = request.get_json()
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")
    preferences = data.get("preferences", [])

    success, result = smarttap_add_user(username, email, password, preferences)

    if success:
        return jsonify(result), 200
    else:
        return jsonify({
            "error": "Failed to add user",
            "detail": result
        }), 400


@bp.route("/smarttap/pilot3/auth/users/login", methods=["POST"])
def pilot_3_auth_users_login():
    # Implement the logic for handling the SmartTAP Pilot 3 user account login here.
    # return jsonify({
    #     "message": "Pilot 3 user account login endpoint"
    # }), 200

    # Call the smarttap_authenticate_user_2fa function from the smarttap_services module here.
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")
    totp_code = data.get("totp_code")

    success, result = smarttap_authenticate_user_2fa(username, password, totp_code)

    if success:
        return jsonify(result), 200
    else:
        return jsonify({
            "error": "Failed to authenticate user",
            "detail": result
        }), 400

@bp.route("/smarttap/pilot3/api/email", methods=["POST"])
def pilot_3_api_email():
    # Implement the logic for handling the SmartTAP Pilot 3 email sending here.
    # return jsonify({
    #     "message": "Pilot 3 email sending endpoint"
    # }), 200
    data = request.get_json()
    email = data.get("email")
    subject = data.get("subject")
    pilot3_digest = data.get("pilot3_digest")

    # Obtain the user's email address based on the username
    body = f"Your pilot3 digest is: {pilot3_digest}"


    # The send_email function expects a dictionary with recipient_emails, subject, body, and attachments.
    params = {
        "recipient_emails": [email],
        "subject": subject,
        "body": body,
        "attachments": []
    }

    result = send_email(params)


    # if success:
    #     return jsonify({
    #         "message": "Email sent successfully"
    #     }), 200
    # else:
    #     return jsonify({
    #         "error": "Failed to send email",
    #         "detail": result
    #     }), 400

    if result == "Email sent successfully!":
        return jsonify({
            "message": "Email sent successfully"
        }), 200
    else:
        return jsonify({
            "error": "Failed to send email",
            "detail": result
        }), 400
