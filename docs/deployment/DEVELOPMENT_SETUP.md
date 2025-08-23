# Inspira HRMS - Development Setup Guide

Complete guide to set up the Inspira HRMS development environment from scratch. This system provides a modern HR management solution with employee self-service, admin portal, and comprehensive API.

## 🚀 Quick Start (One Command Setup)

If you want to get started immediately:

```bash
python scripts/setup_dev_environment.py
```

This single command will handle everything automatically. For detailed setup or troubleshooting, continue reading below.

## 📋 Prerequisites

Ensure you have these installed before starting:

### Required Software
- **Python 3.11+** - [Download here](https://www.python.org/downloads/)
- **PostgreSQL 15+** - [Download here](https://www.postgresql.org/download/)
- **uv** - Modern Python package manager
  ```bash
  # Install uv
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```

### Verify Installation
```bash
python --version    # Should show 3.11+
psql --version      # Should show PostgreSQL 15+
uv --version        # Should show uv version
```

## ⚙️ Environment Configuration

### 1. Create Environment File
```bash
# Copy the provided example (if available) or create new
cp .env.example .env  # OR create a new .env file
```

### 2. Configure Your .env File
Edit the `.env` file with your settings:

```bash
# Database Configuration (REQUIRED)
DATABASE_URL=postgresql://your_username:your_password@localhost:5432/InspiraHRDB
TEST_DATABASE_URL=postgresql://your_username:your_password@localhost:5432/InspiraHRDB-Test

# Security Configuration (REQUIRED)
SECRET_KEY=your-super-secure-secret-key-here-minimum-32-characters
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Application Settings
APP_NAME=Inspira HRMS Backend
APP_VERSION=0.1.0
ENVIRONMENT=development
DEBUG=False
LOG_LEVEL=INFO

# Superadmin Account (Optional - will prompt if not provided)
SUPERADMIN_EMAIL=admin@inspira.com
SUPERADMIN_PASSWORD=admin123
SUPERADMIN_FIRST_NAME=Super
SUPERADMIN_LAST_NAME=Admin

# CORS Configuration
ALLOWED_ORIGINS=["http://localhost:3000","http://localhost:5173"]

# Redis (Optional - for background tasks)
REDIS_URL=redis://localhost:6379/0
```

### 3. Generate Secret Key
If you need a secure secret key:
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## 🔧 What the Setup Script Does

The automated setup script (`scripts/setup_dev_environment.py`) performs these steps:

### 1. **✅ Prerequisites Check**
   - Verifies Python 3.11+, uv, and PostgreSQL are installed
   - Checks tool versions and availability
   - Validates system requirements

### 2. **✅ Environment Validation**
   - Validates `.env` file exists and is properly configured
   - Checks critical environment variables (DATABASE_URL, SECRET_KEY)
   - Provides helpful error messages for missing configuration

### 3. **✅ Database Connection & Setup**
   - Tests PostgreSQL server connectivity
   - Creates project database (`InspiraHRDB`) if it doesn't exist
   - Creates test database (`InspiraHRDB-Test`) for testing
   - Handles database creation permissions automatically

### 4. **✅ Dependencies Installation**
   - Installs Python packages using `uv sync`
   - Sets up virtual environment with all required dependencies
   - Handles dependency conflicts and updates

### 5. **✅ Database Schema Creation**
   - Runs Alembic migrations to create complete database schema
   - Sets up all tables, relationships, and constraints
   - Creates indexes and database enums

### 6. **✅ Default Roles & Permissions Setup**
   - Creates 6 default roles (Super Admin, Admin, HR Manager, HR, Manager, Employee)
   - Seeds 32 comprehensive system permissions
   - Establishes 68 role-permission assignments
   - Sets up complete RBAC (Role-Based Access Control) system

### 7. **✅ Superadmin Account Creation**
   - Creates superadmin user account with full system access
   - Uses environment variables or prompts for credentials
   - Assigns Super Admin role with all permissions

### 8. **✅ Setup Verification**
   - Tests application startup and configuration
   - Verifies database connectivity and schema
   - Confirms admin portal accessibility

## 🌟 After Setup - What You Get

Once setup is complete, you'll have a fully functional HRMS system with:

### 🖥️ **Development Server**
Start the development server:
```bash
# Using the convenient script
./scripts/start_dev.sh

# OR directly with uvicorn
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

**Server URLs:**
- **Main API**: http://localhost:8000
- **API Documentation (Swagger)**: http://localhost:8000/docs
- **API Documentation (ReDoc)**: http://localhost:8000/redoc
- **Admin Portal**: http://localhost:8000/admin

### 🔐 **Default Admin Access**
Login to the admin portal with:
- **URL**: http://localhost:8000/admin
- **Email**: admin@inspira.com (or your SUPERADMIN_EMAIL)
- **Password**: admin123 (or your SUPERADMIN_PASSWORD)

### 🛠️ **Admin Portal Features**
The admin portal provides:
- **Dashboard**: System overview and statistics
- **Employee Management**: View and manage all employees
- **Roles & Permissions**: RBAC system management
- **Organization Setup**: Departments, locations, projects
- **Shift Management**: Work schedules and rosters
- **System Tools**: Database, migrations, server management
- **Developer Tools**: API docs, JWT generator, server controls
- **Audit Logs**: Complete system activity tracking

### 🔧 **Development Server Management**
**New Feature**: Control your development server from the admin portal!
- Navigate to **Developer Tools > Server Management**
- **Kill Server**: Terminate the development server
- **Restart Server**: Gracefully restart with code changes
- **Safety**: Only works in development environment

### 🗄️ **Database Structure**
Your PostgreSQL databases will contain:
- **Complete RBAC system** (roles, permissions, assignments)
- **Employee management** (profiles, authentication, work details)
- **Organizational structure** (departments, locations, projects, grades)
- **Time tracking** (shifts, rosters, attendance)
- **Audit system** (complete activity logging)
- **File management** (upload tracking and validation)

## 🧪 **Development Commands**

### Testing
```bash
# Run all tests
uv run pytest

# Run tests with coverage report
uv run pytest --cov=src

# Run specific test file
uv run pytest tests/unit/test_auth.py

# Run integration tests only
uv run pytest tests/integration/
```

### Code Quality
```bash
# Check code style and errors
uv run ruff check src

# Auto-format code
uv run black src

# Type checking (if mypy is configured)
uv run mypy src

# Run all quality checks
uv run ruff check src && uv run black src
```

### Database Management
```bash
# Create new migration after model changes
uv run alembic revision --autogenerate -m "Add new feature"

# Apply pending migrations
uv run alembic upgrade head

# Rollback last migration
uv run alembic downgrade -1

# View migration history
uv run alembic history

# Reset database (CAUTION: deletes all data)
uv run python scripts/setup_db.py --reset
```

### Useful Development Scripts
```bash
# Create additional admin users
uv run python scripts/create_admin.py

# Create regular users
uv run python scripts/create_superuser.py

# Backup database
uv run python scripts/backup_database.py

# Manage user accounts
uv run python scripts/user_management.py
```

## 🔧 **Troubleshooting**

### Common Setup Issues

#### **❌ Database Connection Failed**
```bash
# Check if PostgreSQL is running
sudo systemctl status postgresql
# OR on macOS
brew services list | grep postgres

# Test connection manually
psql -h localhost -U your_username -d postgres

# Common fixes:
# 1. Start PostgreSQL service
sudo systemctl start postgresql

# 2. Create database user if needed
sudo -u postgres createuser --interactive your_username
```

#### **❌ Permission Denied Errors**
```bash
# Grant database creation permissions
sudo -u postgres psql
GRANT CREATEDB TO your_username;
ALTER USER your_username CREATEDB;
```

#### **❌ Dependencies Installation Failed**
```bash
# Update uv to latest version
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clear uv cache
uv cache clean

# Try installing with verbose output
uv sync --verbose
```

#### **❌ Migration Errors**
```bash
# Check current migration status
uv run alembic current

# View pending migrations
uv run alembic heads

# If migrations are broken, reset (CAUTION: loses data)
# 1. Drop and recreate database
dropdb InspiraHRDB
createdb InspiraHRDB

# 2. Run setup again
python scripts/setup_dev_environment.py
```

#### **❌ Admin Portal Access Issues**
- Verify server is running on http://localhost:8000
- Check admin portal at http://localhost:8000/admin
- Ensure superadmin account was created during setup
- Try default credentials: admin@inspira.com / admin123

#### **❌ Server Management Not Working**
- Ensure `ENVIRONMENT=development` in your `.env` file
- Server management only works in development mode for safety
- Check that you're logged in as an admin user

### Getting Help

1. **Check logs**: Look at the console output for detailed error messages
2. **Verify configuration**: Ensure your `.env` file matches the format above
3. **Test components**: Try manual steps to isolate the issue
4. **Fresh start**: If all else fails, delete the database and run setup again

## 🚀 **Manual Setup (If Automated Setup Fails)**

If the automated setup script doesn't work, follow these manual steps:

```bash
# 1. Install Python dependencies
uv sync

# 2. Create databases manually
createdb InspiraHRDB
createdb InspiraHRDB-Test

# 3. Run database migrations
uv run alembic upgrade head

# 4. Create superadmin user
uv run python scripts/create_superuser.py

# 5. Start the development server
uv run uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

## 📈 **Development Workflow**

### Daily Development Process
1. **Start your day**: 
   ```bash
   git pull                          # Get latest changes
   uv sync                          # Update dependencies
   uv run alembic upgrade head      # Apply new migrations
   ```

2. **Start development**:
   ```bash
   ./scripts/start_dev.sh           # Start the server
   ```

3. **Make changes and test**:
   ```bash
   uv run pytest                    # Run tests
   uv run ruff check src            # Check code quality
   ```

4. **Before committing**:
   ```bash
   uv run black src                 # Format code
   uv run ruff check src            # Final quality check
   git add . && git commit -m "Your changes"
   ```

### Working with Database Changes
1. **Modify models** in `src/models/`
2. **Generate migration**: `uv run alembic revision --autogenerate -m "Description"`
3. **Review migration** in `alembic/versions/`
4. **Apply migration**: `uv run alembic upgrade head`
5. **Test changes** with the admin portal or API

## 🐳 **Docker Development (Alternative)**

If you prefer Docker:

```bash
# Start all services (app, database, redis)
docker-compose up -d

# View application logs
docker-compose logs -f app

# Run tests in container
docker-compose exec app uv run pytest

# Access the application
# - API: http://localhost:8000
# - Admin Portal: http://localhost:8000/admin
```

## 🎯 **What's Next?**

After setup, explore these features:
1. **Admin Portal**: http://localhost:8000/admin - Full system management
2. **API Documentation**: http://localhost:8000/docs - Interactive API testing
3. **Employee Self-Service**: Build frontend using the API endpoints
4. **Custom Development**: Extend the system for your specific needs

---

**🎉 Congratulations!** You now have a fully functional HRMS development environment ready for customization and extension.