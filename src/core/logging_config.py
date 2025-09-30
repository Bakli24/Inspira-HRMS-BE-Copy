"""
Logging configuration for HRMS application with PII masking
"""

import logging
import logging.handlers
import sys
from datetime import datetime
from pathlib import Path

from src.utils.pii_masker import get_pii_masker


class PIIMaskingFilter(logging.Filter):
    """Filter to mask PII in log records"""

    def __init__(self):
        super().__init__()
        self.pii_masker = get_pii_masker()

    def filter(self, record):
        """Mask PII in log record"""
        try:
            # Mask the main message
            if hasattr(record, "msg") and record.msg:
                record.msg = self.pii_masker.mask_log_message(str(record.msg))

            # Mask any arguments
            if hasattr(record, "args") and record.args:
                masked_args = []
                for arg in record.args:
                    if isinstance(arg, str):
                        masked_args.append(self.pii_masker.mask_string(arg))
                    elif isinstance(arg, dict):
                        masked_args.append(self.pii_masker.mask_dict(arg))
                    else:
                        masked_args.append(arg)
                record.args = tuple(masked_args)

            # Mask any extra fields that might contain PII
            if hasattr(record, "__dict__"):
                for key, value in record.__dict__.items():
                    if isinstance(value, str) and self.pii_masker._is_pii_field(key):
                        setattr(record, key, "***REDACTED***")

        except Exception as e:
            # Don't let masking errors break logging
            # Log the error to stderr and continue
            print(f"PII masking error: {e}", file=sys.stderr)

        return True


