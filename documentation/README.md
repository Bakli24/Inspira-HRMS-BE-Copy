# Inspira HRMS Backend

A production-ready FastAPI backend for the Inspira Human Resource Management System.

## Features

- 🚀 **FastAPI** with Python 3.11+
- 📦 **uv** for fast package management
- 🐘 **PostgreSQL** with SQLAlchemy ORM
- 🔐 **JWT Authentication** with secure password hashing
- 🧪 **Test-Driven Development** with pytest
- 🐳 **Docker** containerization
- ⚡ **GitHub Actions** CI/CD pipeline
- 🔒 **Security scanning** with multiple tools
- 📊 **Code coverage** reporting
- 🎨 **Code formatting** with black and ruff

## Quick Start

### Using Docker (Recommended)

```bash
# Clone the repository
git clone <repository-url>
cd Inspira-HRMS-BE

# Start all services
docker-compose up -d

# View API documentation
open http://localhost:8000/docs
```

### Local Development

```bash
# Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv sync

# Copy environment file and configure
cp .env.example .env

# Start development server
./scripts/start_dev.sh
```

## Project Structure

```
src/
├── api/v1/              # API versioning
│   ├── endpoints/       # API route handlers
│   └── dependencies/    # FastAPI dependencies
├── core/               # Core functionality
├── db/                 # Database configuration
├── models/             # SQLAlchemy models
├── schemas/            # Pydantic schemas
├── services/           # Business logic
└── utils/              # Utility functions

tests/
├── unit/               # Unit tests
├── integration/        # Integration tests
└── fixtures/           # Test utilities
```

## API Documentation

Once the server is running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Testing

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=src

# Run specific test types
uv run pytest tests/unit/      # Unit tests only
uv run pytest tests/integration/  # Integration tests only

# Use the test script
./scripts/run_tests.sh
```

## Database

The project uses two PostgreSQL databases:
- `InspiraHRDB` - Main application database
- `InspiraHRDB-Test` - Isolated test database

### Migrations

```bash
# Create a new migration
uv run alembic revision --autogenerate -m "Description"

# Run migrations
uv run alembic upgrade head
```

## Code Quality

```bash
# Lint code
uv run ruff check src tests

# Format code
uv run black src tests

# Type checking
uv run mypy src
```

## CI/CD

The project includes GitHub Actions workflows for:
- **Continuous Integration**: Testing, linting, type checking
- **Security Scanning**: Vulnerability detection, SAST analysis
- **Docker Build**: Automated image building and pushing
- **Deployment**: Ready for production deployment

## Environment Variables

Copy `.env.example` to `.env` and configure:

```env
DATABASE_URL=postgresql://username:password@localhost:5432/InspiraHRDB
TEST_DATABASE_URL=postgresql://username:password@localhost:5432/InspiraHRDB-Test
SECRET_KEY=your-secret-key-here
DEBUG=False
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes following TDD practices
4. Ensure all tests pass
5. Submit a pull request

## License

[MIT License](LICENSE)

## Support

For questions and support, please refer to the project documentation or create an issue.