import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.core.config import get_settings
from src.db.database import Base, get_async_session
from src.main import app

settings = get_settings()

# Create async test database engine
test_async_database_url = settings.test_database_url.replace(
    "postgresql://", "postgresql+asyncpg://"
)
test_async_engine = create_async_engine(test_async_database_url, pool_pre_ping=True)
TestingAsyncSessionLocal = async_sessionmaker(
    test_async_engine, class_=AsyncSession, expire_on_commit=False
)


async def override_get_async_session():
    async with TestingAsyncSessionLocal() as session:
        yield session


@pytest_asyncio.fixture(scope="session")
async def db_engine():
    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield test_async_engine
    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def db_session(db_engine):
    async with db_engine.connect() as connection:
        async with connection.begin() as transaction:
            session = TestingAsyncSessionLocal(bind=connection)
            yield session
            await transaction.rollback()


@pytest_asyncio.fixture(scope="function")
async def client(db_session):
    app.dependency_overrides[get_async_session] = lambda: iter([db_session])
    async with AsyncClient(app=app, base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()
