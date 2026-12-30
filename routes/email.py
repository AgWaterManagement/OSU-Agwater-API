from flask import Blueprint, request
#from apiflask import APIBlueprint
import globals
import json
from services.email_service import send_email

#bp = APIBlueprint('email', __name__)
bp = Blueprint('email', __name__)

@bp.route("/SendMail", methods=["POST"])
def send_email_route():
    """
    Handles sending an email whenever a user submits a request for assistance through the AgTap 'Request Assistance' form.

    Expects the following query parameters:
    - recipient_emails: Comma-separated list of recipient email addresses.
    - subject: Subject of the email.
    - body: Body of the email.
    - attachments: Comma-separated list of file paths to attach to the email.
    """
    # curl -X GET "http://localhost:5000/SendMail?recipient_emails=test@example.com&subject=Hello&body=This%20is%20a%20test&attachments=/path/to/file1,/path/to/file2"
    # params = {
    #     'recipient_emails': request.args.get('recipient_emails', ''),
    #     'subject': request.args.get('subject', 'No Subject'),
    #     'body': request.args.get('body', 'No Body'),
    #     'attachments': request.args.get('attachments', '').split(',')
    # }
    # Retrieve parameters from JSON body to pass to the send_email service function.
    globals.email_logger.info("send_email_route: Received email send request")
    globals.email_logger.info(f"send_email_route: Request JSON: {request.get_json()}")
    params = {
        'recipient_emails': request.get_json().get('recipient_emails', []),
        #'recipient_emails': ['higgisea@oregonstate.edu', 'john.bolte@oregonstate.edu', 'ag-water@oregonstate.edu'],
        'subject': request.get_json().get('subject', 'No Subject'),
        'body': request.get_json().get('body', 'No Body'),
        'attachments': request.get_json().get('attachments', [])
    }
    globals.email_logger.info(f"send_email_route: Email parameters: {params}")
    globals.email_logger.info("send_email_route: Calling send_email service")
    return send_email(params)



@bp.route("/contact", methods=["POST"])
def contact_route():
    """
    Handles sending a contact request is submitted
    
    Expects the following query parameters:
    - recipient_emails: Comma-separated list of recipient email addresses.
    - subject: Subject of the email.
    - body: Body of the email.
    - attachments: Comma-separated list of file paths to attach to the email.
    """
    # Retrieve parameters from JSON body to pass to the send_email service function.
    globals.email_logger.info(f"contact_route: Request JSON: {request.get_json()}")
    params = {
        #'recipient_emails': request.get_json().get('recipient_emails', []),
        'recipient_emails': ['ag-water@oregonstate.edu', 'higgisea@oregonstate.edu', 'john.bolte@oregonstate.edu'],
        'subject': request.get_json().get('topic', 'No Subject'),
        'body': json.dumps(request.get_json()),
    }
    globals.email_logger.info(f"contact_route: Email parameters: {params}")
    return send_email(params)
