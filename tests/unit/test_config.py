import pytest
import os

from src.core.config import Settings, get_settings


def test_settings_creation():
    # Set environment variables for the test
    os.environ["DATABASE_URL"] = "postgresql://test:test@localhost:5432/test"
    os.environ["TEST_DATABASE_URL"] = "postgresql://test:test@localhost:5432/test_db"
    os.environ["SECRET_KEY"] = "test-secret-key"
    
    settings = Settings()
    
    assert settings.database_url == "postgresql://test:test@localhost:5432/test"
    assert settings.test_database_url == "postgresql://test:test@localhost:5432/test_db"
    assert settings.secret_key == "test-secret-key"
    assert settings.app_name == "Inspira HRMS Backend"
    assert settings.algorithm == "HS256"
    
    # Clean up
    del os.environ["DATABASE_URL"]
    del os.environ["TEST_DATABASE_URL"]
    del os.environ["SECRET_KEY"]


def test_get_settings():
    settings = get_settings()
    assert isinstance(settings, Settings)