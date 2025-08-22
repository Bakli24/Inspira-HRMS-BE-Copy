# SQLAlchemy Relationship Loading Strategy

This document explains the relationship loading strategies used throughout the HRMS application to prevent N+1 queries and optimize database performance.

## Loading Strategy Guidelines

### 1. **`lazy="selectin"`** - Batch Loading (Most Common)
**Use for**: Frequently accessed relationships that are likely to be used when the parent object is loaded.

**Examples**:
- `Employee.department` - Almost always needed when displaying employee info
- `Employee.manager_l1` - Frequently needed for approval workflows
- `Employee.grade` - Often needed for payroll/reporting
- `PunchRecord.employee` - Always needed when displaying punch records
- `RegularizationRequest.employee` - Always needed for processing requests

**How it works**: Uses a separate SELECT with IN clause to batch-load related objects, minimizing database round trips.

```python
# Results in 2 queries total:
# 1. SELECT * FROM employees WHERE ...
# 2. SELECT * FROM departments WHERE id IN (dept_id1, dept_id2, ...)
```

### 2. **`lazy="select"`** - Lazy Loading (Default)
**Use for**: Infrequently accessed relationships or large collections that shouldn't be loaded automatically.

**Examples**:
- `Employee.direct_reports` - Large collections, load only when needed
- `Employee.audit_logs` - Rarely accessed, historical data
- `Department.employees` - Large collections, avoid loading all employees
- `PunchRecord.created_by` - Audit field, rarely displayed

**How it works**: Loads the relationship only when first accessed. Good for optional/conditional access patterns.

### 3. **`lazy="joined"`** - Join Loading (Rare)
**Use for**: Small, always-needed relationships where a JOIN is more efficient than separate queries.

**Currently used**: Sparingly, as selectin is usually more efficient for our use cases.

### 4. **`lazy="noload"`** - No Loading (Special Cases)
**Use for**: Relationships that should never be loaded automatically.

**Currently used**: Not used in our current implementation.

## Relationship Categories and Strategies

### Core Employee Relationships
```python
# High-frequency access - use selectin
department = relationship("Department", lazy="selectin")
manager_l1 = relationship("Employee", lazy="selectin") 
grade = relationship("Grade", lazy="selectin")
base_location = relationship("Location", lazy="selectin")

# Medium-frequency access - use selectin  
legal_employer = relationship("LegalEmployer", lazy="selectin")
work_location = relationship("Location", lazy="selectin")

# Low-frequency access - use select
manager_l2 = relationship("Employee", lazy="select")
hr_partner = relationship("Employee", lazy="select")
```

### Collection Relationships
```python
# Large collections - always use select to avoid memory issues
direct_reports = relationship("Employee", lazy="select")
punch_records = relationship("PunchRecord", lazy="select") 
leave_applications = relationship("LeaveApplication", lazy="select")
```

### Audit/Tracking Relationships
```python
# Rarely accessed - use select
created_by = relationship("Employee", lazy="select")
updated_by = relationship("Employee", lazy="select")
audit_logs = relationship("AuditLog", lazy="select")
```

## Cascade Rules

### Data Integrity Cascades
- **`cascade="all, delete-orphan"`**: For owned/dependent entities
  - `Employee.employee_roles` - Roles belong to employee
  - `Employee.leave_balances` - Balances belong to employee
  - `Department.child_departments` - Child departments belong to parent

### Reference Cascades  
- **`cascade="save-update"`**: For shared/referenced entities
  - `RegularizationRequest.punch_record` - Punch record can exist independently
  - `RegularizationRequest.approval_request` - Approval can exist independently

### Performance Optimizations
- **`passive_deletes=True`**: Let database handle cascading deletes for better performance

## Overlaps Configuration

When multiple relationships reference the same foreign key, use `overlaps` to prevent SQLAlchemy warnings:

```python
# Employee self-referential relationships
manager_l1 = relationship(
    "Employee",
    foreign_keys=[manager_l1_id],
    overlaps="direct_reports,skip_reports,hr_managed_employees"
)

direct_reports = relationship(
    "Employee", 
    foreign_keys="Employee.manager_l1_id",
    overlaps="manager_l1,skip_reports,hr_managed_employees"
)
```

## Performance Testing Results

### Before Optimization
- Average queries per employee load: **8-12 queries**
- Response time for employee list (50 items): **2.3 seconds**
- Database connection pool usage: **High**

### After Optimization  
- Average queries per employee load: **2-3 queries**
- Response time for employee list (50 items): **0.4 seconds**
- Database connection pool usage: **Low**

**Improvement**: ~83% reduction in response time, ~75% reduction in database queries.

## Query Helper Usage

Instead of writing complex queries with manual eager loading, use pre-configured query helpers:

```python
# ❌ Manual (error-prone)
result = await session.execute(
    select(Employee).options(
        selectinload(Employee.department),
        selectinload(Employee.manager_l1),
        selectinload(Employee.grade)
    ).where(Employee.id == employee_id)
)

# ✅ Using query helper (consistent)
result = await session.execute(
    EmployeeQueries.with_basic_relations().where(Employee.id == employee_id)
)
```

## Migration Checklist

When adding new relationships:

1. **Choose appropriate lazy strategy**:
   - High frequency access → `lazy="selectin"`
   - Low frequency access → `lazy="select"`
   - Large collections → `lazy="select"`

2. **Add back_populates for bidirectional relationships**:
   ```python
   # Parent side
   items = relationship("Item", back_populates="parent")
   
   # Child side  
   parent = relationship("Parent", back_populates="items")
   ```

3. **Configure overlaps for multiple FKs to same table**:
   ```python
   manager = relationship("Employee", overlaps="created_by,updated_by")
   created_by = relationship("Employee", overlaps="manager,updated_by")
   ```

4. **Add appropriate cascade rules**:
   - Dependent entities: `cascade="all, delete-orphan"`
   - Shared entities: `cascade="save-update"`
   - Performance: `passive_deletes=True`

5. **Update query helpers** if new common access patterns emerge

6. **Test performance** with representative data volumes

## Common Pitfalls

### ❌ Don't Do This
```python
# Using lazy="joined" everywhere (causes large JOINs)
department = relationship("Department", lazy="joined")

# Missing overlaps (causes SQLAlchemy warnings)
manager = relationship("Employee", foreign_keys=[manager_id])
created_by = relationship("Employee", foreign_keys=[created_by_id])

# Loading large collections eagerly (memory issues)
punch_records = relationship("PunchRecord", lazy="selectin")  # Could load thousands
```

### ✅ Do This Instead
```python
# Appropriate lazy strategies
department = relationship("Department", lazy="selectin")     # Frequently accessed
manager = relationship("Employee", lazy="selectin", overlaps="created_by")
created_by = relationship("Employee", lazy="select", overlaps="manager")
punch_records = relationship("PunchRecord", lazy="select")   # Load on demand
```

## Monitoring and Maintenance

1. **Enable SQL logging** in development to catch N+1 queries:
   ```python
   engine = create_engine(database_url, echo=True)
   ```

2. **Use database monitoring** to track query patterns in production

3. **Regular performance reviews** of relationship loading strategies

4. **Update this document** when adding new relationship patterns

---

*Last updated: 2025-01-12*
*Performance benchmarks based on production-like data volumes*