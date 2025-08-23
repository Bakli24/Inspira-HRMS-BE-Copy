#!/usr/bin/env python3
"""
Departments Seed Script
Creates comprehensive department structure for HRMS system
"""

import asyncio
import os
import sys
from datetime import date, datetime
from uuid import uuid4

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.models.rbac import Department

settings = get_settings()


async def create_departments():
    """Create comprehensive department structure"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Department data with realistic corporate structure
    departments_data = [
        {
            "name": "Executive Leadership",
            "description": "C-Level executives and senior leadership team",
            "code": "EXEC",
            "is_active": True,
        },
        {
            "name": "Human Resources",
            "description": "Employee relations, talent acquisition, and HR operations",
            "code": "HR",
            "is_active": True,
        },
        {
            "name": "Technology & Engineering",
            "description": "Software development, infrastructure, and technical operations",
            "code": "TECH",
            "is_active": True,
        },
        {
            "name": "Product Management",
            "description": "Product strategy, roadmap, and user experience",
            "code": "PROD",
            "is_active": True,
        },
        {
            "name": "Operations",
            "description": "Business operations, process improvement, and quality assurance",
            "code": "OPS",
            "is_active": True,
        },
        {
            "name": "Sales & Business Development",
            "description": "Revenue generation, client acquisition, and business partnerships",
            "code": "SALES",
            "is_active": True,
        },
        {
            "name": "Marketing",
            "description": "Brand management, digital marketing, and growth strategies",
            "code": "MKT",
            "is_active": True,
        },
        {
            "name": "Finance & Accounting",
            "description": "Financial planning, accounting, and treasury operations",
            "code": "FIN",
            "is_active": True,
        },
        {
            "name": "Customer Success",
            "description": "Client relationship management and customer support",
            "code": "CS",
            "is_active": True,
        },
        {
            "name": "Legal & Compliance",
            "description": "Legal affairs, contracts, and regulatory compliance",
            "code": "LEGAL",
            "is_active": True,
        },
        {
            "name": "Research & Development",
            "description": "Innovation, research initiatives, and emerging technologies",
            "code": "RND",
            "is_active": True,
        },
        {
            "name": "Quality Assurance",
            "description": "Software testing, quality control, and process validation",
            "code": "QA",
            "is_active": True,
        },
        {
            "name": "Design & User Experience",
            "description": "UI/UX design, graphic design, and user research",
            "code": "UX",
            "is_active": True,
        },
        {
            "name": "Content & Communications",
            "description": "Content creation, technical writing, and internal communications",
            "code": "CONT",
            "is_active": True,
        },
        {
            "name": "Facilities & Administration",
            "description": "Office management, facilities, and administrative support",
            "code": "FAC",
            "is_active": True,
        },
    ]

    async with AsyncSessionLocal() as session:
        print("🏢 Creating Department Structure")
        print("=" * 50)

        created_departments = []

        for dept_data in departments_data:
            # Check if department already exists
            existing_dept = await session.execute(
                select(Department).where(Department.name == dept_data["name"])
            )
            if existing_dept.scalar_one_or_none():
                print(f"  ⏭️  Department {dept_data['name']} already exists")
                continue

            try:
                # Create department
                department = Department(
                    id=uuid4(),
                    name=dept_data["name"],
                    description=dept_data["description"],
                    code=dept_data["code"],
                    is_active=dept_data["is_active"],
                    created_at=datetime.utcnow(),
                )

                session.add(department)
                created_departments.append(dept_data["name"])

                print(f"  ✅ Created: {dept_data['name']} ({dept_data['code']})")

            except Exception as e:
                print(f"  ❌ Failed to create {dept_data['name']}: {str(e)[:100]}...")

        await session.commit()

        # Final summary
        from sqlalchemy import func

        total_departments = await session.scalar(select(func.count(Department.id)))

        print(f"\n🎉 Department Creation Complete!")
        print(f"📊 Summary:")
        print(f"   - Created {len(created_departments)} new departments")
        print(f"   - Total departments in system: {total_departments}")

        print(f"\n🏢 Created Departments:")
        for i, dept_name in enumerate(created_departments, 1):
            print(f"   {i:2d}. {dept_name}")

        print(f"\n📋 Department Categories:")
        categories = {
            "Leadership": ["Executive Leadership"],
            "People & Culture": ["Human Resources"],
            "Technology": [
                "Technology & Engineering",
                "Product Management",
                "Quality Assurance",
                "Design & User Experience",
            ],
            "Business Operations": [
                "Operations",
                "Sales & Business Development",
                "Marketing",
                "Customer Success",
            ],
            "Support Functions": [
                "Finance & Accounting",
                "Legal & Compliance",
                "Facilities & Administration",
            ],
            "Innovation": ["Research & Development", "Content & Communications"],
        }

        for category, depts in categories.items():
            matching_depts = [d for d in created_departments if d in depts]
            if matching_depts:
                print(f"   🏷️  {category}: {len(matching_depts)} departments")
                for dept in matching_depts:
                    print(f"      - {dept}")


if __name__ == "__main__":
    asyncio.run(create_departments())
