# HRMS Scripts Directory

This directory contains utility scripts for managing and maintaining the HRMS system.

## Directory Structure

- **Main Scripts** - Core administrative scripts
- **utilities/** - Data maintenance and utility scripts

## Main Scripts

### User Management

#### 1. `set_user_password.py`
Simple script for setting passwords for users.

**Usage:**
```bash
# Set password for a specific user
uv run python scripts/set_user_password.py pooja.agarwal@testcompany.com "Inspira@123"

# Batch mode - set multiple passwords at once
uv run python scripts/set_user_password.py --batch
```

**Features:**
- Sets password for existing users
- Creates new users if they don't exist
- Assigns default employee role to new users
- Supports batch processing

#### 2. `user_management.py`
Comprehensive user management script with multiple features.

**Usage:**
```bash
# Set password for existing user
uv run python scripts/user_management.py set-password --email user@example.com --password "NewPassword123"

# Create new user
uv run python scripts/user_management.py create-user --email newuser@example.com --first-name John --last-name Doe --role employee

# Reset password to default (Inspira@123)
uv run python scripts/user_management.py reset-password --email user@example.com

# List users in the system
uv run python scripts/user_management.py list-users --email dummy@example.com --limit 20

# Verify login credentials
uv run python scripts/user_management.py verify-login --email user@example.com --password "password123"

# Get user roles
uv run python scripts/user_management.py get-roles --email user@example.com
```

**Features:**
- Complete user lifecycle management
- Role assignment and verification
- Login credential testing
- User listing and filtering
- Comprehensive error handling

## Example: Setting up pooja.agarwal@testcompany.com

The user `pooja.agarwal@testcompany.com` has been set up with:
- **Email:** pooja.agarwal@testcompany.com
- **Password:** Inspira@123
- **Role:** Employee
- **Status:** Active

You can verify the setup:
```bash
uv run python scripts/user_management.py verify-login --email pooja.agarwal@testcompany.com --password "Inspira@123"
uv run python scripts/user_management.py get-roles --email pooja.agarwal@testcompany.com
```

## Security Notes

- All passwords are hashed using bcrypt with salt
- Default password is "Inspira@123" - change this for production use
- Scripts include validation and error handling
- Users are created as active by default

## Environment Requirements

- PostgreSQL database must be running
- Environment variables must be configured (.env file)
- Run scripts from the project root directory using `uv run`

## Utilities Directory

The `utilities/` folder contains specialized maintenance and data management scripts:

### Data Truncation Scripts
- `truncate_comp_off_records.py` - Clear comp-off balance records
- `truncate_punch_records.py` - Clear punch/attendance records
- `truncate_roster_data.py` - Clear roster/schedule data
- `truncate_roster_simple.py` - Simple roster data cleanup
- `truncate_notifications.py` - Clear notification records
- `truncate_regularization_requests.py` - Clear regularization requests
- `truncate_test_data.py` - Clear test data

### Data Generation & Processing
- `generate_attendance_from_punch.py` - Generate attendance records from punch data
- `populate_approval_workflows.py` - Set up approval workflow data
- `restore_compoff_balance.py` - Restore comp-off balance records

### Debugging & Analysis
- `debug_attendance_search.py` - Debug attendance search functionality
- `performance_benchmark.py` - Performance testing utilities

**Usage Example:**
```bash
# Clear test data
uv run python scripts/utilities/truncate_test_data.py

# Generate attendance from punch records
uv run python scripts/utilities/generate_attendance_from_punch.py
```