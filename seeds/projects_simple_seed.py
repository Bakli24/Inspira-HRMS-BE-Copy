#!/usr/bin/env python3
"""
Projects Simple Seed Script
Creates basic project structure for HRMS system
"""

import asyncio
import sys
import os
from datetime import datetime, date, timedelta
from uuid import uuid4

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, text
from src.core.config import get_settings
from src.models.project import Project

settings = get_settings()

async def create_projects():
    """Create basic project structure"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    # Current date for realistic project timelines
    today = date.today()
    
    # Simplified project data matching the Project model
    projects_data = [
        {
            "name": "Core Platform V3.0",
            "project_code": "CORE-V3",
            "description": "Major platform upgrade with new microservices architecture",
            "client_name": "Internal - Product Development",
            "client_contact_email": "product@inspira.com",
            "domain": "Software Development",
            "start_date": today - timedelta(days=120),
            "planned_end_date": today + timedelta(days=90),
            "status": "ACTIVE",
            "contract_value": 2500000.00,
            "currency": "USD",
            "planned_team_size": 12,
            "current_team_size": 10
        },
        {
            "name": "Mobile App Redesign",
            "project_code": "MOB-RDES",
            "description": "Complete UI/UX overhaul of mobile applications",
            "client_name": "Internal - Design Team",
            "client_contact_email": "design@inspira.com",
            "domain": "Mobile Development",
            "start_date": today - timedelta(days=60),
            "planned_end_date": today + timedelta(days=120),
            "status": "ACTIVE", 
            "contract_value": 800000.00,
            "currency": "USD",
            "planned_team_size": 6,
            "current_team_size": 5
        },
        {
            "name": "Enterprise Client Alpha Integration",
            "project_code": "ENT-ALPHA",
            "description": "Custom integration for large enterprise client",
            "client_name": "Alpha Corp",
            "client_contact_email": "integration@alphacorp.com",
            "domain": "Enterprise Integration",
            "start_date": today - timedelta(days=45),
            "planned_end_date": today + timedelta(days=75),
            "status": "ACTIVE",
            "contract_value": 1500000.00,
            "currency": "USD", 
            "planned_team_size": 8,
            "current_team_size": 7
        },
        {
            "name": "Cloud Infrastructure Migration",
            "project_code": "CLOUD-MIG",
            "description": "Migration from on-premise to AWS cloud infrastructure",
            "client_name": "Internal - Infrastructure",
            "client_contact_email": "infra@inspira.com",
            "domain": "Infrastructure",
            "start_date": today - timedelta(days=75),
            "planned_end_date": today + timedelta(days=60),
            "status": "ACTIVE",
            "contract_value": 750000.00,
            "currency": "USD",
            "planned_team_size": 5,
            "current_team_size": 4
        },
        {
            "name": "API V2 Migration",
            "project_code": "API-V2",
            "description": "Migration from REST API v1 to GraphQL-based API v2",
            "client_name": "Internal - Platform Team",
            "client_contact_email": "platform@inspira.com",
            "domain": "API Development",
            "start_date": today - timedelta(days=200),
            "planned_end_date": today - timedelta(days=30),
            "actual_end_date": today - timedelta(days=25),
            "status": "COMPLETED",
            "contract_value": 450000.00,
            "currency": "USD",
            "planned_team_size": 4,
            "current_team_size": 0
        },
        {
            "name": "Global Expansion - EMEA",
            "project_code": "EMEA-EXP", 
            "description": "Market expansion strategy for European markets",
            "client_name": "Internal - Business Development",
            "client_contact_email": "bizdev@inspira.com",
            "domain": "Business Strategy",
            "start_date": today + timedelta(days=30),
            "planned_end_date": today + timedelta(days=270),
            "status": "PLANNING",
            "contract_value": 600000.00,
            "currency": "USD",
            "planned_team_size": 3,
            "current_team_size": 0
        },
        {
            "name": "Blockchain Integration R&D",
            "project_code": "BLOCK-RD",
            "description": "Research and development for blockchain-based solutions",
            "client_name": "Internal - Research",
            "client_contact_email": "research@inspira.com",
            "domain": "Blockchain",
            "start_date": today - timedelta(days=150),
            "planned_end_date": None,
            "status": "ON_HOLD",
            "contract_value": 800000.00,
            "currency": "USD",
            "planned_team_size": 4,
            "current_team_size": 0
        }
    ]
    
    async with AsyncSessionLocal() as session:
        print("🚀 Creating Project Portfolio")
        print("=" * 50)
        
        created_projects = []
        
        for proj_data in projects_data:
            # Check if project already exists
            existing_proj = await session.execute(
                select(Project).where(Project.project_code == proj_data["project_code"])
            )
            if existing_proj.scalar_one_or_none():
                print(f"  ⏭️  Project {proj_data['name']} already exists")
                continue
            
            try:
                # Create project
                project = Project(
                    id=uuid4(),
                    name=proj_data["name"],
                    project_code=proj_data["project_code"],
                    description=proj_data["description"],
                    client_name=proj_data["client_name"],
                    client_contact_email=proj_data["client_contact_email"],
                    domain=proj_data["domain"],
                    start_date=proj_data["start_date"],
                    planned_end_date=proj_data["planned_end_date"],
                    actual_end_date=proj_data.get("actual_end_date"),
                    status=proj_data["status"],
                    contract_value=proj_data["contract_value"],
                    currency=proj_data["currency"],
                    planned_team_size=proj_data["planned_team_size"],
                    current_team_size=proj_data["current_team_size"],
                    created_at=datetime.utcnow()
                )
                
                session.add(project)
                created_projects.append((proj_data["name"], proj_data["status"], proj_data["contract_value"]))
                
                print(f"  ✅ Created: {proj_data['name']} ({proj_data['status']})")
                
            except Exception as e:
                print(f"  ❌ Failed to create {proj_data['name']}: {str(e)[:100]}...")
        
        await session.commit()
        
        # Final summary
        from sqlalchemy import func
        total_projects = await session.scalar(select(func.count(Project.id)))
        
        print(f"\n🎉 Project Creation Complete!")
        print(f"📊 Summary:")
        print(f"   - Created {len(created_projects)} new projects")
        print(f"   - Total projects in system: {total_projects}")
        
        # Project statistics
        project_statuses = {}
        total_value = 0
        
        for name, status, value in created_projects:
            project_statuses[status] = project_statuses.get(status, 0) + 1
            total_value += value
        
        print(f"\n💰 Total Portfolio Value: ${total_value:,.2f}")
        
        print(f"\n📊 Projects by Status:")
        for status, count in project_statuses.items():
            print(f"   📋 {status}: {count} projects")

if __name__ == "__main__":
    asyncio.run(create_projects())