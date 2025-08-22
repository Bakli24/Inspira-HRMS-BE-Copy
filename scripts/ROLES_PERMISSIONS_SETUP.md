# Roles and Permissions Setup Script

This script creates default system roles and permissions for the HRMS system, providing comprehensive role-based access control (RBAC).

## 🔐 Overview

The `setup_roles_permissions.py` script:
- Creates 6 default system roles with hierarchical permissions
- Defines 32 comprehensive permissions across 6 modules
- Automatically assigns appropriate permissions to each role
- Provides verification and validation of the setup

## 📋 Default Roles Created

| Role | Type | Description | Permission Count |
|------|------|-------------|------------------|
| **Super Administrator** | `SUPER_ADMIN` | Full system access with all permissions | 32 (All) |
| **Administrator** | `ADMIN` | System administrator with elevated permissions | 9 |
| **HR Manager** | `HR_MANAGER` | Human Resources manager with HR permissions | 8 |
| **HR User** | `HR` | Human Resources user with basic HR permissions | 5 |
| **Manager** | `MANAGER` | Team or department manager | 7 |
| **Employee** | `EMPLOYEE` | Standard employee with self-service permissions | 7 |

## 🛡️ Permission Categories

### 1. Employee Management (7 permissions)
- `employee_read_self` - View own employee profile
- `employee_write_self` - Update own employee profile
- `employee_read_team` - View team member profiles
- `employee_read_department` - View department employee profiles
- `employee_read_organization` - View all employee records
- `employee_write_organization` - Create, update employee records
- `employee_delete_organization` - Delete employee records

### 2. Leave Management (8 permissions)
- `leaves_read_self` - View own leave requests
- `leaves_write_self` - Create and manage own leave requests
- `leaves_read_team` - View team member leave requests
- `leaves_approve_team` - Approve team member leave requests
- `leaves_read_department` - View department leave requests
- `leaves_approve_department` - Approve department leave requests
- `leaves_read_organization` - View all leave requests
- `leaves_approve_organization` - Approve any leave request

### 3. Punch/Attendance Management (5 permissions)
- `punch_read_self` - View own punch records
- `punch_write_self` - Punch in/out for self
- `punch_read_team` - View team attendance records
- `punch_read_department` - View department attendance records
- `punch_read_organization` - View all attendance records

### 4. Shift Management (7 permissions)
- `shift_read_self` - View own shift assignments
- `shift_read_team` - View team shift assignments
- `shift_write_team` - Assign shifts to team members
- `shift_read_department` - View department shift assignments
- `shift_write_department` - Assign shifts in department
- `shift_read_organization` - View all shift assignments
- `shift_write_organization` - Assign any shifts

### 5. Reports (3 permissions)
- `reports_read_team` - View team reports
- `reports_read_department` - View department reports
- `reports_read_organization` - View all system reports

### 6. System Administration (2 permissions)
- `settings_read_organization` - View system configuration
- `settings_admin_organization` - Full system administration access

## 🔧 Usage

### Prerequisites
- PostgreSQL database running and accessible
- HRMS database (`InspiraHRDB`) created and migrated
- Docker container `inspira-hrms-db` running

### Running the Script

```bash
# Make the script executable
chmod +x scripts/setup_roles_permissions.py

# Run the script
python3 scripts/setup_roles_permissions.py
```

### Script Behavior
- **Idempotent**: Safe to run multiple times
- **Incremental**: Only creates missing roles/permissions
- **Verification**: Provides detailed verification of setup
- **Error Handling**: Comprehensive error checking and reporting

## 📊 Permission Scope Levels

The permissions use three scope levels:

- **SELF**: User can only access their own data
- **TEAM**: User can access data for their team members
- **DEPARTMENT**: User can access data for their department
- **ORGANIZATION**: User can access data organization-wide

## 🎯 Role-Permission Matrix

| Permission Category | Employee | Manager | HR | HR Manager | Admin | Super Admin |
|-------------------|----------|---------|----|-----------| ------|-------------|
| **Employee Management** | Self only | Department | Organization | Organization | Organization | Organization |
| **Leave Management** | Self only | Department approval | Organization view | Organization approval | Organization approval | All |
| **Attendance/Punch** | Self only | Department view | Organization view | Organization view | Organization view | All |
| **Shift Management** | Self view | Department manage | Organization view | Organization manage | Organization manage | All |
| **Reports** | None | Department | Department | Organization | Organization | All |
| **System Settings** | None | None | None | None | View only | Full admin |

## 🚀 Script Output Example

```
============================================================
🔐 HRMS Roles and Permissions Setup
============================================================

📋 Step 1: Checking Existing Roles
----------------------------------------
📝 No roles found, will create default roles

📋 Step 2: Creating Default System Roles
----------------------------------------
✅ Created 6 default system roles
   - Super Administrator (SUPER_ADMIN)
   - Administrator (ADMIN)
   - HR Manager (HR_MANAGER)
   - HR User (HR)
   - Manager (MANAGER)
   - Employee (EMPLOYEE)

📋 Step 4: Creating Default System Permissions
----------------------------------------
✅ Created 32 system permissions
📋 Permission categories:
   - Employee: 7 permissions
   - Leaves: 8 permissions
   - Punch: 5 permissions
   - Reports: 3 permissions
   - Settings: 2 permissions
   - Shift: 7 permissions

📋 Step 5: Assigning Permissions to Roles
----------------------------------------
✅ Role-Permission Assignments:
   - Super Administrator: 32 permissions
   - Administrator: 9 permissions
   - HR Manager: 8 permissions
   - HR User: 5 permissions
   - Manager: 7 permissions
   - Employee: 7 permissions

============================================================
🔐 🎉 Setup Complete!
============================================================
```

## 🛠️ Database Tables

The script creates and populates:

### `roles` table
- Contains role definitions with metadata
- Links to role types and system flags

### `permissions` table  
- Contains permission definitions with module/action/scope
- System permissions are marked as non-deletable

### `role_permissions` table
- Links roles to their assigned permissions
- Includes activation flags and inheritance settings

## 🔍 Verification Queries

After running the script, you can verify the setup:

```sql
-- Check role counts
SELECT name, display_name, role_type FROM roles ORDER BY role_type;

-- Check permission counts by module
SELECT module, COUNT(*) FROM permissions GROUP BY module;

-- Check role-permission assignments
SELECT r.display_name, COUNT(rp.id) as permission_count
FROM roles r
LEFT JOIN role_permissions rp ON r.id = rp.role_id
GROUP BY r.id, r.display_name
ORDER BY permission_count DESC;
```

## 🚨 Important Notes

1. **System Roles**: All created roles are marked as system roles and should not be deleted
2. **Permission Inheritance**: The script sets up direct assignments, not inheritance
3. **User Assignment**: After running this script, assign roles to users via `employee_roles` table
4. **Customization**: Modify the script's permission mappings to match your organizational needs

## 🔗 Related Scripts

- `create_admin_from_vault.py` - Creates admin user with vault credentials
- `setup_dev_environment.py` - Full development environment setup (includes this functionality)
- `create_admin.py` - Manual admin creation

## 📝 Customization

To customize the roles and permissions:

1. Modify the `default_roles` array for different role types
2. Update the `permissions_data` array for additional permissions  
3. Adjust the `role_permissions` mapping for different access patterns
4. Add new permission modules as needed

The script is designed to be easily extensible for organization-specific requirements.