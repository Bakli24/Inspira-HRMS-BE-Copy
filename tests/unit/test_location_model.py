"""
Comprehensive test cases for Location model.
Tests all fields, validations, relationships, geographic coordinates, and edge cases.
"""

import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.core.enums import LocationTypeEnum
from src.models.employee import Employee
from src.models.location import Location


class TestLocationModel:
    """Test Location model creation, validation, and geographic operations"""

    def test_create_minimal_location(self, db_session: Session):
        """Test creating location with minimal required fields"""
        country_id = uuid.uuid4()

        location = Location(
            name="Test Office",
            location_code="TST001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Test Street",
            city="Test City",
            state="Test State",
            postal_code="12345",
            country_id=country_id,
        )

        db_session.add(location)
        db_session.commit()

        assert location.id is not None
        assert location.name == "Test Office"
        assert location.location_code == "TST001"
        assert location.location_type == LocationTypeEnum.OFFICE
        assert location.is_active is True
        assert location.capacity is None

    def test_create_complete_location(self, db_session: Session):
        """Test creating location with all fields populated"""
        country_id = uuid.uuid4()
        employee_id = uuid.uuid4()

        location = Location(
            name="Global Headquarters",
            location_code="HQ001",
            location_type=LocationTypeEnum.HEADQUARTERS,
            address_line1="1000 Corporate Blvd",
            address_line2="Suite 500",
            city="New York",
            state="New York",
            postal_code="10001",
            country_id=country_id,
            latitude=Decimal("40.7128"),
            longitude=Decimal("-74.0060"),
            phone="+1-212-555-0100",
            email="hq@company.com",
            timezone="America/New_York",
            is_active=True,
            capacity=500,
            created_by=employee_id,
        )

        db_session.add(location)
        db_session.commit()
        db_session.refresh(location)

        # Verify all fields are set correctly
        assert location.name == "Global Headquarters"
        assert location.location_code == "HQ001"
        assert location.location_type == LocationTypeEnum.HEADQUARTERS
        assert location.address_line2 == "Suite 500"
        assert float(location.latitude) == 40.7128
        assert float(location.longitude) == -74.0060
        assert location.phone == "+1-212-555-0100"
        assert location.email == "hq@company.com"
        assert location.timezone == "America/New_York"
        assert location.capacity == 500

    def test_location_unique_constraints(self, db_session: Session):
        """Test unique constraint on location_code"""
        country_id = uuid.uuid4()

        # Create first location
        location1 = Location(
            name="Office A",
            location_code="OFF001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 First Street",
            city="City A",
            state="State A",
            postal_code="11111",
            country_id=country_id,
        )
        db_session.add(location1)
        db_session.commit()

        # Try to create location with duplicate location_code
        with pytest.raises(IntegrityError):
            location2 = Location(
                name="Office B",
                location_code="OFF001",  # Duplicate
                location_type=LocationTypeEnum.OFFICE,
                address_line1="456 Second Street",
                city="City B",
                state="State B",
                postal_code="22222",
                country_id=country_id,
            )
            db_session.add(location2)
            db_session.commit()

    def test_location_types(self, db_session: Session):
        """Test all location types"""
        country_id = uuid.uuid4()

        location_types = [
            (LocationTypeEnum.HEADQUARTERS, "HQ"),
            (LocationTypeEnum.OFFICE, "OFF"),
            (LocationTypeEnum.BRANCH, "BR"),
            (LocationTypeEnum.WAREHOUSE, "WH"),
            (LocationTypeEnum.FACTORY, "FAC"),
            (LocationTypeEnum.RETAIL, "RET"),
            (LocationTypeEnum.REMOTE, "REM"),
            (LocationTypeEnum.COWORKING, "COW"),
            (LocationTypeEnum.CLIENT_SITE, "CLI"),
        ]

        for location_type, code_prefix in location_types:
            location = Location(
                name=f"{location_type.value.title()} Location",
                location_code=f"{code_prefix}001",
                location_type=location_type,
                address_line1="123 Generic Street",
                city="Generic City",
                state="Generic State",
                postal_code="00000",
                country_id=country_id,
            )
            db_session.add(location)

        db_session.commit()

        # Verify all location types were created
        for location_type, _ in location_types:
            location = (
                db_session.query(Location)
                .filter(Location.location_type == location_type)
                .first()
            )
            assert location is not None
            assert location.location_type == location_type

    def test_geographic_coordinates(self, db_session: Session):
        """Test geographic coordinate storage and precision"""
        country_id = uuid.uuid4()

        # Test various coordinate formats and edge cases
        test_coordinates = [
            # (lat, lng, description)
            (Decimal("0.0"), Decimal("0.0"), "Equator/Prime Meridian"),
            (Decimal("90.0"), Decimal("180.0"), "North Pole/Date Line"),
            (Decimal("-90.0"), Decimal("-180.0"), "South Pole/Date Line"),
            (Decimal("40.12345678"), Decimal("-74.12345678"), "High Precision NYC"),
            (Decimal("1.3521"), Decimal("103.8198"), "Singapore"),
            (Decimal("55.7558"), Decimal("37.6173"), "Moscow"),
            (Decimal("-33.8688"), Decimal("151.2093"), "Sydney"),
        ]

        locations = []
        for i, (lat, lng, desc) in enumerate(test_coordinates):
            location = Location(
                name=f"Location {desc}",
                location_code=f"GEO{i:03d}",
                location_type=LocationTypeEnum.OFFICE,
                address_line1="123 Test Street",
                city="Test City",
                state="Test State",
                postal_code="12345",
                country_id=country_id,
                latitude=lat,
                longitude=lng,
            )
            locations.append(location)

        db_session.add_all(locations)
        db_session.commit()

        # Verify coordinate precision is maintained
        for i, (expected_lat, expected_lng, _) in enumerate(test_coordinates):
            location = (
                db_session.query(Location)
                .filter(Location.location_code == f"GEO{i:03d}")
                .first()
            )
            assert location.latitude == expected_lat
            assert location.longitude == expected_lng

    def test_location_with_employees(self, db_session: Session):
        """Test location relationships with employees"""
        country_id = uuid.uuid4()

        # Create location
        location = Location(
            name="Employee Office",
            location_code="EMP001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="456 Employee Street",
            city="Employee City",
            state="Employee State",
            postal_code="54321",
            country_id=country_id,
        )
        db_session.add(location)
        db_session.flush()

        # Create employees assigned to this location
        employees = []
        for i in range(5):
            employee = Employee(
                employee_id=f"LOCEMP{i:03d}",
                first_name=f"Employee{i}",
                last_name="LocationTest",
                email=f"emp{i}@company.com",
                username=f"emp{i}.location",
                date_joined=datetime.now().date(),
                base_location_id=location.id,
            )
            employees.append(employee)

        db_session.add_all(employees)
        db_session.commit()
        db_session.refresh(location)

        # Verify employees are associated with location
        assert len(location.employees) == 5
        for i, employee in enumerate(location.employees):
            assert employee.employee_id == f"LOCEMP{i:03d}"
            assert employee.base_location_id == location.id

    def test_location_capacity_validation(self, db_session: Session):
        """Test location capacity constraints"""
        country_id = uuid.uuid4()

        # Test various capacity values
        capacity_tests = [
            (0, "Empty location"),
            (1, "Single person office"),
            (50, "Small office"),
            (500, "Large office"),
            (5000, "Mega campus"),
            (None, "Unlimited capacity"),
        ]

        for i, (capacity, desc) in enumerate(capacity_tests):
            location = Location(
                name=f"Capacity Test {desc}",
                location_code=f"CAP{i:03d}",
                location_type=LocationTypeEnum.OFFICE,
                address_line1="123 Capacity Street",
                city="Capacity City",
                state="Capacity State",
                postal_code="12345",
                country_id=country_id,
                capacity=capacity,
            )
            db_session.add(location)

        db_session.commit()

        # Verify capacities are stored correctly
        for i, (expected_capacity, _) in enumerate(capacity_tests):
            location = (
                db_session.query(Location)
                .filter(Location.location_code == f"CAP{i:03d}")
                .first()
            )
            assert location.capacity == expected_capacity

    def test_location_timezone_handling(self, db_session: Session):
        """Test timezone storage for different global locations"""
        country_id = uuid.uuid4()

        timezone_tests = [
            ("America/New_York", "Eastern US"),
            ("America/Los_Angeles", "Pacific US"),
            ("Europe/London", "UK"),
            ("Europe/Paris", "Central Europe"),
            ("Asia/Tokyo", "Japan"),
            ("Asia/Kolkata", "India"),
            ("Australia/Sydney", "Australia"),
            ("UTC", "Coordinated Universal Time"),
            (None, "No timezone specified"),
        ]

        for i, (tz, desc) in enumerate(timezone_tests):
            location = Location(
                name=f"Timezone {desc}",
                location_code=f"TZ{i:03d}",
                location_type=LocationTypeEnum.OFFICE,
                address_line1="123 Timezone Street",
                city="Timezone City",
                state="Timezone State",
                postal_code="12345",
                country_id=country_id,
                timezone=tz,
            )
            db_session.add(location)

        db_session.commit()

        # Verify timezones are stored correctly
        for i, (expected_tz, _) in enumerate(timezone_tests):
            location = (
                db_session.query(Location)
                .filter(Location.location_code == f"TZ{i:03d}")
                .first()
            )
            assert location.timezone == expected_tz

    def test_location_contact_information(self, db_session: Session):
        """Test location contact information fields"""
        country_id = uuid.uuid4()

        # Test various contact formats
        contact_tests = [
            ("+1-555-123-4567", "office@company.com", "US Format"),
            ("+44-20-7946-0958", "london@company.com", "UK Format"),
            ("+91-11-2345-6789", "delhi@company.com", "India Format"),
            ("555.123.4567", None, "Dots, no email"),
            (None, "nophone@company.com", "No phone"),
            (None, None, "No contact info"),
        ]

        for i, (phone, email, desc) in enumerate(contact_tests):
            location = Location(
                name=f"Contact {desc}",
                location_code=f"CON{i:03d}",
                location_type=LocationTypeEnum.OFFICE,
                address_line1="123 Contact Street",
                city="Contact City",
                state="Contact State",
                postal_code="12345",
                country_id=country_id,
                phone=phone,
                email=email,
            )
            db_session.add(location)

        db_session.commit()

        # Verify contact information is stored correctly
        for i, (expected_phone, expected_email, _) in enumerate(contact_tests):
            location = (
                db_session.query(Location)
                .filter(Location.location_code == f"CON{i:03d}")
                .first()
            )
            assert location.phone == expected_phone
            assert location.email == expected_email

    def test_location_address_formatting(self, db_session: Session):
        """Test various address formats and international addresses"""
        country_id = uuid.uuid4()

        address_tests = [
            {
                "name": "US Address",
                "code": "USA001",
                "line1": "123 Main Street",
                "line2": "Suite 456",
                "city": "New York",
                "state": "NY",
                "postal": "10001",
            },
            {
                "name": "UK Address",
                "code": "GBR001",
                "line1": "10 Downing Street",
                "line2": None,
                "city": "London",
                "state": "England",
                "postal": "SW1A 2AA",
            },
            {
                "name": "German Address",
                "code": "DEU001",
                "line1": "Unter den Linden 77",
                "line2": "3. Etage",
                "city": "Berlin",
                "state": "Berlin",
                "postal": "10117",
            },
            {
                "name": "Long Address",
                "code": "LONG01",
                "line1": "A" * 255,  # Max length
                "line2": "B" * 255,  # Max length
                "city": "C" * 100,  # Max length
                "state": "D" * 100,  # Max length
                "postal": "12345-6789-ABCD",
            },
        ]

        for addr in address_tests:
            location = Location(
                name=addr["name"],
                location_code=addr["code"],
                location_type=LocationTypeEnum.OFFICE,
                address_line1=addr["line1"],
                address_line2=addr["line2"],
                city=addr["city"],
                state=addr["state"],
                postal_code=addr["postal"],
                country_id=country_id,
            )
            db_session.add(location)

        db_session.commit()

        # Verify addresses are stored correctly
        for addr in address_tests:
            location = (
                db_session.query(Location)
                .filter(Location.location_code == addr["code"])
                .first()
            )
            assert location.address_line1 == addr["line1"]
            assert location.address_line2 == addr["line2"]
            assert location.city == addr["city"]
            assert location.state == addr["state"]
            assert location.postal_code == addr["postal"]

    def test_location_status_management(self, db_session: Session):
        """Test location activation/deactivation"""
        country_id = uuid.uuid4()

        # Create active location
        location = Location(
            name="Status Test Location",
            location_code="STS001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Status Street",
            city="Status City",
            state="Status State",
            postal_code="12345",
            country_id=country_id,
            is_active=True,
        )
        db_session.add(location)
        db_session.commit()

        assert location.is_active is True

        # Deactivate location
        location.is_active = False
        db_session.commit()

        assert location.is_active is False

    def test_location_audit_fields(self, db_session: Session):
        """Test audit trail fields and timestamps"""
        country_id = uuid.uuid4()
        before_create = datetime.now(UTC)

        location = Location(
            name="Audit Test Location",
            location_code="AUD001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Audit Street",
            city="Audit City",
            state="Audit State",
            postal_code="12345",
            country_id=country_id,
        )
        db_session.add(location)
        db_session.commit()

        after_create = datetime.now(UTC)

        # Verify creation timestamps
        assert before_create <= location.created_at <= after_create
        assert before_create <= location.updated_at <= after_create

        # Test update timestamp
        original_updated_at = location.updated_at
        location.name = "Updated Audit Location"
        db_session.commit()

        assert location.updated_at > original_updated_at

    def test_location_edge_cases(self, db_session: Session):
        """Test edge cases and boundary conditions"""
        country_id = uuid.uuid4()

        # Test minimum coordinate values
        min_location = Location(
            name="Minimum Coordinates",
            location_code="MIN001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Min Street",
            city="Min City",
            state="Min State",
            postal_code="00000",
            country_id=country_id,
            latitude=Decimal("-90.0"),  # South Pole
            longitude=Decimal("-180.0"),  # Date Line West
        )
        db_session.add(min_location)

        # Test maximum coordinate values
        max_location = Location(
            name="Maximum Coordinates",
            location_code="MAX001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Max Street",
            city="Max City",
            state="Max State",
            postal_code="99999",
            country_id=country_id,
            latitude=Decimal("90.0"),  # North Pole
            longitude=Decimal("180.0"),  # Date Line East
        )
        db_session.add(max_location)

        # Test special characters in address
        special_location = Location(
            name="Special Characters Tëst Löcatioñ",
            location_code="SPC001",
            location_type=LocationTypeEnum.OFFICE,
            address_line1="123 Spëcial St. #1-À",
            city="Côte d'Ivoire",
            state="Sønderjylland",
            postal_code="K1A-0A6",
            country_id=country_id,
        )
        db_session.add(special_location)

        db_session.commit()

        # Verify edge cases are handled correctly
        assert min_location.latitude == Decimal("-90.0")
        assert min_location.longitude == Decimal("-180.0")
        assert max_location.latitude == Decimal("90.0")
        assert max_location.longitude == Decimal("180.0")
        assert special_location.name == "Special Characters Tëst Löcatioñ"

    def test_location_bulk_operations(self, db_session: Session):
        """Test bulk creation for performance"""
        country_id = uuid.uuid4()

        locations = []
        for i in range(50):
            location = Location(
                name=f"Bulk Location {i}",
                location_code=f"BLK{i:03d}",
                location_type=LocationTypeEnum.OFFICE,
                address_line1=f"{i+1}00 Bulk Street",
                city=f"Bulk City {i}",
                state=f"Bulk State {i}",
                postal_code=f"{i+10000:05d}",
                country_id=country_id,
                latitude=Decimal(str(40.0 + i * 0.1)),  # Spread locations
                longitude=Decimal(str(-74.0 + i * 0.1)),
            )
            locations.append(location)

        db_session.add_all(locations)
        db_session.commit()

        # Verify all locations were created
        count = (
            db_session.query(Location)
            .filter(Location.location_code.like("BLK%"))
            .count()
        )
        assert count == 50

        # Test bulk update
        db_session.query(Location).filter(Location.location_code.like("BLK%")).update(
            {Location.capacity: 100}
        )
        db_session.commit()

        # Verify bulk update
        capacity_count = (
            db_session.query(Location)
            .filter(Location.location_code.like("BLK%"), Location.capacity == 100)
            .count()
        )
        assert capacity_count == 50
