import asyncio
import os
from dotenv import load_dotenv
from src.core.logging_config import get_logger, setup_logging
import time
import uuid
import json
from datetime import datetime
from typing import Any, Dict, List

import pandas as pd
import requests
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.db.database import AsyncSessionLocal
from src.models import Department, Employee, Grade, LegalEmployer, Location

# Load environment variables from .env file
load_dotenv()

# Initialize logging system
setup_logging(log_level="DEBUG")

# Add script-specific file logging
def setup_script_logging():
    """Setup dedicated file logging for employee sync script"""
    import logging.handlers
    from datetime import datetime
    from pathlib import Path

    # Create timestamp for log filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"employee_syncup_{timestamp}.log"
    log_dir = Path("logs") / "oracle_syncup_log"
    log_dir.mkdir(parents=True, exist_ok=True)  # Create directory if it doesn't exist
    log_path = log_dir / log_filename

    # Create the script-specific logger
    script_logger = logging.getLogger("scripts.oracle_dumps")

    # Create dedicated file handler for this script
    script_file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=50 * 1024 * 1024,  # 50MB
        backupCount=3,
        encoding="utf-8",
    )
    script_file_handler.setLevel(logging.DEBUG)

    # Create formatter for script logs
    script_formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%H:%M:%S",
    )
    script_file_handler.setFormatter(script_formatter)

    # Add the handler to the script logger
    script_logger.addHandler(script_file_handler)

    # Log the startup message
    script_logger.info("="*60)
    script_logger.info("🚀 EMPLOYEE ORACLE SYNC SCRIPT STARTED")
    script_logger.info(f"📁 Log file: {log_path.absolute()}")
    script_logger.info(f"⏰ Started at: {datetime.now().isoformat()}")
    script_logger.info("="*60)

    return script_logger, log_path

# Setup script logging
logger, script_log_path = setup_script_logging()
settings = get_settings()

oracle_username = settings.oracle_username
oracle_password = settings.oracle_password
# Start code Data Fetch from API



async def get_admin_employee_id(session: AsyncSession) -> uuid.UUID:
    """Fetches the employee ID for the admin user from SUPERADMIN_EMAIL env variable."""
    import os
    admin_email = os.getenv("SUPERADMIN_EMAIL")
    if not admin_email:
        raise ValueError("SUPERADMIN_EMAIL environment variable not set.")
    
    result = await session.execute(
        select(Employee.id).where(Employee.email == admin_email)
    )
    admin_id = result.scalar_one_or_none()
    if not admin_id:
        raise ValueError(f"Admin user with email '{admin_email}' not found in the database.")
    logger.info(f"Found admin user ID: {admin_id} for email: {admin_email}")
    return admin_id


async def get_department_map(session: AsyncSession) -> dict[str, uuid.UUID]:
    """Fetches a mapping of DepartmentName to department ID."""
    result = await session.execute(select(Department.name, Department.id))
    department_map = {name: dept_id for name, dept_id in result.all()}
    if not department_map:
        logger.warning("No departments found in the database.")
    logger.info(f"Fetched {len(department_map)} departments.")
    return department_map


async def get_grade_map(session: AsyncSession) -> dict[str, uuid.UUID]:
    """Fetches a mapping of GradeCode to grade ID."""
    result = await session.execute(select(Grade.code, Grade.id))
    grade_map = {code: grade_id for code, grade_id in result.all()}
    if not grade_map:
        logger.warning("No grades found in the database.")
    logger.info(f"Fetched {len(grade_map)} grades.")
    return grade_map


async def get_location_map(session: AsyncSession) -> dict[str, uuid.UUID]:
    """Fetches a mapping of LocationCode to location ID."""
    result = await session.execute(select(Location.location_code, Location.id))
    location_map = {location_code: loc_id for location_code, loc_id in result.all()}
    if not location_map:
        logger.warning("No locations found in the database.")
    logger.info(f"Fetched {len(location_map)} locations.")
    return location_map


async def get_legal_employer_map(session: AsyncSession) -> dict[str, uuid.UUID]:
    """Fetches a mapping of LegalEmployerName to legal employer ID."""
    result = await session.execute(select(LegalEmployer.name, LegalEmployer.id))
    legal_employer_map = {name: le_id for name, le_id in result.all()}
    if not legal_employer_map:
        logger.warning("No legal employers found in the database.")
    logger.info(f"Fetched {len(legal_employer_map)} legal employers.")
    return legal_employer_map


async def get_manager_map(session: AsyncSession) -> dict[str, uuid.UUID]:
    """Fetches a mapping of employee_id (PersonNumber) to employee UUID for managers."""
    result = await session.execute(select(Employee.employee_id, Employee.id))
    manager_map = {employee_id: emp_id for employee_id, emp_id in result.all()}

    if not manager_map:
        logger.warning("No employees found for manager mapping.")
    logger.info(f"Fetched {len(manager_map)} employees for manager mapping.")
    return manager_map




