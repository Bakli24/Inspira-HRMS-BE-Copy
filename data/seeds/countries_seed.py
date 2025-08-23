#!/usr/bin/env python3
"""
Countries Seed Script
Creates basic countries for location references
"""

import asyncio
import os
import sys
from datetime import datetime
from uuid import uuid4

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.models.country import Country

settings = get_settings()


async def create_countries():
    """Create basic countries for location references"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Basic countries data for locations
    countries_data = [
        {
            "name": "United States",
            "iso_code_2": "US",
            "iso_code_3": "USA",
            "phone_code": "+1",
            "currency_code": "USD",
            "currency_symbol": "$",
        },
        {
            "name": "Canada",
            "iso_code_2": "CA",
            "iso_code_3": "CAN",
            "phone_code": "+1",
            "currency_code": "CAD",
            "currency_symbol": "$",
        },
        {
            "name": "United Kingdom",
            "iso_code_2": "GB",
            "iso_code_3": "GBR",
            "phone_code": "+44",
            "currency_code": "GBP",
            "currency_symbol": "£",
        },
        {
            "name": "Germany",
            "iso_code_2": "DE",
            "iso_code_3": "DEU",
            "phone_code": "+49",
            "currency_code": "EUR",
            "currency_symbol": "€",
        },
        {
            "name": "Ireland",
            "iso_code_2": "IE",
            "iso_code_3": "IRL",
            "phone_code": "+353",
            "currency_code": "EUR",
            "currency_symbol": "€",
        },
        {
            "name": "India",
            "iso_code_2": "IN",
            "iso_code_3": "IND",
            "phone_code": "+91",
            "currency_code": "INR",
            "currency_symbol": "₹",
        },
        {
            "name": "Singapore",
            "iso_code_2": "SG",
            "iso_code_3": "SGP",
            "phone_code": "+65",
            "currency_code": "SGD",
            "currency_symbol": "$",
        },
        {
            "name": "Japan",
            "iso_code_2": "JP",
            "iso_code_3": "JPN",
            "phone_code": "+81",
            "currency_code": "JPY",
            "currency_symbol": "¥",
        },
        {
            "name": "Australia",
            "iso_code_2": "AU",
            "iso_code_3": "AUS",
            "phone_code": "+61",
            "currency_code": "AUD",
            "currency_symbol": "$",
        },
        {
            "name": "United Arab Emirates",
            "iso_code_2": "AE",
            "iso_code_3": "ARE",
            "phone_code": "+971",
            "currency_code": "AED",
            "currency_symbol": "د.إ",
        },
        {
            "name": "Brazil",
            "iso_code_2": "BR",
            "iso_code_3": "BRA",
            "phone_code": "+55",
            "currency_code": "BRL",
            "currency_symbol": "R$",
        },
        {
            "name": "Remote",
            "iso_code_2": "RM",
            "iso_code_3": "RMT",
            "phone_code": "+0",
            "currency_code": "USD",
            "currency_symbol": "$",
        },
    ]

    async with AsyncSessionLocal() as session:
        print("🌍 Creating Countries for Location References")
        print("=" * 50)

        created_countries = []

        for country_data in countries_data:
            # Check if country already exists
            existing_country = await session.execute(
                select(Country).where(Country.iso_code_2 == country_data["iso_code_2"])
            )
            if existing_country.scalar_one_or_none():
                print(f"  ⏭️  Country {country_data['name']} already exists")
                continue

            try:
                # Create country
                country = Country(
                    id=uuid4(),
                    name=country_data["name"],
                    iso_code_2=country_data["iso_code_2"],
                    iso_code_3=country_data["iso_code_3"],
                    phone_code=country_data["phone_code"],
                    currency_code=country_data["currency_code"],
                    currency_symbol=country_data["currency_symbol"],
                    is_active=True,
                    created_at=datetime.utcnow(),
                )

                session.add(country)
                created_countries.append(country_data["name"])

                print(f"  ✅ Created: {country_data['name']} ({country_data['iso_code_2']})")

            except Exception as e:
                print(f"  ❌ Failed to create {country_data['name']}: {str(e)[:100]}...")

        await session.commit()

        # Final summary
        from sqlalchemy import func

        total_countries = await session.scalar(select(func.count(Country.id)))

        print(f"\n🎉 Countries Creation Complete!")
        print(f"📊 Summary:")
        print(f"   - Created {len(created_countries)} new countries")
        print(f"   - Total countries in system: {total_countries}")


if __name__ == "__main__":
    asyncio.run(create_countries())
