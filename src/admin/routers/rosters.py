"""Roster management routes for admin portal"""

from uuid import UUID
from fastapi import APIRouter, Depends, Query, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.admin.dependencies.auth import require_admin
from src.admin.services.pagination import PaginationParams, PaginationResult
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.roster import RosterSubmission, RosterEntry, RosterStatus, RosterProcessingLog
from src.utils.csrf_helpers import add_csrf_to_context

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("", response_class=HTMLResponse)
async def rosters_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(25, ge=10, le=100),
    search: str = Query("", description="Search term"),
    status: str = Query("", description="Filter by status"),
):
    """List all roster submissions with pagination and search"""
    
    # Create pagination params
    pagination = PaginationParams(page=page, per_page=per_page)
    
    # Build base query with submission details
    base_query = (
        select(RosterSubmission)
        .options(selectinload(RosterSubmission.submitted_by))
        .order_by(RosterSubmission.created_at.desc())
    )
    
    # Apply search filter
    if search:
        search_filter = f"%{search.lower()}%"
        base_query = base_query.where(
            or_(
                RosterSubmission.title.ilike(search_filter),
                RosterSubmission.description.ilike(search_filter),
                RosterSubmission.original_filename.ilike(search_filter),
            )
        )
    
    # Apply status filter
    if status:
        if status.upper() in [s.value for s in RosterStatus]:
            base_query = base_query.where(RosterSubmission.status == RosterStatus(status.upper()))
    
    # Get total count
    count_query = select(func.count()).select_from(base_query.subquery())
    total_rosters = await db.scalar(count_query)
    
    # Apply pagination
    rosters_query = base_query.offset(pagination.offset).limit(pagination.limit)
    
    # Execute query
    rosters_result = await db.execute(rosters_query)
    rosters = rosters_result.scalars().all()
    
    # Get entry counts for these rosters
    roster_ids = [roster.id for roster in rosters]
    entry_counts_query = (
        select(
            RosterEntry.roster_submission_id,
            func.count(RosterEntry.id).label("entry_count")
        )
        .where(RosterEntry.roster_submission_id.in_(roster_ids))
        .group_by(RosterEntry.roster_submission_id)
    )
    
    entry_counts_result = await db.execute(entry_counts_query)
    entry_counts_map = {roster_id: count for roster_id, count in entry_counts_result}
    
    # Get status counts for all rosters
    status_counts_query = (
        select(
            RosterSubmission.status,
            func.count(RosterSubmission.id).label("count")
        )
        .where(RosterSubmission.is_active == True)
        .group_by(RosterSubmission.status)
    )
    
    status_counts_result = await db.execute(status_counts_query)
    status_counts = {status.value.lower(): count for status, count in status_counts_result}
    
    # Prepare roster data
    rosters_data = []
    for roster in rosters:
        roster_data = {
            "id": str(roster.id),
            "title": roster.title,
            "description": roster.description,
            "roster_start_date": roster.roster_start_date,
            "roster_end_date": roster.roster_end_date,
            "status": roster.status.value,
            "status_display": roster.status.value.replace("_", " ").title(),
            "original_filename": roster.original_filename,
            "total_rows": roster.total_rows,
            "total_employees": roster.total_employees,
            "successful_entries": roster.successful_entries,
            "failed_entries": roster.failed_entries,
            "processing_success_rate": roster.processing_success_rate,
            "entry_count": entry_counts_map.get(roster.id, 0),
            "submitted_by": roster.submitted_by.full_name if roster.submitted_by else "Unknown",
            "created_at": roster.created_at,
            "submitted_at": roster.submitted_at,
            "is_active": roster.is_active,
        }
        rosters_data.append(roster_data)
    
    # Create pagination result
    pagination_result = PaginationResult(
        items=rosters_data,
        total=total_rosters or 0,
        page=page,
        per_page=per_page
    )

    # Prepare template context
    context = {
        "request": request,
        "current_user": current_user,
        "active_page": "rosters",
        "rosters": rosters_data,
        **pagination_result.to_dict(),
        "current_search": search,
        "current_status": status,
        "roster_statuses": [status.value for status in RosterStatus],
        "status_counts": status_counts,
        "status_filter": status if status else "all",
        "total_rosters": total_rosters or 0,
    }

    # Add CSRF token to context
    context = add_csrf_to_context(context, request)

    return templates.TemplateResponse("rosters/list.html", context)