class OracleHCMDataFetcher:
    def __init__(
        self, base_url: str, auth_token: str = None, username: str = None, password: str = None
    ):
        """
        Initialize the Oracle HCM Data Fetcher

        Args:
            base_url: Base URL for Oracle HCM API
            auth_token: Bearer token for authentication (optional)
            username: Username for basic auth (optional)
            password: Password for basic auth (optional)
        """
        self.base_url = base_url
        self.session = requests.Session()

        # Set up authentication
        if auth_token:
            self.session.headers.update(
                {"Authorization": f"Bearer {auth_token}", "Content-Type": "application/json"}
            )
        elif username and password:
            self.session.auth = (username, password)
            self.session.headers.update({"Content-Type": "application/json"})
        else:
            print("Warning: No authentication provided. You may need to set credentials.")

    def fetch_all_data(self, batch_size: int = 100) -> pd.DataFrame:
        """
        Fetch worker data from the Oracle HCM API and return as DataFrame
        """

        logger.info("Fetching data from oracle pulic workers")

        df = pd.DataFrame()

        offset = 0
        limit = 100
        count = limit
        r = 0

        while count == limit :
            try:
                logger.info(f"Fetching data for employee: {offset} - {offset + limit}")
                # make sure you're requesting correct URL with offset
                hcm_url = f"{self.base_url}?expand=assignments.managers,phones,photos,otherCommunicationAccounts&orderBy=PersonId&limit={limit}&offset={offset}&totalResults=true"
                response = self.session.get(hcm_url)
                logger.info(f"API call response: {response.status_code}")
                response.raise_for_status()
                response_data = response.json()

                count = response_data.get("count", 0)
                items = response_data.get("items", [])
                if not items:
                    break

                # Flatten each item. nested lists will remain as lists in the columns.
                batch_df = pd.json_normalize(items, sep='_')

                # Append to main df
                df = pd.concat([df, batch_df], ignore_index=True)

                # advance pagination
                offset += limit

            except Exception as e:
                logger.exception("Error fetching or processing HCM page: %s", e)
                break

            r+=1

        logger.info(f"Successfully fetched {len(df)} records from Oracle HCM API")

        # Check if the values in 'PersonId' and 'PersonNumber' is unique 
        if not df.empty:
            # Check for duplicate PersonId values
            if 'PersonId' in df.columns:
                duplicate_person_ids = df[df.duplicated('PersonId', keep=False)]
                if not duplicate_person_ids.empty:
                    logger.warning(f"Found {len(duplicate_person_ids)} duplicate PersonId values:")
                    for _, row in duplicate_person_ids.iterrows():
                        logger.warning(f"  Duplicate PersonId: {row['PersonId']}")
                else:
                    logger.info("All PersonId values are unique")
            
            # Check for duplicate PersonNumber values
            if 'PersonNumber' in df.columns:
                duplicate_person_numbers = df[df.duplicated('PersonNumber', keep=False)]
                if not duplicate_person_numbers.empty:
                    logger.warning(f"Found {len(duplicate_person_numbers)} duplicate PersonNumber values:")
                    for _, row in duplicate_person_numbers.iterrows():
                        logger.warning(f"  Duplicate PersonNumber: {row['PersonNumber']}")
                else:
                    logger.info("All PersonNumber values are unique")

        return df

    def flatten_nested_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Flatten nested DataFrame columns using dot notation
        
        Args:
            df: DataFrame with nested data structures
            
        Returns:
            pd.DataFrame: Flattened DataFrame with dot-separated column names
        """
        if df.empty:
            logger.warning("DataFrame is empty, nothing to flatten")
            return df
        
        logger.info("Starting to flatten nested data structures")
        
        # Convert DataFrame to list of records for easier processing
        records = df.to_dict('records')
        flattened_records = []
        
        for record in records:
            flattened_record = self._flatten_dict(record, parent_key='', sep='.')
            flattened_records.append(flattened_record)
        
        # Create new DataFrame from flattened records
        flattened_df = pd.DataFrame(flattened_records)
        
        logger.info(f"Flattening complete. Original columns: {len(df.columns)}, Flattened columns: {len(flattened_df.columns)}")
        logger.info(f"Sample flattened columns: {list(flattened_df.columns)[:10]}")  # Show first 10 columns
        
        return flattened_df
    
    def _flatten_dict(self, d, parent_key='', sep='.'):
        """
        Recursively flatten a nested dictionary
        
        Args:
            d: Dictionary to flatten
            parent_key: Parent key for nested structure
            sep: Separator to use between keys
            
        Returns:
            dict: Flattened dictionary
        """
        items = []
        
        for k, v in d.items():
            # Skip 'links' fields as they're not needed
            if k == 'links':
                continue
                
            new_key = f"{parent_key}{sep}{k}" if parent_key else k
            
            if isinstance(v, dict):
                # Recursively flatten nested dictionaries
                items.extend(self._flatten_dict(v, new_key, sep=sep).items())
            elif isinstance(v, list):
                # Handle lists - flatten each item in the list
                if v:  # Only process non-empty lists
                    # Special handling for assignments list - select latest by StartDate
                    if new_key == 'assignments' and isinstance(v[0], dict) and 'StartDate' in str(v):
                        latest_assignment = self._get_latest_assignment(v)
                        if latest_assignment:
                            list_key = f"{new_key}.0"  # Always use .0 for the latest assignment
                            items.extend(self._flatten_dict(latest_assignment, list_key, sep=sep).items())
                    # Special handling for managers list - prioritize LINE_MANAGER
                    elif 'managers' in new_key and isinstance(v[0], dict) and 'ManagerType' in str(v):
                        prioritized_managers = self._prioritize_managers(v)
                        for i, item in enumerate(prioritized_managers):
                            if isinstance(item, dict):
                                list_key = f"{new_key}.{i}"
                                items.extend(self._flatten_dict(item, list_key, sep=sep).items())
                    # Special handling for phones list - prioritize Primary and WM type
                    elif new_key == 'phones' and isinstance(v[0], dict):
                        prioritized_phones = self._prioritize_phones(v)
                        for i, item in enumerate(prioritized_phones):
                            if isinstance(item, dict):
                                list_key = f"{new_key}.{i}"
                                items.extend(self._flatten_dict(item, list_key, sep=sep).items())
                    else:
                        # Regular list processing
                        for i, item in enumerate(v):
                            if isinstance(item, dict):
                                # For list of dictionaries, use index in the key
                                list_key = f"{new_key}.{i}"
                                items.extend(self._flatten_dict(item, list_key, sep=sep).items())
                            else:
                                # For list of primitives, store as indexed keys
                                items.append((f"{new_key}.{i}", item))
                else:
                    # Empty list - store as None
                    items.append((new_key, None))
            else:
                # Primitive values
                items.append((new_key, v))
        
        return dict(items)

    def _prioritize_managers(self, managers_list):
        """
        Prioritize managers list to put LINE_MANAGER first

        Args:
            managers_list: List of manager dictionaries

        Returns:
            list: Reordered managers list with LINE_MANAGER first
        """
        if not managers_list:
            return managers_list

        line_managers = []
        other_managers = []

        for manager in managers_list:
            if isinstance(manager, dict) and manager.get('ManagerType') == 'LINE_MANAGER':
                line_managers.append(manager)
            else:
                other_managers.append(manager)

        # Put LINE_MANAGER first, then others
        prioritized = line_managers + other_managers

        if line_managers:
            logger.info(f"Prioritized LINE_MANAGER: {line_managers[0].get('DisplayName', 'Unknown')} over {len(other_managers)} other managers")

        return prioritized

    def _prioritize_phones(self, phones_list):
        """
        Prioritize phones list to put Primary or Work Mobile (WM) first

        Args:
            phones_list: List of phone dictionaries

        Returns:
            list: Reordered phones list
        """
        if not phones_list:
            return phones_list

        primary_phones = []
        wm_phones = []
        other_phones = []

        for phone in phones_list:
            if not isinstance(phone, dict):
                other_phones.append(phone)
                continue
            
            if phone.get('PrimaryFlag') is True:
                primary_phones.append(phone)
            elif phone.get('PhoneType') == 'WM':
                wm_phones.append(phone)
            else:
                other_phones.append(phone)

        # Priority: Primary > Work Mobile > Others
        prioritized = primary_phones + wm_phones + other_phones
        
        # Deduplicate while preserving order
        unique_prioritized = []
        seen_ids = set()
        for p in prioritized:
            if isinstance(p, dict) and 'PhoneId' in p:
                if p['PhoneId'] not in seen_ids:
                    unique_prioritized.append(p)
                    seen_ids.add(p['PhoneId'])
            else:
                unique_prioritized.append(p)

        if primary_phones:
            logger.info(f"Prioritized Primary phone: {primary_phones[0].get('PhoneNumber', 'Unknown')}")
        elif wm_phones:
            logger.info(f"Prioritized Work Mobile phone: {wm_phones[0].get('PhoneNumber', 'Unknown')}")

        return unique_prioritized

    def _get_latest_assignment(self, assignments_list):
        """
        Get the latest assignment based on StartDate

        Args:
            assignments_list: List of assignment dictionaries

        Returns:
            dict: Latest assignment by StartDate, or None if no valid assignments
        """
        if not assignments_list:
            return None

        valid_assignments = []

        for assignment in assignments_list:
            if isinstance(assignment, dict) and 'StartDate' in assignment:
                try:
                    # Parse the StartDate
                    start_date = pd.to_datetime(assignment['StartDate'])
                    if pd.notna(start_date):
                        valid_assignments.append((start_date, assignment))
                except (ValueError, TypeError):
                    # Skip assignments with invalid dates
                    continue

        if not valid_assignments:
            # If no valid dates, return the first assignment
            return assignments_list[0] if assignments_list else None

        # Sort by date (newest first) and return the latest assignment
        valid_assignments.sort(key=lambda x: x[0], reverse=True)
        latest_assignment = valid_assignments[0][1]

        logger.info(f"Selected latest assignment from {len(assignments_list)} assignments: StartDate {latest_assignment.get('StartDate', 'Unknown')}")

        return latest_assignment

    def clean_dataframe_for_employee_mapping(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Clean DataFrame to keep only the fields needed for employee mapping
        
        Args:
            df: Flattened DataFrame from Oracle HCM API
            
        Returns:
            pd.DataFrame: Cleaned DataFrame with only required columns
        """
        if df.empty:
            logger.warning("DataFrame is empty, nothing to clean")
            return df
        
        logger.info("Starting DataFrame cleanup for employee mapping")
        
        # Define the mapping from flattened columns to required fields
        required_columns_mapping = {
            # Basic employee info
            'PersonNumber': 'PersonNumber',  # maps to employee_id
            'PersonId': 'PersonId',  # maps to employee_number
            'Title': 'Title',  # maps to title
            'FirstName': 'FirstName',  # maps to first_name
            'MiddleNames': 'MiddleNames',  # maps to middle_name
            'LastName': 'LastName',  # maps to last_name
            'Suffix': 'Suffix',  # maps to suffix
            'KnownAs': 'KnownAs',  # maps to preferred_name
            'WorkEmail': 'WorkEmail',  # maps to email
            'Username': 'Username',  # maps to username
            
            # Phone info (from phones array - we'll take the first/primary phone)
            'phones.0.PhoneNumber': 'PhoneNumber',  # maps to phone
            'phones.0.CountryCodeNumber': 'CountryCodeNumber',
            'phones.0.AreaCode': 'AreaCode',
            'phones.0.Extension': 'Extension',
            
            # Assignment info (from assignments array - we'll take the first/primary assignment)
            'assignments.0.StartDate': 'StartDate',  # maps to date_joined
            'assignments.0.DepartmentName': 'DepartmentName',  # maps to department_id lookup
            'assignments.0.GradeCode': 'GradeCode',  # maps to grade_id lookup
            'assignments.0.LocationCode': 'LocationCode',  # maps to base_location_id/work_location_id lookup
            'assignments.0.LegalEmployerName': 'LegalEmployerName',  # maps to legal_employer_id lookup
            'assignments.0.JobName': 'JobName',  # maps to job_title
            
            # Manager info (from assignments.managers array - we'll take LINE_MANAGER type)
            'assignments.0.managers.0.ManagerPersonNumber': 'ManagerPersonNumber',  # maps to manager_l1_id lookup (primary key)
            'assignments.0.managers.0.DisplayName': 'ManagerName',  # maps to manager name (for logging)
            'assignments.0.managers.0.ManagerType': 'ManagerType',
            'assignments.0.managers.0.WorkEmail': 'ManagerEmail',
        }
        
        # Find all available columns that match our requirements
        available_columns = []
        column_mapping = {}
        
        for required_col, mapped_name in required_columns_mapping.items():
            if required_col in df.columns:
                available_columns.append(required_col)
                column_mapping[required_col] = mapped_name
            else:
                logger.warning(f"Required column '{required_col}' not found in DataFrame")
        
        # Also check for alternative phone columns if primary phone not found
        phone_alternatives = [
            'phones.0.PhoneNumber', 'phones.1.PhoneNumber', 'phones.2.PhoneNumber'
        ]
        if not any(col in df.columns for col in phone_alternatives):
            logger.warning("No phone columns found in any phone array index")
        
        # Enhanced manager selection logic - prioritize LINE_MANAGER type first
        manager_found = False
        line_manager_col = None
        line_manager_type_col = None
        fallback_manager_col = None

        # First pass: Look for LINE_MANAGER type across all manager entries
        for i in range(3):  # Check first 3 managers
            manager_col = f'assignments.0.managers.{i}.DisplayName'
            manager_type_col = f'assignments.0.managers.{i}.ManagerType'

            if manager_col in df.columns and manager_type_col in df.columns:
                # Check if any employee has LINE_MANAGER for this position
                line_manager_mask = df[manager_type_col] == 'LINE_MANAGER'
                if line_manager_mask.any():
                    line_manager_col = manager_col
                    line_manager_type_col = manager_type_col
                    manager_found = True
                    logger.info(f"Found LINE_MANAGER type at position {i}: {manager_col}")
                    break
                elif fallback_manager_col is None:
                    # Store first available manager as fallback
                    fallback_manager_col = manager_col

        # Use LINE_MANAGER if found, otherwise fallback to first available
        if manager_found and line_manager_col:
            available_columns.append(line_manager_col)
            column_mapping[line_manager_col] = 'ManagerName'
            available_columns.append(line_manager_type_col)
            column_mapping[line_manager_type_col] = 'ManagerType'
            logger.info(f"Using LINE_MANAGER column: {line_manager_col}")
        elif fallback_manager_col:
            available_columns.append(fallback_manager_col)
            column_mapping[fallback_manager_col] = 'ManagerName'
            logger.warning(f"No LINE_MANAGER found, using fallback: {fallback_manager_col}")
        else:
            logger.warning("No manager columns found in the data")
        
        # Remove duplicates from available_columns to avoid duplicate column names
        available_columns = list(dict.fromkeys(available_columns))  # Remove duplicates while preserving order
        
        # Create cleaned DataFrame with only required columns
        cleaned_df = df[available_columns].copy()
        
        # Rename columns to more readable names, handling duplicates
        final_column_mapping = {}
        column_counts = {}
        
        for old_col, new_col in column_mapping.items():
            if old_col in available_columns:
                if new_col in column_counts:
                    column_counts[new_col] += 1
                    # Add suffix to duplicate column names
                    final_column_mapping[old_col] = f"{new_col}_{column_counts[new_col]}"
                else:
                    column_counts[new_col] = 0
                    final_column_mapping[old_col] = new_col
        
        cleaned_df = cleaned_df.rename(columns=final_column_mapping)
        
        logger.info(f"DataFrame cleanup complete. Original columns: {len(df.columns)}, Cleaned columns: {len(cleaned_df.columns)}")
        logger.info(f"Cleaned columns: {list(cleaned_df.columns)}")
        
        return cleaned_df

    def prepare_employee_data_for_upsert(self, cleaned_df: pd.DataFrame) -> pd.DataFrame:
        """
        Prepare employee data from cleaned DataFrame for database upsert
        
        Args:
            cleaned_df: Cleaned DataFrame with only required columns
            
        Returns:
            pd.DataFrame: DataFrame with columns mapped to employee model fields
        """
        if cleaned_df.empty:
            logger.warning("Cleaned DataFrame is empty, nothing to prepare")
            return cleaned_df
        
        logger.info("Starting to prepare employee data for upsert")
        
        # Create a copy to avoid modifying the original
        prepared_df = cleaned_df.copy()
        
        # Map and transform columns to match employee model fields
        column_transformations = {
            # Direct mappings
            'PersonNumber': 'employee_id',
            'PersonId': 'employee_number', 
            'Title': 'title',
            'FirstName': 'first_name',
            'MiddleNames': 'middle_name',
            'LastName': 'last_name',
            'Suffix': 'suffix',
            'KnownAs': 'preferred_name',
            'WorkEmail': 'email',
            'Username': 'username',
            'PhoneNumber': 'oracle_raw_phone',  # Temporarily store to process later
            'CountryCodeNumber': 'oracle_country_code',
            'StartDate': 'date_joined',
            'DepartmentName': 'department_name',  # Will need lookup
            'GradeCode': 'grade_code',  # Will need lookup
            'LocationCode': 'location_code',  # Will need lookup
            'LegalEmployerName': 'legal_employer_name',  # Will need lookup
            'JobName': 'job_title',
            'ManagerPersonNumber': 'manager_person_number',  # Will need lookup (primary key)
            'ManagerName': 'manager_name'  # For logging only
        }
        
        # Rename columns that exist in the DataFrame
        existing_renames = {}
        for old_col, new_col in column_transformations.items():
            if old_col in prepared_df.columns:
                existing_renames[old_col] = new_col
            else:
                logger.warning(f"Column '{old_col}' not found in cleaned DataFrame")
        
        prepared_df = prepared_df.rename(columns=existing_renames)
        
        # Logic to combine CountryCode and PhoneNumber (REFINED: Return only raw phone per user request)
        logger.info("Formatting phone numbers")
        
        # Diagnostic logging
        if 'oracle_raw_phone' in prepared_df.columns:
            non_null_phones = prepared_df['oracle_raw_phone'].count()
            logger.info(f"Found {non_null_phones} non-null raw phone numbers")
            if non_null_phones > 0:
                sample_phone = prepared_df[prepared_df['oracle_raw_phone'].notna()]['oracle_raw_phone'].iloc[0]
                logger.debug(f"Sample raw phone: {sample_phone}")
        else:
            logger.error("CRITICAL: 'oracle_raw_phone' column missing from prepared_df!")

        def format_phone(row):
            phone_num = row.get('oracle_raw_phone')
            
            if pd.isna(phone_num) or not phone_num:
                return None
            
            # Return only the raw phone number as per user request
            return str(phone_num).strip()

        prepared_df['phone'] = prepared_df.apply(format_phone, axis=1)
        prepared_df['mobile'] = prepared_df['phone'] # Populating both as requested
        
        # Log results of formatting
        non_null_formatted = prepared_df['phone'].count()
        logger.info(f"Successfully processed {non_null_formatted} phone numbers")

        # Add default/computed columns that are required for employee model
        logger.info("Adding default and computed columns")
        
        # Personal info defaults
        prepared_df['personal_email'] = None
        # prepared_df['mobile'] = None # Already populated above
        prepared_df['emergency_contact_name'] = None
        prepared_df['emergency_contact_phone'] = None
        prepared_df['emergency_contact_relation'] = None
        
        # Authentication defaults
        prepared_df['password_hash'] = None
        prepared_df['is_password_set'] = False
        prepared_df['password_reset_token'] = None
        prepared_df['password_reset_expires'] = None
        prepared_df['last_login'] = None
        prepared_df['login_attempts'] = 0
        prepared_df['is_locked'] = False
        
        # Demographics defaults
        prepared_df['date_of_birth'] = None
        prepared_df['gender'] = None
        prepared_df['marital_status'] = None
        prepared_df['nationality'] = None
        
        # Employment info defaults/computations
        prepared_df['date_of_confirmation'] = None
        prepared_df['employment_type'] = 'FULL_TIME'
        prepared_df['status'] = 'ACTIVE'
        prepared_df['termination_date'] = None
        prepared_df['termination_reason'] = None
        prepared_df['notice_period_days'] = 30
        
        # Foreign key placeholders (will need actual lookups)
        prepared_df['department_id'] = None  # Lookup from department_name
        prepared_df['grade_id'] = None  # Lookup from grade_code
        prepared_df['base_location_id'] = None  # Lookup from location_code
        prepared_df['work_location_id'] = None  # Same as base_location_id
        prepared_df['legal_employer_id'] = None  # Lookup from legal_employer_name
        prepared_df['manager_l1_id'] = None  # Lookup from manager_name
        
        # Project and reporting defaults
        prepared_df['current_project_id'] = None
        prepared_df['manager_l2_id'] = None
        prepared_df['hr_partner_id'] = None
        
        # Job info defaults
        prepared_df['job_description'] = None
        prepared_df['skills'] = None
        prepared_df['certifications'] = None
        
        # Work arrangement defaults
        prepared_df['is_remote_eligible'] = False
        prepared_df['work_from_home_days'] = 0
        
        # System flags
        prepared_df['is_active'] = True
        prepared_df['is_admin'] = False
        prepared_df['is_hr'] = False
        prepared_df['is_manager'] = False
        prepared_df['is_finance'] = False
        prepared_df['is_system_user'] = True
        
        # Profile defaults
        prepared_df['bio'] = None
        prepared_df['profile_picture_url'] = None
        prepared_df['linkedin_url'] = None
        
        # Audit fields (will be set during actual insert)
        prepared_df['created_by'] = None  # Will be set to admin_id during insert
        prepared_df['created_at'] = None  # Will be set during insert
        prepared_df['updated_at'] = None  # Will be set during insert
        
        # Data type conversions and validations
        logger.info("Performing data type conversions and validations")
        
        # Convert date columns
        date_columns = ['date_joined', 'date_of_birth', 'date_of_confirmation', 'termination_date']
        for col in date_columns:
            if col in prepared_df.columns:
                prepared_df[col] = pd.to_datetime(prepared_df[col], errors='coerce')
        
        # Clean string columns (strip whitespace and handle NaN)
        string_columns = [
            'employee_id', 'employee_number', 'title', 'first_name', 'middle_name',
            'last_name', 'suffix', 'preferred_name', 'email', 'username', 'phone',
            'department_name', 'grade_code', 'location_code', 'legal_employer_name',
            'job_title', 'manager_person_number', 'manager_name'
        ]
        
        for col in string_columns:
            if col in prepared_df.columns:
                try:
                    # Check if column contains arrays or lists, convert them to string representation
                    if prepared_df[col].dtype == 'object':
                        # Handle arrays/lists by converting to string
                        prepared_df[col] = prepared_df[col].apply(
                            lambda x: str(x) if x is not None else None
                        )
                    
                    # Convert to string and strip whitespace
                    prepared_df[col] = prepared_df[col].astype(str).str.strip()
                    # Replace 'nan' string with None, and handle invalid email values
                    if col == 'email':
                        prepared_df[col] = prepared_df[col].replace(['nan', 'None', '', 'none', 'null', 'NULL'], None)
                    else:
                        prepared_df[col] = prepared_df[col].replace(['nan', 'None', ''], None)
                    
                except Exception as e:
                    logger.warning(f"Error processing string column '{col}': {e}")
                    # Fallback: just convert to string without stripping
                    try:
                        prepared_df[col] = prepared_df[col].apply(lambda x: str(x) if x is not None else None)
                    except Exception as e2:
                        logger.error(f"Failed to process column '{col}': {e2}")
                        # Keep original data if all else fails
                        pass
        
        # Validate required fields
        required_fields = ['employee_id', 'employee_number', 'first_name', 'last_name', 'email', 'username']
        missing_required = []

        for field in required_fields:
            if field not in prepared_df.columns:
                missing_required.append(field)
            elif prepared_df[field].isna().all():
                logger.warning(f"All values in required field '{field}' are null")

        if missing_required:
            logger.error(f"Missing required fields: {missing_required}")

        # Filter out employees with invalid emails to prevent constraint violations
        initial_count = len(prepared_df)

        print("\n" + "="*80)
        print("FILTERING EMPLOYEES WITH INVALID EMAILS")
        print("="*80)

        # Check for employees with None/NaN emails
        null_email_mask = prepared_df['email'].isna()
        if null_email_mask.any():
            null_employees = prepared_df[null_email_mask]
            print(f"\nEMPLOYEES WITH NULL/MISSING EMAILS ({null_email_mask.sum()} employees):")
            for _, emp in null_employees.iterrows():
                print(f"   Employee Code: {emp['employee_id']} | Name: {emp['first_name']} {emp['last_name']} | Email: NULL/MISSING")

        # Remove rows where email is None or invalid
        prepared_df = prepared_df.dropna(subset=['email'])

        # Check for employees with invalid email values
        invalid_email_mask = prepared_df['email'].str.lower().isin(['none', 'null', 'nan', '', 'none@none.com'])
        if invalid_email_mask.any():
            invalid_employees = prepared_df[invalid_email_mask]
            print(f"\nEMPLOYEES WITH INVALID EMAIL VALUES ({invalid_email_mask.sum()} employees):")
            for _, emp in invalid_employees.iterrows():
                print(f"   Employee Code: {emp['employee_id']} | Name: {emp['first_name']} {emp['last_name']} | Email: '{emp['email']}'")

            prepared_df = prepared_df[~invalid_email_mask]

        final_count = len(prepared_df)
        total_filtered = initial_count - final_count

        if total_filtered > 0:
            print(f"\nFILTERING SUMMARY:")
            print(f"   - Total employees before filtering: {initial_count}")
            print(f"   - Employees filtered out: {total_filtered}")
            print(f"   - Valid employees remaining: {final_count}")
            print("="*80 + "\n")
            logger.warning(f"Filtered out {total_filtered} employees due to invalid emails")
        else:
            print(f"\nALL EMPLOYEES HAVE VALID EMAILS!")
            print(f"   - Total employees: {final_count}")
            print("="*80 + "\n")
        
        logger.info(f"Employee data preparation complete. Final columns: {len(prepared_df.columns)}")
        logger.info(f"Prepared {len(prepared_df)} employee records")
        
        return prepared_df

    def populate_foreign_keys_and_audit_fields(self, prepared_df: pd.DataFrame, lookup_maps: Dict[str, Any] = None) -> pd.DataFrame:
        """
        Populate foreign key fields and audit fields by fetching lookup maps from database
        
        Args:
            prepared_df: DataFrame with employee data prepared for upsert
            lookup_maps: Optional pre-fetched lookup maps to avoid multiple async calls
            
        Returns:
            pd.DataFrame: DataFrame with foreign keys and audit fields populated
        """
        if prepared_df.empty:
            logger.warning("Prepared DataFrame is empty, nothing to populate")
            return prepared_df
        
        logger.info("Starting to populate foreign keys and audit fields")
        
        # Create a copy to avoid modifying the original
        final_df = prepared_df.copy()
        
        if lookup_maps is None:
            async def fetch_lookup_maps():
                async with AsyncSessionLocal() as session:
                    try:
                        logger.info("Fetching lookup maps from database")
                        
                        # Fetch all lookup maps
                        admin_id = await get_admin_employee_id(session)
                        department_map = await get_department_map(session)
                        grade_map = await get_grade_map(session)
                        location_map = await get_location_map(session)
                        legal_employer_map = await get_legal_employer_map(session)
                        manager_map = await get_manager_map(session)
                        
                        return admin_id, department_map, grade_map, location_map, legal_employer_map, manager_map
                    except Exception as e:
                        logger.error(f"Error fetching lookup maps: {e}")
                        raise
            
            # Run the async database operations synchronously
            admin_id, department_map, grade_map, location_map, legal_employer_map, manager_map = asyncio.run(fetch_lookup_maps())
        else:
            # Use pre-fetched lookup maps
            admin_id = lookup_maps['admin_id']
            department_map = lookup_maps['department_map']
            grade_map = lookup_maps['grade_map']
            location_map = lookup_maps['location_map']
            legal_employer_map = lookup_maps['legal_employer_map']
            manager_map = lookup_maps['manager_map']
        
        logger.info("Successfully fetched all lookup maps")
        
        # Populate audit fields (same for all records)
        final_df['created_by'] = admin_id
        final_df['created_at'] = datetime.utcnow()
        final_df['updated_at'] = datetime.utcnow()
        
        # Populate foreign key fields using lookup maps
        logger.info("Populating foreign key fields using lookup maps")
        
        # Department ID lookup
        if 'department_name' in final_df.columns:
            final_df['department_id'] = final_df['department_name'].apply(
                lambda x: department_map.get(str(x).strip()) if pd.notna(x) else None
            )
            # Log missing departments
            missing_depts = final_df[
                (final_df['department_name'].notna()) & 
                (final_df['department_id'].isna())
            ]['department_name'].unique()
            if len(missing_depts) > 0:
                logger.warning(f"Departments not found in database: {list(missing_depts)}")
        
        # Grade ID lookup
        if 'grade_code' in final_df.columns:
            final_df['grade_id'] = final_df['grade_code'].apply(
                lambda x: grade_map.get(str(x).strip()) if pd.notna(x) else None
            )
            # Log missing grades
            missing_grades = final_df[
                (final_df['grade_code'].notna()) & 
                (final_df['grade_id'].isna())
            ]['grade_code'].unique()
            if len(missing_grades) > 0:
                logger.warning(f"Grade codes not found in database: {list(missing_grades)}")
        
        # Location ID lookup (for both base_location_id and work_location_id)
        if 'location_code' in final_df.columns:
            final_df['base_location_id'] = final_df['location_code'].apply(
                lambda x: location_map.get(str(x).strip()) if pd.notna(x) else None
            )
            # Set work_location_id same as base_location_id
            final_df['work_location_id'] = final_df['base_location_id']
            
            # Log missing locations
            missing_locations = final_df[
                (final_df['location_code'].notna()) & 
                (final_df['base_location_id'].isna())
            ]['location_code'].unique()
            if len(missing_locations) > 0:
                logger.warning(f"Location codes not found in database: {list(missing_locations)}")
        
        # Legal Employer ID lookup
        if 'legal_employer_name' in final_df.columns:
            final_df['legal_employer_id'] = final_df['legal_employer_name'].apply(
                lambda x: legal_employer_map.get(str(x).strip()) if pd.notna(x) else None
            )
            # Log missing legal employers
            missing_legal_employers = final_df[
                (final_df['legal_employer_name'].notna()) & 
                (final_df['legal_employer_id'].isna())
            ]['legal_employer_name'].unique()
            if len(missing_legal_employers) > 0:
                logger.warning(f"Legal employers not found in database: {list(missing_legal_employers)}")
        
        # Manager ID lookup - handle both 'manager_name' and 'ManagerName' columns
        manager_col = None
        for col in ['manager_name', 'ManagerName']:
            if col in final_df.columns:
                manager_col = col
                break
        
        if manager_col:
            def lookup_manager(x):
                try:
                    if pd.isna(x) or x is None:
                        return None
                    # Convert to string and strip
                    manager_name = str(x).strip()
                    if not manager_name or manager_name.lower() == 'nan':
                        return None
                    return manager_map.get(manager_name)
                except Exception as e:
                    logger.warning(f"Error processing manager name value: {type(x).__name__}, error: {e}")
                    return None
            
            final_df['manager_l1_id'] = final_df[manager_col].apply(lookup_manager)
            # Log missing managers
            missing_managers = final_df[
                (final_df[manager_col].notna()) & 
                (final_df['manager_l1_id'].isna())
            ][manager_col].unique()
            if len(missing_managers) > 0:
                logger.warning(f"Managers not found in database: {list(missing_managers)}")
        
        # Log summary statistics
        logger.info("Foreign key population summary:")
        logger.info(f"  Department IDs populated: {final_df['department_id'].notna().sum()}/{len(final_df)}")
        logger.info(f"  Grade IDs populated: {final_df['grade_id'].notna().sum()}/{len(final_df)}")
        logger.info(f"  Location IDs populated: {final_df['base_location_id'].notna().sum()}/{len(final_df)}")
        logger.info(f"  Legal Employer IDs populated: {final_df['legal_employer_id'].notna().sum()}/{len(final_df)}")
        logger.info(f"  Manager IDs populated: {final_df['manager_l1_id'].notna().sum()}/{len(final_df)}")
        
        logger.info("Foreign key and audit field population complete")
        
        return final_df

    def intelligent_employee_upsert(self, final_upsert_data: pd.DataFrame) -> Dict[str, Any]:
        """
        Comprehensive employee upsert that handles fresh DB, existing DB, and incremental updates
        
        Args:
            final_upsert_data: DataFrame with complete employee data ready for upsert
            
        Returns:
            dict: Statistics about the upsert operation
        """
        logger.info("Starting intelligent employee upsert")
        
        async def perform_intelligent_upsert():
            async with AsyncSessionLocal() as session:
                try:
                    # Step 1: Get existing employees map
                    logger.info("Step 1: Building existing employee map")
                    result = await session.execute(select(Employee))
                    existing_employees = result.scalars().all()
                    
                    # Create lookup maps
                    existing_by_employee_id = {emp.employee_id: emp for emp in existing_employees}
                    existing_by_email = {emp.email: emp for emp in existing_employees}
                    existing_by_username = {emp.username: emp for emp in existing_employees}
                    
                    logger.info(f"Found {len(existing_employees)} existing employees in database")
                    
                    # Step 2: Process each employee from Oracle data
                    new_employees = []
                    updated_employees = []
                    manager_updates = []
                    skipped_employees = []
                    
                    for index, row in final_upsert_data.iterrows():
                        try:
                            employee_id = str(row['employee_id']).strip()
                            email = str(row['email']).strip()
                            username = str(row['username']).strip()
                            
                            # Find existing employee by multiple criteria
                            existing_emp = None
                            if employee_id in existing_by_employee_id:
                                existing_emp = existing_by_employee_id[employee_id]
                            elif email in existing_by_email:
                                existing_emp = existing_by_email[email]
                            elif username in existing_by_username:
                                existing_emp = existing_by_username[username]
                            
                            if existing_emp:
                                # UPDATE existing employee
                                updated_emp = self._update_existing_employee(existing_emp, row)
                                updated_employees.append(updated_emp)
                                
                                # Track manager changes
                                oracle_manager_l1_id = row.get('manager_l1_id')
                                if pd.notna(oracle_manager_l1_id) and oracle_manager_l1_id != existing_emp.manager_l1_id:
                                    manager_updates.append({
                                        'employee_uuid': existing_emp.id,
                                        'employee_id': employee_id,
                                        'old_manager_id': existing_emp.manager_l1_id,
                                        'new_manager_id': oracle_manager_l1_id,
                                        'change_source': 'oracle_sync'
                                    })
                            else:
                                # INSERT new employee (without manager initially)
                                new_emp = self._create_new_employee(row)
                                new_employees.append(new_emp)
                                session.add(new_emp)
                                
                                # Track manager relationship for Phase 2
                                oracle_manager_l1_id = row.get('manager_l1_id')
                                if pd.notna(oracle_manager_l1_id):
                                    manager_updates.append({
                                        'employee_uuid': new_emp.id,
                                        'employee_id': employee_id,
                                        'old_manager_id': None,
                                        'new_manager_id': oracle_manager_l1_id,
                                        'change_source': 'oracle_sync'
                                    })
                            
                        except Exception as e:
                            logger.error(f"Error processing employee {employee_id}: {e}")
                            skipped_employees.append(employee_id)
                            continue
                    
                    # Commit Phase 1 changes
                    await session.commit()
                    logger.info(f"Phase 1 complete: {len(new_employees)} new, {len(updated_employees)} updated")
                    
                    # Step 3: Resolve manager relationships
                    logger.info("Step 2: Resolving manager relationships")
                    manager_changes_applied = 0
                    manager_errors = 0
                    
                    for manager_update in manager_updates:
                        try:
                            employee_uuid = manager_update['employee_uuid']
                            new_manager_id = manager_update['new_manager_id']
                            
                            # Update the manager relationship
                            await session.execute(
                                select(Employee).where(Employee.id == employee_uuid)
                            )
                            employee = await session.get(Employee, employee_uuid)
                            if employee:
                                employee.manager_l1_id = new_manager_id
                                manager_changes_applied += 1
                                
                                # Log the change
                                await self._log_manager_change(session, manager_update)
                        
                        except Exception as e:
                            logger.error(f"Error updating manager for employee {manager_update['employee_id']}: {e}")
                            manager_errors += 1
                    
                    # Final commit
                    await session.commit()
                    
                    return {
                        'success': True,
                        'new_employees': len(new_employees),
                        'updated_employees': len(updated_employees),
                        'manager_changes': manager_changes_applied,
                        'skipped_employees': len(skipped_employees),
                        'manager_errors': manager_errors,
                        'total_processed': len(final_upsert_data)
                    }
                    
                except Exception as e:
                    await session.rollback()
                    logger.error(f"Error in intelligent employee upsert: {e}")
                    raise
        
        # Execute the upsert
        stats = asyncio.run(perform_intelligent_upsert())
        
        logger.info("Intelligent employee upsert summary:")
        logger.info(f"  Total processed: {stats['total_processed']}")
        logger.info(f"  New employees: {stats['new_employees']}")
        logger.info(f"  Updated employees: {stats['updated_employees']}")
        logger.info(f"  Manager changes: {stats['manager_changes']}")
        logger.info(f"  Skipped: {stats['skipped_employees']}")
        logger.info(f"  Manager errors: {stats['manager_errors']}")
        
        return stats
    
    def _update_existing_employee(self, existing_emp: Employee, oracle_data: pd.Series) -> Employee:
        """Update existing employee with Oracle data while preserving manager relationship temporarily"""
        # Update basic fields
        existing_emp.employee_number = str(oracle_data['employee_number']).strip()
        existing_emp.title = oracle_data.get('title')
        existing_emp.first_name = str(oracle_data['first_name']).strip()
        existing_emp.middle_name = oracle_data.get('middle_name')
        existing_emp.last_name = str(oracle_data['last_name']).strip()
        existing_emp.suffix = oracle_data.get('suffix')
        existing_emp.preferred_name = oracle_data.get('preferred_name')
        existing_emp.email = str(oracle_data['email']).strip()
        existing_emp.phone = oracle_data.get('phone')
        existing_emp.mobile = oracle_data.get('mobile')
        
        if oracle_data.get('phone') or oracle_data.get('mobile'):
            logger.info(f"Updated phone/mobile for {existing_emp.employee_id}: phone={existing_emp.phone}, mobile={existing_emp.mobile}")
        
        # Update employment info
        existing_emp.job_title = oracle_data.get('job_title')
        existing_emp.department_id = oracle_data.get('department_id')
        existing_emp.grade_id = oracle_data.get('grade_id')
        existing_emp.base_location_id = oracle_data.get('base_location_id')
        existing_emp.work_location_id = oracle_data.get('work_location_id')
        existing_emp.legal_employer_id = oracle_data.get('legal_employer_id')
        
        # Update date fields using safe conversion
        date_joined = self._safe_date_conversion(oracle_data.get('date_joined'))
        if date_joined is not None:
            existing_emp.date_joined = date_joined

        date_of_birth = self._safe_date_conversion(oracle_data.get('date_of_birth'))
        if date_of_birth is not None:
            existing_emp.date_of_birth = date_of_birth

        date_of_confirmation = self._safe_date_conversion(oracle_data.get('date_of_confirmation'))
        if date_of_confirmation is not None:
            existing_emp.date_of_confirmation = date_of_confirmation

        termination_date = self._safe_date_conversion(oracle_data.get('termination_date'))
        if termination_date is not None:
            existing_emp.termination_date = termination_date
        
        # Update audit fields
        existing_emp.updated_at = datetime.utcnow()
        
        # Note: manager_l1_id will be updated in Phase 2
        return existing_emp
    
    def _create_new_employee(self, oracle_data: pd.Series) -> Employee:
        """Create new employee from Oracle data without manager relationship"""
        employee_data = {
            'id': uuid.uuid4(),
            'employee_id': str(oracle_data['employee_id']).strip(),
            'employee_number': str(oracle_data['employee_number']).strip(),
            'title': oracle_data.get('title'),
            'first_name': str(oracle_data['first_name']).strip(),
            'middle_name': oracle_data.get('middle_name'),
            'last_name': str(oracle_data['last_name']).strip(),
            'suffix': oracle_data.get('suffix'),
            'preferred_name': oracle_data.get('preferred_name'),
            'email': str(oracle_data['email']).strip(),
            'username': str(oracle_data['username']).strip(),
            'phone': oracle_data.get('phone'),
            'mobile': oracle_data.get('mobile'),
            'job_title': oracle_data.get('job_title'),
            
            # Date fields (handle NaT values and ensure valid dates)
            'date_joined': self._safe_date_conversion(oracle_data.get('date_joined')),
            'date_of_birth': self._safe_date_conversion(oracle_data.get('date_of_birth')),
            'date_of_confirmation': self._safe_date_conversion(oracle_data.get('date_of_confirmation')),
            'termination_date': self._safe_date_conversion(oracle_data.get('termination_date')),
            
            # Foreign keys
            'department_id': oracle_data.get('department_id'),
            'grade_id': oracle_data.get('grade_id'),
            'base_location_id': oracle_data.get('base_location_id'),
            'work_location_id': oracle_data.get('work_location_id'),
            'legal_employer_id': oracle_data.get('legal_employer_id'),
            
            # Manager will be set in Phase 2
            'manager_l1_id': None,
            'manager_l2_id': None,
            'hr_partner_id': None,
            
            # Default values
            'personal_email': None,
            'password_hash': None,
            'is_password_set': False,
            'employment_type': oracle_data.get('employment_type', 'FULL_TIME'),
            'status': oracle_data.get('status', 'ACTIVE'),
            'is_active': True,
            'is_system_user': True,
            
            # Audit fields
            'created_by': oracle_data.get('created_by'),
            'created_at': datetime.utcnow(),
            'updated_at': datetime.utcnow(),
        }
        
        return Employee(**employee_data)

    def _safe_date_conversion(self, date_value):
        """Safely convert date values, handling NaT, None, and invalid dates"""
        try:
            if date_value is None or pd.isna(date_value):
                return None

            # If it's already a datetime, convert to date
            if hasattr(date_value, 'date'):
                return date_value.date()

            # Try to parse as datetime if it's a string
            if isinstance(date_value, str):
                try:
                    parsed_date = pd.to_datetime(date_value)
                    if pd.isna(parsed_date):
                        return None
                    return parsed_date.date()
                except (ValueError, TypeError):
                    logger.warning(f"Could not parse date string: {date_value}")
                    return None

            # For other types, try direct conversion
            try:
                converted = pd.to_datetime(date_value)
                if pd.isna(converted):
                    return None
                return converted.date()
            except (ValueError, TypeError):
                logger.warning(f"Could not convert date value: {date_value} (type: {type(date_value)})")
                return None

        except Exception as e:
            logger.warning(f"Error in date conversion for value {date_value}: {e}")
            return None

    async def _get_employee_id_from_uuid(self, session: AsyncSession, uuid_val) -> str:
        """Convert UUID to employee ID for logging"""
        if uuid_val is None:
            return "None"
        try:
            result = await session.execute(
                select(Employee.employee_id).where(Employee.id == uuid_val)
            )
            employee_id = result.scalar_one_or_none()
            return employee_id if employee_id else str(uuid_val)
        except Exception:
            return str(uuid_val)

    async def _log_manager_change(self, session: AsyncSession, manager_update: Dict[str, Any]):
        """Log manager relationship changes for audit trail"""
        # Convert UUIDs to employee IDs for better readability
        old_manager_employee_id = await self._get_employee_id_from_uuid(session, manager_update['old_manager_id'])
        new_manager_employee_id = await self._get_employee_id_from_uuid(session, manager_update['new_manager_id'])

        logger.info(f"Manager change logged: Employee {manager_update['employee_id']} manager changed from {old_manager_employee_id} to {new_manager_employee_id}")
        
        # Example of logging to a hypothetical audit table:
        # change_log = ManagerChangeLog(
        #     employee_id=manager_update['employee_uuid'],
        #     old_manager_id=manager_update['old_manager_id'],
        #     new_manager_id=manager_update['new_manager_id'],
        #     change_source=manager_update['change_source'],
        #     changed_at=datetime.utcnow()
        # )
        # session.add(change_log)

    def upsert_legal_employers(self, flattened_df: pd.DataFrame) -> Dict[str, int]:
        """
        Create or update LegalEmployer table with unique values from assignments.LegalEmployerName
        
        Args:
            flattened_df: Flattened DataFrame from Oracle HCM API
            
        Returns:
            dict: Statistics about the upsert operation
        """
        logger.info("Starting Legal Employer upsert operation")
        
        # Extract unique legal employer names from all assignment columns
        legal_employer_columns = [col for col in flattened_df.columns if 'LegalEmployerName' in col]
        
        if not legal_employer_columns:
            logger.warning("No LegalEmployerName columns found in flattened DataFrame")
            return {"created": 0, "updated": 0, "errors": 0, "total": 0}
        
        # Collect all unique legal employer names
        unique_legal_employers = set()
        
        for col in legal_employer_columns:
            if col in flattened_df.columns:
                # Get non-null values and convert to string
                values = flattened_df[col].dropna().astype(str)
                # Filter out empty strings and 'nan' strings
                values = values[values.str.strip() != '']
                values = values[values.str.lower() != 'nan']
                values = values[values.str.upper() != 'NULL']
                
                # Add to unique set
                unique_legal_employers.update(values.unique())
        
        if not unique_legal_employers:
            logger.warning("No valid legal employer names found")
            return {"created": 0, "updated": 0, "errors": 0, "total": 0}
        
        logger.info(f"Found {len(unique_legal_employers)} unique legal employer names")
        
        async def upsert_legal_employers_db():
            async with AsyncSessionLocal() as session:
                try:
                    # Get existing legal employers
                    result = await session.execute(select(LegalEmployer))
                    existing_legal_employers = result.scalars().all()
                    
                    # Create lookup dictionary using uppercase comparison
                    existing_dict = {}
                    for le in existing_legal_employers:
                        existing_dict[le.name.upper()] = le
                    
                    created_count = 0
                    updated_count = 0
                    error_count = 0
                    
                    # Process each unique legal employer
                    for legal_employer_name in unique_legal_employers:
                        try:
                            legal_employer_name = legal_employer_name.strip()
                            lookup_key = legal_employer_name.upper()
                            
                            if lookup_key in existing_dict:
                                # Update existing (though name is likely the same)
                                existing_le = existing_dict[lookup_key]
                                if existing_le.name != legal_employer_name:
                                    existing_le.name = legal_employer_name
                                    updated_count += 1
                                    logger.info(f"Updated legal employer: {legal_employer_name}")
                            else:
                                # Create new legal employer
                                new_legal_employer = LegalEmployer(
                                    id=uuid.uuid4(),
                                    name=legal_employer_name
                                )
                                session.add(new_legal_employer)
                                created_count += 1
                                logger.info(f"Created legal employer: {legal_employer_name}")
                        
                        except Exception as e:
                            error_count += 1
                            logger.error(f"Error processing legal employer '{legal_employer_name}': {e}")
                    
                    # Commit all changes
                    await session.commit()
                    
                    return {
                        "created": created_count,
                        "updated": updated_count,
                        "errors": error_count,
                        "total": len(unique_legal_employers)
                    }
                    
                except Exception as e:
                    await session.rollback()
                    logger.error(f"Error in legal employer upsert: {e}")
                    raise
        
        # Run the async database operations synchronously
        stats = asyncio.run(upsert_legal_employers_db())
        
        logger.info("Legal Employer upsert summary:")
        logger.info(f"  Total processed: {stats['total']}")
        logger.info(f"  Created: {stats['created']}")
        logger.info(f"  Updated: {stats['updated']}")
        logger.info(f"  Errors: {stats['errors']}")
        
        return stats

    def comprehensive_database_operations(self, flattened_df: pd.DataFrame, prepared_df: pd.DataFrame, include_offboarding: bool = True) -> Dict[str, Any]:
        """
        Comprehensive database operations: legal employers + lookup maps + employee upsert + offboarding detection in single transaction

        Args:
            flattened_df: Flattened DataFrame for legal employer extraction
            prepared_df: Prepared DataFrame for employee upsert
            include_offboarding: Whether to include offboarding detection

        Returns:
            dict: Complete statistics about all operations including offboarding
        """
        logger.info("Starting comprehensive database operations")
        
        async def perform_all_operations():
            async with AsyncSessionLocal() as session:
                try:
                    # Step 1: Upsert Legal Employers
                    logger.info("Step 1: Upserting legal employers")
                    
                    # Extract unique legal employer names
                    legal_employer_columns = [col for col in flattened_df.columns if 'LegalEmployerName' in col]
                    unique_legal_employers = set()
                    
                    for col in legal_employer_columns:
                        if col in flattened_df.columns:
                            values = flattened_df[col].dropna().astype(str)
                            values = values[values.str.strip() != '']
                            values = values[values.str.lower() != 'nan']
                            values = values[values.str.upper() != 'NULL']
                            unique_legal_employers.update(values.unique())
                    
                    legal_employers_created = 0
                    if unique_legal_employers:
                        # Get existing legal employers
                        result = await session.execute(select(LegalEmployer))
                        existing_legal_employers = result.scalars().all()
                        existing_dict = {le.name.upper(): le for le in existing_legal_employers}
                        
                        for legal_employer_name in unique_legal_employers:
                            legal_employer_name = legal_employer_name.strip()
                            if legal_employer_name.upper() not in existing_dict:
                                new_legal_employer = LegalEmployer(
                                    id=uuid.uuid4(),
                                    name=legal_employer_name
                                )
                                session.add(new_legal_employer)
                                legal_employers_created += 1
                        
                        await session.commit()
                        logger.info(f"Created {legal_employers_created} new legal employers")
                    
                    # Step 2: Fetch all lookup maps
                    logger.info("Step 2: Fetching lookup maps")
                    admin_id = await get_admin_employee_id(session)
                    department_map = await get_department_map(session)
                    grade_map = await get_grade_map(session)
                    location_map = await get_location_map(session)
                    legal_employer_map = await get_legal_employer_map(session)
                    manager_map = await get_manager_map(session)
                    
                    # Step 3: Populate foreign keys in the prepared DataFrame
                    logger.info("Step 3: Populating foreign keys")
                    final_df = prepared_df.copy()
                    
                    # Populate audit fields
                    final_df['created_by'] = admin_id
                    final_df['created_at'] = datetime.utcnow()
                    final_df['updated_at'] = datetime.utcnow()
                    
                    # Populate foreign key fields using lookup maps
                    if 'department_name' in final_df.columns:
                        final_df['department_id'] = final_df['department_name'].apply(
                            lambda x: department_map.get(str(x).strip()) if pd.notna(x) else None
                        )
                    
                    if 'grade_code' in final_df.columns:
                        final_df['grade_id'] = final_df['grade_code'].apply(
                            lambda x: grade_map.get(str(x).strip()) if pd.notna(x) else None
                        )
                    
                    if 'location_code' in final_df.columns:
                        final_df['base_location_id'] = final_df['location_code'].apply(
                            lambda x: location_map.get(str(x).strip()) if pd.notna(x) else None
                        )
                        final_df['work_location_id'] = final_df['base_location_id']
                    
                    if 'legal_employer_name' in final_df.columns:
                        final_df['legal_employer_id'] = final_df['legal_employer_name'].apply(
                            lambda x: legal_employer_map.get(str(x).strip()) if pd.notna(x) else None
                        )
                    
                    # Manager lookup with proper error handling - use ManagerPersonNumber for accurate matching
                    manager_col = None
                    for col in ['manager_person_number', 'ManagerPersonNumber']:
                        if col in final_df.columns:
                            manager_col = col
                            break

                    if manager_col:
                        def lookup_manager(x):
                            try:
                                if pd.isna(x) or x is None:
                                    return None
                                manager_person_number = str(x).strip()
                                if not manager_person_number or manager_person_number.lower() == 'nan':
                                    return None
                                return manager_map.get(manager_person_number)
                            except Exception as e:
                                return None

                        final_df['manager_l1_id'] = final_df[manager_col].apply(lookup_manager)

                        # Log employees without manager mapping
                        no_manager_mask = final_df['manager_l1_id'].isna()
                        if no_manager_mask.any():
                            no_manager_employees = final_df[no_manager_mask]
                            print(f"\nEMPLOYEES WITHOUT MANAGER MAPPING ({no_manager_mask.sum()} employees):")
                            print("=" * 70)
                            for _, emp in no_manager_employees.iterrows():
                                # Get the manager info from the actual columns
                                manager_person_number = emp.get('manager_person_number', 'N/A')
                                manager_name_in_oracle = emp.get('manager_name', 'N/A')
                                print(f"Employee: {emp['employee_id']} | {emp['first_name']} {emp['last_name']}")
                                print(f"  Oracle Manager Person Number: '{manager_person_number}'")
                                print(f"  Oracle Manager Name: '{manager_name_in_oracle}'")
                                print(f"  Email: {emp['email']}")
                                print(f"  Reason: Manager with employee_id '{manager_person_number}' not found in database")
                                print("-" * 70)
                            logger.warning(f"Found {no_manager_mask.sum()} employees without manager mapping")
                    else:
                        logger.warning("No manager column found for lookup")
                    
                    # Save processed data to CSV
                    final_df.to_csv("oracle_processed_data.csv", index=False)
                    logger.info("Processed data saved to oracle_processed_data.csv")
                    
                    # Step 4: Intelligent Employee Upsert
                    logger.info("Step 4: Performing intelligent employee upsert")
                    
                    # Get existing employees map
                    result = await session.execute(select(Employee))
                    existing_employees = result.scalars().all()
                    
                    # Create lookup maps
                    existing_by_employee_id = {emp.employee_id: emp for emp in existing_employees}
                    existing_by_email = {emp.email: emp for emp in existing_employees}
                    existing_by_username = {emp.username: emp for emp in existing_employees}
                    
                    logger.info(f"Found {len(existing_employees)} existing employees in database")
                    
                    # Process each employee
                    new_employees = []
                    updated_employees = []
                    manager_updates = []
                    skipped_employees = []
                    
                    for index, row in final_df.iterrows():
                        try:
                            employee_id = str(row['employee_id']).strip()
                            email = str(row['email']).strip()
                            username = str(row['username']).strip()
                            
                            # Find existing employee
                            existing_emp = None
                            if employee_id in existing_by_employee_id:
                                existing_emp = existing_by_employee_id[employee_id]
                            elif email in existing_by_email:
                                existing_emp = existing_by_email[email]
                            elif username in existing_by_username:
                                existing_emp = existing_by_username[username]
                            
                            if existing_emp:
                                # UPDATE existing employee
                                updated_emp = self._update_existing_employee(existing_emp, row)
                                updated_employees.append(updated_emp)
                                
                                # Track manager changes
                                oracle_manager_l1_id = row.get('manager_l1_id')
                                if pd.notna(oracle_manager_l1_id) and oracle_manager_l1_id != existing_emp.manager_l1_id:
                                    manager_updates.append({
                                        'employee_uuid': existing_emp.id,
                                        'employee_id': employee_id,
                                        'old_manager_id': existing_emp.manager_l1_id,
                                        'new_manager_id': oracle_manager_l1_id,
                                        'change_source': 'oracle_sync'
                                    })
                            else:
                                # INSERT new employee
                                new_emp = self._create_new_employee(row)
                                new_employees.append(new_emp)
                                session.add(new_emp)
                                
                                # Track manager relationship for Phase 2
                                oracle_manager_l1_id = row.get('manager_l1_id')
                                if pd.notna(oracle_manager_l1_id):
                                    manager_updates.append({
                                        'employee_uuid': new_emp.id,
                                        'employee_id': employee_id,
                                        'old_manager_id': None,
                                        'new_manager_id': oracle_manager_l1_id,
                                        'change_source': 'oracle_sync'
                                    })
                        
                        except Exception as e:
                            logger.error(f"Error processing employee {employee_id}: {e}")
                            skipped_employees.append(employee_id)
                            continue
                    
                    # Commit Phase 1 changes
                    await session.commit()
                    logger.info(f"Phase 1 complete: {len(new_employees)} new, {len(updated_employees)} updated")
                    
                    # Step 5: Resolve manager relationships
                    logger.info("Step 5: Resolving manager relationships")
                    manager_changes_applied = 0
                    manager_errors = 0
                    
                    for manager_update in manager_updates:
                        try:
                            employee_uuid = manager_update['employee_uuid']
                            new_manager_id = manager_update['new_manager_id']
                            
                            # Update the manager relationship
                            employee = await session.get(Employee, employee_uuid)
                            if employee:
                                employee.manager_l1_id = new_manager_id
                                manager_changes_applied += 1
                                
                                # Log the change
                                await self._log_manager_change(session, manager_update)
                        
                        except Exception as e:
                            logger.error(f"Error updating manager for employee {manager_update['employee_id']}: {e}")
                            manager_errors += 1
                    
                    # Step 6: Offboarding detection (if enabled)
                    offboarding_stats = {}
                    if include_offboarding:
                        logger.info("Step 6: Detecting and handling offboarded employees")
                        try:
                            from src.core.enums import EmployeeStatusEnum

                            # Extract Oracle employee numbers from prepared data
                            oracle_employee_numbers = prepared_df['employee_number'].dropna().astype(str).unique().tolist()

                            # Get all active employees from database
                            result = await session.execute(
                                select(Employee.employee_number, Employee.id, Employee.first_name, Employee.last_name, Employee.email)
                                .where(Employee.status == EmployeeStatusEnum.ACTIVE)
                                .where(Employee.employee_number.isnot(None))
                            )
                            db_employees = result.fetchall()

                            logger.info(f"Found {len(db_employees)} active employees in database")
                            logger.info(f"Found {len(oracle_employee_numbers)} employees in Oracle data")

                            # Find employees in database but not in Oracle
                            oracle_numbers_set = set(oracle_employee_numbers)
                            offboarded_employees = []

                            for emp in db_employees:
                                if emp.employee_number not in oracle_numbers_set:
                                    offboarded_employees.append({
                                        'id': emp.id,
                                        'employee_number': emp.employee_number,
                                        'name': f"{emp.first_name} {emp.last_name}".strip(),
                                        'email': emp.email
                                    })

                            logger.info(f"Detected {len(offboarded_employees)} offboarded employees")

                            if offboarded_employees:
                                logger.info("Offboarded employees:")
                                for emp in offboarded_employees:
                                    logger.info(f"  - {emp['employee_number']}: {emp['name']} ({emp['email']})")

                            # Soft delete offboarded employees
                            updated_count = 0
                            if offboarded_employees:
                                for emp in offboarded_employees:
                                    result = await session.execute(
                                        select(Employee).where(Employee.id == emp['id'])
                                    )
                                    employee = result.scalar_one_or_none()

                                    if employee:
                                        employee.status = EmployeeStatusEnum.INACTIVE
                                        employee.updated_at = datetime.utcnow()
                                        updated_count += 1
                                        logger.info(f"Marked employee {emp['employee_number']} ({emp['name']}) as INACTIVE")

                                logger.info(f"Successfully soft-deleted {updated_count} offboarded employees")

                            offboarding_stats = {
                                'total_db_employees': len(db_employees),
                                'total_oracle_employees': len(oracle_employee_numbers),
                                'offboarded_count': len(offboarded_employees),
                                'updated_count': updated_count,
                                'offboarded_employees': offboarded_employees
                            }

                        except Exception as e:
                            logger.error(f"Error in offboarding detection: {e}")
                            offboarding_stats = {
                                'error': str(e),
                                'offboarded_count': 0,
                                'updated_count': 0
                            }

                    # Final commit
                    await session.commit()

                    result = {
                        'success': True,
                        'legal_employers_created': legal_employers_created,
                        'new_employees': len(new_employees),
                        'updated_employees': len(updated_employees),
                        'manager_changes': manager_changes_applied,
                        'skipped_employees': len(skipped_employees),
                        'manager_errors': manager_errors,
                        'total_processed': len(final_df)
                    }

                    # Add offboarding stats if available
                    if offboarding_stats:
                        result['offboarding'] = offboarding_stats

                    return result
                    
                except Exception as e:
                    await session.rollback()
                    logger.error(f"Error in comprehensive database operations: {e}")
                    raise
        
        # Execute all operations in single async call
        return asyncio.run(perform_all_operations())

    async def comprehensive_database_operations_async(self, flattened_df: pd.DataFrame, prepared_df: pd.DataFrame, include_offboarding: bool = True) -> Dict[str, Any]:
        """
        Async version of comprehensive database operations - runs in existing event loop

        Args:
            flattened_df: Flattened DataFrame for legal employer extraction
            prepared_df: Prepared DataFrame for employee upsert
            include_offboarding: Whether to include offboarding detection

        Returns:
            dict: Complete statistics about all operations including offboarding
        """
        logger.info("Starting comprehensive database operations (async)")

        async with AsyncSessionLocal() as session:
            try:
                # Step 1: Upsert Legal Employers
                logger.info("Step 1: Upserting legal employers")

                # Extract unique legal employer names
                legal_employer_columns = [col for col in flattened_df.columns if 'LegalEmployerName' in col]
                unique_legal_employers = set()

                for col in legal_employer_columns:
                    if col in flattened_df.columns:
                        values = flattened_df[col].dropna().astype(str)
                        values = values[values.str.strip() != '']
                        values = values[values.str.lower() != 'nan']
                        values = values[values.str.upper() != 'NULL']
                        unique_legal_employers.update(values.unique())

                legal_employers_created = 0
                if unique_legal_employers:
                    # Get existing legal employers
                    result = await session.execute(select(LegalEmployer))
                    existing_legal_employers = result.scalars().all()
                    existing_dict = {le.name.upper(): le for le in existing_legal_employers}

                    for legal_employer_name in unique_legal_employers:
                        legal_employer_name = legal_employer_name.strip()
                        if legal_employer_name.upper() not in existing_dict:
                            new_legal_employer = LegalEmployer(
                                id=uuid.uuid4(),
                                name=legal_employer_name
                            )
                            session.add(new_legal_employer)
                            legal_employers_created += 1

                    await session.commit()
                    logger.info(f"Created {legal_employers_created} new legal employers")

                # Step 2: Fetch all lookup maps
                logger.info("Step 2: Fetching lookup maps")
                admin_id = await get_admin_employee_id(session)
                department_map = await get_department_map(session)
                grade_map = await get_grade_map(session)
                location_map = await get_location_map(session)
                legal_employer_map = await get_legal_employer_map(session)
                manager_map = await get_manager_map(session)

                # Step 3: Populate foreign keys in the prepared DataFrame
                logger.info("Step 3: Populating foreign keys")
                final_df = prepared_df.copy()

                # Populate audit fields
                final_df['created_by'] = admin_id
                final_df['created_at'] = datetime.utcnow()
                final_df['updated_at'] = datetime.utcnow()

                # Populate foreign key fields using lookup maps
                if 'department_name' in final_df.columns:
                    final_df['department_id'] = final_df['department_name'].apply(
                        lambda x: department_map.get(str(x).strip()) if pd.notna(x) else None
                    )

                if 'grade_code' in final_df.columns:
                    final_df['grade_id'] = final_df['grade_code'].apply(
                        lambda x: grade_map.get(str(x).strip()) if pd.notna(x) else None
                    )

                if 'location_code' in final_df.columns:
                    final_df['base_location_id'] = final_df['location_code'].apply(
                        lambda x: location_map.get(str(x).strip()) if pd.notna(x) else None
                    )
                    final_df['work_location_id'] = final_df['base_location_id']

                if 'legal_employer_name' in final_df.columns:
                    final_df['legal_employer_id'] = final_df['legal_employer_name'].apply(
                        lambda x: legal_employer_map.get(str(x).strip()) if pd.notna(x) else None
                    )

                # Manager lookup with proper error handling - use ManagerPersonNumber for accurate matching
                manager_col = None
                for col in ['manager_person_number', 'ManagerPersonNumber']:
                    if col in final_df.columns:
                        manager_col = col
                        break

                if manager_col:
                    def lookup_manager(x):
                        try:
                            if pd.isna(x) or x is None:
                                return None
                            manager_person_number = str(x).strip()
                            if not manager_person_number or manager_person_number.lower() == 'nan':
                                return None
                            return manager_map.get(manager_person_number)
                        except Exception as e:
                            return None

                    final_df['manager_l1_id'] = final_df[manager_col].apply(lookup_manager)

                    # Log employees without manager mapping
                    no_manager_mask = final_df['manager_l1_id'].isna()
                    if no_manager_mask.any():
                        no_manager_employees = final_df[no_manager_mask]
                        print(f"\nEMPLOYEES WITHOUT MANAGER MAPPING ({no_manager_mask.sum()} employees):")
                        print("=" * 70)
                        for _, emp in no_manager_employees.iterrows():
                            # Get the manager info from the actual columns
                            manager_person_number = emp.get('manager_person_number', 'N/A')
                            manager_name_in_oracle = emp.get('manager_name', 'N/A')
                            print(f"Employee: {emp['employee_id']} | {emp['first_name']} {emp['last_name']}")
                            print(f"  Oracle Manager Person Number: '{manager_person_number}'")
                            print(f"  Oracle Manager Name: '{manager_name_in_oracle}'")
                            print(f"  Email: {emp['email']}")
                            print(f"  Reason: Manager with employee_id '{manager_person_number}' not found in database")
                            print("-" * 70)
                        logger.warning(f"Found {no_manager_mask.sum()} employees without manager mapping")
                else:
                    logger.warning("No manager column found for lookup")

                # Save processed data to CSV
                final_df.to_csv("oracle_processed_data.csv", index=False)
                logger.info("Processed data saved to oracle_processed_data.csv")

                # Step 4: Intelligent Employee Upsert
                logger.info("Step 4: Performing intelligent employee upsert")

                # Get existing employees map
                result = await session.execute(select(Employee))
                existing_employees = result.scalars().all()

                # Create lookup maps
                existing_by_employee_id = {emp.employee_id: emp for emp in existing_employees}
                existing_by_email = {emp.email: emp for emp in existing_employees}
                existing_by_username = {emp.username: emp for emp in existing_employees}

                logger.info(f"Found {len(existing_employees)} existing employees in database")

                # Process each employee
                new_employees = []
                updated_employees = []
                manager_updates = []
                skipped_employees = []

                for index, row in final_df.iterrows():
                    try:
                        employee_id = str(row['employee_id']).strip()
                        email = str(row['email']).strip()
                        username = str(row['username']).strip()

                        # Find existing employee
                        existing_emp = None
                        if employee_id in existing_by_employee_id:
                            existing_emp = existing_by_employee_id[employee_id]
                        elif email in existing_by_email:
                            existing_emp = existing_by_email[email]
                        elif username in existing_by_username:
                            existing_emp = existing_by_username[username]

                        if existing_emp:
                            # UPDATE existing employee
                            updated_emp = self._update_existing_employee(existing_emp, row)
                            updated_employees.append(updated_emp)

                            # Track manager changes
                            oracle_manager_l1_id = row.get('manager_l1_id')
                            if pd.notna(oracle_manager_l1_id) and oracle_manager_l1_id != existing_emp.manager_l1_id:
                                manager_updates.append({
                                    'employee_uuid': existing_emp.id,
                                    'employee_id': employee_id,
                                    'old_manager_id': existing_emp.manager_l1_id,
                                    'new_manager_id': oracle_manager_l1_id,
                                    'change_source': 'oracle_sync'
                                })
                        else:
                            # INSERT new employee
                            new_emp = self._create_new_employee(row)
                            new_employees.append(new_emp)
                            session.add(new_emp)

                            # Track manager relationship for Phase 2
                            oracle_manager_l1_id = row.get('manager_l1_id')
                            if pd.notna(oracle_manager_l1_id):
                                manager_updates.append({
                                    'employee_uuid': new_emp.id,
                                    'employee_id': employee_id,
                                    'old_manager_id': None,
                                    'new_manager_id': oracle_manager_l1_id,
                                    'change_source': 'oracle_sync'
                                })

                    except Exception as e:
                        logger.error(f"Error processing employee {employee_id}: {e}")
                        skipped_employees.append(employee_id)
                        continue

                # Commit Phase 1 changes
                await session.commit()
                logger.info(f"Phase 1 complete: {len(new_employees)} new, {len(updated_employees)} updated")

                # Step 5: Resolve manager relationships
                logger.info("Step 5: Resolving manager relationships")
                manager_changes_applied = 0
                manager_errors = 0

                for manager_update in manager_updates:
                    try:
                        employee_uuid = manager_update['employee_uuid']
                        new_manager_id = manager_update['new_manager_id']

                        # Update the manager relationship
                        employee = await session.get(Employee, employee_uuid)
                        if employee:
                            employee.manager_l1_id = new_manager_id
                            manager_changes_applied += 1

                            # Log the change
                            await self._log_manager_change(session, manager_update)

                    except Exception as e:
                        logger.error(f"Error updating manager for employee {manager_update['employee_id']}: {e}")
                        manager_errors += 1

                # Step 6: Offboarding detection (if enabled)
                offboarding_stats = {}
                if include_offboarding:
                    logger.info("Step 6: Detecting and handling offboarded employees")
                    try:
                        from src.core.enums import EmployeeStatusEnum

                        # Extract Oracle employee numbers from prepared data
                        oracle_employee_numbers = prepared_df['employee_number'].dropna().astype(str).unique().tolist()

                        # Get all active employees from database
                        result = await session.execute(
                            select(Employee.employee_number, Employee.id, Employee.first_name, Employee.last_name, Employee.email)
                            .where(Employee.status == EmployeeStatusEnum.ACTIVE)
                            .where(Employee.employee_number.isnot(None))
                        )
                        db_employees = result.fetchall()

                        logger.info(f"Found {len(db_employees)} active employees in database")
                        logger.info(f"Found {len(oracle_employee_numbers)} employees in Oracle data")

                        # Find employees in database but not in Oracle
                        oracle_numbers_set = set(oracle_employee_numbers)
                        offboarded_employees = []

                        for emp in db_employees:
                            if emp.employee_number not in oracle_numbers_set:
                                offboarded_employees.append({
                                    'id': emp.id,
                                    'employee_number': emp.employee_number,
                                    'name': f"{emp.first_name} {emp.last_name}".strip(),
                                    'email': emp.email
                                })

                        logger.info(f"Detected {len(offboarded_employees)} offboarded employees")

                        if offboarded_employees:
                            logger.info("Offboarded employees:")
                            for emp in offboarded_employees:
                                logger.info(f"  - {emp['employee_number']}: {emp['name']} ({emp['email']})")

                        # Soft delete offboarded employees
                        updated_count = 0
                        if offboarded_employees:
                            for emp in offboarded_employees:
                                result = await session.execute(
                                    select(Employee).where(Employee.id == emp['id'])
                                )
                                employee = result.scalar_one_or_none()

                                if employee:
                                    employee.status = EmployeeStatusEnum.INACTIVE
                                    employee.updated_at = datetime.utcnow()
                                    updated_count += 1
                                    logger.info(f"Marked employee {emp['employee_number']} ({emp['name']}) as INACTIVE")

                            logger.info(f"Successfully soft-deleted {updated_count} offboarded employees")

                        offboarding_stats = {
                            'total_db_employees': len(db_employees),
                            'total_oracle_employees': len(oracle_employee_numbers),
                            'offboarded_count': len(offboarded_employees),
                            'updated_count': updated_count,
                            'offboarded_employees': offboarded_employees
                        }

                    except Exception as e:
                        logger.error(f"Error in offboarding detection: {e}")
                        offboarding_stats = {
                            'error': str(e),
                            'offboarded_count': 0,
                            'updated_count': 0
                        }

                # Final commit
                await session.commit()

                result = {
                    'success': True,
                    'legal_employers_created': legal_employers_created,
                    'new_employees': len(new_employees),
                    'updated_employees': len(updated_employees),
                    'manager_changes': manager_changes_applied,
                    'skipped_employees': len(skipped_employees),
                    'manager_errors': manager_errors,
                    'total_processed': len(final_df)
                }

                # Add offboarding stats if available
                if offboarding_stats:
                    result['offboarding'] = offboarding_stats

                return result

            except Exception as e:
                await session.rollback()
                logger.error(f"Error in comprehensive database operations: {e}")
                raise