def setup_logging(log_level: str = "INFO", log_dir: str = "logs"):
    """
    Setup comprehensive logging configuration
    """
    # Create logs directory if it doesn't exist
    log_path = Path(log_dir)
    log_path.mkdir(exist_ok=True)

    # Set PYTHONUNBUFFERED to ensure logs are flushed immediately
    import os
    os.environ['PYTHONUNBUFFERED'] = '1'

    # Convert string level to logging level
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    # Create formatters
    detailed_formatter = logging.Formatter(
        fmt="%(asctime)s | %(name)s | %(levelname)-8s | %(filename)s:%(lineno)d | %(funcName)s() | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    simple_formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s", datefmt="%H:%M:%S"
    )

    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)  # Allow all levels, filter at handler level

    # Clear existing handlers
    root_logger.handlers.clear()

    # Create PII masking filter
    pii_filter = PIIMaskingFilter()

    # Console handler for immediate feedback - more selective
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(simple_formatter)

    # Add filter to console to exclude verbose SQL logs
    class ConsoleFilter(logging.Filter):
        def filter(self, record):
            # Exclude verbose SQLAlchemy logs from console
            if record.name.startswith("sqlalchemy.engine"):
                return record.levelno >= logging.WARNING
            if record.name.startswith("sqlalchemy.pool"):
                return record.levelno >= logging.WARNING
            # Allow all other logs based on level
            return record.levelno >= console_handler.level

    console_handler.addFilter(ConsoleFilter())
    console_handler.addFilter(pii_filter)  # Add PII masking
    root_logger.addHandler(console_handler)

    # File handler for all logs
    all_logs_file = log_path / "hrms_all.log"
    file_handler = logging.handlers.RotatingFileHandler(
        all_logs_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    file_handler.addFilter(pii_filter)  # Add PII masking
    root_logger.addHandler(file_handler)

    # Separate error log file
    error_logs_file = log_path / "hrms_errors.log"
    error_handler = logging.handlers.RotatingFileHandler(
        error_logs_file,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5,
        encoding="utf-8",
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(detailed_formatter)
    error_handler.addFilter(pii_filter)  # Add PII masking
    root_logger.addHandler(error_handler)

    # Database operations log
    db_logs_file = log_path / "hrms_database.log"
    db_handler = logging.handlers.RotatingFileHandler(
        db_logs_file, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"  # 5MB
    )
    db_handler.setLevel(logging.DEBUG)
    db_handler.setFormatter(detailed_formatter)
    db_handler.addFilter(pii_filter)  # Add PII masking for database logs

    # Setup database loggers - restrict console output but allow file logging
    sqlalchemy_engine_logger = logging.getLogger("sqlalchemy.engine")
    sqlalchemy_engine_logger.setLevel(logging.WARNING)  # Only show warnings/errors in console
    sqlalchemy_engine_logger.addHandler(db_handler)

    sqlalchemy_pool_logger = logging.getLogger("sqlalchemy.pool")
    sqlalchemy_pool_logger.setLevel(logging.WARNING)  # Only show warnings/errors in console
    sqlalchemy_pool_logger.addHandler(db_handler)

    # General SQLAlchemy logger
    sqlalchemy_logger = logging.getLogger("sqlalchemy")
    sqlalchemy_logger.setLevel(logging.WARNING)  # Only show warnings/errors in console
    sqlalchemy_logger.addHandler(db_handler)

    # Setup uvicorn access logger
    access_logs_file = log_path / "hrms_access.log"
    access_handler = logging.handlers.RotatingFileHandler(
        access_logs_file,
        maxBytes=5 * 1024 * 1024,  # 5MB
        backupCount=3,
        encoding="utf-8",
    )
    access_handler.setLevel(logging.INFO)
    access_handler.setFormatter(
        logging.Formatter("%(asctime)s | ACCESS | %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    )
    access_handler.addFilter(pii_filter)  # Add PII masking for access logs

    access_logger = logging.getLogger("uvicorn.access")
    access_logger.addHandler(access_handler)
    # Reduce uvicorn access logs in console for development
    if log_level.upper() == "DEBUG":
        access_logger.setLevel(logging.INFO)
    else:
        access_logger.setLevel(logging.WARNING)

    # Application logger
    app_logger = logging.getLogger("hrms")
    app_logger.setLevel(numeric_level)

    # Log startup message - more concise in production
    if log_level.upper() == "DEBUG":
        app_logger.info("=" * 60)
        app_logger.info("HRMS Application Logging Started")
        app_logger.info(f"Log Level: {log_level}")
        app_logger.info(f"Log Directory: {log_path.absolute()}")
        app_logger.info(f"Python Version: {sys.version}")
        app_logger.info(f"Started at: {datetime.now().isoformat()}")
        app_logger.info(
            f"Console SQL Logging: {'ON' if log_level.upper() == 'DEBUG' else 'OFF (Errors only)'}"
        )
        app_logger.info("=" * 60)
    else:
        app_logger.info(f"HRMS Logging started | Level: {log_level} | Dir: {log_path.absolute()}")

    return app_logger


def get_logger(name: str = None):
    """Get a logger instance"""
    if name:
        return logging.getLogger(f"hrms.{name}")
    return logging.getLogger("hrms")


def configure_uvicorn_logging():
    """Configure uvicorn loggers to use our custom logging setup"""
    # Get the root logger configuration
    root_logger = logging.getLogger()

    # Configure uvicorn loggers to use our handlers
    uvicorn_loggers = [
        'uvicorn',
        'uvicorn.access',
        'uvicorn.error'
    ]

    for logger_name in uvicorn_loggers:
        logger = logging.getLogger(logger_name)
        # Clear existing handlers
        logger.handlers.clear()
        # Set to propagate to root logger (which has our handlers)
        logger.propagate = True
        # Ensure the logger level doesn't block messages
        logger.setLevel(logging.DEBUG)


def log_exception(logger, exc_info=None, extra_context=None):
    """Log exception with context"""
    logger.error(
        f"Exception occurred: {extra_context or 'No additional context'}",
        exc_info=exc_info or True,
    )


def log_request_response(logger, request_data, response_data=None, duration=None):
    """Log request/response for debugging with PII masking"""
    pii_masker = get_pii_masker()

    # Mask PII in request data
    if isinstance(request_data, dict):
        safe_request = pii_masker.mask_dict(request_data)
    elif isinstance(request_data, str):
        safe_request = pii_masker.mask_string(request_data)
    else:
        safe_request = str(request_data)

    logger.debug(f"Request: {safe_request}")

    # Mask PII in response data
    if response_data:
        if isinstance(response_data, dict):
            safe_response = pii_masker.mask_dict(response_data)
        elif isinstance(response_data, str):
            safe_response = pii_masker.mask_string(response_data)
        else:
            safe_response = str(response_data)

        logger.debug(f"Response: {safe_response}")

    if duration:
        logger.info(f"Request processed in {duration:.3f}s")
