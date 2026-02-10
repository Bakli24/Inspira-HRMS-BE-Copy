"""
Excel Import Script for Employees and Dependants
------------------------------------------------
1. Load Employee and Dependant data from Excel
2. Prepare Employee objects and insert new ones
3. Prepare Mediclaim & Term Insurance objects
4. Link dependants to employees
5. Bulk insert new dependants
"""

import pandas as pd
from datetime import date
import asyncio
from sqlalchemy import select
from src.models import Employee, GroupMediclaimPolicy, GroupTermInsurance
from src.db.database import AsyncSessionLocal

# ---------------------------- CONFIG ----------------------------
EMPLOYEE_STATUS_MAP = {
    "active": "ACTIVE",
    "inactive": "INACTIVE",
    "terminated": "TERMINATED",
    "on notice": "ON_NOTICE",
}

EXCEL_PATH = r"C:\Users\TanishqBakliwal\Downloads\gti_export_2026-01-14.xlsx"

# ---------------------------- LOAD EXCEL ----------------------------
print("📄 Loading Excel file...")
df = pd.read_excel(EXCEL_PATH)
print("✅ Excel loaded successfully")
print("Columns found in Excel:", df.columns.tolist())

# ---------------------------- PROCESS EMPLOYEES ----------------------------
# Filter Employee rows
employee_df = df[df['Employee/ Dependant'] == 'Employee'].copy()

# Split full name into first_name and last_name
employee_df[['first_name', 'last_name']] = employee_df['Employee name / Dependant name'].str.split(' ', n=1, expand=True)

# Rename Excel columns to match Employee model
employee_df = employee_df.rename(columns={
    'Employee ID': 'employee_id',
    'DOB': 'date_of_birth',
    'Employee Status': 'status',
    'Last Working day': 'termination_date'
})

# Prepare Employee objects
employee_objects = []
for _, row in employee_df.iterrows():
    # Termination date handling
    termination_date = pd.to_datetime(row['termination_date'], errors='coerce')
    termination_date = termination_date.date() if pd.notna(termination_date) else None

    # Map status
    raw_status = str(row['status']).strip().lower() if pd.notna(row['status']) else None
    status = EMPLOYEE_STATUS_MAP.get(raw_status)

    # Prepare email
    raw_email = str(row.get('Unnamed: 8', '')).strip().lower() if pd.notna(row.get('Unnamed: 8')) else None
    email = raw_email if raw_email and '@' in raw_email else f"{row['employee_id'].lower()}@placeholder.local"
    username = email

    # Create Employee object
    emp = Employee(
        employee_id=str(row['employee_id']).strip(),
        first_name=str(row['first_name']).strip(),
        last_name=str(row['last_name']).strip(),
        preferred_name=str(row['Employee name / Dependant name']).strip() if pd.notna(row['Employee name / Dependant name']) else None,
        status=status,
        email=email,
        username=username,
        date_joined=date.today(),
        date_of_birth=pd.to_datetime(row['date_of_birth'], dayfirst=True, errors='coerce').date() if pd.notna(row['date_of_birth']) else None,
        termination_date=termination_date
    )
    employee_objects.append(emp)

print(f"Prepared {len(employee_objects)} Employee objects")
for emp in employee_objects[:5]:  # Print sample
    print(emp.employee_id, emp.first_name, emp.last_name, emp.status, emp.date_of_birth, emp.termination_date)

# ---------------------------- ASYNC HELPERS ----------------------------
async def get_existing_employee_ids():
    """Return a set of employee IDs already in DB"""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Employee.employee_id))
        return {row[0] for row in result.all()}

async def get_existing_emails():
    """Return a set of emails already in DB"""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Employee.email))
        return {row[0] for row in result if row[0]}

async def filter_new_employees(employees):
    """Filter out employees already in DB by ID or email"""
    existing_ids = await get_existing_employee_ids()
    existing_emails = await get_existing_emails()

    new_emps = [emp for emp in employees if emp.employee_id not in existing_ids and emp.email not in existing_emails]

    print("Employees in Excel:", len(employees))
    print("Already in DB (by ID or email):", len(employees) - len(new_emps))
    print("New to insert:", len(new_emps))

    return new_emps

async def bulk_insert_employees(employees):
    """Insert a list of Employee objects into DB"""
    if not employees:
        print("ℹ️ No new employees to insert. Database already up to date.")
        return
    async with AsyncSessionLocal() as session:
        try:
            session.add_all(employees)
            await session.commit()
            print(f"✅ Successfully inserted {len(employees)} employees")
        except Exception as e:
            await session.rollback()
            print("❌ Bulk insert failed:", e)
            raise

