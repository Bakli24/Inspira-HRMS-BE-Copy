# Multi-stage build for optimized production image
FROM python:3.11-slim AS builder

# Set environment variables for build
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Fix Debian Trixie repositories to use HTTPS (corporate firewall workaround)
RUN if [ -f /etc/apt/sources.list.d/debian.sources ]; then \
        sed -i 's|URIs: http://deb.debian.org|URIs: https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources && \
        sed -i 's|URIs: http://security.debian.org|URIs: https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources; \
    elif [ -f /etc/apt/sources.list ]; then \
        sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list && \
        sed -i 's|http://security.debian.org|https://deb.debian.org|g' /etc/apt/sources.list; \
    fi

# Install system dependencies needed for building
RUN apt-get update && apt-get install -y \
    gcc \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Create app directory
WORKDIR /app

# Copy dependency files
COPY pyproject.toml uv.lock* ./

# Install dependencies
RUN uv sync --frozen --no-dev

# Production stage
FROM python:3.11-slim AS production

# Set runtime environment variables with defaults
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    WORKERS=1 \
    RELOAD=false \
    LOG_LEVEL=info \
    ENVIRONMENT=production

# Fix Debian Trixie repositories to use HTTPS (corporate firewall workaround)
RUN if [ -f /etc/apt/sources.list.d/debian.sources ]; then \
        sed -i 's|URIs: http://deb.debian.org|URIs: https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources && \
        sed -i 's|URIs: http://security.debian.org|URIs: https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources; \
    elif [ -f /etc/apt/sources.list ]; then \
        sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list && \
        sed -i 's|http://security.debian.org|https://deb.debian.org|g' /etc/apt/sources.list; \
    fi

# Install runtime system dependencies including PostgreSQL client tools
RUN apt-get update && apt-get install -y \
    libpq-dev \
    postgresql-client \
    curl \
    netcat-openbsd \
    unzip \
    jq \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Install uv in production stage
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Create app directory and media directory
WORKDIR /app
RUN mkdir -p /app/media /app/logs

# Copy virtual environment from builder
COPY --from=builder /app/.venv /app/.venv

# Copy application code
COPY . .

# Create non-root user and set permissions
RUN useradd --create-home --shell /bin/bash app \
    && chown -R app:app /app 

# Switch to non-root user
USER app

# Add virtual environment to PATH
ENV PATH="/app/.venv/bin:$PATH"

# Expose configurable port
EXPOSE ${PORT}

# Health check with configurable endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:${PORT}/health || exit 1

# Flexible entrypoint script
COPY --chown=app:app entrypoint.sh /app/
RUN chmod +x /app/entrypoint.sh

# Use entrypoint for flexibility
ENTRYPOINT ["/app/entrypoint.sh"]

# Default command (can be overridden)
CMD ["uvicorn", "src.main:app"]
