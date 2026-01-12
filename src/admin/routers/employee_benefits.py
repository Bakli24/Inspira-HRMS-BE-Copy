from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.admin.dependencies.auth import require_admin
from src.core.logging_config import get_logger
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.employee_benefit import EmployeeBenefit
from src.utils.template_helpers import get_templates

router = APIRouter()
templates = get_templates()
logger = get_logger(__name__)


@router.get("", response_class=HTMLResponse)
async def list_employee_benefits(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """List all active employee benefits"""
    query = select(EmployeeBenefit).where(EmployeeBenefit.is_active == True).order_by(EmployeeBenefit.created_at.desc())
    result = await db.execute(query)
    all_benefits = result.scalars().all()

    gtl_benefits = [b for b in all_benefits if b.policy_type == "GTL"]
    gmc_benefits = [b for b in all_benefits if b.policy_type == "GMC"]

    return templates.TemplateResponse(
        "employee_benefits/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "employee-benefits",
            "gtl_benefits": gtl_benefits,
            "gmc_benefits": gmc_benefits,
            "date_today": date.today(),
        },
    )


@router.post("/create", response_class=HTMLResponse)
async def create_employee_benefit(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Create a new employee benefit"""
    try:
        form_data = await request.form()
        logger.info(f"Form data keys received: {list(form_data.keys())}")
        
        min_grade_code = form_data.get("min_grade_code")
        max_grade_code = form_data.get("max_grade_code")
        grade = form_data.get("grade")
        amount_str = form_data.get("amount")
        valid_from_str = form_data.get("valid_from")
        policy_type = form_data.get("policy_type", "GTL")

        # Manual validation
        if not amount_str or not valid_from_str:
             logger.error(f"Missing fields. Amount: {amount_str}, Valid From: {valid_from_str}")
             raise HTTPException(status_code=400, detail="Amount and Valid From are required.")
        
        amount = float(amount_str)
        valid_from = date.fromisoformat(valid_from_str)

        # Basic validation: either grade or range must be provided
        if not grade and not (min_grade_code and max_grade_code):
             raise HTTPException(status_code=400, detail="Either specific Grade or Grade Range (Min & Max) is required.")

        new_benefit = EmployeeBenefit(
            policy_type=policy_type,
            min_grade_code=min_grade_code if not grade else None,
            max_grade_code=max_grade_code if not grade else None,
            grade=grade if grade else None,
            amount=amount,
            valid_from=valid_from,
            is_active=True
        )
        db.add(new_benefit)
        await db.commit()
        
        return RedirectResponse(url="/admin/employee-benefits", status_code=303)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating employee benefit: {str(e)}", exc_info=True)
        # In a real app, we should show an error message. For now, redirecting.
        return RedirectResponse(url="/admin/employee-benefits?error=creation_failed", status_code=303)


@router.post("/{benefit_id}/update", response_class=HTMLResponse)
async def update_employee_benefit(
    request: Request,
    benefit_id: UUID,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Update an existing employee benefit"""
    
    benefit = await db.get(EmployeeBenefit, benefit_id)
    if not benefit:
        raise HTTPException(status_code=404, detail="Benefit not found")

    try:
        form_data = await request.form()
        min_grade_code = form_data.get("min_grade_code")
        max_grade_code = form_data.get("max_grade_code")
        grade = form_data.get("grade")
        amount_str = form_data.get("amount")
        valid_from_str = form_data.get("valid_from")

        if not amount_str or not valid_from_str:
             raise HTTPException(status_code=400, detail="Amount and Valid From are required.")

        amount = float(amount_str)
        valid_from = date.fromisoformat(valid_from_str)

         # Basic validation
        if not grade and not (min_grade_code and max_grade_code):
             raise HTTPException(status_code=400, detail="Either specific Grade or Grade Range (Min & Max) is required.")

        benefit.min_grade_code = min_grade_code if not grade else None
        benefit.max_grade_code = max_grade_code if not grade else None
        benefit.grade = grade if grade else None
        benefit.amount = amount
        benefit.valid_from = valid_from
        
        await db.commit()
        return RedirectResponse(url="/admin/employee-benefits", status_code=303)
    except Exception as e:
        logger.error(f"Error updating employee benefit: {str(e)}", exc_info=True)
        return RedirectResponse(url="/admin/employee-benefits?error=update_failed", status_code=303)


@router.post("/{benefit_id}/delete", response_class=HTMLResponse)
async def delete_employee_benefit(
    request: Request,
    benefit_id: UUID,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Soft delete an employee benefit"""
    benefit = await db.get(EmployeeBenefit, benefit_id)
    if benefit:
        benefit.is_active = False
        await db.commit()
    
    return RedirectResponse(url="/admin/employee-benefits", status_code=303)
