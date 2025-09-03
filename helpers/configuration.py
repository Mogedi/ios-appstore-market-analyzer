import os
import logging
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class DatabaseConfig:
    """Database configuration settings"""
    path: str = "storage/databases/appstore.sqlite"
    timeout: int = 30
    check_same_thread: bool = False
    
@dataclass  
class APIConfig:
    """API configuration settings"""
    request_timeout: int = 20
    max_retries: int = 3
    retry_backoff: float = 1.0
    rate_limit_sleep: float = 0.15
    
@dataclass
class LoggingConfig:
    """Logging configuration settings"""
    level: str = "INFO"
    file_path: Optional[str] = None
    max_file_size: int = 10 * 1024 * 1024  # 10MB
    backup_count: int = 5
    
@dataclass
class ProcessingConfig:
    """Data processing configuration"""
    max_pages_per_app: int = 10
    max_reviews_per_app: int = 1000
    chart_limit: int = 100
    max_apps_per_batch: Optional[int] = None
    
    # Analysis scoring weights
    momentum_weight: float = 1.2
    pain_weight: float = 1.0
    iteration_weight: float = 0.8
    localization_penalty: float = 0.6

@dataclass
class Settings:
    """Main application settings"""
    database: DatabaseConfig
    api: APIConfig
    logging: LoggingConfig
    processing: ProcessingConfig
    
    # Default countries and charts
    default_countries: List[str]
    default_charts: List[str]
    
    # Apple API endpoints
    apple_rss_url: str
    itunes_lookup_url: str
    reviews_rss_url: str

def load_settings() -> Settings:
    """Load settings from environment variables with fallback to defaults"""
    
    # Database settings
    database = DatabaseConfig(
        path=os.getenv("COPYCAT_DB_PATH", "storage/databases/appstore.sqlite"),
        timeout=int(os.getenv("COPYCAT_DB_TIMEOUT", "30")),
        check_same_thread=os.getenv("COPYCAT_DB_CHECK_SAME_THREAD", "false").lower() == "true"
    )
    
    # API settings - Updated for optimal balance of speed vs. reliability  
    api = APIConfig(
        request_timeout=int(os.getenv("COPYCAT_REQUEST_TIMEOUT", "20")),
        max_retries=int(os.getenv("COPYCAT_MAX_RETRIES", "3")),
        retry_backoff=float(os.getenv("COPYCAT_RETRY_BACKOFF", "1.0")),
        rate_limit_sleep=float(os.getenv("COPYCAT_RATE_LIMIT_SLEEP", "0.2"))  # Aligned with CLI harvest default
    )
    
    # Logging settings
    logging_config = LoggingConfig(
        level=os.getenv("COPYCAT_LOG_LEVEL", "INFO").upper(),
        file_path=os.getenv("COPYCAT_LOG_FILE"),
        max_file_size=int(os.getenv("COPYCAT_LOG_MAX_SIZE", str(10 * 1024 * 1024))),
        backup_count=int(os.getenv("COPYCAT_LOG_BACKUP_COUNT", "5"))
    )
    
    # Processing settings - Updated defaults for optimal balance of quality vs. performance
    processing = ProcessingConfig(
        max_pages_per_app=int(os.getenv("COPYCAT_MAX_PAGES", "3")),  # Aligned with CLI default
        max_reviews_per_app=int(os.getenv("COPYCAT_MAX_REVIEWS", "500")),  # Aligned with CLI default
        chart_limit=int(os.getenv("COPYCAT_CHART_LIMIT", "100")),
        max_apps_per_batch=_parse_optional_int(os.getenv("COPYCAT_MAX_APPS_BATCH")),
        momentum_weight=float(os.getenv("COPYCAT_MOMENTUM_WEIGHT", "1.2")),
        pain_weight=float(os.getenv("COPYCAT_PAIN_WEIGHT", "1.0")),
        iteration_weight=float(os.getenv("COPYCAT_ITERATION_WEIGHT", "0.8")),
        localization_penalty=float(os.getenv("COPYCAT_LOCALIZATION_PENALTY", "0.6"))
    )
    
    # Default countries - Optimized for top markets by revenue and data quality
    default_countries = _parse_comma_list(
        os.getenv("COPYCAT_DEFAULT_COUNTRIES", 
                 "US,GB,DE,FR,JP")  # Top 5 markets for balanced analysis
    )
    default_charts = _parse_comma_list(
        os.getenv("COPYCAT_DEFAULT_CHARTS", "top-free,top-paid")
    )
    
    # API URLs
    apple_rss_url = os.getenv(
        "COPYCAT_APPLE_RSS_URL", 
        "https://rss.marketingtools.apple.com/api/v2/{country}/apps/{chart}/{limit}/apps.json"
    )
    itunes_lookup_url = os.getenv(
        "COPYCAT_ITUNES_LOOKUP_URL", 
        "https://itunes.apple.com/lookup"
    )
    reviews_rss_url = os.getenv(
        "COPYCAT_REVIEWS_RSS_URL",
        "https://itunes.apple.com/rss/customerreviews/page={page}/id={track_id}/sortby=mostrecent/json?l=en&cc={country}"
    )
    
    settings = Settings(
        database=database,
        api=api,
        logging=logging_config,
        processing=processing,
        default_countries=default_countries,
        default_charts=default_charts,
        apple_rss_url=apple_rss_url,
        itunes_lookup_url=itunes_lookup_url,
        reviews_rss_url=reviews_rss_url
    )
    
    logger.info("Settings loaded successfully")
    return settings

def _parse_comma_list(value: str) -> List[str]:
    """Parse comma-separated string into list"""
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]

def _parse_optional_int(value: Optional[str]) -> Optional[int]:
    """Parse string to int, returning None if invalid"""
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        logger.warning(f"Invalid integer value: {value}")
        return None

def get_env_info() -> Dict[str, Any]:
    """Get information about current environment configuration"""
    env_vars = {}
    for key, value in os.environ.items():
        if key.startswith("COPYCAT_"):
            env_vars[key] = value
    
    return {
        "environment_variables": env_vars,
        "python_version": os.sys.version,
        "platform": os.name,
        "working_directory": os.getcwd()
    }

# Global settings instance
_settings: Optional[Settings] = None

def get_settings() -> Settings:
    """Get the global settings instance, loading if necessary"""
    global _settings
    if _settings is None:
        _settings = load_settings()
    return _settings

def reset_settings():
    """Reset settings (useful for testing)"""
    global _settings
    _settings = None