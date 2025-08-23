#!/usr/bin/env python3
"""
Projects Seed Script
Creates comprehensive project structure for HRMS system
"""

import asyncio
import os
import sys
from datetime import date, datetime, timedelta
from uuid import uuid4

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "."))

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.models.project import Project

settings = get_settings()


async def create_projects():
    """Create comprehensive project structure"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    # Current date for realistic project timelines
    today = date.today()

    # Project data with realistic development projects
    projects_data = [
        # Active Core Product Projects
        {
            "name": "core_platform_v3",
            "display_name": "Core Platform V3.0",
            "description": "Major platform upgrade with new microservices architecture and enhanced performance",
            "project_code": "CORE-V3",
            "project_type": "DEVELOPMENT",
            "priority": "HIGH",
            "status": "ACTIVE",
            "budget": 2500000.00,
            "start_date": today - timedelta(days=120),
            "estimated_end_date": today + timedelta(days=90),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": True,
        },
        {
            "name": "mobile_app_redesign",
            "display_name": "Mobile App Redesign",
            "description": "Complete UI/UX overhaul of mobile applications for iOS and Android",
            "project_code": "MOB-RDES",
            "project_type": "DESIGN",
            "priority": "HIGH",
            "status": "ACTIVE",
            "budget": 800000.00,
            "start_date": today - timedelta(days=60),
            "estimated_end_date": today + timedelta(days=120),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": False,
        },
        {
            "name": "ai_analytics_engine",
            "display_name": "AI Analytics Engine",
            "description": "Machine learning powered analytics and predictive insights platform",
            "project_code": "AI-ANA",
            "project_type": "RESEARCH",
            "priority": "MEDIUM",
            "status": "ACTIVE",
            "budget": 1200000.00,
            "start_date": today - timedelta(days=90),
            "estimated_end_date": today + timedelta(days=180),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": True,
        },
        # Client Projects
        {
            "name": "enterprise_client_alpha",
            "display_name": "Enterprise Client Alpha Integration",
            "description": "Custom integration and implementation for large enterprise client",
            "project_code": "ENT-ALPHA",
            "project_type": "CLIENT",
            "priority": "HIGH",
            "status": "ACTIVE",
            "budget": 1500000.00,
            "start_date": today - timedelta(days=45),
            "estimated_end_date": today + timedelta(days=75),
            "actual_end_date": None,
            "is_billable": True,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": True,
        },
        {
            "name": "fintech_integration",
            "display_name": "FinTech API Integration",
            "description": "Payment processing and financial data integration for banking sector",
            "project_code": "FIN-INT",
            "project_type": "INTEGRATION",
            "priority": "HIGH",
            "status": "ACTIVE",
            "budget": 950000.00,
            "start_date": today - timedelta(days=30),
            "estimated_end_date": today + timedelta(days=90),
            "actual_end_date": None,
            "is_billable": True,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": False,
        },
        # Infrastructure Projects
        {
            "name": "cloud_migration",
            "display_name": "Cloud Infrastructure Migration",
            "description": "Migration from on-premise to AWS cloud infrastructure",
            "project_code": "CLOUD-MIG",
            "project_type": "INFRASTRUCTURE",
            "priority": "MEDIUM",
            "status": "ACTIVE",
            "budget": 750000.00,
            "start_date": today - timedelta(days=75),
            "estimated_end_date": today + timedelta(days=60),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": True,
        },
        {
            "name": "security_compliance_2024",
            "display_name": "Security & Compliance 2024",
            "description": "SOC2 Type II compliance and security infrastructure hardening",
            "project_code": "SEC-2024",
            "project_type": "COMPLIANCE",
            "priority": "HIGH",
            "status": "ACTIVE",
            "budget": 400000.00,
            "start_date": today - timedelta(days=100),
            "estimated_end_date": today + timedelta(days=30),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": False,
        },
        # Marketing & Business Projects
        {
            "name": "global_expansion_emea",
            "display_name": "Global Expansion - EMEA",
            "description": "Market research and expansion strategy for European, Middle Eastern, and African markets",
            "project_code": "EMEA-EXP",
            "project_type": "BUSINESS",
            "priority": "MEDIUM",
            "status": "PLANNING",
            "budget": 600000.00,
            "start_date": today + timedelta(days=30),
            "estimated_end_date": today + timedelta(days=270),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": False,
            "allows_overtime": False,
        },
        {
            "name": "brand_refresh_2024",
            "display_name": "Brand Refresh 2024",
            "description": "Complete brand identity redesign including logo, website, and marketing materials",
            "project_code": "BRAND-24",
            "project_type": "MARKETING",
            "priority": "LOW",
            "status": "PLANNING",
            "budget": 350000.00,
            "start_date": today + timedelta(days=60),
            "estimated_end_date": today + timedelta(days=150),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": False,
            "allows_overtime": False,
        },
        # Completed Projects
        {
            "name": "api_v2_migration",
            "display_name": "API V2 Migration",
            "description": "Migration from REST API v1 to GraphQL-based API v2",
            "project_code": "API-V2",
            "project_type": "DEVELOPMENT",
            "priority": "HIGH",
            "status": "COMPLETED",
            "budget": 450000.00,
            "start_date": today - timedelta(days=200),
            "estimated_end_date": today - timedelta(days=30),
            "actual_end_date": today - timedelta(days=25),
            "is_billable": False,
            "is_active": False,
            "requires_timesheet": True,
            "allows_overtime": True,
        },
        {
            "name": "hr_system_implementation",
            "display_name": "HR System Implementation",
            "description": "Implementation of new HRMS platform with employee self-service portal",
            "project_code": "HRMS-IMP",
            "project_type": "INTERNAL",
            "priority": "MEDIUM",
            "status": "COMPLETED",
            "budget": 300000.00,
            "start_date": today - timedelta(days=180),
            "estimated_end_date": today - timedelta(days=60),
            "actual_end_date": today - timedelta(days=45),
            "is_billable": False,
            "is_active": False,
            "requires_timesheet": True,
            "allows_overtime": False,
        },
        # On Hold Projects
        {
            "name": "blockchain_integration",
            "display_name": "Blockchain Integration R&D",
            "description": "Research and development for blockchain-based identity verification",
            "project_code": "BLOCK-RD",
            "project_type": "RESEARCH",
            "priority": "LOW",
            "status": "ON_HOLD",
            "budget": 800000.00,
            "start_date": today - timedelta(days=150),
            "estimated_end_date": None,
            "actual_end_date": None,
            "is_billable": False,
            "is_active": False,
            "requires_timesheet": False,
            "allows_overtime": False,
        },
        # Maintenance Projects
        {
            "name": "platform_maintenance_2024",
            "display_name": "Platform Maintenance 2024",
            "description": "Ongoing platform maintenance, bug fixes, and minor enhancements",
            "project_code": "MAINT-24",
            "project_type": "MAINTENANCE",
            "priority": "MEDIUM",
            "status": "ACTIVE",
            "budget": 500000.00,
            "start_date": date(2024, 1, 1),
            "estimated_end_date": date(2024, 12, 31),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": False,
        },
        {
            "name": "customer_support_tools",
            "display_name": "Customer Support Tools",
            "description": "Development of internal tools for customer success and support teams",
            "project_code": "CS-TOOLS",
            "project_type": "INTERNAL",
            "priority": "MEDIUM",
            "status": "ACTIVE",
            "budget": 250000.00,
            "start_date": today - timedelta(days=90),
            "estimated_end_date": today + timedelta(days=45),
            "actual_end_date": None,
            "is_billable": False,
            "is_active": True,
            "requires_timesheet": True,
            "allows_overtime": False,
        },
    ]

    async with AsyncSessionLocal() as session:
        print("🚀 Creating Project Portfolio")
        print("=" * 50)

        created_projects = []

        for proj_data in projects_data:
            # Check if project already exists
            existing_proj = await session.execute(
                select(Project).where(Project.name == proj_data["name"])
            )
            if existing_proj.scalar_one_or_none():
                print(f"  ⏭️  Project {proj_data['display_name']} already exists")
                continue

            try:
                # Create project
                project = Project(
                    id=uuid4(),
                    name=proj_data["name"],
                    display_name=proj_data["display_name"],
                    description=proj_data["description"],
                    project_code=proj_data["project_code"],
                    project_type=proj_data["project_type"],
                    priority=proj_data["priority"],
                    status=proj_data["status"],
                    budget=proj_data["budget"],
                    start_date=proj_data["start_date"],
                    estimated_end_date=proj_data["estimated_end_date"],
                    actual_end_date=proj_data["actual_end_date"],
                    is_billable=proj_data["is_billable"],
                    is_active=proj_data["is_active"],
                    requires_timesheet=proj_data["requires_timesheet"],
                    allows_overtime=proj_data["allows_overtime"],
                    created_at=datetime.utcnow(),
                )

                session.add(project)
                created_projects.append(
                    (
                        proj_data["display_name"],
                        proj_data["project_type"],
                        proj_data["status"],
                        proj_data["budget"],
                    )
                )

                print(
                    f"  ✅ Created: {proj_data['display_name']} ({proj_data['project_type']}) - {proj_data['status']}"
                )

            except Exception as e:
                print(f"  ❌ Failed to create {proj_data['display_name']}: {str(e)[:100]}...")

        await session.commit()

        # Final summary
        from sqlalchemy import func

        total_projects = await session.scalar(select(func.count(Project.id)))

        print(f"\n🎉 Project Creation Complete!")
        print(f"📊 Summary:")
        print(f"   - Created {len(created_projects)} new projects")
        print(f"   - Total projects in system: {total_projects}")

        # Project statistics
        project_types = {}
        project_statuses = {}
        total_budget = 0

        for name, proj_type, status, budget in created_projects:
            project_types[proj_type] = project_types.get(proj_type, 0) + 1
            project_statuses[status] = project_statuses.get(status, 0) + 1
            total_budget += budget

        print(f"\n💰 Total Portfolio Budget: ${total_budget:,.2f}")

        print(f"\n📈 Projects by Type:")
        for proj_type, count in project_types.items():
            print(f"   🏷️  {proj_type}: {count} projects")

        print(f"\n📋 Projects by Status:")
        for status, count in project_statuses.items():
            print(f"   📊 {status}: {count} projects")

        print(f"\n🚀 Active Projects:")
        active_projects = [name for name, _, status, _ in created_projects if status == "ACTIVE"]
        for i, proj_name in enumerate(active_projects, 1):
            print(f"   {i:2d}. {proj_name}")


if __name__ == "__main__":
    asyncio.run(create_projects())
