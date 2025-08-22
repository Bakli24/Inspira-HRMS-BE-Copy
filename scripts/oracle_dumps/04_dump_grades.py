#!/usr/bin/env python3
"""
Grade Data Migration Script with Upsert Support
Migrates Oracle HCM grade data to PostgreSQL database using async SQLAlchemy
"""

import json
import uuid
import asyncio
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

# Import your models and enums - adjust imports based on your project structure
from src.core.enums import GradeLevelEnum
from src.db.database import AsyncSessionLocal
from src.models.grade import Grade
from src.models.employee import Employee
from scripts.oracle_dumps.base_migration import BaseMigration, import_entity_data


def load_data_from_file(file_path: str) -> Dict[str, Any]:
    """Load grade data from JSON file"""
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[ERROR] File not found: {file_path}")
        return {}
    except json.JSONDecodeError as e:
        print(f"[ERROR] Invalid JSON in file {file_path}: {e}")
        return {}


# Configuration
class Config:
    # Default values
    DEFAULT_CREATED_BY = None
    DEFAULT_LEVEL = GradeLevelEnum.TRAINEE
    DEFAULT_SORT_ORDER = 0
    
    # Migration settings
    BATCH_SIZE = 50
    DRY_RUN = False  # Set to False to actually insert data


# Sample data - replace with your actual JSON data
GRADE_DATA = {
    "items": [
        {
            "GradeId": 300000510294865,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M0",
            "GradeCode": "M0",
            "ActiveStatus": "A",
            "CreationDate": "2023-05-17T14:07:11+00:00",
            "LastUpdateDate": "2023-05-17T14:07:30.405+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000510294970,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M6",
            "GradeCode": "M6",
            "ActiveStatus": "A",
            "CreationDate": "2023-05-17T14:09:09+00:00",
            "LastUpdateDate": "2023-06-08T12:57:57.468+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000003141553,
            "EffectiveStartDate": "2000-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "C1",
            "GradeCode": "C1",
            "ActiveStatus": "A",
            "CreationDate": "2019-02-11T14:42:14+00:00",
            "LastUpdateDate": "2019-02-11T14:46:41.920+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000510294886,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M1",
            "GradeCode": "M1",
            "ActiveStatus": "A",
            "CreationDate": "2023-05-17T14:07:49+00:00",
            "LastUpdateDate": "2023-06-08T12:55:52.498+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000510294907,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M2",
            "GradeCode": "M2",
            "ActiveStatus": "A",
            "CreationDate": "2023-05-17T14:08:06+00:00",
            "LastUpdateDate": "2023-06-08T12:56:23.188+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000510294949,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M5",
            "GradeCode": "M5",
            "ActiveStatus": "A",
            "CreationDate": "2023-05-17T14:08:52+00:00",
            "LastUpdateDate": "2023-06-08T12:57:31.646+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000003141562,
            "EffectiveStartDate": "2000-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "C2",
            "GradeCode": "C2",
            "ActiveStatus": "A",
            "CreationDate": "2019-02-11T14:45:04+00:00",
            "LastUpdateDate": "2019-02-11T14:47:26.610+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000003141598,
            "EffectiveStartDate": "2000-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "C4",
            "GradeCode": "C4",
            "ActiveStatus": "I",
            "CreationDate": "2019-02-11T14:48:04+00:00",
            "LastUpdateDate": "2023-05-18T06:12:05.125+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000003141607,
            "EffectiveStartDate": "2000-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "C5",
            "GradeCode": "C5",
            "ActiveStatus": "A",
            "CreationDate": "2019-02-11T14:48:28+00:00",
            "LastUpdateDate": "2019-02-11T14:48:40.164+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000003141625,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M7",
            "GradeCode": "M7",
            "ActiveStatus": "A",
            "CreationDate": "2019-02-11T14:51:07+00:00",
            "LastUpdateDate": "2023-06-08T12:58:22.619+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000509861838,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "C8",
            "GradeCode": "C8",
            "ActiveStatus": "A",
            "CreationDate": "2023-05-18T04:19:27+00:00",
            "LastUpdateDate": "2023-05-18T04:19:55.471+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000510294928,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M4",
            "GradeCode": "M4",
            "ActiveStatus": "A",
            "CreationDate": "2023-05-17T14:08:22+00:00",
            "LastUpdateDate": "2023-06-08T12:55:21.047+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000510294991,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M8",
            "GradeCode": "M8",
            "ActiveStatus": "A",
            "CreationDate": "2023-05-17T14:09:51+00:00",
            "LastUpdateDate": "2023-06-08T12:58:50.066+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000524863939,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "TEMP",
            "GradeCode": "TEMP",
            "ActiveStatus": "A",
            "CreationDate": "2023-08-23T10:18:42+00:00",
            "LastUpdateDate": "2023-08-23T10:20:28.189+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000524863967,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "INT",
            "GradeCode": "INT",
            "ActiveStatus": "A",
            "CreationDate": "2023-08-23T10:21:17+00:00",
            "LastUpdateDate": "2023-08-23T10:22:44.400+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000003141589,
            "EffectiveStartDate": "2000-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "C3",
            "GradeCode": "C3",
            "ActiveStatus": "I",
            "CreationDate": "2019-02-11T14:47:40+00:00",
            "LastUpdateDate": "2023-05-18T06:11:10.797+00:00",
            "CategoryCode": "GRADE_LEG"
        },
        {
            "GradeId": 300000003141616,
            "EffectiveStartDate": "1951-01-01",
            "EffectiveEndDate": "4712-12-31",
            "SetId": 0,
            "GradeName": "M3",
            "GradeCode": "M3",
            "ActiveStatus": "A",
            "CreationDate": "2019-02-11T14:48:45+00:00",
            "LastUpdateDate": "2023-06-08T12:56:49.675+00:00",
            "CategoryCode": "GRADE_LEG"
        }
    ]
}

