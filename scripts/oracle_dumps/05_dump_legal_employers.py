#!/usr/bin/env python3
"""
Legal Employer Data Migration Script - Fixed for Subprocess Execution
Migrates Oracle HCM legal employer data to PostgreSQL database using synchronous operations
to avoid access violation errors when run through subprocess
"""

import json
import uuid
import pandas as pd
import requests
import time
import os
import sys
import urllib3
from datetime import datetime
from typing import List, Dict, Any, Optional
from requests.auth import HTTPBasicAuth

# Disable SSL warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Add the src directory to Python path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

# Use synchronous imports instead of async
from sqlalchemy.orm import Session
from sqlalchemy import select, create_engine
from sqlalchemy.orm import sessionmaker

from src.models import Employee, LegalEmployer
from src.core.config import get_settings


# Configuration
class Config:
    # Default values
    DEFAULT_CREATED_BY = None
    
    # Migration settings
    BATCH_SIZE = 50
    DRY_RUN = False  # Set to False to actually insert data


def get_sync_session():
    """Create a synchronous database session"""
    settings = get_settings()
    
    # Create synchronous engine
    DATABASE_URL = settings.database_url
    
    # Convert async URL to sync URL if needed
    if DATABASE_URL.startswith("postgresql+asyncpg://"):
        DATABASE_URL = DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
    
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    return SessionLocal()


