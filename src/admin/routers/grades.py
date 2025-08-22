"""Grades management router"""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.grade import Grade
from ..dependencies.auth import require_admin
from src.utils.csrf_helpers import add_csrf_to_context

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/", response_class=HTMLResponse)
async def grades_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
):
    """Grades management page"""
    return templates.TemplateResponse(
        "grades/list.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "grades",
        },
    )


@router.get("/{grade_id}", response_class=HTMLResponse)
async def grade_detail(
    grade_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """View detailed information about a specific grade"""
    try:
        # Get the grade
        query = select(Grade).where(Grade.id == grade_id)
        result = await db.execute(query)
        grade = result.scalar_one_or_none()
        
        if not grade:
            raise HTTPException(status_code=404, detail="Grade not found")
        
        return templates.TemplateResponse(
            "grades/detail.html",
            {
                "request": request,
                "current_user": current_user,
                "active_page": "grades",
                "grade": grade,
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching grade: {str(e)}")


@router.get("/create", response_class=HTMLResponse)
async def grade_create(
    request: Request,
    current_user: Employee = Depends(require_admin),
):
    """Grade creation page"""
    context = {
        "request": request,
        "current_user": current_user,
        "active_page": "grades",
    }
    context = add_csrf_to_context(context, request)
    
    return templates.TemplateResponse("grades/create.html", context)


@router.get("/{grade_id}/edit", response_class=HTMLResponse)
async def grade_edit(
    grade_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Grade edit page"""
    try:
        # Get the grade
        query = select(Grade).where(Grade.id == grade_id)
        result = await db.execute(query)
        grade = result.scalar_one_or_none()
        
        if not grade:
            raise HTTPException(status_code=404, detail="Grade not found")
        
        return templates.TemplateResponse(
            "grades/edit.html",
            {
                "request": request,
                "current_user": current_user,
                "active_page": "grades",
                "grade": grade,
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching grade: {str(e)}")


