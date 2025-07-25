# Inspira HRMS Database Schema - ER Diagram

## Overview
This document describes the Entity-Relationship (ER) diagram for the Inspira HRMS database schema, including all tables, relationships, and key business rules.

## Core Tables

### 1. **employees** (Central Entity)
```
employees
├── id (UUID, PK)
├── employee_id (VARCHAR(50), UNIQUE) - Business key
├── employee_number (VARCHAR(20), UNIQUE) - HR system number
├── Personal Information
│   ├── title (VARCHAR(10))
│   ├── first_name (VARCHAR(100), NOT NULL)
│   ├── middle_name (VARCHAR(100))
│   ├── last_name (VARCHAR(100), NOT NULL)
│   ├── suffix (VARCHAR(10))
│   ├── preferred_name (VARCHAR(100))
│   ├── date_of_birth (DATE)
│   ├── gender (genderenum)
│   ├── marital_status (maritalstatusenum)
│   └── nationality (VARCHAR(100))
├── Contact Information
│   ├── email (VARCHAR(255), UNIQUE, NOT NULL)
│   ├── personal_email (VARCHAR(255))
│   ├── phone (VARCHAR(20))
│   ├── mobile (VARCHAR(20))
│   ├── emergency_contact_name (VARCHAR(200))
│   ├── emergency_contact_phone (VARCHAR(20))
│   └── emergency_contact_relation (VARCHAR(50))
├── Authentication
│   ├── username (VARCHAR(100), UNIQUE, NOT NULL)
│   ├── password_hash (VARCHAR(255))
│   ├── is_password_set (BOOLEAN, DEFAULT FALSE)
│   ├── password_reset_token (VARCHAR(255))
│   ├── password_reset_expires (TIMESTAMP)
│   ├── last_login (TIMESTAMP)
│   ├── login_attempts (INTEGER, DEFAULT 0)
│   └── is_locked (BOOLEAN, DEFAULT FALSE)
├── Employment Details
│   ├── date_joined (DATE, NOT NULL)
│   ├── date_of_confirmation (DATE)
│   ├── employment_type (employmenttypeenum, DEFAULT 'FULL_TIME')
│   ├── status (employeestatusenum, DEFAULT 'ACTIVE')
│   ├── termination_date (DATE)
│   ├── termination_reason (TEXT)
│   └── notice_period_days (INTEGER, DEFAULT 30)
├── Organizational Structure (Foreign Keys)
│   ├── department_id (UUID, FK → departments.id)
│   ├── grade_id (UUID, FK → grades.id)
│   ├── base_location_id (UUID, FK → locations.id)
│   ├── current_project_id (UUID, FK → projects.id)
│   ├── manager_l1_id (UUID, FK → employees.id) - Direct manager
│   ├── manager_l2_id (UUID, FK → employees.id) - Skip-level manager
│   └── hr_partner_id (UUID, FK → employees.id) - Assigned HR partner
├── Job Information
│   ├── job_title (VARCHAR(200))
│   ├── job_description (TEXT)
│   ├── skills (TEXT) - JSON or comma-separated
│   └── certifications (TEXT) - JSON or comma-separated
├── Work Arrangements
│   ├── is_remote_eligible (BOOLEAN, DEFAULT FALSE)
│   └── work_from_home_days (INTEGER, DEFAULT 0)
├── System Flags
│   ├── is_active (BOOLEAN, DEFAULT TRUE)
│   ├── is_admin (BOOLEAN, DEFAULT FALSE)
│   ├── is_hr (BOOLEAN, DEFAULT FALSE)
│   └── is_manager (BOOLEAN, DEFAULT FALSE)
├── Profile Information
│   ├── bio (TEXT)
│   ├── profile_picture_url (VARCHAR(500))
│   └── linkedin_url (VARCHAR(500))
└── Audit Fields
    ├── created_at (TIMESTAMP, DEFAULT NOW())
    ├── updated_at (TIMESTAMP, DEFAULT NOW())
    └── created_by (UUID, FK → employees.id)
```

