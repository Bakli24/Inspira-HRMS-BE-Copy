"""Audit trail endpoints"""

from datetime import datetime, timezone
from typing import List, Optional

import pytz
from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user
from src.core.logging_config import get_logger
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.rbac import AuditLog
from src.schemas.audit_schemas import AuditLogListResponse, AuditLogResponse
from src.utils.response_handler import APIResponse, handle_db_transaction, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/audit", tags=["audit"])
logger = get_logger(__name__)


def convert_utc_to_timezone_aware(utc_datetime: datetime, target_timezone: str = "UTC") -> datetime:
    """Convert UTC datetime to timezone-aware datetime"""
    if utc_datetime is None:
        return None

    # If datetime is naive, assume it's UTC
    if utc_datetime.tzinfo is None:
        utc_datetime = utc_datetime.replace(tzinfo=timezone.utc)

    # Convert to target timezone (default to UTC if no specific timezone requested)
    try:
        target_tz = pytz.timezone(target_timezone)
        return utc_datetime.astimezone(target_tz)
    except pytz.exceptions.UnknownTimeZoneError:
        # Fall back to UTC if invalid timezone
        return utc_datetime.astimezone(timezone.utc)


def format_audit_description(audit_log: AuditLog) -> str:
    """Format audit log action into user-friendly description"""
    action_descriptions = {
        "LOGIN": "Signed in successfully",
        "LOGOUT": "Signed out",
        "GENERATE_JWT_TOKEN": "Generated access token",
        "GENERATE_JWT_TOKEN_BY_CREDENTIALS": "Generated access token via credentials",
        "CREATE": f"Created {audit_log.resource_type or 'resource'}",
        "UPDATE": f"Updated {audit_log.resource_type or 'resource'}",
        "DELETE": f"Deleted {audit_log.resource_type or 'resource'}",
        "VIEW": f"Viewed {audit_log.resource_type or 'resource'}",
        "SYSTEM": "System action performed",
        "GRANTED": f"Access granted to {audit_log.resource_type or 'resource'}",
        "DENIED": f"Access denied to {audit_log.resource_type or 'resource'}",
    }

    return action_descriptions.get(
        audit_log.action.value if hasattr(audit_log.action, "value") else str(audit_log.action),
        audit_log.details or f"Performed {audit_log.action}",
    )


def extract_metadata(audit_log: AuditLog) -> dict:
    """Extract metadata from audit log for frontend display"""
    metadata = {}

    # Parse user agent for device type
    if audit_log.user_agent:
        user_agent = audit_log.user_agent.lower()
        if "mobile" in user_agent or "android" in user_agent or "iphone" in user_agent:
            metadata["device_type"] = "mobile"
        elif "tablet" in user_agent or "ipad" in user_agent:
            metadata["device_type"] = "tablet"
        else:
            metadata["device_type"] = "desktop"

    # Add IP address if available
    if audit_log.ip_address:
        metadata["ip_address"] = audit_log.ip_address

    # Add module information
    if audit_log.module:
        metadata["module"] = (
            audit_log.module.value if hasattr(audit_log.module, "value") else str(audit_log.module)
        )

    # Add result if available
    if audit_log.result:
        metadata["result"] = audit_log.result

    # Parse details if it's JSON-like
    if audit_log.details:
        try:
            import json

            details_data = json.loads(audit_log.details)
            if isinstance(details_data, dict):
                metadata.update(details_data)
        except (json.JSONDecodeError, TypeError):
            metadata["details"] = audit_log.details

    return metadata if metadata else None


