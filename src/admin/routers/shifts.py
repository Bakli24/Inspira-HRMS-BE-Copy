"""Shifts management router"""

from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.shift import Shift
from ..dependencies.auth import require_admin

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/", response_class=HTMLResponse)
async def shifts_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Shifts management page"""
    try:
        # Get all shifts
        query = select(Shift).where(Shift.is_active == True).order_by(Shift.start_time)
        result = await db.execute(query)
        shifts = result.scalars().all()
        
        # Calculate statistics
        stats = {
            "total_shifts": len(shifts),
            "day_shifts": len([s for s in shifts if not s.is_overnight]),
            "overnight_shifts": len([s for s in shifts if s.is_overnight]),
            "shift_types": len(set(s.shift_type for s in shifts if s.shift_type)),
        }
        
        # Group shifts by type
        shifts_by_type = defaultdict(list)
        for shift in shifts:
            shift_type = shift.shift_type or "OTHER"
            shifts_by_type[shift_type].append(shift)
        
        # Add safe defaults for template rendering
        for shift in shifts:
            # Ensure break durations are never None for template comparisons
            if shift.break_duration_minutes is None:
                shift.break_duration_minutes = 0
            if shift.meal_break_duration_minutes is None:
                shift.meal_break_duration_minutes = 0
        
        return templates.TemplateResponse(
            "shifts/list.html",
            {
                "request": request,
                "current_user": current_user,
                "active_page": "shifts",
                "stats": stats,
                "shifts_by_type": dict(shifts_by_type),
            },
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading shifts: {str(e)}")


@router.get("/{shift_id}", response_class=HTMLResponse)
async def shift_detail(
    shift_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """View detailed information about a specific shift"""
    try:
        # Get the shift
        query = select(Shift).where(Shift.id == shift_id)
        result = await db.execute(query)
        shift = result.scalar_one_or_none()
        
        if not shift:
            raise HTTPException(status_code=404, detail="Shift not found")
        
        # Add safe defaults for template rendering
        if shift.break_duration_minutes is None:
            shift.break_duration_minutes = 0
        if shift.meal_break_duration_minutes is None:
            shift.meal_break_duration_minutes = 0
        
        return templates.TemplateResponse(
            "shifts/detail.html",
            {
                "request": request,
                "current_user": current_user,
                "active_page": "shifts",
                "shift": shift,
            },
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading shift: {str(e)}")