### 2. **countries** (Master Data)
```
countries
├── id (UUID, PK)
├── name (VARCHAR(100), NOT NULL)
├── iso_code_2 (VARCHAR(2), UNIQUE) - ISO 3166-1 alpha-2
├── iso_code_3 (VARCHAR(3), UNIQUE) - ISO 3166-1 alpha-3
├── phone_code (VARCHAR(10), NOT NULL)
├── currency_code (VARCHAR(3)) - ISO 4217
├── currency_symbol (VARCHAR(5))
├── is_active (BOOLEAN, DEFAULT TRUE)
├── created_at (TIMESTAMP, DEFAULT NOW())
├── updated_at (TIMESTAMP, DEFAULT NOW())
└── created_by (UUID, FK → employees.id)
```

### 3. **locations** (Office Locations)
```
locations
├── id (UUID, PK)
├── name (VARCHAR(200), NOT NULL)
├── location_code (VARCHAR(20), UNIQUE)
├── location_type (locationtypeenum, NOT NULL)
├── Address Details
│   ├── address_line1 (VARCHAR(255), NOT NULL)
│   ├── address_line2 (VARCHAR(255))
│   ├── city (VARCHAR(100), NOT NULL)
│   ├── state (VARCHAR(100), NOT NULL)
│   ├── postal_code (VARCHAR(20), NOT NULL)
│   └── country_id (UUID, FK → countries.id, NOT NULL)
├── Geographic Coordinates
│   ├── latitude (NUMERIC(10,8))
│   └── longitude (NUMERIC(11,8))
├── Contact Information
│   ├── phone (VARCHAR(20))
│   └── email (VARCHAR(255))
├── Operational Details
│   ├── timezone (VARCHAR(50)) - e.g., "Asia/Kolkata"
│   ├── is_active (BOOLEAN, DEFAULT TRUE)
│   └── capacity (INTEGER) - Maximum occupancy
└── Audit Fields
    ├── created_at (TIMESTAMP, DEFAULT NOW())
    ├── updated_at (TIMESTAMP, DEFAULT NOW())
    └── created_by (UUID, FK → employees.id)
```

### 4. **grades** (Employee Grade Structure)
```
grades
├── id (UUID, PK)
├── name (VARCHAR(100), NOT NULL)
├── code (VARCHAR(20), UNIQUE)
├── level (gradelevelenum, NOT NULL)
├── description (TEXT)
├── Compensation Bands
│   ├── min_salary (NUMERIC(15,2))
│   ├── max_salary (NUMERIC(15,2))
│   └── currency (VARCHAR(3), DEFAULT 'USD')
├── Hierarchy
│   ├── parent_grade_id (UUID, FK → grades.id)
│   └── sort_order (INTEGER, DEFAULT 0)
├── is_active (BOOLEAN, DEFAULT TRUE)
└── Audit Fields
    ├── created_at (TIMESTAMP, DEFAULT NOW())
    ├── updated_at (TIMESTAMP, DEFAULT NOW())
    └── created_by (UUID, FK → employees.id)
```

### 5. **projects** (Project Management)
```
projects
├── id (UUID, PK)
├── name (VARCHAR(255), NOT NULL)
├── project_code (VARCHAR(50), UNIQUE)
├── description (TEXT)
├── Client Information
│   ├── client_name (VARCHAR(255), NOT NULL)
│   ├── client_contact_email (VARCHAR(255))
│   ├── client_contact_phone (VARCHAR(20))
│   └── domain (VARCHAR(100)) - Technology domain
├── Project Timeline
│   ├── start_date (DATE, NOT NULL)
│   ├── planned_end_date (DATE)
│   └── actual_end_date (DATE)
├── Project Team (Foreign Keys)
│   ├── project_manager_id (UUID, FK → employees.id)
│   ├── technical_lead_id (UUID, FK → employees.id)
│   ├── presales_id (UUID, FK → employees.id)
│   ├── sales_id (UUID, FK → employees.id)
│   └── delivery_head_id (UUID, FK → employees.id)
├── Location and Status
│   ├── location_id (UUID, FK → locations.id)
│   └── status (projectstatusenum, DEFAULT 'PLANNING')
├── Contract Details
│   ├── sow_document_url (VARCHAR(500)) - Statement of Work
│   ├── contract_value (NUMERIC(15,2))
│   └── currency (VARCHAR(3), DEFAULT 'USD')
├── Team Management
│   ├── planned_team_size (INTEGER)
│   ├── current_team_size (INTEGER, DEFAULT 0)
│   ├── is_active (BOOLEAN, DEFAULT TRUE)
│   └── is_billable (BOOLEAN, DEFAULT TRUE)
└── Audit Fields
    ├── created_at (TIMESTAMP, DEFAULT NOW())
    ├── updated_at (TIMESTAMP, DEFAULT NOW())
    └── created_by (UUID, FK → employees.id)
```

