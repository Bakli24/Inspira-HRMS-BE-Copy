# Vault-Powered Admin Creation Script

This script creates a superadmin user for the HRMS system by fetching credentials from HashiCorp Vault, providing secure credential management for production environments.

## 🔐 Overview

The `create_admin_from_vault.py` script:
- Connects to HashiCorp Vault using a provided token
- Fetches admin credentials from a specified secret path
- Creates a superadmin user in the HRMS database
- Assigns appropriate roles and permissions

## 📋 Prerequisites

1. **HashiCorp Vault** running and accessible
2. **Vault Token** with read permissions for admin secrets
3. **HRMS Database** configured and accessible
4. **Python Dependencies** installed via `uv sync`

## 🔧 Setup Instructions

### 1. Prepare Vault Secrets

Store admin credentials in Vault at path `secret/data/hrms/admin`:

```bash
# Using Vault CLI
vault kv put secret/hrms/admin \
  email="admin@your-company.com" \
  password="your-secure-password" \
  first_name="Admin" \
  last_name="User" \
  username="admin"

# Using Vault API
curl -X POST \
  -H "X-Vault-Token: $VAULT_TOKEN" \
  -d '{
    "data": {
      "email": "admin@your-company.com",
      "password": "your-secure-password",
      "first_name": "Admin",
      "last_name": "User",
      "username": "admin"
    }
  }' \
  http://localhost:8200/v1/secret/data/hrms/admin
```

### 2. Set Environment Variables

```bash
export VAULT_ADDR="http://localhost:8200"
export VAULT_TOKEN="hrms-root-token-secure-2025"
export VAULT_SECRET_PATH="secret/data/hrms/admin"
```

### 3. Run the Script

```bash
# Method 1: Using command line argument
uv run python scripts/create_admin_from_vault.py hrms-root-token-secure-2025

# Method 2: Using environment variable
export VAULT_TOKEN="hrms-root-token-secure-2025"
uv run python scripts/create_admin_from_vault.py

# Method 3: Direct execution
./scripts/create_admin_from_vault.py hrms-root-token-secure-2025
```

## 📄 Required Vault Secret Fields

| Field | Required | Description | Example |
|-------|----------|-------------|---------|
| `email` | ✅ Yes | Admin email address | `admin@company.com` |
| `password` | ✅ Yes | Admin password | `SecurePass123!` |
| `first_name` | ❌ No | First name | `Admin` |
| `last_name` | ❌ No | Last name | `User` |
| `username` | ❌ No | Username (defaults to email prefix) | `admin` |

## 🔄 Script Workflow

1. **Vault Connection Test**: Verifies connectivity and authentication
2. **Credential Fetch**: Retrieves admin credentials from Vault
3. **Settings Load**: Loads HRMS application configuration
4. **User Creation**: Creates or updates the admin user
5. **Role Assignment**: Assigns SUPER_ADMIN role
6. **Verification**: Confirms successful creation

## 🛡️ Security Features

- **Token Masking**: Vault tokens are masked in console output
- **Password Hashing**: Passwords are securely hashed before storage
- **Field Validation**: Validates required credential fields
- **Error Handling**: Comprehensive error handling and logging
- **Connection Security**: Uses HTTPS for Vault communication (when configured)

## 🎯 Supported Vault Configurations

### KV Secrets Engine v2 (Default)
```
Path: secret/data/hrms/admin
Engine: KV v2
```

### KV Secrets Engine v1 (Fallback)
```
Path: secret/hrms/admin
Engine: KV v1
```

## 📊 Script Output Example

```
🔐 Vault-Powered Admin Creation Script
=====================================
🌐 Vault URL: http://localhost:8200
📁 Secret Path: secret/data/hrms/admin
🔑 Token: *********************-2025

============================================================
🔐 Testing Vault Connection
============================================================

📋 Step 1: Testing Vault Connection
----------------------------------------
✅ Vault connection successful
📊 Vault Version: 1.15.2
🔒 Vault Sealed: false

============================================================
🔐 Fetching Admin Credentials from Vault
============================================================

📋 Step 2: Fetching Admin Credentials from Vault
----------------------------------------
✅ Successfully fetched admin credentials from Vault
📄 Available credential fields: ['email', 'password', 'first_name', 'last_name']

============================================================
🔐 Loading Application Settings
============================================================

📋 Step 3: Loading Application Settings
----------------------------------------
✅ Application settings loaded successfully
📊 Database: localhost:5432

============================================================
🔐 Creating Admin User
============================================================

📋 Step 4: Creating Admin User
----------------------------------------
👤 Creating admin user: admin@company.com
✅ SUPER_ADMIN role assigned successfully
✅ Admin user created successfully!
📧 Email: admin@company.com
👤 Name: Admin User
🆔 User ID: 123e4567-e89b-12d3-a456-426614174000
🔑 Employee ID: EMP123E4567

============================================================
🔐 Verifying Admin Creation
============================================================

📋 Step 5: Verifying Admin Creation
----------------------------------------
✅ FastAPI application loads successfully
✅ Admin user 'admin@company.com' should be accessible

============================================================
🎉 Admin Creation Complete!
============================================================
Your superadmin user has been created successfully!
📧 Email: admin@company.com
👤 Name: Admin User

🚀 Next steps:
  1. Start your HRMS application
  2. Login with the admin credentials
  3. Configure additional users and permissions

✨ Happy administrating!
```

## 🚨 Troubleshooting

### Common Issues

1. **Vault Connection Failed**
   ```
   ❌ Failed to connect to Vault: Connection refused
   ```
   - Check if Vault is running
   - Verify VAULT_ADDR is correct
   - Ensure network connectivity

2. **Authentication Failed**
   ```
   ❌ Vault health check failed: HTTP 403
   ```
   - Verify vault token is valid
   - Check token permissions
   - Ensure token hasn't expired

3. **Secret Not Found**
   ```
   ❌ Failed to fetch credentials: HTTP 404
   ```
   - Verify secret path exists
   - Check KV engine version
   - Confirm secret was created properly

4. **Database Connection Failed**
   ```
   ❌ Error creating admin user: connection refused
   ```
   - Verify DATABASE_URL in .env
   - Check if database is running
   - Ensure database exists

5. **Missing Dependencies**
   ```
   ModuleNotFoundError: No module named 'httpx'
   ```
   - Run `uv sync` to install dependencies
   - Use `uv run` prefix for script execution

## 🔧 Configuration Options

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `VAULT_ADDR` | `http://localhost:8200` | Vault server URL |
| `VAULT_TOKEN` | - | Vault authentication token |
| `VAULT_SECRET_PATH` | `secret/data/hrms/admin` | Path to admin credentials |

### Script Behavior

- **Existing Users**: Updates password if user exists
- **Role Assignment**: Automatically assigns SUPER_ADMIN role
- **Database Transaction**: Uses atomic transactions for user creation
- **Error Recovery**: Continues operation if role assignment fails

## 📝 Best Practices

1. **Token Security**: Never commit vault tokens to version control
2. **Secret Rotation**: Regularly rotate vault tokens and admin passwords
3. **Access Control**: Use least-privilege principle for vault policies
4. **Monitoring**: Monitor vault access logs for security
5. **Backup**: Backup vault data and HRMS database regularly

## 🔗 Related Scripts

- `setup_dev_environment.py`: Full development environment setup
- `create_admin.py`: Manual admin creation (prompts for credentials)
- `create_superuser.py`: Alternative superuser creation method