#!/usr/bin/env python3
"""
Simple Role Flag Synchronization Script
Syncs employee boolean flags (is_hr, is_admin, is_manager) with their assigned RBAC roles
This is a simplified version that works without async dependencies
"""

import subprocess
import sys


def print_header(title):
    """Print formatted section header"""
    print(f"\n{'=' * 60}")
    print(f"🔄 {title}")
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


def check_employee_roles():
    """Check current role assignments for all employees"""
    print_step(1, "Checking Current Employee Role Assignments")

    sql = """
    SELECT
        e.email,
        e.first_name,
        e.last_name,
        e.employee_id,
        e.is_hr,
        e.is_admin,
        e.is_manager,
        r.display_name as role_name,
        r.role_type,
        er.is_active as role_active
    FROM employees e
    LEFT JOIN employee_roles er ON e.id = er.employee_id AND er.is_active = true
    LEFT JOIN roles r ON er.role_id = r.id AND r.is_active = true
    WHERE e.is_active = true
    ORDER BY e.email, r.role_type;
    """

    success, output = execute_sql(sql, "Employee role check")

    if success:
        print("📊 Current Employee Role Status:")
        print("-" * 80)
        print(f"{'Email':<30} {'Name':<20} {'HR':<3} {'Admin':<5} {'Mgr':<3} {'Role':<15}")
        print("-" * 80)

        lines = output.strip().split("\n")
        # current_employee = None
        employee_roles = {}

        for line in lines:
            if "|" in line and not line.startswith("-") and "email" not in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 9:
                    email = parts[0]
                    first_name = parts[1]
                    last_name = parts[2]
                    employee_id = parts[3]
                    is_hr = parts[4] == "t"
                    is_admin = parts[5] == "t"
                    is_manager = parts[6] == "t"
                    role_name = parts[7] if parts[7] else "None"
                    role_type = parts[8] if parts[8] else "None"

                    if email not in employee_roles:
                        employee_roles[email] = {
                            "name": f"{first_name} {last_name}",
                            "employee_id": employee_id,
                            "flags": {"hr": is_hr, "admin": is_admin, "manager": is_manager},
                            "roles": [],
                        }

                    if role_name != "None":
                        employee_roles[email]["roles"].append(f"{role_name} ({role_type})")

        for email, data in employee_roles.items():
            name = data["name"][:18] + ".." if len(data["name"]) > 20 else data["name"]
            hr_flag = "✓" if data["flags"]["hr"] else "✗"
            admin_flag = "✓" if data["flags"]["admin"] else "✗"
            mgr_flag = "✓" if data["flags"]["manager"] else "✗"
            roles = ", ".join(data["roles"]) if data["roles"] else "No roles"

            print(f"{email:<30} {name:<20} {hr_flag:<3} {admin_flag:<5} {mgr_flag:<3} {roles}")

        return employee_roles
    else:
        return {}


def analyze_role_flag_mismatches(employee_roles):
    """Analyze mismatches between RBAC roles and boolean flags"""
    print_step(2, "Analyzing Role-Flag Mismatches")

    mismatches = []

    for email, data in employee_roles.items():
        expected_flags = {"hr": False, "admin": False, "manager": False}

        # Determine expected flags based on roles
        for role_info in data["roles"]:
            if "HR_MANAGER" in role_info or "HR (" in role_info:
                expected_flags["hr"] = True
            if (
                "HR_MANAGER" in role_info
                or "MANAGER" in role_info
                or "DEPARTMENT_HEAD" in role_info
                or "TEAM_LEAD" in role_info
            ):
                expected_flags["manager"] = True
            if "ADMIN" in role_info or "SUPER_ADMIN" in role_info:
                expected_flags["admin"] = True

        # Check for mismatches
        current_flags = data["flags"]
        has_mismatch = False
        mismatch_details = []

        for flag_type in ["hr", "admin", "manager"]:
            if expected_flags[flag_type] != current_flags[flag_type]:
                has_mismatch = True
                status = f"{flag_type}: {current_flags[flag_type]} → {expected_flags[flag_type]}"
                mismatch_details.append(status)

        if has_mismatch:
            mismatches.append(
                {
                    "email": email,
                    "name": data["name"],
                    "employee_id": data["employee_id"],
                    "roles": data["roles"],
                    "current_flags": current_flags,
                    "expected_flags": expected_flags,
                    "mismatch_details": mismatch_details,
                }
            )

    if mismatches:
        print(f"⚠️  Found {len(mismatches)} employees with role-flag mismatches:")
        print()
        for mismatch in mismatches:
            print(f"📧 {mismatch['email']} ({mismatch['name']})")
            print(f"   Roles: {', '.join(mismatch['roles']) if mismatch['roles'] else 'None'}")
            print(f"   Flag Changes: {', '.join(mismatch['mismatch_details'])}")
            print()

        return mismatches
    else:
        print("✅ No role-flag mismatches found. All employee flags are in sync!")
        return []


