#!/bin/bash

# Simple Production Deployment Script for Inspira HRMS Backend
# Uses curl for Vault API calls instead of CLI

set -e

# Configuration
VAULT_TOKEN="${VAULT_TOKEN:-hrms-root-token-secure-2025}"
VAULT_ADDR="${VAULT_ADDR:-http://127.0.0.1:18200}"
VAULT_SECRET_PATH="${VAULT_SECRET_PATH:-/secrets/UAT-backend}"
IMAGE_TAG="${IMAGE_TAG:-v22.08.25}"
COMPOSE_FILE="docker-compose.production.yml"

# Colors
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

# Function to test Vault connection
test_vault_connection() {
    log_info "Testing Vault connection..."
    
    # Test vault auth with curl
    local auth_response=$(curl -s -w "%{http_code}" -X POST \
        -H "X-Vault-Token: ${VAULT_TOKEN}" \
        "${VAULT_ADDR}/v1/auth/token/lookup-self" \
        -o /tmp/vault_auth_test.json)
    
    if [[ "$auth_response" == "200" ]]; then
        log_success "Vault authentication successful"
        return 0
    else
        log_warning "Vault authentication failed (HTTP $auth_response)"
        return 1
    fi
}

# Function to fetch secrets from Vault
fetch_vault_secrets() {
    log_info "Fetching secrets from Vault..."
    
    # Try to fetch secrets using curl
    local secret_response=$(curl -s -w "%{http_code}" \
        -H "X-Vault-Token: ${VAULT_TOKEN}" \
        "${VAULT_ADDR}/v1${VAULT_SECRET_PATH}" \
        -o /tmp/vault_secrets.json)
    
    if [[ "$secret_response" == "200" ]]; then
        log_success "Successfully fetched secrets from Vault"
        
        # Parse secrets and create environment variables
        if command -v jq &> /dev/null; then
            jq -r '.data.data | to_entries[] | "\(.key)=\(.value)"' /tmp/vault_secrets.json > .env.vault
            log_success "Secrets parsed successfully"
        else
            log_warning "jq not available, using basic parsing"
            # Basic parsing without jq
            grep -o '"[^"]*":"[^"]*"' /tmp/vault_secrets.json | sed 's/"//g' | sed 's/:/=/' > .env.vault
        fi
        
        return 0
    else
        log_warning "Failed to fetch secrets from Vault (HTTP $secret_response)"
        return 1
    fi
}

# Function to create environment file
create_env_file() {
    log_info "Creating environment file..."
    
    cat > .env.production <<EOF
# Production Environment Configuration
COMPOSE_PROJECT_NAME=inspira-hrms-prod
COMPOSE_FILE=${COMPOSE_FILE}

# Vault Configuration
VAULT_ADDR=${VAULT_ADDR}
VAULT_TOKEN=${VAULT_TOKEN}
VAULT_SECRET_PATH=${VAULT_SECRET_PATH}

# Application Settings
ENVIRONMENT=production
IMAGE_TAG=${IMAGE_TAG}

# Database Configuration
POSTGRES_DB=InspiraHRDB-UAT
POSTGRES_USER=postgres
POSTGRES_PASSWORD=admin123

# Basic Security (override with Vault)
SECRET_KEY=change_me_via_vault_secret_key_for_production_use
JWT_SECRET_KEY=change_me_via_vault_jwt_secret_for_production
CSRF_SECRET_KEY=change_me_via_vault_csrf_secret_for_production

# Application Configuration
DEBUG=false
LOG_LEVEL=info
WORKERS=4
MAX_WORKERS=4
WORKER_TIMEOUT=120
KEEP_ALIVE=5

# CORS and Security
ALLOWED_HOSTS=*
CORS_ORIGINS=https://your-frontend-domain.com

# Email Configuration
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_USE_TLS=true
EOF
    
    # If Vault secrets were fetched, merge them
    if [[ -f ".env.vault" ]]; then
        log_info "Merging Vault secrets with environment file"
        cat .env.vault >> .env.production
        rm -f .env.vault
    fi
    
    log_success "Environment file created: .env.production"
}

