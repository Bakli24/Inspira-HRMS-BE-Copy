import os
import time
import traceback
from datetime import timedelta

import bcrypt
import uvicorn
from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.admin import admin_router
from src.api.v1 import api_router
from src.core.config import get_settings
from src.core.logging_config import configure_uvicorn_logging, log_exception, setup_logging
from src.core.security import create_access_token
from src.db.database import get_async_session
from src.middleware import CSRFProtectionMiddleware, InputSanitizationMiddleware
from src.models.employee import Employee
from src.utils.template_helpers import get_templates

settings = get_settings()

# Setup logging first - ensure it works with uvicorn
app_logger = setup_logging(log_level=settings.log_level, log_dir="logs")

# Templates for standalone JWT generator
templates = get_templates()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    debug=settings.debug,
    openapi_url=("/api/v1/openapi.json" if settings.environment == "development" else None),
)

# Rate limiting configuration
limiter = Limiter(key_func=get_remote_address, default_limits=["200 per day", "50 per hour"])
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


# Enhanced cache headers middleware with ETag support
@app.middleware("http")
async def add_cache_headers(request: Request, call_next):
    response = await call_next(request)

    if request.method == "GET" and response.status_code == 200:
        url_path = request.url.path.lower()

        # Reference data - cache for 5 minutes with ETag
        if any(path in url_path for path in ["/reference/", "/holidays", "/departments"]):
            response.headers["Cache-Control"] = "public, max-age=300"
            # Generate ETag based on content length and last-modified time
            import hashlib

            content = response.body if hasattr(response, "body") else b""
            etag = hashlib.md5(content).hexdigest()[:8] if content else None
            if etag:
                response.headers["ETag"] = f'"{etag}"'

        # Employee data - cache for 1 minute
        elif "/employees" in url_path and "/search" not in url_path:
            response.headers["Cache-Control"] = "private, max-age=60"

        # Search results - no cache (dynamic)
        elif "/search" in url_path:
            response.headers["Cache-Control"] = "no-cache"

        # Static configuration data - cache for 10 minutes
        elif any(path in url_path for path in ["/grades", "/locations", "/countries"]):
            response.headers["Cache-Control"] = "public, max-age=600"
            response.headers["Vary"] = "Accept-Encoding"

    return response


# Database performance monitoring middleware
@app.middleware("http")
async def db_performance_monitor(request: Request, call_next):
    start_time = time.time()

    response = await call_next(request)

    # Monitor slow requests
    process_time = time.time() - start_time
    if process_time > 1.0:  # Log requests taking > 1 second
        app_logger.warning(
            f"SLOW REQUEST: {process_time:.3f}s | {request.method} {request.url.path}"
        )

    # Add performance headers
    response.headers["X-Response-Time"] = f"{process_time:.3f}s"

    # Monitor high memory usage endpoints
    if process_time > 0.5:
        app_logger.info(f"High latency: {request.method} {request.url.path} - {process_time:.3f}s")

    return response


# Logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()

    # Only log request details in DEBUG mode
    if settings.debug and settings.log_level.upper() == "DEBUG":
        app_logger.debug(f"Request: {request.method} {request.url}")
        app_logger.debug(f"Headers: {dict(request.headers)}")
    elif request.method != "GET":  # Log non-GET requests at INFO level
        app_logger.info(f"Request: {request.method} {request.url}")

    try:
        response = await call_next(request)
        process_time = time.time() - start_time

        # Log response - more selective
        if settings.debug and settings.log_level.upper() == "DEBUG":
            app_logger.debug(f"Response: {response.status_code} | {process_time:.3f}s")
        elif response.status_code >= 400:  # Log errors
            app_logger.warning(
                f"Response: {response.status_code} | {process_time:.3f}s | {request.method} {request.url}"
            )
        elif request.method != "GET":  # Log non-GET responses
            app_logger.info(f"Response: {response.status_code} | {process_time:.3f}s")

        response.headers["X-Process-Time"] = str(process_time)

        return response
    except Exception:
        process_time = time.time() - start_time
        app_logger.error(f"Request failed: {request.method} {request.url} | {process_time:.3f}s")
        log_exception(app_logger, extra_context=f"Request: {request.method} {request.url}")
        raise


# Global exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    if exc.status_code in [301, 302, 303, 307, 308] and "Location" in exc.headers:
        return RedirectResponse(url=exc.headers["Location"], status_code=exc.status_code)

    app_logger.warning(f"HTTP Exception: {exc.status_code} - {exc.detail} | URL: {request.url}")
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "status_code": exc.status_code},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    app_logger.warning(f"Validation Error: {exc.errors()} | URL: {request.url}")

    # Convert validation errors to JSON-serializable format
    serializable_errors = []
    for error in exc.errors():
        serializable_error = {
            "loc": error.get("loc", []),
            "msg": str(error.get("msg", "")),
            "type": error.get("type", ""),
        }
        # Add input field if available
        if "input" in error:
            try:
                serializable_error["input"] = str(error["input"])
            except Exception:
                serializable_error["input"] = "<non-serializable>"

        serializable_errors.append(serializable_error)

    return JSONResponse(
        status_code=422,
        content={
            "detail": serializable_errors,
            "body": str(exc.body) if exc.body is not None else None,
        },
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
                "traceback": traceback.format_exc(),
            },
        )
    else:
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# Add input sanitization middleware first (processes request data)
app.add_middleware(InputSanitizationMiddleware, sanitize_query_params=True, sanitize_json_body=True)

