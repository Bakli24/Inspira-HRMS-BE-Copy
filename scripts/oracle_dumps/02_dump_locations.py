#!/usr/bin/env python3
"""
ULTRA-OPTIMIZED Locations Migration Script
High-performance version with async parallel processing, geocoding, and bulk operations
Integrates state population, smart country mapping, and enhanced location processing
"""

import asyncio
import json
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
import asyncpg
import pandas as pd
from geopy.geocoders import Nominatim

from src.core.config import get_settings
from src.core.enums import LocationTypeEnum

# Configure high-performance logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

settings = get_settings()
oracle_username = settings.oracle_username
oracle_password = settings.oracle_password


@dataclass
class LocationRecord:
    """Optimized data class for location records"""

    name: str
    location_code: str
    location_type: str
    address_line1: str
    address_line2: Optional[str]
    city: str
    state: Optional[str]
    postal_code: Optional[str]
    latitude: Optional[float]
    longitude: Optional[float]
    phone: Optional[str]
    email: Optional[str]
    timezone: Optional[str]
    is_active: bool
    capacity: Optional[int]
    created_at: Optional[str]
    updated_at: Optional[str]


class UltraOptimizedOracleAPIExtractor:
    """Ultra-optimized async API extractor for locations with geocoding capabilities"""

    def __init__(self, base_url: str, username: str, password: str):
        self.base_url = base_url
        self.username = username
        self.password = password
        self.session = None
        # Thread-safe geocoder with connection pooling
        self.geolocator = Nominatim(user_agent="ultra_optimized_location_processor", timeout=10)
        self._geocoding_lock = threading.Lock()
        
        # Fallback mapping for known problematic cities
        self.FALLBACK_CITY_TO_STATE_MAP = {
            "NEW DELHI": "Delhi",
            "DELHI": "Delhi",
            "NEWDELHI": "Delhi",
            "GURGAON": "Haryana",
            "GURUGRAM": "Haryana",
            "NOIDA": "Uttar Pradesh",
            "GREATER NOIDA": "Uttar Pradesh",
            "GHAZIABAD": "Uttar Pradesh",
            "FARIDABAD": "Haryana",
            "BANGALORE": "Karnataka",
            "BENGALURU": "Karnataka",
            "HYDERABAD": "Telangana",
            "CHENNAI": "Tamil Nadu",
            "MUMBAI": "Maharashtra",
            "PUNE": "Maharashtra",
            "KOLKATA": "West Bengal",
            "AHMEDABAD": "Gujarat",
            "LUCKNOW": "Uttar Pradesh",
            "JAIPUR": "Rajasthan",
        }

    async def __aenter__(self):
        # Create optimized aiohttp session
        timeout = aiohttp.ClientTimeout(total=120, connect=30)
        connector = aiohttp.TCPConnector(
            limit=50,
            limit_per_host=20,
            ttl_dns_cache=300,
            use_dns_cache=True,
            keepalive_timeout=60,
            enable_cleanup_closed=True,
        )

        self.session = aiohttp.ClientSession(
            auth=aiohttp.BasicAuth(self.username, self.password),
            timeout=timeout,
            connector=connector,
            headers={
                "Content-Type": "application/vnd.oracle.adf.resourceitem+json",
                "Accept": "application/json",
            },
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def fetch_batch(self, offset: int, limit: int = 150) -> Dict[str, Any]:
        """Fetch batch with optimized size"""
        url = self.base_url
        params = {
            "expand": "addresses,attachments,bannerOverrideMessages,locationLegislativeEFF",
            "limit": limit,
            "offset": offset,
            "totalResults": "true",
        }

        async with self.session.get(url, params=params) as response:
            response.raise_for_status()
            data = await response.json()
            # Remove links for performance
            if "items" in data:
                for item in data["items"]:
                    item.pop("links", None)
            return data

    def safe_get_value(self, data: Dict, key: str) -> str:
        """Safely get value from dictionary, returning None for null values."""
        value = data.get(key)
        if value is None or value == "NULL" or value == "null" or str(value).strip() == "":
            return None
        return str(value).strip()

    def process_active_status(self, active_status: Any) -> bool:
        """Process ActiveStatus field to boolean."""
        if active_status is None or active_status == "NULL" or active_status == "null":
            return True  # Default to active
        return str(active_status).upper() == "A"

    def get_address_data(self, addresses: List[Dict]) -> Dict[str, Any]:
        """Extract address data from addresses array."""
        address_data = {
            "AddressLine1": None,
            "AddressLine2": None,
            "TownOrCity": None,
            "PostalCode": None,
            "Latitude": None,
            "Longitude": None,
            "Timezone": None,
        }

        if addresses and len(addresses) > 0:
            # Use the first address
            first_address = addresses[0]
            for key in address_data.keys():
                value = self.safe_get_value(first_address, key)
                if key in ["Latitude", "Longitude"] and value:
                    try:
                        address_data[key] = float(value)
                    except (ValueError, TypeError):
                        address_data[key] = None
                else:
                    address_data[key] = value

        return address_data

    def geocode_city_state(self, city: str) -> Optional[str]:
        """Geocode city to get state information with thread safety."""
        if not city or city.lower() == "null":
            return None

        try:
            with self._geocoding_lock:
                location = self.geolocator.geocode(
                    city, addressdetails=True, language="en", timeout=10
                )
                if location and location.raw:
                    address = location.raw.get("address", {})
                    state = address.get("state")
                    if state:
                        logger.debug(f"Geocoded {city}: State - {state}")
                        return state
                    else:
                        # Try alternative keys
                        for key in ["region", "province", "administrative_area_level_1"]:
                            state = address.get(key)
                            if state:
                                logger.debug(f"Geocoded {city}: State - {state} (via {key})")
                                return state
                return None
        except Exception as e:
            logger.warning(f"Geocoding failed for {city}: {e}")
            return None

    def extract_location_data_fast(self, item: Dict) -> LocationRecord:
        """Ultra-fast data extraction with geocoding"""
        try:
            # Get address data
            addresses = item.get("addresses", [])
            address_data = self.get_address_data(addresses)

            # Extract city and geocode state if needed
            city = address_data.get("TownOrCity")
            state = None
            
            # Try fallback map first for speed and consistency with holiday logic
            if city:
                city_upper = city.upper().replace(" ", "").replace("-", "")
                # Check for exact or normalized match
                for fallback_city, fallback_state in self.FALLBACK_CITY_TO_STATE_MAP.items():
                    if city.upper() == fallback_city or city_upper == fallback_city.replace(" ", ""):
                        state = fallback_state
                        break
            
            if not state and city:
                state = self.geocode_city_state(city)

            # Final check: if still no state, try mapping based on name
            if not state:
                name_upper = (item.get("LocationName") or "").upper().replace(" ", "")
                for fallback_city, fallback_state in self.FALLBACK_CITY_TO_STATE_MAP.items():
                    if fallback_city.replace(" ", "") in name_upper:
                        state = fallback_state
                        break

            return LocationRecord(
                name=self.safe_get_value(item, "LocationName") or "Unknown Location",
                location_code=self.safe_get_value(item, "LocationCode")
                or f"LOC_{int(time.time())}",
                location_type="null",  # Default as per original logic
                address_line1=address_data.get("AddressLine1"),
                address_line2=address_data.get("AddressLine2"),
                city=city,
                state=state,
                postal_code=address_data.get("PostalCode"),
                latitude=address_data.get("Latitude"),
                longitude=address_data.get("Longitude"),
                phone=self.safe_get_value(item, "MainPhoneNumber"),
                email=self.safe_get_value(item, "EmailAddress"),
                timezone=address_data.get("Timezone"),
                is_active=self.process_active_status(item.get("ActiveStatus")),
                capacity=None,  # Default null as per original
                created_at=self.safe_get_value(item, "CreationDate"),
                updated_at=self.safe_get_value(item, "LastUpdateDate"),
            )

        except Exception as e:
            logger.warning(f"Error extracting location data, using fallback: {e}")
            return LocationRecord(
                name="Unknown Location",
                location_code=f"ERR_{int(time.time())}",
                location_type="null",
                address_line1=None,
                address_line2=None,
                city=None,
                state=None,
                postal_code=None,
                latitude=None,
                longitude=None,
                phone=None,
                email=None,
                timezone=None,
                is_active=True,
                capacity=None,
                created_at=None,
                updated_at=None,
            )

    async def extract_all_locations_async(self) -> List[LocationRecord]:
        """Extract all locations using ultra-optimized async parallel processing"""
        logger.info("Starting ultra-optimized async location extraction...")

        # Get first batch to determine total
        first_batch = await self.fetch_batch(0, 150)
        total_count = first_batch.get("totalResults", 0)
        logger.info(f"Total locations to extract: {total_count}")

        if total_count == 0:
            return []

        # Calculate all batch offsets
        batch_size = 150
        batch_offsets = list(range(0, total_count, batch_size))

        # Process all batches concurrently
        semaphore = asyncio.Semaphore(5)  # Conservative for locations due to geocoding

        async def fetch_and_process_batch(offset):
            async with semaphore:
                try:
                    batch_data = await self.fetch_batch(offset, batch_size)
                    items = batch_data.get("items", [])

                    # Process items in parallel using thread pool (for geocoding)
                    with ThreadPoolExecutor(max_workers=8) as executor:
                        futures = [
                            executor.submit(self.extract_location_data_fast, item) for item in items
                        ]
                        return [future.result() for future in futures]

                except Exception as e:
                    logger.error(f"Error processing batch at offset {offset}: {e}")
                    return []

        # Execute all batches concurrently
        start_time = time.time()
        tasks = [fetch_and_process_batch(offset) for offset in batch_offsets]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)

        # Flatten results
        all_locations = []
        for result in batch_results:
            if isinstance(result, list):
                all_locations.extend(result)
            else:
                logger.error(f"Batch error: {result}")

        extraction_time = time.time() - start_time
        logger.info(f"Async extraction completed in {extraction_time:.2f} seconds")
        logger.info(f"Extracted {len(all_locations)} location records")

        return all_locations