@router.get("/my-activity", response_model=AuditLogListResponse)
@handle_service_errors("Get my activity")
async def get_my_activity(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    action_filter: Optional[str] = Query(default=None, description="Comma-separated action types"),
    date_from: Optional[datetime] = Query(default=None, description="Start date filter"),
    date_to: Optional[datetime] = Query(default=None, description="End date filter"),
    timezone: str = Query(default="UTC", description="Timezone for timestamp conversion"),
    current_employee: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Get current user's audit trail/activity log

    Returns paginated list of audit log entries for the current user,
    showing their actions and system events.
    """
    try:
        logger.info(
            f"Fetching audit activity for user {current_employee.employee_id} (ID: {current_employee.id})"
        )

        # Build base query
        query = select(AuditLog).where(AuditLog.employee_id == current_employee.id)

        # Apply action filter
        if action_filter:
            action_list = [action.strip().upper() for action in action_filter.split(",")]
            logger.info(f"Applying action filter: {action_list}")
            # Convert string actions to enum values
            from src.core.enums import AuditActionEnum

            valid_actions = []
            for action in action_list:
                try:
                    valid_actions.append(AuditActionEnum[action])
                except KeyError:
                    logger.warning(f"Invalid action filter: {action}")

            if valid_actions:
                query = query.where(AuditLog.action.in_(valid_actions))
                logger.info(f"Valid action filters applied: {[a.value for a in valid_actions]}")

        # Validate date range if both dates are provided
        if date_from and date_to:
            # Ensure date_from is not after date_to
            from_dt = (
                date_from.replace(tzinfo=timezone.utc) if date_from.tzinfo is None else date_from
            )
            to_dt = date_to.replace(tzinfo=timezone.utc) if date_to.tzinfo is None else date_to
            if from_dt > to_dt:
                raise ValueError("Start date cannot be after end date")

        # Apply date filters (ensure UTC comparison)
        if date_from:
            if date_from.tzinfo is None:
                date_from = date_from.replace(tzinfo=timezone.utc)
            query = query.where(AuditLog.timestamp >= date_from)
            logger.info(f"Date from filter: {date_from}")

        if date_to:
            # Add time to end of day if only date is provided
            if date_to.time() == datetime.min.time():
                date_to = date_to.replace(hour=23, minute=59, second=59)
            if date_to.tzinfo is None:
                date_to = date_to.replace(tzinfo=timezone.utc)
            query = query.where(AuditLog.timestamp <= date_to)
            logger.info(f"Date to filter: {date_to}")

        # CRITICAL: Order by timestamp descending (most recent first)
        query = query.order_by(desc(AuditLog.timestamp))

        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar() or 0

        # Apply pagination
        offset = (page - 1) * limit
        query = query.offset(offset).limit(limit)

        # Execute query
        result = await db.execute(query)
        audit_logs = result.scalars().all()

        logger.info(
            f"Found {len(audit_logs)} audit log entries for user {current_employee.employee_id}"
        )

        # Transform to response format with timezone conversion
        items = []
        for audit_log in audit_logs:
            # Convert timestamp to timezone-aware format
            timezone_aware_timestamp = convert_utc_to_timezone_aware(audit_log.timestamp, timezone)

            items.append(
                AuditLogResponse(
                    id=audit_log.id,
                    action=(
                        audit_log.action.value
                        if hasattr(audit_log.action, "value")
                        else str(audit_log.action)
                    ),
                    description=format_audit_description(audit_log),
                    resource_type=audit_log.resource_type,
                    resource_id=audit_log.resource_id,
                    timestamp=timezone_aware_timestamp,
                    ip_address=audit_log.ip_address,
                    user_agent=audit_log.user_agent,
                    metadata=extract_metadata(audit_log),
                )
            )

            # Debug log for first few entries
            if len(items) <= 3:
                logger.info(
                    f"Audit entry {len(items)}: {audit_log.action} at {timezone_aware_timestamp} - {format_audit_description(audit_log)}"
                )

        # Calculate pagination info
        has_next = total > (page * limit)
        has_prev = page > 1

        logger.info(
            f"Successfully retrieved {len(items)} audit log entries for user {current_employee.employee_id}. Total: {total}, Page: {page}"
        )

        return APIResponse.paginated(
            data=items,
            total=total,
            page=page,
            page_size=limit,
            message="Activity log retrieved successfully",
        )

    except Exception as e:
        logger.error(
            f"Error retrieving audit log for user {current_employee.employee_id}: {str(e)}"
        )
        raise


@router.get("/actions")
@handle_service_errors("Get available actions")
async def get_available_actions(
    current_employee: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Get list of available audit actions for filtering

    Returns list of action types that the current user has in their audit log.
    """
    try:
        # Get distinct actions for the current user
        query = (
            select(AuditLog.action).where(AuditLog.employee_id == current_employee.id).distinct()
        )

        result = await db.execute(query)
        actions = result.scalars().all()

        # Convert enum values to strings
        action_strings = []
        for action in actions:
            if hasattr(action, "value"):
                action_strings.append(action.value)
            else:
                action_strings.append(str(action))

        return APIResponse.success(
            data=sorted(action_strings), message="Available actions retrieved successfully"
        )

    except Exception as e:
        logger.error(
            f"Error retrieving available actions for user {current_employee.employee_id}: {str(e)}"
        )
        raise


@router.get("/debug/count")
@handle_service_errors("Debug audit count")
async def debug_audit_count(
    current_employee: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Debug endpoint to check audit log counts
    """
    try:
        # Total audit logs for this user
        user_count_query = (
            select(func.count())
            .select_from(AuditLog)
            .where(AuditLog.employee_id == current_employee.id)
        )
        user_result = await db.execute(user_count_query)
        user_count = user_result.scalar() or 0

        # Total audit logs in system
        total_count_query = select(func.count()).select_from(AuditLog)
        total_result = await db.execute(total_count_query)
        total_count = total_result.scalar() or 0

        # Recent audit logs for this user (last 5)
        recent_query = (
            select(AuditLog)
            .where(AuditLog.employee_id == current_employee.id)
            .order_by(desc(AuditLog.timestamp))
            .limit(5)
        )

        recent_result = await db.execute(recent_query)
        recent_logs = recent_result.scalars().all()

        recent_items = []
        for log in recent_logs:
            recent_items.append(
                {
                    "action": log.action.value if hasattr(log.action, "value") else str(log.action),
                    "timestamp": log.timestamp.isoformat() if log.timestamp else None,
                    "resource_type": log.resource_type,
                    "details": log.details,
                }
            )

        debug_data = {
            "user_id": str(current_employee.id),
            "employee_id": current_employee.employee_id,
            "user_audit_count": user_count,
            "total_audit_count": total_count,
            "recent_logs": recent_items,
        }

        return APIResponse.success(
            data=debug_data, message="Debug audit count retrieved successfully"
        )

    except Exception as e:
        logger.error(f"Error in debug audit count: {str(e)}")
        raise
