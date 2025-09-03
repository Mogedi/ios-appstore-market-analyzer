import logging
import logging.config
import os
from typing import Optional

LOGGING_CONFIG = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S"
        },
        "detailed": {
            "format": "%(asctime)s [%(levelname)s] %(name)s:%(lineno)d - %(funcName)s(): %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S"
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "level": "INFO",
            "formatter": "standard",
            "stream": "ext://sys.stdout"
        },
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "level": "DEBUG",
            "formatter": "detailed",
            "filename": "storage/logs/copycat_finder.log",
            "maxBytes": 10485760,  # 10MB
            "backupCount": 5
        },
        "error_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "level": "ERROR",
            "formatter": "detailed",
            "filename": "storage/logs/copycat_finder_errors.log",
            "maxBytes": 10485760,
            "backupCount": 3
        }
    },
    "loggers": {
        "copycat_finder": {
            "level": "DEBUG",
            "handlers": ["console", "file", "error_file"],
            "propagate": False
        },
        "requests": {
            "level": "WARNING",
            "handlers": ["console"],
            "propagate": False
        },
        "urllib3": {
            "level": "WARNING",
            "handlers": ["console"],
            "propagate": False
        }
    },
    "root": {
        "level": "INFO",
        "handlers": ["console"]
    }
}

def setup_logging(log_level: Optional[str] = None, log_file: Optional[str] = None):
    """Setup logging configuration for the application."""
    config = LOGGING_CONFIG.copy()
    
    # Override log level if specified
    if log_level:
        level = getattr(logging, log_level.upper(), logging.INFO)
        config["loggers"]["copycat_finder"]["level"] = level
        config["handlers"]["console"]["level"] = level
    
    # Override log file if specified
    if log_file:
        config["handlers"]["file"]["filename"] = log_file
        error_log = f"{os.path.splitext(log_file)[0]}_errors{os.path.splitext(log_file)[1]}"
        config["handlers"]["error_file"]["filename"] = error_log
    
    logging.config.dictConfig(config)
    logger = logging.getLogger("copycat_finder")
    logger.info("Logging configured successfully")
    return logger

def get_logger(name: str = "copycat_finder") -> logging.Logger:
    """Get a logger instance with the specified name."""
    return logging.getLogger(name)