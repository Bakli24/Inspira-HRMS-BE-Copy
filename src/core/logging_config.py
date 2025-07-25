"""
Logging configuration for HRMS application
"""
import logging
import logging.handlers
import os
from datetime import datetime
from pathlib import Path
import sys

def setup_logging(log_level: str = "INFO", log_dir: str = "logs"):
    """
    Setup comprehensive logging configuration
    """
    # Create logs directory if it doesn't exist
    log_path = Path(log_dir)
    log_path.mkdir(exist_ok=True)
    
    # Convert string level to logging level
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    
    # Create formatters
    detailed_formatter = logging.Formatter(
        fmt='%(asctime)s | %(name)s | %(levelname)-8s | %(filename)s:%(lineno)d | %(funcName)s() | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    simple_formatter = logging.Formatter(
        fmt='%(asctime)s | %(levelname)-8s | %(message)s',
        datefmt='%H:%M:%S'
    )
    
    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Console handler for immediate feedback
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(simple_formatter)
    root_logger.addHandler(console_handler)
    
    # File handler for all logs
    all_logs_file = log_path / "hrms_all.log"
    file_handler = logging.handlers.RotatingFileHandler(
        all_logs_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(file_handler)
    
    # Separate error log file
    error_logs_file = log_path / "hrms_errors.log"
    error_handler = logging.handlers.RotatingFileHandler(
        error_logs_file,
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(detailed_formatter)
    root_logger.addHandler(error_handler)
    
    # Database operations log
    db_logs_file = log_path / "hrms_database.log"
    db_handler = logging.handlers.RotatingFileHandler(
        db_logs_file,
        maxBytes=5*1024*1024,  # 5MB
        backupCount=3,
        encoding='utf-8'
    )
    db_handler.setLevel(logging.DEBUG)
    db_handler.setFormatter(detailed_formatter)
    
    # Setup database logger
    db_logger = logging.getLogger("sqlalchemy")
    db_logger.setLevel(logging.INFO)
    db_logger.addHandler(db_handler)
    
    # Setup uvicorn access logger
    access_logs_file = log_path / "hrms_access.log"
    access_handler = logging.handlers.RotatingFileHandler(
        access_logs_file,
        maxBytes=5*1024*1024,  # 5MB
        backupCount=3,
        encoding='utf-8'
    )
    access_handler.setLevel(logging.INFO)
    access_handler.setFormatter(logging.Formatter(
        '%(asctime)s | ACCESS | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    ))
    
    access_logger = logging.getLogger("uvicorn.access")
    access_logger.addHandler(access_handler)
    
    # Application logger
    app_logger = logging.getLogger("hrms")
    app_logger.setLevel(numeric_level)
    
    # Log startup message
    app_logger.info("="*60)
    app_logger.info(f"HRMS Application Logging Started")
    app_logger.info(f"Log Level: {log_level}")
    app_logger.info(f"Log Directory: {log_path.absolute()}")
    app_logger.info(f"Python Version: {sys.version}")
    app_logger.info(f"Started at: {datetime.now().isoformat()}")
    app_logger.info("="*60)
    
    return app_logger


def get_logger(name: str = None):
    """Get a logger instance"""
    if name:
        return logging.getLogger(f"hrms.{name}")
    return logging.getLogger("hrms")


def log_exception(logger, exc_info=None, extra_context=None):
    """Log exception with context"""
    logger.error(
        f"Exception occurred: {extra_context or 'No additional context'}",
        exc_info=exc_info or True
    )


def log_request_response(logger, request_data, response_data=None, duration=None):
    """Log request/response for debugging"""
    logger.debug(f"Request: {request_data}")
    if response_data:
        logger.debug(f"Response: {response_data}")
    if duration:
        logger.info(f"Request processed in {duration:.3f}s")