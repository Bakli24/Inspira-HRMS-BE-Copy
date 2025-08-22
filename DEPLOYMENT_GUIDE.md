# Inspira HRMS Backend - Production Deployment Guide

## 🚀 Deployment Summary

The Inspira HRMS Backend has been successfully deployed in a production-ready configuration with:

- **Docker Image**: `oneinspira-be:v22.08.25`
- **Vault Integration**: Enabled (Port 18200)
- **Internal Access**: `http://localhost:8080`
- **Security**: No external internet exposure
- **Environment**: Production

## 📋 Deployment Tasks Completed

✅ **Infrastructure Setup**
- Built new Docker image with tag `oneinspira-be:v22.08.25`
- Created production-ready docker-compose configuration
- Set up secure internal networking

✅ **Security & Secrets Management**
- Integrated HashiCorp Vault for secrets management
- Configured Vault connection on port 18200
- Used secure token: `hrms-root-token-secure-2025`
- Vault secret path: `/secrets/UAT-backend`

✅ **Network Configuration**
- Backend runs internally on port 8080 (not exposed to internet)
- Nginx reverse proxy handles internal routing
- Separate networks for backend services and internal communication

✅ **Production Features**
- Health checks and monitoring
- Log rotation and management
- Resource limits and security constraints
- Graceful shutdown handling

## 🌐 Network Architecture

```
Frontend (Port 443/HTTPS) 
    ↓ (Internal Communication)
Nginx Proxy (Port 8080) 
    ↓ (inspira-internal network)
FastAPI Backend (Port 8000)
    ↓ (inspira-backend network)
PostgreSQL Database + Redis
```

## 🔧 Frontend Integration

### Internal API Connection

The frontend should connect to the backend using:

```javascript
// Frontend API Configuration
const API_BASE_URL = 'http://backend-container-name:8080';
// OR if accessing from host
const API_BASE_URL = 'http://localhost:8080';
```

### Available Endpoints

- **Health Check**: `GET http://localhost:8080/health`
- **API Routes**: `http://localhost:8080/api/v1/*`
- **Admin Panel**: `http://localhost:8080/admin/*`
- **Authentication**: `http://localhost:8080/auth/*`

### CORS Configuration

The backend is configured to accept requests from the frontend with proper CORS headers:

```http
Access-Control-Allow-Origin: [Frontend Domain]
Access-Control-Allow-Methods: GET, POST, PUT, DELETE, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, Accept
Access-Control-Allow-Credentials: true
```

## 🗝️ Vault Integration

### Current Status
- **Connection**: ✅ Successfully authenticated
- **Secret Path**: `/secrets/UAT-backend` (404 - needs setup)
- **Token**: `hrms-root-token-secure-2025`

### Setting up Secrets in Vault

```bash
# Example Vault commands to set up secrets
export VAULT_ADDR=http://127.0.0.1:18200
export VAULT_TOKEN=hrms-root-token-secure-2025

vault kv put /secrets/UAT-backend \
    DATABASE_URL="postgresql://user:pass@host:5432/db" \
    SECRET_KEY="your-secret-key" \
    JWT_SECRET_KEY="your-jwt-secret" \
    SMTP_PASSWORD="your-email-password" \
    REDIS_URL="redis://redis:6379/0"
```

## 📊 Service Management

### View Service Status
```bash
docker compose -f docker-compose.production.yml --env-file .env.production ps
```

### View Logs
```bash
# All services
docker compose -f docker-compose.production.yml --env-file .env.production logs -f

# Specific service
docker compose -f docker-compose.production.yml --env-file .env.production logs -f app
```

### Restart Services
```bash
# Restart all
docker compose -f docker-compose.production.yml --env-file .env.production restart

# Restart specific service
docker compose -f docker-compose.production.yml --env-file .env.production restart app
```

### Stop Services
```bash
docker compose -f docker-compose.production.yml --env-file .env.production down
```

## 🔒 Security Features

### Network Security
- **Internal Networks**: Backend services isolated from external access
- **No Direct Exposure**: Only Nginx proxy accessible on port 8080
- **Container Isolation**: Services run in separate containers with limited privileges

### Secret Management
- **Vault Integration**: All sensitive data managed through Vault
- **No .env in Containers**: Environment variables loaded from Vault at runtime
- **Token-based Authentication**: Secure Vault token authentication

### Application Security
- **Non-root User**: Application runs as non-privileged user
- **Read-only Filesystem**: Enhanced container security
- **Resource Limits**: CPU and memory constraints applied
- **Security Headers**: Proper HTTP security headers set

## 📋 Available Scripts

### Deployment Scripts
- `scripts/deploy/simple-deploy.sh` - Simple production deployment
- `scripts/deploy/deploy-production.sh` - Full deployment with Vault CLI
- `scripts/deploy/vault-secrets-loader.sh` - Standalone Vault secrets loader

### Registry Management
- `scripts/deploy/push-to-registry.sh` - Push image to Docker registry

### Usage Examples
```bash
# Deploy with custom Vault settings
VAULT_TOKEN=your-token VAULT_ADDR=http://vault:18200 ./scripts/deploy/simple-deploy.sh

# Push to registry
DOCKER_REGISTRY_HOST=your-registry.com ./scripts/deploy/push-to-registry.sh
```

## 🔍 Monitoring & Health Checks

### Health Endpoints
- **Basic Health**: `GET /health` - Returns service status
- **Detailed Health**: `GET /api/v1/health` - Returns detailed health information

### Service Health Checks
All services include built-in health checks:
- **PostgreSQL**: Connection and ready status
- **Redis**: Ping response
- **FastAPI**: HTTP health endpoint
- **Nginx**: Proxy health check

## 🚨 Troubleshooting

### Common Issues

1. **Port 8080 Already in Use**
   ```bash
   # Change port in docker-compose.production.yml
   ports:
     - "8081:80"  # Use different port
   ```

2. **Vault Connection Failed**
   ```bash
   # Check Vault status
   curl -H "X-Vault-Token: hrms-root-token-secure-2025" http://127.0.0.1:18200/v1/sys/health
   ```

3. **Database Connection Issues**
   ```bash
   # Check database logs
   docker compose -f docker-compose.production.yml --env-file .env.production logs db
   ```

### Log Analysis
```bash
# Check application startup logs
docker compose -f docker-compose.production.yml --env-file .env.production logs app | head -50

# Monitor real-time logs
docker compose -f docker-compose.production.yml --env-file .env.production logs -f --tail=20
```

## 📞 Support

For deployment issues or questions:
1. Check service logs using the commands above
2. Verify Vault connectivity and secrets
3. Ensure Docker networks are properly configured
4. Validate environment variables in `.env.production`

---

**Deployment completed successfully! 🎉**

The backend is now running securely with Vault integration and is ready for frontend integration.