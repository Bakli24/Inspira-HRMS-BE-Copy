import asyncio
import json
import logging
import time
import uuid
from datetime import datetime
from typing import Any, Dict, List

import pandas as pd
import requests
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import AsyncSessionLocal
from src.models import Employee
from src.services.manager_reassignment_service import ManagerReassignmentService

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

CSV_FILE_PATH = "scripts/oracle_data_dump/employee/excel_creation/manager_mapping_output.csv"

# Start code for API Fetching
from src.core.config import get_settings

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
        photos = worker.get("photos", [])
        other_accounts = worker.get("otherCommunicationAccounts", [])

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


# End code for API Fetching


async def get_employee_person_id_to_uuid_map(session: AsyncSession) -> dict[str, uuid.UUID]:
    """Fetches a mapping of Employee.employee_number (PersonId) to Employee.id (UUID)."""
    result = await session.execute(select(Employee.employee_number, Employee.id))
    employee_map = {employee_number: emp_uuid for employee_number, emp_uuid in result.all()}
    if not employee_map:
        logger.warning("No employees found in the database for mapping.")
    logger.info(f"Fetched {len(employee_map)} employees for ID mapping.")
    return employee_map


async def update_employee_managers_data(df: pd.DataFrame):
    """Main function to update employee manager data from CSV to the database."""
    logger.info(f"Starting employee manager data update from {CSV_FILE_PATH}")

    try:
        # df = pd.read_csv(CSV_FILE_PATH)
        logger.info(f"Successfully read {len(df)} rows from CSV file.")

        # Clean column names by stripping whitespace
        df.columns = df.columns.str.strip()

    except FileNotFoundError:
        logger.error(f"CSV file not found at {CSV_FILE_PATH}")
        return
    except Exception as e:
        logger.error(f"Error reading CSV file: {e}")
        return

    async with AsyncSessionLocal() as session:
        try:
            employee_person_id_to_uuid_map = await get_employee_person_id_to_uuid_map(session)

            updated_count = 0
            manager_changes = []  # Track manager changes for reassignment
            for index, row in df.iterrows():
                try:
                    employee_person_id = str(row["PersonId"]).strip().replace(".0", "")
                    manager_l1_person_id = (
                        str(row["manager_id"]).strip().replace(".0", "")
                        if pd.notna(row["manager_id"])
                        else None
                    )
                    manager_l2_person_id = (
                        str(row["L2_manager_id"]).strip().replace(".0", "")
                        if pd.notna(row["L2_manager_id"])
                        else None
                    )

                    employee_uuid = employee_person_id_to_uuid_map.get(employee_person_id)
                    if not employee_uuid:
                        logger.warning(
                            f"Skipping row {index + 2}: Employee with PersonId '{employee_person_id}' not found in database. Row data: {row.to_dict()}"
                        )
                        continue

                    manager_l1_uuid = None
                    if manager_l1_person_id:
                        manager_l1_uuid = employee_person_id_to_uuid_map.get(manager_l1_person_id)
                        if not manager_l1_uuid:
                            logger.warning(
                                f"Manager L1 with PersonId '{manager_l1_person_id}' not found in database for employee {employee_person_id}. Setting manager_l1_id to None."
                            )

                    manager_l2_uuid = None
                    if manager_l2_person_id:
                        manager_l2_uuid = employee_person_id_to_uuid_map.get(manager_l2_person_id)
                        if not manager_l2_uuid:
                            logger.warning(
                                f"Manager L2 with PersonId '{manager_l2_person_id}' not found in database for employee {employee_person_id}. Setting manager_l2_id to None."
                            )

                    # Fetch current manager_l1_id before updating to detect changes
                    current_employee_result = await session.execute(
                        select(Employee.manager_l1_id).where(Employee.id == employee_uuid)
                    )
                    current_employee_data = current_employee_result.one_or_none()
                    old_manager_l1_id = current_employee_data[0] if current_employee_data else None

                    # Update the employee's manager IDs
                    stmt = (
                        update(Employee)
                        .where(Employee.id == employee_uuid)
                        .values(
                            manager_l1_id=manager_l1_uuid,
                            manager_l2_id=manager_l2_uuid,
                            updated_at=datetime.utcnow(),  # Update timestamp
                        )
                    )
                    result = await session.execute(stmt)
                    if result.rowcount > 0:
                        updated_count += 1
                        logger.info(
                            f"Updated managers for employee {employee_person_id} (UUID: {employee_uuid}). L1: {manager_l1_person_id} ({manager_l1_uuid}), L2: {manager_l2_person_id} ({manager_l2_uuid})"
                        )

                        # Track manager change for reassignment
                        if old_manager_l1_id != manager_l1_uuid:
                            manager_changes.append({
                                "employee_id": employee_uuid,
                                "old_manager_id": old_manager_l1_id,
                                "new_manager_id": manager_l1_uuid,
                            })
                            logger.info(
                                f"Manager L1 changed for employee {employee_person_id}: {old_manager_l1_id} -> {manager_l1_uuid}"
                            )
                    else:
                        logger.warning(
                            f"No rows updated for employee {employee_person_id} (UUID: {employee_uuid}). This might indicate a race condition or data inconsistency."
                        )

                except KeyError as ke:
                    logger.error(
                        f"Missing expected column in CSV for row {index + 2}: {ke}. Row data: {row.to_dict()}"
                    )
                except Exception as ex:
                    logger.error(
                        f"Unexpected error processing row {index + 2}: {ex}. Row data: {row.to_dict()}"
                    )

            await session.commit()
            logger.info(
                f"Successfully updated {updated_count} employee manager records in the database."
            )

            # Reassign pending transactions for employees whose managers changed
            if manager_changes:
                logger.info(
                    f"Processing pending transaction reassignments for {len(manager_changes)} employees with manager changes..."
                )
                try:
                    reassignment_results = await ManagerReassignmentService.handle_bulk_manager_changes(
                        session=session,
                        employee_manager_changes=manager_changes,
                    )

                    total_reassignments = 0
                    for employee_id, counts in reassignment_results.items():
                        # Exclude 'fallback_used' from total count
                        total_for_employee = sum(v for k, v in counts.items() if k != 'fallback_used')
                        total_reassignments += total_for_employee

                        fallback_msg = " [L2 FALLBACK USED]" if counts.get('fallback_used', False) else ""
                        logger.info(
                            f"Employee {employee_id}: Reassigned {total_for_employee} pending transactions{fallback_msg} "
                            f"(Regularization: {counts['regularization']}, CompOff Credit: {counts['compoff_credit']}, "
                            f"CompOff Avail: {counts['compoff_avail']}, Leave: {counts['leave']}, "
                            f"Notifications: {counts['notifications']}, Approvals: {counts['approvals']})"
                        )

                    logger.info(
                        f"Successfully reassigned {total_reassignments} total pending transactions across all employees."
                    )
                except Exception as reassignment_error:
                    logger.error(
                        f"Error during pending transaction reassignment: {reassignment_error}. "
                        f"Manager updates were successful, but some pending transactions may still be assigned to old managers."
                    )
            else:
                logger.info("No manager changes detected, skipping pending transaction reassignment.")

        except Exception as e:
            await session.rollback()
            logger.error(f"Database transaction failed: {e}")


