#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Country Data Migration Script with Upsert Support
Migrates Oracle HCM country data to PostgreSQL database using async SQLAlchemy

Features:
- Fetches data from Oracle Cloud API
- Async database operations for better performance
- Upsert operations: inserts new records, updates existing ones
- Timezone-aware datetime handling
- Batch processing for large datasets
- Comprehensive validation and error handling
- Dry run mode for testing

Upsert Logic:
- Countries are identified by iso_code_2 (primary identifier)
- Existing countries are updated with new data
- New countries are inserted
- Original created_at and created_by are preserved for existing records
- updated_at is always set to current processed data timestamp
"""

import sys
import os
import uuid
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Optional
import requests
import json
import getpass
from src.core.config import get_settings

settings = get_settings()

oracle_username = settings.oracle_username
oracle_password = settings.oracle_password

# Start of API Code



# Optional database imports
try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from sqlalchemy import create_engine
    DATABASE_SUPPORT = True
except ImportError:
    DATABASE_SUPPORT = False
    print("Warning: PostgreSQL database support not available. Install psycopg2 and sqlalchemy for database functionality.")

class CountryDataProcessor:
    def __init__(self):
        self.data_cache = {}
        # Get the directory of the current script
        script_dir = os.path.dirname(os.path.abspath(__file__))
        self.json_files = {
            'names': os.path.join(script_dir, 'country_names.json'),
            'iso3': os.path.join(script_dir, 'country_iso3.json'), 
            'phone': os.path.join(script_dir, 'country_phone.json'),
            'currencies': os.path.join(script_dir, 'country_currencies.json')
        }
        
    def fetch_and_save_reference_data(self):
        """Fetch and save reference data from country.io and restcountries APIs (run once)"""
        
        # API endpoints for reference data
        apis = {
            'names': 'http://country.io/names.json',
            'iso3': 'http://country.io/iso3.json',
            'phone': 'http://country.io/phone.json',
            'currencies': 'https://restcountries.com/v3.1/all?fields=name,currencies'
        }
        
        print("Fetching reference data from APIs...")
        
        for key, url in apis.items():
            try:
                print(f"Fetching {key} data from {url}")
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                
                data = response.json()
                
                # Save to JSON file
                # with open(self.json_files[key], 'w', encoding='utf-8') as f:
                #     json.dump(data, f, indent=2, ensure_ascii=False)
                
                # Cache in memory
                self.data_cache[key] = data
                print(f"✓ Successfully saved {key} data to {self.json_files[key]}")
                
            except requests.exceptions.RequestException as e:
                print(f"✗ Error fetching {key} data: {e}")
                return False
            except json.JSONDecodeError as e:
                print(f"✗ Error parsing JSON for {key}: {e}")
                return False
            except Exception as e:
                print(f"✗ Unexpected error with {key}: {e}")
                return False
                
        return True
    
    def save_to_excel(self, data, filename='country_data_output.xlsx'):
        """Save processed data to Excel file"""
        
        if not data:
            print("No data to save.")
            return False
        
        try:
            df = pd.DataFrame(data)
            df = df.drop_duplicates(subset='iso_code_2')
            # Reorder columns to match requirements
            column_order = [
                'id', 'name', 'iso_code_2', 'iso_code_3', 'phone_code', 
                'currency_code', 'currency_symbol', 'is_active', 
                'created_at', 'updated_at', 'created_by'
            ]
            
            df = df[column_order]
            
            # Save to Excel
            df.to_excel(filename, index=False, engine='openpyxl')
            print(f"✓ Data saved to {filename}")
            
            # Display first few rows
            print("\nFirst 5 rows of processed data:")
            print(df.head().to_string(index=False))
            
            print(f"\nTotal records processed: {len(df)}")
            
            return True
            
        except Exception as e:
            print(f"✗ Error saving to Excel: {e}")
            return False

    def get_database_config(self):
        """Get database configuration from user input"""
        
        print("\n" + "=" * 50)
        print("PostgreSQL DATABASE CONFIGURATION")
        print("=" * 50)
        
        config = {}
        config['host'] = input("Database Host (default: localhost): ").strip() or 'localhost'
        config['port'] = input("Database Port (default: 5432): ").strip() or '5432'
        config['database'] = input("Database Name: ").strip()
        config['user'] = input("Username: ").strip()
        config['password'] = getpass.getpass("Password: ")
        config['table'] = input("Table Name (default: countries): ").strip() or 'countries'
        
        if not config['database'] or not config['user']:
            print("Database name and username are required!")
            return None
            
        return config
    
    def load_reference_data(self):
        """Load reference data from saved JSON files"""
        
        for key, filename in self.json_files.items():
            if os.path.exists(filename):
                try:
                    with open(filename, 'r', encoding='utf-8') as f:
                        self.data_cache[key] = json.load(f)
                    print(f"✓ Loaded {key} data from {filename}")
                except Exception as e:
                    print(f"✗ Error loading {filename}: {e}")
                    return False
            else:
                print(f"✗ File {filename} not found. Run fetch_and_save_reference_data() first.")
                return False
        return True
    
    def fetch_oracle_data(self, username=None, password=None, headers=None):
        """Fetch data from Oracle Cloud API with authentication"""
        
        url = "https://eijs-test.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/locationsV2"
        params = {
            'expand': 'addresses,attachments,bannerOverrideMessages,locationLegislativeEFF',
            'limit': 5000
        }
        
        # Prepare authentication
        auth = None
        request_headers = {}
        
        if username and password:
            auth = (username, password)
            print("Using Basic Authentication...")
        elif headers:
            request_headers.update(headers)
            print("Using custom headers for authentication...")
        else:
            print("WARNING: No authentication provided. This may fail for secured APIs.")
        
        try:
            print("Fetching data from Oracle Cloud API...")
            response = requests.get(
                url, 
                params=params, 
                auth=auth,
                headers=request_headers,
                timeout=30
            )
            
            # Debug information
            print(f"Request URL: {response.url}")
            print(f"Response Status: {response.status_code}")
            
            if response.status_code == 401:
                print("✗ Authentication failed (401 Unauthorized)")
                print("Please provide valid credentials or check your authentication method.")
                return None
            
            response.raise_for_status()
            
            data = response.json()
            print("✓ Successfully fetched Oracle Cloud data")
            return data
            
        except requests.exceptions.RequestException as e:
            print(f"✗ Error fetching Oracle data: {e}")
            return None
        except json.JSONDecodeError as e:
            print(f"✗ Error parsing Oracle JSON: {e}")
            return None
    
    def get_country_name(self, iso_code_2):
        """Get country name from ISO code using cached names data"""
        names_data = self.data_cache.get('names', {})
        
        # Debug information
        if not isinstance(names_data, dict):
            print(f"DEBUG: names_data is type {type(names_data)}, expected dict")
            print(f"DEBUG: names_data content preview: {str(names_data)[:200]}...")
            return ''
            
        return names_data.get(iso_code_2, '')
    
    def get_iso_code_3(self, iso_code_2):
        """Get ISO3 code from ISO2 code using cached iso3 data"""
        iso3_data = self.data_cache.get('iso3', {})
        return iso3_data.get(iso_code_2, '')
    
    def get_phone_code(self, iso_code_2):
        """Get phone code from ISO code using cached phone data"""
        phone_data = self.data_cache.get('phone', {})
        phone_code = phone_data.get(iso_code_2, '')
        return f"+{phone_code}" if phone_code else ''
    
    def get_currency_info(self, country_name):
        """Get currency code and symbol from country name using cached currencies data"""
        currencies_data = self.data_cache.get('currencies', [])
        
        for country in currencies_data:
            if 'name' in country and 'common' in country['name']:
                if country['name']['common'] == country_name:
                    if 'currencies' in country:
                        # Get the first currency (most countries have one)
                        for currency_code, currency_info in country['currencies'].items():
                            symbol = currency_info.get('symbol', '')
                            return currency_code, symbol
        
        return '', ''
    
    def process_data(self, username=None, password=None, headers=None):
        """Main processing function to create the final dataset"""
        
        # Check if reference data files exist, if not fetch them
        if not all(os.path.exists(f) for f in self.json_files.values()):
            print("Reference data files not found. Fetching from APIs...")
            if not self.fetch_and_save_reference_data():
                print("Failed to fetch reference data. Exiting.")
                return None
        else:
            print("Reference data files found. Loading from cache...")
            if not self.load_reference_data():
                print("Failed to load reference data. Exiting.")
                return None
        
        # Fetch Oracle Cloud data with authentication
        oracle_data = self.fetch_oracle_data(username, password, headers)
        if not oracle_data:
            print("Failed to fetch Oracle data. Exiting.")
            return None
        
        # Extract items from Oracle response
        items = oracle_data.get('items', [])
        if not items:
            print("No items found in Oracle response.")
            return None
        
        print(f"Processing {len(items)} records...")
        
        # Process each record
        processed_data = []
        
        for item in items:
            # Extract basic fields
            location_id = item.get('LocationId', '')
            active_status = item.get('ActiveStatus', '')
            creation_date = item.get('CreationDate', '')
            last_update_date = item.get('LastUpdateDate', '')
            created_by = item.get('CreatedBy', '')
            
            # Extract country from addresses
            iso_code_2 = ''
            addresses = item.get('addresses', [])
            if addresses and len(addresses) > 0:
                iso_code_2 = addresses[0].get('Country', '')
            
            # Get derived fields using reference data
            name = self.get_country_name(iso_code_2)
            iso_code_3 = self.get_iso_code_3(iso_code_2)
            phone_code = self.get_phone_code(iso_code_2)
            currency_code, currency_symbol = self.get_currency_info(name)
            
            # Create processed record
            processed_record = {
                'id': location_id,
                'name': name,
                'iso_code_2': iso_code_2,
                'iso_code_3': iso_code_3,
                'phone_code': phone_code,
                'currency_code': currency_code,
                'currency_symbol': currency_symbol,
                'is_active': active_status,
                'created_at': creation_date,
                'updated_at': last_update_date,
                'created_by': created_by
            }
            
            processed_data.append(processed_record)
        
        return processed_data
    
def api_main():
    """Main execution function"""
    
    processor = CountryDataProcessor()
    
    print("=" * 60)
    print("Country Data API Processor")
    print("=" * 60)
    
    
    username = oracle_username
    password = oracle_password  
    headers = None
    
    # Process all data
    processed_data = processor.process_data(username, password, headers)
    
    if processed_data:
        # Save to Excel
        processed_data = pd.DataFrame(processed_data)
        processed_data = processed_data.drop_duplicates(subset='iso_code_2')
        
        # Ask if user wants to save to database
        print("\n" + "=" * 60)
        print("\n" + "=" * 60)
        print("Processing completed successfully!")
        print("=" * 60)
        return processed_data
    else:
        print("\n" + "=" * 60)
        print("Processing failed!")
        print("=" * 60)
        print("\nTroubleshooting tips:")
        print("1. Verify your credentials are correct")
        print("2. Check if the API endpoint is accessible")
        print("3. Ensure you have proper permissions")
        print("4. Try accessing the API directly in Postman with same credentials")

# End of API Code

# Set UTF-8 encoding for Windows console
if sys.platform.startswith('win'):
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
    sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

from sqlalchemy.ext.asyncio import AsyncSession

# Add project root to Python path
import sys
from pathlib import Path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Import your models and base migration class
from src.db.database import AsyncSessionLocal
from src.models.country import Country
from scripts.oracle_dumps.base_migration import BaseMigration, import_entity_data


def load_data_from_excel(file_path: str) -> pd.DataFrame:
    """Load country data from Excel file"""
    try:
        df = pd.read_excel(file_path)
        print(f"[SUCCESS] Excel file loaded successfully: {df.shape[0]} records")
        return df
    except FileNotFoundError:
        print(f"[ERROR] File not found: {file_path}")
        return pd.DataFrame()
    except Exception as e:
        print(f"[ERROR] Error reading Excel file {file_path}: {e}")
        return pd.DataFrame()


# Configuration
class Config:
    
    # Default values - update these with actual employee UUID from your system
    DEFAULT_CREATED_BY = None  # Will be set to None if no valid employee ID provided
    
    # Migration settings
    BATCH_SIZE = 50
    DRY_RUN = False  # Set to False to actually insert data


class CountryMigration(BaseMigration):
    """Country-specific migration class using the base migration framework"""
    
    def get_model_class(self):
        """Return the Country model class"""
        return Country
    
    def get_primary_identifier_field(self) -> str:
        """Return the primary identifier field for countries"""
        return 'iso_code_2'
    
    def get_entity_name(self) -> str:
        """Return the entity name for logging"""
        return 'Country'
    
    def validate_data(self, df: pd.DataFrame) -> List[str]:
        """Validate the input data"""
        issues = []
        
        required_columns = ['name', 'iso_code_2', 'iso_code_3', 'phone_code']
        
        # Check required columns exist
        missing_cols = [col for col in required_columns if col not in df.columns]
        if missing_cols:
            issues.append(f"Missing required columns: {missing_cols}")
            return issues
        
        for index, row in df.iterrows():
            row_num = index + 1
            
            # Required fields validation
            if pd.isna(row['name']) or not str(row['name']).strip():
                issues.append(f"Row {row_num}: Missing or empty country name")
            
            if pd.isna(row['iso_code_2']) or not str(row['iso_code_2']).strip():
                issues.append(f"Row {row_num}: Missing or empty ISO code 2")
            elif len(str(row['iso_code_2']).strip()) != 2:
                issues.append(f"Row {row_num}: ISO code 2 must be exactly 2 characters")
            
            if pd.isna(row['iso_code_3']) or not str(row['iso_code_3']).strip():
                issues.append(f"Row {row_num}: Missing or empty ISO code 3")
            elif len(str(row['iso_code_3']).strip()) != 3:
                issues.append(f"Row {row_num}: ISO code 3 must be exactly 3 characters")
            
            if pd.isna(row['phone_code']):
                issues.append(f"Row {row_num}: Missing phone code")
        
        return issues
    
    def create_entity_from_row(self, row: pd.Series, existing_entity: Country = None) -> Country:
        """Create or update Country model instance from DataFrame row"""
        
        # Clean and prepare data
        name = str(row['name']).strip()
        iso_code_2 = str(row['iso_code_2']).strip().upper()
        iso_code_3 = str(row['iso_code_3']).strip().upper()
        phone_code = str(row['phone_code']).strip()
        
        # Handle optional fields
        currency_code = None if pd.isna(row.get('currency_code')) else str(row['currency_code']).strip()
        currency_symbol = None if pd.isna(row.get('currency_symbol')) else str(row['currency_symbol']).strip()
        
        if existing_entity:
            # Update existing country
            existing_entity.name = name
            existing_entity.iso_code_3 = iso_code_3
            existing_entity.phone_code = phone_code
            existing_entity.currency_code = currency_code
            existing_entity.currency_symbol = currency_symbol
            existing_entity.is_active = self.convert_active_status(row.get('is_active', True))
            existing_entity.updated_at = self.parse_timestamp(row.get('updated_at'))
            # Keep original created_at and created_by for existing records
            return existing_entity
        else:
            # Create new country
            country_data = {
                'id': uuid.uuid4(),
                'name': name,
                'iso_code_2': iso_code_2,
                'iso_code_3': iso_code_3,
                'phone_code': phone_code,
                'currency_code': currency_code,
                'currency_symbol': currency_symbol,
                'is_active': self.convert_active_status(row.get('is_active', True)),
                'created_at': self.parse_timestamp(row.get('created_at')),
                'updated_at': self.parse_timestamp(row.get('updated_at')),
                'created_by': self.parse_created_by(row.get('created_by'))
            }
            
            return Country(**country_data)
    
async def import_country_data(df: pd.DataFrame, db_session: AsyncSession = None) -> Dict[str, Any]:
    """
    Main function to import country data
    
    Args:
        df: DataFrame with country data
        db_session: Optional database session
    
    Returns:
        dict: Import statistics and results
    """
    config = Config()
    return await import_entity_data(df, CountryMigration, config, db_session)


async def main():
    """Main execution function"""
    print("Country Migration Script")
    print("=" * 50)
    
    try:
        # Import country data from Excel
        df = api_main()
        result = await import_country_data(df)
        
        if result["success"]:
            if result.get("dry_run"):
                print(f"\n[SUCCESS] Dry run completed successfully!")
                print("Set Config.DRY_RUN = False to perform actual migration")
            else:
                print(f"\n[SUCCESS] Migration completed successfully!")
        else:
            print(f"\n[FAILURE] Migration failed!")
    
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")


if __name__ == "__main__":
    import asyncio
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
    
