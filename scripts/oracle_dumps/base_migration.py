#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Base Migration Class for Oracle Dump Scripts
Provides common upsert functionality for all dump scripts with async support
"""

import uuid
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Optional, Type, Callable
from abc import ABC, abstractmethod
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import DeclarativeBase

from src.db.database import AsyncSessionLocal
from src.models.employee import Employee


async def get_valid_employee_uuid(session: AsyncSession) -> uuid.UUID:
    """Dynamically fetch a valid employee UUID from the database"""
    try:
        result = await session.execute(
            select(Employee.id)
            .where(Employee.is_active == True)
            .limit(1)
        )
        employee = result.scalar_one_or_none()
        
        if employee:
            return employee
        else:
            raise ValueError("No active employees found in the database")
            
    except Exception as e:
        raise ValueError(f"Failed to fetch valid employee UUID: {e}")


class BaseMigration(ABC):
    """Base class for all Oracle dump migrations with upsert functionality"""
    
    def __init__(self, config, db_session: AsyncSession = None):
        self.config = config
        self.session = db_session
        
    def __enter__(self):
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            self.session.close()
    
    # Abstract methods that must be implemented by subclasses
    @abstractmethod
    def get_model_class(self) -> Type[DeclarativeBase]:
        """Return the SQLAlchemy model class for this migration"""
        pass
    
    @abstractmethod
    def get_primary_identifier_field(self) -> str:
        """Return the field name used to identify existing records (e.g., 'iso_code_2', 'location_code')"""
        pass
    
    @abstractmethod
    def get_entity_name(self) -> str:
        """Return the entity name for logging (e.g., 'Country', 'Location')"""
        pass
    
    @abstractmethod
    def create_entity_from_row(self, row: pd.Series, existing_entity=None):
        """Create or update entity from DataFrame row"""
        pass
    
    @abstractmethod
    def validate_data(self, df: pd.DataFrame) -> List[str]:
        """Validate the input data and return list of issues"""
        pass
    
    # Common utility methods
    def parse_timestamp(self, timestamp_str: str) -> datetime:
        """Parse timestamp string to datetime object (timezone-naive for database compatibility)"""
        if pd.isna(timestamp_str) or timestamp_str is None:
            return datetime.utcnow().replace(tzinfo=None)
        
        try:
            # If it's already a datetime object, make it timezone-naive
            if isinstance(timestamp_str, datetime):
                if timestamp_str.tzinfo is not None:
                    # Convert to UTC and remove timezone info
                    return timestamp_str.astimezone(None).replace(tzinfo=None)
                return timestamp_str
            
            # Handle string timestamps
            if isinstance(timestamp_str, str):
                timestamp_str = timestamp_str.strip()
                
                # Handle ISO format with timezone
                if '+' in timestamp_str or timestamp_str.endswith('Z'):
                    dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                    # Convert timezone-aware datetime to naive UTC datetime
                    return dt.astimezone(None).replace(tzinfo=None)
                else:
                    # Try standard datetime parsing without forcing UTC
                    dt = pd.to_datetime(timestamp_str).to_pydatetime()
                    # Ensure it's timezone-naive
                    if dt.tzinfo is not None:
                        return dt.astimezone(None).replace(tzinfo=None)
                    return dt
            
            # Fallback: try to convert any other type
            dt = pd.to_datetime(timestamp_str).to_pydatetime()
            if dt.tzinfo is not None:
                return dt.astimezone(None).replace(tzinfo=None)
            return dt
            
        except Exception as e:
            print(f"Warning: Could not parse timestamp '{timestamp_str}': {e}")
            return datetime.utcnow().replace(tzinfo=None)
    
    def convert_active_status(self, status: Any) -> bool:
        """Convert status to boolean"""
        if pd.isna(status):
            return True  # Default to active
        
        status_str = str(status).upper()
        return status_str in ['A', 'ACTIVE', 'TRUE', '1', 'Y', 'YES']
    
    def parse_created_by(self, created_by_str: Any) -> Optional[uuid.UUID]:
        """Parse created_by field to UUID"""
        if pd.isna(created_by_str) or created_by_str is None:
            return self.config.DEFAULT_CREATED_BY
        
        created_by_str = str(created_by_str).strip()
        
        # If it's already a valid UUID
        try:
            return uuid.UUID(created_by_str)
        except ValueError:
            pass
        
        # If it's an email or other identifier, return None for now
        return self.config.DEFAULT_CREATED_BY
    
    # Core upsert functionality
    async def get_existing_entities(self, identifier_values: List[str]) -> Dict[str, Any]:
        """Get existing entities by primary identifier for upsert operations"""
        if not self.session:
            return {}
        
        try:
            model_class = self.get_model_class()
            identifier_field = getattr(model_class, self.get_primary_identifier_field())
            
            existing_result = await self.session.execute(
                select(model_class).filter(identifier_field.in_(identifier_values))
            )
            existing_entities = existing_result.scalars().all()
            
            # Create a dictionary mapping identifier to entity objects
            return {
                getattr(entity, self.get_primary_identifier_field()): entity 
                for entity in existing_entities
            }
            
        except Exception as e:
            print(f"Warning: Could not check existing {self.get_entity_name().lower()}s: {e}")
            return {}
    
    async def migrate_entities(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Main migration function with upsert logic"""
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
        
        # Get existing entities for upsert operations
        identifier_field = self.get_primary_identifier_field()
        identifier_values = [str(val).strip().upper() for val in df[identifier_field].tolist()]
        existing_entities = await self.get_existing_entities(identifier_values)
        
        # Process entities for upsert operations
        print("[*] Processing entities for upsert operations...")
        entities_to_insert = []
        entities_to_update = []
        
        for index, row in df.iterrows():
            try:
                identifier_value = str(row[identifier_field]).strip().upper()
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
                    if (i + len(batch)) % self.config.BATCH_SIZE == 0:
                        await self.session.commit()
                        print(f"   [*] Insert Batch {i//self.config.BATCH_SIZE + 1}: {len(batch)} records committed")
            
            # Process updates
            if entities_to_update:
                print(f"[*] Updating {len(entities_to_update)} existing {entity_name.lower()}s...")
                for i in range(0, len(entities_to_update), self.config.BATCH_SIZE):
                    batch = entities_to_update[i:i + self.config.BATCH_SIZE]
                    # Entities are already updated in-place, just need to commit
                    
                    # Commit each batch
                    if (i + len(batch)) % self.config.BATCH_SIZE == 0:
                        await self.session.commit()
                        print(f"   [*] Update Batch {i//self.config.BATCH_SIZE + 1}: {len(batch)} records committed")
            
            # Final commit for remaining records
            await self.session.commit()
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
    
    def print_migration_summary(self, result: Dict[str, Any]):
        """Print migration summary"""
        entity_name = self.get_entity_name()
        print("\n" + "="*50)
        print(f"{entity_name.upper()} DATA UPSERT SUMMARY")
        print("="*50)
        
        if result.get("dry_run"):
            print(f"DRY RUN - {result.get('total_processed', 0)} records validated")
            print(f"Would insert: {result.get('inserted', 0)} {entity_name.lower()}s")
            print(f"Would update: {result.get('updated', 0)} {entity_name.lower()}s")
            print("No data was processed in the database")
        elif result["success"]:
            print(f"Successfully inserted: {result.get('inserted', 0)} {entity_name.lower()}s")
            print(f"Successfully updated: {result.get('updated', 0)} {entity_name.lower()}s")
            print(f"Total processed: {result.get('total_processed', 0)} {entity_name.lower()}s")
            print(f"Active {entity_name.lower()}s: {result.get('active_entities', 0)}")
            print(f"Inactive {entity_name.lower()}s: {result.get('inactive_entities', 0)}")
        else:
            print(f"{entity_name} upsert operation failed: {result.get('error', 'Unknown error')}")
            if 'errors' in result:
                print("Validation errors:")
                for error in result['errors']:
                    print(f"  - {error}")


async def import_entity_data(df: pd.DataFrame, migration_class: Type[BaseMigration], config, db_session: AsyncSession = None) -> Dict[str, Any]:
    """
    Generic function to import entity data using any migration class
    """
    if df.empty:
        return {"success": False, "error": "No data loaded from source"}
    
    if not db_session:
        async with AsyncSessionLocal() as session:
            migration = migration_class(config, session)
            result = await migration.migrate_entities(df)
            migration.print_migration_summary(result)
            return result
    else:
        migration = migration_class(config, db_session)
        result = await migration.migrate_entities(df)
        migration.print_migration_summary(result)
        return result