import psycopg2
import hashlib
import base64
import secrets
import time
import hmac

import globals
import config

# from email_service import send_email


def smarttap_get_db_connection():
    """
    Get a connection to the PostgreSQL database used by SmartTAP Pilot 3. 
    """
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': 'agwater',
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }
    try:
        return psycopg2.connect(**db_config)
    except psycopg2.Error as e:
        globals.smarttap_logger.error(f"smarttap_get_db_connection: {str(e)}")
        return None



def smarttap_init_users_table():
    """
    If the users table does not exist, create it. For the purposes of SmartTAP Pilot 3,
    this table is essentially a modified version of the users table created for the AgWaterQuality Plan
    with columns included for SmartTAP Pilot 3, specifically for tracking user research preferences and
    the most recent response provided to the user.
    """
    try:
        conn = smarttap_get_db_connection()
        if conn is None:
            return False, "Failed to get database connection"

        with conn:
            with conn.cursor() as cursor:
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS users
                    (
                        id SERIAL NOT NULL,
                        username TEXT NOT NULL,
                        email TEXT NOT NULL,
                        password_hash TEXT NOT NULL,
                        password_salt TEXT NOT NULL,
                        totp_secret TEXT NOT NULL,
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        last_login_at TIMESTAMPTZ,
                        validated BOOLEAN NOT NULL DEFAULT FALSE,
                        preferences TEXT[],
                        last_response TEXT,
                        CONSTRAINT users_pk PRIMARY KEY (id),
                        CONSTRAINT users_username_key UNIQUE (username)
                    )
                """)
        
        conn.commit()
        conn.close()

        globals.smarttap_logger.info("smarttap_init_users_table: Users table initialized successfully")
        return True, "Users table initialized successfully"
    except psycopg2.Error as e:
        globals.smarttap_logger.error(f"smarttap_init_users_table: {str(e)}")
        return False, str(e)

# A helper function to hash passwords using PBKDF2-HMAC-SHA256
def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100000,
    ).hex()

# A helper function to generate a new TOTP secret for two-factor authentication
def _new_totp_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("utf-8").rstrip("=")

# A helper function to generate the current TOTP code based on a secret
def _totp_code(secret, for_time=None, period=30, digits=6):
    if for_time is None:
        for_time = int(time.time())

    # base32 decode requires padding to a multiple of 8 chars.
    padded_secret = secret + "=" * ((8 - len(secret) % 8) % 8)
    key = base64.b32decode(padded_secret, casefold=True)
    counter = int(for_time // period)
    message = counter.to_bytes(8, byteorder="big")
    digest = hmac.new(key, message, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    binary = int.from_bytes(digest[offset:offset + 4], byteorder="big") & 0x7FFFFFFF
    code = binary % (10 ** digits)
    return f"{code:0{digits}d}"

# A helper function to verify a TOTP code against a secret
def _verify_totp(secret, otp_code, window=1):
    if otp_code is None:
        return False
    otp = str(otp_code).strip()
    if not otp.isdigit() or len(otp) != 6:
        return False

    now = int(time.time())
    for step in range(-window, window + 1):
        if hmac.compare_digest(_totp_code(secret, now + (step * 30)), otp):
            return True
    return False


def smarttap_validate_user(username: str):
    """
    Sends the user a validation email to confirm their account.

    Args:
        username (str): The username of the user to validate.

    Returns:
        tuple: A tuple containing a boolean indicating success, and a message.
    """
    # if not username:
    #     return False, "Username is required"

    # # Retrieve the email associated with the username from the database
    # conn = smarttap_get_db_connection()
    # cursor = conn.cursor()
    # cursor.execute("SELECT email FROM users WHERE username = ?", (username,))
    # row = cursor.fetchone()
    # if row is None:
    #     return False, "User not found"
    # email = row[0]


    # try:
    #     send_email(
    #         to=email,
    #         subject="Validate your SmartTap account",
    #         body=f"Hello {username},\n\nPlease validate your SmartTap account by clicking the link below:\n\nhttp://example.com/validate?username={username}&email={email}\n\nThank you!"
    #     )
    #     return True, "Validation email sent successfully"
    # except Exception as e:
    #     globals.smarttap_logger.error(f"smarttap_validate_user: Failed to send validation email: {str(e)}")
    #     return False, "Failed to send validation email"
    return False, "Validation email functionality is currently disabled"



def smarttap_add_user(username: str, email: str, password: str, preferences: list[str]=None):
    """
    Adds a new user to the smarttap database.

    Args:
        username (str): The username of the new user.
        email (str): The email of the new user.
        password (str): The plaintext password of the new user.
        preferences (list[str], optional): A list of user preferences. Defaults to None.

    Returns:
        tuple: A tuple containing a boolean indicating success, and a message.
    """

    # Check for the required username and password arguments
    if not username:
        return False, "Username is required"
    if not email:
        return False, "Email is required"
    if not password:
        return False, "Password is required"

    # Initialize the users table if it doesn't exist
    # ok, msg = smarttap_init_users_table()
    # if not ok:
    #     return False, msg

    # Input validation for username, email, and password formats
    if len(username) < 3:
        return False, "Username must be at least 3 characters long"
    
    if not isinstance(email, str) or "@" not in email or "." not in email:
        return False, "Invalid email address"

    if len(password) < 8:
        return False, "Password must be at least 8 characters long"

    if preferences is None:
        preferences = []
    elif not isinstance(preferences, list):
        return False, "Preferences must be a list"

    # Connect to the database and add the new user
    conn = None
    try:
        conn = smarttap_get_db_connection()
        if conn is None:
            globals.smarttap_logger.error("smarttap_add_user: Failed to connect to the database")
            return False, "Failed to connect to the database"

        # Generate password salt, hash, and TOTP secret for the new user
        password_salt = secrets.token_hex(16)
        password_hash = _hash_password(password, password_salt)
        totp_secret = _new_totp_secret()

        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                # Check to see if the user already exists
                cursor.execute("SELECT id FROM users WHERE username = %s OR email = %s", (username, email))
                existing_user = cursor.fetchone()
                if existing_user:
                    globals.smarttap_logger.error("smarttap_add_user: User with this username or email already exists")
                    return False, "User with this username or email already exists"

                # Insert the new user into the database
                cursor.execute(
                    """
                    INSERT INTO users (username, email, password_hash, password_salt, totp_secret, preferences)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id, username, email, preferences, created_at
                    """,
                    (username, email, password_hash, password_salt, totp_secret, preferences)
                )
                created_user = cursor.fetchone()

        # Generate the otpauth URI for the new user's TOTP setup.
        # Currently we are reusing the TOTP URI for the AgWaterQuality Planner application.
        # otpauth_uri = f"otpauth://totp/Ag%20Wq%20Planner:{username}?secret={totp_secret}&issuer=Ag%20Wq%20Planner"

        globals.smarttap_logger.info(f"smarttap_add_user: User {username} added successfully")
        return True, {
            "user": dict(created_user),
            "totp_secret": totp_secret,
            # "otpauth_uri": otpauth_uri,
            "message": "User added successfully. Configure your TOTP authenticator app with the provided TOTP secret."
        }
    except Exception as e:
        globals.smarttap_logger.error(f"smarttap_add_user: Exception occurred - {e}")
        if conn:
            conn.rollback()
        
        return False, "An error occurred while adding the user"
    
    finally:
        if conn:
            conn.close()


def smarttap_authenticate_user_2fa(username, password, totp_code):
    """Authenticate a user using username, password, and TOTP code."""
    if not username or not password or not totp_code:
        globals.smarttap_logger.error("smarttap_authenticate_user_2fa: Missing username, password, or TOTP code")
        return False, "Missing username, password, or TOTP code"

    conn = None
    try:
        conn = smarttap_get_db_connection()
        if conn is None:
            globals.smarttap_logger.error("smarttap_authenticate_user_2fa: Failed to connect to the database")
            return False, "Failed to connect to the database"

        with conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                # Fetch the user by username
                cursor.execute(
                    """
                    SELECT id, username, email, preferences, password_hash, password_salt, totp_secret, is_active, validated
                    FROM users
                    WHERE username = %s
                    """, (username,))

                user = cursor.fetchone()

                if not user:
                    globals.smarttap_logger.error("smarttap_authenticate_user_2fa: User not found")
                    return False, "User not found"

                # Check if the user account is active before proceeding with authentication.
                if not user["is_active"]:
                    globals.smarttap_logger.error("smarttap_authenticate_user_2fa: User account is inactive")
                    return False, "User account is inactive"

                # Check if the user account has been validated (i.e., the email has been confirmed) before proceeding with authentication.
                # if not user["validated"]:
                #     globals.smarttap_logger.error("smarttap_authenticate_user_2fa: User account is not validated")
                #     return False, "User account is not validated"

                # Verify the password
                candidate_hash = _hash_password(password, user["password_salt"])
                if not hmac.compare_digest(candidate_hash, user["password_hash"]):
                    globals.smarttap_logger.error("smarttap_authenticate_user_2fa: Incorrect password")
                    return False, "Incorrect password"
                
                # Verify the TOTP code
                if not _verify_totp(user["totp_secret"], totp_code):
                    globals.smarttap_logger.error("smarttap_authenticate_user_2fa: Invalid TOTP code")
                    return False, "Invalid TOTP code"

                globals.smarttap_logger.info(f"smarttap_authenticate_user_2fa: User {username} authenticated successfully")

                cursor.execute(
                    """
                    UPDATE users
                    SET last_login_at = NOW(), updated_at = NOW()
                    WHERE id = %s
                    """, (user["id"],))
                
                return True, {
                    "authenticated": True,
                    "user": {
                        "username": user["username"],
                        "email": user["email"],
                        "preferences": user["preferences"]
                    }
                    }
    except Exception as e:
        globals.smarttap_logger.error(f"smarttap_authenticate_user_2fa: Exception occurred - {e}")
        if conn:
            conn.rollback()
        return False, "An error occurred during authentication"
    finally:
        if conn:
            conn.close()


def smarttap_update_last_response(username: str, last_response: str):
    conn = None
    try:
        conn = globals.get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE users
            SET last_response = %s, updated_at = NOW()
            WHERE username = %s
            """, (last_response, username,))
        conn.commit()
        globals.smarttap_logger.info(f"smarttap_update_last_response: Updated last response for user {username}")
        return True, "Last response updated successfully"
    except Exception as e:
        globals.smarttap_logger.error(f"smarttap_update_last_response: Exception occurred - {e}")
        if conn:
            conn.rollback()
        return False, "An error occurred while updating last response"
    finally:
        if conn:
            conn.close()