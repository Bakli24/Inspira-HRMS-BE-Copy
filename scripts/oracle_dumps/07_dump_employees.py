import asyncio
import logging
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List

import pandas as pd
import requests
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.db.database import AsyncSessionLocal
from src.models import Department, Employee, Grade, LegalEmployer, Location

settings = get_settings()

oracle_username = settings.oracle_username
oracle_password = settings.oracle_password
# Start code Data Fetch from API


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

    def remove_links_recursively(self, data: Any) -> Any:
        """
        Recursively remove 'links' fields from nested dictionaries and lists
        """
        if isinstance(data, dict):
            # Create a new dict without 'links' key
            cleaned_data = {}
            for key, value in data.items():
                if key != "links":
                    cleaned_data[key] = self.remove_links_recursively(value)
            return cleaned_data
        elif isinstance(data, list):
            # Process each item in the list
            return [self.remove_links_recursively(item) for item in data]
        else:
            # Return primitive values as-is
            return data

    def fetch_total_results(self, limit: int = 1) -> int:
        """
        Fetch the total number of results available
        """
        url = f"{self.base_url}?expand=assignments,phones,photos,otherCommunicationAccounts&orderBy=PersonId&limit={limit}&offset=0&totalResults=true"

        try:
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()
            return data.get("totalResults", 0)
        except requests.exceptions.RequestException as e:
            print(f"Error fetching total results: {e}")
            return 0

    def fetch_batch(self, limit: int, offset: int) -> Dict[str, Any]:
        """
        Fetch a single batch of data
        """
        url = f"{self.base_url}?expand=assignments,phones,photos,otherCommunicationAccounts&orderBy=PersonId&limit={limit}&offset={offset}&totalResults=true"

        try:
            response = self.session.get(url)
            response.raise_for_status()
            data = response.json()

            # Remove links from the entire response
            cleaned_data = self.remove_links_recursively(data)
            return cleaned_data
        except requests.exceptions.RequestException as e:
            print(f"Error fetching batch (offset {offset}): {e}")
            return {}

    def flatten_worker_data(self, worker: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Flatten worker data with assignments, phones, etc. into rows
        """
        base_worker_data = {
            "PersonId": worker.get("PersonId"),
            "PersonNumber": worker.get("PersonNumber"),
            "LastName": worker.get("LastName"),
            "FirstName": worker.get("FirstName"),
            "Title": worker.get("Title"),
            "PreNameAdjunct": worker.get("PreNameAdjunct"),
            "Suffix": worker.get("Suffix"),
            "MiddleNames": worker.get("MiddleNames"),
            "Honors": worker.get("Honors"),
            "KnownAs": worker.get("KnownAs"),
            "DisplayName": worker.get("DisplayName"),
            "ListName": worker.get("ListName"),
            "OrderName": worker.get("OrderName"),
            "WorkEmail": worker.get("WorkEmail"),
            "Username": worker.get("Username"),
        }

        assignments = worker.get("assignments", [])
        phones = worker.get("phones", [])
        # photos = worker.get("photos", [])
        # other_accounts = worker.get("otherCommunicationAccounts", [])

        # If no assignments, create one row with basic worker data
        if not assignments:
            row = base_worker_data.copy()
            # Add phone data (first phone if available)
            if phones:
                phone = phones[0]
                row.update(
                    {
                        "PhoneId": phone.get("PhoneId"),
                        "PhonePrimaryFlag": phone.get("PrimaryFlag"),
                        "PhoneType": phone.get("PhoneType"),
                        "PhoneTypeMeaning": phone.get("PhoneTypeMeaning"),
                        "PhoneNumber": phone.get("PhoneNumber"),
                        "PhoneExtension": phone.get("Extension"),
                    }
                )
            return [row]

        # Create rows for each assignment
        flattened_rows = []
        for assignment in assignments:
            row = base_worker_data.copy()

            # Add assignment data
            row.update(
                {
                    "AssignmentId": assignment.get("AssignmentId"),
                    "AssignmentNumber": assignment.get("AssignmentNumber"),
                    "AssignmentName": assignment.get("AssignmentName"),
                    "LegalEmployerName": assignment.get("LegalEmployerName"),
                    "StartDate": assignment.get("StartDate"),
                    "PrimaryFlag": assignment.get("PrimaryFlag"),
                    "PrimaryAssignmentFlag": assignment.get("PrimaryAssignmentFlag"),
                    "WorkerType": assignment.get("WorkerType"),
                    "WorkerNumber": assignment.get("WorkerNumber"),
                    "WorkAtHomeFlag": assignment.get("WorkAtHomeFlag"),
                    "FullPartTime": assignment.get("FullPartTime"),
                    "ManagerName": assignment.get("ManagerName"),
                    "BusinessUnitName": assignment.get("BusinessUnitName"),
                    "DepartmentName": assignment.get("DepartmentName"),
                    "JobCode": assignment.get("JobCode"),
                    "JobName": assignment.get("JobName"),
                    "PositionCode": assignment.get("PositionCode"),
                    "PositionName": assignment.get("PositionName"),
                    "LocationCode": assignment.get("LocationCode"),
                    "LocationName": assignment.get("LocationName"),
                    "GradeCode": assignment.get("GradeCode"),
                    "GradeName": assignment.get("GradeName"),
                    "InternalBuilding": assignment.get("InternalBuilding"),
                    "InternalFloor": assignment.get("InternalFloor"),
                    "InternalOfficeNumber": assignment.get("InternalOfficeNumber"),
                    "InternalMailstop": assignment.get("InternalMailstop"),
                    "LocationAddressLine1": assignment.get("LocationAddressLine1"),
                    "LocationAddressLine2": assignment.get("LocationAddressLine2"),
                    "LocationAddressLine3": assignment.get("LocationAddressLine3"),
                    "LocationAddressLine4": assignment.get("LocationAddressLine4"),
                    "LocationRegion1": assignment.get("LocationRegion1"),
                    "LocationRegion2": assignment.get("LocationRegion2"),
                    "LocationRegion3": assignment.get("LocationRegion3"),
                    "LocationTownOrCity": assignment.get("LocationTownOrCity"),
                    "LocationPostalCode": assignment.get("LocationPostalCode"),
                    "LocationCountry": assignment.get("LocationCountry"),
                    "LocationLongPostalCode": assignment.get("LocationLongPostalCode"),
                    "LocationTimezoneCode": assignment.get("LocationTimezoneCode"),
                    "LocationSingleLineAddress": assignment.get("LocationSingleLineAddress"),
                    "LocationMultiLineAddress": assignment.get("LocationMultiLineAddress"),
                    "LengthOfServiceYears": assignment.get("LengthOfServiceYears"),
                    "LengthOfServiceMonths": assignment.get("LengthOfServiceMonths"),
                    "LengthOfServiceDays": assignment.get("LengthOfServiceDays"),
                    "MarkedAsFavoriteFlag": assignment.get("MarkedAsFavoriteFlag"),
                }
            )

            # Add primary phone data
            primary_phone = next(
                (phone for phone in phones if phone.get("PrimaryFlag")),
                phones[0] if phones else None,
            )
            if primary_phone:
                row.update(
                    {
                        "PhoneId": primary_phone.get("PhoneId"),
                        "PhonePrimaryFlag": primary_phone.get("PrimaryFlag"),
                        "PhoneType": primary_phone.get("PhoneType"),
                        "PhoneTypeMeaning": primary_phone.get("PhoneTypeMeaning"),
                        "PhoneNumber": primary_phone.get("PhoneNumber"),
                        "PhoneExtension": primary_phone.get("Extension"),
                    }
                )

            flattened_rows.append(row)

        return flattened_rows

    def fetch_all_data(self, batch_size: int = 250) -> pd.DataFrame:
        """
        Fetch all data from the Oracle HCM API and return as DataFrame
        """
        print("Fetching total results count...")
        total_results = self.fetch_total_results()

        if total_results == 0:
            print("No results found or error occurred.")
            return pd.DataFrame()

        print(f"Total results: {total_results}")
        print(f"Batch size: {batch_size}")
        print(f"Expected batches: {(total_results + batch_size - 1) // batch_size}")

        all_data = []
        offset = 0
        batch_number = 1

        while offset < total_results:
            print(f"Fetching batch {batch_number} (offset: {offset}, limit: {batch_size})")

            batch_data = self.fetch_batch(batch_size, offset)

            if not batch_data or "items" not in batch_data:
                print(f"No data in batch {batch_number}, stopping.")
                break

            items = batch_data["items"]
            print(f"Retrieved {len(items)} items in batch {batch_number}")

            # Flatten each worker's data
            for worker in items:
                flattened_rows = self.flatten_worker_data(worker)
                all_data.extend(flattened_rows)

            # Update offset for next batch
            offset += batch_size
            batch_number += 1

            # Small delay to be respectful to the API
            time.sleep(0.1)

            # Check if we got fewer items than requested (last batch)
            if len(items) < batch_size:
                print("Reached last batch.")
                break

        print(f"Total flattened rows collected: {len(all_data)}")

        # Create DataFrame
        if all_data:
            df = pd.DataFrame(all_data)
            df = df.drop_duplicates(subset=["PersonId"])
            df = df.reset_index(drop=True)
            print(f"DataFrame created with shape: {df.shape}")
            return df
        else:
            print("No data collected.")
            return pd.DataFrame()

    def save_data(self, df: pd.DataFrame, filename: str = "oracle_hcm_data.csv"):
        """
        Save DataFrame to CSV file
        """
        if not df.empty:
            df.to_csv(filename, index=False)
            print(f"Data saved to {filename}")
        else:
            print("No data to save.")


# end code Data Fetch from API

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

CSV_FILE_PATH = "scripts/oracle_data_dump/employee/excel_creation/oracle_hcm_complete_data_new.csv"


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
    """Fetches a mapping of DisplayName (constructed from first_name and last_name) to employee ID for managers."""
    result = await session.execute(select(Employee.first_name, Employee.last_name, Employee.id))
    manager_map = {}
    for first_name, last_name, emp_id in result.all():
        # Construct display name similar to the Employee model's property
        display_name = f"{first_name} {last_name}"
        manager_map[display_name] = emp_id

    if not manager_map:
        logger.warning("No employees found for manager mapping.")
    logger.info(f"Fetched {len(manager_map)} employees for manager mapping.")
    return manager_map


async def dump_employee_data(df: pd.DataFrame):
    """Main function to dump employee data from CSV to the database."""
    logger.info(f"Starting employee data dump from {CSV_FILE_PATH}")

    try:
        # df = pd.read_csv(CSV_FILE_PATH)
        logger.info(f"Successfully read {len(df)} rows from CSV file.")

        # Remove duplicate PersonNumber entries from the DataFrame, keeping the first occurrence
        initial_rows = len(df)
        df.drop_duplicates(subset=["PersonNumber"], keep="first", inplace=True)
        if len(df) < initial_rows:
            logger.warning(
                f"Removed {initial_rows - len(df)} duplicate PersonNumber entries from CSV data."
            )

    except FileNotFoundError:
        logger.error(f"CSV file not found at {CSV_FILE_PATH}")
        return
    except Exception as e:
        logger.error(f"Error reading CSV file: {e}")
        return

    async with AsyncSessionLocal() as session:
        try:
            admin_id = await get_admin_employee_id(session)
            department_map = await get_department_map(session)
            grade_map = await get_grade_map(session)
            location_map = await get_location_map(session)
            legal_employer_map = await get_legal_employer_map(session)
            manager_map = await get_manager_map(session)

            employees_to_add = []
            for index, row in df.iterrows():
                try:
                    employee_id_csv = str(row["PersonNumber"]).strip()
                    employee_number_csv = str(row["PersonId"]).strip()
                    username_csv = str(row["Username"]).strip()

                    work_email_csv = row["WorkEmail"]
                    # Convert pandas NaN or None to Python None, then strip if it's a string
                    if pd.isna(work_email_csv):
                        work_email_csv = None
                    else:
                        work_email_csv = str(work_email_csv).strip()
                        if work_email_csv.lower() == "none" or not work_email_csv:
                            work_email_csv = None

                    # Validate WorkEmail: must not be None for unique constraint
                    if work_email_csv is None:
                        logger.warning(
                            f"Skipping row {index + 2}: WorkEmail is missing or invalid for employee {employee_number_csv}. A valid email is required. Row data: {row.to_dict()}"
                        )
                        continue

                    # Check if employee already exists by employee_id, username, or email
                    existing_employee = await session.execute(
                        select(Employee.id).where(
                            (Employee.employee_id == employee_id_csv)
                            | (Employee.username == username_csv)
                            | (Employee.email == work_email_csv)
                        )
                    )
                    if existing_employee.scalar_one_or_none():
                        logger.warning(
                            f"Skipping row {index + 2}: Employee with PersonId '{employee_id_csv}', Username '{username_csv}', or Email '{work_email_csv}' already exists. Row data: {row.to_dict()}"
                        )
                        continue

                    # Foreign key lookups
                    department_id = department_map.get(str(row["DepartmentName"]).strip())
                    if not department_id:
                        logger.warning(
                            f"Department '{row['DepartmentName']}' not found for employee {employee_number_csv}. Setting department_id to None."
                        )

                    grade_id = grade_map.get(str(row["GradeCode"]).strip())
                    if not grade_id:
                        logger.warning(
                            f"GradeCode '{row['GradeCode']}' not found for employee {employee_number_csv}. Setting grade_id to None."
                        )

                    base_location_id = location_map.get(str(row["LocationCode"]).strip())
                    if not base_location_id:
                        logger.warning(
                            f"Base LocationCode '{row['LocationCode']}' not found for employee {employee_number_csv}. Setting base_location_id to None."
                        )

                    work_location_id = location_map.get(
                        str(row["LocationCode"]).strip()
                    )  # Assuming work_location is same as base_location for now
                    if not work_location_id:
                        logger.warning(
                            f"Work LocationCode '{row['LocationCode']}' not found for employee {employee_number_csv}. Setting work_location_id to None."
                        )

                    legal_employer_id = legal_employer_map.get(
                        str(row["LegalEmployerName"]).strip()
                    )
                    if not legal_employer_id:
                        logger.warning(
                            f"LegalEmployerName '{row['LegalEmployerName']}' not found for employee {employee_number_csv}. Setting legal_employer_id to None."
                        )

                    manager_l1_id = manager_map.get(str(row["ManagerName"]).strip())
                    if not manager_l1_id:
                        logger.warning(
                            f"ManagerName '{row['ManagerName']}' not found for employee {employee_number_csv}. Setting manager_l1_id to None."
                        )

                    # Date conversions
                    date_joined = (
                        pd.to_datetime(row["StartDate"]).date()
                        if pd.notna(row["StartDate"])
                        else None
                    )
                    termination_date = (
                        pd.to_datetime(row["TerminationDate"]).date()
                        if pd.notna(row.get("TerminationDate"))
                        else None
                    )
                    date_of_birth = (
                        pd.to_datetime(row["DateOfBirth"]).date()
                        if pd.notna(row.get("DateOfBirth"))
                        else None
                    )
                    date_of_confirmation = (
                        pd.to_datetime(row["DateOfConfirmation"]).date()
                        if pd.notna(row.get("DateOfConfirmation"))
                        else None
                    )

                    # Boolean conversions
                    # primary_flag = str(row["PrimaryFlag"]).strip().lower() == "true"
                    # primary_assignment_flag = (
                    #     str(row["PrimaryAssignmentFlag"]).strip().lower() == "true"
                    # )
                    # work_at_home_flag = (
                    #     str(row.get("WorkAtHomeFlag", "False")).strip().lower() == "true"
                    # )  # Default to False if not present
                    is_active = True  # Assuming all dumped employees are active initially

                    # Map CSV columns to Employee model fields
                    employee_data = {
                        "employee_id": employee_id_csv,
                        "employee_number": employee_number_csv,
                        "title": str(row["Title"]).strip() if pd.notna(row["Title"]) else None,
                        "first_name": str(row["FirstName"]).strip(),
                        "middle_name": (
                            str(row["MiddleNames"]).strip()
                            if pd.notna(row["MiddleNames"])
                            else None
                        ),
                        "last_name": str(row["LastName"]).strip(),
                        "suffix": str(row["Suffix"]).strip() if pd.notna(row["Suffix"]) else None,
                        "preferred_name": (
                            str(row["KnownAs"]).strip() if pd.notna(row["KnownAs"]) else None
                        ),
                        "email": str(row["WorkEmail"]).strip(),
                        "personal_email": None,  # Not in CSV
                        "phone": (
                            str(row["PhoneNumber"]).strip()
                            if pd.notna(row["PhoneNumber"])
                            else None
                        ),
                        "mobile": None,  # Not explicitly in CSV, using Phone for now
                        "emergency_contact_name": None,
                        "emergency_contact_phone": None,
                        "emergency_contact_relation": None,
                        "username": username_csv,
                        "password_hash": None,  # Set to None for first-time setup
                        "is_password_set": False,
                        "password_reset_token": None,
                        "password_reset_expires": None,
                        "last_login": None,
                        "login_attempts": 0,
                        "is_locked": False,
                        "date_of_birth": date_of_birth,
                        "gender": None,  # Not in CSV
                        "marital_status": None,  # Not in CSV
                        "nationality": None,  # Not in CSV
                        "date_joined": date_joined,
                        "date_of_confirmation": date_of_confirmation,
                        "employment_type": "FULL_TIME",  # Defaulting to FULL_TIME
                        "status": "ACTIVE",  # Defaulting to ACTIVE
                        "termination_date": termination_date,
                        "termination_reason": None,
                        "notice_period_days": 30,  # Default value
                        "department_id": department_id,
                        "grade_id": grade_id,
                        "base_location_id": base_location_id,
                        "current_project_id": None,  # Set to None as requested
                        "legal_employer_id": legal_employer_id,
                        "manager_l1_id": manager_l1_id,
                        "manager_l2_id": None,  # Set to None as requested
                        "hr_partner_id": None,  # Set to None as requested
                        "job_title": (
                            str(row["JobName"]).strip() if pd.notna(row["JobName"]) else None
                        ),
                        "job_description": None,
                        "skills": None,
                        "certifications": None,
                        "is_remote_eligible": False,  # Default to False
                        "work_from_home_days": 0,  # Default to 0
                        "work_location_id": work_location_id,
                        "is_active": is_active,
                        "is_admin": False,
                        "is_hr": False,
                        "is_manager": False,
                        "is_finance": False,
                        "is_system_user": True,
                        "bio": None,
                        "profile_picture_url": None,
                        "linkedin_url": None,
                        "created_by": admin_id,
                        "created_at": datetime.utcnow(),
                        "updated_at": datetime.utcnow(),
                    }

                    employees_to_add.append(Employee(**employee_data))

                except KeyError as ke:
                    logger.error(
                        f"Missing expected column in CSV for row {index + 2}: {ke}. Row data: {row.to_dict()}"
                    )
                except ValueError as ve:
                    logger.error(
                        f"Data type conversion error for row {index + 2}: {ve}. Row data: {row.to_dict()}"
                    )
                except Exception as ex:
                    logger.error(
                        f"Unexpected error processing row {index + 2}: {ex}. Row data: {row.to_dict()}"
                    )

            if employees_to_add:
                # Insert employees one by one to handle unique constraint violations gracefully
                successful_inserts = 0
                failed_inserts = 0

                for employee in employees_to_add:
                    try:
                        session.add(employee)
                        await session.commit()
                        successful_inserts += 1
                    except Exception as insert_error:
                        await session.rollback()
                        failed_inserts += 1
                        logger.warning(
                            f"Failed to insert employee {employee.email} (ID: {employee.employee_id}): {insert_error}"
                        )

                logger.info(
                    f"Successfully dumped {successful_inserts} employees into the database."
                )
                if failed_inserts > 0:
                    logger.info(
                        f"Failed to insert {failed_inserts} employees due to constraint violations or other errors."
                    )
            else:
                logger.info("No employees to add after processing CSV data.")

        except Exception as e:
            await session.rollback()
            logger.error(f"Database transaction failed: {e}")


def main():
    # Configuration
    BASE_URL = (
        "https://eijs-test.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/publicWorkers"
    )

    # Option 1: Using Bearer Token
    # fetcher = OracleHCMDataFetcher(BASE_URL, auth_token="YOUR_BEARER_TOKEN")

    # Option 2: Using Basic Authentication
    fetcher = OracleHCMDataFetcher(BASE_URL, username=oracle_username, password=oracle_password)

    # Option 3: No authentication (for testing/development)
    # fetcher = OracleHCMDataFetcher(BASE_URL)

    # Fetch all data
    print("Starting data fetch...")
    df = fetcher.fetch_all_data(batch_size=250)

    # Display basic info about the DataFrame
    if not df.empty:
        print("\nDataFrame Info:")
        print(f"Shape: {df.shape}")
        print(f"Columns: {list(df.columns)}")
        print("\nFirst few rows:")
        print(df.head())
        asyncio.run(dump_employee_data(df=df))

        # Save to CSV
        # fetcher.save_data(df, "oracle_hcm_complete_data_new.csv")

        # Optional: Save sample data for inspection
        # if len(df) > 100:
        #     sample_df = df.head(100)
        #     fetcher.save_data(sample_df, "oracle_hcm_sample_data.csv")
        #     print("Sample data (first 100 rows) saved to oracle_hcm_sample_data.csv")

    return df


if __name__ == "__main__":
    # asyncio.run(dump_employee_data())
    main()
