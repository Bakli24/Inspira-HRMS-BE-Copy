from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings

settings = get_settings()


def create_test_engine():
    return create_engine(settings.test_database_url, pool_pre_ping=True)


def create_test_session():
    test_engine = create_test_engine()
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    return TestSessionLocal()


def get_test_db():
    db = create_test_session()
    try:
        yield db
    finally:
        db.close()