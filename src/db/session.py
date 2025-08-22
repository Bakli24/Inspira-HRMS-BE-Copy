"""Test database session utilities.

This module contains utilities for test database sessions.
Note: These are only used for testing and should not be imported
in production code. All production code should use async sessions
from database.py.
"""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.config import get_settings

settings = get_settings()


async def create_test_async_engine():
    """Create async test engine"""
    test_async_database_url = settings.test_database_url.replace(
        "postgresql://", "postgresql+asyncpg://"
    )
    return create_async_engine(test_async_database_url, pool_pre_ping=True)


async def create_test_async_session():
    """Create async test session"""
    test_engine = await create_test_async_engine()
    TestAsyncSessionLocal = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    return TestAsyncSessionLocal()


async def get_test_async_db():
    """Get async test database session"""
    TestAsyncSessionLocal = await create_test_async_session()
    async with TestAsyncSessionLocal as session:
        try:
            yield session
        finally:
            await session.close()