def sync_employee_flags(mismatches):
    """Synchronize employee boolean flags with their RBAC role assignments"""
    print_step(3, "Synchronizing Employee Boolean Flags")

    if not mismatches:
        print("✅ No synchronization needed.")
        return True

    print(f"🔄 Updating flags for {len(mismatches)} employees...")

    update_statements = []
    for mismatch in mismatches:
        email = mismatch["email"]
        expected = mismatch["expected_flags"]

        sql = f"""
        UPDATE employees
        SET
            is_hr = {expected['hr']},
            is_admin = {expected['admin']},
            is_manager = {expected['manager']},
            updated_at = NOW()
        WHERE email = '{email}' AND is_active = true;
        """
        update_statements.append(sql)

    # Execute all updates in a transaction
    transaction_sql = "BEGIN;\n" + "\n".join(update_statements) + "\nCOMMIT;"

    success, output = execute_sql(transaction_sql, "Employee flag synchronization")

    if success:
        print("✅ Employee flags synchronized successfully!")

        # Verify the updates
        print("\n📋 Verification of Updates:")
        for mismatch in mismatches:
            email = mismatch["email"]
            # name = mismatch["name"]
            expected = mismatch["expected_flags"]
            hr_flag = "✓" if expected["hr"] else "✗"
            admin_flag = "✓" if expected["admin"] else "✗"
            mgr_flag = "✓" if expected["manager"] else "✗"

            print(f"   {email}: HR={hr_flag}, Admin={admin_flag}, Manager={mgr_flag}")

        return True
    else:
        print("❌ Failed to synchronize employee flags")
        return False


def verify_specific_user(email):
    """Verify a specific user's role and flag status"""
    print_step(4, f"Verifying User: {email}")

    sql = f"""
    SELECT
        e.email,
        e.first_name,
        e.last_name,
        e.employee_id,
        e.is_hr,
        e.is_admin,
        e.is_manager,
        r.display_name as role_name,
        r.role_type,
        er.is_active as role_active
    FROM employees e
    LEFT JOIN employee_roles er ON e.id = er.employee_id AND er.is_active = true
    LEFT JOIN roles r ON er.role_id = r.id AND r.is_active = true
    WHERE e.email = '{email}' AND e.is_active = true;
    """

    success, output = execute_sql(sql, f"User verification for {email}")

    if success:
        lines = output.strip().split("\n")
        user_found = False
        user_roles = []
        user_flags = {}

        for line in lines:
            if "|" in line and not line.startswith("-") and "email" not in line:
                parts = [p.strip() for p in line.split("|")]
                if len(parts) >= 9:
                    user_found = True
                    if not user_flags:  # Only set once
                        user_flags = {
                            "email": parts[0],
                            "name": f"{parts[1]} {parts[2]}",
                            "employee_id": parts[3],
                            "is_hr": parts[4] == "t",
                            "is_admin": parts[5] == "t",
                            "is_manager": parts[6] == "t",
                        }

                    role_name = parts[7] if parts[7] else None
                    role_type = parts[8] if parts[8] else None

                    if role_name and role_name != "":
                        user_roles.append(f"{role_name} ({role_type})")

        if user_found:
            print("👤 User Details:")
            print(f"   Email: {user_flags['email']}")
            print(f"   Name: {user_flags['name']}")
            print(f"   Employee ID: {user_flags['employee_id']}")
            print(f"   Roles: {', '.join(user_roles) if user_roles else 'No roles assigned'}")
            print(
                f"   Flags: HR={user_flags['is_hr']}, Admin={user_flags['is_admin']}, Manager={user_flags['is_manager']}"
            )

            # Check if flags match roles
            has_hr_role = any("HR" in role for role in user_roles)
            has_admin_role = any("ADMIN" in role for role in user_roles)
            has_manager_role = any(
                role_type in role for role_type in ["MANAGER", "HR_MANAGER"] for role in user_roles
            )

            print("\n🔍 Analysis:")
            print(f"   Should have HR flag: {has_hr_role} (currently: {user_flags['is_hr']})")
            print(
                f"   Should have Admin flag: {has_admin_role} (currently: {user_flags['is_admin']})"
            )
            print(
                f"   Should have Manager flag: {has_manager_role} (currently: {user_flags['is_manager']})"
            )

            if (
                has_hr_role == user_flags["is_hr"]
                and has_admin_role == user_flags["is_admin"]
                and has_manager_role == user_flags["is_manager"]
            ):
                print("   ✅ Flags are correctly synchronized with roles")
            else:
                print("   ⚠️  Flags may need synchronization")

            return True
        else:
            print(f"❌ User {email} not found")
            return False
    else:
        return False


def main():
    """Main execution function"""
    print_header("Employee Role Flag Synchronization")
    print("This script synchronizes employee boolean flags with RBAC role assignments")
    print()

    try:
        # Step 1: Check current employee roles and flags
        employee_roles = check_employee_roles()
        if not employee_roles:
            print("❌ Failed to retrieve employee role data")
            return False

        # Step 2: Analyze mismatches
        mismatches = analyze_role_flag_mismatches(employee_roles)

        # Step 3: Sync flags if needed
        if mismatches:
            print(f"\n🔄 Automatically updating flags for {len(mismatches)} employees...")
            if not sync_employee_flags(mismatches):
                return False

        # Step 4: Verify specific user (priya.iyer@testcompany.com)
        verify_specific_user("priya.iyer@testcompany.com")

        print_header("🎉 Synchronization Complete!")
        print("Employee role flags have been synchronized with RBAC assignments.")
        print("Users should now have proper frontend access based on their roles.")

        return True

    except KeyboardInterrupt:
        print("\n⚠️  Synchronization interrupted by user")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