## RBAC (Role-Based Access Control) Tables

### 6. **users** (Legacy RBAC - For Compatibility)
```
users
├── id (UUID, PK)
├── employee_id (VARCHAR(50), UNIQUE)
├── email (VARCHAR(255), UNIQUE)
├── username (VARCHAR(100), UNIQUE)
├── full_name (VARCHAR(200))
├── password_hash (VARCHAR(255))
├── status (userstatusenum, DEFAULT 'ACTIVE')
├── department_id (UUID, FK → departments.id)
├── manager_id (UUID, FK → users.id)
├── created_at (TIMESTAMP, DEFAULT NOW())
├── updated_at (TIMESTAMP, DEFAULT NOW())
├── last_login (TIMESTAMP)
└── created_by (UUID, FK → users.id)
```

### 7. **departments** (Organizational Structure)
```
departments
├── id (UUID, PK)
├── name (VARCHAR(200), NOT NULL)
├── code (VARCHAR(20), UNIQUE)
├── description (TEXT)
├── parent_department_id (UUID, FK → departments.id) - Hierarchical structure
├── department_head_id (UUID, FK → users.id)
├── is_active (BOOLEAN, DEFAULT TRUE)
├── created_at (TIMESTAMP, DEFAULT NOW())
├── updated_at (TIMESTAMP, DEFAULT NOW())
└── created_by (UUID, FK → users.id)
```

### 8. **roles** (System Roles)
```
roles
├── id (UUID, PK)
├── name (VARCHAR(100), UNIQUE)
├── display_name (VARCHAR(200))
├── description (TEXT)
├── role_type (roletypeenum)
├── parent_role_id (UUID, FK → roles.id) - Role hierarchy
├── is_system_role (BOOLEAN, DEFAULT FALSE) - Cannot be deleted
├── is_active (BOOLEAN, DEFAULT TRUE)
├── created_at (TIMESTAMP, DEFAULT NOW())
├── updated_at (TIMESTAMP, DEFAULT NOW())
└── created_by (UUID, FK → users.id)
```

### 9. **permissions** (Granular Permissions)
```
permissions
├── id (UUID, PK)
├── name (VARCHAR(100), UNIQUE)
├── display_name (VARCHAR(200))
├── description (TEXT)
├── Permission Definition
│   ├── module (moduleenum) - HRMS module
│   ├── action (permissionlevelenum) - READ, WRITE, DELETE, etc.
│   └── scope (permissionscopeenum) - SELF, TEAM, DEPT, ORG, ALL
├── Resource Specification
│   ├── resource_type (VARCHAR(50))
│   └── resource_id (VARCHAR(100))
├── is_system_permission (BOOLEAN, DEFAULT FALSE)
├── is_active (BOOLEAN, DEFAULT TRUE)
├── created_at (TIMESTAMP, DEFAULT NOW())
├── updated_at (TIMESTAMP, DEFAULT NOW())
└── created_by (UUID, FK → users.id)
```

### 10. **user_roles** (Many-to-Many: Users ↔ Roles)
```
user_roles
├── id (UUID, PK)
├── user_id (UUID, FK → users.id)
├── role_id (UUID, FK → roles.id)
├── Context and Validity
│   ├── context_type (contexttypeenum)
│   ├── context_id (VARCHAR(100)) - Department ID, Project ID, etc.
│   ├── effective_from (TIMESTAMP)
│   └── effective_to (TIMESTAMP)
├── is_active (BOOLEAN, DEFAULT TRUE)
├── is_primary (BOOLEAN, DEFAULT FALSE) - Primary role for the user
├── assigned_at (TIMESTAMP, DEFAULT NOW())
├── assigned_by (UUID, FK → users.id)
├── revoked_at (TIMESTAMP)
└── revoked_by (UUID, FK → users.id)
```

