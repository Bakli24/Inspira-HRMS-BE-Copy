#!/usr/bin/env python3
"""
Leave Type Migration Script using BaseMigration with upsert functionality
"""

import uuid
import asyncio
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Type
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase

from base_migration import BaseMigration, import_entity_data, get_valid_employee_uuid
from src.db.database import AsyncSessionLocal
from src.models.leave import LeaveType
from sqlalchemy import select


class Config:
    BATCH_SIZE = 50
    DRY_RUN = False  # Set to True for dry run
    
    def __init__(self, created_by_uuid: uuid.UUID = None):
        self.DEFAULT_CREATED_BY = created_by_uuid


# Define the leave types data
LEAVE_TYPES_DATA = [
    {"name": "Privilege Leave"},
    {"name": "Casual Leave"},
    {"name": "Sick Leave_IN"},
    {"name": "Optional Holiday"},
    {"name": "Compensatory Off"},
    {"name": "Examination Leave"},
    {"name": "Maternity Leave"},
    {"name": "PSA Leave - Only for Direct Contractors"},
    {"name": "Paternity Leave"},
    {"name": "Relocation Leave"},
    {"name": "Loss of Pay Leave"},
    {"name": "NA"},
]


class LeaveTypeMigration(BaseMigration):
    """Leave Type migration with upsert functionality"""
    
    def get_model_class(self) -> Type[DeclarativeBase]:
        return LeaveType
    
    def get_primary_identifier_field(self) -> str:
        return "name"
    
    def get_entity_name(self) -> str:
        return "LeaveType"
    
    async def get_existing_entities(self, identifier_values: List[str]) -> Dict[str, Any]:
        """Override to handle case-sensitive leave type names"""
        if not self.session:
            return {}
        
        try:
            model_class = self.get_model_class()
            identifier_field = getattr(model_class, self.get_primary_identifier_field())
            
            existing_result = await self.session.execute(
                select(model_class).filter(identifier_field.in_(identifier_values))
            )
            existing_entities = existing_result.scalars().all()
            
            # Create a dictionary mapping identifier to entity objects (case-sensitive)
            return {
                getattr(entity, self.get_primary_identifier_field()): entity 
                for entity in existing_entities
            }
            
        except Exception as e:
            print(f"Warning: Could not check existing {self.get_entity_name().lower()}s: {e}")
            return {}
    
    async def migrate_entities(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Override to handle case-sensitive identifiers"""
        entity_name = self.get_entity_name()
        print(f"[*] Starting {entity_name} Migration...")
        print(f"[*] Total records to migrate: {len(df)}")
        print(f"[*] Dry run mode: {self.config.DRY_RUN}")
        print()
        
        if df.empty:
            return {"success": False, "error": "No data to migrate"}
        
        # Validate data
        print("[*] Validating data...")
        validation_issues = self.validate_data(df)
        if validation_issues:
            print("[ERROR] Validation failed:")
            for issue in validation_issues:
                print(f"   {issue}")
            return {"success": False, "errors": validation_issues}
        print("[SUCCESS] Data validation passed")
        
        # Get existing entities for upsert operations (case-sensitive)
        identifier_field = self.get_primary_identifier_field()
        identifier_values = [str(val).strip() for val in df[identifier_field].tolist()]  # Don't uppercase
        existing_entities = await self.get_existing_entities(identifier_values)
        
        # Process entities for upsert operations
        print("[*] Processing entities for upsert operations...")
        entities_to_insert = []
        entities_to_update = []
        
        for index, row in df.iterrows():
            try:
                identifier_value = str(row[identifier_field]).strip()  # Don't uppercase
                existing_entity = existing_entities.get(identifier_value)
                
                if existing_entity:
                    # Update existing entity
                    updated_entity = self.create_entity_from_row(row, existing_entity)
                    entities_to_update.append(updated_entity)
                    active_status = "Active" if getattr(updated_entity, 'is_active', True) else "Inactive"
                    name_field = getattr(updated_entity, 'name', identifier_value)
                    print(f"   [UPDATE] {identifier_value} - {name_field} ({active_status})")
                else:
                    # Create new entity
                    new_entity = self.create_entity_from_row(row)
                    entities_to_insert.append(new_entity)
                    active_status = "Active" if getattr(new_entity, 'is_active', True) else "Inactive"
                    name_field = getattr(new_entity, 'name', identifier_value)
                    print(f"   [INSERT] {identifier_value} - {name_field} ({active_status})")
                    
            except Exception as e:
                print(f"   [ERROR] Failed to process {entity_name.lower()} for row {index}: {e}")
                return {"success": False, "error": str(e)}
        
        # Handle dry run mode
        if self.config.DRY_RUN:
            print(f"\n[DRY RUN] No {entity_name.lower()} data will be processed")
            print("[SUMMARY]:")
            print(f"   {entity_name}s to insert: {len(entities_to_insert)}")
            print(f"   {entity_name}s to update: {len(entities_to_update)}")
            all_entities = entities_to_insert + entities_to_update
            active_count = sum(1 for e in all_entities if getattr(e, 'is_active', True))
            print(f"   Active {entity_name.lower()}s: {active_count}")
            print(f"   Inactive {entity_name.lower()}s: {len(all_entities) - active_count}")
            return {
                "success": True, 
                "dry_run": True, 
                "inserted": len(entities_to_insert),
                "updated": len(entities_to_update),
                "total_processed": len(all_entities)
            }
        
        # Perform actual database operations
        try:
            total_operations = len(entities_to_insert) + len(entities_to_update)
            print(f"\n[*] Processing {total_operations} {entity_name.lower()}s (Insert: {len(entities_to_insert)}, Update: {len(entities_to_update)})...")
            
            # Process insertions
            if entities_to_insert:
                print(f"[*] Inserting {len(entities_to_insert)} new {entity_name.lower()}s...")
                for i in range(0, len(entities_to_insert), self.config.BATCH_SIZE):
                    batch = entities_to_insert[i:i + self.config.BATCH_SIZE]
                    for entity in batch:
                        self.session.add(entity)
                    
                    # Commit each batch
                    if (i + len(batch)) % self.config.BATCH_SIZE == 0 or i + len(batch) == len(entities_to_insert):
                        await self.session.commit()
                        print(f"   [*] Insert Batch {i//self.config.BATCH_SIZE + 1}: {len(batch)} records committed")
            
            # Process updates (they're already updated in-place, just need to commit)
            if entities_to_update:
                print(f"[*] Updating {len(entities_to_update)} existing {entity_name.lower()}s...")
                await self.session.commit()
                print(f"   [*] All updates committed")
            
            print(f"[SUCCESS] {entity_name} upsert operation completed successfully!")
            
            all_entities = entities_to_insert + entities_to_update
            return {
                "success": True,
                "inserted": len(entities_to_insert),
                "updated": len(entities_to_update),
                "total_processed": len(all_entities),
                "active_entities": sum(1 for e in all_entities if getattr(e, 'is_active', True)),
                "inactive_entities": sum(1 for e in all_entities if not getattr(e, 'is_active', True))
            }
            
        except Exception as e:
            await self.session.rollback()
            print(f"[ERROR] {entity_name} upsert operation failed: {e}")
            return {"success": False, "error": str(e)}
    
    def validate_data(self, df: pd.DataFrame) -> List[str]:
        """Validate the leave type data"""
        issues = []
        
        # Check required columns
        if 'name' not in df.columns:
            issues.append("Missing required column: name")
            return issues
        
        for index, row in df.iterrows():
            row_num = index + 1
            
            if pd.isna(row.get('name')) or not str(row.get('name')).strip():
                issues.append(f"Row {row_num}: Missing name")
        
        return issues
    
    def create_entity_from_row(self, row: pd.Series, existing_entity=None) -> LeaveType:
        """Create or update LeaveType entity from DataFrame row"""
        name = str(row['name']).strip()
        
        if existing_entity:
            # Update existing entity (though for leave types, name is unlikely to change)
            existing_entity.name = name
            return existing_entity
        else:
            # Create new entity - LeaveType uses UUID auto-generation
            return LeaveType(
                name=name
            )


def create_leave_types_dataframe() -> pd.DataFrame:
    """Convert leave types data to DataFrame"""
    return pd.DataFrame(LEAVE_TYPES_DATA)


async def import_leave_type_data(db_session: AsyncSession = None) -> Dict[str, Any]:
    """
    Main function to import leave type data
    """
    df = create_leave_types_dataframe()
    if df.empty:
        return {"success": False, "error": "No leave type data available."}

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
                return await import_entity_data(df, LeaveTypeMigration, config, session)
                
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
            return await import_entity_data(df, LeaveTypeMigration, config, db_session)
            
        except Exception as e:
            return {"success": False, "error": f"Failed to get valid employee UUID: {e}"}


async def main():
    """Main execution function"""
    print("Leave Type Migration Script")
    print("=" * 50)
    
    try:
        result = await import_leave_type_data()
        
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