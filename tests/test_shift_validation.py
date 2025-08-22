"""
Test shift validation service with different shift types and grace periods
"""

import pytest
from datetime import datetime, time, date, timedelta

from src.models.shift import Shift
from src.services.shift_validation_service import ShiftValidationService, ShiftValidationResult


class TestShiftValidationService:
    """Test suite for shift validation service"""
    
    def setup_method(self):
        """Setup test data"""
        self.test_date = date(2024, 1, 15)  # Monday
        
        # Create different shift types
        self.morning_shift = Shift(
            name="Morning",
            code="Morning",
            start_time=time(6, 0),  # 6:00 AM
            duration_hours=9.0,
            is_overnight=False
        )
        
        self.general_shift = Shift(
            name="General",
            code="General", 
            start_time=time(9, 0),  # 9:00 AM
            duration_hours=9.0,
            is_overnight=False
        )
        
        self.afternoon_shift = Shift(
            name="Afternoon",
            code="Afternoon",
            start_time=time(14, 0),  # 2:00 PM
            duration_hours=9.0,
            is_overnight=False
        )
        
        self.evening_shift = Shift(
            name="Evening",
            code="Evening",
            start_time=time(18, 0),  # 6:00 PM
            duration_hours=9.0,
            is_overnight=True
        )
        
        self.night_shift = Shift(
            name="Night",
            code="Night",
            start_time=time(21, 0),  # 9:00 PM
            duration_hours=9.0,
            is_overnight=True
        )
        
        self.week_off_shift = Shift(
            name="WO Shift",
            code="WO",
            start_time=time(9, 0),  # 9:00 AM (doesn't matter)
            duration_hours=8.0,
            is_overnight=False
        )
    
    def test_general_shift_allows_anytime_punch_in(self):
        """Test that General shift allows punch in at any time"""
        # Test various times - all should be allowed for General shift
        test_times = [
            datetime.combine(self.test_date, time(0, 0)),   # Midnight
            datetime.combine(self.test_date, time(6, 0)),   # Early morning
            datetime.combine(self.test_date, time(12, 0)),  # Noon
            datetime.combine(self.test_date, time(18, 0)),  # Evening
            datetime.combine(self.test_date, time(23, 59)), # Late night
        ]
        
        for test_time in test_times:
            result, message, start, end = ShiftValidationService.validate_punch_in(
                self.general_shift, test_time, self.test_date
            )
            assert result == ShiftValidationResult.GENERAL_SHIFT_ALLOWED
            assert "General shift allows punch in at any time" in message
    
    def test_morning_shift_grace_period_punch_in(self):
        """Test Morning shift punch in with 30-minute grace periods"""
        # Morning shift: 6:00 AM, grace period allows from 5:30 AM to 8:00 AM
        
        # Valid punch in times
        valid_times = [
            datetime.combine(self.test_date, time(5, 30)),  # Exactly at grace start
            datetime.combine(self.test_date, time(5, 45)),  # Within grace before shift
            datetime.combine(self.test_date, time(6, 0)),   # Exact shift start
            datetime.combine(self.test_date, time(6, 30)),  # After shift start
            datetime.combine(self.test_date, time(7, 59)),  # Just before grace end
        ]
        
        for test_time in valid_times:
            result, message, start, end = ShiftValidationService.validate_punch_in(
                self.morning_shift, test_time, self.test_date
            )
            assert result == ShiftValidationResult.VALID, f"Failed for time {test_time.time()}: {message}"
        
        # Invalid punch in times
        invalid_early = datetime.combine(self.test_date, time(5, 29))  # Too early
        result, message, start, end = ShiftValidationService.validate_punch_in(
            self.morning_shift, invalid_early, self.test_date
        )
        assert result == ShiftValidationResult.TOO_EARLY
        assert "Cannot punch in before 05:30" in message
        
        invalid_late = datetime.combine(self.test_date, time(8, 1))  # Too late
        result, message, start, end = ShiftValidationService.validate_punch_in(
            self.morning_shift, invalid_late, self.test_date
        )
        assert result == ShiftValidationResult.TOO_LATE
        assert "2-hour late arrival window exceeded" in message
    
    def test_night_shift_overnight_validation(self):
        """Test Night shift (overnight) punch in validation"""
        # Night shift: 9:00 PM, grace period allows from 8:30 PM to 11:00 PM
        
        # Valid punch in times for night shift
        valid_times = [
            datetime.combine(self.test_date, time(20, 30)),  # 8:30 PM - grace start
            datetime.combine(self.test_date, time(21, 0)),   # 9:00 PM - exact start
            datetime.combine(self.test_date, time(22, 30)),  # 10:30 PM - within late window
            datetime.combine(self.test_date, time(23, 0)),   # 11:00 PM - grace end
        ]
        
        for test_time in valid_times:
            result, message, start, end = ShiftValidationService.validate_punch_in(
                self.night_shift, test_time, self.test_date
            )
            assert result == ShiftValidationResult.VALID, f"Failed for time {test_time.time()}: {message}"
        
        # Invalid punch in time - too early
        invalid_time = datetime.combine(self.test_date, time(20, 29))  # 8:29 PM
        result, message, start, end = ShiftValidationService.validate_punch_in(
            self.night_shift, invalid_time, self.test_date
        )
        assert result == ShiftValidationResult.TOO_EARLY
    
    def test_afternoon_shift_validation(self):
        """Test Afternoon shift punch in validation"""
        # Afternoon shift: 2:00 PM, grace period allows from 1:30 PM to 4:00 PM
        
        # Valid punch in times
        valid_times = [
            datetime.combine(self.test_date, time(13, 30)),  # 1:30 PM - grace start
            datetime.combine(self.test_date, time(14, 0)),   # 2:00 PM - exact start
            datetime.combine(self.test_date, time(15, 30)),  # 3:30 PM - within window
        ]
        
        for test_time in valid_times:
            result, message, start, end = ShiftValidationService.validate_punch_in(
                self.afternoon_shift, test_time, self.test_date
            )
            assert result == ShiftValidationResult.VALID, f"Failed for time {test_time.time()}: {message}"
    
    def test_punch_out_validation(self):
        """Test punch out validation for different shifts"""
        
        # Test General shift punch out (should always be allowed)
        test_time = datetime.combine(self.test_date, time(15, 0))
        result, message, start, end = ShiftValidationService.validate_punch_out(
            self.general_shift, test_time, self.test_date
        )
        assert result == ShiftValidationResult.GENERAL_SHIFT_ALLOWED
        
        # Test Morning shift punch out
        # Morning shift ends at 3:00 PM (6 AM + 9 hours), grace allows 2:30 PM to 3:30 PM
        valid_punch_out = datetime.combine(self.test_date, time(15, 15))  # 3:15 PM
        result, message, start, end = ShiftValidationService.validate_punch_out(
            self.morning_shift, valid_punch_out, self.test_date
        )
        assert result == ShiftValidationResult.VALID
    
    def test_get_shift_info_with_grace_periods(self):
        """Test getting shift information with grace period details"""
        
        # Test General shift info
        general_info = ShiftValidationService.get_shift_info_with_grace_periods(self.general_shift)
        assert general_info["has_time_restrictions"] == False
        assert general_info["grace_period_applied"] == False
        assert "General shift allows punching at any time" in general_info["message"]
        
        # Test Morning shift info
        morning_info = ShiftValidationService.get_shift_info_with_grace_periods(self.morning_shift)
        assert morning_info["has_time_restrictions"] == True
        assert morning_info["grace_period_applied"] == True
        assert morning_info["grace_period_minutes"] == 30
        assert "punch_in_window" in morning_info
        assert "punch_out_window" in morning_info
        
        # Verify punch in window for morning shift
        assert morning_info["punch_in_window"]["earliest"] == "05:30"  # 6:00 - 30 min
        assert morning_info["punch_in_window"]["latest"] == "08:00"    # 6:00 + 2 hours
        
        # Test overnight shift info
        night_info = ShiftValidationService.get_shift_info_with_grace_periods(self.night_shift)
        assert night_info["is_overnight"] == True
    
    def test_week_off_and_non_working_days(self):
        """Test week off and other non-working day validations"""
        
        # Test WO (Week Off) shift
        test_time = datetime.combine(self.test_date, time(10, 0))
        result, message, start, end = ShiftValidationService.validate_punch_in(
            self.week_off_shift, test_time, self.test_date
        )
        assert result == ShiftValidationResult.NON_WORKING_DAY_ALLOWED
        assert "WO" in message
        assert "4-8 hours = 0.5 credit" in message
        assert "8+ hours = 1.0 credit" in message
        
        # Test WO shift info
        wo_info = ShiftValidationService.get_shift_info_with_grace_periods(self.week_off_shift)
        assert wo_info["has_time_restrictions"] == False
        assert wo_info["is_non_working_day"] == True
        assert "non-working day" in wo_info["message"]
        assert "4-8 hours = 0.5 credit" in wo_info["message"]
        assert "8+ hours = 1.0 credit" in wo_info["message"]
        assert "comp_off_info" in wo_info
        assert len(wo_info["comp_off_info"]["rules"]) == 2
        assert wo_info["comp_off_info"]["rules"][0]["hours"] == "4-8 hours"
        assert wo_info["comp_off_info"]["rules"][0]["credit"] == "0.5 comp-off credit"
        assert wo_info["comp_off_info"]["rules"][1]["hours"] == "8+ hours"
        assert wo_info["comp_off_info"]["rules"][1]["credit"] == "1.0 comp-off credit"
    
    def test_edge_cases(self):
        """Test edge cases and boundary conditions"""
        
        # Test with None shift
        result, message, start, end = ShiftValidationService.validate_punch_in(
            None, datetime.now(), self.test_date
        )
        assert result == ShiftValidationResult.VALID
        assert message == "No shift constraints"
        
        # Test shift without start time
        empty_shift = Shift(name="Empty", code="E")
        result, message, start, end = ShiftValidationService.validate_punch_in(
            empty_shift, datetime.now(), self.test_date
        )
        assert result == ShiftValidationResult.VALID


if __name__ == "__main__":
    pytest.main([__file__])