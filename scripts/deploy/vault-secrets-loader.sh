#!/bin/bash

# Vault Secrets Loader for Production Deployment
# This script fetches secrets from HashiCorp Vault and exports them as environment variables

set -e

# Vault configuration
VAULT_ADDR="${VAULT_ADDR:-http://127.0.0.1:18200}"
VAULT_TOKEN="${VAULT_TOKEN:-}"
VAULT_SECRET_PATH="${VAULT_SECRET_PATH:-/secrets/UAT-backend}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

log_success() {
    echo -e "${GREEN}✅ $1${NC}"
}

log_warning() {
    echo -e "${YELLOW}⚠️  $1${NC}"
}

log_error() {
    echo -e "${RED}❌ $1${NC}"
}

# Validate required environment variables
if [[ -z "${VAULT_TOKEN}" ]]; then
    log_error "VAULT_TOKEN is required but not set"
    echo "Usage: VAULT_TOKEN=your-token $0"
    exit 1
fi

# Check if vault CLI is available
if ! command -v vault &> /dev/null; then
    log_warning "Vault CLI not found. Installing vault CLI..."
    
    # Install vault CLI (for Debian/Ubuntu)
    if command -v apt-get &> /dev/null; then
        curl -fsSL https://apt.releases.hashicorp.com/gpg | sudo apt-key add -
        sudo apt-add-repository "deb [arch=amd64] https://apt.releases.hashicorp.com $(lsb_release -cs) main"
        sudo apt-get update && sudo apt-get install vault
    else
        log_error "Please install vault CLI manually: https://www.vaultproject.io/downloads"
        exit 1
    fi
fi

# Configure vault
export VAULT_ADDR
export VAULT_TOKEN

log_info "Connecting to Vault at ${VAULT_ADDR}"

# Test vault connectivity
if ! vault auth -method=token token="${VAULT_TOKEN}" >/dev/null 2>&1; then
    log_error "Failed to authenticate with Vault"
    exit 1
fi

log_success "Vault authentication successful"

# Fetch secrets from vault
log_info "Fetching secrets from path: ${VAULT_SECRET_PATH}"

# Read secrets and export them as environment variables
SECRET_JSON=$(vault kv get -format=json "${VAULT_SECRET_PATH}" 2>/dev/null)

if [[ $? -ne 0 ]]; then
    log_error "Failed to fetch secrets from ${VAULT_SECRET_PATH}"
    exit 1
fi

# Parse JSON and export environment variables
echo "$SECRET_JSON" | jq -r '.data.data | to_entries[] | "export \(.key)=\"\(.value)\""' > /tmp/vault_secrets.env

if [[ $? -ne 0 ]]; then
    log_error "Failed to parse secrets JSON"
    exit 1
fi

# Source the environment variables
source /tmp/vault_secrets.env

# Clean up temporary file
rm -f /tmp/vault_secrets.env

log_success "Successfully loaded secrets from Vault"

# Verify critical environment variables are set
REQUIRED_VARS=(
    "DATABASE_URL"
    "SECRET_KEY"
    "REDIS_URL"
)

for var in "${REQUIRED_VARS[@]}"; do
    if [[ -z "${!var}" ]]; then
        log_warning "Required environment variable ${var} is not set"
    else
        log_info "${var} is configured"
    fi
done

log_success "Vault secrets loading completed"