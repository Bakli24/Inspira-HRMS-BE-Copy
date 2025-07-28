#!/usr/bin/env python3
"""
Development Environment Setup Script - Windows Compatible
Checks and sets up the development environment for the HRMS project on Windows
"""

import os
import sys
import subprocess
import asyncio
import getpass
import platform
import shutil
from datetime import datetime
from urllib.parse import urlparse
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
from src.core.config import get_settings
from src.core.security import get_password_hash

class WindowsDevEnvironmentSetup:
    def __init__(self):
        self.settings = None
        self.db_engine = None
        self.is_windows = platform.system().lower() == 'windows'
        self.is_wsl = self._check_wsl()
        
    def _check_wsl(self):
        """Check if running in WSL (Windows Subsystem for Linux)"""
        try:
            with open('/proc/version', 'r') as f:
                version_info = f.read().lower()
                return 'microsoft' in version_info or 'wsl' in version_info
        except (FileNotFoundError, PermissionError):
            return False
    
    def _get_executable_name(self, base_name):
        """Get the correct executable name for the platform"""
        if self.is_windows and not self.is_wsl:
            # Common Windows executable extensions
            extensions = ['.exe', '.cmd', '.bat']
            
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
            kwargs.setdefault('shell', True)
        
        return subprocess.run(cmd, **kwargs)
    
    def print_header(self, title):
        """Print formatted section header"""
        print(f"\n{'=' * 60}")
        print(f"🚀 {title}")
        print('=' * 60)
    
    def print_step(self, step_num, description):
        """Print formatted step"""
        print(f"\n📋 Step {step_num}: {description}")
        print('-' * 40)
    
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
                ('python', 'Python 3.11+'),
                ('uv', 'UV Package Manager'),
            ]
            optional_prerequisites = [
                ('psql', 'PostgreSQL Client'),
                ('pg_dump', 'PostgreSQL Dump Tool'),
            ]
        else:
            # Unix-like prerequisites (WSL, Linux, macOS)
            core_prerequisites = [
                ('python3', 'Python 3.11+'),
                ('uv', 'UV Package Manager'),
            ]
            optional_prerequisites = [
                ('psql', 'PostgreSQL Client'),
                ('pg_dump', 'PostgreSQL Dump Tool'),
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
                    result = self._run_command([executable, '--version'], 
                                             capture_output=True, 
                                             text=True, 
                                             timeout=10)
                    if result.returncode == 0:
                        print(f"✅ {name}: Found ({executable})")
                        available.append((name, executable))
                        continue
                
                # If version check failed, try help command
                result = self._run_command([executable, '--help'], 
                                         capture_output=True, 
                                         text=True, 
                                         timeout=10)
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
                    result = self._run_command([executable, '--version'], 
                                             capture_output=True, 
                                             text=True, 
                                             timeout=10)
                    if result.returncode == 0:
                        print(f"✅ {name}: Found ({executable})")
                        available.append((name, executable))
                        continue
                
                # If version check failed, try help command
                result = self._run_command([executable, '--help'], 
                                         capture_output=True, 
                                         text=True, 
                                         timeout=10)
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
            print("💡 These are optional and won't prevent development, but some database management features may be limited.")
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
            r"C:\PostgreSQL\*\bin"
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
            git_result = self._run_command(['git', '--version'], 
                                         capture_output=True, 
                                         text=True, 
                                         timeout=5)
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
        
        env_path = Path('.env')
        if not env_path.exists():
            print(f"❌ .env file not found!")
            print("Please copy .env.example to .env and configure it.")
            
            # Try to copy .env.example if it exists
            example_path = Path('.env.example')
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
                'DATABASE_URL': self.settings.database_url,
                'SECRET_KEY': self.settings.secret_key,
            }
            
            missing_vars = []
            for var_name, var_value in critical_vars.items():
                if not var_value or var_value == 'change-me':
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
        print('SECRET_KEY: Generate with: python -c "import secrets; print(secrets.token_urlsafe(32))"')
        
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
            'host': parsed.hostname or 'localhost',
            'port': str(parsed.port or 5432),
            'username': parsed.username or '',
            'password': parsed.password or '',
            'database': parsed.path.lstrip('/') if parsed.path else ''
        }
    
    def check_database_connection(self):
        """Check if database server is accessible"""
        self.print_step(3, "Checking Database Connection")
        
        db_config = self.parse_database_url(self.settings.database_url)
        
        # Determine the correct psql executable
        psql_cmd = self._get_executable_name('psql')
        
        # If psql is not in PATH, try to find it in common Windows locations
        if self.is_windows and not self.is_wsl and not shutil.which(psql_cmd):
            postgres_paths = [
                r"C:\Program Files\PostgreSQL\*\bin\psql.exe",
                r"C:\Program Files (x86)\PostgreSQL\*\bin\psql.exe",
                r"C:\PostgreSQL\*\bin\psql.exe"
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
            '-h', db_config['host'],
            '-p', db_config['port'],
            '-U', db_config['username'],
            '-d', 'postgres',  # Connect to default database
            '-c', 'SELECT version();'
        ]
        
        env = os.environ.copy()
        if db_config['password']:
            env['PGPASSWORD'] = db_config['password']
        
        try:
            result = self._run_command(test_cmd, 
                                     capture_output=True, 
                                     text=True, 
                                     env=env, 
                                     timeout=15)
            
            if result.returncode == 0:
                print("✅ PostgreSQL server connection successful")
                # Extract version info more robustly
                version_line = result.stdout.split('\n')[0] if result.stdout else 'Unknown'
                print(f"📊 Server info: {version_line}")
                return True
            else:
                print("❌ PostgreSQL server connection failed")
                print(f"Error: {result.stderr}")
                self._print_database_troubleshooting()
                
                # Ask user if they want to continue without database connection test
                try:
                    continue_setup = input("🤔 Continue setup without database connection test? (y/N): ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    continue_setup = 'y'  # Default to yes for non-interactive
                
                if continue_setup == 'y':
                    print("⚠️  Continuing setup. Database connection will be tested during application startup.")
                    return True
                else:
                    return False
                
        except subprocess.TimeoutExpired:
            print("❌ Database connection timeout")
            self._print_database_troubleshooting()
            
            # Ask user if they want to continue
            try:
                continue_setup = input("🤔 Continue setup despite connection timeout? (y/N): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                continue_setup = 'y'  # Default to yes for non-interactive
            
            if continue_setup == 'y':
                print("⚠️  Continuing setup. Database connection will be tested during application startup.")
                return True
            else:
                return False
        except Exception as e:
            print(f"❌ Database connection error: {str(e)}")
            self._print_database_troubleshooting()
            
            # Ask user if they want to continue
            try:
                continue_setup = input("🤔 Continue setup despite connection error? (y/N): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                continue_setup = 'y'  # Default to yes for non-interactive
            
            if continue_setup == 'y':
                print("⚠️  Continuing setup. Database connection will be tested during application startup.")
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
        database_name = db_config['database']
        
        psql_cmd = self._get_executable_name('psql')
        
        # If psql is not in PATH, try to find it in common Windows locations
        if self.is_windows and not self.is_wsl and not shutil.which(psql_cmd):
            postgres_paths = [
                r"C:\Program Files\PostgreSQL\*\bin\psql.exe",
                r"C:\Program Files (x86)\PostgreSQL\*\bin\psql.exe",
                r"C:\PostgreSQL\*\bin\psql.exe"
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
            '-h', db_config['host'],
            '-p', db_config['port'],
            '-U', db_config['username'],
            '-d', 'postgres',
            '-tAc', f"SELECT 1 FROM pg_database WHERE datname='{database_name}'"
        ]
        
        env = os.environ.copy()
        if db_config['password']:
            env['PGPASSWORD'] = db_config['password']
        
        try:
            result = self._run_command(check_cmd, capture_output=True, text=True, env=env)
            
            if result.stdout.strip() == '1':
                print(f"✅ Database '{database_name}' already exists")
                
                # For development, ask if user wants to recreate the database
                if self.settings.environment == 'development':
                    try:
                        recreate = input("🔄 Recreate database for clean setup? (y/N): ").strip().lower()
                    except (EOFError, KeyboardInterrupt):
                        recreate = 'n'  # Default to no if running non-interactively
                    
                    if recreate == 'y':
                        print(f"🗑️  Dropping and recreating database '{database_name}'...")
                        
                        # Force close connections first
                        close_connections_cmd = [
                            psql_cmd,
                            '-h', db_config['host'],
                            '-p', db_config['port'],
                            '-U', db_config['username'],
                            '-d', 'postgres',
                            '-c', f"""
                                SELECT pg_terminate_backend(pg_stat_activity.pid)
                                FROM pg_stat_activity
                                WHERE pg_stat_activity.datname = '{database_name}'
                                  AND pid <> pg_backend_pid();
                            """
                        ]
                        
                        # Drop database
                        drop_cmd = [
                            psql_cmd,
                            '-h', db_config['host'],
                            '-p', db_config['port'],
                            '-U', db_config['username'],
                            '-d', 'postgres',
                            '-c', f'DROP DATABASE IF EXISTS "{database_name}";'
                        ]
                        
                        # Close connections
                        self._run_command(close_connections_cmd, capture_output=True, text=True, env=env)
                        
                        # Drop database
                        result = self._run_command(drop_cmd, capture_output=True, text=True, env=env)
                        if result.returncode != 0:
                            print(f"⚠️  Warning: Could not drop database: {result.stderr}")
                        
                        # Create database
                        create_cmd = [
                            psql_cmd,
                            '-h', db_config['host'],
                            '-p', db_config['port'],
                            '-U', db_config['username'],
                            '-d', 'postgres',
                            '-c', f'CREATE DATABASE "{database_name}";'
                        ]
                        
                        result = self._run_command(create_cmd, capture_output=True, text=True, env=env)
                        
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
                    '-h', db_config['host'],
                    '-p', db_config['port'],
                    '-U', db_config['username'],
                    '-d', 'postgres',
                    '-c', f'CREATE DATABASE "{database_name}";'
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
                        continue_setup = input("🤔 Continue setup without database creation? (y/N): ").strip().lower()
                    except (EOFError, KeyboardInterrupt):
                        continue_setup = 'y'  # Default to yes for non-interactive
                    
                    return continue_setup == 'y'
                    
        except Exception as e:
            print(f"❌ Database setup error: {str(e)}")
            print("⚠️  Database creation failed. You may need to create it manually.")
            print(f"📝 Manual command: CREATE DATABASE {database_name};")
            
            try:
                continue_setup = input("🤔 Continue setup without database creation? (y/N): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                continue_setup = 'y'  # Default to yes for non-interactive
            
            return continue_setup == 'y'
    
    def install_dependencies(self):
        """Install Python dependencies using uv"""
        self.print_step(5, "Installing Dependencies")
        
        uv_cmd = self._get_executable_name('uv')
        
        try:
            print("📦 Installing Python dependencies...")
            
            # Check if uv.lock exists for faster installation
            if Path('uv.lock').exists():
                print("🔒 Using locked dependencies for faster installation...")
            
            result = self._run_command([uv_cmd, 'sync'], 
                                     capture_output=True, 
                                     text=True, 
                                     timeout=300)
            
            if result.returncode == 0:
                print("✅ Dependencies installed successfully")
                
                # Show some useful output
                if result.stdout:
                    lines = result.stdout.split('\n')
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
        
        uv_cmd = self._get_executable_name('uv')
        
        # Check which alembic.ini file to use
        alembic_config = 'alembic.ini'
        if not os.path.exists(alembic_config) or os.path.getsize(alembic_config) < 100:
            # If the root alembic.ini is just a reference, use the config version
            config_alembic = 'config/alembic.ini'
            if os.path.exists(config_alembic):
                print(f"🔍 Using Alembic config: {config_alembic}")
                alembic_config = config_alembic
        
        try:
            print("🔄 Running database migrations...")
            
            # Set environment variables for better Windows compatibility
            env = os.environ.copy()
            env['PYTHONIOENCODING'] = 'utf-8'
            if self.is_windows and not self.is_wsl:
                env['PYTHONUTF8'] = '1'
            
            # Use the correct config file
            result = self._run_command([uv_cmd, 'run', 'alembic', '-c', alembic_config, 'upgrade', 'head'], 
                                     capture_output=True, 
                                     text=True, 
                                     timeout=120,
                                     env=env)
            
            if result.returncode == 0:
                print("✅ Database migrations completed successfully")
                
                # Show relevant migration output (filter out unicode issues)
                if result.stdout:
                    output_lines = [line for line in result.stdout.split('\n') 
                                  if line.strip() and 'INFO' not in line]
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
                if ('UnicodeEncodeError' in result.stderr and 
                    'Running upgrade' in result.stderr and 
                    'Initial database schema creation' in result.stderr):
                    print("✅ Database migrations completed successfully (despite Unicode display issue)")
                    print("💡 Note: Some migration messages had display issues but the migration succeeded")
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
                    continue_setup = input("🤔 Continue setup without running migrations? (y/N): ").strip().lower()
                except (EOFError, KeyboardInterrupt):
                    continue_setup = 'y'  # Default to yes for non-interactive
                
                if continue_setup == 'y':
                    print("⚠️  Continuing setup. You can run migrations manually later.")
                    print(f"📝 Manual command: uv run alembic -c {alembic_config} upgrade head")
                    return True
                else:
                    return False
                
        except subprocess.TimeoutExpired:
            print("❌ Migration timeout (>2 minutes)")
            
            try:
                continue_setup = input("🤔 Continue setup despite migration timeout? (y/N): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                continue_setup = 'y'  # Default to yes for non-interactive
            
            if continue_setup == 'y':
                print("⚠️  Continuing setup. You can run migrations manually later.")
                return True
            else:
                return False
        except Exception as e:
            print(f"❌ Migration error: {str(e)}")
            
            try:
                continue_setup = input("🤔 Continue setup despite migration error? (y/N): ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                continue_setup = 'y'  # Default to yes for non-interactive
            
            if continue_setup == 'y':
                print("⚠️  Continuing setup. You can run migrations manually later.")
                return True
            else:
                return False
    
    async def create_default_roles(self):
        """Create default system roles"""
        self.print_step(7, "Creating Default System Roles")
        
        try:
            # Get database engine
            async_db_url = self.settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
            self.db_engine = create_async_engine(async_db_url)
            AsyncSessionLocal = sessionmaker(self.db_engine, class_=AsyncSession, expire_on_commit=False)
            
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
                        "updated_at": current_time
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
                        "updated_at": current_time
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
                        "updated_at": current_time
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
                        "updated_at": current_time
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
                        "updated_at": current_time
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
                        "updated_at": current_time
                    }
                ]
                
                # Insert roles
                for role_data in default_roles:
                    insert_query = text("""
                        INSERT INTO roles (
                            id, name, display_name, description, role_type, 
                            is_active, is_system_role, created_at, updated_at
                        ) VALUES (
                            :id, :name, :display_name, :description, :role_type,
                            :is_active, :is_system_role, :created_at, :updated_at
                        )
                    """)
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
                batch_content = '''@echo off
echo Starting HRMS Development Server...
echo.
echo Access URLs:
echo   API: http://localhost:8000
echo   Docs: http://localhost:8000/docs  
echo   Admin: http://localhost:8000/admin
echo.
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
pause'''
                
                with open('start_dev.bat', 'w') as f:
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
    setup = WindowsDevEnvironmentSetup()
    
    setup.print_header("HRMS Development Environment Setup (Windows Compatible)")
    print("This script will set up your development environment for the HRMS project.")
    print("It works on Windows, WSL, Linux, and macOS.")
    print("Please ensure you have configured your .env file before proceeding.")
    
    # Run setup steps - simplified version for core functionality
    steps = [
        (1, setup.check_prerequisites),
        (2, setup.check_env_file),
        (3, setup.check_database_connection),
        (4, setup.create_database_if_not_exists),
        (5, setup.install_dependencies),
        (6, setup.run_database_migrations),
        (7, setup.create_default_roles),  # This is async
    ]
    
    for step_num, step_func in steps:
        try:
            # Handle async functions
            if step_func.__name__ in ['create_default_roles']:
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
