# from ast import If
import os
import shutil
# from flask import Blueprint, current_app, request
import json
# import sys
# from datetime import datetime, timedelta
import base64
import hashlib
import hmac
# import pandas as pd
import secrets
import time
import globals
# from typing import Tuple, Dict, Any
import config


import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor

'''
-- Table: public.commodity_types

-- DROP TABLE IF EXISTS public.commodity_types;

CREATE TABLE IF NOT EXISTS public.commodity_types
(
    id integer NOT NULL,
    label text COLLATE pg_catalog."default" NOT NULL,
    value text COLLATE pg_catalog."default" NOT NULL,
    CONSTRAINT commodity_types_pkey PRIMARY KEY (id)
)

TABLESPACE pg_default;

ALTER TABLE IF EXISTS public.commodity_types
    OWNER to agwater;
    '''


def awp_get_db_connection():
    """
    Get a connection to the PostgreSQL database used by AgWater services.
    """
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': 'ag_wqplan',
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }
    try:
        return psycopg2.connect(**db_config)
    except psycopg2.Error as e:
        #globals.ag_wqplan_logger.error(f"awp_get_db_connection: {str(e)}")
        return None


def _normalize_records(records):
    if records is None:
        return []
    if isinstance(records, dict):
        if "records" in records and isinstance(records["records"], list):
            return records["records"]
        return [records]
    if isinstance(records, list):
        return records
    return []


def _normalize_ids(records):
    if records is None:
        return []

    if isinstance(records, dict):
        if "ids" in records and isinstance(records["ids"], list):
            return [item for item in records["ids"] if item is not None]
        if "id" in records and records["id"] is not None:
            return [records["id"]]
        return []

    if isinstance(records, list):
        normalized_ids = []
        for item in records:
            if isinstance(item, dict) and item.get("id") is not None:
                normalized_ids.append(item["id"])
            elif item is not None:
                normalized_ids.append(item)
        return normalized_ids

    return [records]