# Add CSRF protection middleware second (validates tokens)
app.add_middleware(
    CSRFProtectionMiddleware, secret_key=settings.secret_key, token_lifetime=3600  # 1 hour
)

# Add GZip compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Set all CORS enabled origins - Hardcoded for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "*",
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
def get_static_directory():
    """Get the correct static directory path for both dev and container environments."""
    possible_paths = [
        "src/admin/static",  # Relative path (development)
        os.path.join(os.getcwd(), "src/admin/static"),  # Absolute from cwd
        "/app/src/admin/static",  # Docker container absolute path
        os.path.abspath("src/admin/static"),  # Absolute version of relative path
    ]

    for static_dir in possible_paths:
        if os.path.exists(static_dir) and os.path.isdir(static_dir):
            app_logger.info(f"✅ Found static directory: {static_dir}")
            return static_dir

    # Fallback: create the first path
    static_dir = possible_paths[0]
    try:
        os.makedirs(static_dir, exist_ok=True)
        app_logger.info(f"✅ Created static directory: {static_dir}")
        return static_dir
    except Exception as e:
        app_logger.error(f"❌ Failed to create static directory: {e}")
        return static_dir

static_dir = get_static_directory()
app.mount("/admin/static", StaticFiles(directory=static_dir), name="admin_static")
app_logger.info(f"✅ Admin static files mounted from {static_dir}")


# Startup and shutdown events
@app.on_event("startup")
async def startup_event():
    # Configure uvicorn logging to use our custom setup
    configure_uvicorn_logging()

    app_logger.info("HRMS Application starting up...")
    app_logger.info(f"Environment: {settings.environment}")
    app_logger.info(f"Debug mode: {settings.debug}")
    app_logger.info(f"Database URL: {settings.database_url[:20]}...")

    # Start scheduler service
    try:
        from src.services.scheduler_service import start_scheduler

        await start_scheduler()
    except Exception as e:
        app_logger.error(f"Failed to start scheduler service: {e}")
        # Don't fail the entire application if scheduler fails to start

    app_logger.info("Application startup complete")


@app.on_event("shutdown")
async def shutdown_event():
    app_logger.info("HRMS Application shutting down...")

    # Stop scheduler service
    try:
        from src.services.scheduler_service import stop_scheduler

        await stop_scheduler()
    except Exception as e:
        app_logger.error(f"Failed to stop scheduler service: {e}")

    app_logger.info("Application shutdown complete")


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    app_logger.debug("Root endpoint accessed")  # Changed from info to debug
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
async def health_check():
    # Don't log health checks to avoid spam
    return {"status": "healthy", "version": settings.app_version}


# Standalone JWT Generator (No Admin Auth Required)
@app.get("/jwt-generator", response_class=HTMLResponse)
async def standalone_jwt_generator(request: Request):
    """Standalone JWT generator for API testing"""
    return templates.TemplateResponse("standalone-jwt-generator.html", {"request": request})


@app.post("/generate-jwt")
@limiter.limit("5 per minute")
async def generate_jwt_standalone(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    expires_in_hours: int = Form(default=24),
    db: AsyncSession = Depends(get_async_session),
):
    """Generate JWT token using email and password (standalone version)"""
    try:
        # Find and authenticate the user
        result = await db.execute(
            select(Employee).where(and_(Employee.email == email, Employee.is_active == True))
        )
        user = result.scalar_one_or_none()

        if not user:
            return JSONResponse(content={"error": "User not found or inactive"}, status_code=404)

        # Verify password
        if not user.password_hash or not bcrypt.checkpw(
            password.encode(), user.password_hash.encode()
        ):
            return JSONResponse(content={"error": "Invalid password"}, status_code=401)

        # Create JWT token with custom expiration
        expires_delta = timedelta(hours=expires_in_hours)
        token = create_access_token(subject=user.id, expires_delta=expires_delta)

        return JSONResponse(
            content={
                "success": True,
                "user": {
                    "id": str(user.id),  # Convert UUID to string
                    "email": user.email,
                    "full_name": user.full_name,
                    "is_admin": user.is_admin,
                    "is_system_user": user.is_system_user,
                },
                "token": token,
                "expires_in_hours": expires_in_hours,
                "generated_at": "Just now",
            }
        )

    except Exception as e:
        return JSONResponse(
            content={"error": f"Failed to generate token: {str(e)}"}, status_code=500
        )


if __name__ == "__main__":
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level=settings.log_level.lower(),
    )