class UltraOptimizedDatabaseLoader:
    """Ultra-optimized database loader for locations"""

    def __init__(self, database_url: str):
        self.database_url = database_url
        self.pool = None

        # Parse database URL for asyncpg
        import urllib.parse as urlparse

        parsed = urlparse.urlparse(database_url)
        self.db_config = {
            "host": parsed.hostname,
            "port": parsed.port or 5432,
            "database": parsed.path[1:],  # Remove leading slash
            "user": parsed.username,
            "password": parsed.password,
        }

    async def __aenter__(self):
        # Create connection pool
        self.pool = await asyncpg.create_pool(
            **self.db_config,
            min_size=10,
            max_size=50,
            max_queries=50000,
            max_inactive_connection_lifetime=300,
            command_timeout=120,
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.pool:
            await self.pool.close()

    async def load_lookup_caches(self):
        """Load all lookup caches"""
        async with self.pool.acquire() as conn:
            # Load existing locations
            existing_locations = await conn.fetch(
                "SELECT location_code FROM locations WHERE location_code IS NOT NULL"
            )

            # Load countries
            countries = await conn.fetch("SELECT iso_code_2, id::text FROM countries")

            # Load admin employee
            admin_employee = await conn.fetch(
                "SELECT id::text FROM employees WHERE is_admin = true LIMIT 1"
            )

            # Build caches
            location_cache = {row["location_code"] for row in existing_locations}
            country_cache = {row["iso_code_2"]: row["id"] for row in countries}
            admin_id = admin_employee[0]["id"] if admin_employee else None

            logger.info(
                f"Loaded caches: {len(location_cache)} existing locations, {len(country_cache)} countries"
            )
            return location_cache, country_cache, admin_id

    def determine_country_from_location_data(self, location: LocationRecord) -> str:
        """Intelligently determine country ISO code from location data"""
        location_name = str(location.name).upper()
        city_name = str(location.city or "").upper()
        address_line1 = str(location.address_line1 or "").upper()
        address_line2 = str(location.address_line2 or "").upper()

        # Combine all text fields for pattern matching
        combined_text = f"{location_name} {city_name} {address_line1} {address_line2}"

        # Country mapping based on location patterns
        if any(
            keyword in combined_text
            for keyword in [
                "DUBAI",
                "ABU DHABI",
                "UAE",
                "EMIRATES",
                "IEISL_ABUDHABI",
                "IMISL_DUBAI",
                "SHEIKH ZAYED",
            ]
        ):
            return "AE"
        elif any(
            keyword in combined_text
            for keyword in [
                "PHILIPPINES",
                "MANILA",
                "MAKATI",
                "TAGUIG",
                "ITPC- PHILIPPINES",
                "FINANCE CENTER",
            ]
        ):
            return "PH"
        elif any(
            keyword in combined_text
            for keyword in ["INDONESIA", "JAKARTA", "PTIII- INDONESIA", "PRUDENTIAL CENTER"]
        ):
            return "ID"
        elif any(
            keyword in combined_text
            for keyword in ["OMAN", "MUSCAT", "INSPIRA OMAN", "BAIT MAHMIYAT"]
        ):
            return "OM"
        elif any(keyword in combined_text for keyword in ["SINGAPORE", "SINGAPUR"]):
            return "SG"
        elif any(keyword in combined_text for keyword in ["SAUDI", "ARABIA", "RIYADH", "JEDDAH"]):
            return "SA"
        elif any(keyword in combined_text for keyword in ["CANADA", "TORONTO", "VANCOUVER"]):
            return "CA"
        elif any(
            keyword in combined_text
            for keyword in ["USA", "UNITED STATES", "NEW YORK", "CALIFORNIA"]
        ):
            return "US"
        elif any(keyword in combined_text for keyword in ["KENYA", "NAIROBI"]):
            return "KE"
        elif any(keyword in combined_text for keyword in ["CAYMAN", "GEORGE TOWN"]):
            return "KY"
        else:
            return "IN"  # Default to India

    def map_location_type(self, location_type_str: str) -> str:
        """Map location type to enum value"""
        if not location_type_str or location_type_str == "null":
            return "BRANCH_OFFICE"  # Default

        # Map common variations
        type_mapping = {
            "HEADQUARTERS": "HEADQUARTERS",
            "BRANCH_OFFICE": "BRANCH_OFFICE",
            "REMOTE_OFFICE": "REMOTE_OFFICE",
            "CLIENT_SITE": "CLIENT_SITE",
            "HOME_OFFICE": "HOME_OFFICE",
        }

        normalized = str(location_type_str).replace(" ", "_").upper()
        return type_mapping.get(normalized, "BRANCH_OFFICE")

    def prepare_bulk_data(
        self, locations: List[LocationRecord], country_cache: Dict[str, str], admin_id: str
    ) -> List[tuple]:
        """Prepare data for bulk operations"""
        inserts = []
        current_time = datetime.now()

        for location in locations:
            try:
                # Determine country
                country_iso = self.determine_country_from_location_data(location)
                country_id = country_cache.get(country_iso)

                if not country_id:
                    logger.warning(
                        f"Country {country_iso} not found for location '{location.name}' (code: {location.location_code})"
                    )
                    continue

                # Map location type
                location_type = self.map_location_type(location.location_type)

                # Parse dates - ensure all datetime objects are naive (no timezone)
                created_at = current_time
                if location.created_at:
                    try:
                        # Parse and ensure naive datetime
                        date_str = str(location.created_at).replace("T", " ").split(".")[0]
                        if "+" in date_str:
                            date_str = date_str.split("+")[0]  # Remove timezone
                        if "Z" in date_str:
                            date_str = date_str.replace("Z", "")  # Remove UTC indicator
                        created_at = datetime.fromisoformat(date_str)
                    except Exception as e:
                        logger.debug(f"Failed to parse created_at '{location.created_at}': {e}")
                        created_at = current_time

                updated_at = current_time
                if location.updated_at:
                    try:
                        # Parse and ensure naive datetime
                        date_str = str(location.updated_at).replace("T", " ").split(".")[0]
                        if "+" in date_str:
                            date_str = date_str.split("+")[0]  # Remove timezone
                        if "Z" in date_str:
                            date_str = date_str.replace("Z", "")  # Remove UTC indicator
                        updated_at = datetime.fromisoformat(date_str)
                    except Exception as e:
                        logger.debug(f"Failed to parse updated_at '{location.updated_at}': {e}")
                        updated_at = current_time

                # Handle required fields with defaults for null values
                address_line1 = location.address_line1 or "N/A"
                city = location.city or "Unknown City"
                state = location.state or "Unknown State" 
                postal_code = location.postal_code or "00000"
                
                # Prepare row data
                row_data = (
                    uuid.uuid4(),  # id
                    location.name,  # name
                    location.location_code,  # location_code
                    location_type,  # location_type
                    address_line1,  # address_line1 (required, default "N/A")
                    location.address_line2,  # address_line2
                    city,  # city (required, default "Unknown City")
                    state,  # state (required, default "Unknown State")
                    postal_code,  # postal_code (required, default "00000")
                    uuid.UUID(country_id),  # country_id
                    location.latitude,  # latitude
                    location.longitude,  # longitude
                    location.phone,  # phone
                    location.email,  # email
                    location.timezone,  # timezone
                    location.is_active,  # is_active
                    location.capacity,  # capacity
                    created_at,  # created_at
                    updated_at,  # updated_at
                    uuid.UUID(admin_id) if admin_id else None,  # created_by
                )

                inserts.append(row_data)

            except Exception as e:
                logger.error(f"Error preparing data for location {location.name}: {e}")
                continue

        return inserts

    async def bulk_upsert_locations(
        self,
        locations: List[LocationRecord],
        location_cache: set,
        country_cache: Dict[str, str],
        admin_id: str,
    ):
        """Perform bulk upsert operations"""
        logger.info(f"Starting bulk upsert for {len(locations)} location records")

        # Deduplicate locations by location_code within the batch
        unique_locations = {}
        duplicates_in_batch = 0
        
        for location in locations:
            if location.location_code not in unique_locations:
                unique_locations[location.location_code] = location
            else:
                duplicates_in_batch += 1
                logger.debug(f"Skipping duplicate location_code in batch: {location.location_code}")
        
        deduplicated_locations = list(unique_locations.values())
        logger.info(f"Deduplicated {duplicates_in_batch} duplicate location codes within batch. Processing {len(deduplicated_locations)} unique locations.")

        # Prepare bulk data for unique locations only
        insert_data = self.prepare_bulk_data(deduplicated_locations, country_cache, admin_id)

        # Filter out existing locations
        new_locations = []
        skipped_existing = 0
        skipped_missing_country = 0

        for i, location in enumerate(deduplicated_locations):
            if location.location_code in location_cache:
                skipped_existing += 1
            elif i >= len(insert_data):
                skipped_missing_country += 1
            else:
                new_locations.append(insert_data[i])

        logger.info(
            f"Processing breakdown: {len(new_locations)} new, {skipped_existing} existing, {skipped_missing_country} filtered out, {duplicates_in_batch} duplicates in batch"
        )

        stats = {"inserts": 0, "updates": 0, "errors": 0}

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                # Bulk insert new locations
                if new_locations:
                    try:
                        await conn.executemany(
                            """
                            INSERT INTO locations (
                                id, name, location_code, location_type, address_line1, address_line2,
                                city, state, postal_code, country_id, latitude, longitude,
                                phone, email, timezone, is_active, capacity, created_at, updated_at, created_by
                            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20)
                        """,
                            new_locations,
                        )
                        stats["inserts"] = len(new_locations)
                        logger.info(f"Bulk inserted {len(new_locations)} new locations")
                    except Exception as e:
                        logger.error(f"Bulk insert error: {e}")
                        stats["errors"] += len(new_locations)

        return stats


async def ultra_optimized_main():
    """Main async function with maximum optimizations"""
    logger.info("🚀 Starting Ultra-Optimized Locations Dump")

    BASE_URL = (
        "https://eijs.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/locationsV2"
    )
    DATABASE_URL = settings.database_url

    overall_start = time.time()

    try:
        # Phase 1: Ultra-fast API extraction with geocoding
        logger.info("Phase 1: Ultra-fast API extraction with geocoding...")
        extraction_start = time.time()

        async with UltraOptimizedOracleAPIExtractor(
            BASE_URL, oracle_username, oracle_password
        ) as extractor:
            locations = await extractor.extract_all_locations_async()

        extraction_time = time.time() - extraction_start
        logger.info(f"API extraction completed in {extraction_time:.2f} seconds")

        if not locations:
            logger.warning("No location records extracted")
            return

        # Phase 2: Ultra-fast database operations
        logger.info("Phase 2: Ultra-fast database operations...")
        db_start = time.time()

        async with UltraOptimizedDatabaseLoader(DATABASE_URL) as loader:
            # Load caches
            location_cache, country_cache, admin_id = await loader.load_lookup_caches()

            # Bulk upsert
            stats = await loader.bulk_upsert_locations(
                locations, location_cache, country_cache, admin_id
            )

        db_time = time.time() - db_start
        logger.info(f"Database operations completed in {db_time:.2f} seconds")

        # Results
        total_time = time.time() - overall_start

        logger.info("\n" + "=" * 60)
        logger.info("🎉 ULTRA-OPTIMIZED LOCATION DUMP COMPLETED")
        logger.info("=" * 60)
        logger.info(f"Total location records processed: {len(locations)}")
        logger.info(f"New records inserted: {stats['inserts']}")
        logger.info(f"Existing records updated: {stats['updates']}")
        logger.info(f"Errors encountered: {stats['errors']}")

        if len(locations) > 0:
            logger.info(
                f"Success rate: {((stats['inserts'] + stats['updates']) / len(locations) * 100):.1f}%"
            )

        logger.info(f"")
        logger.info(f"⚡ Performance Metrics:")
        logger.info(f"   API extraction: {extraction_time:.2f}s")
        logger.info(f"   Database ops:   {db_time:.2f}s")
        logger.info(f"   Total time:     {total_time:.2f}s ({total_time/60:.1f} minutes)")
        if total_time > 0:
            logger.info(f"   Throughput:     {len(locations)/total_time:.1f} records/second")
        logger.info("=" * 60)

        # Show sample of geocoded states
        geocoded_count = sum(1 for loc in locations if loc.state)
        logger.info(f"📍 Geocoded states for {geocoded_count} locations")

    except Exception as e:
        logger.error(f"Ultra-optimized dump failed: {e}")
        raise


def main():
    """Wrapper to run async main"""
    return asyncio.run(ultra_optimized_main())


if __name__ == "__main__":
    main()
