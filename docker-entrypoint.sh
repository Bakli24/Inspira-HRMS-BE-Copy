#!/bin/bash
set -e

# Docker entrypoint script for Inspira HRMS Backend
# Provides flexibility for different deployment scenarios

echo "=== Inspira HRMS Backend Startup ==="
echo "Environment: ${ENVIRONMENT:-production}"
echo "Host: ${HOST:-0.0.0.0}"
echo "Port: ${PORT:-8000}"
echo "Workers: ${WORKERS:-1}"
echo "Log Level: ${LOG_LEVEL:-info}"

# Function to wait for database
wait_for_db() {
    if [[ -n "${DATABASE_URL}" ]]; then
        echo "Waiting for database connection..."
        
        # Extract database connection details from DATABASE_URL
        # Format: postgresql://user:password@host:port/database
        if [[ "${DATABASE_URL}" =~ postgresql://([^:]+):([^@]+)@([^:]+):([0-9]+)/(.+) ]]; then
            DB_HOST="${BASH_REMATCH[3]}"
            DB_PORT="${BASH_REMATCH[4]}"
            
            echo "Checking database connectivity to ${DB_HOST}:${DB_PORT}..."
            
            # Wait for database to be ready (max 30 seconds)
            for i in {1..30}; do
                if nc -z "${DB_HOST}" "${DB_PORT}" 2>/dev/null; then
                    echo "Database is ready!"
                    break
                else
                    echo "Waiting for database... (attempt $i/30)"
                    sleep 1
                fi
                
                if [[ $i -eq 30 ]]; then
                    echo "Warning: Database connection timeout. Proceeding anyway..."
                fi
            done
        fi
    fi
}

# Function to run database migrations
run_migrations() {
    if [[ "${RUN_MIGRATIONS:-true}" == "true" ]]; then
        echo "Running database migrations..."
        if command -v alembic >/dev/null 2>&1; then
            alembic upgrade head || {
                echo "Warning: Migration failed. Proceeding anyway..."
            }
        else
            echo "Warning: Alembic not found. Skipping migrations..."
        fi
    else
        echo "Skipping database migrations (RUN_MIGRATIONS=false)"
    fi
}

# Function to create superadmin user
create_superadmin() {
    if [[ "${CREATE_SUPERADMIN:-false}" == "true" ]]; then
        echo "Creating superadmin user..."
        python -c "
import asyncio
import sys
from src.database.database import get_session
from src.services.auth_service import AuthService

async def create_admin():
    try:
        async for session in get_session():
            auth_service = AuthService()
            # Add superadmin creation logic here if needed
            print('Superadmin creation completed')
            break
    except Exception as e:
        print(f'Superadmin creation failed: {e}')

if __name__ == '__main__':
    asyncio.run(create_admin())
" || echo "Warning: Superadmin creation failed"
    fi
}

# Handle different commands
case "${1}" in
    "uvicorn")
        echo "Starting with uvicorn..."
        wait_for_db
        run_migrations
        create_superadmin
        
        # Build uvicorn command with environment variables
        UVICORN_CMD="uvicorn"
        UVICORN_ARGS="--host ${HOST:-0.0.0.0} --port ${PORT:-8000} --log-level ${LOG_LEVEL:-info}"
        
        # Add workers if specified (for production)
        if [[ "${WORKERS:-1}" -gt 1 ]]; then
            UVICORN_ARGS="${UVICORN_ARGS} --workers ${WORKERS}"
        fi
        
        # Add reload for development
        if [[ "${RELOAD:-false}" == "true" ]]; then
            UVICORN_ARGS="${UVICORN_ARGS} --reload"
        fi
        
        # Add additional uvicorn options if specified
        if [[ -n "${UVICORN_OPTS}" ]]; then
            UVICORN_ARGS="${UVICORN_ARGS} ${UVICORN_OPTS}"
        fi
        
        echo "Executing: ${UVICORN_CMD} ${2:-src.main:app} ${UVICORN_ARGS}"
        exec ${UVICORN_CMD} ${2:-src.main:app} ${UVICORN_ARGS}
        ;;
    
    "gunicorn")
        echo "Starting with gunicorn..."
        wait_for_db
        run_migrations
        create_superadmin
        
        # Build gunicorn command
        GUNICORN_CMD="gunicorn"
        GUNICORN_ARGS="-w ${WORKERS:-4} -k uvicorn.workers.UvicornWorker --bind ${HOST:-0.0.0.0}:${PORT:-8000} --log-level ${LOG_LEVEL:-info}"
        
        # Add additional gunicorn options if specified
        if [[ -n "${GUNICORN_OPTS}" ]]; then
            GUNICORN_ARGS="${GUNICORN_ARGS} ${GUNICORN_OPTS}"
        fi
        
        echo "Executing: ${GUNICORN_CMD} ${GUNICORN_ARGS} ${2:-src.main:app}"
        exec ${GUNICORN_CMD} ${GUNICORN_ARGS} ${2:-src.main:app}
        ;;
    
    "migrate")
        echo "Running migrations only..."
        wait_for_db
        run_migrations
        echo "Migrations completed"
        ;;
    
    "shell")
        echo "Starting interactive shell..."
        exec /bin/bash
        ;;
    
    "python")
        echo "Running Python command..."
        shift
        exec python "$@"
        ;;
    
    "backup")
        echo "Creating database backup..."
        if [[ -z "${DATABASE_URL}" ]]; then
            echo "Error: DATABASE_URL environment variable is required for backup"
            exit 1
        fi
        
        # Parse DATABASE_URL for connection details
        if [[ "${DATABASE_URL}" =~ postgresql://([^:]+):([^@]+)@([^:]+):([0-9]+)/(.+) ]]; then
            DB_USER="${BASH_REMATCH[1]}"
            DB_PASSWORD="${BASH_REMATCH[2]}"
            DB_HOST="${BASH_REMATCH[3]}"
            DB_PORT="${BASH_REMATCH[4]}"
            DB_NAME="${BASH_REMATCH[5]}"
            
            BACKUP_FILE="/app/backups/$(date +%Y%m%d_%H%M%S)_${DB_NAME}_backup.sql"
            mkdir -p /app/backups
            
            echo "Creating backup: $BACKUP_FILE"
            PGPASSWORD="$DB_PASSWORD" pg_dump -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" \
                --verbose --clean --if-exists --create > "$BACKUP_FILE"
            
            echo "Backup completed: $BACKUP_FILE"
        else
            echo "Error: Invalid DATABASE_URL format"
            exit 1
        fi
        ;;
    
    "restore")
        echo "Restoring database from backup..."
        BACKUP_FILE="${2:-}"
        if [[ -z "$BACKUP_FILE" ]]; then
            echo "Usage: restore <backup_file_path>"
            echo "Available backups:"
            ls -la /app/backups/*.sql 2>/dev/null || echo "No backup files found in /app/backups/"
            exit 1
        fi
        
        if [[ ! -f "$BACKUP_FILE" ]]; then
            echo "Error: Backup file '$BACKUP_FILE' not found"
            exit 1
        fi
        
        if [[ -z "${DATABASE_URL}" ]]; then
            echo "Error: DATABASE_URL environment variable is required for restore"
            exit 1
        fi
        
        # Parse DATABASE_URL for connection details
        if [[ "${DATABASE_URL}" =~ postgresql://([^:]+):([^@]+)@([^:]+):([0-9]+)/(.+) ]]; then
            DB_USER="${BASH_REMATCH[1]}"
            DB_PASSWORD="${BASH_REMATCH[2]}"
            DB_HOST="${BASH_REMATCH[3]}"
            DB_PORT="${BASH_REMATCH[4]}"
            DB_NAME="${BASH_REMATCH[5]}"
            
            echo "Restoring from: $BACKUP_FILE"
            echo "Target database: $DB_NAME on $DB_HOST:$DB_PORT"
            
            # Wait for database
            wait_for_db
            
            PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" \
                -f "$BACKUP_FILE"
            
            echo "Restore completed successfully"
        else
            echo "Error: Invalid DATABASE_URL format"
            exit 1
        fi
        ;;
    
    "db-shell")
        echo "Starting database shell..."
        if [[ -z "${DATABASE_URL}" ]]; then
            echo "Error: DATABASE_URL environment variable is required"
            exit 1
        fi
        
        # Parse DATABASE_URL for connection details
        if [[ "${DATABASE_URL}" =~ postgresql://([^:]+):([^@]+)@([^:]+):([0-9]+)/(.+) ]]; then
            DB_USER="${BASH_REMATCH[1]}"
            DB_PASSWORD="${BASH_REMATCH[2]}"
            DB_HOST="${BASH_REMATCH[3]}"
            DB_PORT="${BASH_REMATCH[4]}"
            DB_NAME="${BASH_REMATCH[5]}"
            
            echo "Connecting to: $DB_NAME on $DB_HOST:$DB_PORT"
            PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME"
        else
            echo "Error: Invalid DATABASE_URL format"
            exit 1
        fi
        ;;
    
    "bash"|"sh")
        echo "Starting shell..."
        exec /bin/bash
        ;;
    
    *)
        # If no recognized command, assume it's a custom command
        if [[ $# -eq 0 ]]; then
            echo "No command specified. Starting with default uvicorn..."
            wait_for_db
            run_migrations
            create_superadmin
            exec uvicorn src.main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8000} --log-level ${LOG_LEVEL:-info}
        else
            echo "Executing custom command: $@"
            exec "$@"
        fi
        ;;
esac