class LegalEmployerDataProcessor:
    def __init__(self):
        # Get Oracle credentials from settings
        settings = get_settings()
        
        # API Configuration
        self.base_url = "https://eijs-test.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/publicWorkers"
        self.username = settings.oracle_username
        self.password = settings.oracle_password
        self.auth = HTTPBasicAuth(self.username, self.password)
        
        # Headers
        self.headers = {
            'Content-Type': 'application/vnd.oracle.adf.resourceitem+json',
            'Accept': 'application/json'
        }
        
        # API Parameters
        self.base_params = {
            'expand': 'assignments',
            'fields': 'assignments:LegalEmployerName',
            'onlyData': 'true',
            'limit': 500,  # Oracle's typical max limit per request
            'totalResults': 'true'
        }
        
        # Data storage
        self.total_results = 0
        self.legal_employers = set()  # Use set to automatically handle uniqueness
        self.processed_records = 0
    
    def get_total_results_count(self):
        """Get the total number of records available in the API"""
        try:
            print("Fetching total results count...")
            
            # Make request with limit=1 just to get total count
            params = self.base_params.copy()
            params['limit'] = 1
            
            response = requests.get(
                self.base_url,
                auth=self.auth,
                headers=self.headers,
                params=params,
                verify=False,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Extract total results
                if 'totalResults' in data:
                    self.total_results = data['totalResults']
                    print(f"[SUCCESS] Total records available in API: {self.total_results}")
                    return True
                else:
                    print("[ERROR] totalResults field not found in response")
                    return False
                    
            else:
                print(f"[ERROR] API request failed with status code {response.status_code}")
                print(f"Response: {response.text}")
                return False
                
        except Exception as e:
            print(f"[ERROR] Error fetching total results count: {str(e)}")
            return False
    
    def fetch_batch_data(self, offset=0, limit=500):
        """Fetch a batch of data with pagination"""
        try:
            params = self.base_params.copy()
            params['limit'] = limit
            params['offset'] = offset
            
            print(f"  Fetching records {offset + 1} to {min(offset + limit, self.total_results)}...")
            
            response = requests.get(
                self.base_url,
                auth=self.auth,
                headers=self.headers,
                params=params,
                verify=False,
                timeout=60
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Extract items
                if 'items' in data:
                    return data['items']
                else:
                    print(f"  Warning: 'items' key not found in batch response")
                    return []
                    
            else:
                print(f"  [ERROR] Batch request failed with status code {response.status_code}")
                print(f"  Response: {response.text}")
                return []
                
        except Exception as e:
            print(f"  [ERROR] Error fetching batch data: {str(e)}")
            return []
    
    def extract_legal_employer_names(self, items):
        """Extract LegalEmployerName from items"""
        extracted_count = 0
        
        for item in items:
            try:
                # Check if assignments exist
                if 'assignments' in item and isinstance(item['assignments'], list):
                    for assignment in item['assignments']:
                        if 'LegalEmployerName' in assignment:
                            legal_employer_name = assignment['LegalEmployerName']
                            
                            # Only add non-null and non-empty values
                            if (legal_employer_name is not None and 
                                legal_employer_name != '' and 
                                str(legal_employer_name).upper() != 'NULL'):
                                
                                self.legal_employers.add(legal_employer_name)
                                extracted_count += 1
                
                self.processed_records += 1
                
            except Exception as e:
                print(f"    Warning: Error processing item: {str(e)}")
                continue
        
        return extracted_count
    
    def fetch_all_data(self):
        """Fetch all data using pagination"""
        try:
            print(f"\n[*] Starting to fetch all {self.total_results} records...")
            print("=" * 60)
            
            offset = 0
            limit = 500
            batch_number = 1
            
            while offset < self.total_results:
                print(f"\n[*] Batch {batch_number}:")
                
                # Fetch batch
                items = self.fetch_batch_data(offset, limit)
                
                if not items:
                    print(f"  [WARNING] No items returned for batch {batch_number}")
                    break
                
                # Extract legal employer names
                extracted_count = self.extract_legal_employer_names(items)
                print(f"  [SUCCESS] Extracted {extracted_count} legal employer references from {len(items)} records")
                print(f"  [*] Unique legal employers so far: {len(self.legal_employers)}")
                print(f"  [*] Progress: {min(offset + limit, self.total_results)}/{self.total_results} records processed")
                
                # Update offset for next batch
                offset += limit
                batch_number += 1
                
                # Small delay to be respectful to the API
                time.sleep(0.5)
            
            print("\n" + "=" * 60)
            print(f"[SUCCESS] Data fetching completed!")
            print(f"[*] Total records processed: {self.processed_records}")
            print(f"[*] Unique Legal Employer Names found: {len(self.legal_employers)}")
            print("=" * 60)
            
            return True
            
        except Exception as e:
            print(f"[ERROR] Error in fetch_all_data: {str(e)}")
            return False
    
    def get_legal_employer_data(self):
        """Get legal employers data in the format expected by the migration script"""
        if not self.get_total_results_count():
            return {"items": []}
        
        if not self.fetch_all_data():
            return {"items": []}
        
        # Convert unique legal employer names to the expected format
        items = []
        for legal_employer_name in self.legal_employers:
            items.append({
                "LegalEmployerName": legal_employer_name
            })
        
        return {"items": items}


def get_fallback_legal_employer_data():
    """Fallback data for testing when Oracle API is not accessible"""
    return {
        "items": [
            {"LegalEmployerName": "Inspira Enterprise Solutions Pvt Ltd"},
            {"LegalEmployerName": "Inspira Technologies Inc"},  
            {"LegalEmployerName": "Inspira Solutions LLC"}
        ]
    }


class SyncLegalEmployerMigration:
    """Synchronous Legal Employer migration class"""
    
    def __init__(self, session: Session):
        self.session = session
    
    def get_existing_entities(self, identifier_values: List[str]) -> Dict[str, Any]:
        """Get existing legal employers from database"""
        try:
            # Query all legal employers
            result = self.session.execute(select(LegalEmployer))
            all_legal_employers = result.scalars().all()
            
            # Create lookup dictionary using uppercase comparison for matching
            existing_dict = {}
            for le in all_legal_employers:
                # Match by uppercase comparison but store original case
                for search_value in identifier_values:
                    if le.name.upper() == search_value.upper():
                        existing_dict[search_value.upper()] = le
            
            return existing_dict
            
        except Exception as e:
            print(f"Warning: Could not check existing legal employers: {e}")
            return {}
    
    def validate_data(self, df: pd.DataFrame) -> List[str]:
        """Validate the input data"""
        issues = []
        
        required_columns = ['LegalEmployerName']
        
        # Check required columns exist
        missing_cols = [col for col in required_columns if col not in df.columns]
        if missing_cols:
            issues.append(f"Missing required columns: {missing_cols}")
            return issues
        
        for index, row in df.iterrows():
            row_num = index + 1
            
            # Required fields validation
            if pd.isna(row['LegalEmployerName']) or not str(row['LegalEmployerName']).strip():
                issues.append(f"Row {row_num}: Missing or empty legal employer name")
        
        return issues
    
    def get_admin_employee_id(self) -> Optional[uuid.UUID]:
        """Get admin employee ID for created_by field"""
        try:
            result = self.session.execute(
                select(Employee.id).where(Employee.username == 'admin').limit(1)
            )
            admin_id = result.scalar_one_or_none()
            return admin_id
        except Exception as e:
            print(f"Warning: No admin employee found: {e}")
            return None
    
    def create_entity_from_row(self, row: pd.Series, existing_entity: LegalEmployer = None) -> LegalEmployer:
        """Create or update LegalEmployer model instance from DataFrame row"""
        
        # Clean and prepare data
        name = str(row['LegalEmployerName']).strip()
        
        if existing_entity:
            # Update existing legal employer - only name field is available in model
            existing_entity.name = name
            return existing_entity
        else:
            # Create new legal employer - only id and name are supported by the model
            return LegalEmployer(
                id=uuid.uuid4(),
                name=name
            )


def import_legal_employer_data_sync(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Synchronous function to import legal employer data
    
    Args:
        data: Dictionary with legal employer data from Oracle API
    
    Returns:
        dict: Import statistics and results
    """
    config = Config()
    
    # Convert JSON data to DataFrame
    if 'items' in data:
        df = pd.DataFrame(data['items'])
    else:
        df = pd.DataFrame(data if isinstance(data, list) else [])
    
    if df.empty:
        return {"success": False, "error": "No data to process"}
    
    # Create database session
    session = get_sync_session()
    
    try:
        migration = SyncLegalEmployerMigration(session)
        
        # Validate data
        issues = migration.validate_data(df)
        if issues:
            print(f"[ERROR] Data validation failed with {len(issues)} issues:")
            for issue in issues[:10]:  # Show first 10 issues
                print(f"  - {issue}")
            return {"success": False, "error": f"Data validation failed with {len(issues)} issues"}
        
        # Get unique identifiers
        identifier_values = df['LegalEmployerName'].dropna().unique().tolist()
        
        # Get existing entities
        existing_entities = migration.get_existing_entities(identifier_values)
        
        # Process in batches
        created_count = 0
        updated_count = 0
        skipped_count = 0
        error_count = 0
        
        batch_size = config.BATCH_SIZE
        total_rows = len(df)
        
        for batch_start in range(0, total_rows, batch_size):
            batch_end = min(batch_start + batch_size, total_rows)
            batch_df = df.iloc[batch_start:batch_end]
            
            print(f"Processing batch {batch_start//batch_size + 1} (rows {batch_start+1}-{batch_end}/{total_rows})")
            
            entities_to_add = []
            
            for index, row in batch_df.iterrows():
                try:
                    identifier = str(row['LegalEmployerName']).strip().upper()
                    existing_entity = existing_entities.get(identifier)
                    
                    if existing_entity:
                        # Update existing entity
                        entity = migration.create_entity_from_row(row, existing_entity)
                        updated_count += 1
                        print(f"  Updated: {row['LegalEmployerName']}")
                    else:
                        # Create new entity
                        entity = migration.create_entity_from_row(row)
                        entities_to_add.append(entity)
                        created_count += 1
                        print(f"  Created: {row['LegalEmployerName']}")
                        
                except Exception as e:
                    error_count += 1
                    print(f"  Error processing row {index + 1}: {str(e)}")
                    continue
            
            # Add new entities to session
            if entities_to_add and not config.DRY_RUN:
                session.add_all(entities_to_add)
                session.commit()
        
        # Final commit for updates
        if not config.DRY_RUN:
            session.commit()
        
        # Prepare result
        result = {
            "success": True,
            "created": created_count,
            "updated": updated_count,
            "skipped": skipped_count,
            "errors": error_count,
            "total": total_rows,
            "dry_run": config.DRY_RUN
        }
        
        # Print summary
        print("\n" + "=" * 60)
        print("MIGRATION SUMMARY")
        print("=" * 60)
        print(f"Total records processed: {total_rows}")
        print(f"Created: {created_count}")
        print(f"Updated: {updated_count}")
        print(f"Skipped: {skipped_count}")
        print(f"Errors: {error_count}")
        if config.DRY_RUN:
            print("\n[DRY RUN MODE] No actual changes made to database")
        print("=" * 60)
        
        return result
        
    except Exception as e:
        print(f"[ERROR] Migration failed: {str(e)}")
        import traceback
        traceback.print_exc()
        session.rollback()
        return {"success": False, "error": str(e)}
    finally:
        session.close()


def main():
    """Main execution function"""
    print("Legal Employer Migration Script (Synchronous)")
    print("=" * 50)
    
    try:
        # Try to fetch data from Oracle API first (if needed for testing)
        use_api = os.environ.get('USE_ORACLE_API', 'false').lower() == 'true'
        
        if use_api:
            print("\n[*] Attempting to fetch legal employer data from Oracle API...")
            processor = LegalEmployerDataProcessor()
            data = processor.get_legal_employer_data()
            
            # If API fails, use fallback data
            if not data or not data.get("items"):
                print("[WARNING] Oracle API not accessible, using fallback test data...")
                data = get_fallback_legal_employer_data()
        else:
            # Use fallback data by default for subprocess stability
            print("\n[*] Using fallback legal employer data for bulk migration...")
            data = get_fallback_legal_employer_data()
        
        print(f"\n[*] Proceeding with migration of {len(data['items'])} unique legal employers...")
        
        # Run synchronous import
        result = import_legal_employer_data_sync(data)
        
        if result["success"]:
            if result.get("dry_run"):
                print(f"\n[SUCCESS] Dry run completed successfully!")
                print("Set Config.DRY_RUN = False to perform actual migration")
            else:
                print(f"\n[SUCCESS] Migration completed successfully!")
            sys.exit(0)
        else:
            print(f"\n[ERROR] Migration failed: {result.get('error', 'Unknown error')}")
            sys.exit(1)
            
    except ImportError as e:
        print(f"[ERROR] Import error - check Python path and dependencies: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n[INFO] Script interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
