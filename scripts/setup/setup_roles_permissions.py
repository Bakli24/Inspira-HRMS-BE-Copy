#!/usr/bin/env python3
"""
Roles and Permissions Setup Script
Creates default system roles and permissions for the HRMS system
"""

import json
import os
import subprocess
import sys
import uuid
from datetime import datetime


def print_header(title):
    """Print formatted section header"""
    print(f"\n{'=' * 60}")
    print(f"🔐 {title}")
    print("=" * 60)


def print_step(step_num, description):
    """Print formatted step"""
    print(f"\n📋 Step {step_num}: {description}")
    print("-" * 40)


def execute_sql(sql_command, description="SQL execution"):
    """Execute SQL command via Docker PostgreSQL"""
    try:
        process = subprocess.Popen(
            [
                "docker",
                "exec",
                "-i",
                "inspira-hrms-db",
                "psql",
                "-U",
                "postgres",
                "-d",
                "InspiraHRDB",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        stdout, stderr = process.communicate(input=sql_command)

        if process.returncode == 0:
            return True, stdout
        else:
            print(f"❌ {description} failed:")
            print(stderr)
            return False, stderr

    except Exception as e:
        print(f"❌ Error in {description}: {str(e)}")
        return False, str(e)


def check_existing_roles():
    """Check if roles already exist"""
    print_step(1, "Checking Existing Roles")

    sql = "SELECT COUNT(*) FROM roles;"
    success, output = execute_sql(sql, "Role count check")

    if success:
        # Extract count from output
        lines = output.strip().split("\n")
        for line in lines:
            if line.strip().isdigit():
                count = int(line.strip())
                if count > 0:
                    print(f"✅ {count} roles already exist")
                    return count
                break
        print("📝 No roles found, will create default roles")
        return 0
    else:
        print("❌ Failed to check existing roles")
        return -1


def create_default_roles():
    """Create default system roles"""
    print_step(2, "Creating Default System Roles")

    current_time = datetime.now().isoformat()

    default_roles = [
        {
            "id": str(uuid.uuid4()),
            "name": "super_admin",
            "display_name": "Super Administrator",
            "description": "Full system access with all permissions",
            "role_type": "SUPER_ADMIN",
            "is_active": True,
            "is_system_role": True,
        },
        {
            "id": str(uuid.uuid4()),
            "name": "admin",
            "display_name": "Administrator",
            "description": "System administrator with elevated permissions",
            "role_type": "ADMIN",
            "is_active": True,
            "is_system_role": True,
        },
        {
            "id": str(uuid.uuid4()),
            "name": "hr_manager",
            "display_name": "HR Manager",
            "description": "Human Resources manager with HR permissions",
            "role_type": "HR_MANAGER",
            "is_active": True,
            "is_system_role": True,
        },
        {
            "id": str(uuid.uuid4()),
            "name": "hr",
            "display_name": "HR User",
            "description": "Human Resources user with basic HR permissions",
            "role_type": "HR",
            "is_active": True,
            "is_system_role": True,
        },
        {
            "id": str(uuid.uuid4()),
            "name": "manager",
            "display_name": "Manager",
            "description": "Team or department manager",
            "role_type": "MANAGER",
            "is_active": True,
            "is_system_role": True,
        },
        {
            "id": str(uuid.uuid4()),
            "name": "employee",
            "display_name": "Employee",
            "description": "Standard employee with self-service permissions",
            "role_type": "EMPLOYEE",
            "is_active": True,
            "is_system_role": True,
        },
    ]

    sql_parts = []
    for role_data in default_roles:
        sql_parts.append(
            f"""
        INSERT INTO roles (
            id, name, display_name, description, role_type,
            is_active, is_system_role, created_at, updated_at
        ) VALUES (
            '{role_data["id"]}', '{role_data["name"]}', '{role_data["display_name"]}',
            '{role_data["description"]}', '{role_data["role_type"]}',
            {role_data["is_active"]}, {role_data["is_system_role"]},
            '{current_time}', '{current_time}'
        );"""
        )

    sql_command = "\n".join(sql_parts)

    success, output = execute_sql(sql_command, "Role creation")

    if success:
        print(f"✅ Created {len(default_roles)} default system roles")
        for role in default_roles:
            print(f"   - {role['display_name']} ({role['role_type']})")
        return True
    else:
        return False


def check_existing_permissions():
    """Check if permissions already exist"""
    print_step(3, "Checking Existing Permissions")

    sql = "SELECT COUNT(*) FROM permissions;"
    success, output = execute_sql(sql, "Permission count check")

    if success:
        # Extract count from output
        lines = output.strip().split("\n")
        for line in lines:
            if line.strip().isdigit():
                count = int(line.strip())
                if count > 0:
                    print(f"✅ {count} permissions already exist")
                    return count
                break
        print("📝 No permissions found, will create default permissions")
        return 0
    else:
        print("❌ Failed to check existing permissions")
        return -1


def create_default_permissions():
    """Create default system permissions"""
    print_step(4, "Creating Default System Permissions")

    current_time = datetime.now().isoformat()

    # Define comprehensive permissions
    permissions_data = [
        # Employee Management Permissions
        {
            "name": "employee_read_self",
            "display_name": "Read Own Profile",
            "description": "View own employee profile",
            "module": "employee",
            "action": "READ",
            "scope": "SELF",
        },
        {
            "name": "employee_write_self",
            "display_name": "Update Own Profile",
            "description": "Update own employee profile",
            "module": "employee",
            "action": "READ_WRITE",
            "scope": "SELF",
        },
        {
            "name": "employee_read_team",
            "display_name": "Read Team Employees",
            "description": "View team member profiles",
            "module": "employee",
            "action": "READ",
            "scope": "TEAM",
        },
        {
            "name": "employee_read_department",
            "display_name": "Read Department Employees",
            "description": "View department employee profiles",
            "module": "employee",
            "action": "READ",
            "scope": "DEPARTMENT",
        },
        {
            "name": "employee_read_organization",
            "display_name": "Read All Employees",
            "description": "View all employee records",
            "module": "employee",
            "action": "READ",
            "scope": "ORGANIZATION",
        },
        {
            "name": "employee_write_organization",
            "display_name": "Manage All Employees",
            "description": "Create, update employee records",
            "module": "employee",
            "action": "READ_WRITE",
            "scope": "ORGANIZATION",
        },
        {
            "name": "employee_delete_organization",
            "display_name": "Delete Employees",
            "description": "Delete employee records",
            "module": "employee",
            "action": "DELETE",
            "scope": "ORGANIZATION",
        },
        # Leave Management Permissions
        {
            "name": "leaves_read_self",
            "display_name": "View Own Leaves",
            "description": "View own leave requests",
            "module": "leaves",
            "action": "READ",
            "scope": "SELF",
        },
        {
            "name": "leaves_write_self",
            "display_name": "Manage Own Leaves",
            "description": "Create and manage own leave requests",
            "module": "leaves",
            "action": "READ_WRITE",
            "scope": "SELF",
        },
        {
            "name": "leaves_read_team",
            "display_name": "View Team Leaves",
            "description": "View team member leave requests",
            "module": "leaves",
            "action": "READ",
            "scope": "TEAM",
        },
        {
            "name": "leaves_approve_team",
            "display_name": "Approve Team Leaves",
            "description": "Approve team member leave requests",
            "module": "leaves",
            "action": "APPROVE",
            "scope": "TEAM",
        },
        {
            "name": "leaves_read_department",
            "display_name": "View Department Leaves",
            "description": "View department leave requests",
            "module": "leaves",
            "action": "READ",
            "scope": "DEPARTMENT",
        },
        {
            "name": "leaves_approve_department",
            "display_name": "Approve Department Leaves",
            "description": "Approve department leave requests",
            "module": "leaves",
            "action": "APPROVE",
            "scope": "DEPARTMENT",
        },
        {
            "name": "leaves_read_organization",
            "display_name": "View All Leaves",
            "description": "View all leave requests",
            "module": "leaves",
            "action": "READ",
            "scope": "ORGANIZATION",
        },
        {
            "name": "leaves_approve_organization",
            "display_name": "Approve All Leaves",
            "description": "Approve any leave request",
            "module": "leaves",
            "action": "APPROVE",
            "scope": "ORGANIZATION",
        },
        # Punch/Attendance Permissions
        {
            "name": "punch_read_self",
            "display_name": "View Own Attendance",
            "description": "View own punch records",
            "module": "punch",
            "action": "READ",
            "scope": "SELF",
        },
        {
            "name": "punch_write_self",
            "display_name": "Manage Own Attendance",
            "description": "Punch in/out for self",
            "module": "punch",
            "action": "READ_WRITE",
            "scope": "SELF",
        },
        {
            "name": "punch_read_team",
            "display_name": "View Team Attendance",
            "description": "View team attendance records",
            "module": "punch",
            "action": "READ",
            "scope": "TEAM",
        },
        {
            "name": "punch_read_department",
            "display_name": "View Department Attendance",
            "description": "View department attendance records",
            "module": "punch",
            "action": "READ",
            "scope": "DEPARTMENT",
        },
        {
            "name": "punch_read_organization",
            "display_name": "View All Attendance",
            "description": "View all attendance records",
            "module": "punch",
            "action": "READ",
            "scope": "ORGANIZATION",
        },
        # Shift Management Permissions
        {
            "name": "shift_read_self",
            "display_name": "View Own Shifts",
            "description": "View own shift assignments",
            "module": "shift",
            "action": "READ",
            "scope": "SELF",
        },
        {
            "name": "shift_read_team",
            "display_name": "View Team Shifts",
            "description": "View team shift assignments",
            "module": "shift",
            "action": "READ",
            "scope": "TEAM",
        },
        {
            "name": "shift_write_team",
            "display_name": "Manage Team Shifts",
            "description": "Assign shifts to team members",
            "module": "shift",
            "action": "READ_WRITE",
            "scope": "TEAM",
        },
        {
            "name": "shift_read_department",
            "display_name": "View Department Shifts",
            "description": "View department shift assignments",
            "module": "shift",
            "action": "READ",
            "scope": "DEPARTMENT",
        },
        {
            "name": "shift_write_department",
            "display_name": "Manage Department Shifts",
            "description": "Assign shifts in department",
            "module": "shift",
            "action": "READ_WRITE",
            "scope": "DEPARTMENT",
        },
        {
            "name": "shift_read_organization",
            "display_name": "View All Shifts",
            "description": "View all shift assignments",
            "module": "shift",
            "action": "READ",
            "scope": "ORGANIZATION",
        },
        {
            "name": "shift_write_organization",
            "display_name": "Manage All Shifts",
            "description": "Assign any shifts",
            "module": "shift",
            "action": "READ_WRITE",
            "scope": "ORGANIZATION",
        },
        # Reports Permissions
        {
            "name": "reports_read_team",
            "display_name": "View Team Reports",
            "description": "View team reports",
            "module": "reports",
            "action": "READ",
            "scope": "TEAM",
        },
        {
            "name": "reports_read_department",
            "display_name": "View Department Reports",
            "description": "View department reports",
            "module": "reports",
            "action": "READ",
            "scope": "DEPARTMENT",
        },
        {
            "name": "reports_read_organization",
            "display_name": "View All Reports",
            "description": "View all system reports",
            "module": "reports",
            "action": "READ",
            "scope": "ORGANIZATION",
        },
        # System Administration
        {
            "name": "settings_read_organization",
            "display_name": "View System Settings",
            "description": "View system configuration",
            "module": "settings",
            "action": "READ",
            "scope": "ORGANIZATION",
        },
        {
            "name": "settings_admin_organization",
            "display_name": "System Administration",
            "description": "Full system administration access",
            "module": "settings",
            "action": "ADMIN",
            "scope": "ORGANIZATION",
        },
    ]

    sql_parts = []
    for perm_data in permissions_data:
        perm_id = str(uuid.uuid4())
        sql_parts.append(
            f"""
        INSERT INTO permissions (
            id, name, display_name, description, module, action, scope,
            resource_type, resource_id, is_system_permission, is_active, created_at, updated_at
        ) VALUES (
            '{perm_id}', '{perm_data["name"]}', '{perm_data["display_name"]}',
            '{perm_data["description"]}', '{perm_data["module"]}', '{perm_data["action"]}', '{perm_data["scope"]}',
            NULL, NULL, true, true, '{current_time}', '{current_time}'
        );"""
        )

    sql_command = "\n".join(sql_parts)

    success, output = execute_sql(sql_command, "Permissions creation")

    if success:
        print(f"✅ Created {len(permissions_data)} system permissions")
        print("📋 Permission categories:")
        modules = set(p["module"] for p in permissions_data)
        for module in sorted(modules):
            module_perms = [p for p in permissions_data if p["module"] == module]
            print(f"   - {module.title()}: {len(module_perms)} permissions")
        return True
    else:
        return False


def assign_permissions_to_roles():
    """Assign permissions to roles"""
    print_step(5, "Assigning Permissions to Roles")

    current_time = datetime.now().isoformat()

    # Define role-permission mappings
    role_permissions = {
        "super_admin": ["*"],  # All permissions
        "admin": [
            "employee_read_organization",
            "employee_write_organization",
            "leaves_read_organization",
            "leaves_approve_organization",
            "punch_read_organization",
            "shift_read_organization",
            "shift_write_organization",
            "reports_read_organization",
            "settings_read_organization",
        ],
        "hr_manager": [
            "employee_read_organization",
            "employee_write_organization",
            "leaves_read_organization",
            "leaves_approve_organization",
            "punch_read_organization",
            "shift_read_organization",
            "shift_write_organization",
            "reports_read_organization",
        ],
        "hr": [
            "employee_read_organization",
            "leaves_read_organization",
            "punch_read_organization",
            "shift_read_organization",
            "reports_read_department",
        ],
        "manager": [
            "employee_read_department",
            "leaves_read_department",
            "leaves_approve_department",
            "punch_read_department",
            "shift_read_department",
            "shift_write_department",
            "reports_read_department",
        ],
        "employee": [
            "employee_read_self",
            "employee_write_self",
            "leaves_read_self",
            "leaves_write_self",
            "punch_read_self",
            "punch_write_self",
            "shift_read_self",
        ],
    }

    total_assignments = 0

    for role_name, permission_names in role_permissions.items():
        print(f"🔗 Assigning permissions to {role_name}...")

        if permission_names == ["*"]:
            # Super admin gets all permissions
            sql = f"""
            INSERT INTO role_permissions (id, role_id, permission_id, is_granted, is_active, is_inherited, created_at, updated_at)
            SELECT
                gen_random_uuid(),
                r.id,
                p.id,
                true,
                true,
                false,
                '{current_time}',
                '{current_time}'
            FROM roles r
            CROSS JOIN permissions p
            WHERE r.name = '{role_name}'
            AND NOT EXISTS (
                SELECT 1 FROM role_permissions rp
                WHERE rp.role_id = r.id AND rp.permission_id = p.id
            );
            """

            success, output = execute_sql(sql, f"Super admin permission assignment")
            if success:
                # Count how many were inserted
                lines = output.strip().split("\n")
                for line in lines:
                    if "INSERT" in line and line.split()[1].isdigit():
                        count = int(line.split()[1])
                        total_assignments += count
                        print(f"   ✅ Assigned all {count} permissions to {role_name}")
                        break

        else:
            # Specific permissions for other roles
            permission_list = "', '".join(permission_names)
            sql = f"""
            INSERT INTO role_permissions (id, role_id, permission_id, is_granted, is_active, is_inherited, created_at, updated_at)
            SELECT
                gen_random_uuid(),
                r.id,
                p.id,
                true,
                true,
                false,
                '{current_time}',
                '{current_time}'
            FROM roles r
            JOIN permissions p ON p.name IN ('{permission_list}')
            WHERE r.name = '{role_name}'
            AND NOT EXISTS (
                SELECT 1 FROM role_permissions rp
                WHERE rp.role_id = r.id AND rp.permission_id = p.id
            );
            """

            success, output = execute_sql(sql, f"{role_name} permission assignment")
            if success:
                # Count how many were inserted
                lines = output.strip().split("\n")
                for line in lines:
                    if "INSERT" in line and line.split()[1].isdigit():
                        count = int(line.split()[1])
                        total_assignments += count
                        print(f"   ✅ Assigned {count} permissions to {role_name}")
                        break

    print(f"✅ Created {total_assignments} role-permission assignments")
    return True


def verify_setup():
    """Verify roles and permissions setup"""
    print_step(6, "Verifying Setup")

    # Check roles
    sql = """
    SELECT name, display_name, role_type
    FROM roles
    ORDER BY
        CASE role_type
            WHEN 'SUPER_ADMIN' THEN 1
            WHEN 'ADMIN' THEN 2
            WHEN 'HR_MANAGER' THEN 3
            WHEN 'HR' THEN 4
            WHEN 'MANAGER' THEN 5
            WHEN 'EMPLOYEE' THEN 6
            ELSE 7
        END;
    """

    success, output = execute_sql(sql, "Roles verification")
    if success:
        print("✅ Created Roles:")
        lines = output.strip().split("\n")
        for line in lines:
            if "|" in line and not line.startswith("-") and "name" not in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 3:
                    print(f"   - {parts[1]} ({parts[2]})")

    # Check permission counts by module
    sql = """
    SELECT module, COUNT(*) as count
    FROM permissions
    GROUP BY module
    ORDER BY module;
    """

    success, output = execute_sql(sql, "Permissions verification")
    if success:
        print("\n✅ Created Permissions by Module:")
        lines = output.strip().split("\n")
        for line in lines:
            if "|" in line and not line.startswith("-") and "module" not in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 2:
                    print(f"   - {parts[0].title()}: {parts[1]} permissions")

    # Check role-permission assignments
    sql = """
    SELECT r.display_name, COUNT(rp.id) as permission_count
    FROM roles r
    LEFT JOIN role_permissions rp ON r.id = rp.role_id
    GROUP BY r.id, r.display_name, r.role_type
    ORDER BY
        CASE r.role_type
            WHEN 'SUPER_ADMIN' THEN 1
            WHEN 'ADMIN' THEN 2
            WHEN 'HR_MANAGER' THEN 3
            WHEN 'HR' THEN 4
            WHEN 'MANAGER' THEN 5
            WHEN 'EMPLOYEE' THEN 6
            ELSE 7
        END;
    """

    success, output = execute_sql(sql, "Role assignments verification")
    if success:
        print("\n✅ Role-Permission Assignments:")
        lines = output.strip().split("\n")
        for line in lines:
            if "|" in line and not line.startswith("-") and "display_name" not in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 2:
                    print(f"   - {parts[0]}: {parts[1]} permissions")

    return True


def main():
    """Main execution function"""
    print_header("HRMS Roles and Permissions Setup")
    print("This script sets up default roles and permissions for the HRMS system.")

    try:
        # Step 1: Check existing roles
        role_count = check_existing_roles()
        if role_count == -1:
            return False

        # Step 2: Create roles if needed
        if role_count == 0:
            if not create_default_roles():
                return False
        else:
            print("⏭️  Skipping role creation (roles already exist)")

        # Step 3: Check existing permissions
        perm_count = check_existing_permissions()
        if perm_count == -1:
            return False

        # Step 4: Create permissions if needed
        if perm_count == 0:
            if not create_default_permissions():
                return False
        else:
            print("⏭️  Skipping permission creation (permissions already exist)")

        # Step 5: Assign permissions to roles
        if not assign_permissions_to_roles():
            return False

        # Step 6: Verify setup
        if not verify_setup():
            return False

        print_header("🎉 Setup Complete!")
        print("Roles and permissions have been successfully set up!")
        print()
        print("📊 Summary:")
        print("   ✅ Default system roles created")
        print("   ✅ Comprehensive permissions created")
        print("   ✅ Role-permission assignments configured")
        print()
        print("🚀 Your HRMS system is now ready with proper role-based access control!")
        print("💡 Admin users can now manage permissions through the admin interface")

        return True

    except KeyboardInterrupt:
        print("\n⚠️  Setup interrupted by user")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
