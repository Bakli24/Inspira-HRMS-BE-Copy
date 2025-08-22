"""
Comprehensive test cases for Shift model.
Tests shift timing, overnight shifts, break calculations, timezone handling, and edge cases.
"""

from datetime import UTC, datetime, time, timedelta

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models.employee import Employee
from src.models.shift import Shift


class TestShiftModel:
    """Test Shift model creation, validation, and time calculations"""

    def test_create_minimal_shift(self, db_session: Session):
        """Test creating shift with minimal required fields"""
        shift = Shift(
            name="Basic Shift", start_time=time(9, 0), duration_hours=8.0  # 9:00 AM
        )

        db_session.add(shift)
        db_session.commit()

        assert shift.id is not None
        assert shift.name == "Basic Shift"
        assert shift.start_time == time(9, 0)
        assert shift.duration_hours == 8.0
        assert shift.is_overnight is False
        assert shift.is_active is True
        assert shift.is_default is False
        assert shift.calculated_end_time == time(17, 0)  # 5:00 PM

    def test_create_complete_shift(self, db_session: Session):
        """Test creating shift with all fields populated"""
        creator = Employee(
            employee_id="SHF001",
            first_name="Shift",
            last_name="Creator",
            email="shift.creator@company.com",
            username="shift.creator",
            date_joined=datetime.now().date(),
        )
        db_session.add(creator)
        db_session.flush()

        shift = Shift(
            name="Premium Day Shift",
            code="PDS",
            description="Premium day shift with extended hours and flexible breaks",
            start_time=time(8, 30),  # 8:30 AM
            duration_hours=9.5,
            end_time=time(18, 0),  # 6:00 PM (explicitly set)
            is_overnight=False,
            is_active=True,
            is_default=True,
            break_duration_minutes=30,
            meal_break_duration_minutes=60,
            shift_type="PREMIUM",
            color_code="#2E8B57",  # Sea Green
            created_by_id=creator.id,
        )

        db_session.add(shift)
        db_session.commit()
        db_session.refresh(shift)

        # Verify all fields are set correctly
        assert shift.name == "Premium Day Shift"
        assert shift.code == "PDS"
        assert shift.start_time == time(8, 30)
        assert shift.duration_hours == 9.5
        assert shift.end_time == time(18, 0)
        assert shift.break_duration_minutes == 30
        assert shift.meal_break_duration_minutes == 60
        assert shift.shift_type == "PREMIUM"
        assert shift.color_code == "#2E8B57"
        assert shift.total_work_hours == 8.0  # 9.5 - 0.5 - 1.0
        assert shift.created_by.employee_id == "SHF001"

    def test_shift_unique_code_constraint(self, db_session: Session):
        """Test unique constraint on shift code"""
        # Create first shift
        shift1 = Shift(
            name="Morning Shift", code="MS", start_time=time(9, 0), duration_hours=8.0
        )
        db_session.add(shift1)
        db_session.commit()

        # Try to create shift with duplicate code
        with pytest.raises(IntegrityError):
            shift2 = Shift(
                name="Modified Shift",
                code="MS",  # Duplicate
                start_time=time(10, 0),
                duration_hours=8.0,
            )
            db_session.add(shift2)
            db_session.commit()

    def test_standard_shift_types(self, db_session: Session):
        """Test creation of standard shift types"""
        standard_shifts = [
            {
                "name": "Morning Shift",
                "code": "M",
                "start": time(9, 0),
                "duration": 8.0,
                "type": "REGULAR",
                "color": "#3498db",
            },
            {
                "name": "Afternoon Shift",
                "code": "A",
                "start": time(13, 0),
                "duration": 8.0,
                "type": "REGULAR",
                "color": "#f39c12",
            },
            {
                "name": "Evening Shift",
                "code": "E",
                "start": time(17, 0),
                "duration": 8.0,
                "type": "EVENING",
                "color": "#e74c3c",
            },
            {
                "name": "Night Shift",
                "code": "N",
                "start": time(22, 0),
                "duration": 8.0,
                "type": "NIGHT",
                "color": "#9b59b6",
                "overnight": True,
            },
        ]

        for shift_data in standard_shifts:
            shift = Shift(
                name=shift_data["name"],
                code=shift_data["code"],
                start_time=shift_data["start"],
                duration_hours=shift_data["duration"],
                shift_type=shift_data["type"],
                color_code=shift_data["color"],
                is_overnight=shift_data.get("overnight", False),
            )
            db_session.add(shift)

        db_session.commit()

        # Verify all standard shifts were created
        for shift_data in standard_shifts:
            shift = (
                db_session.query(Shift).filter(Shift.code == shift_data["code"]).first()
            )
            assert shift is not None
            assert shift.name == shift_data["name"]
            assert shift.shift_type == shift_data["type"]
            assert shift.is_overnight == shift_data.get("overnight", False)

    def test_overnight_shift_calculations(self, db_session: Session):
        """Test overnight shift time calculations"""
        # Night shift: 10 PM to 6 AM (8 hours)
        night_shift = Shift(
            name="Night Shift",
            code="NIGHT",
            start_time=time(22, 0),  # 10:00 PM
            duration_hours=8.0,
            is_overnight=True,
            shift_type="NIGHT",
        )

        db_session.add(night_shift)
        db_session.commit()

        # Calculated end time should be 6:00 AM next day
        expected_end = time(6, 0)
        assert night_shift.calculated_end_time == expected_end
        assert night_shift.is_overnight is True

        # Test another overnight shift: 11 PM to 7:30 AM (8.5 hours)
        late_night_shift = Shift(
            name="Late Night Shift",
            start_time=time(23, 0),  # 11:00 PM
            duration_hours=8.5,
            is_overnight=True,
        )

        db_session.add(late_night_shift)
        db_session.commit()

        # Should end at 7:30 AM
        expected_late_end = time(7, 30)
        assert late_night_shift.calculated_end_time == expected_late_end

    def test_flexible_shift_durations(self, db_session: Session):
        """Test various shift durations and fractional hours"""
        duration_tests = [
            (4.0, "Half Day"),
            (6.0, "Short Shift"),
            (8.0, "Standard Shift"),
            (9.5, "Extended Shift"),
            (10.0, "Long Shift"),
            (12.0, "Double Shift"),
            (0.5, "Minimum Shift"),  # 30 minutes
            (7.75, "Precise Shift"),  # 7 hours 45 minutes
        ]

        for duration, name in duration_tests:
            shift = Shift(name=name, start_time=time(9, 0), duration_hours=duration)
            db_session.add(shift)

        db_session.commit()

        # Verify all durations are stored correctly
        for duration, name in duration_tests:
            shift = db_session.query(Shift).filter(Shift.name == name).first()
            assert shift.duration_hours == duration

            # Calculate expected end time
            start_dt = datetime.combine(datetime.today(), time(9, 0))
            end_dt = start_dt + timedelta(hours=duration)
            expected_end = end_dt.time()
            assert shift.calculated_end_time == expected_end

    def test_break_time_calculations(self, db_session: Session):
        """Test break time calculations and work hour computations"""
        break_tests = [
            {
                "name": "No Breaks",
                "duration": 8.0,
                "break_min": 0,
                "meal_min": 0,
                "expected_work": 8.0,
            },
            {
                "name": "Standard Breaks",
                "duration": 8.0,
                "break_min": 30,  # 2x 15-minute breaks
                "meal_min": 60,  # 1-hour lunch
                "expected_work": 6.5,  # 8.0 - 0.5 - 1.0
            },
            {
                "name": "Extended Breaks",
                "duration": 10.0,
                "break_min": 45,  # 3x 15-minute breaks
                "meal_min": 90,  # 1.5-hour meal
                "expected_work": 7.75,  # 10.0 - 0.75 - 1.5
            },
            {
                "name": "Minimal Breaks",
                "duration": 6.0,
                "break_min": 15,
                "meal_min": 30,
                "expected_work": 5.25,  # 6.0 - 0.25 - 0.5
            },
        ]

        for test_data in break_tests:
            shift = Shift(
                name=test_data["name"],
                start_time=time(9, 0),
                duration_hours=test_data["duration"],
                break_duration_minutes=test_data["break_min"],
                meal_break_duration_minutes=test_data["meal_min"],
            )
            db_session.add(shift)

        db_session.commit()

        # Verify break calculations
        for test_data in break_tests:
            shift = (
                db_session.query(Shift).filter(Shift.name == test_data["name"]).first()
            )
            assert shift.total_work_hours == test_data["expected_work"]

    def test_shift_display_properties(self, db_session: Session):
        """Test computed display properties"""
        shift = Shift(
            name="Display Test Shift",
            code="DTS",
            start_time=time(9, 30),
            duration_hours=8.5,
            break_duration_minutes=45,
            meal_break_duration_minutes=60,
        )

        db_session.add(shift)
        db_session.commit()

        # Test display_name property
        expected_display = "Display Test Shift (09:30 - 18:00)"
        assert shift.display_name == expected_display

        # Test string representation
        expected_repr = (
            "<Shift(name='Display Test Shift', start_time='09:30:00', duration=8.5h)>"
        )
        assert repr(shift) == expected_repr

    def test_shift_color_codes(self, db_session: Session):
        """Test shift color coding for UI"""
        color_tests = [
            ("#3498db", "Blue"),  # Default blue
            ("#e74c3c", "Red"),  # Evening/critical
            ("#2ecc71", "Green"),  # Preferred
            ("#f39c12", "Orange"),  # Afternoon
            ("#9b59b6", "Purple"),  # Night
            ("#1abc9c", "Turquoise"),  # Weekend
            ("#34495e", "Dark Gray"),  # Special
            (None, "No Color"),  # Default handling
        ]

        for color, name in color_tests:
            shift = Shift(
                name=f"{name} Shift",
                start_time=time(9, 0),
                duration_hours=8.0,
                color_code=color,
            )
            db_session.add(shift)

        db_session.commit()

        # Verify color codes
        for color, name in color_tests:
            shift = (
                db_session.query(Shift).filter(Shift.name == f"{name} Shift").first()
            )
            expected_color = color if color else "#3498db"  # Default fallback
            assert shift.color_code == expected_color

    def test_shift_timezone_edge_cases(self, db_session: Session):
        """Test edge cases for timezone handling and DST"""
        edge_cases = [
            {
                "name": "Midnight Start",
                "start": time(0, 0),  # 12:00 AM
                "duration": 8.0,
                "expected_end": time(8, 0),
            },
            {
                "name": "Near Midnight End",
                "start": time(16, 0),  # 4:00 PM
                "duration": 8.0,
                "expected_end": time(0, 0),  # 12:00 AM next day
                "overnight": True,
            },
            {
                "name": "23 Hour Shift",
                "start": time(1, 0),  # 1:00 AM
                "duration": 23.0,
                "expected_end": time(0, 0),  # 12:00 AM next day
                "overnight": True,
            },
            {
                "name": "Precise Minutes",
                "start": time(9, 15),  # 9:15 AM
                "duration": 7.75,  # 7 hours 45 minutes
                "expected_end": time(17, 0),  # 5:00 PM
            },
        ]

        for case in edge_cases:
            shift = Shift(
                name=case["name"],
                start_time=case["start"],
                duration_hours=case["duration"],
                is_overnight=case.get("overnight", False),
            )
            db_session.add(shift)

        db_session.commit()

        # Verify edge case calculations
        for case in edge_cases:
            shift = db_session.query(Shift).filter(Shift.name == case["name"]).first()
            assert shift.calculated_end_time == case["expected_end"]

    def test_shift_default_management(self, db_session: Session):
        """Test default shift management"""
        # Create multiple shifts, only one should be default
        shifts = [
            Shift(name="Shift A", start_time=time(8, 0), duration_hours=8.0),
            Shift(
                name="Shift B",
                start_time=time(9, 0),
                duration_hours=8.0,
                is_default=True,
            ),
            Shift(name="Shift C", start_time=time(10, 0), duration_hours=8.0),
        ]

        db_session.add_all(shifts)
        db_session.commit()

        # Verify only one default shift
        default_shifts = db_session.query(Shift).filter(Shift.is_default == True).all()
        assert len(default_shifts) == 1
        assert default_shifts[0].name == "Shift B"

    def test_shift_status_management(self, db_session: Session):
        """Test shift activation/deactivation"""
        shift = Shift(
            name="Status Test Shift",
            start_time=time(9, 0),
            duration_hours=8.0,
            is_active=True,
        )

        db_session.add(shift)
        db_session.commit()

        assert shift.is_active is True

        # Deactivate shift
        shift.is_active = False
        db_session.commit()

        assert shift.is_active is False

    def test_shift_audit_fields(self, db_session: Session):
        """Test audit trail fields and timestamps"""
        creator = Employee(
            employee_id="SHFAUD",
            first_name="Shift",
            last_name="Auditor",
            email="shift.auditor@company.com",
            username="shift.auditor",
            date_joined=datetime.now().date(),
        )
        db_session.add(creator)
        db_session.flush()

        before_create = datetime.now(UTC)

        shift = Shift(
            name="Audit Test Shift",
            start_time=time(9, 0),
            duration_hours=8.0,
            created_by_id=creator.id,
        )
        db_session.add(shift)
        db_session.commit()

        after_create = datetime.now(UTC)

        # Verify creation timestamps
        assert before_create <= shift.created_at <= after_create
        assert before_create <= shift.updated_at <= after_create
        assert shift.created_by.employee_id == "SHFAUD"

        # Test update timestamp and updater
        updater = Employee(
            employee_id="SHFUPD",
            first_name="Shift",
            last_name="Updater",
            email="shift.updater@company.com",
            username="shift.updater",
            date_joined=datetime.now().date(),
        )
        db_session.add(updater)
        db_session.flush()

        original_updated_at = shift.updated_at
        shift.name = "Updated Shift Name"
        shift.updated_by_id = updater.id
        db_session.commit()

        assert shift.updated_at > original_updated_at
        assert shift.updated_by.employee_id == "SHFUPD"

    def test_complex_shift_scenarios(self, db_session: Session):
        """Test complex real-world shift scenarios"""
        complex_shifts = [
            {
                "name": "Hospital Emergency Shift",
                "start": time(19, 0),  # 7:00 PM
                "duration": 12.0,  # 12 hours
                "breaks": 60,  # 1 hour breaks
                "meal": 30,  # 30 min meal
                "overnight": True,
                "type": "EMERGENCY",
            },
            {
                "name": "Manufacturing 3-Shift",
                "start": time(6, 0),  # 6:00 AM
                "duration": 8.0,  # 8 hours
                "breaks": 30,  # 30 min breaks
                "meal": 30,  # 30 min meal
                "overnight": False,
                "type": "MANUFACTURING",
            },
            {
                "name": "IT Support Weekend",
                "start": time(8, 0),  # 8:00 AM
                "duration": 10.0,  # 10 hours
                "breaks": 45,  # 45 min breaks
                "meal": 60,  # 1 hour meal
                "overnight": False,
                "type": "WEEKEND",
            },
            {
                "name": "Security Night Patrol",
                "start": time(23, 30),  # 11:30 PM
                "duration": 8.5,  # 8.5 hours
                "breaks": 30,  # 30 min breaks
                "meal": 45,  # 45 min meal
                "overnight": True,
                "type": "SECURITY",
            },
        ]

        for shift_data in complex_shifts:
            shift = Shift(
                name=shift_data["name"],
                start_time=shift_data["start"],
                duration_hours=shift_data["duration"],
                break_duration_minutes=shift_data["breaks"],
                meal_break_duration_minutes=shift_data["meal"],
                is_overnight=shift_data["overnight"],
                shift_type=shift_data["type"],
            )
            db_session.add(shift)

        db_session.commit()

        # Verify complex scenarios work correctly
        for shift_data in complex_shifts:
            shift = (
                db_session.query(Shift).filter(Shift.name == shift_data["name"]).first()
            )

            # Verify basic properties
            assert shift.duration_hours == shift_data["duration"]
            assert shift.is_overnight == shift_data["overnight"]
            assert shift.shift_type == shift_data["type"]

            # Verify work hours calculation
            break_hours = shift_data["breaks"] / 60.0
            meal_hours = shift_data["meal"] / 60.0
            expected_work = shift_data["duration"] - break_hours - meal_hours
            assert shift.total_work_hours == expected_work

    def test_shift_bulk_operations(self, db_session: Session):
        """Test bulk shift operations for performance"""
        shifts = []

        # Create shifts for a 24/7 operation (multiple shifts per day)
        shift_patterns = [
            ("Day", time(6, 0), 8.0, "REGULAR"),
            ("Afternoon", time(14, 0), 8.0, "REGULAR"),
            ("Night", time(22, 0), 8.0, "NIGHT"),
        ]

        for week in range(4):  # 4 weeks of shifts
            for day in range(7):  # 7 days per week
                for pattern_name, start_time, duration, shift_type in shift_patterns:
                    shift = Shift(
                        name=f"W{week+1}D{day+1} {pattern_name}",
                        code=f"W{week+1}D{day+1}{pattern_name[0]}",
                        start_time=start_time,
                        duration_hours=duration,
                        shift_type=shift_type,
                        is_overnight=(shift_type == "NIGHT"),
                        break_duration_minutes=30,
                        meal_break_duration_minutes=60,
                    )
                    shifts.append(shift)

        db_session.add_all(shifts)
        db_session.commit()

        # Verify all shifts were created (4 weeks × 7 days × 3 shifts = 84 shifts)
        total_shifts = db_session.query(Shift).filter(Shift.name.like("W%D%")).count()
        assert total_shifts == 84

        # Test bulk update - change all night shifts to purple
        db_session.query(Shift).filter(Shift.shift_type == "NIGHT").update(
            {Shift.color_code: "#9b59b6"}
        )
        db_session.commit()

        # Verify bulk update
        purple_shifts = (
            db_session.query(Shift).filter(Shift.color_code == "#9b59b6").count()
        )
        assert purple_shifts == 28  # 4 weeks × 7 days × 1 night shift

    def test_shift_validation_edge_cases(self, db_session: Session):
        """Test validation and edge cases for production"""
        # Test zero duration (should be handled gracefully)
        zero_shift = Shift(
            name="Zero Duration Shift", start_time=time(9, 0), duration_hours=0.0
        )
        db_session.add(zero_shift)

        # Test maximum practical duration (24 hours)
        max_shift = Shift(
            name="24 Hour Shift",
            start_time=time(0, 0),
            duration_hours=24.0,
            is_overnight=True,
        )
        db_session.add(max_shift)

        # Test shift with breaks longer than duration (edge case)
        invalid_breaks_shift = Shift(
            name="Invalid Breaks Shift",
            start_time=time(9, 0),
            duration_hours=4.0,
            break_duration_minutes=180,  # 3 hours of breaks
            meal_break_duration_minutes=120,  # 2 hours of meal
        )
        db_session.add(invalid_breaks_shift)

        db_session.commit()

        # Verify edge cases are handled
        assert zero_shift.total_work_hours == 0.0
        assert max_shift.calculated_end_time == time(0, 0)  # Back to midnight

        # Invalid breaks should result in 0 work hours (not negative)
        assert invalid_breaks_shift.total_work_hours == 0.0
