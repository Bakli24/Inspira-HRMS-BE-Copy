from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.declarative import declarative_base

from src.core.config import get_settings

settings = get_settings()

# Determine if we should echo SQL (disabled for cleaner debugging)
echo_sql = False  # Temporarily disabled to see email debug logs clearly

# NOTE: Sync engine is maintained only in alembic/env.py for migrations

# Async engine for application
# Convert postgres:// to postgresql+asyncpg:// for async operations
async_database_url = settings.database_url.replace("postgresql://", "postgresql+asyncpg://")
async_engine = create_async_engine(
    async_database_url,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
    pool_timeout=settings.db_pool_timeout,
    pool_recycle=settings.db_pool_recycle,
    pool_pre_ping=settings.db_pool_pre_ping,
    echo=echo_sql,
)
AsyncSessionLocal = async_sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)

# Read replica engine (optional)
read_engine = None
ReadAsyncSessionLocal = None

if settings.read_database_url:
    read_async_database_url = settings.read_database_url.replace(
        "postgresql://", "postgresql+asyncpg://"
    )
    read_engine = create_async_engine(
        read_async_database_url,
        pool_size=settings.read_db_pool_size,
        max_overflow=settings.read_db_max_overflow,
        pool_timeout=settings.db_pool_timeout,
        pool_recycle=settings.db_pool_recycle,
        pool_pre_ping=settings.db_pool_pre_ping,
        echo=echo_sql,
    )
    ReadAsyncSessionLocal = async_sessionmaker(
        read_engine, class_=AsyncSession, expire_on_commit=False
    )

Base = declarative_base()


async def get_async_session():
    """Async database session for write operations"""
    async with AsyncSessionLocal() as session:
        yield session


async def get_async_read_session():
    """Async database session for read operations (uses read replica if configured)"""
    if ReadAsyncSessionLocal:
        async with ReadAsyncSessionLocal() as session:
            yield session
    else:
        # Fall back to main database if no read replica configured
        async with AsyncSessionLocal() as session:
            yield session
