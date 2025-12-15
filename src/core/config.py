from functools import lru_cache
from pathlib import Path

from pydantic import Field, validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Application Configuration
    app_name: str = Field(default="Inspira HRMS Backend", alias="APP_NAME")
    app_version: str = Field(default="0.1.0", alias="APP_VERSION")
    debug: bool = Field(default=False, alias="DEBUG")
    environment: str = Field(default="development", alias="ENVIRONMENT")

    # Database Configuration
    database_url: str = Field(alias="DATABASE_URL")
    test_database_url: str = Field(alias="TEST_DATABASE_URL")

    # Database Connection Pool Configuration
    db_pool_size: int = Field(default=20, alias="DB_POOL_SIZE")
    db_max_overflow: int = Field(default=40, alias="DB_MAX_OVERFLOW")
    db_pool_timeout: int = Field(default=30, alias="DB_POOL_TIMEOUT")
    db_pool_recycle: int = Field(default=3600, alias="DB_POOL_RECYCLE")  # 1 hour
    db_pool_pre_ping: bool = Field(default=True, alias="DB_POOL_PRE_PING")

    # Read Replica Configuration (optional)
    read_database_url: str = Field(default="", alias="READ_DATABASE_URL")
    read_db_pool_size: int = Field(default=10, alias="READ_DB_POOL_SIZE")
    read_db_max_overflow: int = Field(default=20, alias="READ_DB_MAX_OVERFLOW")

    # Security Configuration
    secret_key: str = Field(alias="SECRET_KEY")
    algorithm: str = Field(default="HS256", alias="ALGORITHM")
    access_token_expire_minutes: int = Field(default=30, alias="ACCESS_TOKEN_EXPIRE_MINUTES")

    # CORS Configuration
    allowed_origins: str = Field(default="http://localhost:3000", alias="ALLOWED_ORIGINS")
    allowed_credentials: bool = Field(default=True, alias="ALLOWED_CREDENTIALS")
    allowed_methods: str = Field(default="*", alias="ALLOWED_METHODS")
    allowed_headers: str = Field(default="*", alias="ALLOWED_HEADERS")

    # Redis Configuration
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # Email Configuration
    smtp_host: str = Field(default="smtp-mail.outlook.com", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: str = Field(default="", alias="SMTP_USER")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    emails_from_email: str = Field(default="", alias="EMAILS_FROM_EMAIL")
    emails_from_name: str = Field(default="Inspira HRMS", alias="EMAILS_FROM_NAME")

    # Logging Configuration
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # Timezone Configuration
    app_timezone: str = Field(default="Asia/Kolkata", alias="APP_TIMEZONE")

    # Punch Timing Validation Configuration
    enforce_shift_timing: bool = Field(default=False, alias="ENFORCE_SHIFT_TIMING")
    punch_timing_grace_period_minutes: int = Field(
        default=60, alias="PUNCH_TIMING_GRACE_PERIOD_MINUTES"
    )
    punch_default_shift_hours: int = Field(default=9, alias="PUNCH_DEFAULT_SHIFT_HOURS")

    # Buffer after expected shift end during which punch_out is allowed
    punch_buffer_hours: float = Field(default=10.0, alias="PUNCH_BUFFER_HOURS")

    # File Storage Configuration
    media_root: str = Field(default="./media", alias="MEDIA_ROOT")
    max_file_size_mb: int = Field(default=10, alias="MAX_FILE_SIZE_MB")
    allowed_file_extensions: str = Field(default=".xlsx,.xls,.csv", alias="ALLOWED_FILE_EXTENSIONS")

    # Superadmin Configuration (optional)
    superadmin_email: str = Field(default="", alias="SUPERADMIN_EMAIL")
    superadmin_password: str = Field(default="", alias="SUPERADMIN_PASSWORD")
    superadmin_first_name: str = Field(default="Super", alias="SUPERADMIN_FIRST_NAME")
    superadmin_last_name: str = Field(default="Admin", alias="SUPERADMIN_LAST_NAME")

    # Oracle API Configuration
    oracle_username: str = Field(default="", alias="ORACLE_USERNAME")
    oracle_password: str = Field(default="", alias="ORACLE_PASSWORD")

    # Azure AD Configuration
    azure_client_id: str = Field(default="", alias="AZURE_CLIENT_ID")
    azure_client_secret: str = Field(default="", alias="AZURE_CLIENT_SECRET")
    azure_tenant_id: str = Field(default="", alias="AZURE_TENANT_ID")
    azure_authority: str = Field(default="", alias="AZURE_AUTHORITY")

    # SSO Configuration
    sso_enabled: bool = Field(default=False, alias="SSO_ENABLED")
    sso_auto_provisioning: bool = Field(default=True, alias="SSO_AUTO_PROVISIONING")
    sso_default_role: str = Field(default="employee", alias="SSO_DEFAULT_ROLE")
    
    # Emergency Azure AD Workaround (use only for tenant key rotation issues)
    azure_skip_key_verification: bool = Field(default=False, alias="AZURE_SKIP_KEY_VERIFICATION")
    azure_emergency_bypass_message: str = Field(
        default="Azure AD tenant key rotation issue", 
        alias="AZURE_EMERGENCY_BYPASS_MESSAGE"
    )

    @validator("media_root")
    def validate_media_root(cls, v):
        """Ensure media directory exists"""
        media_path = Path(v)
        media_path.mkdir(parents=True, exist_ok=True)

        # Create subdirectories for organization
        (media_path / "uploads").mkdir(exist_ok=True)
        (media_path / "shifts").mkdir(exist_ok=True)
        (media_path / "temp").mkdir(exist_ok=True)

        return str(media_path.absolute())

    @property
    def allowed_origins_list(self) -> list[str]:
        """Convert comma-separated origins to list"""
        return [origin.strip() for origin in self.allowed_origins.split(",")]

    @property
    def allowed_methods_list(self) -> list[str]:
        """Convert comma-separated methods to list"""
        return [method.strip() for method in self.allowed_methods.split(",")]

    @property
    def allowed_headers_list(self) -> list[str]:
        """Convert comma-separated headers to list"""
        return [header.strip() for header in self.allowed_headers.split(",")]

    @validator("allowed_file_extensions")
    def validate_extensions(cls, v):
        """Convert comma-separated extensions to list"""
        return [ext.strip().lower() for ext in v.split(",")]

    @property
    def max_file_size_bytes(self) -> int:
        """Convert MB to bytes for file size validation"""
        return self.max_file_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
