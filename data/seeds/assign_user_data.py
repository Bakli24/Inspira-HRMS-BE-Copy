#!/usr/bin/env python3
"""
User Data Assignment Script
Assigns departments, locations, projects, and managers to demo users
"""

import asyncio
import sys
import os
from datetime import datetime, date
from uuid import uuid4
import random

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '.'))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select, update, text
from src.core.config import get_settings
from src.models.employee import Employee
from src.models.rbac import Department
from src.models.location import Location
from src.models.project import Project

settings = get_settings()

async def assign_user_data():
    """Assign departments, locations, projects, and managers to demo users"""
    async_db_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_db_url)
    AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with AsyncSessionLocal() as session:
        print("👥 Assigning User Data Mappings")
        print("=" * 50)
        
        # Get all employees, departments, locations, and projects
        employees_result = await session.execute(select(Employee).order_by(Employee.created_at))
        employees = list(employees_result.scalars().all())
        
        departments_result = await session.execute(select(Department))
        departments = {dept.name: dept for dept in departments_result.scalars().all()}
        
        locations_result = await session.execute(select(Location))
        locations = {loc.name: loc for loc in locations_result.scalars().all()}
        
        projects_result = await session.execute(select(Project).where(Project.status == 'ACTIVE'))
        active_projects = list(projects_result.scalars().all())
        
        print(f"📊 Found {len(employees)} employees, {len(departments)} departments, {len(locations)} locations, {len(active_projects)} active projects")
        
        # Define specific user assignments
        user_assignments = {
            "sarah.johnson@inspira.com": {
                "department": "Human Resources",
                "location": "San Francisco HQ",
                "project": "Core Platform V3.0",
                "job_title": "HR Manager",
                "manager_email": None  # Top level
            },
            "raj.patel@inspira.com": {
                "department": "Human Resources", 
                "location": "Bangalore Office",
                "project": "Mobile App Redesign",
                "job_title": "HR Coordinator",
                "manager_email": "sarah.johnson@inspira.com"
            },
            "maria.garcia@inspira.com": {
                "department": "Operations",
                "location": "Madrid Office",  # Will fallback to closest
                "project": "Cloud Infrastructure Migration",
                "job_title": "Operations Manager",
                "manager_email": "sarah.johnson@inspira.com"
            },
            "james.smith@inspira.com": {
                "department": "Technology & Engineering",
                "location": "London Office",
                "project": "Core Platform V3.0",
                "job_title": "Technology Director",
                "manager_email": None  # Department head
            },
            "yuki.tanaka@inspira.com": {
                "department": "Technology & Engineering",
                "location": "Tokyo Office",
                "project": "Mobile App Redesign",
                "job_title": "Senior Developer",
                "manager_email": "james.smith@inspira.com"
            },
            "hans.mueller@inspira.com": {
                "department": "Technology & Engineering",
                "location": "Berlin Office",
                "project": "Enterprise Client Alpha Integration",
                "job_title": "Team Lead",
                "manager_email": "james.smith@inspira.com"
            },
            "fatima.alzahra@inspira.com": {
                "department": "Marketing",
                "location": "Dubai Office",
                "project": "Global Expansion - EMEA",
                "job_title": "Marketing Specialist",
                "manager_email": "maria.garcia@inspira.com"
            },
            "liam.oconnor@inspira.com": {
                "department": "Sales & Business Development", 
                "location": "Sydney Office",
                "project": "Enterprise Client Alpha Integration",
                "job_title": "Sales Representative",
                "manager_email": "maria.garcia@inspira.com"
            },
            "priya.sharma@inspira.com": {
                "department": "Finance & Accounting",
                "location": "Bangalore Office", 
                "project": "Cloud Infrastructure Migration",
                "job_title": "Financial Analyst",
                "manager_email": "sarah.johnson@inspira.com"
            },
            "jean.dupont@inspira.com": {
                "department": "Design & User Experience",
                "location": "Remote - Global",
                "project": "Mobile App Redesign",
                "job_title": "UX Designer",
                "manager_email": "james.smith@inspira.com"
            },
            "chen.wei@inspira.com": {
                "department": "Research & Development",
                "location": "Singapore Office",
                "project": "Blockchain Integration R&D",
                "job_title": "Research Engineer",
                "manager_email": "james.smith@inspira.com"
            },
            "sofia.rossi@inspira.com": {
                "department": "Content & Communications",
                "location": "Remote - Global",
                "project": "Global Expansion - EMEA",
                "job_title": "Content Specialist",
                "manager_email": "maria.garcia@inspira.com"
            },
            "ahmed.hassan@inspira.com": {
                "department": "Customer Success",
                "location": "Dubai Office",
                "project": "Enterprise Client Alpha Integration", 
                "job_title": "Customer Success Manager",
                "manager_email": "maria.garcia@inspira.com"
            },
            "anna.kowalski@inspira.com": {
                "department": "Quality Assurance",
                "location": "Berlin Office",
                "project": "Core Platform V3.0",
                "job_title": "QA Engineer",
                "manager_email": "james.smith@inspira.com"
            },
            "carlos.rodriguez@inspira.com": {
                "department": "Operations",
                "location": "São Paulo Office",
                "project": "Global Expansion - EMEA",
                "job_title": "Operations Coordinator", 
                "manager_email": "maria.garcia@inspira.com"
            }
        }
        
        # Create email to employee mapping
        employee_map = {emp.email: emp for emp in employees}
        
        # Helper function to find closest location
        def find_location(target_name):
            if target_name in locations:
                return locations[target_name]
            # Fallback to closest match or default
            for name, loc in locations.items():
                if any(word in name for word in target_name.split()):
                    return loc
            return locations.get("San Francisco HQ") or list(locations.values())[0]
        
        # Helper function to find project
        def find_project(target_name):
            for project in active_projects:
                if target_name in project.name:
                    return project
            return random.choice(active_projects) if active_projects else None
        
        updated_count = 0
        
        # Process each user assignment
        for email, assignment in user_assignments.items():
            if email not in employee_map:
                print(f"  ⚠️  Employee {email} not found")
                continue
                
            employee = employee_map[email]
            
            # Get department
            dept = departments.get(assignment["department"])
            if not dept:
                print(f"  ⚠️  Department {assignment['department']} not found for {email}")
                continue
            
            # Get location
            location = find_location(assignment["location"])
            
            # Get project
            project = find_project(assignment["project"])
            
            # Get manager
            manager_id = None
            if assignment["manager_email"] and assignment["manager_email"] in employee_map:
                manager_id = employee_map[assignment["manager_email"]].id
            
            # Update employee
            try:
                await session.execute(
                    update(Employee)
                    .where(Employee.id == employee.id)
                    .values(
                        department_id=dept.id,
                        base_location_id=location.id,
                        current_project_id=project.id if project else None,
                        manager_l1_id=manager_id,
                        job_title=assignment["job_title"]
                    )
                )
                
                updated_count += 1
                print(f"  ✅ Updated {employee.full_name}:")
                print(f"     - Department: {dept.name}")
                print(f"     - Location: {location.name}")
                print(f"     - Project: {project.name if project else 'None'}")
                print(f"     - Manager: {employee_map[assignment['manager_email']].full_name if assignment['manager_email'] and assignment['manager_email'] in employee_map else 'None'}")
                print(f"     - Job Title: {assignment['job_title']}")
                
            except Exception as e:
                print(f"  ❌ Failed to update {employee.full_name}: {str(e)[:100]}...")
        
        await session.commit()
        
        print(f"\n🎉 User Data Assignment Complete!")
        print(f"📊 Summary:")
        print(f"   - Updated {updated_count} employees with assignments")
        print(f"   - Assigned departments, locations, projects, and managers")
        print(f"   - Created realistic organizational hierarchy")
        
        # Show organizational structure
        print(f"\n🏢 Organizational Structure:")
        
        # Top level managers (no manager assigned)
        top_managers = []
        for email, assignment in user_assignments.items():
            if not assignment["manager_email"] and email in employee_map:
                emp = employee_map[email]
                dept_name = assignment["department"]
                top_managers.append(f"{emp.full_name} - {assignment['job_title']} ({dept_name})")
        
        for manager in top_managers:
            print(f"   👤 {manager}")
            
            # Find their reports
            for email, assignment in user_assignments.items():
                if assignment["manager_email"]:
                    if assignment["manager_email"] in employee_map:
                        mgr = employee_map[assignment["manager_email"]]
                        if mgr.full_name in manager:
                            emp = employee_map[email]
                            print(f"      └── {emp.full_name} - {assignment['job_title']} ({assignment['department']})")

if __name__ == "__main__":
    asyncio.run(assign_user_data())