def _upsert_records(table_name, records, conflict_columns=("id",)):
    records = _normalize_records(records)
    if not records:
        return False, "No records provided", 0, []

    conn = None
    record_ids = []
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return False, "Database connection failed", 0, []

        with conn:
            with conn.cursor() as cursor:
                for record in records:
                    if not isinstance(record, dict):
                        return False, "Each record must be a JSON object", 0, []

                    columns = list(record.keys())
                    if not columns:
                        return False, "Each record must contain at least one field", 0, []
                    
                    # verify the records contain no data that is not clean and 
                    # safe for insertion into the database
                    for column in columns:
                        # verify the column is a valid identifier (no spaces, special characters, etc.)
                        if not isinstance(column, str) or not column.isidentifier():
                            return False, f"Invalid column name: {column}", 0, []
                        value = record[column]
                        # verify the value is a valid type (str, int, float, bool, or None)
                        if value is not None and not isinstance(value, (str, int, float, bool, list, tuple)):
                            return False, f"Invalid value for column {column}: {value}", 0, []
                        # verify the value is a valid UTF-8 string if it is a string
                        #if isinstance(value, str):
                        #    try:
                        #        value.encode("utf-8")
                        #    except UnicodeEncodeError:
                        #        return False, f"Invalid UTF-8 value for column {column}: {value}", 0

                    update_columns = [column for column in columns if column not in conflict_columns]
                    conflict_values = [record[column] for column in conflict_columns if column in record]

                    if update_columns and len(conflict_values) == len(conflict_columns):
                        where_clause = sql.SQL(" AND ").join(
                            sql.SQL("{column} = %s").format(column=sql.Identifier(column))
                            for column in conflict_columns
                        )

                        cursor.execute(
                            sql.SQL("SELECT id FROM {table} WHERE {where_clause} LIMIT 1").format(
                                table=sql.Identifier(table_name),
                                where_clause=where_clause,
                            ),
                            conflict_values,
                        )

                        existing_record = cursor.fetchone()
                        if existing_record is not None:
                            globals.ag_wqplan_logger.info(f"Updating existing record in {table_name} with conflict values: {conflict_values}")
                            update_stmt = sql.SQL("UPDATE {table} SET {assignments} WHERE {where_clause}").format(
                                table=sql.Identifier(table_name),
                                assignments=sql.SQL(", ").join(
                                    sql.SQL("{column} = %s").format(column=sql.Identifier(column))
                                    for column in update_columns
                                ),
                                where_clause=where_clause,
                            )
                            update_values = [record[column] for column in update_columns] + conflict_values
                            cursor.execute(update_stmt, update_values)
                            record_ids.append(existing_record[0])
                            continue
                        
                    #globals.ag_wqplan_logger.info(f"Inserting new record into {table_name} with conflict values: {conflict_values}")
                    values = [record[column] for column in columns]
                    insert_stmt = sql.SQL("INSERT INTO {table} ({fields}) VALUES ({placeholders})").format(
                        table=sql.Identifier(table_name),
                        fields=sql.SQL(", ").join(sql.Identifier(column) for column in columns),
                        placeholders=sql.SQL(", ").join(sql.Placeholder() for _ in columns),
                    )

                    if conflict_columns == ("id",):
                        insert_stmt = sql.SQL("INSERT INTO {table} ({fields}) VALUES ({placeholders}) ON CONFLICT ({conflict}) DO UPDATE SET {updates}").format(
                            table=sql.Identifier(table_name),
                            fields=sql.SQL(", ").join(sql.Identifier(column) for column in columns),
                            placeholders=sql.SQL(", ").join(sql.Placeholder() for _ in columns),
                            conflict=sql.SQL(", ").join(sql.Identifier(column) for column in conflict_columns),
                            updates=sql.SQL(", ").join(
                                sql.SQL("{column} = EXCLUDED.{column}").format(column=sql.Identifier(column))
                                for column in columns
                                if column not in conflict_columns
                            ) or sql.SQL("id = EXCLUDED.id")
                        )

                    cursor.execute(insert_stmt + sql.SQL(" RETURNING id"), values)
                    record_ids.append(cursor.fetchone()[0])

        return True, {"upserted": len(records)}, len(records), record_ids
    except Exception as e:
        if conn:
            conn.rollback()
        #globals.ag_wqplan_logger.error(f"_upsert_records({table_name}): {str(e)}")
        return False, str(e), 0, []
    finally:
        if conn:
            conn.close()


def _delete_records(table_name, records):
    ids = _normalize_ids(records)
    if not ids:
        return False, "No ids provided", 0

    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return False, "Database connection failed", 0

        with conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    sql.SQL("DELETE FROM {table} WHERE id = ANY(%s)").format(
                        table=sql.Identifier(table_name)
                    ),
                    (ids,)
                )
                deleted_count = cursor.rowcount

        return True, {"deleted": deleted_count}, deleted_count
    except Exception as e:
        if conn:
            conn.rollback()
        #globals.ag_wqplan_logger.error(f"_delete_records({table_name}): {str(e)}")
        return False, str(e), 0
    finally:
        if conn:
            conn.close()


### COMMODITIES

def awp_get_commodities():
    """
    Return commodity types as a list of dictionaries in {value: label} format.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id, commodity
            FROM commodity_types
            ORDER BY id ASC
        """)
        rows = cursor.fetchall()

        return [row['commodity'] for row in rows]
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_commodities: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def awp_upsert_commodities(records):
    """Upsert commodity_types records."""
    return _upsert_records("commodity_types", records)


def awp_delete_commodities(records):
    """Delete commodity_types records by id."""
    return _delete_records("commodity_types", records)


#### SITES

def awp_get_sites(owner_id):
    """
    Retrieve sites from the sites table and return them as a list.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT *
            FROM sites
            WHERE owner_id = %s
            ORDER BY id ASC
        """, (owner_id,))

    
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_sites: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def awp_upsert_sites(records):
    """Upsert sites records."""
    return _upsert_records("sites", records)


def awp_delete_sites(records):
    """Delete sites records by id."""
    return _delete_records("sites", records)