### 11. **role_permissions** (Many-to-Many: Roles ↔ Permissions)
```
role_permissions
├── id (UUID, PK)
├── role_id (UUID, FK → roles.id)
├── permission_id (UUID, FK → permissions.id)
├── Permission Modifiers
│   ├── is_granted (BOOLEAN, DEFAULT TRUE) - Grant/Deny
│   ├── is_inherited (BOOLEAN, DEFAULT FALSE) - From parent role
│   └── context_restrictions (TEXT) - JSON restrictions
├── Time-based Permissions
│   ├── effective_from (TIMESTAMP)
│   └── effective_to (TIMESTAMP)
├── is_active (BOOLEAN, DEFAULT TRUE)
├── created_at (TIMESTAMP, DEFAULT NOW())
├── updated_at (TIMESTAMP, DEFAULT NOW())
└── created_by (UUID, FK → users.id)
```

### 12. **resource_permissions** (Context-specific Permissions)
```
resource_permissions
├── id (UUID, PK)
├── user_id (UUID, FK → users.id)
├── permission_id (UUID, FK → permissions.id)
├── Resource Specification
│   ├── resource_type (VARCHAR(50)) - 'department', 'project', etc.
│   └── resource_id (VARCHAR(100))
├── Permission Modifiers
│   ├── is_granted (BOOLEAN, DEFAULT TRUE)
│   └── conditions (TEXT) - JSON conditions
├── Time-based Permissions
│   ├── effective_from (TIMESTAMP)
│   └── effective_to (TIMESTAMP)
├── is_active (BOOLEAN, DEFAULT TRUE)
├── created_at (TIMESTAMP, DEFAULT NOW())
├── updated_at (TIMESTAMP, DEFAULT NOW())
└── created_by (UUID, FK → users.id)
```

### 13. **audit_logs** (Audit Trail)
```
audit_logs
├── id (UUID, PK)
├── user_id (UUID, FK → users.id)
├── Action Details
│   ├── action (auditactionenum) - CREATE, READ, UPDATE, DELETE, etc.
│   ├── resource_type (VARCHAR(50))
│   └── resource_id (VARCHAR(100))
├── Context
│   ├── module (moduleenum)
│   ├── permission_checked (VARCHAR(200))
│   └── result (VARCHAR(20)) - 'GRANTED', 'DENIED'
├── Additional Details
│   ├── details (TEXT) - JSON details
│   ├── ip_address (VARCHAR(45))
│   └── user_agent (VARCHAR(500))
└── timestamp (TIMESTAMP, DEFAULT NOW())
```

## Custom Enum Types

### Employee-Related Enums
```sql
-- Employee status in the organization
employeestatusenum: 'ACTIVE', 'INACTIVE', 'TERMINATED', 'ON_LEAVE', 'PROBATION'

-- Type of employment
employmenttypeenum: 'FULL_TIME', 'PART_TIME', 'CONTRACT', 'INTERN', 'CONSULTANT'

-- Gender options
genderenum: 'MALE', 'FEMALE', 'OTHER', 'PREFER_NOT_TO_SAY'

-- Marital status options
maritalstatusenum: 'SINGLE', 'MARRIED', 'DIVORCED', 'WIDOWED', 'OTHER'

-- Employee grade levels
gradelevelenum: 'TRAINEE', 'JUNIOR', 'SENIOR', 'LEAD', 'PRINCIPAL', 'ARCHITECT', 'DIRECTOR', 'VP'

-- Location type classification
locationtypeenum: 'HEADQUARTERS', 'BRANCH_OFFICE', 'REMOTE_OFFICE', 'CLIENT_SITE', 'HOME_OFFICE'

-- Project status options
projectstatusenum: 'ACTIVE', 'COMPLETED', 'ON_HOLD', 'CANCELLED', 'PLANNING'
```

### RBAC-Related Enums
```sql
-- User account status
userstatusenum: 'ACTIVE', 'INACTIVE', 'SUSPENDED', 'PENDING'

-- Predefined system role types
roletypeenum: 'EMPLOYEE', 'TEAM_LEAD', 'MANAGER', 'DEPARTMENT_HEAD', 'HR', 'HR_MANAGER', 'ADMIN', 'SUPER_ADMIN'

-- HRMS modules that can have permissions assigned
moduleenum: 'LEAVES', 'PUNCH', 'SHIFT', 'EMPLOYEE', 'DEPARTMENT', 'PROJECT', 'REGULARIZATION', 'COMP_OFF', 'REPORTS', 'SETTINGS'

-- Permission levels for granular access control
permissionlevelenum: 'READ', 'READ_WRITE', 'DELETE', 'APPROVE', 'ADMIN'

-- Scope of permission application
permissionscopeenum: 'SELF', 'TEAM', 'DEPARTMENT', 'ORGANIZATION', 'ALL'

-- Actions that can be audited
auditactionenum: 'CREATE', 'READ', 'UPDATE', 'DELETE', 'LOGIN', 'LOGOUT', 'PERMISSION_CHECK', 'ROLE_ASSIGNED', 'ROLE_REVOKED'

-- Types of context for resource-specific permissions
contexttypeenum: 'DEPARTMENT', 'PROJECT', 'LOCATION', 'TIME_PERIOD'
```

