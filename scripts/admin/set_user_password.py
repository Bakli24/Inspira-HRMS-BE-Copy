#!/usr/bin/env python3
"""
User Password Management Script
Sets password for existing users or creates new users with specified password
"""

import asyncio
import os
import sys
from datetime import date, datetime
from uuid import uuid4

import bcrypt

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.core.enums import EmployeeStatusEnum, EmploymentTypeEnum, GenderEnum, MaritalStatusEnum
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role

settings = get_settings()


async def set_user_password(email: str, password: str, create_if_not_exists: bool = True):
    """Set password for a user, optionally creating the user if they don't exist"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Hash the password
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    async with AsyncSessionLocal() as session:
        print(f"🔍 Looking for user: {email}")

        # Check if user exists
        result = await session.execute(select(Employee).where(Employee.email == email))
        employee = result.scalar_one_or_none()

        if employee:
            print(f"✅ User found: {employee.first_name} {employee.last_name}")

            # Update password
            employee.password_hash = password_hash
            employee.is_password_set = True
            employee.password_reset_token = None
            employee.password_reset_expires = None

            await session.commit()
            print(f"🔐 Password updated successfully for {email}")

        elif create_if_not_exists:
            print(f"⚠️  User not found. Creating new user: {email}")

            # Extract name from email for basic user info
            username = email.split("@")[0]
            name_parts = username.replace(".", " ").title().split()
            first_name = name_parts[0] if name_parts else "User"
            last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else "Unknown"

            # Create new employee
            employee = Employee(
                employee_id=f"USR{str(uuid4())[:8].upper()}",
                username=username,
                email=email,
                first_name=first_name,
                last_name=last_name,
                title=(
                    "Mr."
                    if first_name.lower()
                    in ["raj", "james", "hans", "liam", "jean", "chen", "ahmed", "carlos"]
                    else "Ms."
                ),
                phone="+1-555-0000",
                mobile="+1-555-0001",
                country="Unknown",
                date_of_birth=date(1990, 1, 1),
                gender=(
                    GenderEnum.FEMALE
                    if first_name.lower()
                    in ["pooja", "sarah", "maria", "yuki", "fatima", "priya", "sofia", "anna"]
                    else GenderEnum.MALE
                ),
                marital_status=MaritalStatusEnum.SINGLE,
                nationality="Unknown",
                employment_type=EmploymentTypeEnum.FULL_TIME,
                password_hash=password_hash,
                is_password_set=True,
                is_system_user=False,
                is_active=True,
                status=EmployeeStatusEnum.ACTIVE,
                date_joined=date.today(),
                emergency_contact_name=f"{first_name} Emergency Contact",
                emergency_contact_phone="+1-555-0000",
                emergency_contact_relation="Family",
            )

            session.add(employee)
            await session.flush()  # Get the ID

            # Assign default employee role if available
            roles_result = await session.execute(
                select(Role).where(Role.name == "employee", Role.is_active == True)
            )
            employee_role = roles_result.scalar_one_or_none()

            if employee_role:
                await session.execute(
                    text(
                        """
                        INSERT INTO employee_roles (id, employee_id, role_id, is_active, effective_from, assigned_at)
                        VALUES (:id, :employee_id, :role_id, :is_active, :effective_from, :assigned_at)
                    """
                    ),
                    {
                        "id": uuid4(),
                        "employee_id": employee.id,
                        "role_id": employee_role.id,
                        "is_active": True,
                        "effective_from": datetime.utcnow(),
                        "assigned_at": datetime.utcnow(),
                    },
                )
                print(f"👤 Assigned role 'employee' to {email}")

            await session.commit()
            print(f"✅ Created new user: {first_name} {last_name} ({email})")
            print(f"🔐 Password set successfully")

        else:
            print(f"❌ User {email} not found and create_if_not_exists is False")
            return False

        print(f"\n🎉 Password set successfully!")
        print(f"📧 Email: {email}")
        print(f"🔑 Password: {password}")
        print(f"🌐 You can now login at: http://localhost:8000/admin/login")
        return True


async def set_multiple_passwords(user_passwords: dict):
    """Set passwords for multiple users"""
    print(f"🔐 Setting passwords for {len(user_passwords)} users")
    print("=" * 50)

    for email, password in user_passwords.items():
        await set_user_password(email, password)
        print("-" * 30)


async def main():
    """Main function to handle command line arguments"""
    if len(sys.argv) < 2:
        print("Usage: python set_user_password.py <email> [password]")
        print("   or: python set_user_password.py --batch")
        print("\nExamples:")
        print("  python set_user_password.py pooja.agarwal@testcompany.com")
        print("  python set_user_password.py user@example.com MyPassword123")
        print("  python set_user_password.py --batch")
        return

    if sys.argv[1] == "--batch":
        # Batch mode - set multiple passwords
        print("⚠️  Batch mode requires secure password input")
        print("Enter email:password pairs (one per line, empty line to finish):")
        user_passwords = {}
        while True:
            line = input("Email:Password > ").strip()
            if not line:
                break
            if ":" in line:
                email, password = line.split(":", 1)
                user_passwords[email.strip()] = password.strip()
            else:
                print("❌ Invalid format. Use email:password")
        await set_multiple_passwords(user_passwords)
    else:
        import getpass

        email = sys.argv[1]
        if len(sys.argv) > 2:
            password = sys.argv[2]
        else:
            password = getpass.getpass(f"Enter password for {email}: ")

        await set_user_password(email, password)


if __name__ == "__main__":
    asyncio.run(main())
