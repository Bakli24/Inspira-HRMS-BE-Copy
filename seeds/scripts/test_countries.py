#!/usr/bin/env python3
"""Simple test script for countries seeding without loading other models"""

import sys
import asyncio
from pathlib import Path
from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy import select

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.core.config import get_settings
from seeds.data.countries import COUNTRIES_DATA

# Simple Country model for testing
from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, declarative_base
from sqlalchemy.dialects.postgresql import UUID
import uuid
from datetime import datetime

TestBase = declarative_base()

class Country(TestBase):
    """Simplified country model for testing"""
    __tablename__ = "countries"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    iso_code_2: Mapped[str] = mapped_column(String(2), unique=True, nullable=False)
    iso_code_3: Mapped[str] = mapped_column(String(3), unique=True, nullable=False)
    phone_code: Mapped[str] = mapped_column(String(10), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=True)
    currency_symbol: Mapped[str] = mapped_column(String(5), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


async def seed_countries():
    """Simple function to seed countries"""
    settings = get_settings()
    async_database_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_database_url, pool_pre_ping=True)
    
    async with AsyncSession(engine) as session:
        print("🌱 Starting Countries seeding...")
        
        created_count = 0
        skipped_count = 0
        
        for i, country_data in enumerate(COUNTRIES_DATA, 1):
            # Check if country already exists
            result = await session.execute(
                select(Country).where(
                    (Country.iso_code_2 == country_data["iso_code_2"]) |
                    (Country.iso_code_3 == country_data["iso_code_3"])
                )
            )
            existing = result.scalar_one_or_none()
            
            if existing:
                skipped_count += 1
                continue
            
            # Create new country
            country = Country(
                id=uuid.uuid4(),
                name=country_data["name"],
                iso_code_2=country_data["iso_code_2"],
                iso_code_3=country_data["iso_code_3"],
                phone_code=country_data["phone_code"],
                currency_code=country_data.get("currency_code"),
                currency_symbol=country_data.get("currency_symbol"),
                is_active=True,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            session.add(country)
            created_count += 1
            
            if i % 10 == 0:
                print(f"   Processed {i}/{len(COUNTRIES_DATA)} countries...")
        
        await session.commit()
        
        print(f"✅ Countries seeding completed:")
        print(f"   Created: {created_count}")
        print(f"   Skipped: {skipped_count}")
        print(f"   Total: {len(COUNTRIES_DATA)}")
        
        return {"created": created_count, "skipped": skipped_count, "total": len(COUNTRIES_DATA)}


if __name__ == "__main__":
    asyncio.run(seed_countries())