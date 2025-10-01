"""
Roster Precedence Logic Module

This module provides standalone functions for roster precedence logic
that can be used by any part of the application without database schema changes.

Key Functions:
- get_active_roster_entry: Get highest priority roster entry for employee/date
- get_roster_history: Get complete assignment history
- get_employee_schedule_data: Get monthly schedule with precedence
"""

from datetime import date, datetime, timedelta
from typing import Any, List, Dict, Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.roster import RosterEntry, RosterSubmission
from src.models.shift import Shift


async def get_active_roster_entry(
    db: AsyncSession, employee_id: UUID, target_date: date
) -> Optional[RosterEntry]:
    """
    Get the active (highest priority) roster entry for an employee on a specific date.

    Precedence rules:
    1. Latest created_at wins (most recent change takes priority)
    2. Only processed entries are considered
    3. Source type (manual vs roster upload) does not affect precedence

    Args:
        db: Database session
        employee_id: Employee UUID
        target_date: Date to check

    Returns:
        Active RosterEntry or None if no entry found
    """
    result = await db.execute(
        select(RosterEntry)
        .options(
            selectinload(RosterEntry.shift),
            selectinload(RosterEntry.location),
            selectinload(RosterEntry.roster_submission),
        )
        .where(
            and_(
                RosterEntry.employee_id == employee_id,
                RosterEntry.roster_date == target_date,
                RosterEntry.is_processed == True,
            )
        )
        .order_by(
            # Latest creation time wins (most recent change)
            RosterEntry.created_at.desc(),
        )
        .limit(1)
    )

    return result.scalar_one_or_none()


async def get_roster_history(
    db: AsyncSession, employee_id: UUID, target_date: date
) -> Dict[str, Any]:
    """
    Get complete roster assignment history for an employee on a specific date.
    Shows all assignments made over time with their precedence.

    Args:
        db: Database session
        employee_id: Employee UUID
        target_date: Date to check

    Returns:
        Dictionary with active assignment and complete history
    """
    # Get all entries for this employee and date, ordered chronologically
    result = await db.execute(
        select(RosterEntry)
        .options(
            selectinload(RosterEntry.shift),
            selectinload(RosterEntry.roster_submission)
            .selectinload(RosterSubmission.submitted_by),
        )
        .where(
            and_(
                RosterEntry.employee_id == employee_id,
                RosterEntry.roster_date == target_date,
            )
        )
        .order_by(RosterEntry.created_at.asc())
    )

    all_entries = result.scalars().all()

    # Get active entry using precedence logic
    active_entry = await get_active_roster_entry(db, employee_id, target_date)

    # Format history entries
    history_entries = []
    for entry in all_entries:
        history_entries.append({
            "id": str(entry.id),
            "shift_id": str(entry.shift_id) if entry.shift_id else None,
            "shift_code": entry.shift_code,
            "shift_name": entry.shift.name if entry.shift else None,
            "is_manual_override": entry.is_manual_override,
            "created_at": entry.created_at,
            "submission_title": entry.roster_submission.title if entry.roster_submission else None,
            "is_active": entry.id == active_entry.id if active_entry else False,
        })

    return {
        "active_assignment": {
            "id": str(active_entry.id),
            "shift_id": str(active_entry.shift_id) if active_entry.shift_id else None,
            "shift_code": active_entry.shift_code,
            "shift_name": active_entry.shift.name if active_entry.shift else None,
            "is_manual_override": active_entry.is_manual_override,
            "created_at": active_entry.created_at,
        } if active_entry else None,
        "all_assignments": history_entries,
        "total_changes": len(history_entries),
    }


