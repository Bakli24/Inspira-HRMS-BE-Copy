#!/usr/bin/env python3
"""
User Management Helper Script
Comprehensive script for user management tasks including password setting, user creation, and role assignment
"""

import asyncio
import sys
import os
import bcrypt
import argparse
from datetime import datetime, date
from uuid import uuid4
from typing import Optional, List

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, text, func
from src.core.config import get_settings
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role
from src.core.enums import EmployeeStatusEnum, EmploymentTypeEnum, GenderEnum, MaritalStatusEnum

settings = get_settings()

class UserManager:
    def __init__(self):
        async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
        self.engine = create_async_engine(async_db_url)
        self.AsyncSessionLocal = sessionmaker(self.engine, class_=AsyncSession, expire_on_commit=False)
    
    async def set_password(self, email: str, password: str) -> bool:
        """Set password for an existing user"""
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        
        async with self.AsyncSessionLocal() as session:
            result = await session.execute(
                select(Employee).where(Employee.email == email)
            )
            employee = result.scalar_one_or_none()
            
            if not employee:
                print(f"❌ User {email} not found")
                return False
            
            employee.password_hash = password_hash
            employee.is_password_set = True
            employee.password_reset_token = None
            employee.password_reset_expires = None
            
            await session.commit()
            print(f"🔐 Password updated for {employee.first_name} {employee.last_name} ({email})")
            return True
    
    async def create_user(self, email: str, password: str, first_name: str, last_name: str, 
                         role_name: str = "employee", **kwargs) -> bool:
        """Create a new user with specified details"""
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        
        async with self.AsyncSessionLocal() as session:
            # Check if user already exists
            existing = await session.execute(
                select(Employee).where(Employee.email == email)
            )
            if existing.scalar_one_or_none():
                print(f"⚠️  User {email} already exists")
                return False
            
            # Generate username from email if not provided
            username = kwargs.get('username', email.split('@')[0])
            
            # Create employee
            employee = Employee(
                employee_id=kwargs.get('employee_id', f"USR{str(uuid4())[:8].upper()}"),
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                title=kwargs.get('title', "Ms." if first_name.lower().endswith('a') else "Mr."),
                phone=kwargs.get('phone', "+1-555-0000"),
                mobile=kwargs.get('mobile', "+1-555-0001"),
                country=kwargs.get('country', "Unknown"),
                date_of_birth=kwargs.get('date_of_birth', date(1990, 1, 1)),
                gender=kwargs.get('gender', GenderEnum.FEMALE if first_name.lower().endswith('a') else GenderEnum.MALE),
                marital_status=kwargs.get('marital_status', MaritalStatusEnum.SINGLE),
                nationality=kwargs.get('nationality', "Unknown"),
                employment_type=kwargs.get('employment_type', EmploymentTypeEnum.FULL_TIME),
                password_hash=password_hash,
                is_password_set=True,
                is_system_user=kwargs.get('is_system_user', False),
                is_active=True,
                status=EmployeeStatusEnum.ACTIVE,
                date_joined=date.today(),
                emergency_contact_name=kwargs.get('emergency_contact_name', f"{first_name} Emergency Contact"),
                emergency_contact_phone=kwargs.get('emergency_contact_phone', "+1-555-0000"),
                emergency_contact_relation=kwargs.get('emergency_contact_relation', "Family")
            )
            
            session.add(employee)
            await session.flush()
            
            # Assign role
            if role_name:
                role_result = await session.execute(
                    select(Role).where(Role.name == role_name, Role.is_active == True)
                )
                role = role_result.scalar_one_or_none()
                
                if role:
                    await session.execute(
                        text("""
                            INSERT INTO employee_roles (id, employee_id, role_id, is_active, effective_from, assigned_at)
                            VALUES (:id, :employee_id, :role_id, :is_active, :effective_from, :assigned_at)
                        """),
                        {
                            "id": uuid4(),
                            "employee_id": employee.id,
                            "role_id": role.id,
                            "is_active": True,
                            "effective_from": datetime.utcnow(),
                            "assigned_at": datetime.utcnow(),
                        }
                    )
                    print(f"👤 Assigned role '{role_name}' to {email}")
            
            await session.commit()
            print(f"✅ Created user: {first_name} {last_name} ({email})")
            return True
    
    async def reset_password(self, email: str, new_password: str = "Inspira@123") -> bool:
        """Reset password for a user"""
        return await self.set_password(email, new_password)
    
    async def list_users(self, limit: int = 10, role_filter: Optional[str] = None) -> None:
        """List users in the system"""
        async with self.AsyncSessionLocal() as session:
            query = select(Employee).where(Employee.is_active == True)
            
            if role_filter:
                query = query.join(EmployeeRole).join(Role).where(Role.name == role_filter)
            
            query = query.limit(limit).order_by(Employee.first_name)
            
            result = await session.execute(query)
            employees = result.scalars().all()
            
            print(f"👥 Users in system (showing {len(employees)} of max {limit}):")
            print("=" * 60)
            
            for emp in employees:
                print(f"📧 {emp.email}")
                print(f"   👤 {emp.first_name} {emp.last_name} (ID: {emp.employee_id})")
                print(f"   🔐 Password set: {'✅' if emp.is_password_set else '❌'}")
                print(f"   📅 Joined: {emp.date_joined}")
                print("-" * 30)
    
    async def verify_login(self, email: str, password: str) -> bool:
        """Verify if user can login with given credentials"""
        async with self.AsyncSessionLocal() as session:
            result = await session.execute(
                select(Employee).where(Employee.email == email, Employee.is_active == True)
            )
            employee = result.scalar_one_or_none()
            
            if not employee:
                print(f"❌ User {email} not found or inactive")
                return False
            
            if not employee.is_password_set or not employee.password_hash:
                print(f"❌ No password set for {email}")
                return False
            
            if bcrypt.checkpw(password.encode(), employee.password_hash.encode()):
                print(f"✅ Login successful for {employee.first_name} {employee.last_name}")
                return True
            else:
                print(f"❌ Invalid password for {email}")
                return False
    
    async def get_user_roles(self, email: str) -> List[str]:
        """Get roles for a user"""
        async with self.AsyncSessionLocal() as session:
            result = await session.execute(
                select(Role.name, Role.display_name)
                .select_from(Employee)
                .join(EmployeeRole, Employee.id == EmployeeRole.employee_id)
                .join(Role, EmployeeRole.role_id == Role.id)
                .where(Employee.email == email, EmployeeRole.is_active == True)
            )
            
            roles = result.all()
            if roles:
                print(f"👤 Roles for {email}:")
                for role_name, display_name in roles:
                    print(f"   - {display_name} ({role_name})")
            else:
                print(f"❌ No roles found for {email}")
            
            return [role[0] for role in roles]

