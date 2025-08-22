"""
Simple validation tests to verify test setup works
"""

from datetime import date, time
from decimal import Decimal


def test_basic_math():
    """Test basic math operations"""
    assert 2 + 2 == 4
    assert 10 / 2 == 5


def test_date_operations():
    """Test date operations"""
    today = date.today()
    assert isinstance(today, date)
    assert today.year >= 2024


def test_time_operations():
    """Test time operations"""
    morning = time(9, 0)
    evening = time(17, 0)
    assert morning < evening


def test_decimal_precision():
    """Test decimal precision"""
    price = Decimal("19.99")
    tax = Decimal("0.08")
    total = price * (1 + tax)
    assert total == Decimal("21.5892")


def test_string_operations():
    """Test string operations"""
    name = "Test Employee"
    assert name.split() == ["Test", "Employee"]
    assert name.lower() == "test employee"


class TestBasicValidation:
    """Basic validation test class"""

    def test_class_method(self):
        """Test class method works"""
        assert True

    def test_setup_teardown(self):
        """Test setup and teardown work"""
        data = {"test": "value"}
        assert data["test"] == "value"
