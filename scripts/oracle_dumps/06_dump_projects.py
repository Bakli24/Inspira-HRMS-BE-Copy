import pandas as pd
import uuid
from datetime import datetime, date, timezone
from typing import Optional, Dict, Any, List, Tuple
import logging
import asyncio
import aiohttp
import asyncpg
import sys
import os
import time
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor, as_completed
import multiprocessing as mp
from dataclasses import dataclass
import json
from src.core.config import get_settings

settings = get_settings()

oracle_username = settings.oracle_username
oracle_password = settings.oracle_password

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, project_root)

# Set up logging with performance focus
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class ProjectRecord:
    """Optimized data class for project records"""
    name: str
    project_code: str
    description: Optional[str]
    client_name: str
    start_date: Optional[str]
    planned_end_date: Optional[str]
    project_manager_id: Optional[str]
    delivery_head_id: Optional[str]
    status: str
    currency: str
    is_billable: bool
    created_at: Optional[str]
    created_by: str
    oracle_project_id: str


class UltraOptimizedOracleAPIExtractor:
    """Ultra-optimized async API extractor with connection reuse and parallel processing"""
    
    def __init__(self, base_url: str, username: str, password: str):
        self.base_url = base_url
        self.username = username
        self.password = password
        self.session = None
        
    async def __aenter__(self):
        # Create optimized aiohttp session
        timeout = aiohttp.ClientTimeout(total=120, connect=30)
        connector = aiohttp.TCPConnector(
            limit=50,
            limit_per_host=20,
            ttl_dns_cache=300,
            use_dns_cache=True,
            keepalive_timeout=60,
            enable_cleanup_closed=True
        )
        
        self.session = aiohttp.ClientSession(
            auth=aiohttp.BasicAuth(self.username, self.password),
            timeout=timeout,
            connector=connector,
            headers={'Content-Type': 'application/json', 'Accept': 'application/json'}
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def fetch_batch(self, offset: int, limit: int = 500) -> Dict[str, Any]:
        """Fetch batch with larger size and async processing"""
        url = f"{self.base_url}/projects"
        params = {
            'expand': 'ProjectTeamMembers,ProjectCustomers',  # Only essential fields
            'totalResults': 'true',
            'offset': offset,
            'limit': limit,
            'fields': 'ProjectId,ProjectName,ProjectNumber,ProjectDescription,ProjectStatus,ProjectCurrencyCode,ProjectStartDate,ProjectEndDate,CreationDate,CreatedBy,ProjectTeamMembers,ProjectCustomers'
        }
        
        async with self.session.get(url, params=params) as response:
            response.raise_for_status()
            return await response.json()
    
    def extract_project_data_fast(self, project: Dict) -> ProjectRecord:
        """Ultra-fast data extraction using dataclass with robust error handling"""
        try:
            team_members = project.get('ProjectTeamMembers', []) or []
            project_customers = project.get('ProjectCustomers', []) or []
            
            # Fast team member extraction with safety checks
            project_manager_id = None
            delivery_head_id = None
            is_billable = False
            
            for member in team_members or []:
                try:
                    role = member.get('ProjectRole', '') if member else ''
                    if role == 'Project Manager' and not project_manager_id:
                        person_id = member.get('PersonId')
                        if person_id:
                            project_manager_id = str(person_id)
                    elif role == 'Delivery Head' and not delivery_head_id:
                        person_id = member.get('PersonId')
                        if person_id:
                            delivery_head_id = str(person_id)
                    
                    assignment_type = member.get('AssignmentType')
                    if assignment_type and str(assignment_type).upper() == 'BILLABLE':
                        is_billable = True
                except:
                    continue  # Skip problematic team member
            
            # Fast client extraction with safety
            client_name = 'Unknown'
            try:
                if project_customers:
                    party_name = project_customers[0].get('PartyName')
                    if party_name:
                        client_name = str(party_name).strip()[:255]
            except:
                pass
            
            # Fast date parsing
            def parse_date_fast(date_str):
                if not date_str:
                    return None
                try:
                    date_str = str(date_str)
                    if 'T' in date_str:
                        return date_str.split('T')[0]
                    return date_str
                except:
                    return None
            
            # Status mapping with complete null safety
            status = 'PLANNING'
            try:
                project_status = project.get('ProjectStatus')
                if project_status:
                    status_str = str(project_status).strip().upper()
                    status_map = {'ACTIVE': 'ACTIVE', 'CLOSED': 'COMPLETED', 'CANCELLED': 'CANCELLED', 'ON_HOLD': 'ON_HOLD'}
                    status = status_map.get(status_str, 'PLANNING')
            except:
                pass
            
            # Safe string extraction with defaults
            def safe_str(value, default='', max_len=None):
                try:
                    if value is None:
                        return default
                    result = str(value).strip()
                    if max_len:
                        result = result[:max_len]
                    return result if result else default
                except:
                    return default
            
            return ProjectRecord(
                name=safe_str(project.get('ProjectName'), 'Unknown Project', 255),
                project_code=safe_str(project.get('ProjectNumber'), 'NO_CODE', 50),
                description=safe_str(project.get('ProjectDescription'), None),
                client_name=client_name,
                start_date=parse_date_fast(project.get('ProjectStartDate')),
                planned_end_date=parse_date_fast(project.get('ProjectEndDate')),
                project_manager_id=project_manager_id,
                delivery_head_id=delivery_head_id,
                status=status,
                currency=safe_str(project.get('ProjectCurrencyCode'), 'USD', 3),
                is_billable=is_billable,
                created_at=parse_date_fast(project.get('CreationDate')),
                created_by=safe_str(project.get('CreatedBy')),
                oracle_project_id=safe_str(project.get('ProjectId'))
            )
            
        except Exception as e:
            # Fallback for completely broken records
            logger.warning(f"Error extracting project data, using fallback: {e}")
            try:
                oracle_id = str(project.get('ProjectId', '')) if project.get('ProjectId') else ''
            except:
                oracle_id = ''
            
            return ProjectRecord(
                name='Unknown Project',
                project_code=f'ERR_{int(time.time())}',
                description=None,
                client_name='Unknown',
                start_date=None,
                planned_end_date=None,
                project_manager_id=None,
                delivery_head_id=None,
                status='PLANNING',
                currency='USD',
                is_billable=False,
                created_at=None,
                created_by='',
                oracle_project_id=oracle_id
            )
    
    async def extract_all_projects_async(self) -> List[ProjectRecord]:
        """Extract all projects using async parallel processing"""
        logger.info("Starting ultra-optimized async project extraction...")
        
        # Get first batch to determine total
        first_batch = await self.fetch_batch(0, 500)
        total_count = first_batch.get('totalResults', 0)
        logger.info(f"Total projects to extract: {total_count}")
        
        # Calculate all batch offsets
        batch_size = 500
        batch_offsets = list(range(0, total_count, batch_size))
        
        # Process all batches concurrently
        semaphore = asyncio.Semaphore(10)  # Limit concurrent requests
        
        async def fetch_and_process_batch(offset):
            async with semaphore:
                try:
                    batch_data = await self.fetch_batch(offset, batch_size)
                    items = batch_data.get('items', [])
                    
                    # Process items in parallel using thread pool
                    with ThreadPoolExecutor(max_workers=8) as executor:
                        futures = [executor.submit(self.extract_project_data_fast, item) for item in items]
                        return [future.result() for future in futures]
                        
                except Exception as e:
                    logger.error(f"Error processing batch at offset {offset}: {e}")
                    return []
        
        # Execute all batches concurrently
        start_time = time.time()
        tasks = [fetch_and_process_batch(offset) for offset in batch_offsets]
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Flatten results
        all_projects = []
        for result in batch_results:
            if isinstance(result, list):
                all_projects.extend(result)
            else:
                logger.error(f"Batch error: {result}")
        
        extraction_time = time.time() - start_time
        logger.info(f"Async extraction completed in {extraction_time:.2f} seconds")
        logger.info(f"Extracted {len(all_projects)} projects")
        
        return all_projects


class UltraOptimizedDatabaseLoader:
    """Ultra-optimized database loader using asyncpg and bulk operations"""
    
    def __init__(self, database_url: str):
        self.database_url = database_url
        self.pool = None
        
        # Parse database URL for asyncpg
        import urllib.parse as urlparse
        parsed = urlparse.urlparse(database_url)
        self.db_config = {
            'host': parsed.hostname,
            'port': parsed.port or 5432,
            'database': parsed.path[1:],  # Remove leading slash
            'user': parsed.username,
            'password': parsed.password
        }
    
    async def __aenter__(self):
        # Create connection pool
        self.pool = await asyncpg.create_pool(
            **self.db_config,
            min_size=10,
            max_size=50,
            max_queries=50000,
            max_inactive_connection_lifetime=300,
            command_timeout=60
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.pool:
            await self.pool.close()
    
    async def load_lookup_caches(self):
        """Load all lookup caches sequentially to avoid asyncpg concurrency issues"""
        async with self.pool.acquire() as conn:
            # Load existing projects first
            existing_projects = await conn.fetch(
                "SELECT project_code, oracle_project_id FROM projects WHERE project_code IS NOT NULL OR oracle_project_id IS NOT NULL"
            )
            
            # Load employees second
            employees = await conn.fetch(
                "SELECT id::text, LOWER(first_name || ' ' || last_name) as full_name, LOWER(email) as email FROM employees WHERE is_active = true"
            )
            
            # Build caches
            project_cache = set()
            for row in existing_projects:
                if row['project_code']:
                    project_cache.add(f"code:{row['project_code']}")
                if row['oracle_project_id']:
                    project_cache.add(f"oracle:{row['oracle_project_id']}")
            
            employee_cache = {}
            for row in employees:
                if row['full_name']:
                    employee_cache[row['full_name']] = row['id']
                if row['email']:
                    employee_cache[row['email']] = row['id']
            
            logger.info(f"Loaded caches: {len(project_cache)} projects, {len(employee_cache)} employees")
            return project_cache, employee_cache
    
    def prepare_bulk_data(self, projects: List[ProjectRecord], employee_cache: Dict[str, str]) -> Tuple[List[tuple], List[tuple]]:
        """Prepare data for bulk operations"""
        inserts = []
        updates = []
        current_time = datetime.now()  # Use naive datetime
        
        for project in projects:
            # Find employee ID
            created_by_id = None
            if project.created_by:
                lookup_key = project.created_by.lower()
                created_by_id = employee_cache.get(lookup_key)
                if not created_by_id:
                    # Try email pattern
                    for key, emp_id in employee_cache.items():
                        if lookup_key in key or key in lookup_key:
                            created_by_id = emp_id
                            break
            
            # Parse UUIDs
            project_manager_uuid = None
            if project.project_manager_id:
                try:
                    project_manager_uuid = uuid.UUID(project.project_manager_id)
                except:
                    pass
            
            delivery_head_uuid = None
            if project.delivery_head_id:
                try:
                    delivery_head_uuid = uuid.UUID(project.delivery_head_id)
                except:
                    pass
            
            created_by_uuid = None
            if created_by_id:
                try:
                    created_by_uuid = uuid.UUID(created_by_id)
                except:
                    pass
            
            # Parse dates
            start_date = None
            if project.start_date:
                try:
                    start_date = datetime.strptime(project.start_date, '%Y-%m-%d').date()
                except:
                    pass
            
            planned_end_date = None
            if project.planned_end_date:
                try:
                    planned_end_date = datetime.strptime(project.planned_end_date, '%Y-%m-%d').date()
                except:
                    pass
            
            created_at = current_time
            if project.created_at:
                try:
                    created_at = datetime.strptime(project.created_at, '%Y-%m-%d')
                except:
                    pass
            
            # Prepare row data
            row_data = (
                uuid.uuid4(),  # id
                project.name,
                project.project_code,
                project.description,
                project.client_name,
                None,  # client_contact_email
                None,  # client_contact_phone
                None,  # domain
                start_date,
                planned_end_date,
                None,  # actual_end_date
                project_manager_uuid,
                None,  # technical_lead_id
                None,  # presales_id
                None,  # sales_id
                delivery_head_uuid,
                None,  # location_id
                project.status,
                None,  # sow_document_url
                None,  # contract_value
                project.currency,
                None,  # planned_team_size
                0,     # current_team_size
                project.status == 'ACTIVE',  # is_active
                project.is_billable,
                created_at,
                current_time,  # updated_at
                created_by_uuid,
                project.oracle_project_id
            )
            
            inserts.append(row_data)
        
        return inserts, updates
    
    async def bulk_upsert_projects(self, projects: List[ProjectRecord], project_cache: set, employee_cache: Dict[str, str]):
        """Perform bulk upsert operations"""
        logger.info(f"Starting bulk upsert for {len(projects)} projects")
        
        # Deduplicate projects by oracle_project_id (keep the latest one)
        seen_oracle_ids = {}
        deduplicated_projects = []
        
        for project in projects:
            if project.oracle_project_id:
                if project.oracle_project_id not in seen_oracle_ids:
                    seen_oracle_ids[project.oracle_project_id] = project
                    deduplicated_projects.append(project)
                # Skip duplicates - could optionally keep the latest based on some criteria
            else:
                deduplicated_projects.append(project)
        
        original_count = len(projects)
        deduplicated_count = len(deduplicated_projects)
        if original_count != deduplicated_count:
            logger.info(f"Deduplicated {original_count - deduplicated_count} duplicate projects")
        
        projects = deduplicated_projects
        logger.info(f"Processing {len(projects)} unique projects after deduplication")
        
        # Prepare bulk data
        insert_data, _ = self.prepare_bulk_data(projects, employee_cache)
        
        # Split into existing and new projects
        new_projects = []
        existing_projects = []
        
        for i, project in enumerate(projects):
            if (f"code:{project.project_code}" in project_cache or 
                f"oracle:{project.oracle_project_id}" in project_cache):
                existing_projects.append((project, insert_data[i]))
            else:
                new_projects.append(insert_data[i])
        
        stats = {'inserts': 0, 'updates': 0, 'errors': 0}
        
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                # Bulk insert new projects
                if new_projects:
                    try:
                        await conn.executemany('''
                            INSERT INTO projects (
                                id, name, project_code, description, client_name, client_contact_email,
                                client_contact_phone, domain, start_date, planned_end_date, actual_end_date,
                                project_manager_id, technical_lead_id, presales_id, sales_id, delivery_head_id,
                                location_id, status, sow_document_url, contract_value, currency,
                                planned_team_size, current_team_size, is_active, is_billable,
                                created_at, updated_at, created_by, oracle_project_id
                            ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25, $26, $27, $28, $29)
                        ''', new_projects)
                        stats['inserts'] = len(new_projects)
                        logger.info(f"Bulk inserted {len(new_projects)} new projects")
                    except Exception as e:
                        logger.error(f"Bulk insert error: {e}")
                        stats['errors'] += len(new_projects)
                
                # Update existing projects
                if existing_projects:
                    try:
                        update_data = []
                        for project, row_data in existing_projects:
                            update_row = (
                                row_data[1],   # name
                                row_data[3],   # description
                                row_data[4],   # client_name
                                row_data[8],   # start_date
                                row_data[9],   # planned_end_date
                                row_data[11],  # project_manager_id
                                row_data[15],  # delivery_head_id
                                row_data[17],  # status
                                row_data[20],  # currency
                                row_data[23],  # is_active
                                row_data[24],  # is_billable
                                row_data[26],  # updated_at
                                row_data[28],  # oracle_project_id
                                project.project_code  # WHERE condition
                            )
                            update_data.append(update_row)
                        
                        await conn.executemany('''
                            UPDATE projects SET
                                name = $1, description = $2, client_name = $3, start_date = $4,
                                planned_end_date = $5, project_manager_id = $6, delivery_head_id = $7,
                                status = $8, currency = $9, is_active = $10, is_billable = $11,
                                updated_at = $12, oracle_project_id = COALESCE($13, oracle_project_id)
                            WHERE project_code = $14
                        ''', update_data)
                        stats['updates'] = len(existing_projects)
                        logger.info(f"Bulk updated {len(existing_projects)} existing projects")
                    except Exception as e:
                        logger.error(f"Bulk update error: {e}")
                        stats['errors'] += len(existing_projects)
        
        return stats


async def ultra_optimized_main():
    """Main async function with ultra optimizations"""
    logger.info("🚀 Starting Ultra-Optimized Project Dump")
    
    BASE_URL = "https://eijs-test.fa.em2.oraclecloud.com:443/fscmRestApi/resources/11.13.18.05"
    DATABASE_URL = settings.database_url
    
    overall_start = time.time()
    
    try:
        # Phase 1: Async API extraction
        logger.info("Phase 1: Ultra-fast API extraction...")
        extraction_start = time.time()
        
        async with UltraOptimizedOracleAPIExtractor(BASE_URL, oracle_username, oracle_password) as extractor:
            projects = await extractor.extract_all_projects_async()
        
        extraction_time = time.time() - extraction_start
        logger.info(f"API extraction completed in {extraction_time:.2f} seconds")
        
        if not projects:
            logger.warning("No projects extracted")
            return
        
        # Phase 2: Ultra-fast database operations
        logger.info("Phase 2: Ultra-fast database operations...")
        db_start = time.time()
        
        async with UltraOptimizedDatabaseLoader(DATABASE_URL) as loader:
            # Load caches
            project_cache, employee_cache = await loader.load_lookup_caches()
            
            # Bulk upsert
            stats = await loader.bulk_upsert_projects(projects, project_cache, employee_cache)
        
        db_time = time.time() - db_start
        logger.info(f"Database operations completed in {db_time:.2f} seconds")
        
        # Results
        total_time = time.time() - overall_start
        
        logger.info("\n" + "="*60)
        logger.info("🎉 ULTRA-OPTIMIZED DUMP COMPLETED")
        logger.info("="*60)
        logger.info(f"Total projects processed: {len(projects)}")
        logger.info(f"New records inserted: {stats['inserts']}")
        logger.info(f"Existing records updated: {stats['updates']}")
        logger.info(f"Errors encountered: {stats['errors']}")
        logger.info(f"Success rate: {((stats['inserts'] + stats['updates']) / len(projects) * 100):.1f}%")
        logger.info(f"")
        logger.info(f"⚡ Performance Metrics:")
        logger.info(f"   API extraction: {extraction_time:.2f}s")
        logger.info(f"   Database ops:   {db_time:.2f}s")
        logger.info(f"   Total time:     {total_time:.2f}s ({total_time/60:.1f} minutes)")
        logger.info(f"   Throughput:     {len(projects)/total_time:.1f} projects/second")
        logger.info("="*60)
        
    except Exception as e:
        logger.error(f"Ultra-optimized dump failed: {e}")
        raise


def main():
    """Wrapper to run async main"""
    return asyncio.run(ultra_optimized_main())


if __name__ == "__main__":
    main()