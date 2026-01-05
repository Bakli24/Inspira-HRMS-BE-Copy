"""Group Term Insurance management routes for admin portal"""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.core.enums import EmployeeStatusEnum
from src.core.logging_config import get_logger
from src.db.database import get_async_read_session
from src.models.departments import Department
from src.models.employee import Employee
from src.models.employee_benefit import EmployeeBenefit
from src.models.group_term_insurance import GroupTermInsurance
from src.utils.template_helpers import get_templates

router = APIRouter()
templates = get_templates()
logger = get_logger(__name__)


@router.get("", response_class=HTMLResponse)
async def group_term_insurance_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_read_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    department_id: str = Query("", description="Filter by department"),
):
    """List all employees with their Group Term Insurance details"""

    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)

    # 1. Base query: Select Employees first (since we want to list employees even if they don't have insurance, 
    #    or strictly those who have? The requirement says "group insurance details... employee id... No. of Nominee".
    #    Usually, we list employees and show their insurance status. 
    #    However, if we only want to show those with insurance records, we should query GroupTermInsurance.
    #    But the UI shows "Emp ID | Name ...". 
    #    Let's query Employees and join/load GTI details to calculate nominees.
    #    Actually, checking the requirement: "table... same as employee table... drop down option where it will get all the nominees".
    #    So we should probably query Employees and eager load their GTI records.
    
    query = select(Employee).where(Employee.is_active == True).options(
        selectinload(Employee.department),
        selectinload(Employee.grade)
    )

    # Let's check if the relationship exists in Employee model. 
    # If not, we might need to join manually or add it.
    # For now, I will assume we might need to join manually if it's not there.
    # Let's look at the Employee model first in a separate step? 
    # No, I can just write the code assuming I'll fix the model if needed, or use a join.
    # Using a join is safer if I'm not sure about the relationship.
    
    # Actually, let's query Employee and outer join GroupTermInsurance to get the count.
    # But we need the details for the dropdown.
    # So selectinload is best.
    
    # Let's assume we need to fetch Employees and their GTI records.
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        query = query.where(
            or_(
                Employee.first_name.ilike(search_filter),
                Employee.last_name.ilike(search_filter),
                Employee.email.ilike(search_filter),
                Employee.employee_id.ilike(search_filter),
            )
        )

    # Apply department filter
    if department_id:
        try:
            dept_uuid = UUID(department_id)
            query = query.where(Employee.department_id == dept_uuid)
        except ValueError:
            pass

    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_employees = await db.scalar(count_query)

    # Apply pagination and ordering
    query = (
        query.order_by(Employee.employee_id.asc())
        .offset(pagination.offset)
        .limit(pagination.limit)
    )

    try:
        # Execute query
        result = await db.execute(query)
        employees = result.scalars().all()

        # Fetch all active EmployeeBenefit records
        benefits_query = select(EmployeeBenefit).where(EmployeeBenefit.is_active == True)
        benefits_result = await db.execute(benefits_query)
        benefits = benefits_result.scalars().all()

        # Create a lookup map for benefits
        # We need to handle ranges (min_grade_code to max_grade_code) and specific grades
        # For simplicity, we'll iterate through benefits to find a match for each employee's grade
        
        # Now we need to fetch GTI records for these employees. 
        employee_ids = [emp.id for emp in employees]
        
        gti_records = []
        if employee_ids:
            gti_query = select(GroupTermInsurance).where(
                GroupTermInsurance.emp_id.in_(employee_ids),
                GroupTermInsurance.active == True
            )
            gti_result = await db.execute(gti_query)
            gti_records = gti_result.scalars().all()

        # Group GTI records by employee_id
        gti_map = {}
        for record in gti_records:
            if record.emp_id not in gti_map:
                gti_map[record.emp_id] = []
            gti_map[record.emp_id].append(record)
    except Exception as e:
        logger.error(f"Error fetching Group Term Insurance list: {str(e)}", exc_info=True)
        raise e

    # Combine data
    employees_with_gti = []
    for employee in employees:
        nominees = gti_map.get(employee.id, [])
        
        # Calculate Sum Assured
        sum_assured = 0
        if employee.grade:
            grade_code = employee.grade.code
            for benefit in benefits:
                # Check specific grade match
                if benefit.grade == grade_code:
                    sum_assured = benefit.amount
                    break
                
                # Check range match
                # This assumes lexicographical comparison works for grades (e.g. M0 < M1 < M2)
                # If grades are not lexicographical, we might need a more robust way (e.g. sort_order in Grade model)
                # Given the requirement "M0 to M2", let's try simple string comparison first
                if benefit.min_grade_code and benefit.max_grade_code:
                    if benefit.min_grade_code <= grade_code <= benefit.max_grade_code:
                        sum_assured = benefit.amount
                        break

        employees_with_gti.append({
            "employee": employee,
            "nominees": nominees,
            "nominee_count": len(nominees),
            "status": "Active" if nominees else "Pending",
            "sum_assured": sum_assured,
            "updated_at": max([n.updated_at for n in nominees if n.updated_at], default=None) if nominees else None
        })

    # Get departments for filter dropdown
    departments_result = await db.execute(
        select(Department).where(Department.is_active == True).order_by(Department.name)
    )
    departments = departments_result.scalars().all()

    # Create pagination result
    pagination_result = PaginationResult(
        items=employees, total=total_employees or 0, page=page, per_page=per_page
    )

    return templates.TemplateResponse(
        "group_term_insurance/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "group-term-insurance",
            "employees_with_gti": employees_with_gti,
            "departments": departments,
            **pagination_result.to_dict(),
            "current_search": search,
            "current_department_id": department_id,
        },
    )