def main():
    # Configuration
    BASE_URL = (
        "https://eijs.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/publicWorkers"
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
        manager_map = df.set_index("DisplayName")["PersonId"].to_dict()
        df["manager_id"] = df["ManagerName"].map(manager_map)
        person_to_manager = df.set_index("PersonId")["ManagerName"].to_dict()

        # Step 4: Map L1 manager_id to L2 manager_id using the same mapping
        df["L2_manager_id"] = df["manager_id"].map(
            lambda x: manager_map.get(person_to_manager.get(x))
        )
        print("Number of NA before:", df["manager_id"].isna().sum())
        print("Number of NA before:", df["L2_manager_id"].isna().sum())
        print("Initial Dataframe type", df.dtypes)
        df["L2_manager_id"] = df["L2_manager_id"].astype("Int64")
        df["manager_id"] = df["manager_id"].astype("Int64")
        print("Initial Dataframe type", df.dtypes)
        print("Number of NA After:", df["manager_id"].isna().sum())
        print("Number of NA After:", df["L2_manager_id"].isna().sum())
        # Keep only the required columns
        df = df[["PersonId", "PersonNumber", "manager_id", "L2_manager_id"]]
        # df['manager_id'] = df['manager_id'].apply(lambda x: int(x) if isinstance(x, float) else x)
        # df['manager_id'] = df['manager_id'].astype('Int64')   # keeps NaN as <NA>
        # df['manager_id'] = df['manager_id'].astype(str).str.split('.').str[0].astype('Int64')
        # df['manager_id'] = (df['manager_id'].astype(str).str.split('.').str[0].replace('nan', pd.NA).astype('Int64'))
        df["L2_manager_id"] = df["L2_manager_id"].astype("Int64")
        asyncio.run(update_employee_managers_data(df))
        # asyncio.run(dump_employee_data(df=df))


if __name__ == "__main__":
    main()
    print("Script completed successfully.")
