#!/usr/bin/env python3
"""
Improved Department Data Importer - Handle duplicates gracefully
"""

import base64
import json
import os
import sys
import uuid
from datetime import datetime
from typing import Optional

import pandas as pd
import requests

from src.core.config import get_settings

# Start Code for API


settings = get_settings()

oracle_username = settings.oracle_username
oracle_password = settings.oracle_password


def create_basic_auth_header(username: str, password: str) -> str:
    """
    Create Basic Authentication header

    Args:
        username (str): Username for authentication
        password (str): Password for authentication

    Returns:
        str: Base64 encoded authentication string
    """
    credentials = f"{username}:{password}"
    encoded_credentials = base64.b64encode(credentials.encode("utf-8")).decode("utf-8")
    print(f"Encoded credentials: {encoded_credentials}")  # Debugging line
    return f"Basic {encoded_credentials}"


def fetch_departments_api(
    url: str, username: str = None, password: str = None, headers: Optional[dict] = None
) -> dict:
    """
    Fetch department data from the API

    Args:
        url (str): API endpoint URL
        username (str, optional): Username for Basic Authentication
        password (str, optional): Password for Basic Authentication
        headers (dict, optional): Additional HTTP headers

    Returns:
        dict: JSON response from the API
    """
    try:
        # Create headers with Basic Authentication if credentials provided
        auth_headers = {"Accept": "application/json", "Content-Type": "application/json"}

        if username and password:
            auth_headers["Authorization"] = create_basic_auth_header(username, password)

        # Add any additional headers
        if headers:
            auth_headers.update(headers)

        response = requests.get(url, headers=auth_headers)
        response.raise_for_status()  # Raises an HTTPError for bad responses
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching data from API: {e}")
        return None
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON response: {e}")
        return None


def convert_to_dataframe(api_data: dict) -> pd.DataFrame:
    """
    Convert API response to pandas DataFrame

    Args:
        api_data (dict): JSON response from the API

    Returns:
        pd.DataFrame: DataFrame containing department information
    """
    if not api_data or "items" not in api_data:
        print("No valid data found in API response")
        return pd.DataFrame()

    # Extract the items array
    departments = api_data["items"]

    # Create DataFrame from the items
    df = pd.DataFrame(departments)

    # Drop the 'links' column as it contains complex nested data
    if "links" in df.columns:
        df = df.drop("links", axis=1)

    return df


def fetch_all_departments(
    base_url: str, username: str = None, password: str = None, headers: Optional[dict] = None
) -> pd.DataFrame:
    """
    Fetch all departments by handling pagination

    Args:
        base_url (str): Base API URL without limit/offset parameters
        username (str, optional): Username for Basic Authentication
        password (str, optional): Password for Basic Authentication
        headers (dict, optional): Additional HTTP headers

    Returns:
        pd.DataFrame: DataFrame containing all department information
    """
    all_departments = []
    offset = 0
    limit = 50
    has_more = True

    while has_more:
        url = f"{base_url}?limit={limit}&offset={offset}"
        print(f"Fetching data from offset {offset}...")

        api_data = fetch_departments_api(url, username, password, headers)

        if api_data and "items" in api_data:
            all_departments.extend(api_data["items"])
            has_more = api_data.get("hasMore", False)
            offset += limit
        else:
            break

    if all_departments:
        # Create DataFrame from all departments
        df = pd.DataFrame(all_departments)

        # Drop the 'links' column as it contains complex nested data
        if "links" in df.columns:
            df = df.drop("links", axis=1)

        print(f"Total departments fetched: {len(all_departments)}")
        return df
    else:
        return pd.DataFrame()


# Example usage for fetching all data with pagination
def fetch_all_data_example():
    """
    Example function to fetch all departments using pagination
    """
    base_url = (
        "https://eijs-test.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/departmentsLov"
    )

    # Basic Authentication credentials
    username = oracle_username  # Replace with your actual username
    password = oracle_password  # Replace with your actual password

    # Additional headers if needed
    additional_headers = {
        # Add any additional headers here if required
        # 'X-Custom-Header': 'value'
    }

    print("Fetching all departments with pagination...")
    df_all = fetch_all_departments(base_url, username, password, additional_headers)

    if not df_all.empty:
        print(f"\nComplete DataFrame created with shape: {df_all.shape}")
        print("\nFirst 5 rows:")
        print(df_all.head())
        # df_all = df_all.drop_duplicates(subset=['PersonId'])
        # Save complete data
        # df_all.to_csv("all_departments_data.csv", index=False)
        print("All data saved to all_departments_data.csv")

        return df_all
    else:
        print("No data retrieved")
        return None


# Alternative method using environment variables for security

# End Code for API

# Add project root to path
project_root = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, project_root)