#### SITE IMAGES
def awp_get_site_images(site_id):
    """
    Retrieve site images from the site_images table and return them as a list.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT id,site_id,description,file_name,tags
            FROM site_images
            WHERE site_id = %s
            ORDER BY id ASC
        """, (site_id,))
        rows = cursor.fetchall()
        for row in rows:
            row['url'] = f'https://agwater.org:5556/image?path=ag_wqplan/site_photos&file={row['file_name']}'
            row['file_name'] = row['file_name'].split('_')[2]
        d =  [dict(row) for row in rows] 
        return d
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_site_images: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()

def awp_upsert_site_images(records):
    """Upsert site images records."""
    return _upsert_records("site_images", records)


def awp_delete_site_image(imageID, file_name):
    # move file to deleted folder
    path = f"D:/Websites/AgWaterAPI/ag_wqplan/site_photos/{file_name}"
    shutil.move(path, f"D:/Websites/AgWaterAPI/ag_wqplan/site_photos/Deleted/{file_name}")

    # delete record from database    
    records = {"id": imageID}
    return _delete_records("site_images", records)



#### PRACTICE IMAGES
def awp_get_images(keywords):
    """
    Retrieve practice images whose keyword array overlaps the requested keywords.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        if keywords != None and len(keywords) > 0:
            globals.ag_wqplan_logger.info(f"awp_get_images: Searching for images with keywords: {keywords}")
        
            #if isinstance(keywords, str):
            #    keyword_list = [
            #        keyword.strip().lower()
            #        for keyword in keywords.replace(',', ' ').split()
            #        if keyword.strip()
            #    ]
            #else:
            #    keyword_list = [str(keyword).strip().lower() for keyword in keywords if str(keyword).strip()] 
            keyword_list = [str(keywords).strip().lower()] 

            if not keyword_list:
                return []
        
            globals.ag_wqplan_logger.info(f"awp_get_images: Executing query with keywords: {keyword_list if keywords else 'None'}") 
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("""SELECT id, filename, title, keywords, description, source, areas
                            FROM public.images
                            WHERE EXISTS (
                                SELECT 1
                                FROM unnest(keywords) AS keyword
                                WHERE LOWER(keyword) = ANY(%s::text[])
                            )
                            ORDER BY id ASC
                        """, (keyword_list,))
        else:
            globals.ag_wqplan_logger.info(f"awp_get_images: Executing query:") 
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("""SELECT id, filename, title, keywords, description, source, areas
                            FROM public.images
                            ORDER BY id ASC""")
        
        rows = cursor.fetchall()
        for row in rows:
            row['url'] = (
                'https://agwater.org:5556/image'
                '?path=ag_wqplan/images/'
                f"&file={row['filename']}"
            )
        globals.ag_wqplan_logger.info(f"awp_get_images: Retrieved {len(rows)} images")
        return [dict(row) for row in rows]
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_images: {str(e)}")
        globals.ag_wqplan_logger.error(f"awp_get_images: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()

def awp_upsert_images(records, conflict_columns=("filename",)):
    """Upsert practice image records, matching by filename unless overridden."""
    return _upsert_records("images", records, conflict_columns=conflict_columns)


# obsolete

def awp_init_image_table():
    """Add each practice image file to the public.images table."""
    image_directory = r"D:/Websites/AgWaterAPI/ag_wqplan/images"
    image_extensions = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp"}

    if not os.path.isdir(image_directory):
        return False, f"Image directory not found: {image_directory}", 0, []

    conn = awp_get_db_connection()
    if conn is None:
        return False, "Database connection failed", 0, []

    try:
        with conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT id, filename FROM public.images")
                existing_rows = cursor.fetchall()
    except psycopg2.Error as e:
        globals.ag_wqplan_logger.error(f"InitImageTable: {str(e)}")
        return False, str(e), 0, []
    finally:
        conn.close()
        globals.ag_wqplan_logger.info(f"InitImageTable: Closed database connection")

    existing_filenames = {row[1] for row in existing_rows}
    existing_ids = [row[0] for row in existing_rows]
    next_id = max(existing_ids, default=0) + 1

    inserted = 0
    inserted_ids = []
    for filename in sorted(os.listdir(image_directory)):
        globals.ag_wqplan_logger.info(f"InitImageTable: Processing file {filename}")
        file_path = os.path.join(image_directory, filename)
        if not os.path.isfile(file_path):
            continue
        if os.path.splitext(filename)[1].lower() not in image_extensions:
            continue
        if filename in existing_filenames:
            continue

        ok, result, count, record_ids = awp_upsert_images({
            "filename": filename,
            "keywords": [],
        })
        if not ok:
            globals.ag_wqplan_logger.error(f"InitImageTable: {result}")
            continue

        inserted += count
        inserted_ids.extend(record_ids)
        existing_filenames.add(filename)
        next_id += 1

    return True, "Image table initialized", inserted, inserted_ids


def awp_delete_image(imageID, file_name):
    # move file to deleted folder
    path = f"D:/Websites/AgWaterAPI/ag_wqplan/images/{file_name}"
    shutil.move(path, f"D:/Websites/AgWaterAPI/ag_wqplan/images/deleted/{file_name}")

    # delete record from database    
    records = {"id": imageID}
    return _delete_records("images", records)





#### CATEGORIES

def awp_get_categories():
    """
    Retrieve categories from the categories table and return them as a list.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT *
            FROM categories
            ORDER BY id ASC
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        globals.ag_wqplan_logger.error(f"awp_get_categories: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def awp_upsert_categories(records):
    """Upsert categories records."""
    return _upsert_records("categories", records)


def awp_delete_categories(records):
    """Delete categories records by id."""
    return _delete_records("categories", records)


def awp_get_practices():
    """
    Retrieve practices from the practices table and return them as a list of dictionaries.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT *
            FROM practices
            ORDER BY id ASC
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_practices: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def awp_upsert_practices(records):
    """Upsert practices records."""
    normalized = _normalize_records(records)
    transformed = []
    for record in normalized:
        if not isinstance(record, dict):
            return False, "Each record must be a JSON object", 0

        transformed.append({
            "id": record.get("id"),
            "title": record.get("title"),
            "short_title": record.get("short_title"),
            "category": record.get("category"),
            "helps": json.dumps(record.get("helps") or []),
            "ecosystem_benefits": record.get("ecosystem_benefits", record.get("ecosystemBenefits")),
            "costs": record.get("costs"),
            "benefits": record.get("benefits"),
            "links": json.dumps(record.get("links") or []),
            "tags": json.dumps(record.get("tags") or []),
            "tmdls": json.dumps(record.get("tmdls") or []),
            "compliance_notes": record.get("compliance_notes"),
            "concerns_addressed": record.get("concerns_addressed"),
            "implementation_options": record.get("implementation_options"),
        })

    return _upsert_records("practices", transformed)


def awp_delete_practices(records):
    """Delete practices records by id."""
    return _delete_records("practices", records)


def awp_get_concern_questions():
    """
    Retrieve concern questions from the concern_questions table and return them as a list of dictionaries.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT *
            FROM concern_questions
            ORDER BY id ASC
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_concern_questions: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def awp_upsert_concern_questions(records):
    """Upsert concern_questions records."""
    return _upsert_records("concern_questions", records)


def awp_delete_concern_questions(records):
    """Delete concern_questions records by id."""
    return _delete_records("concern_questions", records)
    
    

def awp_get_goals():
    """
    Retrieve goals from the goals table and return them as a list.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT *
            FROM goals
            ORDER BY id ASC
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_goals: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def awp_upsert_goals(records):
    """Upsert goals records."""
    return _upsert_records("goals", records)


def awp_delete_goals(records):
    """Delete goals records by id."""
    return _delete_records("goals", records)




def awp_get_concerns():
    """
    Retrieve concerns from the concerns table and return them as a list.
    """
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("""
            SELECT *
            FROM concerns
            ORDER BY id ASC
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_concerns: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def awp_upsert_concerns(records):
    """Upsert concerns records."""
    return _upsert_records("concerns", records)


def awp_delete_concerns(records):
    """Delete concerns records by id."""
    return _delete_records("concerns", records)


def awp_get_reports(user_id=None):
    """
    Retrieve reports from the reports table and return them as a list.
    """
    if user_id is None:
        return []
    
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return []

        query = "SELECT * FROM reports WHERE created_by = %s OR shared_with = %s ORDER BY id ASC"
            
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute(query, (user_id, user_id) if user_id is not None else ())
        rows = cursor.fetchall()
        return [dict(row) for row in rows]
    except Exception as e:
        #globals.ag_wqplan_logger.error(f"awp_get_reports: {str(e)}")
        return []
    finally:
        if conn:
            conn.close()


def awp_upsert_reports(records):
    """Upsert reports records."""
    return _upsert_records("reports", records)


def awp_delete_reports(records):
    """Delete reports records by id."""
    return _delete_records("reports", records)


def awp_init_users_table():
    """Create users table if it does not already exist."""
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return False, "Database connection failed"

        with conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        id SERIAL PRIMARY KEY,
                        username TEXT NOT NULL UNIQUE,
                        email TEXT,
                        phone TEXT,
                        password_hash TEXT NOT NULL,
                        password_salt TEXT NOT NULL,
                        role TEXT NOT NULL DEFAULT 'user',
                        totp_secret TEXT NOT NULL,
                        is_active BOOLEAN NOT NULL DEFAULT TRUE,
                        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                        last_login_at TIMESTAMPTZ
                    );
                    """
                )

        return True, "Users table initialized"
    except Exception as e:
        if conn:
            conn.rollback()
        #globals.ag_wqplan_logger.error(f"awp_init_users_table: {str(e)}")
        return False, str(e)
    finally:
        if conn:
            conn.close()


def awp_get_user_list(secret_key=None):
    if secret_key != config.Config.AGWQPLAN_API_ADMIN_KEY:
        globals.ag_wqplan_logger.warning(f"Unauthorized access attempt to awp_get_user_list: {secret_key}, expected: {config.Config.AGWQPLAN_API_ADMIN_KEY}")
        return False, "Unauthorized access"
    
    """Retrieve user records for listing, excluding password and TOTP secrets."""
    conn = None
    try:
        ok, _ = awp_init_users_table()
        if not ok:
            return False, []

        conn = awp_get_db_connection()
        if conn is None:
            return False, []

        with conn.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                SELECT id, username, email, phone, role, is_active,
                       created_at, updated_at, last_login_at
                FROM users
                ORDER BY id ASC
                """
            )
            rows = cursor.fetchall()
            return True, [dict(row) for row in rows]
    except Exception as e:
        globals.ag_wqplan_logger.error(f"awp_get_user_list: {str(e)}")
        return False,[]
    finally:
        if conn:
            conn.close()


