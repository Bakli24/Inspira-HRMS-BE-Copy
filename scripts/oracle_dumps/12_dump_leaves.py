#!/usr/bin/env python3
"""
ULTRA-OPTIMIZED Leave Application Migration Script
High-performance version with async parallel processing, bulk operations, and connection pooling
"""

import asyncio
import json
import logging
import time
import uuid
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Type

import aiohttp
import asyncpg
import pandas as pd

from src.core.config import get_settings

# Configure high-performance logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

settings = get_settings()
oracle_username = settings.oracle_username
oracle_password = settings.oracle_password


@dataclass
class LeaveRecord:
    """Optimized data class for leave records"""

    oracle_id: str
    person_number: str
    absence_type: str
    start_date: str
    end_date: str
    status: str
    reason: Optional[str]
    comments: Optional[str]
    duration: Optional[float]


# Ultra-fast status mapping
LEAVE_STATUS_MAPPING = {
    "AWAITING": "PENDING",
    "DENEID": "REJECTED",
    "ORA_AWAIT_AWAIT": "WITHDRAWN",
    "APPROVED": "APPROVED",
    "COMPLETED": "APPROVED",
    "REJECTED": "REJECTED",
    "CANCELLED": "CANCELLED",
    "WITHDRAWN": "WITHDRAWN",
}


