#!/usr/bin/env python3
"""
Database setup script for Inspira HRMS
Creates databases if they don't exist and runs migrations
"""

import sys
import os
import logging
from urllib.parse import urlparse
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'src'))

from src.core.config import get_settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DatabaseSetup:
    def __init__(self):
        self.settings = get_settings()
        
    def parse_db_url(self, db_url: str):
        """Parse database URL and return connection parameters"""
        parsed = urlparse(db_url)
        return {
            'host': parsed.hostname or 'localhost',
            'port': parsed.port or 5432,
            'user': parsed.username,
            'password': parsed.password,
            'database': parsed.path.lstrip('/')
        }
    
    def create_database_if_not_exists(self, db_url: str, db_name: str):
        """Create database if it doesn't exist"""
        db_params = self.parse_db_url(db_url)
        
        # Connect to postgres database to create our database
        conn_params = db_params.copy()
        conn_params['database'] = 'postgres'
        
        try:
            # Connect to PostgreSQL server
            logger.info(f"Connecting to PostgreSQL server at {conn_params['host']}:{conn_params['port']}")
            conn = psycopg2.connect(**conn_params)
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            
            cursor = conn.cursor()
            
            # Check if database exists
            cursor.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s",
                (db_params['database'],)
            )
            
            if cursor.fetchone():
                logger.info(f"Database '{db_params['database']}' already exists")
            else:
                # Create database
                logger.info(f"Creating database '{db_params['database']}'")
                cursor.execute(f'CREATE DATABASE "{db_params["database"]}"')
                logger.info(f"Database '{db_params['database']}' created successfully")
            
            cursor.close()
            conn.close()
            
            # Test connection to the new database
            logger.info(f"Testing connection to {db_name}")
            test_engine = create_engine(db_url)
            with test_engine.connect() as test_conn:
                from sqlalchemy import text
                result = test_conn.execute(text("SELECT 1"))
                if result.fetchone()[0] == 1:
                    logger.info(f"✅ Connection to {db_name} successful")
            
        except psycopg2.Error as e:
            logger.error(f"PostgreSQL error: {e}")
            raise
        except Exception as e:
            logger.error(f"Error creating database '{db_name}': {e}")
            raise
    
    def setup_databases(self):
        """Setup both main and test databases"""
        try:
            logger.info("🚀 Starting database setup...")
            
            # Setup main database
            logger.info("Setting up main database...")
            self.create_database_if_not_exists(
                self.settings.database_url, 
                "InspiraHRDB"
            )
            
            # Setup test database  
            logger.info("Setting up test database...")
            self.create_database_if_not_exists(
                self.settings.test_database_url,
                "InspiraHRDB-Test"
            )
            
            logger.info("✅ Database setup completed successfully!")
            return True
            
        except Exception as e:
            logger.error(f"❌ Database setup failed: {e}")
            return False
    
    def run_migrations(self):
        """Run Alembic migrations"""
        try:
            logger.info("Running database migrations...")
            
            # Import here to avoid circular imports
            import subprocess
            
            # Run alembic upgrade
            result = subprocess.run([
                sys.executable, "-m", "alembic", "upgrade", "head"
            ], cwd=os.path.dirname(os.path.dirname(__file__)), 
            capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info("✅ Migrations completed successfully")
                if result.stdout:
                    logger.info(f"Migration output: {result.stdout}")
                return True
            else:
                logger.error(f"❌ Migration failed: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error running migrations: {e}")
            return False
    
    def seed_data(self):
        """Seed initial RBAC data"""
        try:
            logger.info("Seeding initial data...")
            
            from src.db.database import SessionLocal
            from src.db.seeders import seed_rbac_system
            
            db = SessionLocal()
            try:
                seed_rbac_system(db)
                logger.info("✅ Data seeding completed successfully")
                return True
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"❌ Data seeding failed: {e}")
            return False


def main():
    """Main setup function"""
    print("=" * 60)
    print("🏢 Inspira HRMS Database Setup")
    print("=" * 60)
    
    setup = DatabaseSetup()
    
    # Step 1: Setup databases
    if not setup.setup_databases():
        print("❌ Database setup failed!")
        sys.exit(1)
    
    # Step 2: Run migrations
    if not setup.run_migrations():
        print("❌ Migration failed!")
        sys.exit(1)
    
    # Step 3: Seed data
    if not setup.seed_data():
        print("❌ Data seeding failed!")
        sys.exit(1)
    
    print("=" * 60)
    print("🎉 Database setup completed successfully!")
    print("🔐 Default admin credentials:")
    print("   Email: admin@inspirahrms.com")
    print("   Password: admin123")
    print("   ⚠️  Please change the default password in production!")
    print("=" * 60)


if __name__ == "__main__":
    main()