def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100000,
    ).hex()


def _new_totp_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode("utf-8").rstrip("=")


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


def awp_add_user(username, password, role, email=None):
    """Add a user and initialize a TOTP secret for 2FA."""
    if not username or not password:
        return False, "username and password are required"

    ok, msg = awp_init_users_table()
    if not ok:
        return False, msg
    
    # add inout validation for role
    if role not in ("Landowner", "ODA Water Quality Specialist", "Resource Conservationist"):
        return False, f"Invalid role ({role}) specified"
    
    if email is not None and (not isinstance(email, str) or "@" not in email):
        return False, "Invalid email address"
    
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    
    if len(username) < 3:
        return False, "Username must be at least 3 characters long"
    
    if role == "ODA Water Quality Specialist" and (email is None or not email.endswith("@oda.oregon.gov")):
        return False, "ODA Water Quality Specialists must have an @oda.oregon.gov email address"
    
    #if role == "Resource Conservationist" and (email is None or not email.endswith("@oda.oregon.gov")):
    #    return False, "Resource Conservationists must have an @oda.oregon.gov email address"
     
    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return False, "Database connection failed"

        password_salt = secrets.token_hex(16)
        password_hash = _hash_password(password, password_salt)
        totp_secret = _new_totp_secret()

        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
                existing = cursor.fetchone()
                if existing:
                    return False, "Username already exists"

                cursor.execute(
                    """
                    INSERT INTO users (username, email, role, password_hash, password_salt, totp_secret)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id, username, role, email, created_at
                    """,
                    (username, email, role, password_hash, password_salt, totp_secret),
                )
                created_user = cursor.fetchone()

        otpauth_uri = f"otpauth://totp/Ag%20Wq%20Planner:{username}?secret={totp_secret}&issuer=Ag%20Wq%20Planner"
        return True, {
            "user": dict(created_user),
            "totp_secret": totp_secret,
            "otpauth_uri": otpauth_uri,
            "message": "User created. Configure authenticator app with provided secret."
        }
    except Exception as e:
        if conn:
            conn.rollback()
        #globals.ag_wqplan_logger.error(f"awp_add_user: {str(e)}")
        return False, str(e)
    finally:
        if conn:
            conn.close()


