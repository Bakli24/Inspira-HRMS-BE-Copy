#!/usr/bin/env python3
"""
Create Superuser Script for Inspira HRMS

This script creates a superuser (admin) account with full system permissions.
It can be run interactively or with command line arguments.

Usage:
    # Interactive mode
    python scripts/create_superuser.py

    # Non-interactive mode
    python scripts/create_superuser.py --email admin@company.com --username admin --password SecurePassword123 --full-name "System Administrator"
"""

import asyncio
import sys
import os
from pathlib import Path
import argparse
from getpass import getpass
from datetime import datetime, date

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from passlib.context import CryptContext

from src.db.database import get_async_session, engine
from src.models.rbac import User, Role, UserRole, Department, AuditLog
from src.models.employee import Employee
from src.core.enums import UserStatusEnum, RoleTypeEnum, EmployeeStatusEnum, EmploymentTypeEnum, AuditActionEnum


# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    return pwd_context.hash(password)


def validate_email(email: str) -> bool:
    """Basic email validation"""
    import re
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None


def validate_password(password: str) -> tuple[bool, str]:
    """Validate password strength"""
    if len(password) < 8:
        return False, "Password must be at least 8 characters long"
    
    if not any(c.isupper() for c in password):
        return False, "Password must contain at least one uppercase letter"
    
    if not any(c.islower() for c in password):
        return False, "Password must contain at least one lowercase letter"
    
    if not any(c.isdigit() for c in password):
        return False, "Password must contain at least one digit"
    
    return True, "Password is valid"


async def check_user_exists(session: AsyncSession, email: str, username: str) -> tuple[bool, str]:
    """Check if user already exists"""
    # Check by email in Employee table
    employee_result = await session.execute(
        select(Employee).where(Employee.email == email)
    )
    employee = employee_result.scalar_one_or_none()
    
    if employee:
        return True, f"Employee with email {email} already exists"
    
    # Check by username in Employee table
    employee_result = await session.execute(
        select(Employee).where(Employee.username == username)
    )
    employee = employee_result.scalar_one_or_none()
    
    if employee:
        return True, f"Employee with username {username} already exists"
    
    # Check in legacy User table (RBAC)
    user_result = await session.execute(
        select(User).where((User.email == email) | (User.username == username))
    )
    user = user_result.scalar_one_or_none()
    
    if user:
        return True, f"User with email/username already exists in RBAC system"
    
    return False, ""


async def get_or_create_superadmin_role(session: AsyncSession) -> Role:
    """Get or create the SUPER_ADMIN role"""
    result = await session.execute(
        select(Role).where(Role.role_type == RoleTypeEnum.SUPER_ADMIN)
    )
    role = result.scalar_one_or_none()
    
    if not role:
        print("Creating SUPER_ADMIN role...")
        role = Role(
            name="super_admin",
            display_name="Super Administrator",
            description="Full system access with all permissions",
            role_type=RoleTypeEnum.SUPER_ADMIN,
            is_system_role=True,
            is_active=True,
        )
        session.add(role)
        await session.flush()  # Get the ID
        print(f"✓ Created SUPER_ADMIN role with ID: {role.id}")
    
    return role


async def generate_employee_id(session: AsyncSession) -> str:
    """Generate a unique employee ID"""
    # Get the count of existing employees
    result = await session.execute(select(Employee))
    count = len(result.scalars().all())
    
    # Generate ID in format: EMP001, EMP002, etc.
    employee_id = f"EMP{(count + 1):03d}"
    
    # Ensure it's unique
    while True:
        result = await session.execute(
            select(Employee).where(Employee.employee_id == employee_id)
        )
        if not result.scalar_one_or_none():
            break
        count += 1
        employee_id = f"EMP{count:03d}"
    
    return employee_id


