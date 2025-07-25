"""Base seeder class for database seeding operations"""

import asyncio
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime
import uuid

from src.db.database import async_engine


class BaseSeeder(ABC):
    """Base class for all seeder scripts"""
    
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session
        self._created_count = 0
        self._updated_count = 0
        self._skipped_count = 0
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the seeder for logging purposes"""
        pass
    
    @property
    @abstractmethod
    def model_class(self):
        """SQLAlchemy model class to seed"""
        pass
    
    @abstractmethod
    async def get_seed_data(self) -> List[Dict[str, Any]]:
        """Return the data to be seeded"""
        pass
    
    @abstractmethod
    def get_unique_constraint_fields(self) -> List[str]:
        """Return fields that should be used to check for existing records"""
        pass
    
    def prepare_record(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Prepare a single record for insertion (override if needed)"""
        if 'id' not in data:
            data['id'] = uuid.uuid4()
        
        if 'created_at' not in data:
            data['created_at'] = datetime.utcnow()
        
        if 'updated_at' not in data:
            data['updated_at'] = datetime.utcnow()
        
        if 'is_active' not in data:
            data['is_active'] = True
            
        return data
    
    async def record_exists(self, session: AsyncSession, data: Dict[str, Any]) -> bool:
        """Check if a record already exists based on unique constraint fields"""
        constraint_fields = self.get_unique_constraint_fields()
        
        if not constraint_fields:
            return False
        
        # Build query conditions
        conditions = []
        for field in constraint_fields:
            if field in data:
                conditions.append(getattr(self.model_class, field) == data[field])
        
        if not conditions:
            return False
        
        query = select(self.model_class).where(*conditions)
        result = await session.execute(query)
        existing_record = result.scalar_one_or_none()
        
        return existing_record is not None
    
    async def create_record(self, session: AsyncSession, data: Dict[str, Any]) -> bool:
        """Create a single record"""
        try:
            # Check if record already exists
            if await self.record_exists(session, data):
                self._skipped_count += 1
                return False
            
            # Prepare the record
            prepared_data = self.prepare_record(data.copy())
            
            # Create and save the record
            record = self.model_class(**prepared_data)
            session.add(record)
            
            self._created_count += 1
            return True
            
        except Exception as e:
            print(f"Error creating record: {e}")
            print(f"Data: {data}")
            raise
    
    async def seed(self, session: Optional[AsyncSession] = None) -> Dict[str, int]:
        """Main seeding method"""
        use_session = session or self.session
        
        if not use_session:
            # Create a new session if none provided
            async with AsyncSession(async_engine) as new_session:
                return await self._seed_with_session(new_session)
        else:
            return await self._seed_with_session(use_session)
    
    async def _seed_with_session(self, session: AsyncSession) -> Dict[str, int]:
        """Internal seeding method with session"""
        print(f"🌱 Starting {self.name} seeder...")
        
        try:
            # Get seed data
            seed_data = await self.get_seed_data()
            total_records = len(seed_data)
            
            print(f"   Found {total_records} records to process")
            
            # Process each record
            for i, record_data in enumerate(seed_data, 1):
                await self.create_record(session, record_data)
                
                # Show progress for large datasets
                if total_records > 20 and i % 10 == 0:
                    print(f"   Processed {i}/{total_records} records...")
            
            # Commit all changes
            await session.commit()
            
            # Print summary
            summary = {
                "created": self._created_count,
                "updated": self._updated_count,
                "skipped": self._skipped_count,
                "total": total_records
            }
            
            print(f"✅ {self.name} seeder completed:")
            print(f"   Created: {self._created_count}")
            print(f"   Skipped: {self._skipped_count}")
            print(f"   Total: {total_records}")
            
            return summary
            
        except Exception as e:
            print(f"❌ {self.name} seeder failed: {e}")
            await session.rollback()
            raise


class SeedManager:
    """Manager for running multiple seeders"""
    
    def __init__(self):
        self.seeders: List[BaseSeeder] = []
    
    def add_seeder(self, seeder: BaseSeeder):
        """Add a seeder to the manager"""
        self.seeders.append(seeder)
    
    async def run_all(self, session: Optional[AsyncSession] = None) -> Dict[str, Dict[str, int]]:
        """Run all registered seeders"""
        results = {}
        
        print("🚀 Starting database seeding process...\n")
        
        use_session = session
        if not use_session:
            use_session = AsyncSession(async_engine)
        
        try:
            for seeder in self.seeders:
                results[seeder.name] = await seeder.seed(use_session)
                print()  # Add blank line between seeders
            
            print("🎉 All seeders completed successfully!")
            return results
            
        except Exception as e:
            print(f"💥 Seeding process failed: {e}")
            raise
        finally:
            if not session:  # Only close if we created the session
                await use_session.close()
    
    async def run_seeder(self, seeder_name: str, session: Optional[AsyncSession] = None) -> Dict[str, int]:
        """Run a specific seeder by name"""
        for seeder in self.seeders:
            if seeder.name.lower() == seeder_name.lower():
                print(f"🎯 Running specific seeder: {seeder.name}\n")
                
                use_session = session
                if not use_session:
                    use_session = AsyncSession(async_engine)
                
                try:
                    result = await seeder.seed(use_session)
                    print(f"\n✨ Seeder '{seeder.name}' completed!")
                    return result
                finally:
                    if not session:  # Only close if we created the session
                        await use_session.close()
        
        raise ValueError(f"Seeder '{seeder_name}' not found. Available seeders: {[s.name for s in self.seeders]}")


def run_seeder_sync(seeder_class, *args, **kwargs):
    """Synchronous wrapper for running a seeder"""
    async def _run():
        seeder = seeder_class(*args, **kwargs)
        return await seeder.seed()
    
    return asyncio.run(_run())