## Key Relationships

### Primary Relationships
1. **employees** ↔ **departments** (Many-to-One)
   - Each employee belongs to one department
   - Each department can have many employees

2. **employees** ↔ **employees** (Self-Referencing)
   - manager_l1_id → Direct manager
   - manager_l2_id → Skip-level manager
   - hr_partner_id → Assigned HR partner

3. **employees** ↔ **locations** (Many-to-One)
   - Each employee has a base location
   - Each location can have many employees

4. **employees** ↔ **projects** (Many-to-One)
   - Each employee can be assigned to one current project
   - Each project can have many team members

5. **employees** ↔ **grades** (Many-to-One)
   - Each employee has a grade/level
   - Each grade can have many employees

6. **locations** ↔ **countries** (Many-to-One)
   - Each location belongs to one country
   - Each country can have many locations

7. **projects** ↔ **locations** (Many-to-One)
   - Each project can be executed from one primary location
   - Each location can host many projects

### RBAC Relationships
1. **users** ↔ **roles** via **user_roles** (Many-to-Many)
   - Users can have multiple roles
   - Roles can be assigned to multiple users

2. **roles** ↔ **permissions** via **role_permissions** (Many-to-Many)
   - Roles can have multiple permissions
   - Permissions can be assigned to multiple roles

3. **users** ↔ **permissions** via **resource_permissions** (Many-to-Many)
   - Direct permission assignment for specific resources

### Integration Points
1. **employees.username** ↔ **users.username** (Logical Link)
   - New employee system links to legacy RBAC system
   - Maintains backward compatibility

## Database Indexes

### Performance Indexes
```sql
-- Employee searches
CREATE INDEX ix_employees_email ON employees(email);
CREATE INDEX ix_employees_employee_id ON employees(employee_id);
CREATE INDEX ix_employees_username ON employees(username);
CREATE INDEX ix_employee_full_name ON employees(first_name, last_name);
CREATE INDEX ix_employee_status ON employees(status);
CREATE INDEX ix_employee_department ON employees(department_id);
CREATE INDEX ix_employee_manager ON employees(manager_l1_id);
CREATE INDEX ix_employee_date_joined ON employees(date_joined);

-- Reference data
CREATE INDEX ix_countries_name ON countries(name);
CREATE INDEX ix_locations_name ON locations(name);
CREATE INDEX ix_grades_name ON grades(name);
CREATE INDEX ix_projects_name ON projects(name);

-- RBAC performance
CREATE INDEX ix_user_role_active ON user_roles(user_id, is_active);
CREATE INDEX ix_role_permission_active ON role_permissions(role_id, is_active);
CREATE INDEX ix_audit_logs_timestamp ON audit_logs(timestamp);
```

## Business Rules

### Employee Management Rules
1. **Unique Identifiers**: employee_id, email, and username must be unique
2. **Hierarchy Validation**: Employees cannot be their own manager
3. **Date Validation**: date_joined cannot be in the future
4. **Status Transitions**: Specific rules for employee status changes
5. **Password Policy**: First-time users must set up password

### RBAC Rules
1. **Permission Inheritance**: Child roles inherit parent role permissions
2. **Context Restrictions**: Permissions can be restricted to specific resources
3. **Time-based Access**: Permissions can have effective date ranges
4. **Audit Trail**: All permission checks and role changes are logged

### Data Integrity Rules
1. **Foreign Key Constraints**: Maintain referential integrity
2. **Soft Deletion**: Use is_active flags instead of hard deletes
3. **Audit Fields**: All tables have created_at, updated_at, created_by
4. **Enum Validation**: All status fields use predefined enums

This ER diagram provides a comprehensive view of the Inspira HRMS database schema, supporting both employee management and role-based access control with proper audit trails and referential integrity.