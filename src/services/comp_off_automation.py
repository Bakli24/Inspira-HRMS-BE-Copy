"""Automated comp-off credit calculation service"""

from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from src.models.compoff import CompOffBalance
from src.models.employee import Employee
from src.models.leave import Holiday
from src.models.punch import PunchRecord
from src.models.roster import RosterEntry

# CompOffService removed with workflow system


class CompOffAutomationService:
    """Service for automated comp-off calculations and maintenance"""

    def __init__(self, db: Session):
        self.db = db
        from src.services.compoff_service import CompOffService
        # Note: CompOffService is async-based, but AutomationService seems to use sync Session.
        # This might need reconciliation if the app is purely async.
        # For now, I'll keep the current structure but fix the missing attribute.
        self.comp_off_service = CompOffService(db)

    def process_daily_comp_off_calculations(self, target_date: date | None = None) -> dict:
        """
        Process comp-off calculations for a specific date or yesterday.
        This should be run daily via a scheduled job.
        """
        if target_date is None:
            target_date = date.today() - timedelta(days=1)  # Process previous day

        results = {
            "processed_date": target_date.isoformat(),
            "total_punch_records": 0,
            "comp_off_eligible_records": 0,
            "comp_off_credits_created": 0,
            "total_credits_earned": Decimal("0.0"),
            "errors": [],
        }

        try:
            # Get all punch records for the target date
            punch_records = (
                self.db.query(PunchRecord)
                .filter(
                    and_(
                        PunchRecord.date == target_date,
                        PunchRecord.punch_status == "VALID",
                        PunchRecord.total_hours.isnot(None),
                        PunchRecord.total_hours >= Decimal("4.0"),  # Minimum 4 hours
                    )
                )
                .all()
            )

            results["total_punch_records"] = len(punch_records)

            # Process each punch record individually to determine holiday/weekend status per employee
            for punch_record in punch_records:
                try:
                    # Get employee and their location state
                    employee = self.db.query(Employee).filter(Employee.id == punch_record.employee_id).first()
                    employee_state = None
                    if employee:
                        # Prioritize work_location (deputed) over base_location (registered)
                        loc = employee.work_location or employee.base_location
                        if loc:
                            employee_state = loc.state

                    # Check if target date is holiday (for this specific employee), weekend, or has WO shifts
                    is_holiday = self._is_holiday(target_date, employee_state)
                    is_weekend = self._is_weekend(target_date)
                    # Check if comp-off already exists for this employee and date
                    existing_balance = (
                        self.db.query(CompOffBalance)
                        .filter(
                            and_(
                                CompOffBalance.employee_id == punch_record.employee_id,
                                CompOffBalance.work_date == target_date,
                            )
                        )
                        .first()
                    )

                    if existing_balance:
                        continue  # Already processed

                    # Check if employee has WO shift for this date
                    is_wo_shift = self._is_wo_shift(punch_record.employee_id, target_date)

                    # Only process if it's a holiday or a WO shift
                    if not is_holiday and not is_wo_shift:
                        continue

                    # Calculate comp-off credits
                    # Passing is_holiday to the service
                    comp_off_balance = self.comp_off_service.calculate_comp_off_credits(
                        employee_id=punch_record.employee_id,
                        work_date=target_date,
                        hours_worked=punch_record.total_hours,
                        is_holiday=is_holiday,
                        is_weekend=is_weekend,
                        is_wo_shift=is_wo_shift,
                    )

                    if comp_off_balance:
                        results["comp_off_eligible_records"] += 1
                        results["comp_off_credits_created"] += 1
                        results["total_credits_earned"] += comp_off_balance.credits_earned

                        # Update punch record to mark comp-off processed
                        punch_record.validation_notes = (
                            punch_record.validation_notes or ""
                        ) + f" | Comp-off {comp_off_balance.credits_earned} credits earned"

                except Exception as e:
                    results["errors"].append(
                        {
                            "employee_id": str(punch_record.employee_id),
                            "punch_id": str(punch_record.punch_id),
                            "error": str(e),
                        }
                    )

            self.db.commit()

        except Exception as e:
            self.db.rollback()
            results["errors"].append({"general_error": str(e)})

        return results

    def expire_old_comp_off_credits(self) -> dict:
        """
        Expire comp-off credits that are older than 90 days.
        This should be run daily via a scheduled job.
        """
        results = {
            "processed_date": date.today().isoformat(),
            "expired_count": 0,
            "total_credits_expired": Decimal("0.0"),
            "affected_employees": [],
        }

        try:
            # Get balances that should be expired
            expiring_balances = (
                self.db.query(CompOffBalance)
                .filter(
                    and_(
                        CompOffBalance.expires_on <= date.today(),
                        not CompOffBalance.is_expired,
                        CompOffBalance.credits_available > 0,
                        CompOffBalance.is_active,
                    )
                )
                .all()
            )

            for balance in expiring_balances:
                results["expired_count"] += 1
                results["total_credits_expired"] += balance.credits_available

                # Track affected employees
                employee_id = str(balance.employee_id)
                if employee_id not in results["affected_employees"]:
                    results["affected_employees"].append(employee_id)

                # Expire the balance
                balance.is_expired = True
                balance.credits_available = Decimal("0.0")

            self.db.commit()

        except Exception as e:
            self.db.rollback()
            results["error"] = str(e)

        return results

    def generate_comp_off_expiry_reminders(self, days_ahead: int = 30) -> list[dict]:
        """
        Generate reminders for comp-off credits expiring soon.
        Returns list of employee notifications.
        """
        expiry_threshold = date.today() + timedelta(days=days_ahead)

        # Get balances expiring soon
        expiring_balances = (
            self.db.query(
                CompOffBalance.employee_id,
                func.sum(CompOffBalance.credits_available).label("expiring_credits"),
                func.min(CompOffBalance.expires_on).label("earliest_expiry"),
            )
            .filter(
                and_(
                    CompOffBalance.expires_on <= expiry_threshold,
                    CompOffBalance.expires_on > date.today(),
                    not CompOffBalance.is_expired,
                    CompOffBalance.credits_available > 0,
                    CompOffBalance.is_active,
                )
            )
            .group_by(CompOffBalance.employee_id)
            .all()
        )

        reminders = []
        for balance_summary in expiring_balances:
            employee = (
                self.db.query(Employee).filter(Employee.id == balance_summary.employee_id).first()
            )

            if employee:
                days_until_expiry = (balance_summary.earliest_expiry - date.today()).days

                reminders.append(
                    {
                        "employee_id": str(employee.id),
                        "employee_name": employee.display_name,
                        "employee_email": employee.email,
                        "expiring_credits": float(balance_summary.expiring_credits),
                        "earliest_expiry_date": balance_summary.earliest_expiry.isoformat(),
                        "days_until_expiry": days_until_expiry,
                        "message": f"You have {balance_summary.expiring_credits} comp-off credits expiring on {balance_summary.earliest_expiry}. Please plan to use them before they expire.",
                    }
                )

        return reminders

    def get_comp_off_usage_statistics(
        self, start_date: date | None = None, end_date: date | None = None
    ) -> dict:
        """Get comp-off usage statistics for reporting"""

        if start_date is None:
            start_date = date.today() - timedelta(days=30)
        if end_date is None:
            end_date = date.today()

        # Credits earned in period
        earned_query = (
            self.db.query(
                func.sum(CompOffBalance.credits_earned).label("total_earned"),
                func.count(CompOffBalance.id).label("earning_instances"),
            )
            .filter(
                and_(
                    CompOffBalance.earned_date >= start_date,
                    CompOffBalance.earned_date <= end_date,
                    CompOffBalance.is_active,
                )
            )
            .first()
        )

        # Credits used in period (based on updated_at for redemptions)
        used_query = (
            self.db.query(func.sum(CompOffBalance.credits_used).label("total_used"))
            .filter(
                and_(
                    CompOffBalance.updated_at >= datetime.combine(start_date, datetime.min.time()),
                    CompOffBalance.updated_at <= datetime.combine(end_date, datetime.max.time()),
                    CompOffBalance.credits_used > 0,
                    CompOffBalance.is_active,
                )
            )
            .first()
        )

        # Current available credits
        available_query = (
            self.db.query(
                func.sum(CompOffBalance.credits_available).label("total_available"),
                func.count(func.distinct(CompOffBalance.employee_id)).label(
                    "employees_with_credits"
                ),
            )
            .filter(
                and_(
                    not CompOffBalance.is_expired,
                    CompOffBalance.is_active,
                    CompOffBalance.credits_available > 0,
                )
            )
            .first()
        )

        # Expired credits in period
        expired_query = (
            self.db.query(func.count(CompOffBalance.id).label("expired_instances"))
            .filter(
                and_(
                    CompOffBalance.expires_on >= start_date,
                    CompOffBalance.expires_on <= end_date,
                    CompOffBalance.is_expired,
                )
            )
            .first()
        )

        return {
            "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            "earned": {
                "total_credits": float(earned_query.total_earned or 0),
                "earning_instances": earned_query.earning_instances or 0,
            },
            "used": {"total_credits": float(used_query.total_used or 0)},
            "available": {
                "total_credits": float(available_query.total_available or 0),
                "employees_with_credits": available_query.employees_with_credits or 0,
            },
            "expired": {"expired_instances": expired_query.expired_instances or 0},
        }

    def _is_holiday(self, check_date: date, employee_state: str | None = None) -> bool:
        """Check if a date is a holiday for a specific employee state"""
        from sqlalchemy import func
        
        # Build query for holidays on this date
        query = self.db.query(Holiday).filter(
            and_(Holiday.holiday_date == check_date, Holiday.is_active)
        )
        
        # Filter for National (no state) or Regional (matches employee state)
        if employee_state:
            query = query.filter(
                or_(
                    func.cardinality(Holiday.state) == 0,
                    Holiday.state.any(employee_state)
                )
            )
        else:
            # If no state known, only national holidays apply
            query = query.filter(func.cardinality(Holiday.state) == 0)
            
        holiday = query.first()
        return holiday is not None

    def _is_weekend(self, check_date: date) -> bool:
        """Check if a date is a weekend (Saturday=5, Sunday=6)"""
        return check_date.weekday() >= 5  # Saturday or Sunday

    def _is_wo_shift(self, employee_id: str, check_date: date) -> bool:
        """Check if an employee has WO (Work On) shift for a specific date"""
        roster_entry = (
            self.db.query(RosterEntry)
            .filter(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == check_date,
                    RosterEntry.shift_code == "WO",
                )
            )
            .first()
        )
        return roster_entry is not None

    def recalculate_comp_off_for_employee(
        self, employee_id: str, start_date: date, end_date: date
    ) -> dict:
        """
        Recalculate comp-off credits for an employee within a date range.
        Useful for corrections or backfill operations.
        """
        results = {
            "employee_id": employee_id,
            "period": {"start_date": start_date.isoformat(), "end_date": end_date.isoformat()},
            "processed_dates": [],
            "credits_created": 0,
            "total_credits": Decimal("0.0"),
            "errors": [],
        }

        try:
            # Get punch records for the employee in the date range
            punch_records = (
                self.db.query(PunchRecord)
                .filter(
                    and_(
                        PunchRecord.employee_id == employee_id,
                        PunchRecord.date >= start_date,
                        PunchRecord.date <= end_date,
                        PunchRecord.punch_status == "VALID",
                        PunchRecord.total_hours.isnot(None),
                        PunchRecord.total_hours >= Decimal("4.0"),
                    )
                )
                .all()
            )

            for punch_record in punch_records:
                work_date = punch_record.date

                # Get employee state with priority: work_location -> base_location
                employee = self.db.query(Employee).filter(Employee.id == employee_id).first()
                employee_state = None
                if employee:
                    loc = employee.work_location or employee.base_location
                    if loc:
                        employee_state = loc.state

                # Check if it's holiday, weekend, or WO shift
                is_holiday = self._is_holiday(work_date, employee_state)
                is_weekend = self._is_weekend(work_date)
                is_wo_shift = self._is_wo_shift(employee_id, work_date)

                # Only process if it's a holiday or a WO shift
                if not is_holiday and not is_wo_shift:
                    continue

                try:
                    # Check if comp-off already exists
                    existing_balance = (
                        self.db.query(CompOffBalance)
                        .filter(
                            and_(
                                CompOffBalance.employee_id == employee_id,
                                CompOffBalance.work_date == work_date,
                            )
                        )
                        .first()
                    )

                    if existing_balance:
                        continue  # Skip if already exists

                    # Calculate comp-off credits
                    comp_off_balance = self.comp_off_service.calculate_comp_off_credits(
                        employee_id=employee_id,
                        work_date=work_date,
                        hours_worked=punch_record.total_hours,
                        is_holiday=is_holiday,
                        is_weekend=is_weekend,
                        is_wo_shift=is_wo_shift,
                    )

                    if comp_off_balance:
                        results["processed_dates"].append(work_date.isoformat())
                        results["credits_created"] += 1
                        results["total_credits"] += comp_off_balance.credits_earned

                except Exception as e:
                    results["errors"].append({"work_date": work_date.isoformat(), "error": str(e)})

            self.db.commit()

        except Exception as e:
            self.db.rollback()
            results["errors"].append({"general_error": str(e)})

        return results
