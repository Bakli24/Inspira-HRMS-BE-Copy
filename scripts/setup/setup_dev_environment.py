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
from datetime import datetime
from urllib.parse import urlparse

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.core.security import get_password_hash


class DevEnvironmentSetup:
    def __init__(self):
        self.settings = None
        self.db_engine = None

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

        prerequisites = [
            ("python3", "Python 3.11+"),
            ("uv", "UV Package Manager"),
            ("psql", "PostgreSQL Client"),
            ("pg_dump", "PostgreSQL Dump Tool"),
        ]

        missing = []
        for cmd, name in prerequisites:
            try:
                result = subprocess.run(
                    [cmd, "--version"], capture_output=True, text=True, timeout=10
                )
                if result.returncode == 0:
                    print(f"✅ {name}: Found")
                else:
                    print(f"❌ {name}: Not found")
                    missing.append(name)
            except (subprocess.TimeoutExpired, FileNotFoundError):
                print(f"❌ {name}: Not found")
                missing.append(name)

        if missing:
            print(f"\n❌ Missing prerequisites: {', '.join(missing)}")
            print("Please install missing tools and try again.")
            return False

        print("\n✅ All prerequisites found!")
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
        for var in required_env_vars:
            value = os.environ.get(var)
            if value and value != "change-me":
                print(f"✅ {var}: Available from environment")
                env_vars_available.append(var)
            else:
                missing_env_vars.append(var)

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
                    else:
                        print(f"✅ {var_name}: Configured")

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
        """Check if database server is accessible"""
        self.print_step(3, "Checking Database Connection")

        db_config = self.parse_database_url(self.settings.database_url)

        # Test PostgreSQL server connection
        test_cmd = [
            "psql",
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
            result = subprocess.run(test_cmd, capture_output=True, text=True, env=env, timeout=10)

            if result.returncode == 0:
                print("✅ PostgreSQL server connection successful")
                print(f"📊 Server info: {result.stdout.split()[1] if result.stdout else 'Unknown'}")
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

    def create_database_if_not_exists(self):
        """Create the project database if it doesn't exist"""
        self.print_step(4, "Setting Up Project Database")

        db_config = self.parse_database_url(self.settings.database_url)
        database_name = db_config["database"]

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

                # For development/UAT, ask if user wants to recreate the database (skip if running non-interactively)
                if self.settings.environment.lower() in ["development", "uat"]:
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
                ["uv", "run", "alembic", "upgrade", "head"],
                capture_output=True,
                text=True,
                timeout=120,
            )

            if result.returncode == 0:
                print("✅ Database migrations completed successfully")
                # Only show relevant output lines
                output_lines = [
                    line
                    for line in result.stdout.split("\n")
                    if line.strip() and not line.startswith("INFO")
                ]
                if output_lines:
                    print("📊 Migration output:")
                    for line in output_lines[:5]:  # Limit to first 5 lines
                        print(f"   {line}")
                return True
            else:
                print(f"❌ Database migrations failed: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            print("❌ Migration timeout")
            return False
        except Exception as e:
            print(f"❌ Migration error: {str(e)}")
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

                # Define comprehensive permissions
                permissions_data = [
                    # Employee Management Permissions
                    {
                        "name": "employee_read_self",
                        "display_name": "Read Own Profile",
                        "description": "View own employee profile",
                        "module": ModuleEnum.EMPLOYEE.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.SELF.value,
                    },
                    {
                        "name": "employee_write_self",
                        "display_name": "Update Own Profile",
                        "description": "Update own employee profile",
                        "module": ModuleEnum.EMPLOYEE.value,
                        "action": PermissionLevelEnum.READ_WRITE.value,
                        "scope": PermissionScopeEnum.SELF.value,
                    },
                    {
                        "name": "employee_read_team",
                        "display_name": "Read Team Employees",
                        "description": "View team member profiles",
                        "module": ModuleEnum.EMPLOYEE.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.TEAM.value,
                    },
                    {
                        "name": "employee_read_department",
                        "display_name": "Read Department Employees",
                        "description": "View department employee profiles",
                        "module": ModuleEnum.EMPLOYEE.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.DEPARTMENT.value,
                    },
                    {
                        "name": "employee_read_organization",
                        "display_name": "Read All Employees",
                        "description": "View all employee records",
                        "module": ModuleEnum.EMPLOYEE.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    {
                        "name": "employee_write_organization",
                        "display_name": "Manage All Employees",
                        "description": "Create, update employee records",
                        "module": ModuleEnum.EMPLOYEE.value,
                        "action": PermissionLevelEnum.READ_WRITE.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    {
                        "name": "employee_delete_organization",
                        "display_name": "Delete Employees",
                        "description": "Delete employee records",
                        "module": ModuleEnum.EMPLOYEE.value,
                        "action": PermissionLevelEnum.DELETE.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    # Leave Management Permissions
                    {
                        "name": "leaves_read_self",
                        "display_name": "View Own Leaves",
                        "description": "View own leave requests",
                        "module": ModuleEnum.LEAVES.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.SELF.value,
                    },
                    {
                        "name": "leaves_write_self",
                        "display_name": "Manage Own Leaves",
                        "description": "Create and manage own leave requests",
                        "module": ModuleEnum.LEAVES.value,
                        "action": PermissionLevelEnum.READ_WRITE.value,
                        "scope": PermissionScopeEnum.SELF.value,
                    },
                    {
                        "name": "leaves_read_team",
                        "display_name": "View Team Leaves",
                        "description": "View team member leave requests",
                        "module": ModuleEnum.LEAVES.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.TEAM.value,
                    },
                    {
                        "name": "leaves_approve_team",
                        "display_name": "Approve Team Leaves",
                        "description": "Approve team member leave requests",
                        "module": ModuleEnum.LEAVES.value,
                        "action": PermissionLevelEnum.APPROVE.value,
                        "scope": PermissionScopeEnum.TEAM.value,
                    },
                    {
                        "name": "leaves_read_department",
                        "display_name": "View Department Leaves",
                        "description": "View department leave requests",
                        "module": ModuleEnum.LEAVES.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.DEPARTMENT.value,
                    },
                    {
                        "name": "leaves_approve_department",
                        "display_name": "Approve Department Leaves",
                        "description": "Approve department leave requests",
                        "module": ModuleEnum.LEAVES.value,
                        "action": PermissionLevelEnum.APPROVE.value,
                        "scope": PermissionScopeEnum.DEPARTMENT.value,
                    },
                    {
                        "name": "leaves_read_organization",
                        "display_name": "View All Leaves",
                        "description": "View all leave requests",
                        "module": ModuleEnum.LEAVES.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    {
                        "name": "leaves_approve_organization",
                        "display_name": "Approve All Leaves",
                        "description": "Approve any leave request",
                        "module": ModuleEnum.LEAVES.value,
                        "action": PermissionLevelEnum.APPROVE.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    # Punch/Attendance Permissions
                    {
                        "name": "punch_read_self",
                        "display_name": "View Own Attendance",
                        "description": "View own punch records",
                        "module": ModuleEnum.PUNCH.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.SELF.value,
                    },
                    {
                        "name": "punch_write_self",
                        "display_name": "Manage Own Attendance",
                        "description": "Punch in/out for self",
                        "module": ModuleEnum.PUNCH.value,
                        "action": PermissionLevelEnum.READ_WRITE.value,
                        "scope": PermissionScopeEnum.SELF.value,
                    },
                    {
                        "name": "punch_read_team",
                        "display_name": "View Team Attendance",
                        "description": "View team attendance records",
                        "module": ModuleEnum.PUNCH.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.TEAM.value,
                    },
                    {
                        "name": "punch_read_department",
                        "display_name": "View Department Attendance",
                        "description": "View department attendance records",
                        "module": ModuleEnum.PUNCH.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.DEPARTMENT.value,
                    },
                    {
                        "name": "punch_read_organization",
                        "display_name": "View All Attendance",
                        "description": "View all attendance records",
                        "module": ModuleEnum.PUNCH.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    # Shift Management Permissions
                    {
                        "name": "shift_read_self",
                        "display_name": "View Own Shifts",
                        "description": "View own shift assignments",
                        "module": ModuleEnum.SHIFT.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.SELF.value,
                    },
                    {
                        "name": "shift_read_team",
                        "display_name": "View Team Shifts",
                        "description": "View team shift assignments",
                        "module": ModuleEnum.SHIFT.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.TEAM.value,
                    },
                    {
                        "name": "shift_write_team",
                        "display_name": "Manage Team Shifts",
                        "description": "Assign shifts to team members",
                        "module": ModuleEnum.SHIFT.value,
                        "action": PermissionLevelEnum.READ_WRITE.value,
                        "scope": PermissionScopeEnum.TEAM.value,
                    },
                    {
                        "name": "shift_read_department",
                        "display_name": "View Department Shifts",
                        "description": "View department shift assignments",
                        "module": ModuleEnum.SHIFT.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.DEPARTMENT.value,
                    },
                    {
                        "name": "shift_write_department",
                        "display_name": "Manage Department Shifts",
                        "description": "Assign shifts in department",
                        "module": ModuleEnum.SHIFT.value,
                        "action": PermissionLevelEnum.READ_WRITE.value,
                        "scope": PermissionScopeEnum.DEPARTMENT.value,
                    },
                    {
                        "name": "shift_read_organization",
                        "display_name": "View All Shifts",
                        "description": "View all shift assignments",
                        "module": ModuleEnum.SHIFT.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    {
                        "name": "shift_write_organization",
                        "display_name": "Manage All Shifts",
                        "description": "Assign any shifts",
                        "module": ModuleEnum.SHIFT.value,
                        "action": PermissionLevelEnum.READ_WRITE.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    # Reports Permissions
                    {
                        "name": "reports_read_team",
                        "display_name": "View Team Reports",
                        "description": "View team reports",
                        "module": ModuleEnum.REPORTS.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.TEAM.value,
                    },
                    {
                        "name": "reports_read_department",
                        "display_name": "View Department Reports",
                        "description": "View department reports",
                        "module": ModuleEnum.REPORTS.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.DEPARTMENT.value,
                    },
                    {
                        "name": "reports_read_organization",
                        "display_name": "View All Reports",
                        "description": "View all system reports",
                        "module": ModuleEnum.REPORTS.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    # System Administration
                    {
                        "name": "settings_read_organization",
                        "display_name": "View System Settings",
                        "description": "View system configuration",
                        "module": ModuleEnum.SETTINGS.value,
                        "action": PermissionLevelEnum.READ.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
                    },
                    {
                        "name": "settings_admin_organization",
                        "display_name": "System Administration",
                        "description": "Full system administration access",
                        "module": ModuleEnum.SETTINGS.value,
                        "action": PermissionLevelEnum.ADMIN.value,
                        "scope": PermissionScopeEnum.ORGANIZATION.value,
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
                                id, role_id, permission_id, is_granted, is_active,
                                created_at, updated_at
                            ) VALUES (
                                :id, :role_id, :permission_id, :is_granted, :is_active,
                                :created_at, :updated_at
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
                except EOFError:
                    admin_email = "admin@inspira.com"  # Default if non-interactive
                if not admin_email:
                    print("❌ Email is required")
                    return False

            if not admin_password:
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
                    try:
                        update_password = (
                            input("🔄 Update password for existing user? (y/N): ").strip().lower()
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
        self.print_step(10, "Verifying Setup")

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
        print("✨ Happy coding!")


async def main():
    """Main setup function"""
    setup = DevEnvironmentSetup()

    setup.print_header("HRMS Development Environment Setup")
    print("This script will set up your development environment for the HRMS project.")
    print("Please ensure you have configured your .env file before proceeding.")

    # Run setup steps
    steps = [
        (1, setup.check_prerequisites),
        (2, setup.check_environment_configuration),
        (3, setup.check_database_connection),
        (4, setup.create_database_if_not_exists),
        (5, setup.install_dependencies),
        (6, setup.run_database_migrations),
        (7, setup.create_default_roles),  # This is async
        (8, setup.seed_permissions),  # This is async
        (9, setup.create_superadmin_user),  # This is async
        (10, setup.verify_setup),
    ]

    for step_num, step_func in steps:
        try:
            # Handle async functions
            if step_func.__name__ in [
                "create_default_roles",
                "seed_permissions",
                "create_superadmin_user",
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
    success = asyncio.run(main())

    if success:
        print("\n🎉 Development environment setup completed successfully!")
        exit(0)
    else:
        print("\n❌ Development environment setup failed!")
        exit(1)