async def get_employee_schedule_data(
    db: AsyncSession, employee_id: UUID, month: int, year: int
) -> List[Dict[str, Any]]:
    """
    Get employee schedule data for a month with proper precedence handling.
    This is used by the schedule API to return the correct active shifts.

    Args:
        db: Database session
        employee_id: Employee UUID
        month: Month (1-12)
        year: Year

    Returns:
        List of daily schedule data with precedence applied
    """
    # Calculate date range (21st of previous month to 20th of target month)
    if month == 1:
        prev_month, prev_year = 12, year - 1
    else:
        prev_month, prev_year = month - 1, year

    start_date = date(prev_year, prev_month, 21)
    end_date = date(year, month, 20)

    # Get all roster entries for this period
    result = await db.execute(
        select(RosterEntry, Shift)
        .outerjoin(Shift, RosterEntry.shift_id == Shift.id)
        .where(
            and_(
                RosterEntry.employee_id == employee_id,
                RosterEntry.roster_date >= start_date,
                RosterEntry.roster_date <= end_date,
                RosterEntry.is_processed == True,
            )
        )
        .order_by(RosterEntry.roster_date, RosterEntry.created_at)
    )

    all_entries = result.all()

    # Group entries by date and apply precedence logic
    entries_by_date = {}
    for entry, shift in all_entries:
        roster_date = entry.roster_date
        if roster_date not in entries_by_date:
            entries_by_date[roster_date] = []
        entries_by_date[roster_date].append((entry, shift))

    # Build schedule using precedence logic
    schedule = []
    current_date = start_date

    while current_date <= end_date:
        if current_date in entries_by_date:
            # Apply precedence rules to get active entry
            date_entries = entries_by_date[current_date]

            # Sort by precedence: latest created_at wins (most recent change)
            date_entries.sort(
                key=lambda x: x[0].created_at,
                reverse=True
            )

            active_entry, active_shift = date_entries[0]

            shift_timings = None
            if active_shift:
                shift_timings = f"{active_shift.start_time.strftime('%I:%M %p')} – {active_shift.calculated_end_time.strftime('%I:%M %p')}"

            schedule.append({
                "date": current_date,
                "day_name": current_date.strftime("%a"),
                "day_number": current_date.day,
                "month_name": current_date.strftime("%B"),
                "shift_id": str(active_entry.shift_id) if active_entry.shift_id else None,
                "shift_code": active_entry.shift_code,
                "shift_name": active_shift.name if active_shift else active_entry.shift_code,
                "shift_timings": shift_timings,
                "is_week_off": active_entry.is_week_off,
                "is_holiday": active_entry.is_holiday,
                "is_working_day": not (active_entry.is_week_off or active_entry.is_holiday),
                "can_edit": current_date >= date.today(),
                "assigned_by": None,
                "assigned_at": active_entry.created_at,
                "notes": None,
            })
        else:
            # No roster entry
            schedule.append({
                "date": current_date,
                "day_name": current_date.strftime("%a"),
                "day_number": current_date.day,
                "month_name": current_date.strftime("%B"),
                "shift_code": None,
                "shift_name": "No Schedule",
                "is_week_off": False,
                "is_working_day": False,
                "can_edit": current_date >= date.today(),
            })

        current_date += timedelta(days=1)

    return schedule


async def should_skip_roster_entry_for_manual_override(
    db: AsyncSession, employee_id: UUID, roster_date: date
) -> bool:
    """
    Check if a roster upload should skip creating an entry because
    a manual override already exists for this employee/date.

    Args:
        db: Database session
        employee_id: Employee UUID
        roster_date: Date to check

    Returns:
        True if should skip (manual override exists), False otherwise
    """
    active_entry = await get_active_roster_entry(db, employee_id, roster_date)
    return active_entry is not None and active_entry.is_manual_override


def get_precedence_order_explanation() -> Dict[str, Any]:
    """
    Get explanation of roster precedence rules for documentation/debugging.

    Returns:
        Dictionary explaining the precedence rules
    """
    return {
        "precedence_rules": [
            {
                "priority": 1,
                "rule": "Latest created_at wins (most recent change)",
                "description": "The most recent assignment takes priority regardless of source type",
                "example": "If manual assignment exists and roster upload follows, roster upload wins",
            },
            {
                "priority": 2,
                "rule": "Only processed entries considered",
                "description": "Only entries with is_processed = True are considered active",
                "example": "Failed or incomplete roster entries are ignored",
            },
        ],
        "implementation_notes": [
            "No database schema changes required",
            "Uses existing created_at field for precedence ordering",
            "Precedence applied at query time, not stored",
            "Latest change wins regardless of source (manual or roster upload)",
            "Compatible with existing roster upload and manual assignment flows",
        ],
        "usage_examples": [
            "get_active_roster_entry() - Get current active shift for employee/date",
            "get_roster_history() - See all assignments and which is active",
            "get_employee_schedule_data() - Get monthly schedule with precedence",
        ],
    }