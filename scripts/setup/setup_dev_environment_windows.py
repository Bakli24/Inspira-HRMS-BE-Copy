#!/usr/bin/env python3
"""
Development Environment Setup Script - Windows Compatible
Checks and sets up the development environment for the HRMS project on Windows
"""

import argparse
import asyncio
import getpass
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.core.security import get_password_hash


class WindowsDevEnvironmentSetup:
    def __init__(self, debug=False):
        self.debug = debug
        self.settings = None
        self.db_engine = None
        self.is_windows = platform.system().lower() == "windows"
        self.is_wsl = self._check_wsl()

    def debug_print(self, message):
        """Print debug message if debug mode is enabled"""
        if self.debug:
            print(f"🐞 DEBUG: {message}")

    def _check_wsl(self):
        """Check if running in WSL (Windows Subsystem for Linux)"""
        try:
            with open("/proc/version", "r") as f:
                version_info = f.read().lower()
                return "microsoft" in version_info or "wsl" in version_info
        except (FileNotFoundError, PermissionError):
            return False

    def _get_executable_name(self, base_name):
        """Get the correct executable name for the platform"""
        if self.is_windows and not self.is_wsl:
            # Common Windows executable extensions
            extensions = [".exe", ".cmd", ".bat"]

            # Check if the base name already has an extension
            if any(base_name.lower().endswith(ext) for ext in extensions):
                return base_name

            # Try to find the executable with common extensions
            for ext in extensions:
                full_name = base_name + ext
                if shutil.which(full_name):
                    return full_name

            # If not found, try the base name (might be in PATH)
            return base_name
        else:
            return base_name

    def _run_command(self, cmd, **kwargs):
        """Run a command with Windows-specific adjustments"""
        if isinstance(cmd, list):
            # Adjust executable names for Windows
            cmd = cmd.copy()
            cmd[0] = self._get_executable_name(cmd[0])

        # Set shell=True on Windows for better compatibility
        if self.is_windows and not self.is_wsl:
            kwargs.setdefault("shell", True)

        return subprocess.run(cmd, **kwargs)

    def print_header(self, title):
        """Print formatted section header"""
        print(f"\n{'=' * 60}")
        print(f"🚀 {title}")
        print("=" * 60)

    def print_step(self, step_num, description):
        """Print formatted step"""
        print(f"\n📋 Step {step_num}: {description}")
        print("-" * 40)

    def print_platform_info(self):
        """Print platform information"""
        print(f"🖥️  Platform: {platform.system()} {platform.release()}")
        print(f"🐍 Python: {platform.python_version()}")
        if self.is_wsl:
            print("🐧 Running in WSL (Windows Subsystem for Linux)")
        elif self.is_windows:
            print("🪟 Running on Windows")
        else:
            print("🐧 Running on Linux/Unix")

    def check_prerequisites(self):
        """Check if all prerequisites are installed"""
        self.print_step(1, "Checking Prerequisites")
        self.print_platform_info()

        # Core prerequisites (required)
        if self.is_windows and not self.is_wsl:
            core_prerequisites = [
                ("python", "Python 3.11+"),
                ("uv", "UV Package Manager"),
            ]
            optional_prerequisites = [
                ("psql", "PostgreSQL Client"),
                ("pg_dump", "PostgreSQL Dump Tool"),
            ]
        else:
            # Unix-like prerequisites (WSL, Linux, macOS)
            core_prerequisites = [
                ("python3", "Python 3.11+"),
                ("uv", "UV Package Manager"),
            ]
            optional_prerequisites = [
                ("psql", "PostgreSQL Client"),
                ("pg_dump", "PostgreSQL Dump Tool"),
            ]

        missing_core = []
        missing_optional = []
        available = []

        # Check core prerequisites
        print("\n🔍 Checking core prerequisites:")
        for cmd, name in core_prerequisites:
            try:
                # Try different ways to check for the executable
                executable = self._get_executable_name(cmd)

                # Check if executable exists in PATH
                if shutil.which(executable):
                    result = self._run_command(
                        [executable, "--version"], capture_output=True, text=True, timeout=10
                    )
                    if result.returncode == 0:
                        print(f"✅ {name}: Found ({executable})")
                        available.append((name, executable))
                        continue

                # If version check failed, try help command
                result = self._run_command(
                    [executable, "--help"], capture_output=True, text=True, timeout=10
                )
                if result.returncode == 0:
                    print(f"✅ {name}: Found ({executable})")
                    available.append((name, executable))
                else:
                    print(f"❌ {name}: Not found or not working")
                    missing_core.append(name)

            except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError) as e:
                print(f"❌ {name}: Not found ({str(e)})")
                missing_core.append(name)

        # Check optional prerequisites
        print("\n🔍 Checking optional prerequisites:")
        for cmd, name in optional_prerequisites:
            try:
                # Try different ways to check for the executable
                executable = self._get_executable_name(cmd)

                # Check if executable exists in PATH
                if shutil.which(executable):
                    result = self._run_command(
                        [executable, "--version"], capture_output=True, text=True, timeout=10
                    )
                    if result.returncode == 0:
                        print(f"✅ {name}: Found ({executable})")
                        available.append((name, executable))
                        continue

                # If version check failed, try help command
                result = self._run_command(
                    [executable, "--help"], capture_output=True, text=True, timeout=10
                )
                if result.returncode == 0:
                    print(f"✅ {name}: Found ({executable})")
                    available.append((name, executable))
                else:
                    print(f"⚠️  {name}: Not found (optional)")
                    missing_optional.append(name)

            except (subprocess.TimeoutExpired, FileNotFoundError, PermissionError) as e:
                print(f"⚠️  {name}: Not found ({str(e)}) (optional)")
                missing_optional.append(name)

        # Additional Windows-specific checks
        if self.is_windows and not self.is_wsl:
            self._check_windows_specific_requirements(missing_optional, available)

        # Only fail if core prerequisites are missing
        if missing_core:
            print(f"\n❌ Missing REQUIRED prerequisites: {', '.join(missing_core)}")
            self._print_installation_instructions(missing_core)
            return False

        if missing_optional:
            print(f"\n⚠️  Missing optional prerequisites: {', '.join(missing_optional)}")
            print(
                "💡 These are optional and won't prevent development, but some database management features may be limited."
            )
            print("📝 You can install them later if needed.")

        print("\n✅ All required prerequisites found!")
        if missing_optional:
            print("⚠️  Some optional tools are missing but setup can continue.")
        return True

    def _check_windows_specific_requirements(self, missing, available):
        """Check Windows-specific requirements"""
        print("\n🔍 Windows-specific checks:")

        # Check if PostgreSQL is installed via common Windows locations
        postgres_paths = [
            r"C:\Program Files\PostgreSQL\*\bin",
            r"C:\Program Files (x86)\PostgreSQL\*\bin",
            r"C:\PostgreSQL\*\bin",
        ]

        postgres_found = False
        for path_pattern in postgres_paths:
            import glob

            for path in glob.glob(path_pattern):
                if os.path.exists(os.path.join(path, "psql.exe")):
                    print(f"✅ PostgreSQL found at: {path}")
                    postgres_found = True
                    break
            if postgres_found:
                break

        if not postgres_found and any("PostgreSQL" in item for item in missing):
            print("ℹ️  PostgreSQL not found in standard Windows locations")

        # Check for Git (useful for development)
        try:
            git_result = self._run_command(
                ["git", "--version"], capture_output=True, text=True, timeout=5
            )
            if git_result.returncode == 0:
                print("✅ Git: Found")
            else:
                print("⚠️  Git: Not found (recommended for development)")
        except:
            print("⚠️  Git: Not found (recommended for development)")

    def _print_installation_instructions(self, missing):
        """Print installation instructions for missing prerequisites"""
        print("\n📝 Installation Instructions:")

        if self.is_windows and not self.is_wsl:
            print("\n🪟 Windows Installation:")

            if any("Python" in item for item in missing):
                print("🐍 Python 3.11+:")
                print("   Download from: https://www.python.org/downloads/")
                print("   Or use winget: winget install Python.Python.3.11")

            if any("UV" in item for item in missing):
                print("📦 UV Package Manager:")
                print('   powershell -c "irm https://astral.sh/uv/install.ps1 | iex"')
                print("   Or download from: https://github.com/astral-sh/uv/releases")

            if any("PostgreSQL" in item for item in missing):
                print("🐘 PostgreSQL:")
                print("   Download from: https://www.postgresql.org/download/windows/")
                print("   Or use winget: winget install PostgreSQL.PostgreSQL")
                print("   Make sure to add PostgreSQL bin directory to PATH")

        else:
            print("\n🐧 Linux/WSL Installation:")
            print("🐍 Python 3.11+: sudo apt install python3.11 python3.11-dev")
            print("📦 UV: curl -LsSf https://astral.sh/uv/install.sh | sh")
            print("🐘 PostgreSQL: sudo apt install postgresql postgresql-client")

    def check_env_file(self):
        """Check if .env file exists and has required variables"""
        self.print_step(2, "Checking Environment Configuration")

        env_path = Path(".env")
        if not env_path.exists():
            print(f"❌ .env file not found!")
            print("Please copy .env.example to .env and configure it.")

            # Try to copy .env.example if it exists
            example_path = Path(".env.example")
            if example_path.exists():
                print("📋 Copying .env.example to .env...")
                try:
                    import shutil

                    shutil.copy2(example_path, env_path)
                    print("✅ .env file created from .env.example")
                    print("⚠️  Please edit .env file with your settings before continuing")
                    return False
                except Exception as e:
                    print(f"❌ Failed to copy .env.example: {e}")

            return False

        print("✅ .env file found")

        # Load settings to validate
        try:
            self.settings = get_settings()
            print("✅ Environment variables loaded successfully")

            # Check critical variables
            critical_vars = {
                "DATABASE_URL": self.settings.database_url,
                "SECRET_KEY": self.settings.secret_key,
            }

            missing_vars = []
            for var_name, var_value in critical_vars.items():
                if not var_value or var_value == "change-me":
                    missing_vars.append(var_name)
                    print(f"❌ {var_name}: Not configured properly")
                else:
                    print(f"✅ {var_name}: Configured")

            if missing_vars:
                print(f"\n❌ Please configure: {', '.join(missing_vars)}")
                self._print_env_configuration_help()
                return False

            return True

        except Exception as e:
            print(f"❌ Error loading environment: {str(e)}")
            return False

    def _print_env_configuration_help(self):
        """Print help for configuring environment variables"""
        print("\n💡 Environment Configuration Help:")
        print("DATABASE_URL: postgresql://username:password@localhost:5432/hrms_dev")
        print(
            'SECRET_KEY: Generate with: python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )

        if self.is_windows and not self.is_wsl:
            print("\n🪟 Windows PostgreSQL defaults:")
            print("   Host: localhost")
            print("   Port: 5432")
            print("   Username: postgres")
            print("   Password: (set during PostgreSQL installation)")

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
        """Check if database server is accessible"""
        self.print_step(3, "Checking Database Connection")

        self.debug_print(f"Database URL from settings: {self.settings.database_url}")
        db_config = self.parse_database_url(self.settings.database_url)
        self.debug_print(f"Parsed DB config: {db_config}")

        # Determine the correct psql executable
        psql_cmd = self._get_executable_name("psql")

        # If psql is not in PATH, try to find it in common Windows locations
        if self.is_windows and not self.is_wsl and not shutil.which(psql_cmd):
            postgres_paths = [
                r"C:\Program Files\PostgreSQL\*\bin\psql.exe",
                r"C:\Program Files (x86)\PostgreSQL\*\bin\psql.exe",
                r"C:\PostgreSQL\*\bin\psql.exe",
            ]

            import glob

            for path_pattern in postgres_paths:
                matches = glob.glob(path_pattern)
                if matches:
                    # Use the first (usually latest) version found
                    psql_cmd = matches[0]
                    print(f"🔍 Found PostgreSQL at: {psql_cmd}")
                    break
            else:
                print("⚠️  PostgreSQL client not found in PATH or common locations.")
                print("💡 Skipping database connection test. You can add PostgreSQL to PATH later.")
                print("📝 Database connection will be tested during application startup.")
                return True  # Continue setup without failing

        # Test PostgreSQL server connection
        test_cmd = [
            psql_cmd,
            "-h",
            db_config["host"],
            "-p",
            db_config["port"],
            "-U",
            db_config["username"],
            "-d",
            "postgres",  # Connect to default database
            "-c",
            "SELECT version();",
        ]

        env = os.environ.copy()
        if db_config["password"]:
            env["PGPASSWORD"] = db_config["password"]

        try:
            result = self._run_command(
                test_cmd, capture_output=True, text=True, env=env, timeout=15
            )

            if result.returncode == 0:
                print("✅ PostgreSQL server connection successful")
                # Extract version info more robustly
                version_line = result.stdout.split("\n")[0] if result.stdout else "Unknown"
                print(f"📊 Server info: {version_line}")
                return True
            else:
                print("❌ PostgreSQL server connection failed")
                print(f"Error: {result.stderr}")
                self._print_database_troubleshooting()

                # Ask user if they want to continue without database connection test
                try:
                    continue_setup = (
                        input("🤔 Continue setup without database connection test? (y/N): ")
                        .strip()
                        .lower()
                    )
                except (EOFError, KeyboardInterrupt):
                    continue_setup = "y"  # Default to yes for non-interactive

                if continue_setup == "y":
                    print(
                        "⚠️  Continuing setup. Database connection will be tested during application startup."
                    )
                    return True
                else:
                    return False

        except subprocess.TimeoutExpired:
            print("❌ Database connection timeout")
            self._print_database_troubleshooting()

            # Ask user if they want to continue
            try:
                continue_setup = (
                    input("🤔 Continue setup despite connection timeout? (y/N): ").strip().lower()
                )
            except (EOFError, KeyboardInterrupt):
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print(
                    "⚠️  Continuing setup. Database connection will be tested during application startup."
                )
                return True
            else:
                return False
        except Exception as e:
            print(f"❌ Database connection error: {str(e)}")
            self._print_database_troubleshooting()

            # Ask user if they want to continue
            try:
                continue_setup = (
                    input("🤔 Continue setup despite connection error? (y/N): ").strip().lower()
                )
            except (EOFError, KeyboardInterrupt):
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print(
                    "⚠️  Continuing setup. Database connection will be tested during application startup."
                )
                return True
            else:
                return False

    def _print_database_troubleshooting(self):
        """Print database troubleshooting help"""
        print("\n🔧 Database Troubleshooting:")

        if self.is_windows and not self.is_wsl:
            print("🪟 Windows-specific checks:")
            print("1. Ensure PostgreSQL service is running:")
            print("   - Open Services (services.msc)")
            print("   - Look for 'postgresql-x64-xx' service")
            print("   - Start it if stopped")
            print("2. Check Windows Firewall settings")
            print("3. Verify PostgreSQL is listening on port 5432:")
            print("   netstat -an | findstr :5432")

        print("\n📋 General checks:")
        print("1. Verify PostgreSQL is installed and running")
        print("2. Check connection settings in .env file")
        print("3. Ensure user has database creation privileges")
        print("4. Test connection manually:")
        print(f"   psql -h localhost -p 5432 -U your_username -d postgres")

    def create_database_if_not_exists(self):
        """Create the project database if it doesn't exist"""
        self.print_step(4, "Setting Up Project Database")

        db_config = self.parse_database_url(self.settings.database_url)
        database_name = db_config["database"]

        psql_cmd = self._get_executable_name("psql")

        # If psql is not in PATH, try to find it in common Windows locations
        if self.is_windows and not self.is_wsl and not shutil.which(psql_cmd):
            postgres_paths = [
                r"C:\Program Files\PostgreSQL\*\bin\psql.exe",
                r"C:\Program Files (x86)\PostgreSQL\*\bin\psql.exe",
                r"C:\PostgreSQL\*\bin\psql.exe",
            ]

            import glob

            for path_pattern in postgres_paths:
                matches = glob.glob(path_pattern)
                if matches:
                    # Use the first (usually latest) version found
                    psql_cmd = matches[0]
                    print(f"🔍 Using PostgreSQL at: {psql_cmd}")
                    break
            else:
                print("⚠️  PostgreSQL client not found. Skipping database creation.")
                print("💡 You'll need to create the database manually or add PostgreSQL to PATH.")
                print(f"📝 Manual command: CREATE DATABASE {database_name};")
                return True  # Continue setup

        # Check if database exists
        check_cmd = [
            psql_cmd,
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
            result = self._run_command(check_cmd, capture_output=True, text=True, env=env)

            if result.stdout.strip() == "1":
                print(f"✅ Database '{database_name}' already exists")

                # For development, ask if user wants to recreate the database
                if self.settings.environment == "development":
                    try:
                        recreate = (
                            input("🔄 Recreate database for clean setup? (y/N): ").strip().lower()
                        )
                    except (EOFError, KeyboardInterrupt):
                        recreate = "n"  # Default to no if running non-interactively

                    if recreate == "y":
                        print(f"🗑️  Dropping and recreating database '{database_name}'...")

                        # Force close connections first
                        close_connections_cmd = [
                            psql_cmd,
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

                        # Drop database
                        drop_cmd = [
                            psql_cmd,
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
                        self._run_command(
                            close_connections_cmd, capture_output=True, text=True, env=env
                        )

                        # Drop database
                        result = self._run_command(
                            drop_cmd, capture_output=True, text=True, env=env
                        )
                        if result.returncode != 0:
                            print(f"⚠️  Warning: Could not drop database: {result.stderr}")

                        # Create database
                        create_cmd = [
                            psql_cmd,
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

                        result = self._run_command(
                            create_cmd, capture_output=True, text=True, env=env
                        )

                        if result.returncode == 0:
                            print(f"✅ Database '{database_name}' recreated successfully")
                        else:
                            print(f"❌ Failed to recreate database: {result.stderr}")
                            return False

                return True
            else:
                print(f"📝 Creating database '{database_name}'...")

                create_cmd = [
                    psql_cmd,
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

                result = self._run_command(create_cmd, capture_output=True, text=True, env=env)

                if result.returncode == 0:
                    print(f"✅ Database '{database_name}' created successfully")
                    return True
                else:
                    print(f"❌ Failed to create database: {result.stderr}")
                    print("⚠️  You may need to create the database manually.")
                    print(f"📝 Manual command: CREATE DATABASE {database_name};")

                    try:
                        continue_setup = (
                            input("🤔 Continue setup without database creation? (y/N): ")
                            .strip()
                            .lower()
                        )
                    except (EOFError, KeyboardInterrupt):
                        continue_setup = "y"  # Default to yes for non-interactive

                    return continue_setup == "y"

        except Exception as e:
            print(f"❌ Database setup error: {str(e)}")
            print("⚠️  Database creation failed. You may need to create it manually.")
            print(f"📝 Manual command: CREATE DATABASE {database_name};")

            try:
                continue_setup = (
                    input("🤔 Continue setup without database creation? (y/N): ").strip().lower()
                )
            except (EOFError, KeyboardInterrupt):
                continue_setup = "y"  # Default to yes for non-interactive

            return continue_setup == "y"

    def install_dependencies(self):
        """Install Python dependencies using uv"""
        self.print_step(5, "Installing Dependencies")

        uv_cmd = self._get_executable_name("uv")

        try:
            print("📦 Installing Python dependencies...")

            # Check if uv.lock exists for faster installation
            if Path("uv.lock").exists():
                print("🔒 Using locked dependencies for faster installation...")

            result = self._run_command(
                [uv_cmd, "sync"], capture_output=True, text=True, timeout=300
            )

            if result.returncode == 0:
                print("✅ Dependencies installed successfully")

                # Show some useful output
                if result.stdout:
                    lines = result.stdout.split("\n")
                    for line in lines[-5:]:  # Show last 5 lines
                        if line.strip():
                            print(f"   {line}")

                return True
            else:
                print(f"❌ Failed to install dependencies:")
                print(f"stdout: {result.stdout}")
                print(f"stderr: {result.stderr}")

                # Suggest troubleshooting steps
                print("\n🔧 Troubleshooting:")
                print("1. Check if uv is properly installed: uv --version")
                print("2. Try manual installation: uv sync --verbose")
                print("3. Check internet connection")

                return False

        except subprocess.TimeoutExpired:
            print("❌ Dependency installation timeout (>5 minutes)")
            print("   This might be due to slow internet or large dependencies")
            return False
        except Exception as e:
            print(f"❌ Dependency installation error: {str(e)}")
            return False

    def run_database_migrations(self):
        """Run Alembic database migrations"""
        self.print_step(6, "Running Database Migrations")

        uv_cmd = self._get_executable_name("uv")

        # Check which alembic.ini file to use
        alembic_config = "alembic.ini"
        if not os.path.exists(alembic_config) or os.path.getsize(alembic_config) < 100:
            # If the root alembic.ini is just a reference, use the config version
            config_alembic = "config/alembic.ini"
            if os.path.exists(config_alembic):
                print(f"🔍 Using Alembic config: {config_alembic}")
                alembic_config = config_alembic

        try:
            print("🔄 Running database migrations...")

            # Set environment variables for better Windows compatibility
            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            if self.is_windows and not self.is_wsl:
                env["PYTHONUTF8"] = "1"

            # Use the correct config file
            result = self._run_command(
                ["python", "-m", "alembic", "-c", alembic_config, "upgrade", "head"],
                capture_output=True,
                text=True,
                timeout=120,
                env=env,
            )

            if result.returncode == 0:
                print("✅ Database migrations completed successfully")

                # Show relevant migration output (filter out unicode issues)
                if result.stdout:
                    output_lines = [
                        line
                        for line in result.stdout.split("\n")
                        if line.strip() and "INFO" not in line
                    ]
                    if output_lines:
                        print("📊 Migration output:")
                        for line in output_lines[:5]:  # Limit to first 5 lines
                            # Handle potential unicode issues in output
                            try:
                                print(f"   {line}")
                            except UnicodeError:
                                print(f"   {line.encode('ascii', 'replace').decode('ascii')}")

                return True
            else:
                # Check if it's just a Unicode error but migration actually succeeded
                if (
                    "UnicodeEncodeError" in result.stderr
                    and "Running upgrade" in result.stderr
                    and "Initial database schema creation" in result.stderr
                ):
                    print(
                        "✅ Database migrations completed successfully (despite Unicode display issue)"
                    )
                    print(
                        "💡 Note: Some migration messages had display issues but the migration succeeded"
                    )
                    return True

                print(f"❌ Database migrations failed:")
                print(f"stdout: {result.stdout}")
                print(f"stderr: {result.stderr}")

                print("\n🔧 Troubleshooting:")
                print("1. Check database connection")
                print("2. Verify Alembic configuration")
                print("3. Check if database user has sufficient privileges")

                # Ask user if they want to continue without migrations
                try:
                    continue_setup = (
                        input("🤔 Continue setup without running migrations? (y/N): ")
                        .strip()
                        .lower()
                    )
                except (EOFError, KeyboardInterrupt):
                    continue_setup = "y"  # Default to yes for non-interactive

                if continue_setup == "y":
                    print("⚠️  Continuing setup. You can run migrations manually later.")
                    print(f"📝 Manual command: uv run alembic -c {alembic_config} upgrade head")
                    return True
                else:
                    return False

        except subprocess.TimeoutExpired:
            print("❌ Migration timeout (>2 minutes)")

            try:
                continue_setup = (
                    input("🤔 Continue setup despite migration timeout? (y/N): ").strip().lower()
                )
            except (EOFError, KeyboardInterrupt):
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run migrations manually later.")
                return True
            else:
                return False
        except Exception as e:
            print(f"❌ Migration error: {str(e)}")

            try:
                continue_setup = (
                    input("🤔 Continue setup despite migration error? (y/N): ").strip().lower()
                )
            except (EOFError, KeyboardInterrupt):
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run migrations manually later.")
                return True
            else:
                return False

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
        self.print_step(8, "Seeding System Permissions")

        try:
            self.debug_print("Starting permission seeding process")

            # Get database engine
            async_db_url = self.settings.database_url.replace(
                "postgresql://", "postgresql+asyncpg://"
            )
            self.debug_print(f"Database URL: {async_db_url}")

            self.db_engine = create_async_engine(async_db_url)
            AsyncSessionLocal = sessionmaker(
                self.db_engine, class_=AsyncSession, expire_on_commit=False
            )

            async with AsyncSessionLocal() as session:
                self.debug_print("Database session created successfully")

                # Check if permissions already exist
                self.debug_print("Checking existing permissions count")
                check_query = text("SELECT COUNT(*) FROM permissions")
                result = await session.execute(check_query)
                permission_count = result.scalar()
                self.debug_print(f"Existing permissions count: {permission_count}")

                if permission_count > 0:
                    print(
                        f"✅ {permission_count} permissions already exist, skipping permission seeding"
                    )
                    return True

                print("📝 Creating system permissions...")

                # Import required enums for permissions
                self.debug_print("Importing enum classes")
                from src.core.enums import ModuleEnum, PermissionLevelEnum, PermissionScopeEnum

                # Debug enum values
                self.debug_print("Checking enum values:")
                print(f"   ModuleEnum.EMPLOYEE.value = '{ModuleEnum.EMPLOYEE.value}'")
                print(f"   PermissionLevelEnum.READ.value = '{PermissionLevelEnum.READ.value}'")
                print(f"   PermissionScopeEnum.SELF.value = '{PermissionScopeEnum.SELF.value}'")

                # Check what enum values exist in database
                self.debug_print("Checking database enum values")
                try:
                    module_enum_query = text(
                        """
                        SELECT enumlabel FROM pg_enum
                        WHERE enumtypid = (SELECT oid FROM pg_type WHERE typname = 'moduleenum')
                        ORDER BY enumlabel
                    """
                    )
                    module_result = await session.execute(module_enum_query)
                    module_values = [row[0] for row in module_result.fetchall()]
                    self.debug_print(f"Database ModuleEnum values: {module_values}")

                    action_enum_query = text(
                        """
                        SELECT enumlabel FROM pg_enum
                        WHERE enumtypid = (SELECT oid FROM pg_type WHERE typname = 'permissionlevelenum')
                        ORDER BY enumlabel
                    """
                    )
                    action_result = await session.execute(action_enum_query)
                    action_values = [row[0] for row in action_result.fetchall()]
                    self.debug_print(f"Database PermissionLevelEnum values: {action_values}")

                    scope_enum_query = text(
                        """
                        SELECT enumlabel FROM pg_enum
                        WHERE enumtypid = (SELECT oid FROM pg_type WHERE typname = 'permissionscopeenum')
                        ORDER BY enumlabel
                    """
                    )
                    scope_result = await session.execute(scope_enum_query)
                    scope_values = [row[0] for row in scope_result.fetchall()]
                    self.debug_print(f"Database PermissionScopeEnum values: {scope_values}")

                except Exception as enum_error:
                    self.debug_print(f"Error checking database enum values: {enum_error}")

                # Define comprehensive permissions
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
                self.debug_print("Starting permission insertion")
                import uuid

                current_time = datetime.utcnow()
                created_count = 0

                for i, perm_data in enumerate(permissions_data):
                    self.debug_print(
                        f"Processing permission {i+1}/{len(permissions_data)}: {perm_data['name']}"
                    )
                    self.debug_print(
                        f"  Values: module='{perm_data['module']}', action='{perm_data['action']}', scope='{perm_data['scope']}'"
                    )

                    # Check if permission already exists
                    check_perm_query = text("SELECT id FROM permissions WHERE name = :name")
                    result = await session.execute(check_perm_query, {"name": perm_data["name"]})
                    if result.fetchone():
                        self.debug_print(
                            f"  Permission '{perm_data['name']}' already exists, skipping"
                        )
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

                    permission_params = {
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
                    }

                    self.debug_print(f"  Executing insert with params: {permission_params}")

                    try:
                        await session.execute(insert_query, permission_params)
                        self.debug_print(f"  Successfully inserted permission: {perm_data['name']}")
                        created_count += 1
                    except Exception as insert_error:
                        self.debug_print(
                            f"  ERROR inserting permission '{perm_data['name']}': {insert_error}"
                        )
                        print(
                            f"❌ Error inserting permission '{perm_data['name']}': {insert_error}"
                        )
                        # For the first error, let's fail immediately to debug
                        raise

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
            workflow_script = Path("scripts/utilities/populate_approval_workflows.py")
            if not workflow_script.exists():
                print("⚠️  Workflow population script not found, skipping workflow setup")
                return True

            # Get the correct Python executable
            if self.is_windows and not self.is_wsl:
                python_cmd = ".venv\\Scripts\\python.exe"
            else:
                python_cmd = ".venv/bin/python"

            # Check if virtual environment exists
            if not Path(python_cmd).exists():
                python_cmd = "python"
                print(f"⚠️  Virtual environment not found, using system Python")

            # Build command
            cmd = [python_cmd, "scripts/utilities/populate_approval_workflows.py"]
            if self.debug:
                self.debug_print(f"Running command: {' '.join(cmd)}")

            # Run with environment that includes PYTHONPATH
            env = os.environ.copy()
            project_root = Path(__file__).parent.parent
            env["PYTHONPATH"] = str(project_root)

            result = self._run_command(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,  # 2 minute timeout
                env=env,
                cwd=str(project_root),
            )

            if result.stdout:
                if self.debug:
                    print("📝 Output:")
                    print(result.stdout)
                else:
                    # Show summary output
                    output_lines = result.stdout.split("\n")
                    for line in output_lines:
                        if line.strip() and any(
                            keyword in line
                            for keyword in ["SUCCESS", "Created", "workflows", "steps"]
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
                except (EOFError, KeyboardInterrupt):
                    continue_setup = "y"  # Default to yes for non-interactive

                if continue_setup == "y":
                    print("⚠️  Continuing setup. You can run workflow population manually later.")
                    print(
                        f"📝 Manual command: {python_cmd} scripts/utilities/populate_approval_workflows.py"
                    )
                    return True
                else:
                    return False

        except subprocess.TimeoutExpired:
            print("❌ Workflow population timeout (>2 minutes)")

            try:
                continue_setup = input("🤔 Continue setup despite timeout? (y/N): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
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
            except (EOFError, KeyboardInterrupt):
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run workflow population manually later.")
                return True
            else:
                return False

    def run_oracle_dumps(self):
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
            if self.is_windows and not self.is_wsl:
                python_cmd = ".venv\\Scripts\\python.exe"
            else:
                python_cmd = ".venv/bin/python"

            # Check if virtual environment exists
            if not Path(python_cmd).exists():
                python_cmd = "python"
                print(f"⚠️  Virtual environment not found, using system Python")

            # Build command with debug flag if needed
            cmd = [python_cmd, "scripts/oracle_dumps/run_dumps.py"]
            if self.debug:
                cmd.append("--debug")
                self.debug_print(f"Running command: {' '.join(cmd)}")

            # Run with environment that includes PYTHONPATH
            env = os.environ.copy()
            project_root = Path(__file__).parent.parent
            env["PYTHONPATH"] = str(project_root)

            self.debug_print(f"Working directory: {os.getcwd()}")
            self.debug_print(f"PYTHONPATH: {env.get('PYTHONPATH', 'Not set')}")

            result = self._run_command(
                cmd,
                capture_output=True,
                text=True,
                timeout=600,  # 10 minute timeout
                env=env,
                cwd=str(project_root),  # Run from project root
            )

            # Always show output for debugging
            if result.stdout:
                if self.debug:
                    print("📝 STDOUT Output:")
                    print(result.stdout)
                else:
                    # Show summary output
                    output_lines = result.stdout.split("\n")
                    for line in output_lines:
                        if line.strip() and any(
                            keyword in line
                            for keyword in ["SUCCESS", "ERROR", "FAILED", "Starting", "Completed"]
                        ):
                            print(f"   {line}")

            if result.stderr:
                print("⚠️  STDERR Output:")
                stderr_lines = result.stderr.split("\n")
                for line in stderr_lines[:20]:  # Show first 20 lines of errors
                    if line.strip():
                        print(f"   {line}")

            if result.returncode == 0:
                print("✅ Oracle data dumps completed successfully")
                return True
            elif result.returncode == -1073741819 or result.returncode == 3221225477:
                print("❌ Oracle data dumps failed with ACCESS VIOLATION error")
                print(f"   Exit code: {result.returncode} (0x{result.returncode & 0xFFFFFFFF:08X})")
                print("   This is likely due to async database operations in subprocess")
                print("   The 05_dump_legal_employers.py script needs to be fixed")

                if result.stderr:
                    print("\n📋 Full error details:")
                    print(result.stderr)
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
            except (EOFError, KeyboardInterrupt):
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run dumps manually later.")
                print(f"📝 Manual command: {python_cmd} scripts/oracle_dumps/run_dumps.py --debug")
                return True
            else:
                return False

        except subprocess.TimeoutExpired:
            print("❌ Oracle dumps timeout (>10 minutes)")

            try:
                continue_setup = (
                    input("🤔 Continue setup despite dump timeout? (y/N): ").strip().lower()
                )
            except (EOFError, KeyboardInterrupt):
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
            except (EOFError, KeyboardInterrupt):
                continue_setup = "y"  # Default to yes for non-interactive

            if continue_setup == "y":
                print("⚠️  Continuing setup. You can run dumps manually later.")
                return True
            else:
                return False

    async def create_superadmin_user(self):
        """Create a superadmin user"""
        self.print_step(9, "Creating Superadmin User")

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

            if not admin_email:
                try:
                    admin_email = input("📧 Enter superadmin email: ").strip()
                except (EOFError, KeyboardInterrupt):
                    admin_email = "admin@inspira.com"  # Default if non-interactive
                if not admin_email:
                    print("❌ Email is required")
                    return False

            if not admin_password:
                try:
                    admin_password = getpass.getpass("🔐 Enter superadmin password: ").strip()
                except (EOFError, KeyboardInterrupt):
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
                    try:
                        update_password = (
                            input("🔄 Update password for existing user? (y/N): ").strip().lower()
                        )
                    except (EOFError, KeyboardInterrupt):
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

        if self.is_windows and not self.is_wsl:
            print("🪟 Windows Commands:")
            print("🚀 Start the development server:")
            print("   uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000")
            print()
            print("📋 Created Windows batch file:")
            try:
                batch_content = """@echo off
echo Starting HRMS Development Server...
echo.
echo Access URLs:
echo   API: http://localhost:8000
echo   Docs: http://localhost:8000/docs
echo   Admin: http://localhost:8000/admin
echo.
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
pause"""

                with open("start_dev.bat", "w") as f:
                    f.write(batch_content)
                print("✅ Created start_dev.bat file for easy server startup")
                print("   Double-click start_dev.bat to start the server")
            except Exception as e:
                print(f"⚠️  Could not create batch file: {e}")
        else:
            print("🐧 Unix/Linux Commands:")
            print("🚀 Start the development server:")
            print("   ./scripts/start_dev.sh")
            print("   # OR")
            print("   uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000")

        print()
        print("📚 Access the application:")
        print("   🌐 API: http://localhost:8000")
        print("   📖 API Docs: http://localhost:8000/docs")
        print("   🔧 Admin Portal: http://localhost:8000/admin")
        print("   📊 JWT Generator: http://localhost:8000/jwt-generator")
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
        print("   .venv\\Scripts\\python.exe scripts\\oracle_dumps\\run_dumps.py")
        print("   .venv\\Scripts\\python.exe scripts\\oracle_dumps\\run_dumps.py --debug")
        print()

        if self.is_windows and not self.is_wsl:
            print("💡 Windows-specific tips:")
            print("   - Use PowerShell or Command Prompt for better compatibility")
            print("   - Consider using Windows Terminal for better experience")
            print("   - All commands should work in both PowerShell and CMD")
            print("   - Use start_dev.bat for easy server startup")
            print()

        print("✨ Happy coding!")


async def main():
    """Main setup function"""
    parser = argparse.ArgumentParser(description="HRMS Development Environment Setup")
    parser.add_argument("--debug", action="store_true", help="Enable debug output")
    args = parser.parse_args()

    setup = WindowsDevEnvironmentSetup(debug=args.debug)

    if args.debug:
        print("🐞 DEBUG MODE ENABLED")
        setup.debug_print("Script started with debug mode")

    setup.print_header("HRMS Development Environment Setup (Windows Compatible)")
    print("This script will set up your development environment for the HRMS project.")
    print("It works on Windows, WSL, Linux, and macOS.")
    print("Please ensure you have configured your .env file before proceeding.")

    setup.debug_print(
        f"Platform: {platform.system()}, Windows: {setup.is_windows}, WSL: {setup.is_wsl}"
    )

    # Run setup steps - complete version with all steps
    steps = [
        (1, setup.check_prerequisites),
        (2, setup.check_env_file),
        (3, setup.check_database_connection),
        (4, setup.create_database_if_not_exists),
        (5, setup.install_dependencies),
        (6, setup.run_database_migrations),
        (7, setup.create_default_roles),  # This is async
        (8, setup.seed_permissions),  # This is async
        (9, setup.create_superadmin_user),  # This is async
        (10, setup.create_standard_shifts),  # This is async
        (11, setup.populate_approval_workflows),  # This is async
        (12, setup.run_oracle_dumps),  # This is sync
        (13, setup.verify_setup),
    ]

    for step_num, step_func in steps:
        try:
            setup.debug_print(f"Starting step {step_num}: {step_func.__name__}")

            # Handle async functions
            if step_func.__name__ in [
                "create_default_roles",
                "seed_permissions",
                "create_standard_shifts",
                "create_superadmin_user",
                "populate_approval_workflows",
            ]:
                setup.debug_print(f"Executing async function: {step_func.__name__}")
                result = await step_func()
            else:
                setup.debug_print(f"Executing sync function: {step_func.__name__}")
                result = step_func()

            setup.debug_print(f"Step {step_num} result: {result}")

            if not result:
                print(f"\n❌ Setup failed at step {step_num}")
                print("Please fix the issues above and try again.")
                return False

        except Exception as e:
            print(f"\n❌ Unexpected error in step {step_num}: {str(e)}")
            setup.debug_print(f"Exception details for step {step_num}: {type(e).__name__}: {e}")
            if setup.debug:
                import traceback

                setup.debug_print(f"Full traceback:\n{traceback.format_exc()}")
            return False

    setup.print_next_steps()
    return True


if __name__ == "__main__":
    try:
        success = asyncio.run(main())

        if success:
            print("\n🎉 Development environment setup completed successfully!")
            exit(0)
        else:
            print("\n❌ Development environment setup failed!")
            exit(1)
    except KeyboardInterrupt:
        print("\n⚠️  Setup cancelled by user")
        exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        exit(1)
