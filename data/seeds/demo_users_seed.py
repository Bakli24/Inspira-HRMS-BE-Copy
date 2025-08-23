#!/usr/bin/env python3
"""
Demo Users Seed Script
Creates 15 demo users from different countries with various roles for testing
All users have password: Inspira@123
"""

import asyncio
import os
import sys
from datetime import date, datetime
from uuid import uuid4

import bcrypt

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.core.enums import EmployeeStatusEnum, EmploymentTypeEnum, GenderEnum, MaritalStatusEnum
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role

settings = get_settings()


async def create_demo_users():
    """Create 15 diverse demo users for testing"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Standard password for all demo users
    demo_password = "Inspira@123"
    password_hash = bcrypt.hashpw(demo_password.encode(), bcrypt.gensalt()).decode()

    # Demo users data with international diversity
    demo_users_data = [
        # HR Team
        {
            "employee_id": "HR001",
            "username": "sarah.johnson",
            "email": "sarah.johnson@inspira.com",
            "first_name": "Sarah",
            "last_name": "Johnson",
            "title": "Ms.",
            "phone": "+1-555-0101",
            "mobile": "+1-555-0102",
            # "address": "123 Broadway St, New York, NY 10001",
            # "city": "New York",
            # "state": "New York",
            "country": "United States",
            "postal_code": "10001",
            "date_of_birth": date(1985, 3, 15),
            "gender": GenderEnum.FEMALE,
            "marital_status": MaritalStatusEnum.MARRIED,
            "nationality": "American",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "hr_manager",
            "department": "Human Resources",
        },
        {
            "employee_id": "HR002",
            "username": "raj.patel",
            "email": "raj.patel@inspira.com",
            "first_name": "Raj",
            "last_name": "Patel",
            "title": "Mr.",
            "phone": "+91-98765-43210",
            "mobile": "+91-98765-43211",
            # "address": "45 MG Road, Bangalore, Karnataka 560001",
            # "city": "Bangalore",
            # "state": "Karnataka",
            "country": "India",
            "postal_code": "560001",
            "date_of_birth": date(1988, 7, 22),
            "gender": GenderEnum.MALE,
            "marital_status": MaritalStatusEnum.SINGLE,
            "nationality": "Indian",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "hr_coordinator",
            "department": "Human Resources",
        },
        # Management Team
        {
            "employee_id": "MGR001",
            "username": "maria.garcia",
            "email": "maria.garcia@inspira.com",
            "first_name": "Maria",
            "last_name": "Garcia",
            "title": "Ms.",
            "phone": "+34-91-123-4567",
            "mobile": "+34-91-123-4568",
            # "address": "Calle Gran Via 28, Madrid 28013",
            # "city": "Madrid",
            "state": "Madrid",
            "country": "Spain",
            "postal_code": "28013",
            "date_of_birth": date(1982, 11, 8),
            "gender": GenderEnum.FEMALE,
            "marital_status": MaritalStatusEnum.MARRIED,
            "nationality": "Spanish",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "department_manager",
            "department": "Operations",
        },
        {
            "employee_id": "MGR002",
            "username": "james.smith",
            "email": "james.smith@inspira.com",
            "first_name": "James",
            "last_name": "Smith",
            "title": "Mr.",
            "phone": "+44-20-7946-0958",
            "mobile": "+44-79-4612-3456",
            # "address": "10 Downing Street, London SW1A 2AA",
            # "city": "London",
            "state": "England",
            "country": "United Kingdom",
            "postal_code": "SW1A 2AA",
            "date_of_birth": date(1980, 5, 12),
            "gender": GenderEnum.MALE,
            "marital_status": MaritalStatusEnum.MARRIED,
            "nationality": "British",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "department_manager",
            "department": "Technology",
        },
        # Team Leads
        {
            "employee_id": "TL001",
            "username": "yuki.tanaka",
            "email": "yuki.tanaka@inspira.com",
            "first_name": "Yuki",
            "last_name": "Tanaka",
            "title": "Ms.",
            "phone": "+81-3-1234-5678",
            "mobile": "+81-90-1234-5678",
            # "address": "1-1-1 Shibuya, Tokyo 150-0002",
            # "city": "Tokyo",
            "state": "Tokyo",
            "country": "Japan",
            "postal_code": "150-0002",
            "date_of_birth": date(1990, 2, 28),
            "gender": GenderEnum.FEMALE,
            "marital_status": MaritalStatusEnum.SINGLE,
            "nationality": "Japanese",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "team_lead",
            "department": "Development",
        },
        {
            "employee_id": "TL002",
            "username": "hans.mueller",
            "email": "hans.mueller@inspira.com",
            "first_name": "Hans",
            "last_name": "Mueller",
            "title": "Mr.",
            "phone": "+49-30-12345678",
            "mobile": "+49-176-12345678",
            # "address": "Unter den Linden 1, Berlin 10117",
            # "city": "Berlin",
            "state": "Berlin",
            "country": "Germany",
            "postal_code": "10117",
            "date_of_birth": date(1987, 9, 15),
            "gender": GenderEnum.MALE,
            "marital_status": MaritalStatusEnum.MARRIED,
            "nationality": "German",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "team_lead",
            "department": "Engineering",
        },
        # Employees - International Mix
        {
            "employee_id": "EMP001",
            "username": "fatima.al.zahra",
            "email": "fatima.alzahra@inspira.com",
            "first_name": "Fatima",
            "last_name": "Al-Zahra",
            "title": "Ms.",
            "phone": "+971-4-123-4567",
            "mobile": "+971-50-123-4567",
            # "address": "Sheikh Zayed Road, Dubai",
            # "city": "Dubai",
            "state": "Dubai",
            "country": "United Arab Emirates",
            "postal_code": "00000",
            "date_of_birth": date(1992, 6, 10),
            "gender": GenderEnum.FEMALE,
            "marital_status": MaritalStatusEnum.SINGLE,
            "nationality": "Emirati",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "employee",
            "department": "Marketing",
        },
        {
            "employee_id": "EMP002",
            "username": "liam.oconnor",
            "email": "liam.oconnor@inspira.com",
            "first_name": "Liam",
            "last_name": "O'Connor",
            "title": "Mr.",
            "phone": "+61-2-9876-5432",
            "mobile": "+61-4-1234-5678",
            # "address": "123 Collins Street, Melbourne VIC 3000",
            # "city": "Melbourne",
            "state": "Victoria",
            "country": "Australia",
            "postal_code": "3000",
            "date_of_birth": date(1991, 12, 3),
            "gender": GenderEnum.MALE,
            "marital_status": MaritalStatusEnum.SINGLE,
            "nationality": "Australian",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "employee",
            "department": "Sales",
        },
        {
            "employee_id": "EMP003",
            "username": "priya.sharma",
            "email": "priya.sharma@inspira.com",
            "first_name": "Priya",
            "last_name": "Sharma",
            "title": "Ms.",
            "phone": "+91-11-2345-6789",
            "mobile": "+91-98765-43219",
            # "address": "Connaught Place, New Delhi 110001",
            # "city": "New Delhi",
            "state": "Delhi",
            "country": "India",
            "postal_code": "110001",
            "date_of_birth": date(1993, 4, 18),
            "gender": GenderEnum.FEMALE,
            "marital_status": MaritalStatusEnum.MARRIED,
            "nationality": "Indian",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "employee",
            "department": "Finance",
        },
        {
            "employee_id": "EMP004",
            "username": "jean.dupont",
            "email": "jean.dupont@inspira.com",
            "first_name": "Jean",
            "last_name": "Dupont",
            "title": "Mr.",
            "phone": "+33-1-42-12-34-56",
            "mobile": "+33-6-12-34-56-78",
            # "address": "123 Champs-Élysées, Paris 75008",
            # "city": "Paris",
            "state": "Île-de-France",
            "country": "France",
            "postal_code": "75008",
            "date_of_birth": date(1989, 8, 25),
            "gender": GenderEnum.MALE,
            "marital_status": MaritalStatusEnum.SINGLE,
            "nationality": "French",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "employee",
            "department": "Design",
        },
        {
            "employee_id": "EMP005",
            "username": "chen.wei",
            "email": "chen.wei@inspira.com",
            "first_name": "Chen",
            "last_name": "Wei",
            "title": "Mr.",
            "phone": "+86-10-1234-5678",
            "mobile": "+86-138-0013-8000",
            # "address": "1 Tian'anmen Square, Beijing 100006",
            # "city": "Beijing",
            "state": "Beijing",
            "country": "China",
            "postal_code": "100006",
            "date_of_birth": date(1994, 1, 30),
            "gender": GenderEnum.MALE,
            "marital_status": MaritalStatusEnum.SINGLE,
            "nationality": "Chinese",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "employee",
            "department": "Research",
        },
        {
            "employee_id": "EMP006",
            "username": "sofia.rossi",
            "email": "sofia.rossi@inspira.com",
            "first_name": "Sofia",
            "last_name": "Rossi",
            "title": "Ms.",
            "phone": "+39-06-1234-5678",
            "mobile": "+39-345-123-4567",
            # "address": "Via del Corso 1, Rome 00187",
            "city": "Rome",
            "state": "Lazio",
            "country": "Italy",
            "postal_code": "00187",
            "date_of_birth": date(1990, 10, 12),
            "gender": GenderEnum.FEMALE,
            "marital_status": MaritalStatusEnum.MARRIED,
            "nationality": "Italian",
            "employment_type": EmploymentTypeEnum.PART_TIME,
            "role_name": "employee",
            "department": "Content",
        },
        {
            "employee_id": "EMP007",
            "username": "ahmed.hassan",
            "email": "ahmed.hassan@inspira.com",
            "first_name": "Ahmed",
            "last_name": "Hassan",
            "title": "Mr.",
            "phone": "+20-2-1234-5678",
            "mobile": "+20-10-1234-5678",
            # "address": "Tahrir Square, Cairo 11511",
            # "city": "Cairo",
            "state": "Cairo",
            "country": "Egypt",
            "postal_code": "11511",
            "date_of_birth": date(1986, 3, 20),
            "gender": GenderEnum.MALE,
            "marital_status": MaritalStatusEnum.MARRIED,
            "nationality": "Egyptian",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "employee",
            "department": "Support",
        },
        {
            "employee_id": "EMP008",
            "username": "anna.kowalski",
            "email": "anna.kowalski@inspira.com",
            "first_name": "Anna",
            "last_name": "Kowalski",
            "title": "Ms.",
            "phone": "+48-22-123-45-67",
            "mobile": "+48-601-234-567",
            # "address": "Plac Zamkowy 1, Warsaw 00-001",
            # "city": "Warsaw",
            "state": "Mazovia",
            "country": "Poland",
            "postal_code": "00-001",
            "date_of_birth": date(1995, 7, 8),
            "gender": GenderEnum.FEMALE,
            "marital_status": MaritalStatusEnum.SINGLE,
            "nationality": "Polish",
            "employment_type": EmploymentTypeEnum.CONTRACT,
            "role_name": "employee",
            "department": "Quality",
        },
        {
            "employee_id": "EMP009",
            "username": "carlos.rodriguez",
            "email": "carlos.rodriguez@inspira.com",
            "first_name": "Carlos",
            "last_name": "Rodriguez",
            "title": "Mr.",
            "phone": "+52-55-1234-5678",
            "mobile": "+52-55-9876-5432",
            # "address": "Zócalo 1, Mexico City 06000",
            # "city": "Mexico City",
            "state": "Mexico City",
            "country": "Mexico",
            "postal_code": "06000",
            "date_of_birth": date(1988, 11, 15),
            "gender": GenderEnum.MALE,
            "marital_status": MaritalStatusEnum.DIVORCED,
            "nationality": "Mexican",
            "employment_type": EmploymentTypeEnum.FULL_TIME,
            "role_name": "employee",
            "department": "Operations",
        },
    ]

    async with AsyncSessionLocal() as session:
        print("👥 Creating Demo Users for HRMS Testing")
        print("=" * 50)
        print(f"🔐 All users will have password: {demo_password}")
        print("")

        # Get available roles
        roles_result = await session.execute(select(Role).where(Role.is_active == True))
        available_roles = {role.name: role for role in roles_result.scalars().all()}

        print(f"📋 Available roles: {', '.join(available_roles.keys())}")
        print("")

        created_users = []
        role_assignments = []

        for i, user_data in enumerate(demo_users_data, 1):
            role_name = user_data.pop("role_name")
            department = user_data.pop("department")

            # Clean up data to match Employee model before creation
            # These fields are in the source data but not in the model
            country = user_data.pop("country", "N/A")
            user_data.pop("postal_code", None)
            user_data.pop("state", None)
            user_data.pop("city", None)

            # Check if user already exists
            existing_user = await session.execute(
                select(Employee).where(Employee.email == user_data["email"])
            )
            if existing_user.scalar_one_or_none():
                print(f"  ⏭️  User {user_data['email']} already exists")
                continue

            try:
                # Create employee
                employee = Employee(
                    **user_data,
                    password_hash=password_hash,
                    is_password_set=True,
                    is_system_user=True,
                    is_active=True,
                    status=EmployeeStatusEnum.ACTIVE,
                    date_joined=date.today(),
                    emergency_contact_name=f"{user_data['first_name']} Emergency Contact",
                    emergency_contact_phone=user_data["phone"],
                    emergency_contact_relation="Family",
                )

                session.add(employee)
                await session.flush()  # Get the ID

                # Assign role if available
                if role_name in available_roles:
                    role = available_roles[role_name]
                    # Use raw SQL to bypass the model mismatch for EmployeeRole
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
                            "role_id": role.id,
                            "is_active": True,
                            "effective_from": datetime.utcnow(),
                            "assigned_at": datetime.utcnow(),
                        },
                    )
                    role_assignments.append(
                        (user_data["first_name"], user_data["last_name"], role.display_name)
                    )

                created_users.append(
                    (user_data["first_name"], user_data["last_name"], country, department)
                )

                print(
                    f"  ✅ Created: {user_data['first_name']} {user_data['last_name']} ({country}) - {role_name}"
                )

            except Exception as e:
                print(
                    f"  ❌ Failed to create {user_data['first_name']} {user_data['last_name']}: {str(e)[:100]}..."
                )

        await session.commit()

        # Final summary
        from sqlalchemy import func

        total_employees = await session.scalar(select(func.count(Employee.id)))

        print(f"\n🎉 Demo Users Creation Complete!")
        print(f"📊 Summary:")
        print(f"   - Created {len(created_users)} new demo users")
        print(f"   - Assigned {len(role_assignments)} role assignments")
        print(f"   - Total employees in system: {total_employees}")

        print(f"\n🌍 Users by Country:")
        countries = {}
        for first_name, last_name, country, dept in created_users:
            if country not in countries:
                countries[country] = []
            countries[country].append(f"{first_name} {last_name}")

        for country, users in countries.items():
            print(f"   🏳️  {country}: {len(users)} users")
            for user in users:
                print(f"      - {user}")

        print(f"\n🔑 Role Assignments:")
        role_counts = {}
        for first_name, last_name, role_name in role_assignments:
            if role_name not in role_counts:
                role_counts[role_name] = []
            role_counts[role_name].append(f"{first_name} {last_name}")

        for role, users in role_counts.items():
            print(f"   👤 {role}: {len(users)} users")
            for user in users:
                print(f"      - {user}")

        print(f"\n🔐 Login Information:")
        print(f"   Username: [any username from the list above]")
        print(f"   Password: {demo_password}")
        print(f"   Email: [any email from the list above]")

        print(f"\n🔗 You can now test different role access at:")
        print(f"   - Login: http://localhost:8000/admin/login")
        print(f"   - Roles: http://localhost:8000/admin/roles")
        print(f"   - API: http://localhost:8000/docs")


if __name__ == "__main__":
    asyncio.run(create_demo_users())
