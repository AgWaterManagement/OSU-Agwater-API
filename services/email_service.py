import os
import smtplib
from email.message import EmailMessage
from flask import current_app
import globals

def send_email(params):
    """
    Sends an email using the SMTP server configured in the application.

    Args:
        params (dict): A dictionary containing:
            - recipient_emails (list): List of recipient email addresses.
            - subject (str): Subject of the email.
            - body (str): Body of the email.
            - attachments (list): List of file paths to attach to the email.

    Returns:
        str: Success or failure message.
    """
    globals.email_logger.info(f" - send_email: Sending email with params: {params}")
    recipient_emails = params.get('recipient_emails', [])
    subject = params.get('subject', 'No Subject')
    body = params.get('body', 'No Body')
    attachment_paths = params.get('attachments', [])

    # Get SMTP configuration from Flask app config
    globals.email_logger.info(" - send_email: Retrieving SMTP configuration")
    smtp_server = current_app.config.get('SMTP_SERVER', 'mail.engr.oregonstate.edu')
    smtp_port = current_app.config.get('SMTP_PORT', 25)
    sender_email = current_app.config.get('SMTP_USERNAME', 'ag-water') + '@oregonstate.edu'
    #sender_password = current_app.config.get('SMTP_PASSWORD', 'E#1n$JHZ*OaQdF1W')

    #globals.email_logger.info(f" - send_email: SMTP Server: {smtp_server}, Port: {smtp_port}, Sender: {sender_email}, Password: {sender_password}")
    # if not sender_email or not sender_password:
    #     globals.email_logger.error(" - send_email: SMTP credentials are not configured.")
    #     return "SMTP credentials are not configured."

    # Create the email message
    msg = EmailMessage()
    msg['From'] = sender_email
    msg['To'] = ', '.join(recipient_emails)
    msg['Subject'] = subject
    msg.set_content(body)

    globals.email_logger.info(f" - send_email: Email prepared for {recipient_emails} with subject '{subject}'")

    # Attach files
    for path in attachment_paths:
        if os.path.isfile(path):
            with open(path, 'rb') as file:
                file_data = file.read()
                file_name = os.path.basename(path)
                msg.add_attachment(file_data, maintype='application', subtype='octet-stream', filename=file_name)

    # Send the email
    try:
        globals.email_logger.info(" - send_email: Attempting to send email")
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            # The server does not require login. Should be changed later for security purposes.
            #server.starttls()  # Upgrade the connection to secure
            #server.login(sender_email, sender_password)
            server.send_message(msg, from_addr=sender_email, to_addrs=recipient_emails)
        globals.email_logger.info(" - send_email: Email sent successfully")
        return "Email sent successfully!"
    except Exception as e:
        globals.email_logger.error(f" - send_email: Failed to send email: {str(e)}")
        return f"Failed to send email: {str(e)}"
