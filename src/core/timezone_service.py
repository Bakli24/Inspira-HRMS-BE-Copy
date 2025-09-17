"""
Timezone Service for Global HRMS Deployment

This service handles timezone-aware calculations and conversions for employees
working across different timezones worldwide.
"""

from datetime import date, datetime, time, timedelta
from typing import Optional, Tuple
from uuid import UUID

import pytz
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee import Employee
from src.models.location import Location


class TimezoneService:
    """Service to handle timezone conversions and employee-specific timezones"""

    # Common timezone mappings for quick reference
    COMMON_TIMEZONES = {
        "UTC": "UTC",
        "IST": "Asia/Kolkata",
        "EST": "America/New_York",
        "PST": "America/Los_Angeles",
        "GMT": "Europe/London",
        "CET": "Europe/Berlin",
        "JST": "Asia/Tokyo",
        "AEST": "Australia/Sydney",
    }

    @classmethod
    def get_timezone_by_name(cls, timezone_name: str) -> pytz.BaseTzInfo:
        """Get timezone object by name with fallback to UTC"""
        try:
            # Check if it's a common timezone abbreviation
            if timezone_name in cls.COMMON_TIMEZONES:
                timezone_name = cls.COMMON_TIMEZONES[timezone_name]
            return pytz.timezone(timezone_name)
        except pytz.UnknownTimeZoneError:
            print(f"Warning: Unknown timezone '{timezone_name}', falling back to UTC")
            return pytz.UTC

    @classmethod
    async def get_employee_timezone(
        cls, employee_id: UUID, session: AsyncSession
    ) -> pytz.BaseTzInfo:
        """
        Get employee's timezone based on their location or profile settings.
        Falls back to UTC if no timezone is configured.
        """
        try:
            # Get employee with location details
            query = (
                select(Employee, Location)
                .join(Location, Employee.base_location_id == Location.id, isouter=True)
                .where(Employee.id == employee_id)
            )

            result = await session.execute(query)
            employee_data = result.first()

            if not employee_data:
                return pytz.UTC

            employee, location = employee_data

            # Priority 1: Employee's personal timezone preference (if implemented)
            if hasattr(employee, "timezone") and employee.timezone:
                return cls.get_timezone_by_name(employee.timezone)

            # Priority 2: Location's timezone
            if location and hasattr(location, "timezone") and location.timezone:
                return cls.get_timezone_by_name(location.timezone)

            # Priority 3: Location's country timezone (basic mapping)
            if location and location.country:
                country_timezone = cls._get_country_default_timezone(location.country)
                if country_timezone:
                    return cls.get_timezone_by_name(country_timezone)

            # Fallback: UTC
            return pytz.UTC

        except Exception as e:
            print(f"Error getting employee timezone: {e}")
            return pytz.UTC

    @classmethod
    def _get_country_default_timezone(cls, country: str) -> Optional[str]:
        """Get default timezone for a country (basic mapping)"""
        country_timezones = {
            "India": "Asia/Kolkata",
            "United States": "America/New_York",
            "United Kingdom": "Europe/London",
            "Germany": "Europe/Berlin",
            "Japan": "Asia/Tokyo",
            "Australia": "Australia/Sydney",
            "China": "Asia/Shanghai",
            "Singapore": "Asia/Singapore",
            "UAE": "Asia/Dubai",
            "Canada": "America/Toronto",
            "Brazil": "America/Sao_Paulo",
            "France": "Europe/Paris",
            "Netherlands": "Europe/Amsterdam",
        }
        return country_timezones.get(country)

    @classmethod
    def convert_utc_to_employee_timezone(
        cls, utc_datetime: datetime, employee_timezone: pytz.BaseTzInfo
    ) -> datetime:
        """Convert UTC datetime to employee's timezone"""
        if utc_datetime.tzinfo is None:
            utc_datetime = pytz.UTC.localize(utc_datetime)
        elif utc_datetime.tzinfo != pytz.UTC:
            utc_datetime = utc_datetime.astimezone(pytz.UTC)

        return utc_datetime.astimezone(employee_timezone)

    @classmethod
    def convert_employee_to_utc(
        cls, local_datetime: datetime, employee_timezone: pytz.BaseTzInfo
    ) -> datetime:
        """Convert employee's local time to UTC"""
        if local_datetime.tzinfo is None:
            local_datetime = employee_timezone.localize(local_datetime)

        return local_datetime.astimezone(pytz.UTC)

    @classmethod
    def get_employee_current_time(cls, employee_timezone: pytz.BaseTzInfo) -> datetime:
        """Get current time in employee's timezone"""
        utc_now = datetime.now(pytz.UTC)
        return cls.convert_utc_to_employee_timezone(utc_now, employee_timezone)

    @classmethod
    def calculate_timezone_aware_shift_date(
        cls,
        punch_time: datetime,
        employee_timezone: pytz.BaseTzInfo,
        shift_rollover_time: time = time(0, 0),
        is_night_shift: bool = False,
    ) -> date:
        """
        Calculate shift date considering employee's timezone.

        Args:
            punch_time: The UTC punch time
            employee_timezone: Employee's timezone
            shift_rollover_time: Time when shift date rolls over
            is_night_shift: Whether this is a night shift (different rollover rules)

        Returns:
            The correct shift date in employee's timezone
        """
        # Convert punch time to employee's timezone
        local_punch_time = cls.convert_utc_to_employee_timezone(punch_time, employee_timezone)

        local_date = local_punch_time.date()
        local_time = local_punch_time.time()

        if is_night_shift:
            # Night shift rollover at noon (12:00 PM) in employee's timezone
            rollover_time = time(12, 0)
            if local_time < rollover_time:
                # Before noon, belongs to previous day's night shift
                return local_date - timedelta(days=1)
            else:
                # After noon, belongs to today's night shift
                return local_date
        else:
            # Regular shift rollover at specified time (usually midnight)
            if local_time < shift_rollover_time:
                # Before rollover time, belongs to previous day
                return local_date - timedelta(days=1)
            else:
                # After rollover time, belongs to today
                return local_date

    @classmethod
    def create_timezone_aware_response(
        cls, utc_times: dict, employee_timezone: pytz.BaseTzInfo
    ) -> dict:
        """
        Create timezone-aware response with both UTC and local times.

        Args:
            utc_times: Dict with UTC datetime values
            employee_timezone: Employee's timezone

        Returns:
            Dict with both UTC and local time representations
        """
        response = {
            "timezone_info": {
                "employee_timezone": str(employee_timezone),
                "timezone_name": employee_timezone.zone,
                "utc_offset": cls.get_utc_offset_string(employee_timezone),
            }
        }

        # Convert UTC times to local times
        for key, utc_time in utc_times.items():
            if isinstance(utc_time, datetime):
                local_time = cls.convert_utc_to_employee_timezone(utc_time, employee_timezone)
                response[key] = {
                    "utc": utc_time.isoformat(),
                    "local": local_time.isoformat(),
                    "local_display": local_time.strftime("%Y-%m-%d %H:%M:%S %Z"),
                }
            else:
                response[key] = utc_time

        return response

    @classmethod
    def get_utc_offset_string(cls, timezone: pytz.BaseTzInfo) -> str:
        """Get UTC offset string for a timezone (e.g., '+05:30')"""
        now = datetime.now(timezone)
        offset = now.utcoffset()
        if offset is None:
            return "+00:00"

        total_seconds = int(offset.total_seconds())
        hours, remainder = divmod(abs(total_seconds), 3600)
        minutes = remainder // 60
        sign = "+" if total_seconds >= 0 else "-"

        return f"{sign}{hours:02d}:{minutes:02d}"

    @classmethod
    def validate_timezone(cls, timezone_name: str) -> bool:
        """Validate if a timezone name is valid"""
        try:
            pytz.timezone(timezone_name)
            return True
        except pytz.UnknownTimeZoneError:
            return False

    @classmethod
    def process_client_timezone(cls, client_timezone: str, employee_id: str = None) -> str:
        """
        Process and validate client timezone for global deployment.
        Always prioritizes client timezone over database lookups.

        Args:
            client_timezone: Timezone provided by client
            employee_id: Employee ID for logging purposes

        Returns:
            Validated timezone string (defaults to UTC if invalid)
        """
        if not client_timezone or client_timezone == "SKIP_DB_LOOKUP":
            print(f"⚠️ No client timezone provided for employee {employee_id}, defaulting to UTC")
            return "UTC"

        if cls.validate_timezone(client_timezone):
            return client_timezone
        else:
            print(f"⚠️ Invalid client timezone '{client_timezone}' for employee {employee_id}, defaulting to UTC")
            return "UTC"

    @classmethod
    def get_all_timezones(cls) -> list[str]:
        """Get list of all available timezones"""
        return list(pytz.all_timezones)

    @classmethod
    def get_common_timezones(cls) -> dict:
        """Get dictionary of common timezones with their descriptions"""
        return {
            "Asia/Kolkata": "India Standard Time (IST, UTC+05:30)",
            "America/New_York": "Eastern Time (EST/EDT, UTC-05:00/-04:00)",
            "America/Los_Angeles": "Pacific Time (PST/PDT, UTC-08:00/-07:00)",
            "Europe/London": "Greenwich Mean Time (GMT/BST, UTC+00:00/+01:00)",
            "Europe/Berlin": "Central European Time (CET/CEST, UTC+01:00/+02:00)",
            "Asia/Tokyo": "Japan Standard Time (JST, UTC+09:00)",
            "Australia/Sydney": "Australian Eastern Time (AEST/AEDT, UTC+10:00/+11:00)",
            "Asia/Shanghai": "China Standard Time (CST, UTC+08:00)",
            "Asia/Singapore": "Singapore Standard Time (SST, UTC+08:00)",
            "Asia/Dubai": "Gulf Standard Time (GST, UTC+04:00)",
            "UTC": "Coordinated Universal Time (UTC+00:00)",
        }