async def main():
    parser = argparse.ArgumentParser(description="User Management Helper Script")
    parser.add_argument("action", choices=["set-password", "create-user", "reset-password", 
                                          "list-users", "verify-login", "get-roles"],
                       help="Action to perform")
    parser.add_argument("--email", required=True, help="User email address")
    parser.add_argument("--password", default="Inspira@123", help="Password (default: Inspira@123)")
    parser.add_argument("--first-name", help="First name (for create-user)")
    parser.add_argument("--last-name", help="Last name (for create-user)")
    parser.add_argument("--role", default="employee", help="Role name (for create-user)")
    parser.add_argument("--limit", type=int, default=10, help="Limit for list-users")
    
    args = parser.parse_args()
    
    manager = UserManager()
    
    if args.action == "set-password":
        await manager.set_password(args.email, args.password)
    
    elif args.action == "create-user":
        if not args.first_name or not args.last_name:
            print("❌ --first-name and --last-name are required for create-user")
            return
        await manager.create_user(args.email, args.password, args.first_name, args.last_name, args.role)
    
    elif args.action == "reset-password":
        await manager.reset_password(args.email, args.password)
    
    elif args.action == "list-users":
        await manager.list_users(args.limit)
    
    elif args.action == "verify-login":
        await manager.verify_login(args.email, args.password)
    
    elif args.action == "get-roles":
        await manager.get_user_roles(args.email)

if __name__ == "__main__":
    if len(sys.argv) == 1:
        print("🔧 User Management Helper Script")
        print("=" * 40)
        print("\nUsage examples:")
        print("  # Set password for existing user")
        print("  python user_management.py set-password --email pooja.agarwal@testcompany.com --password 'Inspira@123'")
        print("\n  # Create new user")
        print("  python user_management.py create-user --email new@example.com --first-name John --last-name Doe --role employee")
        print("\n  # Reset password")
        print("  python user_management.py reset-password --email user@example.com")
        print("\n  # List users")
        print("  python user_management.py list-users --email dummy@example.com --limit 20")
        print("\n  # Verify login")
        print("  python user_management.py verify-login --email user@example.com --password 'password123'")
        print("\n  # Get user roles")
        print("  python user_management.py get-roles --email user@example.com")
        print()
    else:
        asyncio.run(main())