# Function to deploy application
deploy_application() {
    log_info "Deploying application..."
    
    # Stop existing containers
    log_info "Stopping existing containers..."
    docker compose -f "${COMPOSE_FILE}" --env-file .env.production down --remove-orphans 2>/dev/null || true
    
    # Start services
    log_info "Starting services..."
    docker compose -f "${COMPOSE_FILE}" --env-file .env.production up -d
    
    log_success "Application deployment initiated"
}

# Function to monitor deployment
monitor_deployment() {
    log_info "Monitoring deployment..."
    
    local max_attempts=30
    local attempt=0
    
    while [[ $attempt -lt $max_attempts ]]; do
        local running_services=$(docker compose -f "${COMPOSE_FILE}" --env-file .env.production ps --filter "status=running" | wc -l)
        
        if [[ $running_services -gt 1 ]]; then
            log_success "Services are starting up"
            break
        fi
        
        attempt=$((attempt + 1))
        log_info "Waiting for services to start... (${attempt}/${max_attempts})"
        sleep 5
    done
    
    # Show service status
    docker compose -f "${COMPOSE_FILE}" --env-file .env.production ps
}

# Function to verify deployment
verify_deployment() {
    log_info "Verifying deployment..."
    
    # Wait a bit for services to fully start
    sleep 10
    
    # Check if backend is responding
    if curl -f -m 10 http://localhost:8080/health >/dev/null 2>&1; then
        log_success "Backend health check passed"
    else
        log_warning "Backend health check failed, checking individual service status..."
        
        # Check if nginx is running
        if docker ps | grep -q "inspira-hrms-nginx-prod"; then
            log_info "✓ Nginx is running"
        else
            log_warning "✗ Nginx is not running"
        fi
        
        # Check if app is running
        if docker ps | grep -q "inspira-hrms-api-prod"; then
            log_info "✓ Backend API is running"
        else
            log_warning "✗ Backend API is not running"
        fi
        
        # Show recent logs
        log_info "Recent application logs:"
        docker compose -f "${COMPOSE_FILE}" --env-file .env.production logs --tail=10 app
    fi
}

# Function to show deployment info
show_deployment_info() {
    log_success "🚀 Deployment completed!"
    echo
    echo "=== Deployment Information ==="
    echo "Environment: Production"
    echo "Image: oneinspira-be:${IMAGE_TAG}"
    echo "Vault Integration: $(test_vault_connection && echo "✅ Enabled" || echo "⚠️  Not configured")"
    echo "Internal Access: http://localhost:8080"
    echo "Vault Address: ${VAULT_ADDR}"
    echo
    echo "=== Service Status ==="
    docker compose -f "${COMPOSE_FILE}" --env-file .env.production ps
    echo
    echo "=== Management Commands ==="
    echo "View logs: docker compose -f ${COMPOSE_FILE} --env-file .env.production logs -f"
    echo "Stop: docker compose -f ${COMPOSE_FILE} --env-file .env.production down"
    echo "Restart: docker compose -f ${COMPOSE_FILE} --env-file .env.production restart"
    echo
    echo "=== Network Configuration ==="
    echo "• Backend accessible internally on port 8080"
    echo "• Frontend should connect to backend container internally"
    echo "• Not exposed to external internet"
}

# Main execution
main() {
    log_info "🚀 Starting production deployment of Inspira HRMS Backend"
    
    # Test Vault connection and fetch secrets
    if test_vault_connection; then
        fetch_vault_secrets || log_warning "Failed to fetch Vault secrets, using defaults"
    else
        log_warning "Vault not available, using environment defaults"
    fi
    
    create_env_file
    deploy_application
    monitor_deployment
    verify_deployment
    show_deployment_info
    
    log_success "Production deployment completed! 🎉"
}

# Execute main function
main "$@"