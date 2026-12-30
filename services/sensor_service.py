from flask import current_app
import os
import json
import xml.etree.ElementTree as ET
#from utils.helpers import sort_list_of_dicts
import config

import psycopg2
from psycopg2.extras import RealDictCursor, execute_batch
import globals

def get_sensor_db_connection():
    """
    Get a connection to the Sensor PostgreSQL database.
    """
    db_config = {
        'host': config.Config.POSTGRESQL_HOST,
        'database': 'sensor_data',
        'user': config.Config.POSTGRESQL_USER,
        'password': config.Config.POSTGRESQL_PASSWORD,
        'port': config.Config.POSTGRESQL_PORT
    }
    try:
        conn = psycopg2.connect(**db_config)
        return conn
    except psycopg2.Error as e:
        globals.sensor_logger.error(f"Database connection error: {str(e)}")
        return None



def check_bed_index_conflict(bed_index, exp_id=None):
    """
    Check if a bed_index is already in use by another bed in an active experiment.
    
    This function checks for conflicts using the new schema where beds are linked to experiments
    through the bed_configuration table rather than a direct foreign key relationship.
    
    Args:
        bed_index (int): The bed_index value to check (0-7)
        exp_id (int, optional): Experiment ID to exclude from the check (for updates)
        
    Returns:
        tuple: (has_conflict: bool, message: str)
    """
    if bed_index is None:
        return False, "No bed_index validation needed"
    
    try:
        conn = get_sensor_db_connection()
        if conn is None:
            return True, "Unable to connect to database for bed_index validation"
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        # Query to check for existing beds with the same bed_index in active experiments
        # Uses bed_configuration table to link beds to experiments
        query = """
            SELECT b.bed_index, b.name, e.exp_id, e.name as experiment_name
            FROM beds b
            INNER JOIN bed_configuration bc ON b.bed_index = bc.bed_index
            INNER JOIN experiments e ON bc.exp_id = e.exp_id
            WHERE b.bed_index = %s AND e.active = true
        """
        params = [bed_index]

        # If updating an existing bed, exclude the current experiment
        if exp_id:
            query += " AND e.exp_id != %s"
            params.append(exp_id)
        
        cursor.execute(query, params)
        conflicting_beds = cursor.fetchall()
        
        cursor.close()
        conn.close()
        
        if conflicting_beds:
            conflicting_bed = conflicting_beds[0]
            return True, f"Bed index {bed_index} is already in use by bed '{conflicting_bed['name']}' (ID: {conflicting_bed['bed_index']}) in active experiment '{conflicting_bed['experiment_name']}' (ID: {conflicting_bed['exp_id']})"
        
        return False, "Bed index is available"
        
    except Exception as e:
        globals.sensor_logger.error(f"Error checking bed_index conflict: {str(e)}")
        return True, f"Error validating bed_index: {str(e)}"



