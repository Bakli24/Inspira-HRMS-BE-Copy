"""
Create test employees from the shift Excel file for testing shift assignment functionality.
This script creates employees with the exact Employee IDs from the Excel file.
"""

import asyncio
import pandas as pd
import bcrypt
from sqlalchemy import select
from datetime import datetime, date
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.rbac import Department, AuditLog
from src.models.location import Location
from src.models.country import Country
from src.core.enums import EmployeeStatusEnum, EmploymentTypeEnum, GenderEnum, LocationTypeEnum, AuditActionEnum


class TestEmployeeSeeder:
    """Seeder for creating test employees from Excel data"""
    
    def __init__(self):
        self.excel_file = 'data/seeds/data/shift-masked.xlsx'
        
    async def create_locations_and_departments(self, session) -> dict:
        """Create required locations and departments"""
        
        # Get or create India country
        result = await session.execute(select(Country).where(Country.iso_code_2 == 'IN'))
        india = result.scalar_one_or_none()
        if not india:
            india = Country(
                name="India",
                iso_code_2="IN",
                iso_code_3="IND",
                phone_code="+91",
                currency_code="INR",
                currency_symbol="₹",
                is_active=True
            )
            session.add(india)
            await session.flush()
            
        # Location mapping
        location_data = {
            'CHE': {'name': 'Chennai', 'city': 'Chennai'},
            'HYD': {'name': 'Hyderabad', 'city': 'Hyderabad'}, 
            'MUM': {'name': 'Mumbai', 'city': 'Mumbai'},
            'CHN': {'name': 'Chennai Office 2', 'city': 'Chennai'}
        }
        
        locations = {}
        for code, data in location_data.items():
            result = await session.execute(select(Location).where(Location.location_code == code))
            location = result.scalar_one_or_none()
            if not location:
                location = Location(
                    name=data['name'],
                    location_code=code,
                    city=data['city'],
                    country_id=india.id,
                    location_type=LocationTypeEnum.BRANCH_OFFICE,
                    address_line1=f"{data['city']} Office",
                    state="TamilNadu" if code == 'CHE' else "Telangana" if code == 'HYD' else "Maharashtra" if code == 'MUM' else "TamilNadu",
                    postal_code="600001" if code == 'CHE' else "500001" if code == 'HYD' else "400001" if code == 'MUM' else "600002",
                    is_active=True
                )
                session.add(location)
                await session.flush()
            locations[code] = location
            
        # Department mapping
        dept_data = [
            'Endpoint Security',
            'IDM Security', 
            'Network Security'
        ]
        
        departments = {}
        for dept_name in dept_data:
            result = await session.execute(select(Department).where(Department.name == dept_name))
            department = result.scalar_one_or_none()
            if not department:
                department = Department(
                    name=dept_name,
                    code=dept_name.replace(' ', '_').upper(),
                    description=f"{dept_name} Department",
                    is_active=True
                )
                session.add(department)
                await session.flush()
            departments[dept_name] = department
            
        await session.commit()
        return locations, departments
    
    async def load_excel_data(self) -> pd.DataFrame:
        """Load and clean Excel data"""
        # Read Excel file
        df = pd.read_excel(self.excel_file, header=0)
        
        # Set proper column names
        columns = ['SR_NO', 'CLIENT', 'EMP_ID', 'LOCATION', 'DEPARTMENT', 'ROLE', 'NAME']
        for day in range(1, 32):
            columns.append(f'2025-05-{day:02d}')
        df.columns = columns[:len(df.columns)]
        
        # Clean data - remove header rows and empty rows
        df_clean = df.dropna(subset=['EMP_ID']).reset_index(drop=True)
        df_clean = df_clean[df_clean['EMP_ID'] != 'EMP. ID'].reset_index(drop=True)
        
        return df_clean
        
    async def create_employees(self, session, df: pd.DataFrame, locations: dict, departments: dict):
        """Create employee records from Excel data"""
        
        created_count = 0
        updated_count = 0
        
        for _, row in df.iterrows():
            emp_id = row['EMP_ID']
            name = row['NAME']
            location_code = row['LOCATION']
            dept_name = row['DEPARTMENT']
            role = row['ROLE']
            
            # Skip if department is NaN
            if pd.isna(dept_name):
                print(f"⚠️  Skipping {emp_id} - No department specified")
                continue
                
            # Check if employee exists
            result = await session.execute(select(Employee).where(Employee.employee_id == emp_id))
            existing_employee = result.scalar_one_or_none()
            
            if existing_employee:
                print(f"📝 Employee {emp_id} already exists, updating...")
                # Update existing employee - parse name parts
                name_parts = name.split()
                first_name = name_parts[0] if name_parts else "Test"
                last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else "Employee"
                
                existing_employee.first_name = first_name
                existing_employee.last_name = last_name
                if location_code in locations:
                    existing_employee.base_location_id = locations[location_code].id
                if dept_name in departments:
                    existing_employee.department_id = departments[dept_name].id
                
                # Create audit log for employee update
                audit_log = AuditLog(
                    employee_id=existing_employee.id,
                    action=AuditActionEnum.UPDATE.value,
                    resource_type="employee",
                    resource_id=str(existing_employee.id),
                    details=f"Updated employee via Excel import: {existing_employee.full_name} ({existing_employee.email}) - Employee ID: {emp_id}",
                    ip_address="127.0.0.1"  # Script execution
                )
                session.add(audit_log)
                
                updated_count += 1
                continue
            
            # Parse name
            name_parts = name.split()
            first_name = name_parts[0] if name_parts else "Test"
            last_name = " ".join(name_parts[1:]) if len(name_parts) > 1 else "Employee"
            
            # Create email from name and emp_id
            email_name = name.lower().replace(' ', '.')
            email = f"{email_name}@testcompany.com"
            
            # Create username from emp_id
            username = emp_id.lower()
            
            # Hash default password (employee_id)
            password_hash = bcrypt.hashpw(emp_id.encode(), bcrypt.gensalt()).decode()
            
            # Determine if HR or Manager based on role
            is_hr = role in ['DM Lead']
            is_manager = role in ['L3', 'DM Lead']
            
            # Create employee
            employee = Employee(
                employee_id=emp_id,
                first_name=first_name,
                last_name=last_name,
                email=email,
                username=username,
                password_hash=password_hash,
                is_password_set=True,
                title="Mr." if 'Arjun' in name or 'Rohan' in name else "Ms.",  # Simple gender assumption
                date_joined=date(2024, 1, 1),  # Default join date
                employment_type=EmploymentTypeEnum.FULL_TIME,
                status=EmployeeStatusEnum.ACTIVE,
                job_title=f"{role} - {dept_name}",
                is_active=True,
                is_hr=is_hr,
                is_manager=is_manager,
                is_system_user=True,  # Allow login
                base_location_id=locations.get(location_code).id if location_code in locations else None,
                department_id=departments.get(dept_name).id if dept_name in departments else None,
            )
            
            session.add(employee)
            await session.flush()  # Get the employee ID for audit log
            
            # Create audit log for new employee creation
            audit_log = AuditLog(
                employee_id=employee.id,
                action=AuditActionEnum.CREATE.value,
                resource_type="employee",
                resource_id=str(employee.id),
                details=f"Created employee via Excel import: {employee.full_name} ({employee.email}) - Employee ID: {emp_id}, Department: {dept_name}, Location: {location_code}",
                ip_address="127.0.0.1"  # Script execution
            )
            session.add(audit_log)
            
            created_count += 1
            print(f"✨ Created employee: {name} ({emp_id}) - {role}")
            
        await session.commit()
        
        print(f"\n✅ Employee creation completed!")
        print(f"📊 Summary:")
        print(f"   - Created: {created_count} employees")
        print(f"   - Updated: {updated_count} employees")
        print(f"   - Total: {created_count + updated_count} employees processed")
        print(f"   - Audit logs created: {created_count + updated_count} entries")
        
        return created_count, updated_count
        
    async def display_summary(self, session):
        """Display summary of created employees"""
        print(f"\n📈 Employee Summary:")
        
        # Get employees with eager loading of relationships
        from sqlalchemy.orm import selectinload
        result = await session.execute(
            select(Employee)
            .options(selectinload(Employee.department), selectinload(Employee.base_location))
            .where(Employee.is_active == True)
        )
        employees = result.scalars().all()
        
        dept_counts = {}
        location_counts = {}
        role_counts = {}
        
        for emp in employees:
            # Department count
            dept_name = emp.department.name if emp.department else "No Department"
            dept_counts[dept_name] = dept_counts.get(dept_name, 0) + 1
            
            # Location count  
            loc_name = emp.base_location.name if emp.base_location else "No Location"
            location_counts[loc_name] = location_counts.get(loc_name, 0) + 1
            
            # Role count (from job title)
            if emp.job_title:
                role = emp.job_title.split(' - ')[0] if ' - ' in emp.job_title else emp.job_title
                role_counts[role] = role_counts.get(role, 0) + 1
        
        print("   By Department:")
        for dept, count in dept_counts.items():
            print(f"     - {dept}: {count}")
            
        print("   By Location:")
        for loc, count in location_counts.items():
            print(f"     - {loc}: {count}")
            
        print("   By Role:")
        for role, count in role_counts.items():
            print(f"     - {role}: {count}")
            
        print(f"\n🔐 Login Information:")
        print(f"   - Username: [employee_id] (e.g., empid4563)")
        print(f"   - Password: [employee_id] (e.g., EMPID4563)")
        print(f"   - All employees can login to test shift assignments")


async def run_employee_seeder():
    """Main function to run the employee seeder"""
    seeder = TestEmployeeSeeder()
    
    async for session in get_async_session():
        try:
            print("🏢 Creating Test Employees from Excel Data")
            print("=" * 50)
            
            # Create required locations and departments
            print("1️⃣ Creating locations and departments...")
            locations, departments = await seeder.create_locations_and_departments(session)
            print(f"   ✅ Created {len(locations)} locations and {len(departments)} departments")
            
            # Load Excel data
            print("2️⃣ Loading Excel data...")
            df = await seeder.load_excel_data()
            print(f"   ✅ Loaded {len(df)} employee records from Excel")
            
            # Create employees
            print("3️⃣ Creating employees...")
            created, updated = await seeder.create_employees(session, df, locations, departments)
            
            # Display summary
            await seeder.display_summary(session)
            
        except Exception as e:
            print(f"❌ Error during employee creation: {str(e)}")
            await session.rollback()
            raise
        finally:
            await session.close()


if __name__ == "__main__":
    print("🏢 Inspira HRMS - Test Employee Seeder from Excel")
    print("=" * 50)
    asyncio.run(run_employee_seeder())