class GradeMigration(BaseMigration):
    """Grade-specific migration class using the base migration framework"""
    
    def get_model_class(self):
        """Return the Grade model class"""
        return Grade
    
    def get_primary_identifier_field(self) -> str:
        """Return the primary identifier field for grades"""
        return 'GradeCode'  # Use the actual column name from Oracle data
    
    def get_entity_name(self) -> str:
        """Return the entity name for logging"""
        return 'Grade'
    
    async def get_existing_entities(self, identifier_values: List[str]) -> Dict[str, Any]:
        """Override to properly map GradeCode values to model's code field"""
        if not self.session:
            return {}
        
        try:
            # Query existing grades using the model's 'code' field
            result = await self.session.execute(
                select(Grade).where(Grade.code.in_(identifier_values))
            )
            existing_grades = result.scalars().all()
            
            # Create lookup dictionary using code as key (uppercase for consistency)
            return {grade.code.upper(): grade for grade in existing_grades}
            
        except Exception as e:
            print(f"Warning: Could not check existing grades: {e}")
            return {}
    
    def validate_data(self, df: pd.DataFrame) -> List[str]:
        """Validate the input data"""
        issues = []
        
        required_columns = ['GradeName', 'GradeCode', 'ActiveStatus', 'CreationDate', 'LastUpdateDate']
        
        # Check required columns exist
        missing_cols = [col for col in required_columns if col not in df.columns]
        if missing_cols:
            issues.append(f"Missing required columns: {missing_cols}")
            return issues
        
        for index, row in df.iterrows():
            row_num = index + 1
            
            # Required fields validation
            if pd.isna(row['GradeName']) or not str(row['GradeName']).strip():
                issues.append(f"Row {row_num}: Missing or empty grade name")
            
            if pd.isna(row['GradeCode']) or not str(row['GradeCode']).strip():
                issues.append(f"Row {row_num}: Missing or empty grade code")
            
            if pd.isna(row['ActiveStatus']) or str(row['ActiveStatus']).strip() not in ['A', 'I']:
                issues.append(f"Row {row_num}: Invalid ActiveStatus ({row.get('ActiveStatus')})")
            
            if pd.isna(row['CreationDate']):
                issues.append(f"Row {row_num}: Missing creation date")
                
            if pd.isna(row['LastUpdateDate']):
                issues.append(f"Row {row_num}: Missing last update date")
        
        return issues
    
    async def get_admin_employee_id(self) -> Optional[uuid.UUID]:
        """Get admin employee ID for created_by field"""
        if not self.session:
            return None
        
        try:
            result = await self.session.execute(
                select(Employee.id).where(Employee.username == 'admin').limit(1)
            )
            admin_id = result.scalar_one_or_none()
            return admin_id
        except Exception as e:
            print(f"Warning: No admin employee found: {e}")
            return None
    
    def create_entity_from_row(self, row: pd.Series, existing_entity: Grade = None) -> Grade:
        """Create or update Grade model instance from DataFrame row"""
        
        # Clean and prepare data
        name = str(row['GradeName']).strip()
        code = str(row['GradeCode']).strip()
        
        # Convert Oracle timestamp format
        def parse_oracle_timestamp(timestamp_str: str) -> datetime:
            """Parse Oracle timestamp string to naive datetime object"""
            if pd.isna(timestamp_str):
                return datetime.now()
            try:
                # Parse as timezone-aware then convert to naive UTC datetime
                dt_with_tz = datetime.fromisoformat(str(timestamp_str).replace('Z', '+00:00'))
                return dt_with_tz.replace(tzinfo=None)  # Remove timezone info to make it naive
            except:
                return self.parse_timestamp(timestamp_str)
        
        if existing_entity:
            # Update existing grade
            existing_entity.name = name
            existing_entity.is_active = str(row['ActiveStatus']).strip() == 'A'
            existing_entity.updated_at = parse_oracle_timestamp(row['LastUpdateDate'])
            # Keep original created_at and created_by for existing records
            return existing_entity
        else:
            # Create new grade
            grade_data = {
                'id': uuid.uuid4(),
                'name': name,
                'code': code,
                'level': self.config.DEFAULT_LEVEL,
                'is_active': str(row['ActiveStatus']).strip() == 'A',
                'created_at': parse_oracle_timestamp(row['CreationDate']),
                'updated_at': parse_oracle_timestamp(row['LastUpdateDate']),
            }
            
            # Add optional fields that exist in the model
            optional_fields = {
                'description': None,
                'min_salary': None,
                'max_salary': None,
                'parent_grade_id': None,
                'sort_order': self.config.DEFAULT_SORT_ORDER,
                'created_by': self.config.DEFAULT_CREATED_BY
            }
            
            # Try to add optional fields, skip if they cause issues
            for field, value in optional_fields.items():
                try:
                    if hasattr(Grade, field):
                        grade_data[field] = value
                except Exception:
                    continue
            
            return Grade(**grade_data)


