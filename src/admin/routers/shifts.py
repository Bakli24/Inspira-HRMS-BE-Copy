"""Shifts management router"""

from collections import defaultdict
from datetime import time, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field, validator

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.shift import Shift

from ..dependencies.auth import require_admin

from src.utils.template_helpers import get_templates
router = APIRouter()
templates = get_templates()


class CreateShiftRequest(BaseModel):
    """Schema for creating a new shift"""
    name: str = Field(..., min_length=1, max_length=100)
    code: Optional[str] = Field(None, max_length=20)
    description: Optional[str] = None
    start_time: str = Field(..., description="Start time in HH:MM format")
    duration_hours: float = Field(..., ge=0.5, le=24.0)
    break_duration_minutes: int = Field(0, ge=0, le=480)
    meal_break_duration_minutes: int = Field(0, ge=0, le=120)
    shift_type: Optional[str] = Field(None, max_length=50)
    color_code: str = Field("#3498db", pattern=r"^#[0-9A-Fa-f]{6}$")
    is_default: bool = Field(False)

    @validator('start_time')
    def validate_start_time(cls, v):
        """Validate start_time format"""
        try:
            time.fromisoformat(v)
            return v
        except ValueError:
            raise ValueError('start_time must be in HH:MM format')

    @validator('code')
    def validate_code(cls, v):
        """Validate shift code format"""
        if v is not None and v.strip() == "":
            return None
        return v

    @validator('shift_type')
    def validate_shift_type(cls, v):
        """Validate shift type"""
        if v is not None and v.strip() == "":
            return None
        if v is not None and v not in ["REGULAR", "NIGHT", "WEEKEND", "FLEXIBLE"]:
            raise ValueError('shift_type must be one of: REGULAR, NIGHT, WEEKEND, FLEXIBLE')
        return v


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


@router.post("/create")
async def create_shift(
    shift_data: CreateShiftRequest,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Create a new shift"""
    try:
        # Check if code already exists (if provided)
        if shift_data.code:
            existing_code_query = select(Shift).where(Shift.code == shift_data.code)
            existing_code = await db.execute(existing_code_query)
            if existing_code.scalar_one_or_none():
                raise HTTPException(status_code=400, detail=f"Shift code '{shift_data.code}' already exists")

        # Parse start time
        start_time_obj = time.fromisoformat(shift_data.start_time)

        # Calculate if shift is overnight
        start_dt = datetime.combine(datetime.today(), start_time_obj)
        end_dt = start_dt + timedelta(hours=shift_data.duration_hours)
        is_overnight = end_dt.date() > start_dt.date()

        # Calculate end time
        end_time_obj = end_dt.time()

        # If setting as default, remove default from other shifts
        if shift_data.is_default:
            await db.execute(
                update(Shift).where(Shift.is_default == True).values(is_default=False)
            )

        # Create new shift
        new_shift = Shift(
            name=shift_data.name,
            code=shift_data.code,
            description=shift_data.description,
            start_time=start_time_obj,
            end_time=end_time_obj,
            duration_hours=shift_data.duration_hours,
            break_duration_minutes=shift_data.break_duration_minutes,
            meal_break_duration_minutes=shift_data.meal_break_duration_minutes,
            shift_type=shift_data.shift_type,
            color_code=shift_data.color_code,
            is_overnight=is_overnight,
            is_default=shift_data.is_default,
            is_active=True,
            created_by_id=current_user.id,
            updated_by_id=current_user.id,
        )

        db.add(new_shift)
        await db.commit()
        await db.refresh(new_shift)

        return JSONResponse(
            status_code=201,
            content={
                "message": "Shift created successfully",
                "shift_id": str(new_shift.id),
                "shift_name": new_shift.name
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Error creating shift: {str(e)}")


@router.get("/csrf-token")
async def get_csrf_token(request: Request):
    """Get CSRF token for AJAX requests"""
    csrf_token = request.cookies.get("csrf_token", "")
    return JSONResponse({"csrf_token": csrf_token})