def awp_remove_user(user_id=None, username=None):
    """Remove a user by id or username."""
    if user_id is None and not username:
        return False, "user_id or username is required", 0

    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return False, "Database connection failed", 0

        with conn:
            with conn.cursor() as cursor:
                if user_id is not None:
                    cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
                else:
                    cursor.execute("DELETE FROM users WHERE username = %s", (username,))
                deleted = cursor.rowcount

        if deleted == 0:
            return False, "User not found", 0
        return True, {"deleted": deleted}, deleted
    except Exception as e:
        if conn:
            conn.rollback()
        #globals.ag_wqplan_logger.error(f"awp_remove_user: {str(e)}")
        return False, str(e), 0
    finally:
        if conn:
            conn.close()


def awp_authenticate_user_2fa(username, password, otp_code):
    """Authenticate user using password + TOTP code."""
    if not username or not password or otp_code is None:
        return False, "username, password, and otp_code are required"

    #ok, msg = awp_init_users_table()
    #if not ok:
    #    return False, msg

    conn = None
    try:
        conn = awp_get_db_connection()
        if conn is None:
            return False, "Database connection failed"

        with conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(
                    """
                    SELECT id, username, email, phone, role, password_hash, password_salt, totp_secret, is_active
                    FROM users
                    WHERE username = %s
                    """,
                    (username,),
                )
                user = cursor.fetchone()

                if not user:
                    return False, "Invalid username or password"
                if not user.get("is_active", True):
                    return False, "User is inactive"

                candidate_hash = _hash_password(password, user["password_salt"])
                if not hmac.compare_digest(candidate_hash, user["password_hash"]):
                    return False, "Invalid username or password"

                if not _verify_totp(user["totp_secret"], otp_code):
                    return False, "Invalid one-time code"

                cursor.execute(
                    "UPDATE users SET last_login_at = NOW(), updated_at = NOW() WHERE id = %s",
                    (user["id"],),
                )

        return True, {
            "authenticated": True,
            "user": {
                "id": user["id"],
                "username": user["username"],
                "email": user["email"],
                "phone": user["phone"],
                "role": user["role"],
            },
        }
    except Exception as e:
        if conn:
            conn.rollback()
        #globals.ag_wqplan_logger.error(f"awp_authenticate_user_2fa: {str(e)}")
        return False, str(e)
    finally:
        if conn:
            conn.close()
            
            
            
            
'''
CREATE TABLE IF NOT EXISTS public.reports
(
    id integer NOT NULL,
    report text COLLATE pg_catalog."default" NOT NULL,
    created_by text COLLATE pg_catalog."default",
    site_identifier text COLLATE pg_catalog."default",
    latitude real,
    longitude real,
    keywords text COLLATE pg_catalog."default",
    created_at timestamp with time zone DEFAULT now(),
    updated_at timestamp with time zone DEFAULT now(),
    CONSTRAINT reports_pkey PRIMARY KEY (id)
)'''




            
            
if __name__ == "__main__":
    # Example usage:
    # 1. Add a user
    # awp_init_users_table()
    # success, result = awp_add_user("testuser", "password123", "testuser@example.com")
    # awp_init_image_table()
    pass