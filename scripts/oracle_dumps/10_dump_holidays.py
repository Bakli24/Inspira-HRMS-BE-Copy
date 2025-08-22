#!/usr/bin/env python3
"""
Holiday Migration Script using BaseMigration with upsert functionality
"""

import csv
import uuid
import asyncio
import pandas as pd
from datetime import datetime, date
from typing import List, Dict, Any, Type
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

from base_migration import BaseMigration, import_entity_data, get_valid_employee_uuid
from src.db.database import AsyncSessionLocal
from src.models.leave import Holiday, HolidayType
from sqlalchemy import select, and_


class Config:
    BATCH_SIZE = 50
    DRY_RUN = False  # Set to True for dry run
    
    def __init__(self, created_by_uuid: uuid.UUID = None):
        self.DEFAULT_CREATED_BY = created_by_uuid


class HolidayMigration(BaseMigration):
    """Holiday migration with upsert functionality"""
    
    def get_model_class(self) -> Type[DeclarativeBase]:
        return Holiday
    
    def get_primary_identifier_field(self) -> str:
        # Use combination of name and date for uniqueness
        return "name_date_key"
    
    def get_entity_name(self) -> str:
        return "Holiday"
    
    def validate_data(self, df: pd.DataFrame) -> List[str]:
        """Validate the holiday data"""
        issues = []
        required_columns = ['Name', 'Holiday date', 'Holiday type', 'Location id', 'Is active', 'Is recurring']
        
        # Check required columns
        for col in required_columns:
            if col not in df.columns:
                issues.append(f"Missing required column: {col}")
        
        if issues:
            return issues
        
        for index, row in df.iterrows():
            row_num = index + 1
            
            if pd.isna(row.get('Name')) or not str(row.get('Name')).strip():
                issues.append(f"Row {row_num}: Missing Name")
            if pd.isna(row.get('Holiday date')):
                issues.append(f"Row {row_num}: Missing Holiday date")
            if pd.isna(row.get('Holiday type')):
                issues.append(f"Row {row_num}: Missing Holiday type")
            
            # Validate date format
            try:
                self.parse_date(row.get('Holiday date', ''))
            except ValueError:
                issues.append(f"Row {row_num}: Invalid Holiday date format: {row.get('Holiday date')}")
            
            # Validate holiday type
            try:
                self.parse_holiday_type(row.get('Holiday type', ''))
            except ValueError:
                issues.append(f"Row {row_num}: Invalid Holiday type: {row.get('Holiday type')}")
        
        return issues
    
    def parse_date(self, date_str: str) -> date:
        """Parse date string (e.g., '01-Jan-2025') to datetime.date object"""
        if pd.isna(date_str):
            raise ValueError("Date cannot be empty")
        return datetime.strptime(str(date_str).strip(), '%d-%b-%Y').date()
    
    def parse_holiday_type(self, type_str: str) -> HolidayType:
        """Convert string to HolidayType enum"""
        if pd.isna(type_str):
            return HolidayType.ALL
        
        type_str = str(type_str).lower().strip()
        if type_str == 'fixed':
            return HolidayType.ALL
        elif type_str == 'optional':
            return HolidayType.OPTIONAL
        else:
            raise ValueError(f"Unknown Holiday Type: {type_str}")
    
    def parse_boolean(self, bool_str: str) -> bool:
        """Convert string to boolean"""
        if pd.isna(bool_str):
            return True
        return str(bool_str).lower().strip() in ['true', '1', 'yes', 'y', 'active', 'a']
    
    def parse_states(self, states_str: str) -> List[str]:
        """Parse location string to a list of strings"""
        if pd.isna(states_str):
            return ['All States']
        
        # Remove brackets and split by comma, then strip whitespace
        states_str = str(states_str).strip('[]')
        states = [state.strip() for state in states_str.split(',') if state.strip()]
        return states if states else ['All States']
    
    def create_name_date_key(self, name: str, holiday_date: date) -> str:
        """Create a unique key combining name and date"""
        return f"{name.strip()}_{holiday_date.strftime('%Y-%m-%d')}"
    
    async def get_existing_entities(self, identifier_values: List[str]) -> Dict[str, Any]:
        """Override to handle name+date composite key"""
        if not self.session:
            return {}
        
        try:
            from sqlalchemy import and_
            
            existing_entities = {}
            for name_date_key in identifier_values:
                if '_' not in name_date_key:
                    continue
                    
                name_part, date_part = name_date_key.rsplit('_', 1)
                try:
                    date_obj = datetime.strptime(date_part, '%Y-%m-%d').date()
                    
                    result = await self.session.execute(
                        select(Holiday).where(
                            and_(
                                Holiday.name == name_part,
                                Holiday.holiday_date == date_obj
                            )
                        )
                    )
                    existing_holiday = result.scalar_one_or_none()
                    if existing_holiday:
                        existing_entities[name_date_key] = existing_holiday
                        
                except ValueError:
                    continue
            
            return existing_entities
            
        except Exception as e:
            print(f"Warning: Could not check existing holidays: {e}")
            return {}
    
    def create_entity_from_row(self, row: pd.Series, existing_entity=None) -> Holiday:
        """Create or update Holiday entity from DataFrame row"""
        name = str(row['Name']).strip()
        holiday_date = self.parse_date(row['Holiday date'])
        holiday_type = self.parse_holiday_type(row['Holiday type'])
        description = str(row.get('Description', '')).strip() if not pd.isna(row.get('Description')) and row.get('Description') != '-' else None
        state = self.parse_states(row['Location id'])
        is_active = self.parse_boolean(row.get('Is active', True))
        is_recurring = self.parse_boolean(row.get('Is recurring', False))
        
        if existing_entity:
            # Update existing entity
            existing_entity.name = name
            existing_entity.description = description
            existing_entity.holiday_date = holiday_date
            existing_entity.type = holiday_type
            existing_entity.state = state
            existing_entity.is_active = is_active
            existing_entity.is_recurring = is_recurring
            existing_entity.updated_at = datetime.now()
            existing_entity.updated_by_id = self.config.DEFAULT_CREATED_BY
            return existing_entity
        else:
            # Create new entity
            return Holiday(
                holiday_id=uuid.uuid4(),
                name=name,
                description=description,
                holiday_date=holiday_date,
                type=holiday_type,
                state=state,
                is_active=is_active,
                is_recurring=is_recurring,
                created_at=datetime.now(),
                updated_at=datetime.now(),
                created_by_id=self.config.DEFAULT_CREATED_BY,
                updated_by_id=self.config.DEFAULT_CREATED_BY,
            )
    
    async def migrate_entities(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Override to add name_date_key column"""
        # Add composite key column
        df['name_date_key'] = df.apply(
            lambda row: self.create_name_date_key(
                str(row['Name']).strip(),
                self.parse_date(row['Holiday date'])
            ), axis=1
        )
        
        return await super().migrate_entities(df)


def load_data_from_csv(file_path: str) -> pd.DataFrame:
    """Load holiday data from CSV file"""
    try:
        df = pd.read_csv(file_path, encoding='utf-8')
        print(f"Loaded {len(df)} records from {file_path}")
        return df
    except FileNotFoundError:
        print(f"File not found: {file_path}")
        return pd.DataFrame()
    except Exception as e:
        print(f"Error reading CSV file {file_path}: {e}")
        return pd.DataFrame()


async def import_holiday_data(file_path: str, db_session: AsyncSession = None) -> Dict[str, Any]:
    """
    Main function to import holiday data from CSV
    """
    df = load_data_from_csv(file_path)
    if df.empty:
        return {"success": False, "error": "No data loaded from CSV."}

    # Fetch a valid employee UUID dynamically
    if not db_session:
        async with AsyncSessionLocal() as session:
            try:
                print("Fetching valid employee UUID...")
                employee_uuid = await get_valid_employee_uuid(session)
                print(f"Using employee UUID: {employee_uuid}")
                
                # Create config with the fetched UUID
                config = Config(created_by_uuid=employee_uuid)
                
                # Import data using base migration
                return await import_entity_data(df, HolidayMigration, config, session)
                
            except Exception as e:
                return {"success": False, "error": f"Failed to get valid employee UUID: {e}"}
    else:
        try:
            print("Fetching valid employee UUID...")
            employee_uuid = await get_valid_employee_uuid(db_session)
            print(f"Using employee UUID: {employee_uuid}")
            
            # Create config with the fetched UUID
            config = Config(created_by_uuid=employee_uuid)
            
            # Import data using base migration
            return await import_entity_data(df, HolidayMigration, config, db_session)
            
        except Exception as e:
            return {"success": False, "error": f"Failed to get valid employee UUID: {e}"}


async def main():
    """Main execution function"""
    print("Holiday Migration Script")
    print("=" * 50)
    
    csv_file_path = 'data/assets/holiday/combined_holidays_2025.csv'
    
    try:
        result = await import_holiday_data(csv_file_path)
        
        if result["success"]:
            if result.get("dry_run"):
                print(f"\nDry run completed successfully!")
                print("Set Config.DRY_RUN = False to perform actual migration")
            else:
                print(f"\nMigration completed successfully!")
        else:
            print(f"\nMigration failed!")
    
    except Exception as e:
        print(f"Unexpected error: {e}")


if __name__ == "__main__":
    asyncio.run(main())