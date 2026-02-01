"""Notification service for managing workflow and system notifications"""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import and_, desc, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.delegation import Delegation
from src.core.enums import ModuleEnum

# Import attendance report models to fix relationship resolution
from src.models.attendance_report import AttendanceRemarks
from src.models.employee import Employee
from src.models.notification import (
    AttendanceRegularizationRequest,
    Notification,
    NotificationCategory,
    NotificationPriority,
    NotificationType,
    RegularizationReason,
)
from src.models.punch import PunchRecord
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class NotificationService(BaseService[Notification]):
    """Service for managing notifications and alerts"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, Notification)

    async def create_notification(
        self,
        recipient_id: UUID,
        notification_type: NotificationType,
        category: NotificationCategory,
        title: str,
        message: str,
        priority: NotificationPriority = NotificationPriority.NORMAL,
        action_text: str | None = None,
        action_url: str | None = None,
        approval_request_id: int | None = None,
        reference_type: str | None = None,
        reference_id: UUID | None = None,
        sender_id: UUID | None = None,
        expires_at: datetime | None = None,
        notification_metadata: dict[str, Any] | None = None,
        tags: list[str] | None = None,
    ) -> Notification:
        """Create a new notification"""
        # Validate inputs
        recipient_id = validate.validate_uuid(recipient_id, "Recipient ID")
        if reference_id:
            reference_id = validate.validate_uuid(reference_id, "Reference ID")
        if sender_id:
            sender_id = validate.validate_uuid(sender_id, "Sender ID")
        validate.validate_required_field(title, "Title")
        validate.validate_required_field(message, "Message")

        notification = Notification(
            recipient_id=recipient_id,
            notification_type=notification_type,
            category=category,
            title=title,
            message=message,
            priority=priority,
            action_text=action_text,
            action_url=action_url,
            approval_request_id=approval_request_id,
            reference_type=reference_type,
            reference_id=reference_id,
            sender_id=sender_id,
            expires_at=expires_at,
            notification_metadata=notification_metadata or {},
            tags=tags or [],
        )

        self.db.add(notification)
        await self.db.commit()
        await self.db.refresh(notification)

        return notification

    async def get_user_notifications(
        self,
        user_id: UUID,
        notification_type: NotificationType | None = None,
        category: NotificationCategory | None = None,
        unread_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Notification]:
        """Get notifications for a user, including delegated notifications"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")

        from sqlalchemy import select

        # BASE CONDITION: Notifications for the user themselves
        recipient_condition = Notification.recipient_id == user_id

        # DELEGATION CONDITIONS: Notifications for delegators in relevant categories
        current_time = datetime.utcnow()
        
        # Mapping of notification category to delegation module
        category_to_module = {
            NotificationCategory.ATTENDANCE_REGULARIZATION: ModuleEnum.REGULARIZATION,
            NotificationCategory.COMP_OFF: ModuleEnum.COMP_OFF,
            NotificationCategory.LEAVE_APPLICATION: ModuleEnum.LEAVES,
            NotificationCategory.SHIFT_MANAGEMENT: ModuleEnum.SHIFT,
            NotificationCategory.ROSTER_UPDATE: ModuleEnum.SHIFT,
        }

        delegation_conditions = []
        for cat, mod in category_to_module.items():
            # Subquery to find delegators for this specific module
            delegator_subquery = (
                select(Delegation.delegator_id)
                .where(
                    and_(
                        Delegation.delegate_id == user_id,
                        Delegation.module == mod,
                        Delegation.is_active == True,
                        Delegation.start_date <= current_time,
                        or_(
                            Delegation.end_date.is_(None),
                            Delegation.end_date >= current_time
                        )
                    )
                )
            )
            delegation_conditions.append(
                and_(
                    Notification.category == cat,
                    Notification.recipient_id.in_(delegator_subquery)
                )
            )

        # Build full query
        query = select(Notification).where(
            or_(
                recipient_condition,
                *delegation_conditions
            )
        )

        if notification_type:
            query = query.where(Notification.notification_type == notification_type)

        if category:
            query = query.where(Notification.category == category)

        if unread_only:
            query = query.where(Notification.is_read == False)

        # Filter out expired notifications
        query = query.where(
            or_(
                Notification.expires_at.is_(None),
                Notification.expires_at > datetime.now(timezone.utc),
            )
        )

        query = query.order_by(desc(Notification.created_at)).offset(offset).limit(limit)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_action_notifications(self, user_id: UUID) -> list[Notification]:
        """Get pending action notifications for a user, including delegated ones"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")

        from sqlalchemy import select

        # Delegation mapping
        category_to_module = {
            NotificationCategory.ATTENDANCE_REGULARIZATION: ModuleEnum.REGULARIZATION,
            NotificationCategory.COMP_OFF: ModuleEnum.COMP_OFF,
            NotificationCategory.LEAVE_APPLICATION: ModuleEnum.LEAVES,
            NotificationCategory.SHIFT_MANAGEMENT: ModuleEnum.SHIFT,
            NotificationCategory.ROSTER_UPDATE: ModuleEnum.SHIFT,
        }
        
        current_time = datetime.utcnow()
        delegation_conditions = []
        for cat, mod in category_to_module.items():
            delegator_subquery = (
                select(Delegation.delegator_id)
                .where(
                    and_(
                        Delegation.delegate_id == user_id,
                        Delegation.module == mod,
                        Delegation.is_active == True,
                        Delegation.start_date <= current_time,
                        or_(
                            Delegation.end_date.is_(None),
                            Delegation.end_date >= current_time
                        )
                    )
                )
            )
            delegation_conditions.append(
                and_(
                    Notification.category == cat,
                    Notification.recipient_id.in_(delegator_subquery)
                )
            )

        query = (
            select(Notification)
            .where(
                and_(
                    or_(
                        Notification.recipient_id == user_id,
                        *delegation_conditions
                    ),
                    Notification.notification_type == NotificationType.ACTION,
                    Notification.is_actioned == False,
                    or_(
                        Notification.expires_at.is_(None),
                        Notification.expires_at > datetime.now(timezone.utc),
                    ),
                )
            )
            .order_by(desc(Notification.priority), desc(Notification.created_at))
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def mark_notification_read(self, notification_id: UUID, user_id: UUID) -> bool:
        """Mark a notification as read"""
        # Validate inputs
        notification_id = validate.validate_uuid(notification_id, "Notification ID")
        user_id = validate.validate_uuid(user_id, "User ID")

        from sqlalchemy import select

        query = select(Notification).where(
            and_(Notification.id == notification_id, Notification.recipient_id == user_id)
        )
        result = await self.db.execute(query)
        notification = result.scalar_one_or_none()

        if notification:
            notification.mark_as_read()
            await self.db.commit()
            return True

        return False

    async def mark_notification_actioned(self, notification_id: UUID, user_id: UUID) -> bool:
        """Mark an action notification as completed"""
        # Validate inputs
        notification_id = validate.validate_uuid(notification_id, "Notification ID")
        user_id = validate.validate_uuid(user_id, "User ID")

        from sqlalchemy import select

        query = select(Notification).where(
            and_(
                Notification.id == notification_id,
                Notification.recipient_id == user_id,
                Notification.notification_type == NotificationType.ACTION,
            )
        )
        result = await self.db.execute(query)
        notification = result.scalar_one_or_none()

        if notification:
            notification.mark_as_actioned()
            await self.db.commit()
            return True

        return False

    async def get_notification_counts(self, user_id: UUID) -> dict[str, int]:
        """Get notification counts for a user, including delegated ones"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")

        from sqlalchemy import select

        # Delegation setup
        category_to_module = {
            NotificationCategory.ATTENDANCE_REGULARIZATION: ModuleEnum.REGULARIZATION,
            NotificationCategory.COMP_OFF: ModuleEnum.COMP_OFF,
            NotificationCategory.LEAVE_APPLICATION: ModuleEnum.LEAVES,
            NotificationCategory.SHIFT_MANAGEMENT: ModuleEnum.SHIFT,
            NotificationCategory.ROSTER_UPDATE: ModuleEnum.SHIFT,
        }
        current_time = datetime.utcnow()
        delegation_conditions = []
        for cat, mod in category_to_module.items():
            delegator_subquery = select(Delegation.delegator_id).where(
                and_(
                    Delegation.delegate_id == user_id,
                    Delegation.module == mod,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
            delegation_conditions.append(and_(Notification.category == cat, Notification.recipient_id.in_(delegator_subquery)))

        recipient_or_delegated = or_(Notification.recipient_id == user_id, *delegation_conditions)

        unread_query = select(func.count(Notification.id)).where(
            and_(
                recipient_or_delegated,
                Notification.is_read == False,
                or_(
                    Notification.expires_at.is_(None),
                    Notification.expires_at > datetime.now(timezone.utc),
                ),
            )
        )
        unread_result = await self.db.execute(unread_query)
        total_unread = unread_result.scalar()

        actions_query = select(func.count(Notification.id)).where(
            and_(
                recipient_or_delegated,
                Notification.notification_type == NotificationType.ACTION,
                Notification.is_actioned == False,
                or_(
                    Notification.expires_at.is_(None),
                    Notification.expires_at > datetime.now(timezone.utc),
                ),
            )
        )
        actions_result = await self.db.execute(actions_query)
        pending_actions = actions_result.scalar()

        return {
            "total_unread": total_unread or 0,
            "pending_actions": pending_actions or 0,
        }

    async def get_notification_counts_by_category(self, user_id: UUID) -> dict[str, int]:
        """Get unread notification counts by category for a user, including delegated ones"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")

        from sqlalchemy import select

        # Delegation setup
        category_to_module = {
            NotificationCategory.ATTENDANCE_REGULARIZATION: ModuleEnum.REGULARIZATION,
            NotificationCategory.COMP_OFF: ModuleEnum.COMP_OFF,
            NotificationCategory.LEAVE_APPLICATION: ModuleEnum.LEAVES,
            NotificationCategory.SHIFT_MANAGEMENT: ModuleEnum.SHIFT,
            NotificationCategory.ROSTER_UPDATE: ModuleEnum.SHIFT,
        }
        current_time = datetime.utcnow()
        delegation_conditions = []
        for cat, mod in category_to_module.items():
            delegator_subquery = select(Delegation.delegator_id).where(
                and_(
                    Delegation.delegate_id == user_id,
                    Delegation.module == mod,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
            delegation_conditions.append(and_(Notification.category == cat, Notification.recipient_id.in_(delegator_subquery)))

        recipient_or_delegated = or_(Notification.recipient_id == user_id, *delegation_conditions)

        # Query to get counts grouped by category
        counts_query = (
            select(Notification.category, func.count(Notification.id).label("count"))
            .where(
                and_(
                    recipient_or_delegated,
                    Notification.is_read == False,
                    or_(
                        Notification.expires_at.is_(None),
                        Notification.expires_at > datetime.now(timezone.utc),
                    ),
                )
            )
            .group_by(Notification.category)
        )

        result = await self.db.execute(counts_query)
        category_counts = {row.category: row.count for row in result.all()}

        return category_counts

    async def search_notifications(
        self,
        user_id: UUID,
        filters: Any,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Notification]:
        """Search notifications with advanced filters"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")

        from sqlalchemy import select

        query = select(Notification).where(Notification.recipient_id == user_id)

        # Apply filters
        if hasattr(filters, "notification_type") and filters.notification_type:
            query = query.where(Notification.notification_type == filters.notification_type)

        if hasattr(filters, "category") and filters.category:
            query = query.where(Notification.category == filters.category)

        if hasattr(filters, "priority") and filters.priority:
            query = query.where(Notification.priority == filters.priority)

        if hasattr(filters, "is_read") and filters.is_read is not None:
            query = query.where(Notification.is_read == filters.is_read)

        if hasattr(filters, "is_actioned") and filters.is_actioned is not None:
            query = query.where(Notification.is_actioned == filters.is_actioned)

        if hasattr(filters, "date_from") and filters.date_from:
            query = query.where(Notification.created_at >= filters.date_from)

        if hasattr(filters, "date_to") and filters.date_to:
            query = query.where(Notification.created_at <= filters.date_to)

        if hasattr(filters, "search_text") and filters.search_text:
            search_term = f"%{filters.search_text}%"
            query = query.where(
                or_(Notification.title.ilike(search_term), Notification.message.ilike(search_term))
            )

        if hasattr(filters, "sender_id") and filters.sender_id:
            query = query.where(Notification.sender_id == filters.sender_id)

        if hasattr(filters, "reference_type") and filters.reference_type:
            query = query.where(Notification.reference_type == filters.reference_type)

        # Filter out expired notifications
        query = query.where(
            or_(
                Notification.expires_at.is_(None),
                Notification.expires_at > datetime.now(timezone.utc),
            )
        )

        query = query.order_by(desc(Notification.created_at)).offset(offset).limit(limit)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def cleanup_expired_notifications(self) -> int:
        """Remove expired notifications"""

        from sqlalchemy import delete

        delete_query = delete(Notification).where(
            and_(
                Notification.expires_at <= datetime.now(timezone.utc), Notification.is_read == True
            )
        )
        result = await self.db.execute(delete_query)
        expired_count = result.rowcount

        await self.db.commit()
        return expired_count


class AttendanceRegularizationService(BaseService[AttendanceRegularizationRequest]):
    """Service for attendance regularization detection and workflow"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, AttendanceRegularizationRequest)
        self.notification_service = NotificationService(db)

    async def detect_missing_punches(
        self, employee_id: UUID, start_date: date | None = None, end_date: date | None = None
    ) -> list[dict[str, Any]]:
        """Detect missing punch records for an employee in current payroll month"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        if start_date and end_date:
            start_date, end_date = validate.validate_date_range(start_date, end_date)

        if not start_date or not end_date:
            # Default to current month
            today = date.today()
            start_date = date(today.year, today.month, 1)
            end_date = today

        # Get punch records for the period
        from sqlalchemy import select

        query = (
            select(PunchRecord)
            .where(
                and_(
                    PunchRecord.employee_id == employee_id,
                    PunchRecord.date >= start_date,
                    PunchRecord.date <= end_date,
                )
            )
            .order_by(PunchRecord.date)
        )
        result = await self.db.execute(query)
        punch_records = list(result.scalars().all())

        missing_punches = []

        for punch in punch_records:
            missing_types = []

            if punch.punch_in is None:
                missing_types.append("PUNCH_IN")

            if punch.punch_out is None:
                missing_types.append("PUNCH_OUT")

            if missing_types:
                # Check if regularization request already exists
                existing_query = select(AttendanceRegularizationRequest).where(
                    and_(
                        AttendanceRegularizationRequest.employee_id == employee_id,
                        AttendanceRegularizationRequest.punch_date == punch.date,
                        AttendanceRegularizationRequest.status.in_(
                            ["DRAFT", "SUBMITTED", "APPROVED"]
                        ),
                    )
                )
                existing_result = await self.db.execute(existing_query)
                existing_request = existing_result.scalars().first()

                if not existing_request:
                    missing_punches.append(
                        {
                            "date": punch.date,
                            "punch_record_id": punch.punch_id,
                            "missing_types": missing_types,
                            "existing_punch_in": punch.punch_in,
                            "existing_punch_out": punch.punch_out,
                        }
                    )

        return missing_punches

    async def detect_missing_workdays(
        self, employee_id: UUID, start_date: date | None = None, end_date: date | None = None
    ) -> list[dict[str, Any]]:
        """Detect missing workdays (days with no punch records at all)"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        if start_date and end_date:
            start_date, end_date = validate.validate_date_range(start_date, end_date)

        if not start_date or not end_date:
            # Default to last 30 days
            today = date.today()
            end_date = today
            start_date = today - timedelta(days=30)

        # Get all punch dates for the employee in the period
        from sqlalchemy import select

        punch_query = (
            select(PunchRecord.date)
            .where(
                and_(
                    PunchRecord.employee_id == employee_id,
                    PunchRecord.date >= start_date,
                    PunchRecord.date <= end_date,
                )
            )
            .distinct()
        )
        punch_result = await self.db.execute(punch_query)
        punch_dates = punch_result.fetchall()

        existing_punch_dates = {punch_date[0] for punch_date in punch_dates}

        # Get existing regularization request dates
        regularization_query = (
            select(AttendanceRegularizationRequest.punch_date)
            .where(
                and_(
                    AttendanceRegularizationRequest.employee_id == employee_id,
                    AttendanceRegularizationRequest.punch_date >= start_date,
                    AttendanceRegularizationRequest.punch_date <= end_date,
                    AttendanceRegularizationRequest.status.in_(["DRAFT", "SUBMITTED", "APPROVED"]),
                )
            )
            .distinct()
        )
        regularization_result = await self.db.execute(regularization_query)
        regularization_dates = regularization_result.fetchall()

        existing_request_dates = {req_date[0] for req_date in regularization_dates}

        # Find all workdays in the range (excluding weekends)
        missing_workdays = []
        current_date = start_date

        while current_date <= end_date:
            # Skip weekends (Saturday = 5, Sunday = 6)
            if current_date.weekday() < 5:  # Monday = 0, Friday = 4
                if (
                    current_date not in existing_punch_dates
                    and current_date not in existing_request_dates
                    and current_date < date.today()
                ):  # Don't include future dates

                    missing_workdays.append(
                        {
                            "date": current_date,
                            "day_name": current_date.strftime("%A"),
                            "is_recent": (date.today() - current_date).days <= 7,
                        }
                    )

            current_date += timedelta(days=1)

        return missing_workdays

    async def detect_regularization_opportunities(self, employee_id: UUID) -> list[dict[str, Any]]:
        """
        Detect regularization opportunities in last 15 working days.
        Groups consecutive missing punches into minimum series for bulk regularization.

        Requirements:
        - Only last 15 working days (excluding weekends)
        - Only past dates (not today or future)
        - Detects missing punch in/out
        - Groups consecutive days into minimum series
        """
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        today = date.today()

        # Get last 15 working days (excluding weekends and today)
        working_days = []
        current_date = today - timedelta(days=1)  # Start from yesterday
        days_found = 0

        while days_found < 15:
            # Skip weekends (Monday=0, Friday=4, Saturday=5, Sunday=6)
            if current_date.weekday() < 5:  # Monday to Friday
                working_days.append(current_date)
                days_found += 1
            current_date -= timedelta(days=1)

        # Reverse to get chronological order (oldest first)
        working_days.reverse()

        # Get punch records for these days
        from sqlalchemy import select

        punch_query = select(PunchRecord).where(
            and_(PunchRecord.employee_id == employee_id, PunchRecord.date.in_(working_days))
        )
        punch_result = await self.db.execute(punch_query)
        punch_records = list(punch_result.scalars().all())

        # Create a map of dates to punch records
        punch_map = {record.date: record for record in punch_records}

        # Get existing regularization requests for these days
        existing_query = select(AttendanceRegularizationRequest.punch_date).where(
            and_(
                AttendanceRegularizationRequest.employee_id == employee_id,
                AttendanceRegularizationRequest.punch_date.in_(working_days),
                AttendanceRegularizationRequest.status.in_(["DRAFT", "SUBMITTED", "APPROVED"]),
            )
        )
        existing_result = await self.db.execute(existing_query)
        existing_requests = existing_result.fetchall()

        existing_request_dates = {req[0] for req in existing_requests}

        # Analyze each working day
        missing_punch_days = []

        for work_date in working_days:
            # Skip if already has regularization request
            if work_date in existing_request_dates:
                continue

            punch_record = punch_map.get(work_date)
            missing_types = []

            if not punch_record:
                # No punch record at all - missing both punch in and out
                missing_types = ["PUNCH_IN", "PUNCH_OUT"]
            else:
                # Check for missing punch in or out
                if punch_record.punch_in is None:
                    missing_types.append("PUNCH_IN")
                if punch_record.punch_out is None:
                    missing_types.append("PUNCH_OUT")

            if missing_types:
                missing_punch_days.append(
                    {
                        "date": work_date,  # Keep as date object for internal processing
                        "day_name": work_date.strftime("%A"),
                        "missing_types": missing_types,
                        "has_punch_record": punch_record is not None,
                        "existing_punch_in": (
                            punch_record.punch_in.isoformat()
                            if punch_record and punch_record.punch_in
                            else None
                        ),
                        "existing_punch_out": (
                            punch_record.punch_out.isoformat()
                            if punch_record and punch_record.punch_out
                            else None
                        ),
                    }
                )

        return missing_punch_days

    def group_regularization_series(self, missing_days: list[dict]) -> list[dict[str, Any]]:
        """
        Group consecutive missing punch days into minimum series for bulk regularization.

        Example scenarios:
        - Day 1,2: Missing, Day 3: Complete, Day 4,5: Missing → 2 series: [1-2], [4-5]
        - Day 1: Missing, Day 2: Complete, Day 3: Missing, Day 4: Complete, Day 5: Missing → 3 series: [1], [3], [5]
        """

        if not missing_days:
            return []

        # Sort by date to ensure chronological order
        sorted_days = sorted(missing_days, key=lambda x: x["date"])

        series_groups = []
        current_series = [sorted_days[0]]

        for i in range(1, len(sorted_days)):
            current_date = sorted_days[i]["date"]
            prev_date = current_series[-1]["date"]

            # Check if dates are consecutive working days
            days_diff = (current_date - prev_date).days

            # If it's the next working day (1-3 days considering weekends)
            is_consecutive = False
            if days_diff == 1:  # Next day
                is_consecutive = True
            elif days_diff == 3 and prev_date.weekday() == 4:  # Friday to Monday
                is_consecutive = True

            if is_consecutive:
                current_series.append(sorted_days[i])
            else:
                # Start a new series
                series_groups.append(self._create_regularization_series(current_series))
                current_series = [sorted_days[i]]

        # Add the last series
        if current_series:
            series_groups.append(self._create_regularization_series(current_series))

        return series_groups

    def _create_regularization_series(self, days_series: list[dict]) -> dict[str, Any]:
        """Create a regularization series suggestion"""

        start_date = days_series[0]["date"]
        end_date = days_series[-1]["date"]
        total_days = len(days_series)

        # Determine missing types across the series
        all_missing_types = set()
        for day in days_series:
            all_missing_types.update(day["missing_types"])

        # Create title and message
        if total_days == 1:
            missing_desc = " and ".join(all_missing_types).replace("_", " ").title()
            title = f"Missing {missing_desc} for {start_date.strftime('%B %d, %Y')}"
            message = f"You have missing {missing_desc.lower()} for {start_date.strftime('%A, %B %d')}. Please submit a regularization request."
        else:
            title = f"Missing punches for {total_days} consecutive days"
            message = f"You have missing punch data from {start_date.strftime('%B %d')} to {end_date.strftime('%B %d, %Y')} ({total_days} days). Submit a bulk regularization request."

        # Convert day details to JSON-serializable format
        serializable_days = []
        for day in days_series:
            day_copy = day.copy()
            day_copy["date"] = day["date"].isoformat()  # Convert date to ISO string
            serializable_days.append(day_copy)

        return {
            "type": "MISSING_PUNCHES_SERIES",
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "total_days": total_days,
            "dates": [day["date"].isoformat() for day in days_series],
            "missing_types": list(all_missing_types),
            "days_details": serializable_days,  # Now JSON-serializable
            "title": title,
            "message": message,
            "priority": "HIGH",
            "action_text": (
                "Submit Regularization"
                if total_days == 1
                else f"Submit Bulk Request ({total_days} days)"
            ),
            "action_url": f"/attendance/regularize?start_date={start_date}&end_date={end_date}&bulk=true",
            "is_urgent": True,  # All regularizations are urgent as they're only for last 5 days
            "series_index": 0,  # Will be set by the caller
        }

    def group_consecutive_dates(self, missing_workdays: list[dict]) -> list[dict[str, Any]]:
        """Group consecutive missing workdays into date ranges for bulk regularization"""

        if not missing_workdays:
            return []

        # Sort by date
        sorted_days = sorted(missing_workdays, key=lambda x: x["date"])

        groups = []
        current_group = [sorted_days[0]]

        for i in range(1, len(sorted_days)):
            current_date = sorted_days[i]["date"]
            prev_date = current_group[-1]["date"]

            # Check if dates are consecutive (considering weekends)
            days_diff = (current_date - prev_date).days

            # If it's the next workday (1-3 days considering weekends)
            if days_diff <= 3:
                current_group.append(sorted_days[i])
            else:
                # Start a new group
                if len(current_group) >= 1:
                    groups.append(self._create_date_range_suggestion(current_group))
                current_group = [sorted_days[i]]

        # Add the last group
        if len(current_group) >= 1:
            groups.append(self._create_date_range_suggestion(current_group))

        return groups

    def _create_date_range_suggestion(self, date_group: list[dict]) -> dict[str, Any]:
        """Create a date range suggestion for regularization"""

        start_date = date_group[0]["date"]
        end_date = date_group[-1]["date"]
        total_days = len(date_group)

        # Determine suggestion type and urgency
        recent_days = sum(1 for day in date_group if day["is_recent"])
        is_urgent = recent_days > 0

        if total_days == 1:
            title = f"Missing attendance for {start_date.strftime('%B %d, %Y')}"
            message = f"You have missing attendance for {start_date.strftime('%A, %B %d')}. Please submit a regularization request."
        else:
            title = f"Missing attendance for {total_days} days"
            message = f"You have missing attendance from {start_date.strftime('%B %d')} to {end_date.strftime('%B %d, %Y')} ({total_days} days). Consider submitting a bulk regularization request."

        return {
            "type": "MISSING_WORKDAYS",
            "start_date": start_date.isoformat(),  # Convert to ISO string
            "end_date": end_date.isoformat(),  # Convert to ISO string
            "total_days": total_days,
            "dates": [
                day["date"].isoformat() for day in date_group
            ],  # Convert all dates to ISO strings
            "title": title,
            "message": message,
            "priority": "HIGH" if is_urgent else "NORMAL",
            "action_text": (
                "Submit Regularization"
                if total_days == 1
                else f"Submit Bulk Request ({total_days} days)"
            ),
            "action_url": f"/attendance/regularize?start_date={start_date}&end_date={end_date}",
            "is_urgent": is_urgent,
            "recent_days": recent_days,
        }

    async def create_regularization_action_notifications(
        self, employee_id: UUID
    ) -> list[Notification]:
        """Create action notifications for missing punches in last 15 working days"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        notifications = []

        # Use new logic: detect regularization opportunities in last 15 working days
        missing_punch_days = await self.detect_regularization_opportunities(employee_id)

        if missing_punch_days:
            # Group consecutive missing days into minimum series
            series_groups = self.group_regularization_series(missing_punch_days)

            for i, series in enumerate(series_groups):
                # Set series index for reference
                series["series_index"] = i + 1

                notification = await self.notification_service.create_notification(
                    recipient_id=employee_id,
                    notification_type=NotificationType.ACTION,
                    category=NotificationCategory.ATTENDANCE_REGULARIZATION,
                    title=series["title"],
                    message=series["message"],
                    priority=NotificationPriority.HIGH,  # All regularizations are high priority
                    action_text=series["action_text"],
                    action_url=series["action_url"],
                    expires_at=datetime.now(timezone.utc)
                    + timedelta(days=5),  # 5 days to submit regularization
                    notification_metadata={
                        "series": series,
                        "action_type": "REGULARIZE_MISSING_PUNCHES",
                        "regularization_scope": "LAST_5_WORKING_DAYS",
                        "date_range": {
                            "start_date": series["start_date"],
                            "end_date": series["end_date"],
                            "total_days": series["total_days"],
                        },
                        "missing_types": series["missing_types"],
                        "series_index": series["series_index"],
                        "total_series": len(series_groups),
                    },
                    tags=[
                        "attendance",
                        "action_required",
                        "regularization",
                        "last_5_days",
                        "bulk_request" if series["total_days"] > 1 else "single_day",
                        f"series_{series['series_index']}",
                    ],
                )

                notifications.append(notification)

        return notifications

    async def create_regularization_request(
        self,
        employee_id: UUID,
        punch_date: date,
        reason: RegularizationReason,
        missing_punch_type: str,
        requested_punch_in: datetime | None = None,
        requested_punch_out: datetime | None = None,
        description: str | None = None,
        supporting_documents: list[str] | None = None,
    ) -> AttendanceRegularizationRequest:
        """Create a new regularization request"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        validate.validate_required_field(missing_punch_type, "Missing Punch Type")

        # Get punch record
        from sqlalchemy import select

        punch_query = (
            select(PunchRecord)
            .where(and_(PunchRecord.employee_id == employee_id, PunchRecord.date == punch_date))
            .order_by(PunchRecord.created_at.desc())
        )
        punch_result = await self.db.execute(punch_query)
        punch_record = punch_result.scalars().first()

        if not punch_record:
            raise ValueError("Punch record not found for the specified date")

        # Get employee's manager
        employee_query = select(Employee).where(Employee.id == employee_id)
        employee_result = await self.db.execute(employee_query)
        employee = employee_result.scalar_one_or_none()
        if not employee:
            raise ValueError("Employee not found")

        manager_id = employee.manager_l1_id
        if not manager_id:
            raise ValueError("No manager assigned for approval")

        # Create regularization request
        request = AttendanceRegularizationRequest(
            employee_id=employee_id,
            punch_date=punch_date,
            reason=reason,
            missing_punch_type=missing_punch_type,
            requested_punch_in=requested_punch_in,
            requested_punch_out=requested_punch_out,
            description=description,
            supporting_documents=supporting_documents or [],
            punch_record_id=punch_record.punch_id,
            manager_id=manager_id,
        )

        self.db.add(request)
        await self.db.commit()
        await self.db.refresh(request)

        # Submit for approval immediately
        request.submit_for_approval(manager_id)
        await self.db.commit()

        # Create notifications
        await self._create_regularization_notifications(request)

        return request

    async def _create_regularization_notifications(
        self, request: AttendanceRegularizationRequest
    ) -> None:
        """Create notifications for regularization request workflow"""

        # 1. Read notification for employee (request submitted)
        await self.notification_service.create_notification(
            recipient_id=request.employee_id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.ATTENDANCE_REGULARIZATION,
            title="Regularization Request Submitted",
            message=f"Your attendance regularization request for {request.punch_date.strftime('%B %d, %Y')} has been submitted and is pending approval from your manager.",
            notification_metadata={
                "request_id": str(request.id),
                "reason": request.reason.value,
                "punch_date": request.punch_date.isoformat(),
                "status": "SUBMITTED",
            },
            tags=["regularization", "submitted", "pending_approval"],
        )

        # 2. Action notification for manager (approval required)
        if request.manager_id:
            from sqlalchemy import select

            manager_query = select(Employee).where(Employee.id == request.manager_id)
            manager_result = await self.db.execute(manager_query)
            manager = manager_result.scalar_one_or_none()

            employee_query = select(Employee).where(Employee.id == request.employee_id)
            employee_result = await self.db.execute(employee_query)
            employee = employee_result.scalar_one_or_none()

            await self.notification_service.create_notification(
                recipient_id=request.manager_id,
                notification_type=NotificationType.ACTION,
                category=NotificationCategory.ATTENDANCE_REGULARIZATION,
                title="Attendance Regularization Approval Required",
                message=f"{employee.full_name if employee else 'Employee'} has submitted an attendance regularization request for {request.punch_date.strftime('%B %d, %Y')}. Reason: {request.reason_display}",
                priority=NotificationPriority.HIGH,
                action_text="Review & Approve",
                action_url=f"/manager/approvals/regularization/{request.id}",
                reference_type="regularization_request",
                reference_id=request.id,
                expires_at=datetime.now(timezone.utc) + timedelta(days=3),  # 3 days to respond
                notification_metadata={
                    "request_id": str(request.id),
                    "employee_name": employee.full_name if employee else "",
                    "reason": request.reason.value,
                    "punch_date": request.punch_date.isoformat(),
                    "missing_punch_type": request.missing_punch_type,
                    "action_type": "APPROVE_REGULARIZATION",
                },
                tags=["regularization", "approval_required", "manager_action"],
            )

    async def approve_regularization_request(
        self,
        request_id: UUID,
        manager_id: UUID,
        approved_punch_in: datetime | None = None,
        approved_punch_out: datetime | None = None,
        comments: str | None = None,
    ) -> AttendanceRegularizationRequest:
        """Approve regularization request and update punch record"""
        # Validate inputs
        request_id = validate.validate_uuid(request_id, "Request ID")
        manager_id = validate.validate_uuid(manager_id, "Manager ID")

        from sqlalchemy import select

        request_query = select(AttendanceRegularizationRequest).where(
            AttendanceRegularizationRequest.id == request_id
        )
        request_result = await self.db.execute(request_query)
        request = request_result.scalar_one_or_none()

        if not request:
            raise ValueError("Regularization request not found")

        if request.manager_id != manager_id:
            raise ValueError("Not authorized to approve this request")

        if request.status != "SUBMITTED":
            raise ValueError("Request is not in submitted status")

        # Update request
        request.status = "APPROVED"
        request.approved_punch_in = approved_punch_in or request.requested_punch_in
        request.approved_punch_out = approved_punch_out or request.requested_punch_out
        request.manager_comments = comments
        request.processed_at = datetime.now(timezone.utc)

        # Update punch record
        if request.punch_record_id:
            punch_query = select(PunchRecord).where(PunchRecord.punch_id == request.punch_record_id)
            punch_result = await self.db.execute(punch_query)
            punch_record = punch_result.scalar_one_or_none()

            if punch_record:
                if request.missing_punch_type in ["PUNCH_IN", "BOTH"] and request.approved_punch_in:
                    punch_record.punch_in = request.approved_punch_in

                if (
                    request.missing_punch_type in ["PUNCH_OUT", "BOTH"]
                    and request.approved_punch_out
                ):
                    punch_record.punch_out = request.approved_punch_out

                # Recalculate total hours
                punch_record.calculate_total_hours()
                punch_record.validation_notes = (
                    f"Regularized via request {request.id}: {comments or 'Approved'}"
                )

        await self.db.commit()

        # Create completion notifications
        await self._create_approval_notifications(request, True)

        return request

    async def reject_regularization_request(
        self,
        request_id: UUID,
        manager_id: UUID,
        comments: str,
    ) -> AttendanceRegularizationRequest:
        """Reject regularization request"""

        request = await self.db.execute(
            select(AttendanceRegularizationRequest).where(
                AttendanceRegularizationRequest.id == request_id
            )
        ).scalar_one_or_none()

        if not request:
            raise ValueError("Regularization request not found")

        if request.manager_id != manager_id:
            raise ValueError("Not authorized to reject this request")

        if request.status != "SUBMITTED":
            raise ValueError("Request is not in submitted status")

        # Update request
        request.status = "REJECTED"
        request.manager_comments = comments
        request.processed_at = datetime.now(timezone.utc)

        await self.db.commit()

        # Create completion notifications
        self._create_approval_notifications(request, False)

        return request

    async def request_changes_regularization(
        self,
        request_id: UUID,
        manager_id: UUID,
        comments: str,
    ) -> AttendanceRegularizationRequest:
        """Request changes to regularization request"""

        request = await self.db.execute(
            select(AttendanceRegularizationRequest).where(
                AttendanceRegularizationRequest.id == request_id
            )
        ).scalar_one_or_none()

        if not request:
            raise ValueError("Regularization request not found")

        if request.manager_id != manager_id:
            raise ValueError("Not authorized to request changes")

        if request.status != "SUBMITTED":
            raise ValueError("Request is not in submitted status")

        # Update request to draft for re-submission
        request.status = "DRAFT"
        request.manager_comments = comments

        await self.db.commit()

        # Create change request notification
        employee = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        ).scalar_one_or_none()
        manager = await self.db.execute(
            select(Employee).where(Employee.id == manager_id)
        ).scalar_one_or_none()

        await self.notification_service.create_notification(
            recipient_id=request.employee_id,
            notification_type=NotificationType.ACTION,
            category=NotificationCategory.ATTENDANCE_REGULARIZATION,
            title="Regularization Request Needs Changes",
            message=f"Your manager ({manager.full_name if manager else 'Manager'}) has requested changes to your attendance regularization request for {request.punch_date.strftime('%B %d, %Y')}. Comments: {comments}",
            priority=NotificationPriority.HIGH,
            action_text="Resubmit Request",
            action_url=f"/employee/attendance/regularize/{request.id}",
            reference_type="regularization_request",
            reference_id=request.id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=5),
            notification_metadata={
                "request_id": str(request.id),
                "manager_comments": comments,
                "punch_date": request.punch_date.isoformat(),
                "action_type": "RESUBMIT_REGULARIZATION",
            },
            tags=["regularization", "changes_requested", "resubmit"],
        )

        return request

    async def _create_approval_notifications(
        self, request: AttendanceRegularizationRequest, approved: bool
    ) -> None:
        """Create notifications after manager approval/rejection"""

        employee = await self.db.execute(
            select(Employee).where(Employee.id == request.employee_id)
        ).scalar_one_or_none()
        manager = await self.db.execute(
            select(Employee).where(Employee.id == request.manager_id)
        ).scalar_one_or_none()

        status_text = "approved" if approved else "rejected"
        title = f"Regularization Request {status_text.title()}"

        # Employee notification
        await self.notification_service.create_notification(
            recipient_id=request.employee_id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.ATTENDANCE_REGULARIZATION,
            title=title,
            message=f"Your attendance regularization request for {request.punch_date.strftime('%B %d, %Y')} has been {status_text} by your manager{f'. Comments: {request.manager_comments}' if request.manager_comments else '.'}",
            notification_metadata={
                "request_id": str(request.id),
                "status": request.status,
                "manager_comments": request.manager_comments,
                "punch_date": request.punch_date.isoformat(),
                "approved": approved,
            },
            tags=["regularization", status_text, "completed"],
        )

        # Manager notification
        await self.notification_service.create_notification(
            recipient_id=request.manager_id,
            notification_type=NotificationType.READ,
            category=NotificationCategory.ATTENDANCE_REGULARIZATION,
            title=f"Regularization Request {status_text.title()}",
            message=f"You have {status_text} the attendance regularization request from {employee.full_name if employee else 'Employee'} for {request.punch_date.strftime('%B %d, %Y')}.",
            notification_metadata={
                "request_id": str(request.id),
                "employee_name": employee.full_name if employee else "",
                "status": request.status,
                "punch_date": request.punch_date.isoformat(),
                "approved": approved,
            },
            tags=["regularization", status_text, "manager_action_completed"],
        )

    async def get_pending_regularization_requests(
        self, manager_id: UUID
    ) -> list[AttendanceRegularizationRequest]:
        """Get pending regularization requests for a manager"""
        # Validate inputs
        manager_id = validate.validate_uuid(manager_id, "Manager ID")

        return (
            await self.db.execute(
                select(AttendanceRegularizationRequest)
                .where(
                    and_(
                        AttendanceRegularizationRequest.manager_id == manager_id,
                        AttendanceRegularizationRequest.status == "SUBMITTED",
                    )
                )
                .order_by(desc(AttendanceRegularizationRequest.submitted_at))
            )
            .scalars()
            .all()
        )

    async def get_employee_regularization_history(
        self, employee_id: UUID, limit: int = 20
    ) -> list[AttendanceRegularizationRequest]:
        """Get regularization request history for an employee"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        return (
            await self.db.execute(
                select(AttendanceRegularizationRequest)
                .where(AttendanceRegularizationRequest.employee_id == employee_id)
                .order_by(desc(AttendanceRegularizationRequest.created_at))
                .limit(limit)
            )
            .scalars()
            .all()
        )
