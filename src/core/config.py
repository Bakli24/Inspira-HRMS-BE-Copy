from functools import lru_cache
from typing import List
from pathlib import Path

from pydantic import Field, validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Application Configuration
    app_name: str = Field(default="Inspira HRMS Backend", alias="APP_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    debug: bool = Field(default=False, alias="DEBUG")
    environment: str = Field(default="development", alias="ENVIRONMENT")

    # Database Configuration
    database_url: str = Field(alias="DATABASE_URL")
    test_database_url: str = Field(alias="TEST_DATABASE_URL")

    # Security Configuration
    secret_key: str = Field(alias="SECRET_KEY")
    algorithm: str = Field(default="HS256", alias="ALGORITHM")
    access_token_expire_minutes: int = Field(
        default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )

    # CORS Configuration
    allowed_origins: List[str] = Field(
        default=["http://localhost:3000"], alias="ALLOWED_ORIGINS"
    )
    allowed_credentials: bool = Field(default=True, alias="ALLOWED_CREDENTIALS")
    allowed_methods: List[str] = Field(default=["*"], alias="ALLOWED_METHODS")
    allowed_headers: List[str] = Field(default=["*"], alias="ALLOWED_HEADERS")

    # Redis Configuration
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # Email Configuration
    smtp_host: str = Field(default="smtp.gmail.com", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: str = Field(default="", alias="SMTP_USER")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    emails_from_email: str = Field(default="", alias="EMAILS_FROM_EMAIL")
    emails_from_name: str = Field(default="Inspira HRMS", alias="EMAILS_FROM_NAME")

    # Logging Configuration
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # File Storage Configuration
    media_root: str = Field(default="./media", alias="MEDIA_ROOT")
    max_file_size_mb: int = Field(default=10, alias="MAX_FILE_SIZE_MB")
    allowed_file_extensions: str = Field(default=".xlsx,.xls,.csv", alias="ALLOWED_FILE_EXTENSIONS")
    
    @validator('media_root')
    def validate_media_root(cls, v):
        """Ensure media directory exists"""
        media_path = Path(v)
        media_path.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories for organization
        (media_path / "uploads").mkdir(exist_ok=True)
        (media_path / "shifts").mkdir(exist_ok=True)
        (media_path / "temp").mkdir(exist_ok=True)
        
        return str(media_path.absolute())
    
    @validator('allowed_file_extensions')
    def validate_extensions(cls, v):
        """Convert comma-separated extensions to list"""
        return [ext.strip().lower() for ext in v.split(',')]
    
    @property
    def max_file_size_bytes(self) -> int:
        """Convert MB to bytes for file size validation"""
        return self.max_file_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()