def convert_json_to_dataframe(data: Dict[str, Any]) -> pd.DataFrame:
    """Convert Oracle API JSON data to DataFrame"""
    if 'items' in data:
        return pd.DataFrame(data['items'])
    else:
        # Handle direct list of items
        return pd.DataFrame(data if isinstance(data, list) else [])


async def import_grade_data(data: Dict[str, Any], db_session: AsyncSession = None) -> Dict[str, Any]:
    """
    Main function to import grade data
    
    Args:
        data: Dictionary with grade data from Oracle API
        db_session: Optional database session
    
    Returns:
        dict: Import statistics and results
    """
    config = Config()
    
    # Convert JSON data to DataFrame
    df = convert_json_to_dataframe(data)
    if df.empty:
        return {"success": False, "error": "No data to process"}
    
    # Rename columns to match expected format (identity mapping in this case)
    column_mapping = {
        'GradeName': 'GradeName',
        'GradeCode': 'GradeCode', 
        'ActiveStatus': 'ActiveStatus',
        'CreationDate': 'CreationDate',
        'LastUpdateDate': 'LastUpdateDate'
    }
    
    # Only rename columns that exist
    existing_columns = {old: new for old, new in column_mapping.items() if old in df.columns}
    df = df.rename(columns=existing_columns)
    
    return await import_entity_data(df, GradeMigration, config, db_session)


async def main():
    """Main execution function"""
    print("Grade Migration Script")
    print("=" * 50)
    
    try:
        # Load sample data for demonstration
        data = GRADE_DATA
        result = await import_grade_data(data)
        
        if result["success"]:
            if result.get("dry_run"):
                print(f"\n[SUCCESS] Dry run completed successfully!")
                print("Set Config.DRY_RUN = False to perform actual migration")
            else:
                print(f"\n[SUCCESS] Migration completed successfully!")
        else:
            print(f"\n[ERROR] Migration failed!")
    
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")


if __name__ == "__main__":
    import sys
    import platform
    
    # Windows-specific fix for asyncio cleanup issues
    if platform.system() == 'Windows':
        # Set event loop policy to avoid ProactorEventLoop issues
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    
    try:
        # Use explicit loop management for better control
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(main())
        finally:
            # Proper cleanup to avoid access violations
            try:
                # Cancel all remaining tasks
                pending = asyncio.all_tasks(loop)
                for task in pending:
                    task.cancel()
                
                # Wait for tasks to be cancelled
                if pending:
                    loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                    
                # Close the loop properly
                loop.run_until_complete(loop.shutdown_asyncgens())
                loop.run_until_complete(loop.shutdown_default_executor())
            except Exception:
                # Ignore cleanup errors
                pass
            finally:
                loop.close()
                
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)