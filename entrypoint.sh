#!/bin/bash

# Production Docker Entrypoint with Vault Integration
# This script loads secrets from Vault and starts the application

set -e

# Colors for logging
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info() {
    echo -e "${BLUE}[$(date +'%Y-%m-%d %H:%M:%S')] ℹ️  $1${NC}"
}

log_success() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] ✅ $1${NC}"
}

log_warning() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] ⚠️  $1${NC}"
}

log_error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ❌ $1${NC}"
}

# Default values
VAULT_ADDR="${VAULT_ADDR:-https://127.0.0.1:8200}"
VAULT_SECRET_PATH="${VAULT_SECRET_PATH:-secret/oneinspira/backend-UAT}"
ENVIRONMENT="${ENVIRONMENT:-UAT}"

log_info "Starting OneInspira Backend (${ENVIRONMENT})"
log_info "Vault Address: ${VAULT_ADDR}"
log_info "Secret Path: ${VAULT_SECRET_PATH}"

# Function to load secrets from Vault
load_vault_secrets() {
    if [[ -z "${VAULT_TOKEN}" ]]; then
        log_warning "VAULT_TOKEN not provided, skipping Vault integration"
        return 0
    fi

    log_info "Loading secrets from HashiCorp Vault..."

    # Add /app/bin to PATH for vault CLI
    export PATH="/app/bin:$PATH"

    # Install vault CLI if not present
    if ! command -v vault &> /dev/null; then
        log_info "Installing Vault CLI..."

        VAULT_VERSION="1.15.6"
        VAULT_URL="https://releases.hashicorp.com/vault/${VAULT_VERSION}/vault_${VAULT_VERSION}_linux_amd64.zip"

        cd /tmp
        curl -sL "${VAULT_URL}" -o vault.zip
        unzip -q vault.zip
        chmod +x vault
        mkdir -p /app/bin
        mv vault /app/bin/
        export PATH="/app/bin:$PATH"
        rm vault.zip

        log_success "Vault CLI installed successfully"
    fi

    # Configure Vault
    export VAULT_ADDR
    export VAULT_TOKEN
    export VAULT_SKIP_VERIFY=true

    # Test connection
    if ! vault token lookup >/dev/null 2>&1; then
        log_error "Failed to authenticate with Vault"
        return 1
    fi

    log_success "Vault authentication successful"

    # Fetch secrets
    log_info "Fetching secrets from ${VAULT_SECRET_PATH}"

    SECRETS_JSON=$(vault kv get -format=json "${VAULT_SECRET_PATH}" 2>/dev/null)
    if [[ $? -ne 0 ]]; then
        log_error "Failed to fetch secrets from Vault"
        return 1
    fi

    # Export environment variables
    echo "$SECRETS_JSON" | jq -r '.data.data | to_entries[] | "export \(.key)=\"\(.value)\""' > /tmp/vault_secrets.env

    if [[ -s /tmp/vault_secrets.env ]]; then
        # Source and then explicitly export all variables
        source /tmp/vault_secrets.env
        
        # Ensure all variables are exported for child processes
        while IFS='=' read -r key value; do
            if [[ -n "$key" && -n "$value" ]]; then
                export "$key"="$value"
            fi
        done < <(echo "$SECRETS_JSON" | jq -r '.data.data | to_entries[] | "\(.key)=\(.value)"')
        
        rm -f /tmp/vault_secrets.env
        log_success "Successfully loaded and exported secrets from Vault"

        # Verify critical variables
        local critical_vars=("DATABASE_URL" "SECRET_KEY" "REDIS_URL")
        for var in "${critical_vars[@]}"; do
            if [[ -n "${!var}" ]]; then
                log_info "✓ ${var} is configured"
            else
                log_warning "⚠ ${var} is not set"
            fi
        done
    else
        log_warning "No secrets found in Vault path ${VAULT_SECRET_PATH}"
    fi
}

# Function to wait for dependencies
wait_for_services() {
    log_info "Waiting for dependencies..."

    # Wait for PostgreSQL
    if [[ -n "${DATABASE_URL}" ]]; then
        log_info "Waiting for PostgreSQL..."
        until pg_isready -h postgres-prod -p 5432 -U postgres >/dev/null 2>&1; do
            log_info "PostgreSQL is unavailable - sleeping"
            sleep 2
        done
        log_success "PostgreSQL is ready"
    fi

    # Wait for Redis
    if [[ -n "${REDIS_URL}" ]]; then
        log_info "Waiting for Redis..."
        until nc -z redis-prod 6379 >/dev/null 2>&1; do
            log_info "Redis is unavailable - sleeping"
            sleep 2
        done
        log_success "Redis is ready"
    fi
}

# Function to setup development environment
setup_dev_environment() {
    log_info "Setting up development environment..."

    if python scripts/setup_dev_environment.py --silent; then
        log_success "Development environment setup completed"
    else
        log_warning "Development environment setup failed, continuing anyway"
    fi
}

# Function to run database migrations
run_migrations() {
    log_info "Running database migrations..."

    if uv run alembic upgrade head; then
        log_success "Database migrations completed"
    else
        log_error "Database migrations failed"
        return 1
    fi
}

# Function to start the application
start_application() {
    log_info "Starting application..."

    # Set default values
    HOST="${HOST:-0.0.0.0}"
    PORT="${PORT:-8000}"
    WORKERS="${WORKERS:-4}"
    LOG_LEVEL="${LOG_LEVEL:-info}"
    LOG_LEVEL=$(echo "${LOG_LEVEL}" | tr '[:upper:]' '[:lower:]')

    if [[ "${ENVIRONMENT}" == "production" ]]; then
        log_info "Starting production server with ${WORKERS} workers"
        exec uv run gunicorn src.main:app \
            --worker-class uvicorn.workers.UvicornWorker \
            --workers "${WORKERS}" \
            --bind "${HOST}:${PORT}" \
            --timeout "${WORKER_TIMEOUT:-120}" \
            --keep-alive "${KEEP_ALIVE:-5}" \
            --max-requests 1000 \
            --max-requests-jitter 100 \
            --preload \
            --access-logfile - \
            --error-logfile - \
            --log-level "${LOG_LEVEL}"
    else
        log_info "Starting development server"
        exec uv run uvicorn src.main:app \
            --host "${HOST}" \
            --port "${PORT}" \
            --log-level "${LOG_LEVEL}" \
            ${RELOAD:+--reload}
    fi
}

# Main execution flow
main() {
    # Load secrets from Vault
    if ! load_vault_secrets; then
        log_error "Failed to load Vault secrets"
        exit 1
    fi

    # Wait for dependencies
    wait_for_services

    # Skip development environment setup for containers
    # setup_dev_environment is not needed in containerized environments

    # Skip database migrations for containers
    # Database should already be set up
    log_info "Skipping database migrations (RUN_MIGRATIONS=false for containers)"

    # Start the application
    start_application
}

# Signal handling
trap 'log_info "Received shutdown signal, gracefully stopping..."; exit 0' SIGTERM SIGINT

# Execute main function
main "$@"