async def run_bulk_insert():
    """Filter and insert employees"""
    new_employees = await filter_new_employees(employee_objects)
    await bulk_insert_employees(new_employees)

# ---------------------------- PROCESS DEPENDANTS ----------------------------
dependant_df = df[df['Employee/ Dependant'] != 'Employee'].copy()
print("Total dependant rows:", len(dependant_df))

# Split by insurance type
mediclaim_df = dependant_df[dependant_df['Type'] == 'MEDICLAIM']
term_df = dependant_df[dependant_df['Type'] == 'TERM']

# Create Mediclaim objects
mediclaim_objects = [
    GroupMediclaimPolicy(
        employee_id=str(row['Employee ID']).strip(),
        dependant_name=str(row['Employee name / Dependant name']).strip(),
        relation=row.get('Relation'),
        nominee_dob=pd.to_datetime(row.get('Nominee DOB'), dayfirst=True, errors='coerce').date() if pd.notna(row.get('Nominee DOB')) else None,
        nominee_age=row.get('Nominee Age'),
        nominee_sex=row.get('Nominee Sex'),
        nominee_email=row.get('Nominee Email'),
        nominee_mobile=row.get('Nominee Mobile'),
    )
    for _, row in mediclaim_df.iterrows()
]

# Create Term Insurance objects
term_objects = [
    GroupTermInsurance(
        employee_id=str(row['Employee ID']).strip(),
        dependant_name=str(row['Employee name / Dependant name']).strip(),
        relation=row.get('Relation'),
        nominee_dob=pd.to_datetime(row.get('Nominee DOB'), dayfirst=True, errors='coerce').date() if pd.notna(row.get('Nominee DOB')) else None,
        nominee_age=row.get('Nominee Age'),
        nominee_sex=row.get('Nominee Sex'),
        nominee_email=row.get('Nominee Email'),
        nominee_mobile=row.get('Nominee Mobile'),
        sum_assured=row.get('Sum Assured'),
        nominee_percentage=row.get('Nominee Percentage')
    )
    for _, row in term_df.iterrows()
]

# ---------------------------- DEPENDANT ASYNC HELPERS ----------------------------
async def filter_new_dependants(objects, model):
    """Filter dependants that are not already in DB"""
    async with AsyncSessionLocal() as session:
        new_objects = []
        for obj in objects:
            stmt = select(model).where(
                (model.employee_id == obj.employee_id) &
                (model.dependant_name == obj.dependant_name)
            )
            result = await session.execute(stmt)
            if not result.scalars().first():
                new_objects.append(obj)
        return new_objects

async def bulk_insert_dependants(objects):
    """Insert a list of dependant objects into DB"""
    if not objects:
        print("ℹ️ No new dependant records to insert")
        return
    async with AsyncSessionLocal() as session:
        try:
            session.add_all(objects)
            await session.commit()
            print(f"✅ Inserted {len(objects)} dependant records successfully")
        except Exception as e:
            await session.rollback()
            print("❌ Failed to insert dependants:", e)

async def run_dependant_insert():
    """Filter and insert all dependants"""
    new_mediclaim = await filter_new_dependants(mediclaim_objects, GroupMediclaimPolicy)
    new_term = await filter_new_dependants(term_objects, GroupTermInsurance)
    print(f"New Mediclaim to insert: {len(new_mediclaim)}")
    print(f"New Term Insurance to insert: {len(new_term)}")
    await bulk_insert_dependants(new_mediclaim)
    await bulk_insert_dependants(new_term)

# ---------------------------- LINK DEPENDANTS TO EMPLOYEES ----------------------------
async def link_dependants_to_employees():
    """Assign Employee objects to their dependants for relationship mapping"""
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Employee))
        employees_list = result.scalars().all()
        employees_dict = {emp.employee_id: emp for emp in employees_list}

        for dep in mediclaim_objects + term_objects:
            emp = employees_dict.get(dep.employee_id)
            if emp:
                dep.employee = emp
                session.add(dep)

        try:
            await session.commit()
            print("✅ All dependants linked to employees successfully")
        except Exception as e:
            await session.rollback()
            print("❌ Failed to link dependants:", e)

# ---------------------------- MAIN RUNNER ----------------------------
async def main():
    await run_bulk_insert()               # Insert employees
    await link_dependants_to_employees() # Link dependants
    await run_dependant_insert()          # Insert dependants
    print("🎉 Excel import completed successfully!")

if __name__ == "__main__":
    asyncio.run(main())
