import uvicorn
import logging
import traceback
from fastapi import FastAPI, Request, Form, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.exceptions import RequestValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
import bcrypt
from datetime import timedelta
import time

from src.api.v1 import api_router
from src.admin.routes import admin_router
from src.core.config import get_settings
from src.core.logging_config import setup_logging, get_logger, log_exception
from src.db.database import get_async_session
from src.models.employee import Employee
from src.core.security import create_access_token

settings = get_settings()

# Setup logging first
app_logger = setup_logging(
    log_level=settings.log_level,
    log_dir="logs"
)

# Templates for standalone JWT generator
templates = Jinja2Templates(directory="src/admin/templates")

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    openapi_url="/api/v1/openapi.json" if settings.environment == "development" else None,
)

# Logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    
    # Log request
    app_logger.info(f"Request: {request.method} {request.url}")
    app_logger.debug(f"Headers: {dict(request.headers)}")
    
    try:
        response = await call_next(request)
        process_time = time.time() - start_time
        
        # Log response
        app_logger.info(f"Response: {response.status_code} | {process_time:.3f}s")
        response.headers["X-Process-Time"] = str(process_time)
        
        return response
    except Exception as e:
        process_time = time.time() - start_time
        app_logger.error(f"Request failed: {request.method} {request.url} | {process_time:.3f}s")
        log_exception(app_logger, extra_context=f"Request: {request.method} {request.url}")
        raise

# Global exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    app_logger.warning(f"HTTP Exception: {exc.status_code} - {exc.detail} | URL: {request.url}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    app_logger.warning(f"Validation Error: {exc.errors()} | URL: {request.url}")
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors(), "body": exc.body}
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    app_logger.error(f"Unhandled Exception: {type(exc).__name__}: {str(exc)}")
    log_exception(app_logger, extra_context=f"URL: {request.url}")
    
    if settings.debug:
        return JSONResponse(
            status_code=500,
            content={
                "detail": f"Internal server error: {str(exc)}",
                "traceback": traceback.format_exc()
            }
        )
    else:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"}
        )

# Set all CORS enabled origins - Hardcoded for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000", 
        "http://127.0.0.1:3000", 
        "http://localhost:5173", 
        "http://127.0.0.1:5173",
        "*"
    ],  # Allow React frontend
    allow_credentials=True,
    allow_methods=["*"],  # Allow all methods
    allow_headers=["*"],  # Allow all headers
)

# Include API routes
app.include_router(api_router, prefix="/api/v1")

# Include admin portal
app.include_router(admin_router)

# Mount static files for admin portal
app.mount("/admin/static", StaticFiles(directory="src/admin/static"), name="admin_static")

# Startup and shutdown events
@app.on_event("startup")
async def startup_event():
    app_logger.info("🚀 HRMS Application starting up...")
    app_logger.info(f"Environment: {settings.environment}")
    app_logger.info(f"Debug mode: {settings.debug}")
    app_logger.info(f"Database URL: {settings.database_url[:20]}...")
    app_logger.info("✅ Application startup complete")

@app.on_event("shutdown")
async def shutdown_event():
    app_logger.info("🛑 HRMS Application shutting down...")
    app_logger.info("✅ Application shutdown complete")


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    app_logger.info("Root endpoint accessed")
    return templates.TemplateResponse("index.html", {
        "request": request
    })


@app.get("/health")
async def health_check():
    app_logger.debug("Health check accessed")
    return {"status": "healthy", "version": settings.app_version}


# Standalone JWT Generator (No Admin Auth Required)
@app.get("/jwt-generator", response_class=HTMLResponse)
async def standalone_jwt_generator(request: Request):
    """Standalone JWT generator for API testing"""
    return templates.TemplateResponse("standalone-jwt-generator.html", {
        "request": request
    })


@app.post("/generate-jwt")
async def generate_jwt_standalone(
    email: str = Form(...),
    password: str = Form(...),
    expires_in_hours: int = Form(default=24),
    db: AsyncSession = Depends(get_async_session)
):
    """Generate JWT token using email and password (standalone version)"""
    try:
        # Find and authenticate the user
        result = await db.execute(
            select(Employee).where(
                and_(
                    Employee.email == email,
                    Employee.is_active == True
                )
            )
        )
        user = result.scalar_one_or_none()
        
        if not user:
            return JSONResponse(
                content={"error": "User not found or inactive"},
                status_code=404
            )
        
        # Verify password
        if not user.password_hash or not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
            return JSONResponse(
                content={"error": "Invalid password"},
                status_code=401
            )
        
        # Create JWT token with custom expiration
        expires_delta = timedelta(hours=expires_in_hours)
        token = create_access_token(
            subject=user.id,
            expires_delta=expires_delta
        )
        
        return JSONResponse(content={
            "success": True,
            "user": {
                "id": str(user.id),  # Convert UUID to string
                "email": user.email,
                "full_name": user.full_name,
                "is_admin": user.is_admin,
                "is_system_user": user.is_system_user
            },
            "token": token,
            "expires_in_hours": expires_in_hours,
            "generated_at": "Just now"
        })
        
    except Exception as e:
        return JSONResponse(
            content={"error": f"Failed to generate token: {str(e)}"},
            status_code=500
        )


if __name__ == "__main__":
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )