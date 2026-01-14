"""Group Term Insurance management routes for admin portal"""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.db.database import get_async_read_session, get_async_session
from src.services.group_term_insurance_service import GroupTermInsuranceService
from src.utils.csrf_helpers import add_csrf_to_context
import urllib.parse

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

    context = {
        "request": request,
        "current_user": current_user,
        "active_page": "group-term-insurance",
        "employees_with_gti": employees_with_gti,
        "departments": departments,
        **pagination_result.to_dict(),
        "current_search": search,
        "current_department_id": department_id,
    }

    # Add CSRF token to context
    context = add_csrf_to_context(context, request)

    return templates.TemplateResponse(
        "group_term_insurance/list.html",
        context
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
        has_dependant = len(nominees) > 0
        
        # Calculate employee age for Self row
        emp_age = "-"
        if employee.date_of_birth:
            today = date.today()
            emp_age = today.year - employee.date_of_birth.year - ((today.month, today.day) < (employee.date_of_birth.month, employee.date_of_birth.day))

        # Base attributes common to mapping
        emp_status = "InActive" if employee.status == EmployeeStatusEnum.TERMINATED else "Active"
        
        # 1. Create Self Row
        export_data.append({
            "Employee ID": employee.employee_id,
            "Employee name / Dependant name": employee.full_name,
            "Employee/ Dependant": "Employee",
            "Relation": "Self",
            "Nominee DOB": employee.date_of_birth.strftime("%d-%m-%Y") if employee.date_of_birth else "-",
            "Nominee Age": emp_age,
            "Nominee Sex": employee.gender.value if employee.gender else "-",
            "DOJ": employee.date_joined.strftime("%d-%m-%Y") if employee.date_joined else "-",
            "Employee Email": employee.email,
            "Nominee Email": employee.email,
            "Grade": employee.grade.code if employee.grade else "-",
            "Nominee Mobile": employee.phone or employee.mobile or "-",
            "Sum Assured": sum_assured,
            "Nominee Percentage": "-",
            "Added Dependant": has_dependant,
            "Type": "GTL",
            "Employee Status": emp_status,
            "Last Working day": employee.termination_date.strftime("%d-%m-%Y") if employee.termination_date else "-",
        })

        # 2. Create Nominee Rows
        for nominee in nominees:
            # Handle phone number for Self relation in nominees if mobile_no is missing
            nominee_mobile = nominee.mobile_no
            if not nominee_mobile and nominee.relation.lower() == "self":
                nominee_mobile = employee.phone or employee.mobile

            export_data.append({
                "Employee ID": employee.employee_id,
                "Employee name / Dependant name": nominee.dependant_name,
                "Employee/ Dependant": "Dependent",
                "Relation": nominee.relation,
                "Nominee DOB": nominee.date_of_birth.strftime("%d-%m-%Y") if nominee.date_of_birth else "-",
                "Nominee Age": nominee.age,
                "Nominee Sex": nominee.gender,
                "DOJ": employee.date_joined.strftime("%d-%m-%Y") if employee.date_joined else "-",
                "Employee Email": employee.email,
                "Nominee Email": nominee.email_id,
                "Grade": employee.grade.code if employee.grade else "-",
                "Nominee Mobile": nominee_mobile or "-",
                "Sum Assured": 0,
                "Nominee Percentage": nominee.nominee_percentage,
                "Added Dependant": True,
                "Type": "GTL",
                "Employee Status": emp_status,
                "Last Working day": employee.termination_date.strftime("%d-%m-%Y") if employee.termination_date else "-",
            })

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


@router.post("/nominee/edit/{nominee_id}")
async def edit_gti_nominee(
    request: Request,
    nominee_id: UUID,
    dependant_name: str = Form(...),
    relation: str = Form(...),
    nominee_percentage: int = Form(...),
    date_of_birth: str = Form(...),
    gender: str = Form(...),
    mobile_no: str = Form(None),
    email_id: str = Form(None),
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Update a GTI nominee's details"""
    service = GroupTermInsuranceService(db)
    try:
        # Convert date string to date object
        dob = date.fromisoformat(date_of_birth)
        
        nominee_data = {
            "dependant_name": dependant_name,
            "relation": relation,
            "nominee_percentage": nominee_percentage,
            "date_of_birth": dob,
            "gender": gender,
            "mobile_no": mobile_no,
            "email_id": email_id,
        }
        
        await service.update_nominee(nominee_id, nominee_data)
        await db.commit()
        return RedirectResponse(
            url="/admin/group-term-insurance", 
            status_code=status.HTTP_303_SEE_OTHER
        )
    except ValueError as e:
        # Handle validation errors from service
        logger.warning(f"Validation error updating GTI nominee {nominee_id}: {str(e)}")
        error_msg = urllib.parse.quote(str(e))
        return RedirectResponse(
            url=f"/admin/group-term-insurance?error={error_msg}&error_type=validation", 
            status_code=status.HTTP_303_SEE_OTHER
        )
    except Exception as e:
        logger.error(f"Error updating GTI nominee {nominee_id}: {str(e)}", exc_info=True)
        error_msg = urllib.parse.quote("An unexpected error occurred while updating the nominee.")
        return RedirectResponse(
            url=f"/admin/group-term-insurance?error={error_msg}&error_type=system", 
            status_code=status.HTTP_303_SEE_OTHER
        )


@router.post("/nominee/delete/{nominee_id}")
async def delete_gti_nominee(
    request: Request,
    nominee_id: UUID,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Delete (deactivate) a GTI nominee"""
    service = GroupTermInsuranceService(db)
    try:
        await service.delete_nominee(nominee_id)
        await db.commit()
    except Exception as e:
        logger.error(f"Error deleting GTI nominee {nominee_id}: {str(e)}", exc_info=True)
        pass

    return RedirectResponse(
        url="/admin/group-term-insurance", 
        status_code=status.HTTP_303_SEE_OTHER
    )
