# 🚀 Inspira HRMS Backend

> Modern, full-featured Human Resource Management System built with FastAPI, PostgreSQL, and enterprise-grade architecture.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15+-blue.svg)](https://postgresql.org)
[![License](https://img.shields.io/badge/License-Open%20Source-brightgreen.svg)](#license)

## ✨ Features

### 🏢 **Core HR Management**
- **Employee Self-Service Portal** - Profile management, attendance tracking
- **Role-Based Access Control (RBAC)** - Granular permissions system
- **Time & Attendance** - Punch in/out, shift scheduling, roster management
- **Organization Management** - Departments, locations, projects, grades
- **Leave Management** - Application, approval, and tracking system

### 🛠️ **Admin Portal**
- **Modern Dark Theme UI** - Professional admin interface
- **Real-time Dashboard** - System statistics and insights
- **User Management** - Employee profiles, roles, permissions
- **System Management** - Database operations, migrations, server controls
- **Audit Logging** - Complete activity tracking and compliance
- **File Management** - Excel upload, validation, and processing

### 🔧 **Developer Experience**
- **Interactive API Documentation** - Swagger UI and ReDoc
- **Development Server Management** - Kill/restart from admin portal
- **Comprehensive Testing** - Unit, integration, and end-to-end tests
- **Database Migrations** - Alembic-powered schema versioning
- **Docker Support** - Containerized development and deployment

### 🔒 **Security & Compliance**
- **JWT Authentication** - Secure token-based authentication
- **Password Security** - Bcrypt hashing with salt
- **API Security** - CORS, input validation, SQL injection prevention
- **Audit Trail** - Complete system activity logging

## 🚀 Quick Start

### One-Command Setup
```bash
python scripts/setup_dev_environment.py
```

### Manual Setup
```bash
# 1. Clone repository
git clone <repository-url>
cd Inspira-HRMS-BE

# 2. Configure environment
cp .env.example .env  # Edit with your settings

# 3. Install dependencies
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# 4. Setup database
python scripts/setup_dev_environment.py

# 5. Start development server
./scripts/start_dev.sh
```

### Access Points
- **🌐 API**: http://localhost:8000
- **📚 API Docs**: http://localhost:8000/docs
- **🔧 Admin Portal**: http://localhost:8000/admin
  - **Login**: admin@inspira.com / admin123

## 📁 Project Structure

### **Root Directory**
```
Inspira-HRMS-BE/
├── 📄 README.md                    # This file - project overview
├── 📄 DEVELOPMENT_SETUP.md         # Comprehensive setup guide
├── 📄 pyproject.toml               # Python dependencies and tools config
├── 📄 uv.lock                      # Locked dependency versions
├── 📄 alembic.ini                  # Database migration configuration
├── 📄 docker-compose.yml           # Multi-service Docker setup
├── 📄 Dockerfile                   # Container build instructions
└── 📄 .env                         # Environment variables (create from example)
```

### **🐍 Source Code (`src/`)**
*Core application source code - the heart of the HRMS system*

```
src/
├── 📄 main.py                      # FastAPI application entry point
├── 📁 api/                         # API layer - REST endpoints
│   ├── 📄 employees.py             # Employee management endpoints  
│   └── 📁 v1/                      # API version 1
│       ├── 📁 endpoints/            # Individual API endpoint modules
│       │   ├── 📄 auth.py           # Authentication (login, logout, refresh)
│       │   ├── 📄 users.py          # User management operations
│       │   ├── 📄 rbac.py           # Role and permission management
│       │   ├── 📄 roster.py         # Shift roster and scheduling
│       │   ├── 📄 punch.py          # Time tracking (punch in/out)
│       │   ├── 📄 leave.py          # Leave management system
│       │   └── 📄 dev_tools.py      # Development utilities API
│       └── 📁 dependencies/         # FastAPI dependency injection
│           ├── 📄 auth.py           # Authentication dependencies
│           └── 📄 rbac.py           # Permission checking dependencies
├── 📁 core/                        # Core application configuration
│   ├── 📄 config.py                # Settings and environment management
│   ├── 📄 security.py              # JWT, password hashing, encryption
│   ├── 📄 enums.py                 # System-wide enumerations
│   └── 📄 logging_config.py        # Structured logging configuration
├── 📁 db/                          # Database configuration and utilities
│   ├── 📄 database.py              # SQLAlchemy engine and session setup
│   ├── 📄 session.py               # Test database session management
│   └── 📄 seeders.py               # Database seeding utilities
├── 📁 models/                      # SQLAlchemy database models
│   ├── 📄 employee.py              # Employee data and authentication
│   ├── 📄 rbac.py                  # Roles, permissions, assignments
│   ├── 📄 country.py               # Country reference data
│   ├── 📄 location.py              # Office locations and work sites
│   ├── 📄 project.py               # Project and department management
│   ├── 📄 grade.py                 # Employee grades/levels
│   ├── 📄 shift.py                 # Work shifts and scheduling
│   ├── 📄 roster.py                # Roster submissions and processing
│   ├── 📄 punch.py                 # Time tracking records
│   ├── 📄 leave.py                 # Leave applications and approvals
│   └── 📄 file_upload.py           # File upload tracking and metadata
├── 📁 schemas/                     # Pydantic request/response schemas
│   ├── 📄 rbac_schemas.py          # RBAC API data validation
│   ├── 📄 roster_schemas.py        # Roster management schemas
│   ├── 📄 punch_schemas.py         # Time tracking data schemas
│   └── 📄 leave_schemas.py         # Leave management schemas
├── 📁 services/                    # Business logic layer
│   ├── 📄 rbac_service.py          # Role and permission business logic
│   ├── 📄 roster_service.py        # Roster processing and validation
│   └── 📄 leave_service.py         # Leave workflow management
├── 📁 utils/                       # Utility functions and helpers
│   └── 📄 file_upload.py           # File processing and validation
└── 📁 admin/                       # Admin portal (Jinja2 templates)
    ├── 📄 routes.py                # Admin panel route handlers
    ├── 📁 templates/               # HTML templates for admin interface
    │   ├── 📄 base.html             # Base template with navigation
    │   ├── 📄 dashboard.html        # Admin dashboard with statistics
    │   ├── 📁 employees/            # Employee management pages
    │   ├── 📁 roles/                # Role and permission management
    │   ├── 📁 system/               # System management tools
    │   └── 📁 audit/                # Audit log viewing
    └── 📁 static/                  # CSS, JavaScript, images for admin
        ├── 📁 css/                  # Stylesheets (dark theme)
        └── 📁 js/                   # Client-side JavaScript
```

### **🗄️ Database (`alembic/`)**
*Database migration and schema management*

```
alembic/
├── 📄 env.py                       # Migration environment configuration
├── 📄 script.py.mako               # Migration script template
└── 📁 versions/                    # Database migration files
    └── 📄 001_initial_schema_creation.py  # Complete schema with all tables
```

### **🔧 Scripts (`scripts/`)**
*Development, deployment, and maintenance scripts*

```
scripts/
├── 📄 setup_dev_environment.py    # 🌟 One-command complete setup
├── 📄 start_dev.sh                # Start development server
├── 📄 run_tests.sh                # Execute test suite
├── 📄 create_admin.py              # Create admin users
├── 📄 create_superuser.py          # Create superuser accounts
├── 📄 user_management.py           # User account operations
├── 📄 set_user_password.py         # Password management utility
├── 📄 setup_db.py                  # Database setup and initialization
└── 📄 backup_database.py           # Database backup utility
```

### **🧪 Tests (`tests/`)**
*Comprehensive test suite for quality assurance*

```
tests/
├── 📄 conftest.py                  # Test configuration and fixtures
├── 📁 unit/                        # Unit tests for individual components
│   ├── 📄 test_config.py           # Configuration testing
│   ├── 📄 test_security.py         # Security function tests
│   └── 📄 test_main.py             # Application startup tests
├── 📁 integration/                 # API endpoint integration tests
│   └── 📄 test_api.py              # End-to-end API testing
├── 📁 fixtures/                    # Test data and utilities
└── 📄 test_employee_system.py      # Employee system integration tests
```

### **📊 Data Management (`data/`)**
*Data files, seeds, and development utilities*

```
data/
├── 📁 seeds/                       # Database seeding scripts
│   ├── 📄 countries_seed.py        # World countries reference data
│   ├── 📄 locations_seed.py        # Office locations setup
│   ├── 📄 departments_seed.py      # Organizational departments
│   ├── 📄 projects_seed.py         # Project setup and assignments
│   ├── 📄 rbac_seed.py             # Roles and permissions seeding
│   ├── 📄 shifts_seed.py           # Standard work shifts
│   ├── 📄 demo_users_seed.py       # Demo user accounts
│   └── 📁 scripts/                 # Seeding utilities and managers
├── 📁 backups/                     # Database backups (auto-generated)
├── 📁 uploads/                     # Development test files
└── 📁 migrations_backup/           # Historical migration files
```

### **🔗 Configuration (`config/`)**
*Configuration files and examples*

```
config/
├── 📄 alembic.ini                  # Alternative Alembic configuration
└── 📁 examples/                    # Configuration templates
    └── 📄 .env.example             # Environment variables template
```

### **💾 Media Storage (`media/`)**
*File uploads and media storage*

```
media/
├── 📁 uploads/                     # User uploaded files
├── 📁 temp/                        # Temporary file processing
└── 📁 shifts/                      # Shift schedule uploads
```

### **📝 Logs (`logs/`)**
*Application logging (auto-generated)*

```
logs/
├── 📄 hrms_all.log                 # All application events
├── 📄 hrms_errors.log              # Error-level events only
├── 📄 hrms_access.log              # API access logs
└── 📄 hrms_database.log            # Database operation logs
```

## 🛠️ Development

### Prerequisites
- **Python 3.11+** - [Download](https://python.org/downloads/)
- **PostgreSQL 15+** - [Download](https://postgresql.org/download/)
- **uv** - `curl -LsSf https://astral.sh/uv/install.sh | sh`

### Environment Setup
```bash
# Create environment file
cp .env.example .env

# Edit .env with your configuration:
# - DATABASE_URL: PostgreSQL connection string
# - SECRET_KEY: JWT signing secret (generate with: python -c "import secrets; print(secrets.token_urlsafe(32))")
# - SUPERADMIN credentials for initial admin user

# Install dependencies
uv sync

# Run automated setup
python scripts/setup_dev_environment.py
```

### Common Development Tasks
```bash
# 🚀 Start development server
./scripts/start_dev.sh

# 🧪 Run tests
uv run pytest                        # All tests
uv run pytest --cov=src              # With coverage
uv run pytest tests/unit/            # Unit tests only

# 🔍 Code quality
uv run ruff check src                 # Linting
uv run black src                      # Formatting

# 🗄️ Database operations
uv run alembic revision --autogenerate -m "Description"  # New migration
uv run alembic upgrade head           # Apply migrations
uv run alembic downgrade -1           # Rollback one migration

# 👤 User management
uv run python scripts/create_admin.py                    # Create admin
uv run python scripts/user_management.py --help         # User operations
```

## 🔗 API Endpoints

### Authentication
- `POST /api/v1/auth/login` - User login with JWT tokens
- `POST /api/v1/auth/logout` - Session termination
- `POST /api/v1/auth/refresh` - Token refresh
- `GET /api/v1/auth/me` - Current user profile

### Employee Management
- `GET /api/v1/employees` - List employees with filtering
- `GET /api/v1/employees/{id}` - Employee details
- `GET /api/v1/employees/search/{query}` - Search employees
- `GET /api/v1/employees/reference/*` - Reference data

### RBAC System
- `GET /api/v1/rbac/roles` - Role management
- `GET /api/v1/rbac/permissions` - Permission catalog
- `POST /api/v1/rbac/roles/{role_id}/permissions/{permission_id}` - Assign permissions

### Time & Attendance
- `POST /api/v1/punch/in` - Clock in with location
- `POST /api/v1/punch/out` - Clock out
- `GET /api/v1/punch/status` - Current punch status

### Roster Management
- `POST /api/v1/roster/validate` - Validate roster data
- `POST /api/v1/roster/map-shifts` - Assign shifts to employees
- `GET /api/v1/roster/validation-schema` - Validation rules

## 🐳 Docker Deployment

### Development
```bash
# Start all services (app, database, redis)
docker-compose up -d

# View logs
docker-compose logs -f app

# Access shell
docker-compose exec app bash
```

### Production
```bash
# Build production image
docker build -t inspira-hrms-backend .

# Run with environment variables
docker run -d \
  -p 8000:8000 \
  -e DATABASE_URL=your_database_url \
  -e SECRET_KEY=your_secret_key \
  inspira-hrms-backend
```

## 🔒 Security Features

### Authentication & Authorization
- **JWT Tokens**: Secure, stateless authentication
- **Role-Based Access Control**: Granular permission system
- **Password Security**: Bcrypt hashing with salt
- **Session Management**: Secure token lifecycle

### API Security
- **CORS Configuration**: Controlled cross-origin access
- **Input Validation**: Pydantic schema validation
- **SQL Injection Prevention**: SQLAlchemy ORM protection
- **File Upload Security**: Type and size validation

### Audit & Compliance
- **Complete Audit Trail**: All system activities logged
- **User Action Tracking**: Who did what, when, and where
- **IP Address Logging**: Request origin tracking
- **Admin Activity Monitoring**: Administrative action oversight

## 📊 System Architecture

### Technology Stack
- **Backend Framework**: FastAPI 0.104+ (Python 3.11+)
- **Database**: PostgreSQL 15+ with SQLAlchemy 2.0+ ORM
- **Authentication**: JWT with python-jose and bcrypt
- **Task Queue**: Celery with Redis (for background jobs)
- **Testing**: pytest with asyncio and comprehensive coverage
- **Package Management**: uv (modern Python dependency management)
- **Containerization**: Docker with multi-stage builds

### Design Patterns
- **Clean Architecture**: Separation of concerns with clear layers
- **Repository Pattern**: Data access abstraction
- **Dependency Injection**: FastAPI's built-in DI system
- **Schema Validation**: Pydantic for data integrity
- **Async/Await**: Full asynchronous request handling

## 📚 Documentation

For detailed information, see:
- **[DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md)** - Complete setup guide
- **[API Documentation](http://localhost:8000/docs)** - Interactive API explorer (when running)
- **Admin Portal** - http://localhost:8000/admin (comprehensive system management)

## 🔮 Upcoming Features

### **Enhanced Database & Performance**
- **🔄 Automatic Audit Logging**: SQLAlchemy event listeners for automatic audit trail generation
  - No more manual audit log creation in every script
  - Database-level triggers for comprehensive activity tracking
  - ORM event listeners for seamless integration
- **🏊 PostgreSQL Connection Pooling**: PgBouncer/PgPool integration
  - Enhanced database performance and connection management
  - Load balancing across database replicas
  - Connection pooling optimization for high-traffic scenarios

### **Advanced Features** 
- **📊 Real-time Analytics Dashboard**: Live metrics and reporting
- **🔔 Notification System**: Email, SMS, and in-app notifications
- **📱 Mobile API**: Native mobile app support endpoints
- **🌐 Multi-tenant Architecture**: Support for multiple organizations
- **🤖 AI-powered Insights**: Predictive analytics for HR decisions

### **Infrastructure Improvements**
- **☁️ Cloud Deployment**: AWS/GCP/Azure deployment templates
- **🔍 Observability**: OpenTelemetry integration with monitoring
- **🛡️ Advanced Security**: OAuth2, SAML SSO, and security hardening
- **⚡ Caching**: Redis-based caching for improved performance

## 🤝 Contributing

1. **Fork the repository** and create a feature branch
2. **Follow the project structure** - keep core code in appropriate directories
3. **Write tests** for new functionality
4. **Update documentation** when adding features
5. **Run quality checks** before submitting:
   ```bash
   uv run ruff check src && uv run black src && uv run pytest
   ```

## 📄 License

[Add your license information here]

## 🆘 Support & Help

- 📖 **Setup Issues**: See [DEVELOPMENT_SETUP.md](DEVELOPMENT_SETUP.md#troubleshooting)
- 🔧 **Admin Portal**: http://localhost:8000/admin for system management
- 📊 **API Testing**: http://localhost:8000/docs for interactive API exploration
- 🧪 **Run Tests**: `uv run pytest` to verify your setup

---

**🎉 Ready to build the future of HR management!** This system provides everything you need for a modern, scalable HRMS solution.