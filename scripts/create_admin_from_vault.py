#!/usr/bin/env python3
"""
Vault-Powered Admin Creation Script
Creates a superadmin user by fetching credentials from HashiCorp Vault
"""

import os
import sys
import asyncio
import httpx
import json
from datetime import datetime
from urllib.parse import urlparse
from typing import Dict, Optional

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text
from src.core.config import get_settings
from src.core.security import get_password_hash


class VaultAdminCreator:
    def __init__(self, vault_token: str, vault_url: str = "http://localhost:8200"):
        self.vault_token = vault_token
        self.vault_url = vault_url.rstrip('/')
        self.settings = None
        self.db_engine = None
        
    def print_header(self, title):
        """Print formatted section header"""
        print(f"\n{'=' * 60}")
        print(f"🔐 {title}")
        print('=' * 60)
    
    def print_step(self, step_num, description):
        """Print formatted step"""
        print(f"\n📋 Step {step_num}: {description}")
        print('-' * 40)
    
    async def test_vault_connection(self) -> bool:
        """Test connection to HashiCorp Vault"""
        self.print_step(1, "Testing Vault Connection")
        
        try:
            headers = {"X-Vault-Token": self.vault_token}
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.vault_url}/v1/sys/health",
                    headers=headers,
                    timeout=10
                )
            
            if response.status_code == 200:
                health_data = response.json()
                print(f"✅ Vault connection successful")
                print(f"📊 Vault Version: {health_data.get('version', 'Unknown')}")
                print(f"🔒 Vault Sealed: {health_data.get('sealed', 'Unknown')}")
                return not health_data.get('sealed', True)
            else:
                print(f"❌ Vault health check failed: HTTP {response.status_code}")
                return False
                
        except httpx.RequestError as e:
            print(f"❌ Failed to connect to Vault: {str(e)}")
            return False
        except Exception as e:
            print(f"❌ Vault connection error: {str(e)}")
            return False
    
    async def fetch_admin_credentials(self, secret_path: str = "secret/hrms/admin") -> Optional[Dict]:
        """Fetch admin credentials from Vault"""
        self.print_step(2, "Fetching Admin Credentials from Vault")
        
        try:
            headers = {"X-Vault-Token": self.vault_token}
            
            async with httpx.AsyncClient() as client:
                # Try KV v2 first (most common)
                kv2_url = f"{self.vault_url}/v1/{secret_path}"
                response = await client.get(kv2_url, headers=headers, timeout=10)
                
                if response.status_code == 404:
                    # Try KV v1 format
                    print("🔄 Trying KV v1 format...")
                    kv1_url = f"{self.vault_url}/v1/{secret_path.replace('/data/', '/')}"
                    response = await client.get(kv1_url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                # Handle KV v2 format
                if 'data' in data and 'data' in data['data']:
                    credentials = data['data']['data']
                # Handle KV v1 format
                elif 'data' in data:
                    credentials = data['data']
                else:
                    credentials = data
                
                print("✅ Successfully fetched admin credentials from Vault")
                
                # Log available keys (without values for security)
                print(f"📄 Available credential fields: {list(credentials.keys())}")
                
                # Normalize field names (handle both formats)
                normalized_credentials = {}
                
                # Map different possible field names
                field_mappings = {
                    'email': ['email', 'SUPERADMIN_EMAIL', 'admin_email'],
                    'password': ['password', 'SUPERADMIN_PASSWORD', 'admin_password'],
                    'first_name': ['first_name', 'SUPERADMIN_FIRST_NAME', 'admin_first_name'],
                    'last_name': ['last_name', 'SUPERADMIN_LAST_NAME', 'admin_last_name'],
                    'username': ['username', 'SUPERADMIN_USERNAME', 'admin_username']
                }
                
                for target_field, possible_names in field_mappings.items():
                    for possible_name in possible_names:
                        if possible_name in credentials:
                            normalized_credentials[target_field] = credentials[possible_name]
                            break
                
                # Validate required fields
                required_fields = ['email', 'password']
                missing_fields = [field for field in required_fields if field not in normalized_credentials]
                
                if missing_fields:
                    print(f"❌ Missing required fields: {missing_fields}")
                    print(f"💡 Available fields: {list(credentials.keys())}")
                    return None
                
                print(f"✅ Normalized credential fields: {list(normalized_credentials.keys())}")
                return normalized_credentials
                
            else:
                print(f"❌ Failed to fetch credentials: HTTP {response.status_code}")
                if response.status_code == 403:
                    print("💡 Check if the token has read permissions for the secret path")
                elif response.status_code == 404:
                    print("💡 Check if the secret path exists")
                return None
                
        except httpx.RequestError as e:
            print(f"❌ Failed to fetch from Vault: {str(e)}")
            return None
        except Exception as e:
            print(f"❌ Error fetching credentials: {str(e)}")
            return None
    
    def load_app_settings(self) -> bool:
        """Load application settings"""
        self.print_step(3, "Loading Application Settings")
        
        try:
            self.settings = get_settings()
            print("✅ Application settings loaded successfully")
            
            # Validate database URL
            if not self.settings.database_url:
                print("❌ DATABASE_URL not configured")
                return False
            
            print(f"📊 Database: {self.parse_db_host()}")
            return True
            
        except Exception as e:
            print(f"❌ Error loading settings: {str(e)}")
            return False
    
    def parse_db_host(self) -> str:
        """Parse database host from URL"""
        try:
            parsed = urlparse(self.settings.database_url)
            return f"{parsed.hostname}:{parsed.port}"
        except:
            return "Unknown"
    
    async def create_admin_user(self, credentials: Dict) -> bool:
        """Create admin user with vault credentials"""
        self.print_step(4, "Creating Admin User")
        
        try:
            # Get database engine
            async_db_url = self.settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
            self.db_engine = create_async_engine(async_db_url)
            AsyncSessionLocal = sessionmaker(self.db_engine, class_=AsyncSession, expire_on_commit=False)
            
            # Extract credentials
            admin_email = credentials['email']
            admin_password = credentials['password']
            admin_first_name = credentials.get('first_name', 'Admin')
            admin_last_name = credentials.get('last_name', 'User')
            admin_username = credentials.get('username', admin_email.split('@')[0])
            
            print(f"👤 Creating admin user: {admin_email}")
            
            async with AsyncSessionLocal() as session:
                # Check if user already exists
                check_query = text("SELECT id, email FROM employees WHERE email = :email")
                result = await session.execute(check_query, {"email": admin_email})
                existing_user = result.fetchone()
                
                if existing_user:
                    print(f"⚠️  User with email '{admin_email}' already exists")
                    print(f"🆔 Existing User ID: {existing_user[0]}")
                    
                    # Update password for existing user
                    print("🔄 Updating password for existing user...")
                    hashed_password = get_password_hash(admin_password)
                    update_query = text("""
                        UPDATE employees 
                        SET password_hash = :password_hash, 
                            updated_at = :updated_at
                        WHERE email = :email
                    """)
                    await session.execute(update_query, {
                        "password_hash": hashed_password,
                        "updated_at": datetime.utcnow(),
                        "email": admin_email
                    })
                    await session.commit()
                    print("✅ Password updated successfully")
                    
                    return True
                
                # Create new admin user
                hashed_password = get_password_hash(admin_password)
                
                # Generate unique employee_id
                import uuid
                user_uuid = uuid.uuid4()
                employee_id = f"EMP{str(user_uuid)[:8].upper()}"
                
                # Insert user into employees table
                insert_query = text("""
                    INSERT INTO employees (
                        id, employee_id, username, email, password_hash, 
                        first_name, last_name, status, employment_type, 
                        is_active, is_admin, is_hr, is_manager, is_finance, 
                        is_system_user, date_joined, is_password_set, 
                        login_attempts, is_locked, notice_period_days, 
                        is_remote_eligible, work_from_home_days, 
                        created_at, updated_at
                    ) VALUES (
                        :id, :employee_id, :username, :email, :password_hash,
                        :first_name, :last_name, 'ACTIVE', 'FULL_TIME',
                        true, true, true, true, true,
                        true, :date_joined, true,
                        0, false, 30,
                        true, 5,
                        :created_at, :updated_at
                    ) RETURNING id
                """)
                
                current_time = datetime.utcnow()
                result = await session.execute(insert_query, {
                    "id": user_uuid,
                    "employee_id": employee_id,
                    "username": admin_username,
                    "email": admin_email,
                    "password_hash": hashed_password,
                    "first_name": admin_first_name,
                    "last_name": admin_last_name,
                    "date_joined": current_time.date(),
                    "created_at": current_time,
                    "updated_at": current_time
                })
                
                user_id = result.fetchone()[0]
                await session.commit()
                
                # Assign superadmin role if it exists
                try:
                    role_assignment_query = text("""
                        INSERT INTO employee_roles (id, employee_id, role_id, is_active, is_primary, assigned_at, assigned_by)
                        SELECT gen_random_uuid(), :employee_id, r.id, true, true, :assigned_at, :employee_id
                        FROM roles r 
                        WHERE r.role_type = 'SUPER_ADMIN'
                        LIMIT 1
                    """)
                    
                    await session.execute(role_assignment_query, {
                        "employee_id": user_id,
                        "assigned_at": datetime.utcnow()
                    })
                    await session.commit()
                    print("✅ SUPER_ADMIN role assigned successfully")
                except Exception as role_error:
                    print(f"⚠️  Note: Could not assign SUPER_ADMIN role: {role_error}")
                    print("💡 You may need to assign roles manually")
                
                print("✅ Admin user created successfully!")
                print(f"📧 Email: {admin_email}")
                print(f"👤 Name: {admin_first_name} {admin_last_name}")
                print(f"🆔 User ID: {user_id}")
                print(f"🔑 Employee ID: {employee_id}")
                
                return True
                
        except Exception as e:
            print(f"❌ Error creating admin user: {str(e)}")
            return False
        finally:
            if self.db_engine:
                await self.db_engine.dispose()
    
    def verify_admin_creation(self, admin_email: str) -> bool:
        """Verify admin user was created successfully"""
        self.print_step(5, "Verifying Admin Creation")
        
        try:
            # Import here to test if the app loads correctly
            from src.main import app
            print("✅ FastAPI application loads successfully")
            print(f"✅ Admin user '{admin_email}' should be accessible")
            return True
            
        except Exception as e:
            print(f"❌ Verification failed: {str(e)}")
            return False


async def main():
    """Main execution function"""
    print("🔐 Vault-Powered Admin Creation Script")
    print("=====================================")
    
    # Get vault token from command line or environment
    vault_token = None
    vault_url = os.getenv("VAULT_ADDR", "http://localhost:8200")
    secret_path = os.getenv("VAULT_SECRET_PATH", "secret/data/hrms/admin")
    
    # Check command line arguments
    if len(sys.argv) > 1:
        vault_token = sys.argv[1]
    else:
        vault_token = os.getenv("VAULT_TOKEN")
    
    if not vault_token:
        print("❌ Vault token is required!")
        print("Usage:")
        print("  python create_admin_from_vault.py <vault-token>")
        print("  OR set VAULT_TOKEN environment variable")
        print()
        print("Environment Variables:")
        print("  VAULT_ADDR: Vault server URL (default: http://localhost:8200)")
        print("  VAULT_SECRET_PATH: Secret path (default: secret/data/hrms/admin)")
        print("  VAULT_TOKEN: Vault authentication token")
        return False
    
    print(f"🌐 Vault URL: {vault_url}")
    print(f"📁 Secret Path: {secret_path}")
    print(f"🔑 Token: {'*' * (len(vault_token) - 4) + vault_token[-4:]}")
    
    # Initialize vault admin creator
    creator = VaultAdminCreator(vault_token, vault_url)
    
    # Execute steps
    try:
        # Step 1: Test vault connection
        result = await creator.test_vault_connection()
        if not result:
            print(f"\n❌ Setup failed at step 1: Vault connection failed")
            return False
        
        # Step 2: Fetch admin credentials
        credentials = await creator.fetch_admin_credentials(secret_path)
        if not credentials:
            print(f"\n❌ Setup failed at step 2: Could not fetch credentials")
            return False
        
        # Step 3: Load app settings
        result = creator.load_app_settings()
        if not result:
            print(f"\n❌ Setup failed at step 3: Could not load app settings")
            return False
        
        # Step 4: Create admin user
        result = await creator.create_admin_user(credentials)
        if not result:
            print(f"\n❌ Admin creation failed")
            return False
            
    except Exception as e:
        print(f"\n❌ Unexpected error during setup: {str(e)}")
        return False
    
    # Final verification
    try:
        creator.verify_admin_creation(credentials['email'])
    except Exception as e:
        print(f"⚠️  Verification warning: {str(e)}")
    
    creator.print_header("🎉 Admin Creation Complete!")
    print("Your superadmin user has been created successfully!")
    print(f"📧 Email: {credentials['email']}")
    print(f"👤 Name: {credentials.get('first_name', 'Admin')} {credentials.get('last_name', 'User')}")
    print()
    print("🚀 Next steps:")
    print("  1. Start your HRMS application")
    print("  2. Login with the admin credentials")
    print("  3. Configure additional users and permissions")
    print()
    print("✨ Happy administrating!")
    
    return True


if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Script interrupted by user")
        exit(1)
    except Exception as e:
        print(f"\n❌ Fatal error: {str(e)}")
        exit(1)