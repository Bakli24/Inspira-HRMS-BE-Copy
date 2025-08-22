# Test Organization Structure

This document explains the test organization structure and guidelines for the HRMS application.

## Directory Structure

```
tests/
├── unit/                     # Unit tests - test individual components in isolation
├── integration/             # Integration tests - test multiple components together
├── e2e/                    # End-to-end tests - test complete user workflows
├── fixtures/               # Test data and fixtures
├── debug_scripts/          # Temporary debugging scripts (should be cleaned up)
├── conftest.py            # Pytest configuration and fixtures
├── README.md              # Test documentation
└── __init__.py            # Package initialization
```

## Test Categories

### Unit Tests (`unit/`)
**Purpose**: Test individual functions, classes, or components in isolation.

**Characteristics**:
- Fast execution (< 100ms per test)
- No external dependencies (database, APIs, file system)
- Use mocks/stubs for dependencies
- High test coverage of edge cases

**Examples**:
- `test_timezone_service.py` - Tests timezone conversion functions
- `test_employee_model.py` - Tests employee model validation
- `test_simple_notification.py` - Tests notification creation logic

### Integration Tests (`integration/`)
**Purpose**: Test multiple components working together within the application.

**Characteristics**:
- Medium execution time (100ms - 5s per test)
- May use test database or in-memory database
- Tests real interactions between services
- Validates data flow between components

**Examples**:
- `test_api_integration.py` - Tests API endpoints with database
- `test_compoff_workflow.py` - Tests complete comp-off workflow
- `test_approval_api.py` - Tests approval system integration

### End-to-End Tests (`e2e/`)
**Purpose**: Test complete user workflows from start to finish.

**Characteristics**:
- Slow execution (5s+ per test)
- Uses real or production-like environment
- Tests entire user journeys
- Validates business requirements

**Examples**:
- `test_full_approval_flow.py` - Tests complete approval process
- `test_compoff_manager_approval.py` - Tests manager approval workflow
- `test_final_compoff_verification.py` - Tests end-to-end comp-off process

### Debug Scripts (`debug_scripts/`)
**Purpose**: Temporary debugging and troubleshooting scripts.

**⚠️ Important**: These should be cleaned up regularly and not committed to main branches.

**Examples**:
- `test_approval_fix.py` - Debug script for approval issues
- `test_compoff_debug.py` - Debug script for comp-off problems

## Running Tests

### Run All Tests
```bash
pytest tests/
```

### Run Specific Categories
```bash
# Unit tests only (fast)
pytest tests/unit/

# Integration tests only
pytest tests/integration/

# End-to-end tests only (slow)
pytest tests/e2e/
```

### Run with Coverage
```bash
pytest tests/ --cov=src --cov-report=html
```

## Test Writing Guidelines

### Naming Conventions
- Test files: `test_<component_name>.py`
- Test functions: `test_<specific_behavior>()`
- Test classes: `Test<ComponentName>`

### Unit Test Guidelines
```python
def test_timezone_conversion_utc_to_ist():
    """Test UTC to IST timezone conversion"""
    # Arrange
    utc_time = datetime(2025, 1, 12, 10, 0, 0, tzinfo=timezone.utc)
    
    # Act
    ist_time = TimezoneService.convert_utc_to_timezone(utc_time, 'Asia/Kolkata')
    
    # Assert
    assert ist_time.hour == 15  # 10 + 5.5 hours
    assert ist_time.minute == 30
```

### Integration Test Guidelines
```python
async def test_employee_creation_workflow(test_session):
    """Test complete employee creation workflow"""
    # Arrange
    employee_data = {
        "email": "test@company.com",
        "first_name": "Test",
        "last_name": "Employee"
    }
    
    # Act
    employee = await EmployeeService.create_employee(test_session, employee_data)
    
    # Assert
    assert employee.email == "test@company.com"
    assert employee.employee_id is not None
    
    # Verify database state
    db_employee = await test_session.get(Employee, employee.id)
    assert db_employee is not None
```

### E2E Test Guidelines
```python
async def test_complete_regularization_flow(test_client, test_employee):
    """Test complete regularization request flow"""
    # Step 1: Employee submits regularization
    response = await test_client.post("/api/v1/regularization/submit", json={
        "date": "2025-01-10",
        "reason": "FORGOT_TO_PUNCH_OUT"
    })
    assert response.status_code == 201
    
    # Step 2: Manager approves request
    request_id = response.json()["id"]
    response = await test_client.post(f"/api/v1/approvals/{request_id}/approve")
    assert response.status_code == 200
    
    # Step 3: Verify punch record is updated
    response = await test_client.get(f"/api/v1/punch-records/{test_employee.id}")
    punch_records = response.json()
    assert any(pr["punch_status"] == "REGULARIZED" for pr in punch_records)
```

## Test Data Management

### Fixtures (`fixtures/`)
Store reusable test data and setup code:

```python
# fixtures/employee_fixtures.py
@pytest.fixture
async def test_employee(test_session):
    employee = Employee(
        email="test@company.com",
        first_name="Test",
        last_name="Employee",
        employee_id="EMP001"
    )
    test_session.add(employee)
    await test_session.commit()
    return employee
```

### Database Setup
Use transaction rollback for test isolation:

```python
# conftest.py
@pytest.fixture
async def test_session():
    async with AsyncSessionLocal() as session:
        transaction = await session.begin()
        try:
            yield session
        finally:
            await transaction.rollback()
```

## CI/CD Integration

### Test Pipeline Stages
1. **Unit Tests** - Run on every commit (fast feedback)
2. **Integration Tests** - Run on pull requests
3. **E2E Tests** - Run on release candidates
4. **Performance Tests** - Run nightly

### Test Parallelization
```bash
# Run tests in parallel for faster execution
pytest tests/ -n auto
```

## Maintenance Guidelines

### Regular Cleanup
- **Weekly**: Review and clean up debug scripts
- **Monthly**: Update test fixtures with new data patterns
- **Quarterly**: Review test categorization and organization

### Test Quality Metrics
- **Unit Test Coverage**: > 80%
- **Integration Test Coverage**: > 60% of critical paths
- **E2E Test Coverage**: > 90% of user journeys

### Performance Targets
- **Unit Tests**: < 100ms per test
- **Integration Tests**: < 5s per test
- **E2E Tests**: < 30s per test
- **Full Test Suite**: < 10 minutes

---

*Last updated: 2025-01-12*
*Follow these guidelines to maintain test quality and organization*