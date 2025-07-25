# HRMS User Management Scripts

This directory contains utility scripts for managing users in the HRMS system.

## Scripts Available

### 1. `set_user_password.py`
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

### 2. `user_management.py`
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