@router.get("/{roster_id}", response_class=HTMLResponse)
async def roster_detail(
    roster_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=10, le=100),
):
    """View detailed information about a specific roster submission"""
    
    # Get the roster submission
    roster_result = await db.execute(
        select(RosterSubmission)
        .options(
            selectinload(RosterSubmission.submitted_by),
            selectinload(RosterSubmission.processed_by)
        )
        .where(RosterSubmission.id == roster_id)
    )
    roster = roster_result.scalar_one_or_none()

    if not roster:
        raise HTTPException(status_code=404, detail="Roster submission not found")

    # Get roster entries with pagination
    pagination = PaginationParams(page=page, per_page=per_page)
    
    entries_query = (
        select(RosterEntry)
        .options(
            selectinload(RosterEntry.employee),
            selectinload(RosterEntry.shift),
            selectinload(RosterEntry.location)
        )
        .where(RosterEntry.roster_submission_id == roster.id)
        .order_by(RosterEntry.roster_date.desc(), RosterEntry.employee_id)
        .offset(pagination.offset)
        .limit(pagination.limit)
    )
    
    entries_result = await db.execute(entries_query)
    entries = entries_result.scalars().all()
    
    # Get total entries count
    total_entries_query = select(func.count()).where(RosterEntry.roster_submission_id == roster.id)
    total_entries = await db.scalar(total_entries_query)

    # Prepare roster data
    roster_data = {
        "id": str(roster.id),
        "title": roster.title,
        "description": roster.description,
        "roster_start_date": roster.roster_start_date,
        "roster_end_date": roster.roster_end_date,
        "status": roster.status.value,
        "status_display": roster.status.value.replace("_", " ").title(),
        "original_filename": roster.original_filename,
        "file_size": roster.file_size,
        "total_rows": roster.total_rows,
        "total_employees": roster.total_employees,
        "successful_entries": roster.successful_entries,
        "failed_entries": roster.failed_entries,
        "processing_success_rate": roster.processing_success_rate,
        "duration_days": roster.duration_days,
        "validation_errors": roster.validation_errors,
        "processing_logs": roster.processing_logs,
        "submitted_by": roster.submitted_by.full_name if roster.submitted_by else "Unknown",
        "processed_by": roster.processed_by.full_name if roster.processed_by else None,
        "created_at": roster.created_at,
        "submitted_at": roster.submitted_at,
        "processed_at": roster.processed_at,
        "is_active": roster.is_active,
    }

    # Prepare entries data
    entries_data = []
    for entry in entries:
        entry_data = {
            "id": str(entry.id),
            "employee_name": entry.employee.full_name if entry.employee else "Unknown",
            "employee_id": entry.employee.employee_id if entry.employee else "Unknown",
            "roster_date": entry.roster_date,
            "shift_code": entry.shift_code,
            "shift_name": entry.shift.name if entry.shift else "Not specified",
            "location_name": entry.location.name if entry.location else "Not specified",
            "is_week_off": entry.is_week_off,
            "is_holiday": entry.is_holiday,
            "is_manual_override": entry.is_manual_override,
            "is_processed": entry.is_processed,
            "processing_error": entry.processing_error,
            "effective_from": entry.effective_from,
            "effective_to": entry.effective_to,
            "is_current": entry.is_current,
        }
        entries_data.append(entry_data)

    # Calculate additional stats
    processed_entries = len([e for e in entries if e.is_processed])
    failed_processing = len([e for e in entries if e.processing_error])
    week_offs = len([e for e in entries if e.is_week_off])
    holidays = len([e for e in entries if e.is_holiday])

    stats = {
        "total_entries": total_entries or 0,
        "processed_entries": processed_entries,
        "failed_processing": failed_processing,
        "week_offs": week_offs,
        "holidays": holidays,
        "manual_overrides": len([e for e in entries if e.is_manual_override]),
    }

    # Create pagination result for entries
    entries_pagination = PaginationResult(
        items=entries_data,
        total=total_entries or 0,
        page=page,
        per_page=per_page
    )

    # Prepare template context
    context = {
        "request": request,
        "current_user": current_user,
        "active_page": "rosters",
        "roster": roster_data,
        "entries": entries_data,
        "stats": stats,
        **entries_pagination.to_dict(),
    }

    # Add CSRF token to context
    context = add_csrf_to_context(context, request)

    return templates.TemplateResponse("rosters/detail.html", context)


@router.delete("/{roster_id}")
async def delete_roster(
    roster_id: str,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Hard delete a roster submission"""
    
    # Get the roster submission
    roster_result = await db.execute(
        select(RosterSubmission).where(RosterSubmission.id == roster_id)
    )
    roster = roster_result.scalar_one_or_none()

    if not roster:
        raise HTTPException(status_code=404, detail="Roster submission not found")

    # Delete related processing logs first
    processing_logs_result = await db.execute(
        select(RosterProcessingLog).where(RosterProcessingLog.roster_submission_id == roster.id)
    )
    processing_logs = processing_logs_result.scalars().all()
    
    for log in processing_logs:
        await db.delete(log)
    
    # Delete related roster entries (should cascade automatically, but just to be safe)
    roster_entries_result = await db.execute(
        select(RosterEntry).where(RosterEntry.roster_submission_id == roster.id)
    )
    roster_entries = roster_entries_result.scalars().all()
    
    for entry in roster_entries:
        await db.delete(entry)
    
    # Finally delete the roster submission
    await db.delete(roster)
    await db.commit()

    return {"success": True, "message": f"Roster '{roster.title}' has been permanently deleted"}