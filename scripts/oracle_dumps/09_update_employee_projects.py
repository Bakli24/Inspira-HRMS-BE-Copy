import asyncio
import logging
import math
import uuid
from datetime import datetime

import pandas as pd
import requests
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.db.database import AsyncSessionLocal
from src.models import Employee, Project

settings = get_settings()

oracle_username = settings.oracle_username
oracle_password = settings.oracle_password
# Start code Data Fetch from API


def fetch_oracle_projects(username, password, base_url, fields, limit=150):
    """
    Fetches project data from the Oracle API with pagination.
    """
    all_projects = []
    offset = 0
    total_results = None

    print(f"Starting data fetch from {base_url}...")

    while True:
        params = {
            "fields": fields,
            "limit": limit,
            "offset": offset,
            "totalResults": "true",  # Request total results for better pagination control
        }
        headers = {"Accept": "application/json"}

        try:
            response = requests.get(
                base_url, auth=(username, password), params=params, headers=headers
            )
            response.raise_for_status()  # Raise an exception for HTTP errors (4xx or 5xx)
            data = response.json()

            if total_results is None and "totalResults" in data:
                total_results = data["totalResults"]
                # total_results = 300 # Hardcoded for testing; replace with data['totalResults'] when available
                print(f"Total results expected: {total_results}")

            projects_batch = data.get("items", [])
            if not projects_batch:
                print("No more projects in this batch. Ending fetch.")
                break

            all_projects.extend(projects_batch)
            print(
                f"Fetched {len(projects_batch)} projects. Total fetched so far: {len(all_projects)}"
            )

            if total_results is not None and len(all_projects) >= total_results:
                print("All expected results fetched.")
                break

            if len(projects_batch) < limit:
                print("Last batch was smaller than limit. Ending fetch.")
                break

            offset += limit

        except requests.exceptions.HTTPError as http_err:
            print(f"HTTP error occurred: {http_err}")
            print(f"Response content: {response.text}")
            break
        except requests.exceptions.ConnectionError as conn_err:
            print(f"Connection error occurred: {conn_err}")
            break
        except requests.exceptions.Timeout as timeout_err:
            print(f"Timeout error occurred: {timeout_err}")
            break
        except requests.exceptions.RequestException as req_err:
            print(f"An unexpected error occurred: {req_err}")
            break
        except ValueError as json_err:
            print(f"JSON decoding error: {json_err}")
            print(f"Response content: {response.text}")
            break

    print(f"Finished fetching. Total projects collected: {len(all_projects)}")
    return all_projects


def process_project_data(projects_data):
    """
    Processes the raw project data to extract required fields for each team member.
    """
    processed_records = []
    for project in projects_data:
        project_name = project.get("ProjectName")
        project_number = project.get("ProjectNumber")
        team_members = project.get("ProjectTeamMembers", [])

        if not team_members:
            # If a project has no team members, still include it with nulls for person data
            processed_records.append(
                {
                    "ProjectName": project_name,
                    "ProjectNumber": project_number,
                    "PersonId": None,
                    "PersonName": None,
                }
            )
        else:
            for member in team_members:
                person_id = member.get("PersonId")
                person_name = member.get("PersonName")
                processed_records.append(
                    {
                        "ProjectName": project_name,
                        "ProjectNumber": project_number,
                        "PersonId": person_id,
                        "PersonName": person_name,
                    }
                )
    return processed_records


# End code Data Fetch from API


# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

EXCEL_FILE_PATH = "scripts/oracle_data_dump/employee/excel_creation/oracle_projects_data.xlsx"


async def get_employee_person_id_to_uuid_map(session: AsyncSession) -> dict[str, uuid.UUID]:
    """Fetches a mapping of Employee.employee_number (PersonId) to Employee.id (UUID)."""
    result = await session.execute(select(Employee.employee_number, Employee.id))
    employee_map = {employee_number: emp_uuid for employee_number, emp_uuid in result.all()}
    if not employee_map:
        logger.warning("No employees found in the database for mapping.")
    logger.info(f"Fetched {len(employee_map)} employees for ID mapping.")
    return employee_map


async def get_project_code_to_uuid_map(session: AsyncSession) -> dict[str, uuid.UUID]:
    """Fetches a mapping of Project.project_code to Project.id (UUID)."""
    result = await session.execute(select(Project.project_code, Project.id))
    project_map = {project_code: proj_uuid for project_code, proj_uuid in result.all()}
    if not project_map:
        logger.warning("No projects found in the database for mapping.")
    logger.info(f"Fetched {len(project_map)} projects for ID mapping.")
    return project_map


