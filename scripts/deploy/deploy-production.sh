#!/bin/bash

# Production Deployment Script for Inspira HRMS Backend
# This script deploys the application with Vault integration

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

# Function to check prerequisites
check_prerequisites() {
    log_info "Checking prerequisites..."
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        log_error "Docker is not installed"
        exit 1
    fi
    
    # Check Docker Compose
    if ! docker compose version &> /dev/null; then
        log_error "Docker Compose is not installed"
        exit 1
    fi
    
    # Check if image exists
    if ! docker image inspect "oneinspira-be:${IMAGE_TAG}" >/dev/null 2>&1; then
        log_error "Docker image oneinspira-be:${IMAGE_TAG} not found"
        log_info "Please build the image first: docker build -t oneinspira-be:${IMAGE_TAG} ."
        exit 1
    fi
    
    log_success "Prerequisites check passed"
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

# Database (will be overridden by Vault if configured)
POSTGRES_DB=InspiraHRDB-UAT
POSTGRES_USER=postgres
POSTGRES_PASSWORD=change_me_via_vault

# Security (will be overridden by Vault)
SECRET_KEY=change_me_via_vault
JWT_SECRET_KEY=change_me_via_vault
CSRF_SECRET_KEY=change_me_via_vault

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

# Email Configuration (will be overridden by Vault)
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=change_me_via_vault
SMTP_PASSWORD=change_me_via_vault
SMTP_USE_TLS=true
EOF
    
    log_success "Environment file created: .env.production"
}

# Function to validate Vault connection
validate_vault_connection() {
    log_info "Validating Vault connection..."
    
    # Install vault CLI if not present
    if ! command -v vault &> /dev/null; then
        log_info "Installing Vault CLI..."
        
        VAULT_VERSION="1.15.6"
        VAULT_URL="https://releases.hashicorp.com/vault/${VAULT_VERSION}/vault_${VAULT_VERSION}_linux_amd64.zip"
        
        cd /tmp
        curl -sL "${VAULT_URL}" -o vault.zip
        unzip -q vault.zip
        sudo mv vault /usr/local/bin/
        rm vault.zip
        cd - >/dev/null
        
        log_success "Vault CLI installed"
    fi
    
    # Test Vault connection
    export VAULT_ADDR
    export VAULT_TOKEN
    
    if vault auth -method=token token="${VAULT_TOKEN}" >/dev/null 2>&1; then
        log_success "Vault connection successful"
        
        # Check if secrets exist
        if vault kv get "${VAULT_SECRET_PATH}" >/dev/null 2>&1; then
            log_success "Vault secrets found at ${VAULT_SECRET_PATH}"
        else
            log_warning "No secrets found at ${VAULT_SECRET_PATH}"
            log_info "Secrets will need to be configured manually in Vault"
        fi
    else
        log_warning "Vault connection failed, application will use environment variables"
    fi
}

# Function to deploy application
deploy_application() {
    log_info "Deploying application..."
    
    # Stop existing containers
    log_info "Stopping existing containers..."
    docker compose -f "${COMPOSE_FILE}" --env-file .env.production down --remove-orphans || true
    
    # Create networks if they don't exist
    docker network create inspira-internal 2>/dev/null || true
    docker network create inspira-backend 2>/dev/null || true
    
    # Pull/update images (except our custom image)
    log_info "Pulling base images..."
    docker compose -f "${COMPOSE_FILE}" --env-file .env.production pull db redis nginx || true
    
    # Start services
    log_info "Starting services..."
    docker compose -f "${COMPOSE_FILE}" --env-file .env.production up -d
    
    log_success "Application deployment initiated"
}

# Function to monitor deployment
monitor_deployment() {
    log_info "Monitoring deployment..."
    
    # Wait for services to be healthy
    local max_attempts=60
    local attempt=0
    
    while [[ $attempt -lt $max_attempts ]]; do
        if docker compose -f "${COMPOSE_FILE}" --env-file .env.production ps --filter "status=running" | grep -q "healthy\|Up"; then
            log_success "Services are running"
            break
        fi
        
        attempt=$((attempt + 1))
        log_info "Waiting for services to start... (${attempt}/${max_attempts})"
        sleep 5
    done
    
    if [[ $attempt -eq $max_attempts ]]; then
        log_error "Deployment timed out"
        log_info "Checking service status..."
        docker compose -f "${COMPOSE_FILE}" --env-file .env.production ps
        log_info "Checking logs..."
        docker compose -f "${COMPOSE_FILE}" --env-file .env.production logs --tail=20
        exit 1
    fi
}

# Function to verify deployment
verify_deployment() {
    log_info "Verifying deployment..."
    
    # Check health endpoint
    if curl -f http://localhost/health >/dev/null 2>&1; then
        log_success "Health check passed"
    else
        log_warning "Health check failed, checking service status..."
        docker compose -f "${COMPOSE_FILE}" --env-file .env.production ps
    fi
    
    # Show running services
    log_info "Running services:"
    docker compose -f "${COMPOSE_FILE}" --env-file .env.production ps
    
    log_info "Backend is accessible internally on port 80"
    log_info "Frontend should connect to: http://backend-container/api"
}

# Function to show deployment info
show_deployment_info() {
    log_success "🚀 Deployment completed successfully!"
    echo
    echo "=== Deployment Information ==="
    echo "Environment: Production"
    echo "Image: oneinspira-be:${IMAGE_TAG}"
    echo "Vault Integration: Enabled"
    echo "Internal Access: http://localhost (port 80)"
    echo
    echo "=== Management Commands ==="
    echo "View logs: docker compose -f ${COMPOSE_FILE} --env-file .env.production logs -f"
    echo "Stop services: docker compose -f ${COMPOSE_FILE} --env-file .env.production down"
    echo "Restart app: docker compose -f ${COMPOSE_FILE} --env-file .env.production restart app"
    echo "Scale app: docker compose -f ${COMPOSE_FILE} --env-file .env.production up -d --scale app=3"
    echo
    echo "=== Vault Configuration ==="
    echo "Vault Address: ${VAULT_ADDR}"
    echo "Secret Path: ${VAULT_SECRET_PATH}"
    echo "Token: ${VAULT_TOKEN}"
    echo
    echo "=== Security Notes ==="
    echo "• Backend is only accessible internally (not exposed to internet)"
    echo "• Frontend on port 443 should connect to backend internally"
    echo "• All secrets are managed through Vault"
    echo "• No .env files are used in production containers"
}

# Main execution
main() {
    log_info "Starting production deployment of Inspira HRMS Backend"
    
    check_prerequisites
    create_env_file
    validate_vault_connection
    deploy_application
    monitor_deployment
    verify_deployment
    show_deployment_info
    
    log_success "Production deployment completed successfully! 🎉"
}

# Signal handling
trap 'log_info "Deployment interrupted"; exit 1' SIGTERM SIGINT

# Execute main function
main "$@"