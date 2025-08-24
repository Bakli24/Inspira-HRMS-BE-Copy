#!/bin/bash

# Vault Runner Script
# Loads secrets from HashiCorp Vault and executes specified commands
# Usage: ./vault-runner.sh <command> [args...]
# Example: ./vault-runner.sh python scripts/oracle_dumps/01_dump_countries.py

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

# Default Vault configuration
VAULT_ADDR="${VAULT_ADDR:-https://vault-server:8200/}"
VAULT_SECRET_PATH="${VAULT_SECRET_PATH:-secret/oneinspira/backend-UAT}"

# Function to load secrets from Vault
load_vault_secrets() {
    if [[ -z "${VAULT_TOKEN}" ]]; then
        log_error "VAULT_TOKEN not provided. Please set VAULT_TOKEN environment variable."
        log_info "Example: VAULT_TOKEN=your_token ./vault-runner.sh python script.py"
        exit 1
    fi

    log_info "Loading secrets from HashiCorp Vault..."
    log_info "Vault Address: ${VAULT_ADDR}"
    log_info "Secret Path: ${VAULT_SECRET_PATH}"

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
        log_error "Please check your VAULT_TOKEN and ensure Vault server is accessible"
        exit 1
    fi

    log_success "Vault authentication successful"

    # Fetch secrets
    log_info "Fetching secrets from ${VAULT_SECRET_PATH}"

    SECRETS_JSON=$(vault kv get -format=json "${VAULT_SECRET_PATH}" 2>/dev/null)
    if [[ $? -ne 0 ]]; then
        log_error "Failed to fetch secrets from Vault"
        log_error "Please check the secret path: ${VAULT_SECRET_PATH}"
        exit 1
    fi

    # Export environment variables
    log_info "Exporting environment variables..."
    
    # Create temporary file with export statements
    echo "$SECRETS_JSON" | jq -r '.data.data | to_entries[] | "export \(.key)=\"\(.value)\""' > /tmp/vault_secrets.env

    if [[ -s /tmp/vault_secrets.env ]]; then
        # Source the variables into current shell
        source /tmp/vault_secrets.env
        
        # Ensure all variables are exported for child processes
        while IFS='=' read -r key value; do
            if [[ -n "$key" && -n "$value" ]]; then
                export "$key"="$value"
            fi
        done < <(echo "$SECRETS_JSON" | jq -r '.data.data | to_entries[] | "\(.key)=\(.value)"')
        
        rm -f /tmp/vault_secrets.env
        log_success "Successfully loaded and exported secrets from Vault"

        # Show summary of loaded variables (without values for security)
        SECRET_COUNT=$(echo "$SECRETS_JSON" | jq -r '.data.data | length')
        log_info "Loaded ${SECRET_COUNT} environment variables from Vault"
        
        # Verify critical variables are present
        local critical_vars=("DATABASE_URL" "SECRET_KEY" "ORACLE_USERNAME" "ORACLE_PASSWORD")
        for var in "${critical_vars[@]}"; do
            if [[ -n "${!var}" ]]; then
                log_info "✓ ${var} is loaded"
            else
                log_warning "⚠ ${var} is not set"
            fi
        done
    else
        log_warning "No secrets found in Vault path ${VAULT_SECRET_PATH}"
        exit 1
    fi
}

# Function to execute the specified command
execute_command() {
    if [[ $# -eq 0 ]]; then
        log_error "No command specified"
        log_info "Usage: $0 <command> [args...]"
        log_info "Examples:"
        log_info "  $0 python scripts/setup_dev_environment.py"
        log_info "  $0 python scripts/oracle_dumps/01_dump_countries.py"
        log_info "  $0 uv run python scripts/oracle_dumps/02_dump_locations.py"
        exit 1
    fi

    log_info "Executing command: $*"
    log_info "Working directory: $(pwd)"
    
    # Execute the command with all environment variables
    exec "$@"
}

# Main execution
main() {
    log_info "🚀 Vault Runner - Loading secrets and executing command"
    
    # Load secrets from Vault
    load_vault_secrets
    
    # Execute the specified command
    execute_command "$@"
}

# Check if running in Docker container
if [[ ! -f /.dockerenv ]]; then
    log_warning "Not running in Docker container. Make sure Vault is accessible."
fi

# Execute main function with all arguments
main "$@"