def sensor_add_observation(table_name: str, data: dict):
    """
    Record a single observation to the specified table held in the PostgreSQL sensor database.
    
    Args:
        table_name (str): Name of the table to insert data into
        data (dict): JSON object containing data where each key
                    matches a column in the indicated table
                    
    Returns:
        tuple: (success: bool, message: str, record_id: int or None)
        
    Observation Data Example:
        >>> observation_data = {
        ...     'exp_id': 1,
        ...     'sensor_id': 1,
        ...     'bed_index': 2,
        ...     'is_irrigating': False,
        ...     'measurement': 'temperature',
        ...     'timestamp': '2025-01-15 10:30:00',
        ...     'value': 22.5,
        ...     'units': '°C',
        ... }
        >>> success, message, obs_id = sensor_record(observation_data)

    Sensor Data Example:
        >>> sensor_data = {
        ...     'name': 'TEMP_001',
        ... }
        >>> success, message, sensor_id = sensor_record(sensor_data)

    Beds Data Example:
        >>> beds_data = {
        ...     'name': 'BED_001',
        ...     'start_date': '2025-01-01',
        ...     'end_date': '2025-12-31',
        ...     'irrig_mode': 'drip',
        ...     'irrig_rate': 1.5,
        ...     'irrig_total': 100.0,
        ...     'exp_id': 1,
        ... }
        >>> success, message, bed_index = sensor_record(beds_data)

    Experiments Data Example:
        >>> exp_data = {
        ...     'name': 'EXP_001',
        ...     'start_date': '2025-01-01',
        ...     'end_date': '2025-12-31',
        ...     'active': True,
        ...     'poll_interval': 60,
        ... }
        >>> success, message, exp_id = sensor_record(exp_data)
    """
    # IMPORTANT: This is a generic function intended to handle various tables, each with a differently
    # named primary key column.
    # The primary key column is assumed to be as follows:
    # - obs_id for observations
    # - sensor_id for sensors
    # - bed_index for beds
    # - exp_id for experiments
    # - (exp_id, sensor_id) for sensor_configurations. These values must be provided in the data field itself.
    # Adjust the column name as needed based on your schema.
    primary_key_column = 'placeholder_id'  # Default primary key column. Set to a placeholder in case a new table is being created.

    if table_name == 'observations':
        primary_key_column = 'obs_id'
    elif table_name == 'sensors':
        primary_key_column = 'sensor_id'
    elif table_name == 'soil_types':
        primary_key_column = 'soil_type_id'
    elif table_name == 'beds':
        primary_key_column = 'bed_index'
    elif table_name == 'experiments':
        primary_key_column = 'exp_id'
    elif table_name == 'sensor_configurations':
        primary_key_column = 'composite_key'  # Composite key (exp_id, sensor_id)

    globals.sensor_logger.info(f"sensor_add_observation: Recording data to table '{table_name}' with primary key '{primary_key_column}' and data: {data}")

    try:
        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", None
        
        cursor = conn.cursor()
        
        # globals.sensor_logger.info(f"Checking table existence for table '{table_name}'")
        # Check if table exists and create it if it doesn't
        cursor.execute(f"""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name = '{table_name}'
            );
        """)
        
        table_exists = cursor.fetchone()[0]
        
        if not table_exists:
            globals.sensor_logger.info(f"Table '{table_name}' does not exist, creating it.")
            # Create base table with primary key
            cursor.execute(f"""
                CREATE TABLE {table_name} (
                    {primary_key_column} SERIAL PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()
            globals.sensor_logger.info(f"Table '{table_name}' created successfully.")
        
        # Get existing columns
        # globals.sensor_logger.info(f"Checking existing columns in table '{table_name}'")
        cursor.execute(f"""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = '{table_name}'
            AND table_schema = 'public';
        """)
        existing_columns = [row[0] for row in cursor.fetchall()]
        # globals.sensor_logger.info(f"Existing columns: {existing_columns}")

        # Add any missing columns from the data
        # globals.sensor_logger.info(f"Checking for missing columns in table '{table_name}'")
        for key in data.keys():
            if key not in existing_columns:
                # Determine column type based on value
                value = data[key]
                if isinstance(value, bool):
                    col_type = "BOOLEAN"
                elif isinstance(value, int):
                    col_type = "INTEGER"
                elif isinstance(value, float):
                    col_type = "DOUBLE PRECISION"
                else:
                    col_type = "TEXT"

                cursor.execute(f'ALTER TABLE {table_name} ADD COLUMN "{key}" {col_type};')

        # Insert the data
        globals.sensor_logger.info(f"Inserting data into table '{table_name}'")
        if data:
            columns = list(data.keys())
            values = list(data.values())
            
            # Create placeholders for the values
            placeholders = ', '.join(['%s'] * len(values))
            column_names = ', '.join([f'"{col}"' for col in columns])
            
            insert_query = f"""
                INSERT INTO {table_name} ({column_names}) 
                VALUES ({placeholders}) 
                RETURNING {primary_key_column};
            """
            
            cursor.execute(insert_query, values)
            result_id = cursor.fetchone()[0]
            
            conn.commit()
            globals.sensor_logger.info(f"Sensor observation recorded successfully with {primary_key_column}: {result_id}")
            return True, "Sensor data recorded successfully", result_id
        else:
            return False, "No data provided", None
            
    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        error_msg = f"PostgreSQL error: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return False, error_msg, None
        
    except Exception as e:
        if conn:
            conn.rollback()
        error_msg = f"Error recording sensor data: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return False, error_msg, None
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def is_safe_where_clause(where_clause: str):
    """
    Check if a WHERE clause is safe to prevent SQL injection.
    
    Args:
        where_clause (str): The WHERE clause to validate
        
    Returns:
        tuple: (is_safe: bool, error_message: str or None)
    """
    if not where_clause:
        return True, None
    
    # Convert to lowercase for checking
    clause_lower = where_clause.lower().strip()

    globals.sensor_logger.info(f"Validating WHERE clause: {clause_lower}")
    
    # Dangerous keywords that should not be in WHERE clauses
    dangerous_keywords = [
        'drop', 'delete', 'insert', 'update', 'create', 'alter', 'truncate',
        'exec', 'execute', 'sp_', 'xp_', 'union', 'information_schema',
        'pg_', 'current_user', 'session_user', 'version()', '--', '/*', '*/',
        'grant', 'revoke', 'commit', 'rollback', 'savepoint'
    ]
    
    # globals.sensor_logger.info(f"Checking for dangerous keywords in WHERE clause")
    # Check for dangerous keywords
    for keyword in dangerous_keywords:
        # Check if the keyword is in the clause
        # We use ' in' to avoid false positives with substrings
        # globals.sensor_logger.info(f"Checking for keyword: {keyword}")
        if keyword in clause_lower.split():
            return False, f"Potentially dangerous keyword '{keyword}' found in WHERE clause"
    
    # globals.sensor_logger.info(f"No dangerous keywords found. Checking for suspicious patterns in WHERE clause")

    # Check for suspicious patterns
    suspicious_patterns = [
        ';',  # Multiple statements
        'chr(',  # Character conversion
        'ascii(',  # ASCII conversion
        'char(',  # Character functions
        'concat(',  # String concatenation that might be used maliciously
    ]
    
    for pattern in suspicious_patterns:
        if pattern in clause_lower:
            return False, f"Suspicious pattern '{pattern}' found in WHERE clause"

    # globals.sensor_logger.info(f"No suspicious patterns found. Checking for balanced quotes in WHERE clause")

    # Check for balanced quotes
    single_quotes = clause_lower.count("'")
    double_quotes = clause_lower.count('"')
    
    if single_quotes % 2 != 0:
        return False, "Unbalanced single quotes in WHERE clause"
    
    if double_quotes % 2 != 0:
        return False, "Unbalanced double quotes in WHERE clause"
    
    # globals.sensor_logger.info(f"No unbalanced quotes found. WHERE clause is safe")
    
    return True, None

def sensor_get_observations(table_name: str, where_conditions: list[str] = None, where_params: list = None, limit: int = None, offset: int = None):
    """
    Retrieve data from the tables held within the sensor PostgreSQL database.
    
    Args:
        table_name (str): Name of the table to query
        where_conditions (list[str], optional): Additional SQL WHERE conditions (without WHERE keyword)
                                    Example: ["timestamp >= %s", "temperature > %s"]
        where_params (list, optional): Parameters for the WHERE conditions, if any. The values should match the order of where_conditions,
                                         and are used to safely parameterize the query. The values should also match the expected data types.
                                    Example: ["2025-01-01", 20]
        limit (int, optional): Maximum number of records to return
        offset (int, optional): Number of records to skip (for pagination)


    Returns:
        tuple: (success: bool, message: str, data: list or None)
        
    Example:
        >>> # Get all records from a table
        >>> success, message, data = sensor_get_observations('experiments')
        
        >>> # Get records with custom WHERE clause
        >>> success, message, data = sensor_get_observations(
        ...     'experiments', 
        ...     where_conditions=["active = %s", "name ILIKE %s"],
        ...     where_params=[True, '%greenhouse%']
        ... )
    """
    globals.sensor_logger.info(f"Retrieving data from table '{table_name}' with where_conditions='{where_conditions if where_conditions else 'NONE'}', and where_params='{where_params if where_params else 'NONE'}'")

    try:
        globals.sensor_logger.info(f"Validating WHERE conditions for table '{table_name}'")
        # Validate WHERE clause for safety
        if where_conditions:
            # If where_conditions is a list, join it for validation
            if isinstance(where_conditions, list):
                conditions_str = " AND ".join(where_conditions)
            else:
                conditions_str = where_conditions

            
            is_safe, safety_error = is_safe_where_clause(conditions_str)
            if not is_safe:
                return False, f"Unsafe WHERE clause: {safety_error}", None
        
        # globals.sensor_logger.info(f"WHERE conditions validated successfully for table '{table_name}'")

        # Connect to the database
        # globals.sensor_logger.info(f"Connecting to database to retrieve data from table '{table_name}'")

        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", None
        
        globals.sensor_logger.info(f"Connected to database successfully for table '{table_name}'")

        # globals.sensor_logger.info(f"Creating cursor for table '{table_name}'")
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        # globals.sensor_logger.info(f"Cursor created successfully for table '{table_name}'")

        # globals.sensor_logger.info(f"Validating table name '{table_name}'")
        
        # Validate table name (only allow alphanumeric and underscores)
        if not table_name.replace('_', '').isalnum():
            return False, "Invalid table name - only alphanumeric characters and underscores allowed", None
        

        # globals.sensor_logger.info(f"Checking if table '{table_name}' exists")

        # Check if table exists
        cursor.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name = %s
            );
        """, (table_name,))

        # globals.sensor_logger.info(f"Exists check completed for table '{table_name}', reading result")

        # Fetch the result
        # globals.sensor_logger.info(f"Fetching result for table existence check for '{table_name}'")
        table_exists = cursor.fetchone()
        
        if not table_exists:
            return False, f"Table '{table_name}' does not exist", None
        
        # globals.sensor_logger.info(f"Table '{table_name}' exists, proceeding with query")
        

        globals.sensor_logger.info(f"Building query for table '{table_name}'")

        # Build the query
        query = f"SELECT * FROM \"{table_name}\""
        params = []
        
        # Build WHERE conditions
        conditions = []
        
        # globals.sensor_logger.info(f"Building WHERE conditions for table '{table_name}'")

        # globals.sensor_logger.info(f"Initial WHERE conditions: {where_conditions if where_conditions else 'None'}")
        # If there are any additional conditions, add them to the query.
        # Likewise, we will need to also include the corresponding parameters.
        if where_conditions:
            # globals.sensor_logger.info(f"Adding WHERE conditions: {where_conditions}")
            conditions.extend(where_conditions)

        # If there are any parameters, add them to the params list.
        # globals.sensor_logger.info(f"Initial WHERE parameters: {where_params if where_params else 'None'}")
        if where_params:
            # globals.sensor_logger.info(f"Adding WHERE parameters: {where_params}")
            params.extend(where_params)

        # If there are any conditions, add them to the query
        # globals.sensor_logger.info(f"Final WHERE conditions: {conditions}")
        # globals.sensor_logger.info(f"Final WHERE parameters: {params}")
        if conditions:
            query += " WHERE " + " AND ".join(conditions)

        globals.sensor_logger.info(f"Current query: {query}")

        # Add ORDER BY to get consistent ordering (using primary key or first column)
        # Try to determine primary key based on table name
        if table_name == 'experiments':
            query += " ORDER BY exp_id DESC"
        elif table_name == 'beds':
            query += " ORDER BY bed_index DESC"
        elif table_name == 'sensors':
            query += " ORDER BY sensor_id DESC"
        elif table_name == 'observations':
            query += " ORDER BY obs_id DESC"
        else:
            # For unknown tables, order by first column
            query += " ORDER BY 1 DESC"

        globals.sensor_logger.info(f"Executing query: \"{query}\" with params: {params}")

        # Add LIMIT and OFFSET if provided
        if limit is not None:
            query += " LIMIT %s"
            params.append(limit)
        if offset is not None:
            query += " OFFSET %s"
            params.append(offset)

        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        # Convert to list of dictionaries
        data = [dict(row) for row in rows]

        globals.sensor_logger.info(f"Retrieved {len(data)} records from \"{table_name}\"")

        return True, f"Retrieved {len(data)} records", data

    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return False, error_msg, None
        
    except Exception as e:
        error_msg = f"Error retrieving sensor data: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return False, error_msg, None
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def sensor_get_observations_fast(table_name: str, where_conditions: list[str] = None, where_params: list = None, 
                                limit: int = None, offset: int = None, order_by: str = None, columns: list[str] = None):
    """
    Fast retrieval of data from sensor database tables with optimized performance features.
    
    This function provides enhanced performance through:
    - Column selection to reduce data transfer
    - Built-in LIMIT/OFFSET for pagination
    - Custom ORDER BY clauses
    - Prepared statement optimization
    - Reduced logging overhead
    - Connection pooling ready
    
    Observations Table Schema:
    - obs_id (PRIMARY KEY): Unique observation identifier
    - exp_id (NOT NULL): Experiment ID (part of composite foreign key)
    - bed_index (NOT NULL): Bed ID (part of composite foreign key) 
    - sensor_id (NOT NULL): Sensor ID (part of composite foreign key)
    - timestamp: Observation timestamp with timezone
    - measurement: Type of measurement (e.g., "temperature", "humidity")
    - value: Measured value
    - units: Units of measurement
    - Composite Foreign Key: (exp_id, bed_index, sensor_id) references sensor_configuration table
    
    Args:
        table_name (str): Name of the table to query
        where_conditions (list[str], optional): SQL WHERE conditions (without WHERE keyword)
                                    Example: ["timestamp >= %s", "exp_id = %s", "bed_index = %s"]
        where_params (list, optional): Parameters for WHERE conditions in matching order
                                    Example: ["2025-01-01", 1, 2]
        limit (int, optional): Maximum number of records to return
        offset (int, optional): Number of records to skip (for pagination)
        order_by (str, optional): ORDER BY clause (without ORDER BY keyword)
                                Example: "timestamp DESC, sensor_id ASC"
        columns (list[str], optional): Specific columns to select (default: all columns)
                                    Example: ["obs_id", "exp_id", "bed_index", "sensor_id", "timestamp", "value"]

    Returns:
        tuple: (success: bool, message: str, data: list or None)
        
    Examples:
        >>> # Get recent observations with three-way filtering
        >>> success, message, data = sensor_get_observations_fast(
        ...     'observations', 
        ...     where_conditions=["timestamp >= %s", "exp_id = %s", "bed_index = %s"],
        ...     where_params=["2025-01-01", 1, 2],
        ...     limit=100,
        ...     order_by="timestamp DESC"
        ... )
        
        >>> # Get specific columns for observations
        >>> success, message, data = sensor_get_observations_fast(
        ...     'observations',
        ...     columns=["obs_id", "exp_id", "bed_index", "sensor_id", "timestamp", "value", "units"],
        ...     order_by="timestamp DESC"
        ... )
        
        >>> # Complex query with composite key filtering
        >>> success, message, data = sensor_get_observations_fast(
        ...     'observations',
        ...     where_conditions=["exp_id = %s", "bed_index IN (%s, %s)", "measurement = %s", "timestamp BETWEEN %s AND %s"],
        ...     where_params=[1, 1, 2, "temperature", "2025-01-01", "2025-01-31"],
        ...     columns=["timestamp", "value", "units", "bed_index"],
        ...     limit=50,
        ...     offset=100,
        ...     order_by="timestamp DESC"
        ... )
    """
    try:
        # Fast validation - minimal logging for performance
        if where_conditions:
            conditions_str = " AND ".join(where_conditions) if isinstance(where_conditions, list) else where_conditions
            is_safe, safety_error = is_safe_where_clause(conditions_str)
            if not is_safe:
                return False, f"Unsafe WHERE clause: {safety_error}", None
        
        # Validate table name (alphanumeric and underscores only)
        if not table_name.replace('_', '').isalnum():
            return False, "Invalid table name - only alphanumeric characters and underscores allowed", None
        
        # Validate order_by clause if provided
        if order_by:
            is_safe_order, order_error = is_safe_where_clause(order_by)
            if not is_safe_order:
                return False, f"Unsafe ORDER BY clause: {order_error}", None
        
        # Validate column names if provided
        if columns:
            for col in columns:
                if not col.replace('_', '').isalnum():
                    return False, f"Invalid column name: {col}", None
        
        # Get database connection
        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", None
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        # Quick table existence check
        cursor.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name = %s
            );
        """, (table_name,))
        
        if not cursor.fetchone()[0]:
            return False, f"Table '{table_name}' does not exist", None
        
        # Build optimized query
        # SELECT clause
        if columns:
            select_columns = ', '.join([f'"{col}"' for col in columns])
        else:
            select_columns = "*"
        
        query = f"SELECT {select_columns} FROM \"{table_name}\""
        params = []
        
        # WHERE clause
        if where_conditions:
            query += " WHERE " + " AND ".join(where_conditions)
            if where_params:
                params.extend(where_params)
        
        # ORDER BY clause
        if order_by:
            query += f" ORDER BY {order_by}"
        else:
            # Default ordering based on table type for consistency
            if table_name == 'experiments':
                query += " ORDER BY exp_id DESC"
            elif table_name == 'beds':
                query += " ORDER BY bed_index DESC"
            elif table_name == 'sensors':
                query += " ORDER BY sensor_id DESC"
            elif table_name == 'observations':
                query += " ORDER BY timestamp DESC, obs_id DESC"  # Prioritize recent observations
            else:
                query += " ORDER BY 1 DESC"
        
        # LIMIT and OFFSET for pagination
        if limit is not None:
            query += f" LIMIT {int(limit)}"
            if offset is not None:
                query += f" OFFSET {int(offset)}"
        
        # Execute optimized query
        cursor.execute(query, params)
        rows = cursor.fetchall()
        
        # Convert to list of dictionaries (minimal processing)
        data = [dict(row) for row in rows]
        
        # Fast return with minimal string formatting
        record_count = len(data)
        return True, f"Retrieved {record_count} records", data

    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return False, error_msg, None
        
    except Exception as e:
        error_msg = f"Error retrieving sensor data: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return False, error_msg, None
        
    finally:
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()


def sensor_add_bulk_observations(table_name, observations_array):
    """
    Record multiple observations to the to the specified table held in the sensors PostgreSQL database using a single connection.
    
    Args:
        table_name (str): Name of the table to insert data into
        observations_array (list): Array of dictionaries, each containing data matching the table schema
                                  where each key matches a column in the table
                    
    Returns:
        tuple: (success: bool, message: str, results: list)
        results format: [{'index': int, 'success': bool, 'message': str, '<primary_key_column>': int or None}, ...]
        
    Observation Data Example:
        >>> observation_data = [
        ...     {
        ...         'timestamp': '2025-01-15 10:30:00',
        ...         'measurement': 'temperature',
        ...         'value': 22.5,
        ...         'units': '°C',
        ...         'is_irrigating': False,
        ...         'exp_id': 1,
        ...         'bed_index': 1,
        ...         'sensor_id': '1',
        ...     },
        ...     {
        ...         'timestamp': '2025-01-15 10:31:00',
        ...         'measurement': 'humidity',
        ...         'value': 63.8,
        ...         'units': '%',
        ...         'is_irrigating': False,
        ...         'exp_id': 1,
        ...         'bed_index': 1,
        ...         'sensor_id': '2',
        ...     },
        ...     {
        ...         'timestamp': '2025-01-15 10:32:00',
        ...         'measurement': 'temperature',
        ...         'value': 22.7,
        ...         'units': '°C',
        ...         'is_irrigating': False,
        ...         'exp_id': 1,
        ...         'bed_index': 1,
        ...         'sensor_id': '1',
        ...     },
        ...     {
        ...         'timestamp': '2025-01-15 10:32:00',
        ...         'measurement': 'humidity',
        ...         'value': 63.6,
        ...         'units': '%',
        ...         'is_irrigating': False,
        ...         'exp_id': 1,
        ...         'bed_index': 1,
        ...         'sensor_id': '2',
        ...     },
        ...     {
        ...         'timestamp': '2025-01-15 10:33:00',
        ...         'measurement': 'temperature',
        ...         'value': 22.9,
        ...         'units': '°C',
        ...         'is_irrigating': False,
        ...         'exp_id': 1,
        ...         'bed_index': 1,
        ...         'sensor_id': '1',
        ...     },
        ...     {
        ...         'timestamp': '2025-01-15 10:33:00',
        ...         'measurement': 'humidity',
        ...         'value': 63.4,
        ...         'units': '%',
        ...         'is_irrigating': False,
        ...         'exp_id': 1,
        ...         'bed_index': 1,
        ...         'sensor_id': '2',
        ...     }
        ... ]
        >>> success, message, results = sensor_add_bulk_observations('observations', observation_data)

    Sensor Data Example:
        >>> sensor_data = [
        ...     {
        ...         'name': 'TEMP_001',
        ...         'description': 'Temperature sensor 1'
        ...     },
        ...     {
        ...         'name': 'TEMP_002',
        ...         'description': 'Temperature sensor 2'
        ...     },
        ...     {
        ...         'name': 'HUM_001',
        ...         'description': 'Humidity sensor 1'
        ...     },
        ...     {
        ...         'name': 'HUM_002',
        ...         'description': 'Humidity sensor 2'
        ...     }
        ... ]
        >>> success, message, sensor_id = sensor_add_bulk_observations('sensors', sensor_data)

    Experiments Data Example:
        >>> exp_data = [
        ...     {
        ...         'name': 'EXP_001',
        ...         'description': 'Experiment 1',
        ...         'start_date': '2025-01-01',
        ...         'end_date': '2025-12-31',
        ...         'active': True,
        ...         'poll_interval': 60,
        ...     },
        ...     {
        ...         'name': 'EXP_002',
        ...         'description': 'Experiment 2',
        ...         'start_date': '2026-03-01',
        ...         'end_date': '2026-06-30',
        ...         'active': False,
        ...         'poll_interval': 30,
        ...     }
        ... ]
        >>> success, message, exp_id = sensor_add_bulk_observations('experiments', exp_data)
    """
    # IMPORTANT: This is a generic function intended to handle various tables, each with a differently
    # named primary key column.
    # The primary key column is assumed to be as follows:
    # - obs_id for observations
    # - sensor_id for sensors
    # - bed_index for beds
    # - exp_id for experiments
    # - (exp_id, sensor_id) for sensor_configurations. These values must be provided in the data.
    # Adjust the column name as needed based on your schema.
    primary_key_column = 'placeholder_id'  # Default primary key column. Set to a placeholder in case a new table is being created.

    if table_name == 'observations':
        primary_key_column = 'obs_id'
    elif table_name == 'sensors':
        primary_key_column = 'sensor_id'
    elif table_name == 'beds':
        primary_key_column = 'bed_index'
    elif table_name == 'experiments':
        primary_key_column = 'exp_id'
    elif table_name == 'sensor_configurations':
        primary_key_column = 'composite_key'  # Composite key (exp_id, sensor_id)


    if not observations_array or not isinstance(observations_array, list):
        return False, "Invalid input: expected non-empty array of observations", []
    
    if len(observations_array) == 0:
        return False, "Empty observations array provided", []
    
    try:
        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", []
        
        cursor = conn.cursor()
        results = []
        successful_count = 0
        failed_count = 0
        
        # Validate table name (only allow alphanumeric and underscores)
        if not table_name.replace('_', '').isalnum():
            return False, "Invalid table name - only alphanumeric characters and underscores allowed", []
        
        # Check if table exists and create it if it doesn't
        cursor.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name = %s
            );
        """, (table_name,))
        
        table_exists = cursor.fetchone()[0]
        
        if not table_exists:
            # Create base table with primary key
            cursor.execute(f"""
                CREATE TABLE "{table_name}" (
                    {primary_key_column} SERIAL PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()
        
        # Get existing columns
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = %s
            AND table_schema = 'public';
        """, (table_name,))
        existing_columns = [row[0] for row in cursor.fetchall()]
        
        # Collect all unique columns from all observations
        all_columns = set(existing_columns)
        for observation in observations_array:
            if isinstance(observation, dict):
                all_columns.update(observation.keys())
        
        # Add any missing columns
        for col_name in all_columns:
            if col_name not in existing_columns:
                # Determine column type by examining all observations
                col_type = "TEXT"  # Default type
                
                for observation in observations_array:
                    if isinstance(observation, dict) and col_name in observation:
                        value = observation[col_name]
                        if isinstance(value, bool):
                            col_type = "BOOLEAN"
                            break
                        elif isinstance(value, int):
                            col_type = "INTEGER"
                        elif isinstance(value, float):
                            col_type = "DOUBLE PRECISION"
                
                cursor.execute(f'ALTER TABLE "{table_name}" ADD COLUMN "{col_name}" {col_type};')
        
        conn.commit()
        
        # Process each observation
        for index, observation in enumerate(observations_array):
            try:
                # Validate observation format
                if not isinstance(observation, dict):
                    results.append({
                        'index': index,
                        'success': False,
                        'message': 'Invalid observation format - expected dictionary/JSON object',
                        f'{primary_key_column}': None
                    })
                    failed_count += 1
                    continue
                
                if not observation:
                    results.append({
                        'index': index,
                        'success': False,
                        'message': 'Empty observation data',
                        f'{primary_key_column}': None
                    })
                    failed_count += 1
                    continue
                
                # Insert the observation
                columns = list(observation.keys())
                values = list(observation.values())
                
                # Create placeholders for the values
                placeholders = ', '.join(['%s'] * len(values))
                column_names = ', '.join([f'"{col}"' for col in columns])
                
                insert_query = f"""
                    INSERT INTO "{table_name}" ({column_names}) 
                    VALUES ({placeholders}) 
                    RETURNING {primary_key_column};
                """
                
                cursor.execute(insert_query, values)
                result_id = cursor.fetchone()[0]
                
                results.append({
                    'index': index,
                    'success': True,
                    'message': 'Observation recorded successfully',
                    f'{primary_key_column}': result_id
                })
                successful_count += 1
                
            except psycopg2.Error as e:
                # Log the error but continue with other observations
                error_msg = f"PostgreSQL error for observation {index}: {str(e)}"
                print(error_msg)
                results.append({
                    'index': index,
                    'success': False,
                    'message': error_msg,
                    f'{primary_key_column}': None
                })
                failed_count += 1
                # Don't rollback here, continue with other observations
                
            except Exception as e:
                error_msg = f"Error processing observation {index}: {str(e)}"
                print(error_msg)
                results.append({
                    'index': index,
                    'success': False,
                    'message': error_msg,
                    f'{primary_key_column}': None
                })
                failed_count += 1
        
        # Commit all successful transactions
        if successful_count > 0:
            conn.commit()
        
        # Prepare summary message
        summary_msg = f"Processed {len(observations_array)} observations: {successful_count} successful, {failed_count} failed"
        overall_success = successful_count > 0
        
        return overall_success, summary_msg, results
        
    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        error_msg = f"PostgreSQL error during bulk operation: {str(e)}"
        print(error_msg)
        return False, error_msg, []
        
    except Exception as e:
        if conn:
            conn.rollback()
        error_msg = f"Error during bulk sensor data recording: {str(e)}"
        print(error_msg)
        return False, error_msg, []
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def sensor_add_bulk_observations_fast(table_name, observations_array):
    """
    Record multiple observations using execute_batch for better performance.
    All observations must have the same structure (same keys).
    
    Args:
        table_name (str): Name of the table to insert data into
        observations_array (list): Array of dictionaries with identical keys
                    
    Returns:
        tuple: (success: bool, message: str, record_ids: list or None)

    Experiments Data Example:
        >>> experiments = [
        ...     {
        ...         'name': 'EXP_001',
        ...         'description': 'First experiment',
        ...         'start_date': '2025-01-01',
        ...         'end_date': '2025-12-31',
        ...         'active': True,
        ...         'poll_interval': 60
        ...     },
        ...     {
        ...         'name': 'EXP_002',
        ...         'description': 'Second experiment',
        ...         'start_date': '2025-02-01',
        ...         'end_date': '2025-12-31',
        ...         'active': False,
        ...         'poll_interval': 30
        ...     }
        ... ]
        >>> success, message, exp_ids = sensor_add_bulk_observations_fast('experiments', experiments)

    Beds Data Example:
        >>> beds = [
        ...     {
        ...         'name': 'BED_001',
        ...         'start_date': '2025-01-01',
        ...         'end_date': '2025-12-31',
        ...         'irrig_mode': 'drip',
        ...         'irrig_rate': 1.5,
        ...         'irrig_total': 100.0,
        ...         'exp_id': 1
        ...     },
        ...     {
        ...         'name': 'BED_002',
        ...         'start_date': '2025-01-01',
        ...         'end_date': '2025-12-31',
        ...         'irrig_mode': 'drip',
        ...         'irrig_rate': 1.5,
        ...         'irrig_total': 100.0,
        ...         'exp_id': 1
        ...     }
        ... ]
        >>> success, message, bed_indexs = sensor_add_bulk_observations_fast('beds', beds)
        
    Sensor Data Example:
        >>> sensors = [
        ...     {
        ...         'name': 'HUM_001',
        ...         'description': 'Humidity sensor 1'
        ...     },
        ...     {
        ...         'name': 'HUM_002',
        ...         'description': 'Humidity sensor 2'
        ...     }
        ... ]

    Sensor_Configurations Data Example:
        >>> sensor_configs = [
        ...     {
        ...         'exp_id': 1,
        ...         'sensor_id': 1,
        ...         'depth': 1.5,
        ...         'address': "0x48",
        ...     },
        ...     {
        ...         'exp_id': 1,
        ...         'sensor_id': 2,
        ...         'depth': 1.25,
        ...         'address': "0x49",
        ...     }
        ... ]
        >>> success, message, config_ids = sensor_add_bulk_observations_fast('sensor_configurations', sensor_configs)

    Observation Data Example:
        >>> observations = [
        ...     {
        ...         'exp_id': 1,
        ...         'sensor_id': 1,
        ...         'measurement': 'temperature',
        ...         'value': 22.5,
        ...         'units': 'C',
        ...         'is_irrigating': False,
        ...         'timestamp': '2025-01-15 10:30:00'
        ...     },
        ...     {
        ...         'exp_id': 1,
        ...         'sensor_id': 2,
        ...         'measurement': 'moisture',
        ...         'value': 42.9,
        ...         'units': '%',
        ...         'is_irrigating': False,
        ...         'timestamp': '2025-01-15 10:30:00'
        ...     }
        ... ]
        >>> success, message, obs_ids = sensor_add_bulk_observations_fast('observations', observations)
    """
    # IMPORTANT: This is a generic function intended to handle various tables, each with a differently
    # named primary key column.
    # The primary key column is assumed to be as follows:
    # - obs_id for observations
    # - sensor_id for sensors
    # - bed_index for beds
    # - exp_id for experiments
    # - (exp_id, sensor_id) for sensor_configurations. These values must be provided in the data field itself.
    # - (exp_id, bed_index, sensor_id) for bed_configuration. These values must be provided in the data field itself.
    # Adjust the column name as needed based on your schema.
    primary_key_column = 'placeholder_id'  # Default primary key column. Set to a placeholder in case a new table is being created.

    if table_name == 'observations':
        primary_key_column = 'obs_id'
    elif table_name == 'sensors':
        primary_key_column = 'sensor_id'
    elif table_name == 'beds':
        primary_key_column = 'bed_index'
    elif table_name == 'experiments':
        primary_key_column = 'exp_id'
    elif table_name == 'bed_configuration':
        primary_key_column = 'composite_key'  # Composite key (exp_id, bed_index, sensor_id)
    elif table_name == 'sensor_configuration':
        primary_key_column = 'composite_key'  # Composite key (exp_id, sensor_id)

    if not observations_array or not isinstance(observations_array, list):
        return False, "Invalid input: expected non-empty array of observations", None
    
    if len(observations_array) == 0:
        return False, "Empty observations array provided", None
    
    # Validate that all observations have the same structure
    first_keys = set(observations_array[0].keys()) if observations_array else set()
    for i, obs in enumerate(observations_array):
        if not isinstance(obs, dict):
            return False, f"Observation at index {i} is not a dictionary", None
        if set(obs.keys()) != first_keys:
            return False, f"Observation at index {i} has different keys than first observation", None
    
    try:
        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", None
        
        cursor = conn.cursor()
        
        # Validate table name
        if not table_name.replace('_', '').isalnum():
            return False, "Invalid table name - only alphanumeric characters and underscores allowed", None
        
        # Check if table exists and create it if it doesn't
        cursor.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name = %s
            );
        """, (table_name,))
        
        table_exists = cursor.fetchone()[0]
        
        if not table_exists:
            # Create base table with primary key
            cursor.execute(f"""
                CREATE TABLE "{table_name}" (
                    {primary_key_column} SERIAL PRIMARY KEY,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.commit()
        
        # Get existing columns and add missing ones
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = %s
            AND table_schema = 'public';
        """, (table_name,))
        existing_columns = [row[0] for row in cursor.fetchall()]
        
        # Add missing columns
        for col_name in first_keys:
            if col_name not in existing_columns:
                # Determine column type from first observation
                value = observations_array[0][col_name]
                if isinstance(value, bool):
                    col_type = "BOOLEAN"
                elif isinstance(value, int):
                    col_type = "INTEGER"
                elif isinstance(value, float):
                    col_type = "DOUBLE PRECISION"
                else:
                    col_type = "TEXT"
                
                cursor.execute(f'ALTER TABLE "{table_name}" ADD COLUMN "{col_name}" {col_type};')
        
        conn.commit()
        
        # Prepare batch insert
        columns = list(first_keys)
        column_names = ', '.join([f'"{col}"' for col in columns])
        placeholders = ', '.join(['%s'] * len(columns))
        
        insert_query = f"""
            INSERT INTO "{table_name}" ({column_names}) 
            VALUES ({placeholders}) 
            RETURNING {primary_key_column};
        """
        
        # Prepare data for batch insert
        batch_data = []
        for obs in observations_array:
            batch_data.append([obs[col] for col in columns])
        
        # Use execute_batch for better performance
        #from psycopg2.extras import execute_batch
        
        # Execute batch insert with returning clause
        # record_ids = []
        # for data_row in batch_data:
        #     cursor.execute(insert_query, data_row)
        #     record_ids.append(cursor.fetchone()[0])

        # Use execute_batch to insert all rows at once
        execute_batch(cursor, insert_query, batch_data)

        # Gather the record IDs of the inserted rows
        cursor.execute(f"SELECT {primary_key_column} FROM \"{table_name}\" ORDER BY {primary_key_column} DESC LIMIT {len(observations_array)}")
        # This assumes that the most recent records are the ones we just inserted
        record_ids = cursor.fetchall()

        conn.commit()
        
        success_msg = f"Successfully recorded {len(observations_array)} records"
        return True, success_msg, record_ids
        
    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        error_msg = f"PostgreSQL error during bulk operation: {str(e)}"
        print(error_msg)
        return False, error_msg, None
        
    except Exception as e:
        if conn:
            conn.rollback()
        error_msg = f"Error during bulk sensor data recording: {str(e)}"
        print(error_msg)
        return False, error_msg, None
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def sensor_update_observation(table_name: str, update_data: dict, where_conditions: list[str], where_params: list):
    """
    Update existing records in the specified sensor database table.
    
    Args:
        table_name (str): Name of the table to update
        update_data (dict): Dictionary of column-value pairs to update
        where_conditions (list[str]): List of SQL WHERE conditions (without WHERE keyword)
                                    Example: ["sensor_id = %s", "timestamp < %s"]
        where_params (list): Parameters for WHERE conditions in matching order
                                    Example: [1, "2025-01-01"]
    
    Returns:
        tuple: (success: bool, message: str, affected_rows: int or None)
    """
    try:
        # Validate input
        if not update_data or not isinstance(update_data, dict):
            return False, "Invalid update data - expected non-empty dictionary", None
        
        if not where_conditions or not isinstance(where_conditions, list):
            return False, "Invalid WHERE conditions - expected non-empty list", None
        
        if not where_params or not isinstance(where_params, list):
            return False, "Invalid WHERE parameters - expected non-empty list", None
        
        # Validate table name
        if not table_name.replace('_', '').isalnum():
            return False, "Invalid table name - only alphanumeric characters and underscores allowed", None
        
        # Validate WHERE clause
        conditions_str = " AND ".join(where_conditions)
        is_safe, safety_error = is_safe_where_clause(conditions_str)
        if not is_safe:
            return False, f"Unsafe WHERE clause: {safety_error}", None
        
        # Build SET clause
        set_clauses = []
        set_params = []
        for col, val in update_data.items():
            set_clauses.append(f'"{col}" = %s')
            set_params.append(val)
        
        set_clause_str = ", ".join(set_clauses)
        
        # Combine parameters
        params = set_params + where_params
        
        # Get database connection
        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", None
        
        cursor = conn.cursor()
        
        # Build and execute UPDATE query
        update_query = f"""
            UPDATE "{table_name}"
            SET {set_clause_str}
            WHERE {" AND ".join(where_conditions)};
        """
        
        cursor.execute(update_query, params)
        affected_rows = cursor.rowcount
        conn.commit()
        
        success_msg = f"Updated {affected_rows} records in '{table_name}'"
        return True, success_msg, affected_rows
        
    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        error_msg = f"PostgreSQL error during update: {str(e)}"
        print(error_msg)
        return False, error_msg, None
        
    except Exception as e:
        if conn:
            conn.rollback()
        error_msg = f"Error during sensor data update: {str(e)}"
        print(error_msg)
        return False, error_msg, None
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def sensor_delete_observation(table_name: str, where_conditions: list[str], where_params: list):
    """
    Delete records from the specified sensor database table.
    
    Args:
        table_name (str): Name of the table to delete from
        where_conditions (list[str]): List of SQL WHERE conditions (without WHERE keyword)
                                    Example: ["sensor_id = %s", "timestamp < %s"]
        where_params (list): Parameters for WHERE conditions in matching order
                                    Example: [1, "2025-01-01"]
    
    Returns:
        tuple: (success: bool, message: str, affected_rows: int or None)
    """
    try:
        # Validate input
        if not where_conditions or not isinstance(where_conditions, list):
            return False, "Invalid WHERE conditions - expected non-empty list", None
        
        if not where_params or not isinstance(where_params, list):
            return False, "Invalid WHERE parameters - expected non-empty list", None
        
        # Validate table name
        if not table_name.replace('_', '').isalnum():
            return False, "Invalid table name - only alphanumeric characters and underscores allowed", None
        
        # Validate WHERE clause
        conditions_str = " AND ".join(where_conditions)
        is_safe, safety_error = is_safe_where_clause(conditions_str)
        if not is_safe:
            return False, f"Unsafe WHERE clause: {safety_error}", None
        
        # Get database connection
        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", None
        
        cursor = conn.cursor()
        
        # Build and execute DELETE query
        delete_query = f"""
            DELETE FROM "{table_name}"
            WHERE {" AND ".join(where_conditions)};
        """
        
        cursor.execute(delete_query, where_params)
        affected_rows = cursor.rowcount
        conn.commit()
        
        success_msg = f"Deleted {affected_rows} records from '{table_name}'"
        return True, success_msg, affected_rows
        
    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        error_msg = f"PostgreSQL error during delete: {str(e)}"
        print(error_msg)
        return False, error_msg, None
        
    except Exception as e:
        if conn:
            conn.rollback()
        error_msg = f"Error during sensor data deletion: {str(e)}"
        print(error_msg)
        return False, error_msg, None
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def sensor_add_new_experiment(experiment_data : dict):
    """
    Add a new experiment to the experiments table, along with associated bed configurations and sensor configurations.
    
    Args:
        experiment_data (dict): Experiment data including bed configurations and sensors.
            Expected format:
            {
                'name': str,
                'description': str (optional),
                'start_date': str (YYYY-MM-DD),
                'end_date': str (YYYY-MM-DD),
                'active': bool,
                'poll_interval': int,
                'bed_configurations': [
                    {
                        'bed_index': int (required - must reference existing bed in beds table),
                        'soil_type_id': int (required - must reference existing soil type in soil_types table),
                        'irrig_mode': str (optional),
                        'irrig_rate': float (optional),
                        'irrig_total': float (optional),
                        'irrig_profile': timestamp[] (optional),
                        'sensor_configurations': [
                            {
                                'sensor_id': int (optional - if provided, will try to use existing sensor),
                                'name': str (optional, if new sensor),
                                'description': str (optional, if new sensor),
                                'depth': float,
                                'address': char
                            },
                            ...
                        ]
                    },
                    ...
                ],
            }
    Returns:
        tuple: (success: bool, message: str, exp_id: int or None)
    """

    globals.sensor_logger.info(f" - sensor_add_new_experiment: Adding new experiment with data: {experiment_data}")

    # Validate required experiment fields
    required_exp_fields = ['name', 'start_date', 'end_date', 'active', 'poll_interval']
    for field in required_exp_fields:
        if field not in experiment_data:
            return False, f"Missing required experiment field: {field}", None
    
    # Validate bed configurations structure if provided
    bed_configurations = experiment_data.get('bed_configurations', [])
    if not isinstance(bed_configurations, list):
        return False, "Bed configurations must be a list", None
    
    for bed_config in bed_configurations:
        if 'bed_index' not in bed_config:
            return False, "Missing required bed_index in bed configuration", None
        
        globals.sensor_logger.info(f" - sensor_add_new_experiment: Validating bed configuration for bed_index={bed_config.get('bed_index')}")

        # Validate sensor configurations nested under each bed configuration
        sensor_configurations = bed_config.get('sensor_configurations', [])
        if not isinstance(sensor_configurations, list):
            return False, "Sensor configurations must be a list", None
        
        # IMPORTANT: The backend expects a string of the form '{"2023-10-01T08:00:00Z","2023-10-01T10:00:00Z",...}'
        # so we will need to construct our string of timestamps accordingly.
        
        globals.sensor_logger.info(f" - sensor_add_new_experiment: Found {len(sensor_configurations)} sensor configurations for bed_index={bed_config.get('bed_index')}")

        for sensor in sensor_configurations:
            required_sensor_fields = ['address', 'depth']
            for field in required_sensor_fields:
                if field not in sensor:
                    return False, f"Missing required sensor field: {field}", None

            globals.sensor_logger.info(f" - sensor_add_new_experiment: Validating sensor configuration for bed_id={bed_config.get('bed_index')} with sensor_id={sensor.get('sensor_id')} and name={sensor.get('name')}")

            # If sensor_id is not provided, name is required for new sensors
            if not sensor.get('sensor_id'):
                globals.sensor_logger.info(f" - sensor_add_new_experiment: No sensor_id provided, checking for sensor name to create a new sensor")
            
                if not sensor.get('name'):
                    return False, "Either sensor_id (for existing sensor) or name (for new sensor) is required", None
                
                globals.sensor_logger.info(f" - sensor_add_new_experiment: New sensor will be created with name={sensor.get('name')}")
                if not sensor.get('description'):
                    return False, "Sensor description is required for new sensors", None
                
                # Insert new sensor into sensors table
                try:
                    success, message, sensor_id = sensor_add_observation('sensors', {'name': sensor['name'], 'description': sensor['description']})
                    if not success or not sensor_id:
                        return False, f"Failed to create new sensor: {message}", None
                    globals.sensor_logger.info(f" - sensor_add_new_experiment: Created new sensor with sensor_id={sensor_id} and name={sensor.get('name')}")
                except Exception as e:
                    return False, f"Error creating new sensor: {str(e)}", None
            # If sensor_id is provided, verify it exists
            else:
                globals.sensor_logger.info(f" - sensor_add_new_experiment: Existing sensor will be used with sensor_id={sensor.get('sensor_id')}")
                
                # Check that the sensor_id exists in the sensors table
                conn = get_sensor_db_connection()
                if conn is None:
                    return False, "Database connection error", None
                
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT sensor_id
                    FROM "sensors" 
                    WHERE sensor_id = %s;
                """, (sensor.get('sensor_id'),))
                existing_sensor = cursor.fetchone()

                cursor.close()
                conn.close()

                globals.sensor_logger.info(f" - sensor_add_new_experiment: Checking existence of sensor with sensor_id={sensor.get('sensor_id')}")

                if not existing_sensor:
                    return False, f"Sensor with sensor_id={sensor.get('sensor_id')} does not exist in the sensors table", None
                else:
                    globals.sensor_logger.info(f" - sensor_add_new_experiment: Found existing sensor with sensor_id={sensor.get('sensor_id')}")

    try:
        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", None
        
        cursor = conn.cursor()
        
        # Insert experiment
        exp_columns = ['name', 'description', 'start_date', 'end_date', 'active', 'poll_interval']
        exp_values = [experiment_data.get(col) for col in exp_columns]
        
        exp_placeholders = ', '.join(['%s'] * len(exp_columns))
        exp_column_names = ', '.join([f'"{col}"' for col in exp_columns])
        
        exp_insert_query = f"""
            INSERT INTO "experiments" ({exp_column_names}) 
            VALUES ({exp_placeholders}) 
            RETURNING exp_id;
        """
        
        cursor.execute(exp_insert_query, exp_values)
        exp_id = cursor.fetchone()[0]

        globals.sensor_logger.info(f" - sensor_add_new_experiment: Inserted experiment with exp_id={exp_id}")

        # Process bed configurations for this experiment
        globals.sensor_logger.info(f" - sensor_add_new_experiment: Processing {len(bed_configurations)} bed configurations for experiment exp_id={exp_id}")
        
        for bed_config in bed_configurations:
            bed_index = bed_config.get('bed_index')
            
            # Validate that the bed_index exists in the beds table. In short, make sure the bed_index is in the range of 0-7
            # cursor.execute("""
            #     SELECT bed_index, name 
            #     FROM "beds" 
            #     WHERE bed_index = %s;
            # """, (bed_index,))
            # existing_bed = cursor.fetchone()
            
            # if not existing_bed:
            #     return False, f"Bed with bed_index={bed_index} does not exist in the beds table", None
            if bed_index < 0 or bed_index > 7:
                return False, f"Invalid bed_index={bed_index}. Must be between 0 and 7", None

            
            # Check for conflicts with other active experiments using the validated bed_index.
            # We can use the existing check_bed_index_conflict function for this.
            has_conflict, conflict_message = check_bed_index_conflict(bed_index)
            if has_conflict:
                return False, f"Bed index {bed_index} conflict: {conflict_message}", None


            # Validate that the soil_type_id exists in the soil_types table
            soil_type_id = bed_config.get('soil_type_id')
            if soil_type_id is not None:
                cursor.execute("""
                    SELECT soil_type_id, name 
                    FROM "soil_types" 
                    WHERE soil_type_id = %s;
                """, (soil_type_id,))
                existing_soil = cursor.fetchone()
                
                if not existing_soil:
                    return False, f"Soil type with soil_type_id={soil_type_id} does not exist in the soil_types table", None
                else:
                    globals.sensor_logger.info(f" - sensor_add_new_experiment: Found existing soil type with soil_type_id={soil_type_id}")
            
            
            # Insert bed configuration linking this bed to the experiment
            config_columns = ['exp_id', 'bed_index', 'soil_type_id']
            config_values = [exp_id, bed_index, soil_type_id]

            # Add optional fields if they exist (using correct schema field names)
            if 'irrig_mode' in bed_config and bed_config['irrig_mode'] is not None:
                config_columns.append('irrig_mode')
                config_values.append(bed_config['irrig_mode'])
                
            if 'irrig_rate' in bed_config and bed_config['irrig_rate'] is not None:
                config_columns.append('irrig_rate')
                config_values.append(bed_config['irrig_rate'])
                
            if 'irrig_total' in bed_config and bed_config['irrig_total'] is not None:
                config_columns.append('irrig_total')
                config_values.append(bed_config['irrig_total'])
                
            # if 'irrig_start' in bed_config and bed_config['irrig_start'] is not None:
            #     config_columns.append('irrig_start')
            #     config_values.append(bed_config['irrig_start'])
                
            # if 'irrig_stop' in bed_config and bed_config['irrig_stop'] is not None:
            #     config_columns.append('irrig_stop')
            #     config_values.append(bed_config['irrig_stop'])

            #globals.sensor_logger.info(f" - sensor_add_new_experiment: Bed configuration for bed_index={bed_index} has irrig_start={bed_config.get('irrig_start')} and irrig_stop={bed_config.get('irrig_stop')}")
            
            # IMPORTANT: The irrig_profile field is expected to be a list of timestamps stored as datetime types. HOWEVER, PostgreSQL requires
            # a list to be passed as a string in the format: '{value1,value2,...}'. So we expect the input to be a list, but we will convert it to the correct string format
            #globals.sensor_logger.info(f" - sensor_add_new_experiment: Bed configuration for bed_index={bed_index} has irrig_profile={bed_config.get('irrig_profile')}")
            if 'irrig_profile' in bed_config and bed_config['irrig_profile'] is not None:
                #bed_config['irrig_profile'] = '{' + ','.join(bed_config['irrig_profile']) + '}'
                bed_config['irrig_profile'] = "{" + ",".join([dt.isoformat() for dt in bed_config['irrig_profile']]) + "}"
                config_columns.append('irrig_profile')
                config_values.append(bed_config['irrig_profile'])  # Expecting a list of dates

            config_placeholders = ', '.join(['%s'] * len(config_columns))
            config_column_names = ', '.join([f'"{col}"' for col in config_columns])

            bed_config_insert_query = f"""
                INSERT INTO "bed_configuration" ({config_column_names}) 
                VALUES ({config_placeholders});
            """

            cursor.execute(bed_config_insert_query, config_values)

            globals.sensor_logger.info(f" - sensor_add_new_experiment: Inserted bed configuration for exp_id={exp_id}, bed_index={bed_index}, and soil_type_id={soil_type_id}")

            # Process sensor configurations for this bed
            sensor_configurations = bed_config.get('sensor_configurations', [])
            globals.sensor_logger.info(f" - sensor_add_new_experiment: Processing {len(sensor_configurations)} sensors for bed_index={bed_index}")

            for sensor in sensor_configurations:
                sensor_id = None

                globals.sensor_logger.info(f" - sensor_add_new_experiment: Processing sensor with data: {sensor}")

                # Check if sensor with same provided sensor_id already exists
                if sensor.get('sensor_id'):
                    globals.sensor_logger.info(f" - sensor_add_new_experiment: Checking for existing sensor with sensor_id={sensor.get('sensor_id')}")
                    cursor.execute("""
                        SELECT sensor_id 
                        FROM "sensors" 
                        WHERE sensor_id = %s;
                    """, (sensor.get('sensor_id'),))
                    existing_sensor = cursor.fetchone()

                    if existing_sensor:
                        # Use existing sensor_id if a match is found
                        sensor_id = existing_sensor[0]
                        globals.sensor_logger.info(f" - sensor_add_new_experiment: Found existing sensor with sensor_id={sensor_id}")
                    else:
                        return False, f"Sensor with sensor_id={sensor.get('sensor_id')} does not exist", None
                else:  
                    # Insert new sensor if sensor_id not provided and get the new sensor_id
                    # Name is required for new sensors according to schema
                    if not sensor.get('name'):
                        return False, "Name is required when creating a new sensor", None
                    
                    sensor_columns = ['name']
                    sensor_values = [sensor.get('name')]

                    # Add optional description if provided
                    if 'description' in sensor and sensor['description'] is not None:
                        sensor_columns.append('description')
                        sensor_values.append(sensor.get('description'))

                    sensor_placeholders = ', '.join(['%s'] * len(sensor_columns))
                    sensor_column_names = ', '.join([f'"{col}"' for col in sensor_columns])

                    sensor_insert_query = f"""
                        INSERT INTO "sensors" ({sensor_column_names}) 
                        VALUES ({sensor_placeholders}) 
                        RETURNING sensor_id;
                    """

                    globals.sensor_logger.info(f" - sensor_add_new_experiment: Inserting new sensor. Columns: {sensor_columns}, data: {sensor_values}")
                    cursor.execute(sensor_insert_query, sensor_values)
                    sensor_id = cursor.fetchone()[0]

                    globals.sensor_logger.info(f" - sensor_add_new_experiment: Inserted sensor with sensor_id={sensor_id} into the sensors table")

                # Insert sensor configuration with three-way relationship (exp_id, bed_index, sensor_id)
                config_columns = ['exp_id', 'bed_index', 'sensor_id', 'depth', 'address']
                config_values = [exp_id, bed_index, sensor_id, sensor.get('depth'), sensor.get('address')]

                config_placeholders = ', '.join(['%s'] * len(config_columns))
                config_column_names = ', '.join([f'"{col}"' for col in config_columns])

                config_insert_query = f"""
                    INSERT INTO "sensor_configuration" ({config_column_names}) 
                    VALUES ({config_placeholders});
                """

                cursor.execute(config_insert_query, config_values)

                globals.sensor_logger.info(f" - sensor_add_new_experiment: Inserted sensor configuration for exp_id={exp_id}, bed_index={bed_index}, sensor_id={sensor_id}")

        #globals.sensor_logger.info(f" - sensor_add_new_experiment: Completed processing bed configurations for experiment exp_id={exp_id}")

        # Commit all inserts
        #globals.sensor_logger.info(f" - sensor_add_new_experiment: Committing transaction for experiment exp_id={exp_id}")
        conn.commit()
        globals.sensor_logger.info(f" - sensor_add_new_experiment: Successfully added experiment exp_id={exp_id} with associated bed configurations, sensors, and sensor configurations")

        # Count total sensors across all bed configurations
        total_sensors = sum(len(bed_config.get('sensor_configurations', [])) for bed_config in bed_configurations)
        success_msg = f"Successfully added experiment with exp_id={exp_id} including {len(bed_configurations)} bed configurations and {total_sensors} sensor configurations"
        return True, success_msg, exp_id
    
    except psycopg2.Error as e:
        if conn:
            conn.rollback()
        error_msg = f"PostgreSQL error adding new experiment: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return False, error_msg, None
    
    except Exception as e:
        if conn:
            conn.rollback()
        error_msg = f"Error adding new experiment: {str(e)}"
        globals.sensor_logger.error(error_msg)
        return False, error_msg, None
    
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def sensor_get_experiment_cards(exp_id: int = None, name: str = None, active: bool = None, description: str = None):
    """
    Retrieve comprehensive experiment data with sensors nested under beds (new schema format).
    
    This function retrieves experiment data using the new normalized database schema:
    - experiments: exp_id (PK), name, start_date, end_date, active, poll_interval, description
    - beds: bed_index (PK), name
    - soil_types: soil_type_id (PK), name, description
    - bed_configuration: exp_id (FK), bed_index (FK), soil_type_id (FK), irrig_mode, irrig_rate, irrig_total, irrig_start, irrig_stop
    - sensors: sensor_id (PK), name, description
    - sensor_configuration: exp_id (FK), bed_index (FK), sensor_id (FK), depth, address
    - observations: obs_id (PK), exp_id (FK), bed_index (FK), sensor_id (FK), timestamp, measurement, value, units
    
    Args:
        exp_id (int, optional): Specific experiment ID to retrieve. If not provided, returns all experiments.
        name (str, optional): If provided, filter experiments by name.
        active (bool, optional): If provided, filter experiments by active status.
        description (str, optional): If provided, filter experiments by description.
        
    Returns:
        tuple: (success: bool, message: str, data: dict or None)
        
    Data format:
        {
            "experiments": [
                {
                    "exp_id": int,
                    "name": str,
                    "description": str,
                    "poll_interval": int,
                    "active": bool,
                    "start_date": str,
                    "end_date": str,
                    "beds": [
                        {
                            "bed_index": int,
                            "name": str,
                            "soil_type_id": str,
                            "irrig_mode": str,
                            "irrig_rate": float,
                            "irrig_total": float,
                            "irrig_profile": [
                                str,  # timestamps in ISO format
                                ...
                            ],
                            "sensors": [
                                {
                                    "sensor_id": int,
                                    "name": str,
                                    "description": str,
                                    "address": str,
                                    "depth": float,
                                    "observations": [
                                        {
                                            "obs_id": int,
                                            "measurement": str,
                                            "value": float,
                                            "units": str,
                                            "timestamp": str,
                                            "is_irrigated": bool
                                        },
                                        ...
                                    ]
                                },
                                ...
                            ]
                        },
                        ...
                    ]
                },
                ...
            ]
        }
        
    Example:
        >>> # Get all experiment cards
        >>> success, message, data = sensor_get_experiment_cards()
        
        >>> # Get specific experiment card
        >>> success, message, data = sensor_get_experiment_cards(exp_id=1)

        >>> # Get all active experiments
        >>> success, message, data = sensor_get_experiment_cards(active=True)
        
    Notes:
        - Sensors are retrieved through sensor_configuration table which links experiments to sensors
        - Observations use composite foreign key (exp_id, bed_index, sensor_id) referencing sensor_configuration
        - Latest observations are grouped by measurement type for each sensor
        - Bed index field is included (0-7 range constraint)
        - Sensor address and depth come from sensor_configuration table
    """
    globals.sensor_logger.info(f"Retrieving nested experiment cards with exp_id={exp_id}, active={active}")
    
    try:
        conn = get_sensor_db_connection()
        if conn is None:
            return False, "Database connection error", None
        
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        # Build WHERE conditions for experiments query
        exp_where_conditions = []
        exp_where_params = []
        
        if exp_id:
            exp_where_conditions.append("e.exp_id = %s")
            exp_where_params.append(int(exp_id))

        if name:
            exp_where_conditions.append("e.name ILIKE %s")
            exp_where_params.append(f"%{name}%")

        if active is not None:
            exp_where_conditions.append("e.active = %s")
            exp_where_params.append(bool(active))

        if description:
            exp_where_conditions.append("e.description ILIKE %s")
            exp_where_params.append(f"%{description}%")
        
        # Get experiments
        exp_where_clause = ""
        if exp_where_conditions:
            exp_where_clause = "WHERE " + " AND ".join(exp_where_conditions)
        
        exp_query = f"""
            SELECT e.exp_id, e.name, e.description, e.start_date, e.end_date, e.active, e.poll_interval
            FROM experiments e
            {exp_where_clause}
            ORDER BY e.exp_id
        """
        
        cursor.execute(exp_query, exp_where_params)
        experiments = cursor.fetchall()
        
        experiment_cards = []
        
        for experiment in experiments:
            experiment_dict = dict(experiment)
            
            # Convert timestamps to strings for JSON serialization
            if experiment_dict['start_date']:
                experiment_dict['start_date'] = experiment_dict['start_date'].isoformat()
            if experiment_dict['end_date']:
                experiment_dict['end_date'] = experiment_dict['end_date'].isoformat()
            
            # Get beds for this experiment with configuration data
            # Join with soil_types table to get soil type name from soil_type_id
            beds_query = """
                SELECT 
                    b.bed_index, 
                    b.name, 
                    COALESCE(st.soil_type_id, 0) as soil_type_id,
                    bc.irrig_mode, 
                    bc.irrig_rate, 
                    bc.irrig_total,
                    bc.irrig_profile
                FROM beds b
                INNER JOIN bed_configuration bc ON b.bed_index = bc.bed_index
                LEFT JOIN soil_types st ON bc.soil_type_id = st.soil_type_id
                WHERE bc.exp_id = %s
                ORDER BY b.bed_index
            """
            cursor.execute(beds_query, [experiment['exp_id']])
            beds = cursor.fetchall()
            
            beds_list = []
            for bed in beds:
                bed_dict = dict(bed)
                
                # Convert bed timestamps to strings for JSON serialization
                # if bed_dict.get('irrig_start'):
                #     bed_dict['irrig_start'] = bed_dict['irrig_start'].isoformat()
                # if bed_dict.get('irrig_stop'):
                #     bed_dict['irrig_stop'] = bed_dict['irrig_stop'].isoformat()
                if bed_dict.get('irrig_profile'):
                    bed_dict['irrig_profile'] = bed_dict['irrig_profile']  # Already a string in the format '{"2023-10-01T08:00:00Z","2023-10-01T10:00:00Z",...}'
                
                # Get sensors for this specific bed and experiment
                sensors_query = """
                    SELECT 
                        s.sensor_id, 
                        s.name, 
                        s.description,
                        sc.address, 
                        sc.depth
                    FROM sensors s
                    INNER JOIN sensor_configuration sc ON s.sensor_id = sc.sensor_id
                    WHERE sc.exp_id = %s AND sc.bed_index = %s
                    ORDER BY s.sensor_id
                """
                cursor.execute(sensors_query, [experiment['exp_id'], bed['bed_index']])
                sensors = cursor.fetchall()
                
                sensors_list = []
                for sensor in sensors:
                    sensor_dict = dict(sensor)
                    
                    # Get observations for this sensor, bed, and experiment
                    obs_query = """
                        SELECT 
                            obs_id,
                            measurement,
                            value,
                            units,
                            timestamp
                        FROM observations
                        WHERE exp_id = %s AND bed_index = %s AND sensor_id = %s
                        ORDER BY timestamp DESC
                    """
                    cursor.execute(obs_query, [experiment['exp_id'], bed['bed_index'], sensor['sensor_id']])
                    observations = cursor.fetchall()
                    
                    # Convert observations to list of dictionaries
                    observations_list = []
                    for obs in observations:
                        obs_dict = dict(obs)
                        # Convert timestamp to string for JSON serialization
                        if obs_dict['timestamp']:
                            obs_dict['timestamp'] = obs_dict['timestamp'].isoformat()
                        observations_list.append(obs_dict)
                    
                    sensor_dict['observations'] = observations_list
                    sensors_list.append(sensor_dict)
                
                bed_dict['sensors'] = sensors_list
                beds_list.append(bed_dict)
            
            experiment_dict['beds'] = beds_list
            experiment_cards.append(experiment_dict)
        
        cursor.close()
        conn.close()
        
        globals.sensor_logger.info(f"Retrieved {len(experiment_cards)} nested experiment cards")
        
        return True, f"Retrieved {len(experiment_cards)} experiment cards", {
            'experiments': experiment_cards
        }
        
    except psycopg2.Error as e:
        error_msg = f"PostgreSQL error retrieving nested experiment cards: {str(e)}"
        globals.sensor_logger.error(error_msg)
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()
        return False, error_msg, None
        
    except Exception as e:
        error_msg = f"Error retrieving nested experiment cards: {str(e)}"
        globals.sensor_logger.error(error_msg)
        if 'cursor' in locals():
            cursor.close()
        if 'conn' in locals():
            conn.close()
        return False, error_msg, None