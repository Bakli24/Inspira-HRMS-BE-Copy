"""Group Mediclaim Policy management routes for admin portal"""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.db.database import get_async_read_session, get_async_session
from src.services.group_mediclaim_policy_service import GroupMediclaimPolicyService
from src.utils.csrf_helpers import add_csrf_to_context

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.core.enums import EmployeeStatusEnum
from src.core.logging_config import get_logger
from src.db.database import get_async_read_session
from src.models.departments import Department
from src.models.employee import Employee
from src.models.employee_benefit import EmployeeBenefit
from src.models.group_mediclaim_policy import GroupMediclaimPolicy
from src.utils.template_helpers import get_templates

router = APIRouter()
templates = get_templates()
logger = get_logger(__name__)


@router.get("", response_class=HTMLResponse)
async def group_mediclaim_policy_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_read_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    department_id: str = Query("", description="Filter by department"),
):
    """List all employees with their Group Mediclaim Policy details"""

    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)

    # Base query
    query = select(Employee).where(Employee.is_active == True).options(
        selectinload(Employee.department),
        selectinload(Employee.grade)
    )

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

        # Fetch all active EmployeeBenefit records for GMC
        benefits_query = select(EmployeeBenefit).where(
            EmployeeBenefit.is_active == True,
            EmployeeBenefit.policy_type == "GMC"
        )
        benefits_result = await db.execute(benefits_query)
        benefits = benefits_result.scalars().all()

        # Fetch GMC records for these employees
        employee_ids = [emp.id for emp in employees]
        
        gmc_records = []
        if employee_ids:
            gmc_query = select(GroupMediclaimPolicy).where(
                GroupMediclaimPolicy.emp_id.in_(employee_ids),
                GroupMediclaimPolicy.active == True
            )
            gmc_result = await db.execute(gmc_query)
            gmc_records = gmc_result.scalars().all()

        # Group GMC records by employee_id
        gmc_map = {}
        for record in gmc_records:
            if record.emp_id not in gmc_map:
                gmc_map[record.emp_id] = []
            gmc_map[record.emp_id].append(record)
    except Exception as e:
        logger.error(f"Error fetching Group Mediclaim Policy list: {str(e)}", exc_info=True)
        raise e

    # Combine data
    employees_with_gmc = []
    for employee in employees:
        nominees = gmc_map.get(employee.id, [])
        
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
                if benefit.min_grade_code and benefit.max_grade_code:
                    if benefit.min_grade_code <= grade_code <= benefit.max_grade_code:
                        sum_assured = benefit.amount
                        break

        employees_with_gmc.append({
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
        "active_page": "group-mediclaim-policy",
        "employees_with_gmc": employees_with_gmc,
        "departments": departments,
        **pagination_result.to_dict(),
        "current_search": search,
        "current_department_id": department_id,
    }
    
    # Add CSRF token to context
    context = add_csrf_to_context(context, request)

    return templates.TemplateResponse(
        "group_mediclaim_policy/list.html",
        context
    )


@router.get("/export")
async def export_group_mediclaim_policy(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_read_session),
    from_date: date | None = None,
    to_date: date | None = None,
    status: str = Query("active", regex="^(active|all)$"),
):
    """Export Group Mediclaim Policy data to Excel"""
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

    # 2. Fetch Benefits for Sum Assured calculation (GMC)
    benefits_query = select(EmployeeBenefit).where(
        EmployeeBenefit.is_active == True,
        EmployeeBenefit.policy_type == "GMC"
    )
    benefits_result = await db.execute(benefits_query)
    benefits = benefits_result.scalars().all()

    # 3. Fetch GMC records with filters
    employee_ids = [emp.id for emp in employees]
    gmc_query = select(GroupMediclaimPolicy).where(GroupMediclaimPolicy.emp_id.in_(employee_ids))

    if status == "active":
        gmc_query = gmc_query.where(GroupMediclaimPolicy.active == True)
    
    # Date filters on GMC created_at
    if from_date:
        gmc_query = gmc_query.where(func.date(GroupMediclaimPolicy.created_at) >= from_date)
    if to_date:
        gmc_query = gmc_query.where(func.date(GroupMediclaimPolicy.created_at) <= to_date)

    gmc_result = await db.execute(gmc_query)
    gmc_records = gmc_result.scalars().all()

    # Map GMC records to employees
    gmc_map = {}
    for record in gmc_records:
        if record.emp_id not in gmc_map:
            gmc_map[record.emp_id] = []
        gmc_map[record.emp_id].append(record)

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
        
        nominees = gmc_map.get(employee.id, [])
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
            "Added Dependant": has_dependant,
            "Type": "GMC",
            "Employee Status": emp_status,
            "Last Working day": employee.termination_date.strftime("%d-%m-%Y") if employee.termination_date else "-",
        })

        # 2. Create Nominee Rows
        for nominee in nominees:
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
                "Nominee Email": employee.email,
                "Grade": employee.grade.code if employee.grade else "-",
                "Nominee Mobile": employee.phone or employee.mobile or "-",
                "Sum Assured": 0,
                "Added Dependant": True,
                "Type": "GMC",
                "Employee Status": emp_status,
                "Last Working day": employee.termination_date.strftime("%d-%m-%Y") if employee.termination_date else "-",
            })

    # 5. Create DataFrame and Export
    df = pd.DataFrame(export_data)
    
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Group Mediclaim Policy')
        
        # No merging - each row will have independent values
        pass

    output.seek(0)
    
    filename = f"gmc_export_{date.today()}.xlsx"
    headers = {
        'Content-Disposition': f'attachment; filename="{filename}"'
    }
    
    return StreamingResponse(output, headers=headers, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@router.post("/nominee/edit/{nominee_id}")
async def edit_gmc_nominee(
    request: Request,
    nominee_id: UUID,
    dependant_name: str = Form(...),
    relation: str = Form(...),
    date_of_birth: str = Form(...),
    gender: str = Form(...),
    mobile_no: str = Form(None),
    email_id: str = Form(None),
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Update a GMC nominee's details"""
    service = GroupMediclaimPolicyService(db)
    try:
        # Convert date string to date object
        dob = date.fromisoformat(date_of_birth)
        
        nominee_data = {
            "dependant_name": dependant_name,
            "relation": relation,
            "date_of_birth": dob,
            "gender": gender,
            "mobile_no": mobile_no,
            "email_id": email_id,
        }
        
        await service.update_nominee(nominee_id, nominee_data)
        await db.commit()
    except Exception as e:
        logger.error(f"Error updating GMC nominee {nominee_id}: {str(e)}", exc_info=True)
        pass

    return RedirectResponse(
        url="/admin/group-mediclaim-policy", 
        status_code=status.HTTP_303_SEE_OTHER
    )


@router.post("/nominee/delete/{nominee_id}")
async def delete_gmc_nominee(
    request: Request,
    nominee_id: UUID,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Delete (deactivate) a GMC nominee"""
    service = GroupMediclaimPolicyService(db)
    try:
        await service.delete_nominee(nominee_id)
        await db.commit()
    except Exception as e:
        logger.error(f"Error deleting GMC nominee {nominee_id}: {str(e)}", exc_info=True)
        pass

    return RedirectResponse(
        url="/admin/group-mediclaim-policy", 
        status_code=status.HTTP_303_SEE_OTHER
    )
