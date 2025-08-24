#!/usr/bin/env python3
"""
Development Environment Setup Script
Checks and sets up the development environment for the HRMS project
"""

import asyncio
import getpass
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.core.security import get_password_hash


class DevEnvironmentSetup:
    def __init__(self, silent=False, debug=False):
        self.settings = None
        self.db_engine = None
        self.silent = silent
        self.debug = debug

    def print_header(self, title):
        """Print formatted section header"""
        print(f"\n{'=' * 60}")
        print(f"🚀 {title}")
        print("=" * 60)

    def print_step(self, step_num, description):
        """Print formatted step"""
        print(f"\n📋 Step {step_num}: {description}")
        print("-" * 40)

    def check_prerequisites(self):
        """Check if all prerequisites are installed"""
        self.print_step(1, "Checking Prerequisites")

        # Essential prerequisites (must be present)
        essential_prerequisites = [
            ("python3", "Python 3.11+"),
            ("uv", "UV Package Manager"),
        ]

        # Optional prerequisites (good to have but not required)
        optional_prerequisites = [
            ("psql", "PostgreSQL Client"),
            ("pg_dump", "PostgreSQL Dump Tool"),
        ]

        missing_essential = []
        missing_optional = []

        # Check essential prerequisites
        for cmd, name in essential_prerequisites:
            try:
                result = subprocess.run(
                    [cmd, "--version"], capture_output=True, text=True, timeout=10
                )
                if result.returncode == 0:
                    print(f"✅ {name}: Found")
                else:
                    print(f"❌ {name}: Not found")
                    missing_essential.append(name)
            except (subprocess.TimeoutExpired, FileNotFoundError):
                print(f"❌ {name}: Not found")
                missing_essential.append(name)

        # Check optional prerequisites
        for cmd, name in optional_prerequisites:
            try:
                result = subprocess.run(
                    [cmd, "--version"], capture_output=True, text=True, timeout=10
                )
                if result.returncode == 0:
                    print(f"✅ {name}: Found")
                else:
                    print(f"⚠️  {name}: Not found (optional)")
                    missing_optional.append(name)
            except (subprocess.TimeoutExpired, FileNotFoundError):
                print(f"⚠️  {name}: Not found (optional)")
                missing_optional.append(name)

        # Only fail if essential prerequisites are missing
        if missing_essential:
            print(f"\n❌ Missing essential prerequisites: {', '.join(missing_essential)}")
            print("Please install missing tools and try again.")
            return False

        if missing_optional:
            print(f"\n⚠️  Missing optional tools: {', '.join(missing_optional)}")
            print("These tools are recommended but not required for basic setup.")
            print("Some database operations may require manual execution.")

        print("\n✅ All essential prerequisites found!")
        return True


    def check_environment_configuration(self):
        """Check environment configuration from variables or .env file"""
        self.print_step(2, "Checking Environment Configuration")

        # First check if required environment variables are set directly
        required_env_vars = [
            "DATABASE_URL",
            "SECRET_KEY", 
            "SUPERADMIN_EMAIL",
            "SUPERADMIN_PASSWORD",
            "SUPERADMIN_FIRST_NAME",
            "SUPERADMIN_LAST_NAME",
            "ENVIRONMENT"
        ]

        env_vars_available = []
        missing_env_vars = []

        print("🔍 Checking environment variables...")
        if self.debug:
            print("🐛 DEBUG: Checking required environment variables:")
        for var in required_env_vars:
            value = os.environ.get(var)
            if value and value != "change-me":
                print(f"✅ {var}: Available from environment")
                if self.debug:
                    if var in ['SECRET_KEY', 'SUPERADMIN_PASSWORD']:
                        print(f"🐛 DEBUG: {var}={'*' * min(len(value), 8)}... (hidden)")
                    else:
                        print(f"🐛 DEBUG: {var}={value}")
                env_vars_available.append(var)
            else:
                missing_env_vars.append(var)
                if self.debug:
                    print(f"🐛 DEBUG: {var}=<MISSING or 'change-me'>")

        # If all required variables are available from environment, proceed
        if not missing_env_vars:
            print("✅ All required environment variables are set")
            try:
                self.settings = get_settings()
                print("✅ Environment configuration loaded successfully")
                return True
            except Exception as e:
                print(f"❌ Error loading environment configuration: {str(e)}")
                return False

        # Check if .env file exists
        env_path = ".env"
        env_file_exists = os.path.exists(env_path)

        if env_file_exists:
            print("📄 .env file found, checking configuration...")
            
            # Load settings to validate
            try:
                self.settings = get_settings()
                print("✅ Environment variables loaded from .env file")

                if self.debug:
                    print("🐛 DEBUG: Settings object loaded successfully")
                    print(f"🐛 DEBUG: Settings type: {type(self.settings)}")

                # Check critical variables
                critical_vars = {
                    "DATABASE_URL": self.settings.database_url,
                    "SECRET_KEY": self.settings.secret_key,
                    "SUPERADMIN_EMAIL": getattr(self.settings, 'superadmin_email', None),
                    "SUPERADMIN_PASSWORD": getattr(self.settings, 'superadmin_password', None),
                    "SUPERADMIN_FIRST_NAME": getattr(self.settings, 'superadmin_first_name', None),
                    "SUPERADMIN_LAST_NAME": getattr(self.settings, 'superadmin_last_name', None),
                    "ENVIRONMENT": getattr(self.settings, 'environment', None),
                }

                missing_vars = []
                for var_name, var_value in critical_vars.items():
                    if not var_value or var_value == "change-me":
                        missing_vars.append(var_name)
                        print(f"❌ {var_name}: Not configured properly")
                        if self.debug:
                            print(f"🐛 DEBUG: {var_name}={var_value} (invalid)")
                    else:
                        print(f"✅ {var_name}: Configured")
                        if self.debug:
                            if var_name in ['SECRET_KEY', 'SUPERADMIN_PASSWORD']:
                                print(f"🐛 DEBUG: {var_name}={'*' * min(len(str(var_value)), 8)}... (hidden)")
                            else:
                                print(f"🐛 DEBUG: {var_name}={var_value}")

                if missing_vars:
                    print(f"\n❌ Please configure in .env file: {', '.join(missing_vars)}")
                    return False

                return True

            except Exception as e:
                print(f"❌ Error loading .env file: {str(e)}")
                return False

        # Neither environment variables nor .env file are properly configured
        print("\n❌ Configuration not found!")
        print("You have two options to configure the application:")
        print("\n🔧 Option 1 - Set environment variables:")
        for var in required_env_vars:
            print(f"   export {var}=<value>")
        
        print("\n📄 Option 2 - Create .env file:")
        print("   cp config/examples/env.example .env")
        print("   # Edit .env file with your configuration")
        
        print(f"\n💡 Missing environment variables: {', '.join(missing_env_vars)}")
        return False


    def parse_database_url(self, database_url):
        """Parse database URL into components"""
        parsed = urlparse(database_url)
        return {
            "host": parsed.hostname or "localhost",
            "port": str(parsed.port or 5432),
            "username": parsed.username or "",
            "password": parsed.password or "",
            "database": parsed.path.lstrip("/") if parsed.path else "",
        }
    

    def check_database_connection(self):
        """Check if database server is accessible and optionally check target database"""
        self.print_step(3, "Checking Database Connection")

        db_config = self.parse_database_url(self.settings.database_url)

        # First check if psql is available
        try:
            subprocess.run(["psql", "--version"], capture_output=True, timeout=5)
            psql_available = True
        except (subprocess.TimeoutExpired, FileNotFoundError):
            psql_available = False

        if psql_available:
            # Step 1: Test PostgreSQL server connection using default 'postgres' database
            print("🔍 Testing PostgreSQL server connectivity...")
            server_test_cmd = [
                "psql",
                "-h",
                db_config["host"],
                "-p",
                db_config["port"],
                "-U",
                db_config["username"],
                "-d",
                "postgres",  # Connect to default postgres database first
                "-c",
                "SELECT version();",
            ]

            env = os.environ.copy()
            if db_config["password"]:
                env["PGPASSWORD"] = db_config["password"]

            try:
                result = subprocess.run(
                    server_test_cmd, capture_output=True, text=True, env=env, timeout=10
                )

                if result.returncode == 0:
                    print("✅ PostgreSQL server connection successful")
                    print(
                        f"📊 Server info: {result.stdout.split()[1] if result.stdout else 'Unknown'}"
                    )
                    
                    # Step 2: Check if target database exists (don't fail if it doesn't)
                    print(f"🔍 Checking if target database '{db_config['database']}' exists...")
                    target_db_test_cmd = [
                        "psql",
                        "-h",
                        db_config["host"],
                        "-p",
                        db_config["port"],
                        "-U",
                        db_config["username"],
                        "-d",
                        db_config["database"],  # Try to connect to target database
                        "-c",
                        "SELECT 1;",
                    ]
                    
                    target_result = subprocess.run(
                        target_db_test_cmd, capture_output=True, text=True, env=env, timeout=10
                    )
                    
                    if target_result.returncode == 0:
                        print(f"✅ Target database '{db_config['database']}' exists and is accessible")
                    else:
                        print(f"ℹ️  Target database '{db_config['database']}' does not exist (will be created in next step)")
                    
                    return True
                else:
                    print("❌ PostgreSQL server connection failed")
                    print(f"Error: {result.stderr}")
                    return False

            except subprocess.TimeoutExpired:
                print("❌ Database connection timeout")
                return False
            except Exception as e:
                print(f"❌ Database connection error: {str(e)}")
                return False
        else:
            # psql not available, try Python-based connection test
            print("⚠️  psql not available, testing connection via Python...")

            try:
                import socket

                # Test basic socket connection to PostgreSQL port
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(10)
                result = sock.connect_ex((db_config["host"], int(db_config["port"])))
                sock.close()

                if result == 0:
                    print("✅ PostgreSQL server is reachable (basic connectivity test)")

                    # Now try to test actual database credentials
                    return self._test_database_credentials(db_config)
                else:
                    print(
                        f"❌ Cannot reach PostgreSQL server at {db_config['host']}:{db_config['port']}"
                    )
                    return False

            except Exception as e:
                print(f"❌ Database connectivity test failed: {str(e)}")
                print("💡 The setup will continue, but database operations may fail")
                print("   Please ensure your PostgreSQL container is running and accessible")

                # Ask if user wants to continue despite connection issues
                try:
                    continue_setup = (
                        input("🤔 Continue setup despite connection issues? (y/N): ")
                        .strip()
                        .lower()
                    )
                except EOFError:
                    continue_setup = "y"  # Default to yes for non-interactive

                return continue_setup == "y"

    def _test_database_credentials(self, db_config):
        """Test database credentials using Python"""
        try:
            # Try to import psycopg2 first, fall back to asyncpg
            try:
                import psycopg2

                use_psycopg2 = True
            except ImportError:
                try:
                    import asyncpg

                    use_psycopg2 = False
                except ImportError:
                    print("💡 Note: Full database connection will be tested during migrations")
                    return True

            if use_psycopg2:
                try:
                    conn_params = {
                        "host": db_config["host"],
                        "port": int(db_config["port"]),
                        "user": db_config["username"],
                        "password": db_config["password"],
                        "database": "postgres",  # Connect to default database
                    }

                    print("🔐 Testing database credentials...")
                    conn = psycopg2.connect(**conn_params)
                    cursor = conn.cursor()
                    cursor.execute("SELECT version()")
                    version_info = cursor.fetchone()[0]
                    cursor.close()
                    conn.close()

                    print("✅ Database credentials verified successfully")
                    print(f"📊 Server info: {version_info.split()[0]} {version_info.split()[1]}")
                    return True

                except psycopg2.Error as e:
                    print(f"❌ Database credential test failed: {e}")
                    return False
            else:
                # For asyncpg, we'd need to make this async, so just return True for now
                print("💡 Note: Full database connection will be tested during migrations")
                return True

        except Exception as e:
            print(f"❌ Database credential test error: {str(e)}")
            return False

    def create_database_if_not_exists(self):
        """Create the project database if it doesn't exist"""
        self.print_step(4, "Setting Up Project Database")

        db_config = self.parse_database_url(self.settings.database_url)
        database_name = db_config["database"]

        # First check if psql is available
        try:
            subprocess.run(["psql", "--version"], capture_output=True, timeout=5)
            psql_available = True
        except (subprocess.TimeoutExpired, FileNotFoundError):
            psql_available = False

        if not psql_available:
            # Try using Python database connection instead
            print("⚠️  psql not available, attempting database operations via Python...")
            return self._create_database_via_python(db_config, database_name)

        # Check if database exists
        check_cmd = [
            "psql",
            "-h",
            db_config["host"],
            "-p",
            db_config["port"],
            "-U",
            db_config["username"],
            "-d",
            "postgres",
            "-tAc",
            f"SELECT 1 FROM pg_database WHERE datname='{database_name}'",
        ]

        env = os.environ.copy()
        if db_config["password"]:
            env["PGPASSWORD"] = db_config["password"]

        try:
            result = subprocess.run(check_cmd, capture_output=True, text=True, env=env)

            if result.stdout.strip() == "1":
                print(f"✅ Database '{database_name}' already exists")

                # For development, ask if user wants to recreate the database (skip if running non-interactively)
                if self.settings.environment == "development" and not self.silent:
                    try:
                        recreate = (
                            input("🔄 Recreate database for clean setup? (y/N): ").strip().lower()
                        )
                    except EOFError:
                        recreate = "n"  # Default to no if running non-interactively
                    if recreate == "y":
                        print(f"🗑️  Dropping and recreating database '{database_name}'...")

                        # Force close connections first
                        close_connections_cmd = [
                            "psql",
                            "-h",
                            db_config["host"],
                            "-p",
                            db_config["port"],
                            "-U",
                            db_config["username"],
                            "-d",
                            "postgres",
                            "-c",
                            f"""
                                SELECT pg_terminate_backend(pg_stat_activity.pid)
                                FROM pg_stat_activity
                                WHERE pg_stat_activity.datname = '{database_name}'
                                  AND pid <> pg_backend_pid();
                            """,
                        ]

                        # Drop database separately
                        drop_cmd = [
                            "psql",
                            "-h",
                            db_config["host"],
                            "-p",
                            db_config["port"],
                            "-U",
                            db_config["username"],
                            "-d",
                            "postgres",
                            "-c",
                            f'DROP DATABASE IF EXISTS "{database_name}";',
                        ]

                        # Close connections
                        subprocess.run(
                            close_connections_cmd, capture_output=True, text=True, env=env
                        )

                        # Drop database
                        result = subprocess.run(drop_cmd, capture_output=True, text=True, env=env)
                        if result.returncode != 0:
                            print(f"⚠️  Warning: Could not drop database: {result.stderr}")

                        # Create database
                        create_cmd = [
                            "psql",
                            "-h",
                            db_config["host"],
                            "-p",
                            db_config["port"],
                            "-U",
                            db_config["username"],
                            "-d",
                            "postgres",
                            "-c",
                            f'CREATE DATABASE "{database_name}";',
                        ]

                        result = subprocess.run(create_cmd, capture_output=True, text=True, env=env)

                        if result.returncode == 0:
                            print(f"✅ Database '{database_name}' recreated successfully")
                        else:
                            print(f"❌ Failed to recreate database: {result.stderr}")
                            return False

                return True
            else:
                print(f"📝 Creating database '{database_name}'...")

                create_cmd = [
                    "psql",
                    "-h",
                    db_config["host"],
                    "-p",
                    db_config["port"],
                    "-U",
                    db_config["username"],
                    "-d",
                    "postgres",
                    "-c",
                    f'CREATE DATABASE "{database_name}";',
                ]

                result = subprocess.run(create_cmd, capture_output=True, text=True, env=env)

                if result.returncode == 0:
                    print(f"✅ Database '{database_name}' created successfully")
                    return True
                else:
                    print(f"❌ Failed to create database: {result.stderr}")
                    return False

        except Exception as e:
            print(f"❌ Database setup error: {str(e)}")
            return False

    def _create_database_via_python(self, db_config, database_name):
        """Create database using Python database connection"""
        try:
            # Try to import psycopg2 first, fall back to asyncpg
            try:
                import psycopg2
                from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

                use_psycopg2 = True
            except ImportError:
                try:
                    import asyncpg

                    use_psycopg2 = False
                except ImportError:
                    print("❌ Neither psycopg2 nor asyncpg available for database operations")
                    print("💡 Database creation will be handled by the application or migrations")
                    print(f"🎯 Target database: {database_name}")
                    return True

            if use_psycopg2:
                return self._create_database_psycopg2(db_config, database_name)
            else:
                # For asyncpg, we need to run it in an async context
                import asyncio

                return asyncio.run(self._create_database_asyncpg(db_config, database_name))

        except Exception as e:
            print(f"❌ Database setup error: {str(e)}")
            print("💡 Database creation will be handled by the application or migrations")
            return True

    def _create_database_psycopg2(self, db_config, database_name):
        """Create database using psycopg2"""
        import psycopg2
        from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

        try:
            # Connect to the default 'postgres' database first
            conn_params = {
                "host": db_config["host"],
                "port": int(db_config["port"]),
                "user": db_config["username"],
                "password": db_config["password"],
                "database": "postgres",
            }

            print(
                f"🔌 Connecting to PostgreSQL server at {db_config['host']}:{db_config['port']}..."
            )
            conn = psycopg2.connect(**conn_params)
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            cursor = conn.cursor()

            # Check if database exists
            cursor.execute(f"SELECT 1 FROM pg_database WHERE datname = '{database_name}'")
            db_exists = cursor.fetchone()

            if db_exists:
                print(f"✅ Database '{database_name}' already exists")

                # For development, ask if user wants to recreate the database
                if self.settings.environment == "development":
                    try:
                        recreate = (
                            input("🔄 Recreate database for clean setup? (y/N): ").strip().lower()
                        )
                    except EOFError:
                        recreate = "n"  # Default to no if running non-interactively

                    if recreate == "y":
                        print(f"🗑️  Dropping and recreating database '{database_name}'...")

                        # Terminate active connections
                        cursor.execute(
                            f"""
                            SELECT pg_terminate_backend(pg_stat_activity.pid)
                            FROM pg_stat_activity
                            WHERE pg_stat_activity.datname = '{database_name}'
                              AND pid <> pg_backend_pid()
                        """
                        )

                        # Drop and create database
                        cursor.execute(f'DROP DATABASE IF EXISTS "{database_name}"')
                        cursor.execute(f'CREATE DATABASE "{database_name}"')
                        print(f"✅ Database '{database_name}' recreated successfully")
            else:
                print(f"📝 Creating database '{database_name}'...")
                cursor.execute(f'CREATE DATABASE "{database_name}"')
                print(f"✅ Database '{database_name}' created successfully")

            cursor.close()
            conn.close()
            return True

        except psycopg2.Error as e:
            print(f"❌ Database operation failed: {e}")
            print("💡 Please ensure your database credentials are correct")
            return False
        except Exception as e:
            print(f"❌ Unexpected error: {str(e)}")
            return False

    async def _create_database_asyncpg(self, db_config, database_name):
        """Create database using asyncpg"""
        import asyncpg

        try:
            # Connect to the default 'postgres' database first
            conn_params = {
                "host": db_config["host"],
                "port": int(db_config["port"]),
                "user": db_config["username"],
                "password": db_config["password"],
                "database": "postgres",
            }

            print(
                f"🔌 Connecting to PostgreSQL server at {db_config['host']}:{db_config['port']}..."
            )
            conn = await asyncpg.connect(**conn_params)

            # Check if database exists
            result = await conn.fetchval(
                f"SELECT 1 FROM pg_database WHERE datname = '{database_name}'"
            )

            if result:
                print(f"✅ Database '{database_name}' already exists")

                # For development, ask if user wants to recreate the database
                if self.settings.environment == "development":
                    try:
                        recreate = (
                            input("🔄 Recreate database for clean setup? (y/N): ").strip().lower()
                        )
                    except EOFError:
                        recreate = "n"  # Default to no if running non-interactively

                    if recreate == "y":
                        print(f"🗑️  Dropping and recreating database '{database_name}'...")

                        # Terminate active connections
                        await conn.execute(
                            f"""
                            SELECT pg_terminate_backend(pg_stat_activity.pid)
                            FROM pg_stat_activity
                            WHERE pg_stat_activity.datname = '{database_name}'
                              AND pid <> pg_backend_pid()
                        """
                        )

                        # Drop and create database
                        await conn.execute(f'DROP DATABASE IF EXISTS "{database_name}"')
                        await conn.execute(f'CREATE DATABASE "{database_name}"')
                        print(f"✅ Database '{database_name}' recreated successfully")
            else:
                print(f"📝 Creating database '{database_name}'...")
                await conn.execute(f'CREATE DATABASE "{database_name}"')
                print(f"✅ Database '{database_name}' created successfully")

            await conn.close()
            return True

        except asyncpg.PostgresError as e:
            print(f"❌ Database operation failed: {e}")
            print("💡 Please ensure your database credentials are correct")
            return False
        except Exception as e:
            print(f"❌ Unexpected error: {str(e)}")
            return False

    def install_dependencies(self):
        """Install Python dependencies using uv"""
        self.print_step(5, "Installing Dependencies")

        try:
            print("📦 Installing Python dependencies...")
            result = subprocess.run(["uv", "sync"], capture_output=True, text=True, timeout=300)

            if result.returncode == 0:
                print("✅ Dependencies installed successfully")
                return True
            else:
                print(f"❌ Failed to install dependencies: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            print("❌ Dependency installation timeout")
            return False
        except Exception as e:
            print(f"❌ Dependency installation error: {str(e)}")
            return False

    def run_database_migrations(self):
        """Run Alembic database migrations"""
        self.print_step(6, "Running Database Migrations")

        try:
            print("🔄 Running database migrations...")

            result = subprocess.run(
                ["uv", "run", "alembic", "-c", "alembic.ini", "upgrade", "head"],
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode == 0:
                print("✅ Database migrations completed successfully")
                # Show migration output for debugging
                if result.stdout:
                    output_lines = result.stdout.split("\n")
                    migration_lines = [
                        line
                        for line in output_lines
                        if line.strip() and ("Running upgrade" in line or "INFO" in line)
                    ]
                    if migration_lines:
                        print("📊 Migration details:")
                        for line in migration_lines[-5:]:  # Show last 5 migration lines
                            print(f"   {line}")

                # Verify that critical tables were created
                return self._verify_migration_success()
            else:
                print(f"❌ Database migrations failed")
                if result.stderr:
                    print("Error details:")
                    for line in result.stderr.split("\n")[:10]:  # Show first 10 error lines
                        if line.strip():
                            print(f"   {line}")
                if result.stdout:
                    print("Output:")
                    for line in result.stdout.split("\n")[:10]:  # Show first 10 output lines
                        if line.strip():
                            print(f"   {line}")
                return False

        except subprocess.TimeoutExpired:
            print("❌ Migration timeout")
            return False
        except Exception as e:
            print(f"❌ Migration error: {str(e)}")
            return False

    def _verify_migration_success(self):
        """Verify that migrations created essential tables"""
        print("🔍 Verifying migration created essential tables...")
        try:
            # Use psycopg2 for synchronous verification to avoid asyncio conflicts
            try:
                import psycopg2

                return self._verify_tables_sync()
            except ImportError:
                print("⚠️  Could not verify tables (psycopg2 not available)")
                print("💡 Migration verification skipped, continuing with setup")
                return True
        except Exception as e:
            print(f"⚠️  Could not verify migration success: {str(e)}")
            return True  # Continue anyway, but warn

    def _verify_tables_sync(self):
        """Verify tables exist using synchronous psycopg2"""
        import psycopg2

        try:
            db_config = self.parse_database_url(self.settings.database_url)
            conn_params = {
                "host": db_config["host"],
                "port": int(db_config["port"]),
                "user": db_config["username"],
                "password": db_config["password"],
                "database": db_config["database"],
            }

            conn = psycopg2.connect(**conn_params)
            cursor = conn.cursor()

            essential_tables = ["roles", "permissions", "employees", "shifts"]
            existing_tables = []
            missing_tables = []

            for table_name in essential_tables:
                cursor.execute(
                    """
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables
                        WHERE table_schema = 'public'
                        AND table_name = %s
                    )
                """,
                    (table_name,),
                )

                if cursor.fetchone()[0]:
                    existing_tables.append(table_name)
                else:
                    missing_tables.append(table_name)

            cursor.close()
            conn.close()

            if existing_tables:
                print(f"✅ Created tables: {', '.join(existing_tables)}")

            if missing_tables:
                print(f"⚠️  Missing tables: {', '.join(missing_tables)}")
                print("💡 Some features may not work until all migrations are applied")

            return True

        except Exception as e:
            print(f"⚠️  Table verification failed: {str(e)}")
            return True  # Continue anyway

    async def create_default_roles(self):
        """Create default system roles"""
        self.print_step(7, "Creating Default System Roles")

        try:
            # Get database engine
            async_db_url = self.settings.database_url.replace(
                "postgresql://", "postgresql+asyncpg://"
            )
            self.db_engine = create_async_engine(async_db_url)
            AsyncSessionLocal = sessionmaker(
                self.db_engine, class_=AsyncSession, expire_on_commit=False
            )

            async with AsyncSessionLocal() as session:
                # Check if roles table exists first
                table_exists_query = text(
                    """
                    SELECT EXISTS (
                        SELECT FROM information_schema.tables
                        WHERE table_schema = 'public'
                        AND table_name = 'roles'
                    )
                """
                )
                result = await session.execute(table_exists_query)
                table_exists = result.scalar()

                if not table_exists:
                    print(
                        "⚠️  Roles table doesn't exist yet. Database migrations may not have completed successfully."
                    )
                    print("💡 Please ensure migrations ran successfully in the previous step.")
                    print("📝 You can run migrations manually with: uv run alembic upgrade head")
                    return False

                # Check if roles already exist
                check_query = text("SELECT COUNT(*) FROM roles")
                result = await session.execute(check_query)
                role_count = result.scalar()

                if role_count > 0:
                    print(f"✅ {role_count} roles already exist, skipping role creation")
                    return True

                print("📝 Creating default system roles...")

                # Define default roles
                import uuid

                current_time = datetime.utcnow()

                default_roles = [
                    {
                        "id": uuid.uuid4(),
                        "name": "super_admin",
                        "display_name": "Super Administrator",
                        "description": "Full system access with all permissions",
                        "role_type": "SUPER_ADMIN",
                        "is_active": True,
                        "is_system_role": True,
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "admin",
                        "display_name": "Administrator",
                        "description": "System administrator with elevated permissions",
                        "role_type": "ADMIN",
                        "is_active": True,
                        "is_system_role": True,
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "hr_manager",
                        "display_name": "HR Manager",
                        "description": "Human Resources manager with HR permissions",
                        "role_type": "HR_MANAGER",
                        "is_active": True,
                        "is_system_role": True,
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "hr",
                        "display_name": "HR User",
                        "description": "Human Resources user with basic HR permissions",
                        "role_type": "HR",
                        "is_active": True,
                        "is_system_role": True,
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "manager",
                        "display_name": "Manager",
                        "description": "Team or department manager",
                        "role_type": "MANAGER",
                        "is_active": True,
                        "is_system_role": True,
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "employee",
                        "display_name": "Employee",
                        "description": "Standard employee with self-service permissions",
                        "role_type": "EMPLOYEE",
                        "is_active": True,
                        "is_system_role": True,
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                ]

                # Insert roles
                for role_data in default_roles:
                    insert_query = text(
                        """
                        INSERT INTO roles (
                            id, name, display_name, description, role_type,
                            is_active, is_system_role, created_at, updated_at
                        ) VALUES (
                            :id, :name, :display_name, :description, :role_type,
                            :is_active, :is_system_role, :created_at, :updated_at
                        )
                    """
                    )
                    await session.execute(insert_query, role_data)

                await session.commit()
                print(f"✅ Created {len(default_roles)} default system roles")

                # List created roles
                for role in default_roles:
                    print(f"   - {role['display_name']} ({role['role_type']})")

                return True

        except Exception as e:
            print(f"❌ Error creating default roles: {str(e)}")
            return False
        finally:
            if self.db_engine:
                await self.db_engine.dispose()

    async def seed_permissions(self):
        """Seed system permissions"""
        self.print_step(9, "Seeding System Permissions")

        try:
            # Get database engine
            async_db_url = self.settings.database_url.replace(
                "postgresql://", "postgresql+asyncpg://"
            )
            self.db_engine = create_async_engine(async_db_url)
            AsyncSessionLocal = sessionmaker(
                self.db_engine, class_=AsyncSession, expire_on_commit=False
            )

            async with AsyncSessionLocal() as session:
                # Check if permissions already exist
                check_query = text("SELECT COUNT(*) FROM permissions")
                result = await session.execute(check_query)
                permission_count = result.scalar()

                if permission_count > 0:
                    print(
                        f"✅ {permission_count} permissions already exist, skipping permission seeding"
                    )
                    return True

                print("📝 Creating system permissions...")

                # Import required enums for permissions
                from src.core.enums import ModuleEnum, PermissionLevelEnum, PermissionScopeEnum

                # Define comprehensive permissions - ensure enum values match database schema
                permissions_data = [
                    # Employee Management Permissions
                    {
                        "name": "employee_read_self",
                        "display_name": "Read Own Profile",
                        "description": "View own employee profile",
                        "module": "EMPLOYEE",
                        "action": "READ",
                        "scope": "SELF",
                    },
                    {
                        "name": "employee_write_self",
                        "display_name": "Update Own Profile",
                        "description": "Update own employee profile",
                        "module": "EMPLOYEE",
                        "action": "READ_WRITE",
                        "scope": "SELF",
                    },
                    {
                        "name": "employee_read_team",
                        "display_name": "Read Team Employees",
                        "description": "View team member profiles",
                        "module": "EMPLOYEE",
                        "action": "READ",
                        "scope": "TEAM",
                    },
                    {
                        "name": "employee_read_department",
                        "display_name": "Read Department Employees",
                        "description": "View department employee profiles",
                        "module": "EMPLOYEE",
                        "action": "READ",
                        "scope": "DEPARTMENT",
                    },
                    {
                        "name": "employee_read_organization",
                        "display_name": "Read All Employees",
                        "description": "View all employee records",
                        "module": "EMPLOYEE",
                        "action": "READ",
                        "scope": "ORGANIZATION",
                    },
                    {
                        "name": "employee_write_organization",
                        "display_name": "Manage All Employees",
                        "description": "Create, update employee records",
                        "module": "EMPLOYEE",
                        "action": "READ_WRITE",
                        "scope": "ORGANIZATION",
                    },
                    {
                        "name": "employee_delete_organization",
                        "display_name": "Delete Employees",
                        "description": "Delete employee records",
                        "module": "EMPLOYEE",
                        "action": "DELETE",
                        "scope": "ORGANIZATION",
                    },
                    # Leave Management Permissions
                    {
                        "name": "leaves_read_self",
                        "display_name": "View Own Leaves",
                        "description": "View own leave requests",
                        "module": "LEAVES",
                        "action": "READ",
                        "scope": "SELF",
                    },
                    {
                        "name": "leaves_write_self",
                        "display_name": "Manage Own Leaves",
                        "description": "Create and manage own leave requests",
                        "module": "LEAVES",
                        "action": "READ_WRITE",
                        "scope": "SELF",
                    },
                    {
                        "name": "leaves_read_team",
                        "display_name": "View Team Leaves",
                        "description": "View team member leave requests",
                        "module": "LEAVES",
                        "action": "READ",
                        "scope": "TEAM",
                    },
                    {
                        "name": "leaves_approve_team",
                        "display_name": "Approve Team Leaves",
                        "description": "Approve team member leave requests",
                        "module": "LEAVES",
                        "action": "APPROVE",
                        "scope": "TEAM",
                    },
                    {
                        "name": "leaves_read_department",
                        "display_name": "View Department Leaves",
                        "description": "View department leave requests",
                        "module": "LEAVES",
                        "action": "READ",
                        "scope": "DEPARTMENT",
                    },
                    {
                        "name": "leaves_approve_department",
                        "display_name": "Approve Department Leaves",
                        "description": "Approve department leave requests",
                        "module": "LEAVES",
                        "action": "APPROVE",
                        "scope": "DEPARTMENT",
                    },
                    {
                        "name": "leaves_read_organization",
                        "display_name": "View All Leaves",
                        "description": "View all leave requests",
                        "module": "LEAVES",
                        "action": "READ",
                        "scope": "ORGANIZATION",
                    },
                    {
                        "name": "leaves_approve_organization",
                        "display_name": "Approve All Leaves",
                        "description": "Approve any leave request",
                        "module": "LEAVES",
                        "action": "APPROVE",
                        "scope": "ORGANIZATION",
                    },
                    # Punch/Attendance Permissions
                    {
                        "name": "punch_read_self",
                        "display_name": "View Own Attendance",
                        "description": "View own punch records",
                        "module": "PUNCH",
                        "action": "READ",
                        "scope": "SELF",
                    },
                    {
                        "name": "punch_write_self",
                        "display_name": "Manage Own Attendance",
                        "description": "Punch in/out for self",
                        "module": "PUNCH",
                        "action": "READ_WRITE",
                        "scope": "SELF",
                    },
                    {
                        "name": "punch_read_team",
                        "display_name": "View Team Attendance",
                        "description": "View team attendance records",
                        "module": "PUNCH",
                        "action": "READ",
                        "scope": "TEAM",
                    },
                    {
                        "name": "punch_read_department",
                        "display_name": "View Department Attendance",
                        "description": "View department attendance records",
                        "module": "PUNCH",
                        "action": "READ",
                        "scope": "DEPARTMENT",
                    },
                    {
                        "name": "punch_read_organization",
                        "display_name": "View All Attendance",
                        "description": "View all attendance records",
                        "module": "PUNCH",
                        "action": "READ",
                        "scope": "ORGANIZATION",
                    },
                    # Shift Management Permissions
                    {
                        "name": "shift_read_self",
                        "display_name": "View Own Shifts",
                        "description": "View own shift assignments",
                        "module": "SHIFT",
                        "action": "READ",
                        "scope": "SELF",
                    },
                    {
                        "name": "shift_read_team",
                        "display_name": "View Team Shifts",
                        "description": "View team shift assignments",
                        "module": "SHIFT",
                        "action": "READ",
                        "scope": "TEAM",
                    },
                    {
                        "name": "shift_write_team",
                        "display_name": "Manage Team Shifts",
                        "description": "Assign shifts to team members",
                        "module": "SHIFT",
                        "action": "READ_WRITE",
                        "scope": "TEAM",
                    },
                    {
                        "name": "shift_read_department",
                        "display_name": "View Department Shifts",
                        "description": "View department shift assignments",
                        "module": "SHIFT",
                        "action": "READ",
                        "scope": "DEPARTMENT",
                    },
                    {
                        "name": "shift_write_department",
                        "display_name": "Manage Department Shifts",
                        "description": "Assign shifts in department",
                        "module": "SHIFT",
                        "action": "READ_WRITE",
                        "scope": "DEPARTMENT",
                    },
                    {
                        "name": "shift_read_organization",
                        "display_name": "View All Shifts",
                        "description": "View all shift assignments",
                        "module": "SHIFT",
                        "action": "READ",
                        "scope": "ORGANIZATION",
                    },
                    {
                        "name": "shift_write_organization",
                        "display_name": "Manage All Shifts",
                        "description": "Assign any shifts",
                        "module": "SHIFT",
                        "action": "READ_WRITE",
                        "scope": "ORGANIZATION",
                    },
                    # Reports Permissions
                    {
                        "name": "reports_read_team",
                        "display_name": "View Team Reports",
                        "description": "View team reports",
                        "module": "REPORTS",
                        "action": "READ",
                        "scope": "TEAM",
                    },
                    {
                        "name": "reports_read_department",
                        "display_name": "View Department Reports",
                        "description": "View department reports",
                        "module": "REPORTS",
                        "action": "READ",
                        "scope": "DEPARTMENT",
                    },
                    {
                        "name": "reports_read_organization",
                        "display_name": "View All Reports",
                        "description": "View all system reports",
                        "module": "REPORTS",
                        "action": "READ",
                        "scope": "ORGANIZATION",
                    },
                    # System Administration
                    {
                        "name": "settings_read_organization",
                        "display_name": "View System Settings",
                        "description": "View system configuration",
                        "module": "SETTINGS",
                        "action": "READ",
                        "scope": "ORGANIZATION",
                    },
                    {
                        "name": "settings_admin_organization",
                        "display_name": "System Administration",
                        "description": "Full system administration access",
                        "module": "SETTINGS",
                        "action": "ADMIN",
                        "scope": "ORGANIZATION",
                    },
                ]

                # Insert permissions
                import uuid

                current_time = datetime.utcnow()
                created_count = 0

                for perm_data in permissions_data:
                    # Check if permission already exists
                    check_perm_query = text("SELECT id FROM permissions WHERE name = :name")
                    result = await session.execute(check_perm_query, {"name": perm_data["name"]})
                    if result.fetchone():
                        continue

                    insert_query = text(
                        """
                        INSERT INTO permissions (
                            id, name, display_name, description, module, action, scope,
                            resource_type, resource_id, is_system_permission, is_active, created_at, updated_at
                        ) VALUES (
                            :id, :name, :display_name, :description, :module, :action, :scope,
                            NULL, NULL, :is_system_permission, :is_active, :created_at, :updated_at
                        )
                    """
                    )

                    await session.execute(
                        insert_query,
                        {
                            "id": uuid.uuid4(),
                            "name": perm_data["name"],
                            "display_name": perm_data["display_name"],
                            "description": perm_data["description"],
                            "module": perm_data["module"],
                            "action": perm_data["action"],
                            "scope": perm_data["scope"],
                            "is_system_permission": True,
                            "is_active": True,
                            "created_at": current_time,
                            "updated_at": current_time,
                        },
                    )
                    created_count += 1

                await session.commit()
                print(f"✅ Created {created_count} system permissions")

                # Now assign permissions to roles
                print("🔗 Assigning permissions to roles...")

                # Define role-permission mappings
                role_permissions = {
                    "super_admin": ["*"],  # All permissions
                    "admin": [
                        "employee_read_organization",
                        "employee_write_organization",
                        "leaves_read_organization",
                        "leaves_approve_organization",
                        "punch_read_organization",
                        "shift_read_organization",
                        "shift_write_organization",
                        "reports_read_organization",
                        "settings_read_organization",
                    ],
                    "hr_manager": [
                        "employee_read_organization",
                        "employee_write_organization",
                        "leaves_read_organization",
                        "leaves_approve_organization",
                        "punch_read_organization",
                        "shift_read_organization",
                        "shift_write_organization",
                        "reports_read_organization",
                    ],
                    "hr": [
                        "employee_read_organization",
                        "leaves_read_organization",
                        "punch_read_organization",
                        "shift_read_organization",
                        "reports_read_department",
                    ],
                    "manager": [
                        "employee_read_department",
                        "leaves_read_department",
                        "leaves_approve_department",
                        "punch_read_department",
                        "shift_read_department",
                        "shift_write_department",
                        "reports_read_department",
                    ],
                    "employee": [
                        "employee_read_self",
                        "employee_write_self",
                        "leaves_read_self",
                        "leaves_write_self",
                        "punch_read_self",
                        "punch_write_self",
                        "shift_read_self",
                    ],
                }

                assignments_count = 0
                for role_name, permission_names in role_permissions.items():
                    # Get role
                    role_query = text("SELECT id FROM roles WHERE name = :name")
                    role_result = await session.execute(role_query, {"name": role_name})
                    role_row = role_result.fetchone()
                    if not role_row:
                        continue
                    role_id = role_row[0]

                    if permission_names == ["*"]:
                        # Assign all permissions to super_admin
                        all_perms_query = text("SELECT id FROM permissions")
                        all_perms_result = await session.execute(all_perms_query)
                        permission_ids = [row[0] for row in all_perms_result.fetchall()]
                    else:
                        # Get specific permissions
                        permission_ids = []
                        for perm_name in permission_names:
                            perm_query = text("SELECT id FROM permissions WHERE name = :name")
                            perm_result = await session.execute(perm_query, {"name": perm_name})
                            perm_row = perm_result.fetchone()
                            if perm_row:
                                permission_ids.append(perm_row[0])

                    # Assign permissions to role
                    for permission_id in permission_ids:
                        # Check if assignment already exists
                        check_assignment = text(
                            """
                            SELECT id FROM role_permissions
                            WHERE role_id = :role_id AND permission_id = :permission_id
                        """
                        )
                        result = await session.execute(
                            check_assignment, {"role_id": role_id, "permission_id": permission_id}
                        )
                        if result.fetchone():
                            continue

                        # Create assignment
                        assignment_query = text(
                            """
                            INSERT INTO role_permissions (
                                id, role_id, permission_id, is_granted, is_inherited, is_active,
                                created_at, updated_at, created_by
                            ) VALUES (
                                :id, :role_id, :permission_id, :is_granted, :is_inherited, :is_active,
                                :created_at, :updated_at, NULL
                            )
                        """
                        )

                        await session.execute(
                            assignment_query,
                            {
                                "id": uuid.uuid4(),
                                "role_id": role_id,
                                "permission_id": permission_id,
                                "is_granted": True,
                                "is_inherited": False,
                                "is_active": True,
                                "created_at": current_time,
                                "updated_at": current_time,
                            },
                        )
                        assignments_count += 1

                await session.commit()
                print(f"✅ Created {assignments_count} role-permission assignments")
                print(f"🎯 Permissions seeding completed successfully!")

                return True

        except Exception as e:
            print(f"❌ Error seeding permissions: {str(e)}")
            return False
        finally:
            if self.db_engine:
                await self.db_engine.dispose()

    async def create_standard_shifts(self):
        """Create standard shift definitions"""
        self.print_step(10, "Creating Standard Shifts")

        try:
            # Get database engine
            async_db_url = self.settings.database_url.replace(
                "postgresql://", "postgresql+asyncpg://"
            )
            self.db_engine = create_async_engine(async_db_url)
            AsyncSessionLocal = sessionmaker(
                self.db_engine, class_=AsyncSession, expire_on_commit=False
            )

            async with AsyncSessionLocal() as session:
                # Check if shifts already exist
                check_query = text("SELECT COUNT(*) FROM shifts")
                result = await session.execute(check_query)
                shift_count = result.scalar()

                if shift_count > 0:
                    print(f"✅ {shift_count} shifts already exist, skipping shift creation")
                    return True

                print("📝 Creating standard shift definitions...")

                # Define standard shifts
                import uuid
                from datetime import datetime, time

                current_time = datetime.utcnow()

                shifts_data = [
                    {
                        "id": uuid.uuid4(),
                        "name": "Morning",
                        "code": "Morning",
                        "description": "Morning shift (6:00 AM - 3:00 PM)",
                        "start_time": time(6, 0),
                        "end_time": time(15, 0),
                        "duration_hours": 9.0,
                        "is_overnight": False,
                        "is_active": True,
                        "is_default": False,
                        "shift_type": "REGULAR",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "General",
                        "code": "General",
                        "description": "General shift (9:00 AM - 6:00 PM)",
                        "start_time": time(9, 0),
                        "end_time": time(18, 0),
                        "duration_hours": 9.0,
                        "is_overnight": False,
                        "is_active": True,
                        "is_default": True,
                        "shift_type": "REGULAR",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "Noon",
                        "code": "Noon",
                        "description": "Noon shift (12:00 PM - 9:00 PM)",
                        "start_time": time(12, 0),
                        "end_time": time(21, 0),
                        "duration_hours": 9.0,
                        "is_overnight": False,
                        "is_active": True,
                        "is_default": False,
                        "shift_type": "REGULAR",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "Afternoon",
                        "code": "Afternoon",
                        "description": "Afternoon shift (2:00 PM - 11:00 PM)",
                        "start_time": time(14, 0),
                        "end_time": time(23, 0),
                        "duration_hours": 9.0,
                        "is_overnight": False,
                        "is_active": True,
                        "is_default": False,
                        "shift_type": "REGULAR",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "Evening",
                        "code": "Evening",
                        "description": "Evening shift (6:00 PM - 3:00 AM +1 day)",
                        "start_time": time(18, 0),
                        "end_time": time(3, 0),
                        "duration_hours": 9.0,
                        "is_overnight": True,
                        "is_active": True,
                        "is_default": False,
                        "shift_type": "NIGHT",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "Night",
                        "code": "Night",
                        "description": "Night shift (9:00 PM - 6:00 AM +1 day)",
                        "start_time": time(21, 0),
                        "end_time": time(6, 0),
                        "duration_hours": 9.0,
                        "is_overnight": True,
                        "is_active": True,
                        "is_default": False,
                        "shift_type": "NIGHT",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "Work Off",
                        "code": "WO",
                        "description": "Work Off / Day Off",
                        "start_time": time(0, 0),
                        "end_time": time(0, 0),
                        "duration_hours": 0.0,
                        "is_overnight": False,
                        "is_active": True,
                        "is_default": False,
                        "shift_type": "OFF",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "Holiday",
                        "code": "Holiday",
                        "description": "Public Holiday",
                        "start_time": time(0, 0),
                        "end_time": time(0, 0),
                        "duration_hours": 0.0,
                        "is_overnight": False,
                        "is_active": True,
                        "is_default": False,
                        "shift_type": "OFF",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                    {
                        "id": uuid.uuid4(),
                        "name": "Compensatory Off",
                        "code": "Comp OFF",
                        "description": "Compensatory Off Day",
                        "start_time": time(0, 0),
                        "end_time": time(0, 0),
                        "duration_hours": 0.0,
                        "is_overnight": False,
                        "is_active": True,
                        "is_default": False,
                        "shift_type": "OFF",
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                ]

                # Insert shifts
                for shift_data in shifts_data:
                    insert_query = text(
                        """
                        INSERT INTO shifts (
                            id, name, code, description, start_time, end_time,
                            duration_hours, is_overnight, is_active, is_default, shift_type,
                            created_at, updated_at
                        ) VALUES (
                            :id, :name, :code, :description, :start_time, :end_time,
                            :duration_hours, :is_overnight, :is_active, :is_default, :shift_type,
                            :created_at, :updated_at
                        )
                    """
                    )
                    await session.execute(insert_query, shift_data)

                await session.commit()
                print(f"✅ Created {len(shifts_data)} standard shifts")

                # List created shifts
                for shift in shifts_data:
                    if shift["shift_type"] == "OFF":
                        print(f"   - {shift['name']} ({shift['code']}) - {shift['shift_type']}")
                    else:
                        print(
                            f"   - {shift['name']} ({shift['code']}) - {shift['start_time']} to {shift['end_time']}"
                        )

                return True

        except Exception as e:
            print(f"❌ Error creating shifts: {str(e)}")
            return False
        finally:
            if self.db_engine:
                await self.db_engine.dispose()

    async def populate_approval_workflows(self):
        """Populate approval workflows for the system"""
        self.print_step(11, "Populating Approval Workflows")

        try:
            print("📋 Running approval workflow population script...")

            # Check if the workflow script exists
            workflow_script = "scripts/utilities/data_generation/populate_approval_workflows.py"
            if not os.path.exists(workflow_script):
                print("⚠️  Workflow population script not found, skipping workflow setup")
                return True

            # Get the correct Python executable
            python_cmd = ".venv/bin/python"

            # Check if virtual environment exists
            if not os.path.exists(python_cmd):
                python_cmd = "python3"
                print(f"⚠️  Virtual environment not found, using system Python")

            # Build command
            cmd = [python_cmd, workflow_script]

            # Run with environment that includes PYTHONPATH
            env = os.environ.copy()
            project_root = os.path.dirname(os.path.dirname(__file__))
            env["PYTHONPATH"] = project_root

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,  # 2 minute timeout
                env=env,
                cwd=project_root,
            )

            if result.stdout:
                # Show summary output
                output_lines = result.stdout.split("\n")
                for line in output_lines:
                    if line.strip() and any(
                        keyword in line for keyword in ["SUCCESS", "Created", "workflows", "steps"]
                    ):
                        print(f"   {line}")

            if result.stderr:
                print("⚠️  Warnings/Errors:")
                stderr_lines = result.stderr.split("\n")
                for line in stderr_lines[:10]:  # Show first 10 lines
                    if line.strip():
                        print(f"   {line}")

            if result.returncode == 0:
                print("✅ Approval workflows populated successfully")
                return True
            else:
                print(f"❌ Workflow population failed with exit code: {result.returncode}")

                # Ask user if they want to continue without workflows
                try:
                    continue_setup = (
                        input("🤔 Continue setup without approval workflows? (y/N): ")
                        .strip()
                        .lower()
                    )
                except EOFError:
                    continue_setup = "y"  # Default to yes for non-interactive

                if continue_setup == "y":
                    print("⚠️  Continuing setup. You can run workflow population manually later.")
                    print(f"📝 Manual command: {python_cmd} {workflow_script}")
                    return True
                else:
                    return False

        except subprocess.TimeoutExpired:
            print("❌ Workflow population timeout (>2 minutes)")

            try:
                continue_setup = input("🤔 Continue setup despite timeout? (y/N): ").strip().lower()
            except EOFError:
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run workflow population manually later.")
                return True
            else:
                return False
        except Exception as e:
            print(f"❌ Workflow population error: {str(e)}")

            try:
                continue_setup = input("🤔 Continue setup despite error? (y/N): ").strip().lower()
            except EOFError:
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run workflow population manually later.")
                return True
            else:
                return False

    def run_oracle_dumps(self, debug: bool = False):
        """Run Oracle dumps to populate initial data"""
        self.print_step(12, "Running Oracle Data Dumps")

        try:
            # Check if Oracle dumps script exists
            dumps_script = Path("scripts/oracle_dumps/run_dumps.py")
            if not dumps_script.exists():
                print("⚠️  Oracle dumps script not found, skipping data population")
                return True

            print("📂 Running Oracle data dumps to populate initial data...")

            # Get the correct Python executable
            python_cmd = ".venv/bin/python"

            # Check if virtual environment exists
            if not Path(python_cmd).exists():
                python_cmd = "python3"
                print(f"⚠️  Virtual environment not found, using system Python")

            # Build command with debug flag if needed
            cmd = [python_cmd, "scripts/oracle_dumps/run_dumps.py"]
            if debug:
                cmd.append("--debug")
                print("🐛 Running with debug logging enabled")

            # Run with environment that includes PYTHONPATH
            env = os.environ.copy()
            project_root = os.path.dirname(os.path.dirname(__file__))
            env["PYTHONPATH"] = project_root

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=600,  # 10 minute timeout
                env=env,
                cwd=project_root,
            )

            # Show output
            if result.stdout:
                # Show summary output
                output_lines = result.stdout.split("\n")
                for line in output_lines:
                    if line.strip() and any(
                        keyword in line
                        for keyword in ["SUCCESS", "ERROR", "FAILED", "Starting", "Completed"]
                    ):
                        print(f"   {line}")

            if result.stderr:
                print("⚠️  Warnings/Errors:")
                stderr_lines = result.stderr.split("\n")
                for line in stderr_lines[:20]:  # Show first 20 lines of errors
                    if line.strip():
                        print(f"   {line}")

            if result.returncode == 0:
                print("✅ Oracle data dumps completed successfully")
                return True
            else:
                print(f"❌ Oracle data dumps failed with exit code: {result.returncode}")

                # Try to identify which script failed
                if result.stdout:
                    lines = result.stdout.split("\n")
                    for i, line in enumerate(lines):
                        if "Starting execution of" in line:
                            # Check if there's a corresponding success message
                            script_name = line.split("Starting execution of")[-1].strip()
                            success_found = False
                            for j in range(i + 1, len(lines)):
                                if "Successfully completed" in lines[j] and script_name in lines[j]:
                                    success_found = True
                                    break
                                elif "Starting execution of" in lines[j]:
                                    break
                            if not success_found:
                                print(f"   ⚠️  Script that likely failed: {script_name}")

            # Ask user if they want to continue without dumps
            try:
                continue_setup = (
                    input("🤔 Continue setup without Oracle data dumps? (y/N): ").strip().lower()
                )
            except EOFError:
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run dumps manually later.")
                print(f"📝 Manual command: {python_cmd} scripts/oracle_dumps/run_dumps.py")
                return True
            else:
                return False

        except subprocess.TimeoutExpired:
            print("❌ Oracle dumps timeout (>10 minutes)")

            try:
                continue_setup = (
                    input("🤔 Continue setup despite dump timeout? (y/N): ").strip().lower()
                )
            except EOFError:
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run dumps manually later.")
                return True
            else:
                return False
        except Exception as e:
            print(f"❌ Oracle dumps error: {str(e)}")

            try:
                continue_setup = (
                    input("🤔 Continue setup despite dump error? (y/N): ").strip().lower()
                )
            except EOFError:
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run dumps manually later.")
                return True
            else:
                return False

    async def create_superadmin_user(self):
        """Create a superadmin user"""
        self.print_step(8, "Creating Superadmin User")

        try:
            # Get database engine
            async_db_url = self.settings.database_url.replace(
                "postgresql://", "postgresql+asyncpg://"
            )
            self.db_engine = create_async_engine(async_db_url)
            AsyncSessionLocal = sessionmaker(
                self.db_engine, class_=AsyncSession, expire_on_commit=False
            )

            # Get superadmin details from settings or prompt
            admin_email = self.settings.superadmin_email
            admin_password = self.settings.superadmin_password
            admin_first_name = self.settings.superadmin_first_name
            admin_last_name = self.settings.superadmin_last_name
            admin_name = f"{admin_first_name} {admin_last_name}".strip()

            if self.debug:
                print("🐛 DEBUG: Superadmin settings retrieved:")
                print(f"🐛 DEBUG: admin_email={admin_email}")
                print(f"🐛 DEBUG: admin_password={'*' * min(len(str(admin_password)), 8) if admin_password else 'None'}... (hidden)")
                print(f"🐛 DEBUG: admin_first_name={admin_first_name}")
                print(f"🐛 DEBUG: admin_last_name={admin_last_name}")
                print(f"🐛 DEBUG: admin_name={admin_name}")

            if not admin_email:
                if self.silent:
                    admin_email = "admin@inspira.com"  # Default for silent mode
                else:
                    try:
                        admin_email = input("📧 Enter superadmin email: ").strip()
                    except EOFError:
                        admin_email = "admin@inspira.com"  # Default if non-interactive
                if not admin_email:
                    print("❌ Email is required")
                    return False

            if not admin_password:
                if self.silent:
                    admin_password = "admin123"  # Default for silent mode
                else:
                    try:
                        admin_password = getpass.getpass("🔐 Enter superadmin password: ").strip()
                    except EOFError:
                        admin_password = "admin123"  # Default if non-interactive
                if not admin_password:
                    print("❌ Password is required")
                    return False

            async with AsyncSessionLocal() as session:
                # Check if user already exists
                check_query = text("SELECT id FROM employees WHERE email = :email")
                result = await session.execute(check_query, {"email": admin_email})
                existing_user = result.fetchone()

                if existing_user:
                    print(f"⚠️  User with email '{admin_email}' already exists")

                    # Update password for existing user
                    if self.silent:
                        update_password = "y"  # Always update in silent mode
                    else:
                        try:
                            update_password = (
                                input("🔄 Update password for existing user? (y/N): ")
                                .strip()
                                .lower()
                            )
                        except EOFError:
                            update_password = "y"  # Default to yes if non-interactive
                    if update_password == "y":
                        hashed_password = get_password_hash(admin_password)
                        update_query = text(
                            """
                            UPDATE employees
                            SET password_hash = :password_hash, updated_at = :updated_at
                            WHERE email = :email
                        """
                        )
                        await session.execute(
                            update_query,
                            {
                                "password_hash": hashed_password,
                                "updated_at": datetime.utcnow(),
                                "email": admin_email,
                            },
                        )
                        await session.commit()
                        print("✅ Password updated successfully")
                    else:
                        print("⏭️  Skipping password update")

                    return True

                # Create new superadmin user
                print(f"👤 Creating superadmin user: {admin_email}")

                hashed_password = get_password_hash(admin_password)

                # Generate unique employee_id and username
                import uuid

                user_uuid = uuid.uuid4()
                employee_id = f"EMP{str(user_uuid)[:8].upper()}"
                username = admin_email.split("@")[0]

                # Insert user into employees table
                insert_query = text(
                    """
                    INSERT INTO employees (
                        id, employee_id, username, email, password_hash, first_name, last_name,
                        status, employment_type, is_active, is_admin, is_hr, is_manager,
                        is_finance, is_system_user, date_joined, is_password_set,
                        login_attempts, is_locked, notice_period_days, is_remote_eligible,
                        work_from_home_days, is_anonymized, has_legal_hold, created_at, updated_at
                    ) VALUES (
                        :id, :employee_id, :username, :email, :password_hash, :first_name, :last_name,
                        'ACTIVE', 'FULL_TIME', true, true, true, true,
                        true, true, :date_joined, true,
                        0, false, 30, true,
                        5, false, false, :created_at, :updated_at
                    ) RETURNING id
                """
                )

                first_name = admin_first_name if admin_first_name else admin_name.split(" ", 1)[0]
                last_name = (
                    admin_last_name
                    if admin_last_name
                    else (admin_name.split(" ", 1)[1] if " " in admin_name else "")
                )

                current_time = datetime.utcnow()
                result = await session.execute(
                    insert_query,
                    {
                        "id": user_uuid,
                        "employee_id": employee_id,
                        "username": username,
                        "email": admin_email,
                        "password_hash": hashed_password,
                        "first_name": first_name,
                        "last_name": last_name,
                        "date_joined": current_time.date(),
                        "created_at": current_time,
                        "updated_at": current_time,
                    },
                )

                user_id = result.fetchone()[0]

                # Commit the user creation first
                await session.commit()

                # Assign superadmin role (if roles exist)
                try:
                    role_assignment_query = text(
                        """
                        INSERT INTO employee_roles (id, employee_id, role_id, is_active, is_primary, assigned_at, assigned_by)
                        SELECT gen_random_uuid(), :employee_id, r.id, true, true, :assigned_at, :employee_id
                        FROM roles r
                        WHERE r.role_type = 'SUPER_ADMIN'
                        LIMIT 1
                    """
                    )

                    await session.execute(
                        role_assignment_query,
                        {"employee_id": user_id, "assigned_at": datetime.utcnow()},
                    )
                    await session.commit()
                    print("✅ SUPER_ADMIN role assigned successfully")
                except Exception as role_error:
                    print(f"⚠️  Note: Could not assign SUPER_ADMIN role: {role_error}")
                    print("💡 You may need to assign roles manually after setup")

                print("✅ Superadmin user created successfully!")
                print(f"📧 Email: {admin_email}")
                print(f"👤 Name: {admin_name}")
                print(f"🆔 User ID: {user_id}")

                return True

        except Exception as e:
            print(f"❌ Error creating superadmin user: {str(e)}")
            return False
        finally:
            if self.db_engine:
                await self.db_engine.dispose()

    def verify_setup(self):
        """Verify the setup is working"""
        self.print_step(13, "Verifying Setup")

        try:
            # Test if the server can start
            print("🧪 Testing server startup...")

            # Just import the main app to see if it loads
            from src.main import app

            print("✅ FastAPI application loads successfully")

            print("🎯 Setup verification completed!")
            return True

        except Exception as e:
            print(f"❌ Setup verification failed: {str(e)}")
            return False

    def print_next_steps(self):
        """Print next steps for the developer"""
        self.print_header("🎉 Setup Complete!")

        print("Your development environment is ready! Here's how to get started:")
        print()
        print("🚀 Start the development server:")
        print("   ./scripts/start_dev.sh")
        print("   # OR")
        print("   uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000")
        print()
        print("📚 Access the API documentation:")
        print("   http://localhost:8000/docs")
        print()
        print("🧪 Run tests:")
        print("   uv run pytest")
        print("   uv run pytest --cov=src")
        print()
        print("🔍 Check code quality:")
        print("   uv run ruff check src")
        print("   uv run black src")
        print()
        print("📊 Database operations:")
        print("   uv run alembic revision --autogenerate -m 'description'")
        print("   uv run alembic upgrade head")
        print()
        print("📂 Oracle data dumps:")
        print("   .venv/bin/python scripts/oracle_dumps/run_dumps.py")
        print("   .venv/bin/python scripts/oracle_dumps/run_dumps.py --debug")
        print()
        print("✨ Happy coding!")


async def main(debug: bool = False, silent: bool = False):
    """Main setup function"""
    setup = DevEnvironmentSetup(silent=silent, debug=debug)

    setup.print_header("HRMS Development Environment Setup")
    print("This script will set up your development environment for the HRMS project.")
    print("Please ensure you have configured your .env file before proceeding.")

    if debug:
        print("🐛 Debug mode enabled - detailed logging will be shown")
        print("\n🔍 DEBUG: Environment Variables at Startup:")
        debug_env_vars = [
            'DATABASE_URL', 'SECRET_KEY', 'SUPERADMIN_EMAIL', 'SUPERADMIN_PASSWORD',
            'SUPERADMIN_FIRST_NAME', 'SUPERADMIN_LAST_NAME', 'ENVIRONMENT', 'DEBUG',
            'PYTHONPATH', 'PATH'
        ]
        for var in debug_env_vars:
            value = os.environ.get(var)
            if value:
                if var in ['SECRET_KEY', 'SUPERADMIN_PASSWORD']:
                    print(f"🐛 DEBUG: {var}={'*' * min(len(value), 8)}... (hidden)")
                elif var == 'DATABASE_URL':
                    # Hide password in database URL
                    if '@' in value:
                        parts = value.split('@')
                        user_part = parts[0].split('//')[-1]
                        if ':' in user_part:
                            user, _ = user_part.split(':', 1)
                            masked_url = value.replace(user_part, f"{user}:****")
                            print(f"🐛 DEBUG: {var}={masked_url}")
                        else:
                            print(f"🐛 DEBUG: {var}={value}")
                    else:
                        print(f"🐛 DEBUG: {var}={value}")
                else:
                    print(f"🐛 DEBUG: {var}={value}")
            else:
                print(f"🐛 DEBUG: {var}=<NOT SET>")
        print()

    if silent:
        print("🔇 Silent mode enabled - using default values for all prompts")

    # Run setup steps
    steps = [
        (1, setup.check_prerequisites),
        (2, setup.check_environment_configuration),
        (3, setup.check_database_connection),
        (4, setup.create_database_if_not_exists),
        (5, setup.install_dependencies),
        (6, setup.run_database_migrations),
        (7, setup.create_default_roles),  # This is async
        (8, setup.create_superadmin_user),  # This is async - moved here
        (9, setup.seed_permissions),  # This is async
        (10, setup.create_standard_shifts),  # This is async
        (11, setup.populate_approval_workflows),  # This is async
        # (12, lambda: setup.run_oracle_dumps(debug)),  # Pass debug flag
        (13, setup.verify_setup),
    ]

    for step_num, step_func in steps:
        try:
            # Handle async functions
            if step_func.__name__ in [
                "create_default_roles",
                "create_superadmin_user",
                "seed_permissions",
                "create_standard_shifts",
                "populate_approval_workflows",
            ]:
                result = await step_func()
            else:
                result = step_func()

            if not result:
                print(f"\n❌ Setup failed at step {step_num}")
                print("Please fix the issues above and try again.")
                return False

        except Exception as e:
            print(f"\n❌ Unexpected error in step {step_num}: {str(e)}")
            return False

    setup.print_next_steps()
    return True


if __name__ == "__main__":
    import argparse

    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Setup development environment for HRMS project")
    parser.add_argument(
        "--debug", action="store_true", help="Enable debug logging for Oracle dumps"
    )
    parser.add_argument(
        "--silent",
        "-s",
        action="store_true",
        help="Run in silent mode (non-interactive, use defaults)",
    )
    args = parser.parse_args()

    success = asyncio.run(main(debug=args.debug, silent=args.silent))

    if success:
        print("\n🎉 Development environment setup completed successfully!")
        exit(0)
    else:
        print("\n❌ Development environment setup failed!")
        exit(1)