async def update_employee_projects_data(df: pd.DataFrame):
    """Main function to update employee project data from Excel to the database."""
    logger.info(f"Starting employee project data update from {EXCEL_FILE_PATH}")

    try:
        # df = pd.read_excel()
        logger.info(f"Successfully read {len(df)} rows from Excel file.")

        # Clean column names by stripping whitespace
        df.columns = df.columns.str.strip()

    except FileNotFoundError:
        logger.error(f"Excel file not found at {EXCEL_FILE_PATH}")
        return
    except Exception as e:
        logger.error(f"Error reading Excel file: {e}")
        return

    async with AsyncSessionLocal() as session:
        try:
            employee_person_id_to_uuid_map = await get_employee_person_id_to_uuid_map(session)
            project_code_to_uuid_map = await get_project_code_to_uuid_map(session)

            # Group projects by employee PersonId
            employee_projects = {}
            for index, row in df.iterrows():
                try:
                    employee_person_id = str(row["PersonId"]).strip().replace(".0", "")
                    project_number = (
                        str(row["ProjectNumber"]).strip()
                        if pd.notna(row["ProjectNumber"])
                        else None
                    )

                    if not employee_person_id:
                        logger.warning(
                            f"Skipping row {index + 2}: Missing PersonId. Row data: {row.to_dict()}"
                        )
                        continue

                    if employee_person_id not in employee_projects:
                        employee_projects[employee_person_id] = []

                    if project_number:
                        project_uuid = project_code_to_uuid_map.get(project_number)
                        if project_uuid:
                            employee_projects[employee_person_id].append(project_uuid)
                        else:
                            logger.warning(
                                f"ProjectNumber '{project_number}' not found in database for employee {employee_person_id}. Skipping this project for the employee."
                            )
                    else:
                        logger.warning(
                            f"Skipping project for row {index + 2}: Missing ProjectNumber for employee {employee_person_id}. Row data: {row.to_dict()}"
                        )

                except KeyError as ke:
                    logger.error(
                        f"Missing expected column in Excel for row {index + 2}: {ke}. Row data: {row.to_dict()}"
                    )
                except Exception as ex:
                    logger.error(
                        f"Unexpected error processing row {index + 2}: {ex}. Row data: {row.to_dict()}"
                    )

            updated_count = 0
            for employee_person_id, project_uuids in employee_projects.items():
                employee_uuid = employee_person_id_to_uuid_map.get(employee_person_id)
                if not employee_uuid:
                    logger.warning(
                        f"Skipping update for PersonId '{employee_person_id}': Employee not found in database."
                    )
                    continue

                # Ensure uniqueness of project UUIDs if multiple entries for same employee-project exist in Excel
                unique_project_uuids = list(set(project_uuids))

                # Update the employee's current_project_id with the list of project UUIDs
                stmt = (
                    update(Employee)
                    .where(Employee.id == employee_uuid)
                    .values(
                        current_project_id=unique_project_uuids,
                        updated_at=datetime.utcnow(),  # Update timestamp
                    )
                )
                result = await session.execute(stmt)
                if result.rowcount > 0:
                    updated_count += 1
                    logger.info(
                        f"Updated current_project_id for employee {employee_person_id} (UUID: {employee_uuid}) with {len(unique_project_uuids)} projects."
                    )
                else:
                    logger.warning(
                        f"No rows updated for employee {employee_person_id} (UUID: {employee_uuid}). This might indicate a race condition or data inconsistency."
                    )

            await session.commit()
            logger.info(
                f"Successfully updated {updated_count} employee project records in the database."
            )

        except Exception as e:
            await session.rollback()
            logger.error(f"Database transaction failed: {e}")


def main():
    # API Configuration
    ORACLE_API_URL = (
        "https://eijs-test.fa.em2.oraclecloud.com:443/fscmRestApi/resources/11.13.18.05/projects"
    )
    API_USERNAME = oracle_username
    API_PASSWORD = oracle_password
    API_FIELDS = "ProjectName,ProjectNumber,ProjectTeamMembers"
    BATCH_SIZE = 150
    OUTPUT_EXCEL_FILE = "oracle_projects_data.xlsx"

    print("Fetching data from Oracle API...")
    projects = fetch_oracle_projects(
        API_USERNAME, API_PASSWORD, ORACLE_API_URL, API_FIELDS, BATCH_SIZE
    )

    if projects:
        print("Processing fetched project data...")
        processed_data = process_project_data(projects)

        print(f"Creating DataFrame with {len(processed_data)} records...")
        df = pd.DataFrame(processed_data)
        asyncio.run(update_employee_projects_data(df))

    else:
        print("No projects fetched. Excel file not generated.")


if __name__ == "__main__":
    main()
    print("Script completed successfully.")