async def create_superuser(
    email: str,
    username: str, 
    password: str,
    full_name: str,
    employee_id: str = None
) -> None:
    """Create a superuser account"""
    
    async with AsyncSession(engine) as session:
        try:
            # Check if user already exists
            exists, message = await check_user_exists(session, email, username)
            if exists:
                print(f"❌ Error: {message}")
                return
            
            # Generate employee ID if not provided
            if not employee_id:
                employee_id = await generate_employee_id(session)
            
            # Hash password
            password_hash = hash_password(password)
            
            # Split full name
            name_parts = full_name.strip().split()
            if len(name_parts) == 1:
                first_name = name_parts[0]
                last_name = "Admin"
            else:
                first_name = name_parts[0]
                last_name = " ".join(name_parts[1:])
            
            print(f"Creating superuser employee...")
            
            # Create Employee record
            employee = Employee(
                employee_id=employee_id,
                first_name=first_name,
                last_name=last_name,
                email=email,
                username=username,
                password_hash=password_hash,
                is_password_set=True,
                date_joined=date.today(),
                employment_type=EmploymentTypeEnum.FULL_TIME,
                status=EmployeeStatusEnum.ACTIVE,
                is_active=True,
                is_admin=True,
                is_hr=True,
                is_manager=True,
                job_title="System Administrator",
                job_description="Full system administrator with complete access to all HRMS modules and functions."
            )
            
            session.add(employee)
            await session.flush()  # Get the employee ID
            
            print(f"✓ Created employee record: {employee.employee_id} - {employee.full_name}")
            
            # Create corresponding User record in RBAC system for backward compatibility
            user = User(
                employee_id=employee.employee_id,
                email=email,
                username=username,
                full_name=full_name,
                password_hash=password_hash,
                status=UserStatusEnum.ACTIVE,
                created_by=employee.id
            )
            
            session.add(user)
            await session.flush()
            
            print(f"✓ Created RBAC user record: {user.username}")
            
            # Get or create SUPER_ADMIN role
            superadmin_role = await get_or_create_superadmin_role(session)
            
            # Assign SUPER_ADMIN role to the employee
            user_role = UserRole(
                user_id=user.id,
                role_id=superadmin_role.id,
                is_active=True,
                is_primary=True,
                assigned_by=user.id
            )
            
            session.add(user_role)
            await session.flush()
            
            print(f"✓ Assigned SUPER_ADMIN role to user")
            
            # Create audit log for employee creation
            audit_log = AuditLog(
                employee_id=employee.id,
                action=AuditActionEnum.CREATE.value,
                resource_type="employee",
                resource_id=str(employee.id),
                details=f"Created superuser employee: {employee.full_name} ({employee.email}) via create_superuser script",
                ip_address="127.0.0.1"  # Script execution
            )
            session.add(audit_log)
            
            # Commit all changes
            await session.commit()
            
            print("\n🎉 Superuser created successfully!")
            print(f"   Employee ID: {employee.employee_id}")
            print(f"   Email: {email}")
            print(f"   Username: {username}")
            print(f"   Full Name: {full_name}")
            print(f"   Role: Super Administrator")
            print("\n⚠️  Please store these credentials securely!")
            
        except Exception as e:
            await session.rollback()
            print(f"❌ Error creating superuser: {str(e)}")
            raise


async def interactive_mode():
    """Run in interactive mode to collect user input"""
    print("=== Inspira HRMS Superuser Creation ===\n")
    
    # Get email
    while True:
        email = input("Email address: ").strip()
        if not email:
            print("❌ Email is required")
            continue
        if not validate_email(email):
            print("❌ Please enter a valid email address")
            continue
        break
    
    # Get username
    while True:
        username = input("Username: ").strip()
        if not username:
            print("❌ Username is required")
            continue
        if len(username) < 3:
            print("❌ Username must be at least 3 characters")
            continue
        break
    
    # Get password
    while True:
        password = getpass("Password: ")
        if not password:
            print("❌ Password is required")
            continue
        
        is_valid, message = validate_password(password)
        if not is_valid:
            print(f"❌ {message}")
            continue
        
        password_confirm = getpass("Confirm password: ")
        if password != password_confirm:
            print("❌ Passwords do not match")
            continue
        break
    
    # Get full name
    while True:
        full_name = input("Full name: ").strip()
        if not full_name:
            print("❌ Full name is required")
            continue
        break
    
    # Optional employee ID
    employee_id = input("Employee ID (leave blank for auto-generation): ").strip()
    if not employee_id:
        employee_id = None
    
    print(f"\nCreating superuser with:")
    print(f"  Email: {email}")
    print(f"  Username: {username}")
    print(f"  Full Name: {full_name}")
    print(f"  Employee ID: {'Auto-generated' if not employee_id else employee_id}")
    
    confirm = input("\nProceed? (y/N): ").strip().lower()
    if confirm != 'y':
        print("Cancelled.")
        return
    
    await create_superuser(email, username, password, full_name, employee_id)


def parse_args():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description="Create a superuser for Inspira HRMS")
    parser.add_argument("--email", required=False, help="Email address")
    parser.add_argument("--username", required=False, help="Username")
    parser.add_argument("--password", required=False, help="Password")
    parser.add_argument("--full-name", required=False, help="Full name")
    parser.add_argument("--employee-id", required=False, help="Employee ID (optional)")
    parser.add_argument("--non-interactive", action="store_true", help="Run in non-interactive mode")
    
    return parser.parse_args()


async def main():
    """Main function"""
    args = parse_args()
    
    # If all required arguments are provided, run in non-interactive mode
    if args.email and args.username and args.password and args.full_name:
        # Validate inputs
        if not validate_email(args.email):
            print("❌ Invalid email address")
            sys.exit(1)
        
        is_valid, message = validate_password(args.password)
        if not is_valid:
            print(f"❌ {message}")
            sys.exit(1)
        
        await create_superuser(
            args.email, 
            args.username, 
            args.password, 
            args.full_name,
            args.employee_id
        )
    else:
        # Run in interactive mode
        if args.non_interactive:
            print("❌ Non-interactive mode requires --email, --username, --password, and --full-name")
            sys.exit(1)
        
        await interactive_mode()


if __name__ == "__main__":
    asyncio.run(main())