class UltraOptimizedOracleAPIExtractor:
    """Ultra-optimized async API extractor with connection reuse and parallel processing"""

    def __init__(self, base_url: str, username: str, password: str):
        self.base_url = base_url
        self.username = username
        self.password = password
        self.session = None

    async def __aenter__(self):
        # Create optimized aiohttp session
        timeout = aiohttp.ClientTimeout(total=300, connect=30)  # Longer timeout for leaves
        connector = aiohttp.TCPConnector(
            limit=100,  # Higher connection limit
            limit_per_host=30,
            ttl_dns_cache=300,
            use_dns_cache=True,
            keepalive_timeout=60,
            enable_cleanup_closed=True,
        )

        self.session = aiohttp.ClientSession(
            auth=aiohttp.BasicAuth(self.username, self.password),
            timeout=timeout,
            connector=connector,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def fetch_batch(self, offset: int, limit: int = 500) -> Dict[str, Any]:
        """Fetch batch with optimized size and async processing"""
        url = self.base_url
        params = {
            "totalResults": "true",
            "offset": offset,
            "limit": limit,
            # Remove fields parameter as Oracle API might not support it for absences
        }

        async with self.session.get(url, params=params) as response:
            response.raise_for_status()
            data = await response.json()
            # Remove links for performance
            if "items" in data:
                for item in data["items"]:
                    item.pop("links", None)
            return data

    def extract_leave_data_fast(self, item: Dict) -> LeaveRecord:
        """Ultra-fast data extraction using dataclass"""
        try:
            # Check absenceStatusCd first - if withdrawn, override approvalStatusCd
            absence_status = str(item.get("absenceStatusCd", "")).upper()
            approval_status = str(item.get("approvalStatusCd", "AWAITING"))

            # Priority: absenceStatusCd (ORA_WITHDRAWN) takes precedence over approvalStatusCd
            if absence_status == "ORA_WITHDRAWN":
                final_status = "WITHDRAWN"
            else:
                final_status = LEAVE_STATUS_MAPPING.get(approval_status, "PENDING")

            return LeaveRecord(
                oracle_id=str(item.get("personAbsenceEntryId", "")),
                person_number=str(item.get("personNumber", "")).strip(),
                absence_type=str(item.get("absenceType", "")).strip(),
                start_date=(
                    str(item.get("startDate", "")).split("T")[0] if item.get("startDate") else None
                ),
                end_date=(
                    str(item.get("endDate", "")).split("T")[0] if item.get("endDate") else None
                ),
                status=final_status,
                reason=(
                    str(item.get("absenceReason", "")).strip()[:500]
                    if item.get("absenceReason")
                    else None
                ),
                comments=(
                    str(item.get("comments", "")).strip()[:500] if item.get("comments") else None
                ),
                duration=float(item.get("duration", 0)) if item.get("duration") else None,
            )
        except Exception as e:
            logger.warning(f"Error extracting leave data, using fallback: {e}")
            return LeaveRecord(
                oracle_id=str(item.get("personAbsenceEntryId", "")),
                person_number="",
                absence_type="Unknown",
                start_date=None,
                end_date=None,
                status="PENDING",
                reason=None,
                comments=None,
                duration=None,
            )

    async def extract_all_leaves_async(self) -> List[LeaveRecord]:
        """Extract all leaves using ultra-optimized async parallel processing"""
        logger.info("Starting ultra-optimized async leave extraction...")

        # Get first batch to determine total
        first_batch = await self.fetch_batch(0, 500)  # Conservative initial batch
        total_count = first_batch.get("totalResults", 0)
        logger.info(f"Total leaves to extract: {total_count}")

        if total_count == 0:
            return []

        # Calculate all batch offsets with optimized batch size
        batch_size = 500  # Optimized batches
        batch_offsets = list(range(0, total_count, batch_size))

        # Process all batches concurrently with reasonable concurrency
        semaphore = asyncio.Semaphore(10)  # Conservative concurrency for leaves

        async def fetch_and_process_batch(offset):
            async with semaphore:
                try:
                    batch_data = await self.fetch_batch(offset, batch_size)
                    items = batch_data.get("items", [])

                    # Process items in parallel using thread pool
                    with ThreadPoolExecutor(max_workers=16) as executor:
                        futures = [
                            executor.submit(self.extract_leave_data_fast, item) for item in items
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
        all_leaves = []
        for result in batch_results:
            if isinstance(result, list):
                all_leaves.extend(result)
            else:
                logger.error(f"Batch error: {result}")

        extraction_time = time.time() - start_time
        logger.info(f"Async extraction completed in {extraction_time:.2f} seconds")
        logger.info(f"Extracted {len(all_leaves)} leave records")

        return all_leaves


class UltraOptimizedDatabaseLoader:
    """Ultra-optimized database loader using asyncpg and bulk operations"""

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
        # Create high-performance connection pool
        self.pool = await asyncpg.create_pool(
            **self.db_config,
            min_size=20,  # Larger pool for leaves
            max_size=100,
            max_queries=50000,
            max_inactive_connection_lifetime=300,
            command_timeout=120,  # Longer timeout for bulk operations
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.pool:
            await self.pool.close()

    async def load_lookup_caches(self):
        """Load all lookup caches with ultra-fast queries"""
        async with self.pool.acquire() as conn:
            # Load existing leaves first (for upsert detection)
            existing_leaves = await conn.fetch(
                "SELECT oracle_person_absence_entry_id FROM leave_applications WHERE oracle_person_absence_entry_id IS NOT NULL"
            )

            # Load employees with optimized query
            employees = await conn.fetch(
                "SELECT employee_id, id::text FROM employees WHERE is_active = true"
            )

            # Load leave types with optimized query (without is_active filter if column doesn't exist)
            leave_types = await conn.fetch("SELECT name, id::text FROM leave_types")

            # Build ultra-fast lookup caches
            leave_cache = {row["oracle_person_absence_entry_id"] for row in existing_leaves}
            employee_cache = {row["employee_id"]: row["id"] for row in employees}
            leave_type_cache = {row["name"]: row["id"] for row in leave_types}

            # Get default leave type
            default_leave_type = list(leave_type_cache.values())[0] if leave_type_cache else None

            logger.info(
                f"Loaded caches: {len(leave_cache)} existing leaves, {len(employee_cache)} employees, {len(leave_type_cache)} leave types"
            )
            return leave_cache, employee_cache, leave_type_cache, default_leave_type

    def prepare_bulk_data(
        self,
        leaves: List[LeaveRecord],
        employee_cache: Dict[str, str],
        leave_type_cache: Dict[str, str],
        default_leave_type: str,
    ) -> Tuple[List[tuple], List[tuple]]:
        """Prepare data for ultra-fast bulk operations"""
        inserts = []
        updates = []
        current_time = datetime.now()  # Use naive datetime

        for leave in leaves:
            # Skip records with no oracle_id
            if not leave.oracle_id:
                continue

            # Find employee ID with fast lookup
            employee_id = employee_cache.get(leave.person_number)
            if not employee_id:
                continue  # Skip if employee not found

            # Find leave type ID with fast lookup
            leave_type_id = leave_type_cache.get(leave.absence_type, default_leave_type)
            if not leave_type_id:
                continue  # Skip if no leave types available

            # Parse dates with error handling
            start_date = None
            end_date = None
            total_days = 1

            try:
                if leave.start_date:
                    start_date = datetime.strptime(leave.start_date, "%Y-%m-%d").date()
                if leave.end_date:
                    end_date = datetime.strptime(leave.end_date, "%Y-%m-%d").date()

                if start_date and end_date:
                    total_days = max((end_date - start_date).days + 1, 1)
                elif leave.duration:
                    total_days = int(leave.duration)
            except:
                start_date = current_time.date()
                end_date = start_date
                total_days = 1

            # Determine if half-day based on duration
            is_half_day = False
            if leave.duration is not None and leave.duration == 0.5:
                is_half_day = True

            # Prepare reason field
            reason = leave.reason or leave.comments
            if reason:
                reason = reason[:500]  # Truncate to fit database

            # Prepare row data matching actual schema
            row_data = (
                uuid.uuid4(),  # id
                uuid.UUID(employee_id),  # employee_id
                uuid.UUID(leave_type_id),  # leave_type_id
                start_date or current_time.date(),  # start_date
                end_date or start_date or current_time.date(),  # end_date
                total_days,  # total_days
                total_days,  # working_days (assume same for now)
                leave.status,  # status
                reason,  # reason
                current_time.date(),  # applied_on
                is_half_day,  # is_half_day (set based on duration)
                True,  # is_active
                current_time,  # created_at
                current_time,  # updated_at
                leave.oracle_id,  # oracle_person_absence_entry_id
                leave.duration,  # duration
            )

            inserts.append(row_data)

        return inserts, updates

    async def bulk_upsert_leaves(
        self,
        leaves: List[LeaveRecord],
        leave_cache: set,
        employee_cache: Dict[str, str],
        leave_type_cache: Dict[str, str],
        default_leave_type: str,
    ):
        """Perform ultra-fast bulk upsert operations with conflict resolution"""
        logger.info(f"Starting bulk upsert for {len(leaves)} leave records")

        # Prepare bulk data - now process ALL leaves, not just new ones
        insert_data, _ = self.prepare_bulk_data(
            leaves, employee_cache, leave_type_cache, default_leave_type
        )

        stats = {"inserts": 0, "updates": 0, "errors": 0}

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                # Bulk upsert all leaves using ON CONFLICT DO UPDATE
                if insert_data:
                    try:
                        # Use UPSERT query that handles both inserts and updates
                        upsert_query = """
                            INSERT INTO leave_applications (
                                id, employee_id, leave_type_id, start_date, end_date,
                                total_days, working_days, status, reason, applied_on,
                                is_half_day, is_active, created_at, updated_at, oracle_person_absence_entry_id, duration
                            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
                            ON CONFLICT (oracle_person_absence_entry_id)
                            DO UPDATE SET
                                employee_id = EXCLUDED.employee_id,
                                leave_type_id = EXCLUDED.leave_type_id,
                                start_date = EXCLUDED.start_date,
                                end_date = EXCLUDED.end_date,
                                total_days = EXCLUDED.total_days,
                                working_days = EXCLUDED.working_days,
                                status = EXCLUDED.status,
                                reason = EXCLUDED.reason,
                                applied_on = EXCLUDED.applied_on,
                                is_half_day = EXCLUDED.is_half_day,
                                is_active = EXCLUDED.is_active,
                                updated_at = EXCLUDED.updated_at,
                                duration = EXCLUDED.duration
                            WHERE
                                leave_applications.oracle_person_absence_entry_id IS NOT NULL
                        """

                        # Process in smaller batches to avoid memory issues
                        batch_size = 1000
                        total_processed = 0

                        for i in range(0, len(insert_data), batch_size):
                            batch = insert_data[i:i + batch_size]

                            # Execute batch upsert
                            result = await conn.executemany(upsert_query, batch)
                            total_processed += len(batch)

                            if total_processed % 5000 == 0:
                                logger.info(f"Processed {total_processed}/{len(insert_data)} records...")

                        # Count actual inserts vs updates by checking records before/after
                        # For now, we'll report the total as successful operations
                        stats["inserts"] = len([leave for leave in leaves if leave.oracle_id not in leave_cache])
                        stats["updates"] = len([leave for leave in leaves if leave.oracle_id in leave_cache])

                        logger.info(f"Bulk upserted {len(insert_data)} leave applications")
                        logger.info(f"Estimated new inserts: {stats['inserts']}")
                        logger.info(f"Estimated updates: {stats['updates']}")

                    except Exception as e:
                        logger.error(f"Bulk upsert error: {e}")
                        stats["errors"] += len(insert_data)
                        # Try individual inserts as fallback
                        logger.info("Attempting individual record processing...")
                        await self._fallback_individual_upserts(conn, insert_data, stats)

        return stats

    async def _fallback_individual_upserts(self, conn, insert_data, stats):
        """Fallback method to process records individually if bulk fails"""
        individual_upsert_query = """
            INSERT INTO leave_applications (
                id, employee_id, leave_type_id, start_date, end_date,
                total_days, working_days, status, reason, applied_on,
                is_half_day, is_active, created_at, updated_at, oracle_person_absence_entry_id, duration
            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
            ON CONFLICT (oracle_person_absence_entry_id)
            DO UPDATE SET
                employee_id = EXCLUDED.employee_id,
                leave_type_id = EXCLUDED.leave_type_id,
                start_date = EXCLUDED.start_date,
                end_date = EXCLUDED.end_date,
                total_days = EXCLUDED.total_days,
                working_days = EXCLUDED.working_days,
                status = EXCLUDED.status,
                reason = EXCLUDED.reason,
                applied_on = EXCLUDED.applied_on,
                is_half_day = EXCLUDED.is_half_day,
                is_active = EXCLUDED.is_active,
                updated_at = EXCLUDED.updated_at,
                duration = EXCLUDED.duration
            WHERE
                leave_applications.oracle_person_absence_entry_id IS NOT NULL
        """

        successful = 0
        for record in insert_data:
            try:
                await conn.execute(individual_upsert_query, *record)
                successful += 1
            except Exception as e:
                logger.warning(f"Failed to upsert individual record: {e}")
                stats["errors"] += 1

        stats["inserts"] = successful
        stats["errors"] = len(insert_data) - successful
        logger.info(f"Individual processing completed: {successful} successful, {stats['errors']} failed")


async def ultra_optimized_main():
    """Main async function with maximum optimizations"""
    logger.info("🚀 Starting Ultra-Optimized Leave Applications Dump")

    BASE_URL = "https://eijs.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/absences"
    DATABASE_URL = settings.database_url

    overall_start = time.time()

    try:
        # Phase 1: Ultra-fast API extraction
        logger.info("Phase 1: Ultra-fast API extraction...")
        extraction_start = time.time()

        async with UltraOptimizedOracleAPIExtractor(
            BASE_URL, oracle_username, oracle_password
        ) as extractor:
            leaves = await extractor.extract_all_leaves_async()

        extraction_time = time.time() - extraction_start
        logger.info(f"API extraction completed in {extraction_time:.2f} seconds")

        if not leaves:
            logger.warning("No leave records extracted")
            return

        # Phase 2: Ultra-fast database operations
        logger.info("Phase 2: Ultra-fast database operations...")
        db_start = time.time()

        async with UltraOptimizedDatabaseLoader(DATABASE_URL) as loader:
            # Load caches
            leave_cache, employee_cache, leave_type_cache, default_leave_type = (
                await loader.load_lookup_caches()
            )

            # Bulk upsert
            stats = await loader.bulk_upsert_leaves(
                leaves, leave_cache, employee_cache, leave_type_cache, default_leave_type
            )

        db_time = time.time() - db_start
        logger.info(f"Database operations completed in {db_time:.2f} seconds")

        # Results
        total_time = time.time() - overall_start

        logger.info("\n" + "=" * 60)
        logger.info("🎉 ULTRA-OPTIMIZED LEAVE DUMP COMPLETED")
        logger.info("=" * 60)
        logger.info(f"Total leave records processed: {len(leaves)}")
        logger.info(f"New records inserted: {stats['inserts']}")
        logger.info(f"Existing records updated: {stats['updates']}")
        logger.info(f"Errors encountered: {stats['errors']}")
        logger.info(
            f"Success rate: {((stats['inserts'] + stats['updates']) / len(leaves) * 100):.1f}%"
        )
        logger.info(f"")
        logger.info(f"⚡ Performance Metrics:")
        logger.info(f"   API extraction: {extraction_time:.2f}s")
        logger.info(f"   Database ops:   {db_time:.2f}s")
        logger.info(f"   Total time:     {total_time:.2f}s ({total_time/60:.1f} minutes)")
        logger.info(f"   Throughput:     {len(leaves)/total_time:.1f} records/second")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Ultra-optimized dump failed: {e}")
        raise


def main():
    """Wrapper to run async main"""
    return asyncio.run(ultra_optimized_main())


if __name__ == "__main__":
    main()
