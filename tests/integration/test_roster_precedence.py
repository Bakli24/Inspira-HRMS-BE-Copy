"""
Test cases for roster precedence logic without database schema changes.

This test suite covers:
1. Manual assignment precedence over roster uploads
2. Latest roster submission precedence among uploads
3. Schedule retrieval with correct precedence
4. Multiple overlapping roster scenarios
"""

import pytest
import pytest_asyncio
from datetime import date, datetime, timedelta
from uuid import UUID, uuid4
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.roster import RosterEntry, RosterSubmission, RosterStatus
from src.models.shift import Shift
from src.models.employee import Employee


class TestRosterPrecedence:
    """Test roster precedence logic"""

    @pytest_asyncio.fixture
    async def test_employee(self, db_session: AsyncSession) -> Employee:
        """Create test employee"""
        employee = Employee(
            id=uuid4(),
            employee_id="TEST001",
            first_name="Test",
            last_name="Employee",
            email="test@example.com",
            is_active=True,
        )
        db_session.add(employee)
        await db_session.commit()
        return employee

    @pytest_asyncio.fixture
    async def test_shifts(self, db_session: AsyncSession) -> dict:
        """Create test shifts"""
        general_shift = Shift(
            id=UUID("d758e35b-c9d6-4a67-ab46-15aa638c5bab"),
            name="General",
            code="General",
            start_time=datetime.strptime("09:00", "%H:%M").time(),
            duration_hours=9.0,
            is_active=True,
        )

        afternoon_shift = Shift(
            id=UUID("6a36f4e0-a413-42ab-9598-14d031863c87"),
            name="Afternoon",
            code="Afternoon",
            start_time=datetime.strptime("14:00", "%H:%M").time(),
            duration_hours=9.0,
            is_active=True,
        )

        invoicemart_shift = Shift(
            id=UUID("3207af6c-2277-4c43-a88c-7173544ce450"),
            name="Invoicemart 2nd shift",
            code="Invoicemart_SS",
            start_time=datetime.strptime("11:00", "%H:%M").time(),
            duration_hours=9.0,
            is_active=True,
        )

        db_session.add_all([general_shift, afternoon_shift, invoicemart_shift])
        await db_session.commit()

        return {
            "general": general_shift,
            "afternoon": afternoon_shift,
            "invoicemart": invoicemart_shift,
        }

    @pytest_asyncio.fixture
    async def test_manager(self, db_session: AsyncSession) -> Employee:
        """Create test manager"""
        manager = Employee(
            id=uuid4(),
            employee_id="MGR001",
            first_name="Test",
            last_name="Manager",
            email="manager@example.com",
            is_active=True,
            is_manager=True,
        )
        db_session.add(manager)
        await db_session.commit()
        return manager

    @pytest_asyncio.fixture
    async def db(self, db_session: AsyncSession) -> AsyncSession:
        """Alias for db_session to match test method signatures"""
        return db_session

    async def test_scenario_1_single_roster_upload(
        self, db: AsyncSession, test_employee: Employee, test_shifts: dict, test_manager: Employee
    ):
        """
        Scenario 1: Single roster upload
        - Upload roster with General shift for Oct 2
        - Should return General shift in schedule
        """
        test_date = date(2025, 10, 2)

        # Create roster submission
        submission = RosterSubmission(
            id=uuid4(),
            title="Test Roster",
            roster_start_date=test_date,
            roster_end_date=test_date,
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )
        db_session.add(submission)
        await db_session.flush()

        # Create roster entry
        entry = RosterEntry(
            roster_submission_id=submission.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["general"].id,
            roster_date=test_date,
            shift_code="General",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=False,
        )
        db_session.add(entry)
        await db_session.commit()

        # Test: Get active roster entry
        from src.services.roster_precedence import get_active_roster_entry
        active_entry = await get_active_roster_entry(db_session, test_employee.id, test_date)

        assert active_entry is not None
        assert active_entry.shift_id == test_shifts["general"].id
        assert active_entry.is_manual_override is False

    async def test_scenario_2_overlapping_roster_uploads(
        self, db: AsyncSession, test_employee: Employee, test_shifts: dict, test_manager: Employee
    ):
        """
        Scenario 2: Two overlapping roster uploads (current bug scenario)
        - Upload roster 1 with General shift (older)
        - Upload roster 2 with Invoicemart shift (newer)
        - Should return Invoicemart shift (latest submission wins)
        """
        test_date = date(2025, 10, 2)

        # Create first submission (older)
        submission1 = RosterSubmission(
            id=UUID("4a81da40-a58f-41a5-8051-95c00740af4e"),
            title="Test Roster Submission",
            roster_start_date=date(2025, 10, 1),
            roster_end_date=date(2025, 10, 31),
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 6, 0, 8),
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )
        db_session.add(submission1)

        # Create second submission (newer)
        submission2 = RosterSubmission(
            id=UUID("f267fa18-e077-4d37-80cc-1322d6ea1a2b"),
            title="Full Roster Test",
            roster_start_date=date(2025, 10, 1),
            roster_end_date=date(2025, 10, 31),
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 6, 0, 30),
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )
        db_session.add(submission2)
        await db_session.flush()

        # Create first roster entry (older)
        entry1 = RosterEntry(
            id=UUID("e727a979-6e6a-49cf-b7ce-40205b2d420e"),
            roster_submission_id=submission1.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["general"].id,
            roster_date=test_date,
            shift_code="General",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=True,  # This is wrong - should be False for uploads
            created_at=datetime(2025, 10, 1, 6, 0, 8),
        )
        db_session.add(entry1)

        # Create second roster entry (newer)
        entry2 = RosterEntry(
            id=UUID("a19ad2a8-c4a0-493d-bb94-d7a104469fa9"),
            roster_submission_id=submission2.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["invoicemart"].id,
            roster_date=test_date,
            shift_code="Invoicemart_SS",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=True,  # This is wrong - should be False for uploads
            created_at=datetime(2025, 10, 1, 6, 0, 30),
        )
        db_session.add(entry2)
        await db_session.commit()

        # Test: Get active roster entry (should return newer one)
        from src.services.roster_precedence import get_active_roster_entry
        active_entry = await get_active_roster_entry(db_session, test_employee.id, test_date)

        assert active_entry is not None
        assert active_entry.shift_id == test_shifts["invoicemart"].id
        assert str(active_entry.id) == "a19ad2a8-c4a0-493d-bb94-d7a104469fa9"

    async def test_scenario_3_manual_override_after_roster(
        self, db: AsyncSession, test_employee: Employee, test_shifts: dict, test_manager: Employee
    ):
        """
        Scenario 3: Manual assignment after roster upload
        - Upload roster with General shift
        - Manual assignment with Afternoon shift
        - Should return Afternoon shift (manual wins)
        """
        test_date = date(2025, 10, 3)

        # Create roster submission
        submission = RosterSubmission(
            id=uuid4(),
            title="Base Roster",
            roster_start_date=test_date,
            roster_end_date=test_date,
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 8, 0, 0),
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )
        db_session.add(submission)

        # Create manual submission
        manual_submission = RosterSubmission(
            id=uuid4(),
            title="Manual Shift Assignment - October 2025",
            roster_start_date=date(2025, 10, 1),
            roster_end_date=date(2025, 10, 31),
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 10, 0, 0),
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )
        db_session.add(manual_submission)
        await db_session.flush()

        # Create roster entry from upload
        roster_entry = RosterEntry(
            roster_submission_id=submission.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["general"].id,
            roster_date=test_date,
            shift_code="General",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=False,  # From roster upload
            created_at=datetime(2025, 10, 1, 8, 0, 0),
        )
        db_session.add(roster_entry)

        # Create manual assignment entry
        manual_entry = RosterEntry(
            roster_submission_id=manual_submission.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["afternoon"].id,
            roster_date=test_date,
            shift_code="Afternoon",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=True,  # Manual assignment
            created_at=datetime(2025, 10, 1, 10, 0, 0),
        )
        db_session.add(manual_entry)
        await db_session.commit()

        # Test: Get active roster entry (should return manual assignment)
        from src.services.roster_precedence import get_active_roster_entry
        active_entry = await get_active_roster_entry(db_session, test_employee.id, test_date)

        assert active_entry is not None
        assert active_entry.shift_id == test_shifts["afternoon"].id
        assert active_entry.is_manual_override is True

    async def test_scenario_4_roster_upload_after_manual(
        self, db_session: AsyncSession, test_employee: Employee, test_shifts: dict, test_manager: Employee
    ):
        """
        Scenario 4: Roster upload after manual assignment
        - Manual assignment with Afternoon shift (created at 9:00)
        - Upload roster with General shift (created at 11:00)
        - Should return General shift (latest change wins)
        """
        test_date = date(2025, 10, 4)

        # Create manual submission (earlier)
        manual_submission = RosterSubmission(
            id=uuid4(),
            title="Manual Shift Assignment - October 2025",
            roster_start_date=date(2025, 10, 1),
            roster_end_date=date(2025, 10, 31),
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 9, 0, 0),
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )
        db_session.add(manual_submission)

        # Create roster submission (later)
        roster_submission = RosterSubmission(
            id=uuid4(),
            title="Bulk Roster Upload",
            roster_start_date=test_date,
            roster_end_date=test_date,
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 11, 0, 0),
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )
        db_session.add(roster_submission)
        await db_session.flush()

        # Create manual assignment entry (earlier)
        manual_entry = RosterEntry(
            roster_submission_id=manual_submission.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["afternoon"].id,
            roster_date=test_date,
            shift_code="Afternoon",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=True,  # Manual assignment
            created_at=datetime(2025, 10, 1, 9, 0, 0),
        )
        db_session.add(manual_entry)

        # Create roster entry from upload (later - should be ignored)
        roster_entry = RosterEntry(
            roster_submission_id=roster_submission.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["general"].id,
            roster_date=test_date,
            shift_code="General",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=False,  # From roster upload
            created_at=datetime(2025, 10, 1, 11, 0, 0),
        )
        db_session.add(roster_entry)
        await db_session.commit()

        # Test: Get active roster entry (should return roster upload - latest change wins)
        from src.services.roster_precedence import get_active_roster_entry
        active_entry = await get_active_roster_entry(db_session, test_employee.id, test_date)

        assert active_entry is not None
        assert active_entry.shift_id == test_shifts["general"].id
        assert active_entry.is_manual_override is False  # Latest roster upload entry

    async def test_scenario_5_multiple_manual_assignments(
        self, db_session: AsyncSession, test_employee: Employee, test_shifts: dict, test_manager: Employee
    ):
        """
        Scenario 5: Multiple manual assignments
        - Manual assignment 1 with General shift
        - Manual assignment 2 with Afternoon shift (later)
        - Should return Afternoon shift (latest manual wins)
        """
        test_date = date(2025, 10, 5)

        # Create manual submission
        manual_submission = RosterSubmission(
            id=uuid4(),
            title="Manual Shift Assignment - October 2025",
            roster_start_date=date(2025, 10, 1),
            roster_end_date=date(2025, 10, 31),
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            total_rows=2,
            total_employees=1,
            successful_entries=2,
            failed_entries=0,
        )
        db_session.add(manual_submission)
        await db_session.flush()

        # Create first manual assignment
        manual_entry1 = RosterEntry(
            roster_submission_id=manual_submission.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["general"].id,
            roster_date=test_date,
            shift_code="General",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=True,
            created_at=datetime(2025, 10, 1, 12, 0, 0),
        )
        db_session.add(manual_entry1)

        # Create second manual assignment (later)
        manual_entry2 = RosterEntry(
            roster_submission_id=manual_submission.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["afternoon"].id,
            roster_date=test_date,
            shift_code="Afternoon",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=True,
            created_at=datetime(2025, 10, 1, 14, 0, 0),
        )
        db_session.add(manual_entry2)
        await db_session.commit()

        # Test: Get active roster entry (should return latest manual)
        from src.services.roster_precedence import get_active_roster_entry
        active_entry = await get_active_roster_entry(db_session, test_employee.id, test_date)

        assert active_entry is not None
        assert active_entry.shift_id == test_shifts["afternoon"].id
        assert active_entry.created_at == datetime(2025, 10, 1, 14, 0, 0)

    async def test_get_roster_history(
        self, db_session: AsyncSession, test_employee: Employee, test_shifts: dict, test_manager: Employee
    ):
        """
        Test roster history functionality
        - Should return all entries for a date
        - Should identify active entry correctly
        """
        test_date = date(2025, 10, 6)

        # Create submissions
        roster_submission = RosterSubmission(
            id=uuid4(),
            title="Roster Upload",
            roster_start_date=test_date,
            roster_end_date=test_date,
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 8, 0, 0),
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )

        manual_submission = RosterSubmission(
            id=uuid4(),
            title="Manual Assignment",
            roster_start_date=test_date,
            roster_end_date=test_date,
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 10, 0, 0),
            total_rows=1,
            total_employees=1,
            successful_entries=1,
            failed_entries=0,
        )

        db_session.add_all([roster_submission, manual_submission])
        await db_session.flush()

        # Create entries
        entries = [
            RosterEntry(
                roster_submission_id=roster_submission.id,
                employee_id=test_employee.id,
                shift_id=test_shifts["general"].id,
                roster_date=test_date,
                shift_code="General",
                effective_from=test_date,
                is_processed=True,
                is_manual_override=False,
                created_at=datetime(2025, 10, 1, 8, 0, 0),
            ),
            RosterEntry(
                roster_submission_id=manual_submission.id,
                employee_id=test_employee.id,
                shift_id=test_shifts["afternoon"].id,
                roster_date=test_date,
                shift_code="Afternoon",
                effective_from=test_date,
                is_processed=True,
                is_manual_override=True,
                created_at=datetime(2025, 10, 1, 10, 0, 0),
            ),
        ]

        db_session.add_all(entries)
        await db_session.commit()

        # Test: Get roster history
        from src.services.roster_service import get_roster_history
        history = await get_roster_history(db_session, test_employee.id, test_date)

        assert history["total_changes"] == 2
        assert history["active_assignment"]["shift_id"] == str(test_shifts["afternoon"].id)
        assert len(history["all_assignments"]) == 2

    async def test_schedule_api_integration(
        self, db_session: AsyncSession, test_employee: Employee, test_shifts: dict, test_manager: Employee
    ):
        """
        Test integration with schedule API
        - Create overlapping entries like in real scenario
        - Call schedule API and verify it returns correct shift
        """
        test_date = date(2025, 10, 2)

        # Recreate the exact scenario from your bug report
        submission1 = RosterSubmission(
            id=UUID("4a81da40-a58f-41a5-8051-95c00740af4e"),
            title="Test Roster Submission",
            roster_start_date=date(2025, 10, 1),
            roster_end_date=date(2025, 10, 31),
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 6, 0, 8),
            total_rows=5,
            total_employees=1,
            successful_entries=5,
            failed_entries=0,
        )

        submission2 = RosterSubmission(
            id=UUID("f267fa18-e077-4d37-80cc-1322d6ea1a2b"),
            title="Full Roster Test",
            roster_start_date=date(2025, 10, 1),
            roster_end_date=date(2025, 10, 31),
            status=RosterStatus.COMPLETED,
            submitted_by_id=test_manager.id,
            submitted_at=datetime(2025, 10, 1, 6, 0, 30),
            total_rows=62,
            total_employees=2,
            successful_entries=62,
            failed_entries=0,
        )

        db_session.add_all([submission1, submission2])
        await db_session.flush()

        # Create entries
        entry1 = RosterEntry(
            id=UUID("e727a979-6e6a-49cf-b7ce-40205b2d420e"),
            roster_submission_id=submission1.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["general"].id,
            roster_date=test_date,
            shift_code="General",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=True,  # Current data shows this - but should be False
            created_at=datetime(2025, 10, 1, 6, 0, 8),
        )

        entry2 = RosterEntry(
            id=UUID("a19ad2a8-c4a0-493d-bb94-d7a104469fa9"),
            roster_submission_id=submission2.id,
            employee_id=test_employee.id,
            shift_id=test_shifts["invoicemart"].id,
            roster_date=test_date,
            shift_code="Invoicemart_SS",
            effective_from=test_date,
            is_processed=True,
            is_manual_override=True,  # Current data shows this - but should be False
            created_at=datetime(2025, 10, 1, 6, 0, 30),
        )

        db_session.add_all([entry1, entry2])
        await db_session.commit()

        # Test: Direct call to schedule API logic
        from src.services.roster_service import get_employee_schedule_data
        schedule_data = await get_employee_schedule_data(db_session, test_employee.id, 10, 2025)

        # Find Oct 2 in schedule
        oct_2_schedule = None
        for day in schedule_data:
            if day["date"] == test_date:
                oct_2_schedule = day
                break

        assert oct_2_schedule is not None
        # Should return the latest entry (Invoicemart)
        assert oct_2_schedule["shift_id"] == str(test_shifts["invoicemart"].id)
        assert oct_2_schedule["shift_code"] == "Invoicemart_SS"