async def main_async(auto_yes: bool = False):
    """Main async function that runs all operations in a single event loop"""
    # Configuration
    BASE_URL = (
        "https://eijs.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/publicWorkers"
    )

    fetcher = OracleHCMDataFetcher(BASE_URL, username=oracle_username, password=oracle_password)

    # PRE-EXECUTION VALIDATION
    print("🔍 Step 1: Pre-execution validation and backup...")
    try:
        from scripts.oracle_dumps.validation_functions import run_pre_execution_validation

        # Run both validation and backup in same event loop
        validation_results, backup_file = await run_pre_execution_validation()

        print(f"✅ Validation completed!")
        if backup_file:
            print(f"✅ Backup completed: {backup_file}")

        # Check for critical warnings
        if validation_results.get("warnings") and len(validation_results["warnings"]) > 0:
            print(f"⚠️  Found {len(validation_results['warnings'])} warnings.")
            if not auto_yes:
                response = input("⚠️  Continue with Oracle sync despite warnings? (y/N): ")
                if response.lower() != 'y':
                    print("❌ Oracle sync cancelled by user.")
                    return
            else:
                print("🤖 Auto-proceeding due to -y flag despite warnings...")
        else:
            # No warnings, but still ask for confirmation before proceeding
            print("✅ Validation completed successfully with no warnings!")
            print("📊 System Status:")
            print(f"   • {validation_results['statistics']['total_active_managers']} active managers")
            print(f"   • {validation_results['statistics']['managers_with_roster_data']} managers with roster data")
            print(f"   • {validation_results['statistics']['pending_submissions_count']} pending submissions")
            print("")
            if not auto_yes:
                response = input("🚀 Proceed with Oracle data sync? This will update employee and manager data. (y/N): ")
                if response.lower() != 'y':
                    print("❌ Oracle sync cancelled by user.")
                    return
            else:
                print("🤖 Auto-proceeding with Oracle sync due to -y flag...")

    except Exception as e:
        print(f"❌ Pre-execution validation failed: {e}")
        if not auto_yes:
            response = input("⚠️  Continue without validation? (y/N): ")
            if response.lower() != 'y':
                print("❌ Oracle sync cancelled due to validation failure.")
                return
        else:
            print("🤖 Auto-proceeding without validation due to -y flag...")

    # Fetch all data
    print("📡 Step 3: Starting Oracle data fetch...")
    df = fetcher.fetch_all_data()
    flattened_df = fetcher.flatten_nested_data(df)
    cleaned_df = fetcher.clean_dataframe_for_employee_mapping(flattened_df)
    prepared_data = fetcher.prepare_employee_data_for_upsert(cleaned_df)

    # Perform all database operations in one go (legal employers + employee upsert)
    print("🔄 Step 4: Starting comprehensive database operations...")
    upsert_stats = await fetcher.comprehensive_database_operations_async(flattened_df, prepared_data)

    if upsert_stats['success']:
        print(f"\n✅ Employee import completed successfully!")
        print(f"📊 Summary:")
        print(f"  • Legal employers created: {upsert_stats['legal_employers_created']}")
        print(f"  • New employees created: {upsert_stats['new_employees']}")
        print(f"  • Existing employees updated: {upsert_stats['updated_employees']}")
        print(f"  • Manager relationships updated: {upsert_stats['manager_changes']}")
        print(f"  • Total processed: {upsert_stats['total_processed']}")
        if upsert_stats['skipped_employees'] > 0:
            print(f"  • Skipped due to errors: {upsert_stats['skipped_employees']}")
        if upsert_stats['manager_errors'] > 0:
            print(f"  • Manager update errors: {upsert_stats['manager_errors']}")

        # Display offboarding results (now integrated into comprehensive operations)
        if 'offboarding' in upsert_stats:
            offboarding_stats = upsert_stats['offboarding']
            print(f"\n📤 Offboarding Detection Summary:")
            if 'error' in offboarding_stats:
                print(f"  • Error: {offboarding_stats['error']}")
            else:
                print(f"  • Total active employees in database: {offboarding_stats['total_db_employees']}")
                print(f"  • Total employees in Oracle: {offboarding_stats['total_oracle_employees']}")
                print(f"  • Offboarded employees detected: {offboarding_stats['offboarded_count']}")
                print(f"  • Employees marked as INACTIVE: {offboarding_stats['updated_count']}")

                if offboarding_stats['offboarded_employees']:
                    print(f"\n📤 Offboarded employees:")
                    for emp in offboarding_stats['offboarded_employees']:
                        print(f"  • {emp['employee_number']}: {emp['name']} ({emp['email']})")

        # POST-EXECUTION VALIDATION
        print(f"\n🔍 Step 5: Post-execution validation...")
        try:
            from scripts.oracle_dumps.validation_functions import validate_post_sync_integrity

            post_validation = await validate_post_sync_integrity()

            # Check for critical issues
            if post_validation.get("broken_manager_chains"):
                print(f"⚠️  Found {len(post_validation['broken_manager_chains'])} broken manager chains!")
                for broken in post_validation["broken_manager_chains"][:3]:  # Show first 3
                    print(f"   • {broken['employee_id']}: {broken['name']}")
                if len(post_validation["broken_manager_chains"]) > 3:
                    print(f"   • ... and {len(post_validation['broken_manager_chains']) - 3} more")

            if post_validation.get("roster_access_issues"):
                print(f"⚠️  Found {len(post_validation['roster_access_issues'])} roster access issues!")

            if post_validation.get("recommendations"):
                print(f"\n🔧 Recommendations:")
                for rec in post_validation["recommendations"]:
                    print(f"   {rec}")
            else:
                print(f"✅ No critical issues detected in post-sync validation!")

        except Exception as e:
            print(f"⚠️  Post-execution validation failed: {e}")
            print(f"   Please manually verify roster permissions and manager relationships.")

        print(f"\n🎉 Oracle sync process completed!")
        print(f"📁 Backup file location: {backup_file if 'backup_file' in locals() else 'Not created'}")
        print(f"📄 Script log saved to: {script_log_path.absolute()}")

        # Log completion to script log file
        from datetime import datetime
        logger.info("="*60)
        logger.info("🎉 EMPLOYEE ORACLE SYNC SCRIPT COMPLETED SUCCESSFULLY")
        logger.info(f"📁 Backup file: {backup_file if 'backup_file' in locals() else 'Not created'}")
        logger.info(f"📁 Script log file: {script_log_path.absolute()}")
        logger.info(f"⏰ Completed at: {datetime.now().isoformat()}")
        logger.info("="*60)

    else:
        print(f"❌ Employee import failed!")
        print(f"📄 Script log saved to: {script_log_path.absolute()}")

        # Log failure to script log file
        from datetime import datetime
        logger.error("="*60)
        logger.error("❌ EMPLOYEE ORACLE SYNC SCRIPT FAILED")
        logger.error(f"📁 Script log file: {script_log_path.absolute()}")
        logger.error(f"⏰ Failed at: {datetime.now().isoformat()}")
        logger.error("="*60)

        # If there was a backup, offer to restore
        if 'backup_file' in locals():
            print(f"💾 Backup available at: {backup_file}")
            response = input("🔄 Would you like to restore from backup? (y/N): ")
            if response.lower() == 'y':
                try:
                    from scripts.oracle_dumps.validation_functions import restore_manager_relationships_from_backup
                    restore_success = await restore_manager_relationships_from_backup(backup_file)
                    if restore_success:
                        print("✅ Manager relationships restored from backup!")
                    else:
                        print("❌ Failed to restore from backup!")
                except Exception as e:
                    print(f"❌ Restore failed: {e}")



def main():
    import sys

    # Check for help flag
    if '-h' in sys.argv or '--help' in sys.argv:
        print("Oracle Employee Data Sync Script")
        print("================================")
        print("Usage: python scripts/oracle_dumps/employee_dump_v2.py [OPTIONS]")
        print("")
        print("Options:")
        print("  -y, --yes    Auto-proceed without user confirmation prompts")
        print("  -h, --help   Show this help message")
        print("")
        print("This script:")
        print("• Validates current roster permissions and manager relationships")
        print("• Creates a backup of existing manager data")
        print("• Fetches employee data from Oracle HCM API")
        print("• Updates employee records and manager relationships")
        print("• Detects and handles employee offboarding")
        print("• Validates data integrity after sync")
        return

    # Check for -y flag
    auto_yes = '-y' in sys.argv or '--yes' in sys.argv

    # Run the async main function
    asyncio.run(main_async(auto_yes))

if __name__ == "__main__":
    main()
