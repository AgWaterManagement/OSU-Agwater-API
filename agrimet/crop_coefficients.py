"""
CropCoefficients class for managing AgriMet crop coefficient data.

This module provides a class-based interface for reading, parsing, and querying
AgriMet crop coefficient data from the crop_coefficients.txt file.
"""

import os
from typing import Dict, List, Optional
import psycopg2
from psycopg2.extras import RealDictCursor
import datetime
import requests
import config


class CropCoefficients:
    """
    A class for managing AgriMet crop coefficient data.
    
    This class provides methods to read, parse, and query crop coefficient data
    from PostgreSQL database. The data includes coefficient curves for various 
    crops with 21 time periods representing the growing season.
    
    Attributes:
        data (Dict): Dictionary containing crop coefficient data organized by
                    curve number and crop code
        file_path (str): Path to the crop coefficients file (if using file mode)
        
    Example:
        >>> cc = CropCoefficients()
        >>> alfp_coeff = cc.get_coefficient('ALFP', 10)  # Mid-season alfalfa
        >>> crops = cc.list_crops()
        >>> print(f"Available crops: {crops}")
    """
    
    def __init__(self, use_file: bool = False):
        """
        Initialize the CropCoefficients class.
        
        Args:
            use_file (bool): Whether to load from file instead of database
            
        Raises:
            FileNotFoundError: If the crop coefficients file is not found (file mode only)
        """
        if use_file:
            self.file_path = '/PythonScripts/Agrimet/CropCoefficients/crop_coefficients.txt'
            self.data = None
            self._load_data()

    def get_db_connection(self):
        """Get PostgreSQL database connection."""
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
            print(f"Database connection error: {str(e)}")
            return None

    def save_to_database(self) -> None:
        """
        Save all crop coefficient data to PostgreSQL database.
        
        Example:
            >>> cc = CropCoefficients(use_file=True)
            >>> cc.save_to_database()
        """
        if self.data is None:
            raise RuntimeError("Crop coefficient data not loaded")

        conn = self.get_db_connection()
        if not conn:
            raise RuntimeError("Could not connect to database")

        try:
            cursor = conn.cursor()
            
            # Create table with crop_code and 21 period columns
            create_table_sql = """
            CREATE TABLE IF NOT EXISTS crop_coefficients (
                crop_code TEXT PRIMARY KEY,
                curve_number INTEGER,
                description TEXT,
                period_1 REAL, period_2 REAL, period_3 REAL, period_4 REAL, period_5 REAL,
                period_6 REAL, period_7 REAL, period_8 REAL, period_9 REAL, period_10 REAL,
                period_11 REAL, period_12 REAL, period_13 REAL, period_14 REAL, period_15 REAL,
                period_16 REAL, period_17 REAL, period_18 REAL, period_19 REAL, period_20 REAL,
                period_21 REAL
            )
            """
            cursor.execute(create_table_sql)
            
            # Clear existing data
            cursor.execute("DELETE FROM crop_coefficients")
            
            # Insert all crop data
            insert_sql = """
            INSERT INTO crop_coefficients (
                crop_code, curve_number, description,
                period_1, period_2, period_3, period_4, period_5,
                period_6, period_7, period_8, period_9, period_10,
                period_11, period_12, period_13, period_14, period_15,
                period_16, period_17, period_18, period_19, period_20, period_21
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """

            for crop_code, crop_info in self.data['by_crop_code'].items():
                values = [
                    crop_code,
                    crop_info['curve_number'],
                    crop_info['description']
                ] + crop_info['coefficients']  # Add all 21 coefficients

                cursor.execute(insert_sql, values)
            
            conn.commit()
            print(f"Successfully saved {len(self.data['by_crop_code'])} crop coefficients to database")
            
        except psycopg2.Error as e:
            conn.rollback()
            print(f"PostgreSQL error saving to database: {e}")
            raise
        except Exception as e:
            conn.rollback()
            print(f"Error saving to database: {e}")
            raise
        finally:
            conn.close()

    def get_coefficients_from_database(self, crop_code: str) -> List[float]:
        """
        Get crop coefficients for a specific crop from the PostgreSQL database.
        
        Args:
            crop_code (str): The crop code (e.g., 'ALFP', 'BEET', 'CORN')
            
        Returns:
            List[float]: List of 21 coefficient values for the growing season
            
        Raises:
            ValueError: If crop_code is not found in database
            
        Example:
            >>> cc = CropCoefficients()
            >>> coeffs = cc.get_coefficients_from_database('ALFP')
            >>> print(f"ALFP coefficients: {coeffs}")
        """
        conn = self.get_db_connection()
        if not conn:
            raise RuntimeError("Could not connect to database")

        try:
            cursor = conn.cursor()
            
            # Query for the specific crop
            query = """
            SELECT period_1, period_2, period_3, period_4, period_5, period_6, period_7, period_8, period_9, period_10,
                   period_11, period_12, period_13, period_14, period_15, period_16, period_17, period_18, period_19, period_20, period_21
            FROM crop_coefficients
            WHERE crop_code = %s
            """

            cursor.execute(query, (crop_code,))
            row = cursor.fetchone()
            
            if row is None:
                # Get available crops for error message
                cursor.execute("SELECT DISTINCT crop_code FROM crop_coefficients ORDER BY crop_code")
                available_crops = [r[0] for r in cursor.fetchall()]
                raise ValueError(f"Crop code '{crop_code}' not found in database. Available crops: {available_crops}")
            
            # Convert tuple to list and return
            return list(row)
            
        except psycopg2.Error as e:
            raise RuntimeError(f"PostgreSQL error: {e}")
        finally:
            conn.close()

    def list_crops_from_database(self) -> List[str]:
        """
        Get a sorted list of all available crop codes from PostgreSQL database.
        
        Returns:
            List[str]: Sorted list of available crop codes
        """
        conn = self.get_db_connection()
        if not conn:
            raise RuntimeError("Could not connect to database")

        try:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT crop_code FROM crop_coefficients ORDER BY crop_code")
            rows = cursor.fetchall()
            return [row[0] for row in rows]
        except psycopg2.Error as e:
            raise RuntimeError(f"PostgreSQL error: {e}")
        finally:
            conn.close()

    def get_crop_info_from_database(self, crop_code: str) -> Dict:
        """
        Get complete information for a specific crop from PostgreSQL database.
        
        Args:
            crop_code (str): The crop code (e.g., 'ALFP', 'BEET', 'CORN')
            
        Returns:
            Dict: Dictionary containing crop information
        """
        conn = self.get_db_connection()
        if not conn:
            raise RuntimeError("Could not connect to database")

        try:
            cursor = conn.cursor(cursor_factory=RealDictCursor)
            cursor.execute("SELECT * FROM crop_coefficients WHERE crop_code = %s", (crop_code,))
            row = cursor.fetchone()
            
            if row is None:
                raise ValueError(f"Crop code '{crop_code}' not found in database")
            
            # Extract coefficients from period columns
            coefficients = []
            for i in range(1, 22):
                coefficients.append(row[f'period_{i}'])
            
            return {
                'crop_code': row['crop_code'],
                'curve_number': row['curve_number'],
                'description': row['description'],
                'coefficients': coefficients
            }
        except psycopg2.Error as e:
            raise RuntimeError(f"PostgreSQL error: {e}")
        finally:
            conn.close()

    # Keep original file-based methods for backward compatibility
    def _load_data(self) -> None:
        """Load and parse the crop coefficients data from file."""
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"Crop coefficients file not found: {self.file_path}")
        
        self.data = {
            'by_curve_number': {},
            'by_crop_code': {}
        }
        
        try:
            with open(self.file_path, 'r', encoding='utf-8') as file:
                lines = file.readlines()
                
            for line_num, line in enumerate(lines, 1):
                line = line.strip()
                
                # Skip empty lines and comment lines
                if not line or line.startswith('AgriMet') or line.startswith('The first'):
                    continue
                
                # Parse data lines that start with a number
                if line and line[0].isdigit():
                    try:
                        # Split the line into parts
                        parts = line.split()
                        
                        if len(parts) < 23:  # Need at least curve_number + 21 coefficients + crop_code
                            print(f"Warning: Line {line_num} has insufficient data, skipping")
                            continue
                        
                        # Extract curve number
                        curve_number = int(parts[0])
                        
                        # Extract 21 coefficient values
                        coefficients = []
                        for i in range(1, 22):  # positions 1-21 (21 values)
                            try:
                                coefficients.append(float(parts[i]))
                            except (ValueError, IndexError):
                                print(f"Warning: Invalid coefficient at position {i} on line {line_num}")
                                coefficients.append(0.0)  # Default value
                        
                        # Extract crop code (should be at position 22)
                        crop_code = parts[22] if len(parts) > 22 else f"CROP_{curve_number}"
                        
                        # Extract description (everything after crop code)
                        description = ' '.join(parts[23:]) if len(parts) > 23 else "No description"
                        
                        # Create crop data entry
                        crop_entry = {
                            'curve_number': curve_number,
                            'coefficients': coefficients,
                            'crop_code': crop_code,
                            'description': description
                        }
                        
                        # Store in both dictionaries
                        self.data['by_curve_number'][curve_number] = crop_entry
                        self.data['by_crop_code'][crop_code] = crop_entry
                        
                    except (ValueError, IndexError) as e:
                        print(f"Warning: Error parsing line {line_num}: {e}")
                        continue
        
        except Exception as e:
            print(f"Error reading crop coefficients file: {e}")
            raise
        
        print(f"Successfully loaded {len(self.data['by_curve_number'])} crop coefficient curves")

    def get_coefficient(self, crop_code: str, period: int) -> float:
        """Get the crop coefficient for a specific crop and time period."""
        if self.data is None:
            # Use database method
            coeffs = self.get_coefficients_from_database(crop_code)
            if not (1 <= period <= 21):
                raise ValueError(f"Period must be between 1 and 21, got {period}")
            return coeffs[period - 1]
        else:
            # Use original file-based method
            if crop_code not in self.data['by_crop_code']:
                available_crops = list(self.data['by_crop_code'].keys())
                raise ValueError(f"Crop code '{crop_code}' not found. Available crops: {available_crops}")
            
            if not (1 <= period <= 21):
                raise ValueError(f"Period must be between 1 and 21, got {period}")
            
            coefficient = self.data['by_crop_code'][crop_code]['coefficients'][period - 1]
            return coefficient

    def get_crop_info(self, crop_code: str) -> Dict:
        """Get complete information for a specific crop."""
        if self.data is None:
            return self.get_crop_info_from_database(crop_code)
        else:
            if crop_code not in self.data['by_crop_code']:
                available_crops = list(self.data['by_crop_code'].keys())
                raise ValueError(f"Crop code '{crop_code}' not found. Available crops: {available_crops}")
            return self.data['by_crop_code'][crop_code].copy()

    def list_crops(self) -> List[str]:
        """Get a sorted list of all available crop codes."""
        if self.data is None:
            return self.list_crops_from_database()
        else:
            return sorted(list(self.data['by_crop_code'].keys()))

    def get_seasonal_coefficients(self, crop_code: str) -> List[float]:
        """Get all 21 seasonal coefficients for a specific crop."""
        if self.data is None:
            return self.get_coefficients_from_database(crop_code)
        else:
            crop_info = self.get_crop_info(crop_code)
            return crop_info['coefficients'].copy()

    def compute_crop_ets(self, hist_station_data, crop_codes):
        """
        Computes daily crop coefficient (Kc) and crop evapotranspiration (ETc) for a given crop and weather station data.
        """
        def to_date(date_str):
            """Convert date string to datetime.date object."""
            if isinstance(date_str, datetime.date):
                return date_str
            return datetime.datetime.strptime(date_str, '%Y-%m-%d').date()

        if not hist_station_data:
            return []
        
        station = hist_station_data[0][0]
        crop_dates = self.get_crop_dates(station)

        results = []
        for row in hist_station_data:
            date_str = row[1]
            etrs = row[3]
            if not date_str or not etrs:
                continue

            crop_result = {}
            date = to_date(date_str)
            
            for crop in crop_codes:
                kc_curve = self.get_coefficients_from_database(crop)

                _crop_dates = crop_dates['crop_dates']
                crop_date = next(filter(lambda x: x['crop_code'] == crop, _crop_dates), None)

                if crop_date != None and crop_date['planting_date'] is not None and crop_date['full_cover_date'] is not None and crop_date['termination_date'] is not None:
                    planting_date = crop_date['planting_date']
                    planting_date = datetime.datetime.strptime(planting_date, '%m/%d').date()
                    
                    full_cover_date = crop_date['full_cover_date']
                    full_cover_date = datetime.datetime.strptime(full_cover_date, '%m/%d').date()
                    termination_date = crop_date['termination_date']
                    termination_date = datetime.datetime.strptime(termination_date, '%m/%d').date()

                    total_days = (termination_date - planting_date).days
                    cover_days = (full_cover_date - planting_date).days
                    term_days = (termination_date - full_cover_date).days
                
                    if date < planting_date or date > termination_date:
                        gs_percent = 0
                    else:
                        if date <= full_cover_date:
                            gs_percent = 100 * (date - planting_date).days / cover_days if cover_days > 0 else 0
                        else:
                            gs_percent = 100 + 100 * (date - full_cover_date).days / term_days if term_days > 0 else 100

                    gs_percent = max(0, min(200, gs_percent))

                    idx_float = gs_percent / 10
                    idx_low = int(idx_float)
                    idx_high = min(idx_low + 1, 20)
                    kc_low = kc_curve[idx_low]
                    kc_high = kc_curve[idx_high]
                    kc = kc_low + (kc_high - kc_low) * (idx_float - idx_low)

                    try:
                        etrs_val = float(etrs)
                    except Exception:
                        continue
                    etc = etrs_val * kc

                    crop_result[crop] = {
                        'Kc': round(kc, 4),
                        'ETc': round(etc, 4)
                    }
                else:
                    crop_result[crop] = {
                        'Kc': None,
                        'ETc': None
                    }

            results.append({date: date_str, 'crop_results':crop_result})

        return results

    # Keep other existing methods unchanged...
    def get_crop_by_curve_number(self, curve_number: int) -> Dict:
        """Get crop information by curve number."""
        if self.data is None:
            raise RuntimeError("Crop coefficient data not loaded")
        
        if curve_number not in self.data['by_curve_number']:
            available_curves = list(self.data['by_curve_number'].keys())
            raise ValueError(f"Curve number {curve_number} not found. Available curves: {available_curves}")
        
        return self.data['by_curve_number'][curve_number].copy()

    def list_curve_numbers(self) -> List[int]:
        """Get a sorted list of all available curve numbers."""
        if self.data is None:
            raise RuntimeError("Crop coefficient data not loaded")
        
        return sorted(list(self.data['by_curve_number'].keys()))

    def search_crops(self, search_term: str, case_sensitive: bool = False) -> List[str]:
        """Search for crops by crop code or description."""
        if self.data is None:
            raise RuntimeError("Crop coefficient data not loaded")
        
        if not case_sensitive:
            search_term = search_term.lower()
        
        matching_crops = []
        
        for crop_code, crop_info in self.data['by_crop_code'].items():
            crop_code_check = crop_code if case_sensitive else crop_code.lower()
            description_check = crop_info['description'] if case_sensitive else crop_info['description'].lower()
            
            if search_term in crop_code_check or search_term in description_check:
                matching_crops.append(crop_code)
        
        return sorted(matching_crops)

    def get_coefficient_range(self, crop_code: str, start_period: int, end_period: int) -> List[float]:
        """Get a range of coefficients for a specific crop."""
        if not (1 <= start_period <= 21) or not (1 <= end_period <= 21):
            raise ValueError("Periods must be between 1 and 21")
        
        if start_period > end_period:
            raise ValueError("Start period must be less than or equal to end period")
        
        if self.data is None:
            coeffs = self.get_coefficients_from_database(crop_code)
            return coeffs[start_period-1:end_period]
        else:
            crop_info = self.get_crop_info(crop_code)
            return crop_info['coefficients'][start_period-1:end_period]

    def reload_data(self, new_file_path: Optional[str] = None) -> None:
        """Reload crop coefficient data from file."""
        if new_file_path:
            self.file_path = new_file_path
        
        self._load_data()

    def get_crop_dates(self, station):
        """Retrieves the planting_date, full_cover, and termination_date for the given crop and station."""
        try:
            url = f"https://www.usbr.gov/pn/agrimet/chart/{station}ch.txt"

            response = requests.get(url)
            response.raise_for_status()
            content = response.text

            # Split the content into lines and filter out comment lines (starting with #)
            data = [line for line in content.splitlines() if line.strip() and not line.strip().startswith('#')]

            data = data[12:]  # Skip the header line s
            # Extract every other line, starting with the first
            data = data[::2]  # each line is a crop

            # Split each line using '*' as a delimiter and strip whitespace from each part
            data = [line.split('*') for line in data]
            data = [line[1:] for line in data]

            _data = []
            for line in data:
                line = ' '.join(line).strip()
                _data.append(line.split())
            
            crop_codes = [row[0] for row in _data]
            crop_dates = [{'crop_code': row[0], 'planting_date': row[1], 'full_cover_date': row[7], 'termination_date': row[8]} for row in _data]
            return { 'crop_codes': crop_codes, 'crop_dates': crop_dates }

        except Exception as e:
            return None

    def __len__(self) -> int:
        """Return the number of crop coefficient curves loaded."""
        if self.data is None:
            try:
                crops = self.list_crops_from_database()
                return len(crops)
            except:
                return 0
        return len(self.data['by_crop_code'])
    
    def __contains__(self, crop_code: str) -> bool:
        """Check if a crop code exists in the loaded data."""
        if self.data is None:
            try:
                self.get_coefficients_from_database(crop_code)
                return True
            except:
                return False
        return crop_code in self.data['by_crop_code']
    
    def __getitem__(self, crop_code: str) -> Dict:
        """Allow dictionary-style access to crop information."""
        return self.get_crop_info(crop_code)
    
    def __repr__(self) -> str:
        """Return a string representation of the CropCoefficients object."""
        num_crops = len(self) if self.data else 0
        return f"CropCoefficients(crops_loaded={num_crops})"


# Example usage and testing
if __name__ == "__main__":
    try:
        # Initialize the crop coefficients (using database by default)
        cc = CropCoefficients()
        
        # Load from database
        alfp_coeffs = cc.get_coefficients_from_database('ALFP')
        print(f"ALFP coefficients from database: {alfp_coeffs}")
        
        # Print some basic information
        print(f"Loaded crop coefficients: {cc}")
        print(f"Number of crops: {len(cc)}")
        
        # List some crops
        crops = cc.list_crops()
        print(f"First 10 crops: {crops[:10]}")
        
        # Get coefficient for alfalfa mid-season
        if 'ALFP' in cc:
            alfp_coeff = cc.get_coefficient('ALFP', 10)
            print(f"ALFP mid-season coefficient: {alfp_coeff}")
            
            # Get full alfalfa info
            alfp_info = cc['ALFP']  # Using dictionary-style access
            print(f"ALFP description: {alfp_info['description']}")
        
    except Exception as e:
        print(f"Error: {e}")
        print("Please ensure the PostgreSQL database is accessible and contains crop coefficient data.")