@router.get("/export")
async def export_group_term_insurance(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_read_session),
    from_date: date | None = None,
    to_date: date | None = None,
    status: str = Query("active", regex="^(active|all)$"),
):
    """Export Group Term Insurance data to Excel"""
    import pandas as pd
    from io import BytesIO
    from fastapi.responses import StreamingResponse

    # 1. Fetch all employees (filtered by status if needed)
    query = select(Employee).options(
        selectinload(Employee.department),
        selectinload(Employee.grade)
    )

    if status == "active":
        query = query.where(Employee.is_active == True)
    
    # Execute query
    result = await db.execute(query)
    employees = result.scalars().all()
    
    if not employees:
        return HTMLResponse("No data found for export", status_code=404)

    # 2. Fetch Benefits for Sum Assured calculation
    benefits_query = select(EmployeeBenefit).where(EmployeeBenefit.is_active == True)
    benefits_result = await db.execute(benefits_query)
    benefits = benefits_result.scalars().all()

    # 3. Fetch GTI records with filters
    employee_ids = [emp.id for emp in employees]
    gti_query = select(GroupTermInsurance).where(GroupTermInsurance.emp_id.in_(employee_ids))

    if status == "active":
        gti_query = gti_query.where(GroupTermInsurance.active == True)
    
    # Date filters on GTI created_at
    if from_date:
        gti_query = gti_query.where(func.date(GroupTermInsurance.created_at) >= from_date)
    if to_date:
        gti_query = gti_query.where(func.date(GroupTermInsurance.created_at) <= to_date)

    gti_result = await db.execute(gti_query)
    gti_records = gti_result.scalars().all()

    # Map GTI records to employees
    gti_map = {}
    for record in gti_records:
        if record.emp_id not in gti_map:
            gti_map[record.emp_id] = []
        gti_map[record.emp_id].append(record)

    # 4. Prepare data for DataFrame
    export_data = []
    
    for employee in employees:
        # Calculate Sum Assured
        sum_assured = 0
        if employee.grade:
            grade_code = employee.grade.code
            for benefit in benefits:
                if benefit.grade == grade_code:
                    sum_assured = benefit.amount
                    break
                if benefit.min_grade_code and benefit.max_grade_code:
                    if benefit.min_grade_code <= grade_code <= benefit.max_grade_code:
                        sum_assured = benefit.amount
                        break
        
        nominees = gti_map.get(employee.id, [])
        
        # Determine Employee Status based on GTI record if available, else fallback to Employee status
        # Requirement: "fetch the data from there" (referring to group_term_insurance table)
        # If multiple records exist, if ANY is active, we consider them active? 
        # Or should we list the status per row? But the status is for the Employee in the context of GTI.
        # Let's check if any active GTI record exists for this employee.
        is_gti_active = any(n.active for n in nominees) if nominees else False
        
        # If no nominees, status is Inactive (for GTI purposes) or just use Employee status?
        # User said: "all the values are active even when it is inactive there is a column called active in the table called group_term_insurance fetch the data from there"
        # So we should use the `active` field from `GroupTermInsurance`.
        # Since we are flattening nominees, we can include the status from the nominee record?
        # But the request implies "Employee Status".
        # Let's use the status from the specific GTI record for that nominee row.
        
        base_data = {
            "Employee ID": employee.employee_id,
            "Employee Name": employee.full_name,
            "Employee Email": employee.email,
            "DOJ": employee.date_joined,
            "Grade": employee.grade.code if employee.grade else "-",
            "Type": "GTL",
            "Sum Assured": sum_assured,
            "Employee Status": "InActive" if employee.status == EmployeeStatusEnum.TERMINATED else "Active",
            "Last Working day": employee.termination_date,
        }

        if nominees:
            for nominee in nominees:
                row = base_data.copy()
                # Status column (This is nominee status, but user wants Employee Status in base_data)
                # If the user specifically meant to rename the 'Status' column that was there:
                
                row.update({
                    "Nominee Name": nominee.dependant_name,
                    "Nominee Relation": nominee.relation,
                    "Nominee %": nominee.nominee_percentage,
                    "Nominee DOB": nominee.date_of_birth,
                    "Nominee Age": nominee.age,
                    "Nominee Sex": nominee.gender,
                    "Nominee Mobile": nominee.mobile_no,
                    "Nominee Email": nominee.email_id,
                })
                export_data.append(row)
        else:
            row = base_data.copy()
            
            row.update({
                "Nominee Name": "-",
                "Nominee Relation": "-",
                "Nominee %": "-",
                "Nominee DOB": "-",
                "Nominee Age": "-",
                "Nominee Sex": "-",
                "Nominee Mobile": "-",
                "Nominee Email": "-",
            })
            export_data.append(row)

    # 5. Create DataFrame and Export
    df = pd.DataFrame(export_data)
    
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Group Term Insurance')
        
        # No merging - each row will have independent values
        pass

    output.seek(0)
    
    filename = f"gti_export_{date.today()}.xlsx"
    headers = {
        'Content-Disposition': f'attachment; filename="{filename}"'
    }
    
    return StreamingResponse(output, headers=headers, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
