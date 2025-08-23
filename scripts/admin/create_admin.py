#!/usr/bin/env python3
"""Create default super admin user for admin portal"""

import asyncio
import sys
from pathlib import Path
from uuid import uuid4

import bcrypt

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from datetime import date

from sqlalchemy import select

from src.core.config import get_settings
from src.core.enums import AuditActionEnum, EmployeeStatusEnum, EmploymentTypeEnum, UserStatusEnum
from src.db.database import AsyncSessionLocal, async_engine
from src.models.employee import Employee
from src.models.rbac import AuditLog, User


async def create_admin_user():
    """Create default admin user"""
    print("🔐 Creating default super admin user...")

    settings = get_settings()

    async with AsyncSessionLocal() as session:
        # Check if admin already exists
        result = await session.execute(select(User).where(User.username == "admin"))
        existing_admin = result.scalar_one_or_none()

        if existing_admin:
            print("⚠️  Admin user already exists!")
            print(f"   Username: {existing_admin.username}")
            print(f"   Email: {existing_admin.email}")
            print(f"   Created: {existing_admin.created_at}")
            return

        # Create admin employee first
        password = "admin123"  # Default password
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

        admin_employee = Employee(
            id=uuid4(),
            employee_id="ADMIN001",
            first_name="Super",
            last_name="Administrator",
            email="admin@inspira.com",
            username="admin",
            password_hash=password_hash,
            is_password_set=True,
            date_joined=date.today(),
            employment_type=EmploymentTypeEnum.FULL_TIME,
            status=EmployeeStatusEnum.ACTIVE,
            job_title="System Administrator",
            is_admin=True,
            is_active=True,
        )

        # Create corresponding user account
        admin_user = User(
            id=uuid4(),
            employee_id="ADMIN001",
            email="admin@inspira.com",
            username="admin",
            full_name="Super Administrator",
            password_hash=password_hash,
            status=UserStatusEnum.ACTIVE,
        )

        session.add(admin_employee)
        session.add(admin_user)
        await session.flush()  # Get the employee ID

        # Create audit log for employee creation
        audit_log = AuditLog(
            employee_id=admin_employee.id,
            action=AuditActionEnum.CREATE.value,
            resource_type="employee",
            resource_id=str(admin_employee.id),
            details=f"Created admin employee: {admin_employee.full_name} ({admin_employee.email}) via create_admin script",
            ip_address="127.0.0.1",  # Script execution
        )
        session.add(audit_log)

        await session.commit()

        print("✅ Super admin user created successfully!")
        print(f"   Username: admin")
        print(f"   Password: {password}")
        print(f"   Email: admin@inspira.com")
        print(f"   Employee ID: ADMIN001")
        print()
        print("🚨 IMPORTANT: Change the default password after first login!")
        print("   Login at: http://localhost:8000/admin")


async def main():
    """Main function"""
    try:
        await create_admin_user()
    except Exception as e:
        print(f"❌ Error creating admin user: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