def import_departments_robust(df: pd.DataFrame):
    """Import departments with robust duplicate handling"""

    print("=" * 60)
    print("ROBUST DEPARTMENT IMPORTER")
    print("=" * 60)

    # Load CSV data first
    # csv_path = r'C:\Coding\HRMS_Oracle_API\departments_data.csv'

    try:
        # df = pd.read_csv(csv_path)
        print(f"Loaded {len(df)} rows from CSV")
        print("Columns found:", list(df.columns))

    except FileNotFoundError:
        # print(f"File not found: {csv_path}")
        return
    except Exception as e:
        print(f"CSV loading error: {e}")
        return

    # Import database connection
    try:
        from sqlalchemy import create_engine, text

        DATABASE_URL = settings.database_url
        engine = create_engine(DATABASE_URL)

        print("Database engine created!")

    except Exception as e:
        print(f"Database connection error: {e}")
        return

    try:
        stats = {"total": len(df), "success": 0, "skipped": 0, "failed": 0, "errors": []}

        # Track used codes within this import session to avoid duplicates in the same run
        used_codes = set()

        # Get count of existing departments for reporting
        with engine.connect() as conn:
            result = conn.execute(text("SELECT COUNT(*) FROM departments"))
            existing_count = result.scalar()
            print(f"Found {existing_count} existing departments in database")

        # Process each row individually with separate transactions
        for index, row in df.iterrows():
            try:
                with engine.connect() as conn:
                    trans = conn.begin()

                    try:
                        # Extract and clean data
                        name = str(row.get("Name", "")).strip()
                        code = str(row.get("SetCode", "")).strip()
                        description = (
                            str(row.get("SetName", "")).strip()
                            if pd.notna(row.get("SetName"))
                            else None
                        )

                        if name == "nan" or not name:
                            print(f"Row {index}: Missing name")
                            stats["failed"] += 1
                            continue

                        # Generate unique code within this import session
                        if code == "nan" or not code or code == "COMMON":
                            base_code = (
                                name.upper()
                                .replace(" ", "_")
                                .replace("-", "_")
                                .replace("&", "AND")[:15]
                            )
                            code = base_code
                            counter = 1
                            while code in used_codes:
                                code = f"{base_code}_{counter}"[:20]
                                counter += 1
                        else:
                            # Handle case where provided code already exists within this session
                            original_code = code
                            counter = 1
                            while code in used_codes:
                                code = f"{original_code}_{counter}"[:20]
                                counter += 1

                        used_codes.add(code)

                        if description == "nan":
                            description = None

                        # Parse status
                        status_val = str(row.get("Status", "A")).strip()
                        is_active = status_val.upper() in ["A", "ACTIVE", "Y", "YES", "1", "TRUE"]

                        # Parse date
                        effective_date = row.get("EffectiveStartDate")
                        if pd.notna(effective_date):
                            try:
                                if isinstance(effective_date, str):
                                    created_at = datetime.strptime(
                                        effective_date.strip(), "%Y-%m-%d"
                                    )
                                else:
                                    created_at = (
                                        effective_date.to_pydatetime()
                                        if hasattr(effective_date, "to_pydatetime")
                                        else datetime.now()
                                    )
                            except:
                                created_at = datetime.now()
                        else:
                            created_at = datetime.now()

                        # Generate UUID
                        dept_id = str(uuid.uuid4())

                        # Upsert using INSERT ... ON CONFLICT DO UPDATE
                        upsert_sql = text(
                            """
                            INSERT INTO departments (
                                id, name, code, description, is_active,
                                created_at, updated_at
                            ) VALUES (
                                :id, :name, :code, :description, :is_active,
                                :created_at, :updated_at
                            )
                            ON CONFLICT (code) DO UPDATE SET
                                name = EXCLUDED.name,
                                description = EXCLUDED.description,
                                is_active = EXCLUDED.is_active,
                                updated_at = EXCLUDED.updated_at
                        """
                        )

                        conn.execute(
                            upsert_sql,
                            {
                                "id": dept_id,
                                "name": name,
                                "code": code,
                                "description": description,
                                "is_active": is_active,
                                "created_at": created_at,
                                "updated_at": datetime.now(),
                            },
                        )

                        trans.commit()
                        stats["success"] += 1
                        print(f"Row {index}: Upserted '{name}' with code '{code}'")

                    except Exception as e:
                        trans.rollback()
                        error_msg = f"Row {index}: {str(e)}"
                        print(f"ERROR: {error_msg}")
                        stats["errors"].append(error_msg)
                        stats["failed"] += 1

            except Exception as e:
                error_msg = f"Row {index}: Connection error - {str(e)}"
                print(f"ERROR: {error_msg}")
                stats["errors"].append(error_msg)
                stats["failed"] += 1

        # Print results
        print("\n" + "=" * 50)
        print("FINAL RESULTS")
        print("=" * 50)
        print(f"Total rows: {stats['total']}")
        print(f"Successful: {stats['success']}")
        print(f"Failed: {stats['failed']}")

        if stats["total"] > 0:
            success_rate = (stats["success"] / stats["total"]) * 100
            print(f"Success rate: {success_rate:.1f}%")

        if stats["errors"] and len(stats["errors"]) <= 10:
            print(f"\nErrors:")
            for error in stats["errors"]:
                print(f"  - {error}")

        if stats["success"] > 0:
            print(f"\nSuccessfully processed (upserted) {stats['success']} departments!")

            # Show total count after upsert
            with engine.connect() as conn:
                result = conn.execute(text("SELECT COUNT(*) FROM departments"))
                final_count = result.scalar()
                print(f"\nTotal departments in database after upsert: {final_count}")
                
                # Show sample of departments
                result = conn.execute(
                    text("SELECT name, code, is_active FROM departments ORDER BY updated_at DESC LIMIT 10")
                )
                recent_depts = result.fetchall()
                print(f"\nMost recently updated departments:")
                for dept in recent_depts:
                    status = "Active" if dept[2] else "Inactive"
                    print(f"  - {dept[0]} ({dept[1]}) - {status}")

    except Exception as e:
        print(f"Critical error: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    print("Starting Robust Department Import...")
    print("This version handles duplicate codes gracefully")
    print("")
    df = fetch_all_data_example()
    import_departments_robust(df)
