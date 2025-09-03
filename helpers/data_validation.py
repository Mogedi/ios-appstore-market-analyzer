import re
import logging
from typing import Any, Dict, List, Optional, Union
from datetime import datetime

logger = logging.getLogger(__name__)

class ValidationError(Exception):
    """Custom exception for validation errors"""
    pass

def validate_country_code(country: str) -> str:
    """Validate and normalize country code (2-letter ISO)"""
    if not country or not isinstance(country, str):
        raise ValidationError("Country code must be a non-empty string")
    
    country = country.strip().upper()
    if len(country) != 2:
        raise ValidationError(f"Country code must be 2 characters, got: {country}")
    
    if not country.isalpha():
        raise ValidationError(f"Country code must contain only letters, got: {country}")
    
    return country

def validate_track_id(track_id: Union[str, int]) -> int:
    """Validate and convert track ID to integer"""
    if not track_id:
        raise ValidationError("Track ID cannot be empty")
    
    try:
        track_id_int = int(track_id)
        if track_id_int <= 0:
            raise ValidationError(f"Track ID must be positive, got: {track_id_int}")
        return track_id_int
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid track ID format: {track_id}")

def validate_chart_type(chart: str) -> str:
    """Validate chart type"""
    if not chart or not isinstance(chart, str):
        raise ValidationError("Chart type must be a non-empty string")
    
    chart = chart.strip().lower()
    valid_charts = ["top-free", "top-paid", "top-grossing"]
    
    if chart not in valid_charts:
        raise ValidationError(f"Invalid chart type: {chart}. Must be one of: {valid_charts}")
    
    return chart

def validate_rating(rating: Union[str, int, float]) -> Optional[int]:
    """Validate and convert rating to integer (1-5 scale)"""
    if rating is None or rating == "":
        return None
    
    try:
        rating_int = int(float(rating))  # Handle strings like "4.0"
        if not 1 <= rating_int <= 5:
            raise ValidationError(f"Rating must be between 1 and 5, got: {rating_int}")
        return rating_int
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid rating format: {rating}")

def sanitize_text(text: Optional[str], max_length: int = 10000) -> Optional[str]:
    """Sanitize text content by removing potentially harmful characters"""
    if not text:
        return None
    
    if not isinstance(text, str):
        text = str(text)
    
    # Remove null bytes and other control characters
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x84\x86-\x9f]', '', text)
    
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    
    # Truncate if too long
    if len(text) > max_length:
        logger.warning(f"Text truncated from {len(text)} to {max_length} characters")
        text = text[:max_length]
    
    return text if text else None

def validate_date_string(date_str: Optional[str]) -> Optional[str]:
    """Validate date string format"""
    if not date_str:
        return None
    
    if not isinstance(date_str, str):
        date_str = str(date_str)
    
    date_str = date_str.strip()
    
    # Try common date formats
    formats = [
        "%Y-%m-%d",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S.%fZ"
    ]
    
    for fmt in formats:
        try:
            datetime.strptime(date_str, fmt)
            return date_str
        except ValueError:
            continue
    
    logger.warning(f"Could not parse date string: {date_str}")
    return date_str  # Return as-is if we can't parse it

def validate_app_metadata(app_data: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and sanitize app metadata"""
    validated = {}
    
    # Required fields
    if "trackId" not in app_data:
        raise ValidationError("App data missing required field: trackId")
    
    validated["trackId"] = validate_track_id(app_data["trackId"])
    
    # String fields with sanitization
    string_fields = [
        ("bundleId", 200),
        ("name", 500),
        ("sellerName", 200),
        ("primaryGenre", 100),
        ("contentAdvisory", 50),
        ("currency", 10),
        ("minimumOsVersion", 20),
        ("artworkUrl", 500)
    ]
    
    for field, max_len in string_fields:
        if field in app_data:
            validated[field] = sanitize_text(app_data.get(field), max_len)
    
    # Text fields (longer content)
    if "description" in app_data:
        validated["description"] = sanitize_text(app_data["description"], 10000)
    
    # Comma-separated lists
    for field in ["genres", "languageCodes", "supportedDevices"]:
        if field in app_data and app_data[field]:
            value = str(app_data[field])
            validated[field] = sanitize_text(value, 2000)
    
    # Numeric fields
    if "price" in app_data:
        try:
            price = float(app_data["price"])
            validated["price"] = max(0.0, price)  # Ensure non-negative
        except (ValueError, TypeError):
            logger.warning(f"Invalid price value: {app_data['price']}")
            validated["price"] = None
    
    return validated

def validate_review_data(review_data: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and sanitize review data"""
    validated = {}
    
    # Required fields
    for field in ["trackId", "country"]:
        if field not in review_data:
            raise ValidationError(f"Review data missing required field: {field}")
    
    validated["trackId"] = validate_track_id(review_data["trackId"])
    validated["country"] = validate_country_code(review_data["country"])
    
    # Optional rating
    if "rating" in review_data:
        validated["rating"] = validate_rating(review_data["rating"])
    
    # Text fields
    validated["title"] = sanitize_text(review_data.get("title"), 500)
    validated["body"] = sanitize_text(review_data.get("body"), 5000)
    validated["author"] = sanitize_text(review_data.get("author"), 200)
    validated["version"] = sanitize_text(review_data.get("version"), 50)
    
    # Date
    validated["date"] = validate_date_string(review_data.get("date"))
    
    # Sentiment score
    if "sentiment" in review_data:
        try:
            sentiment = float(review_data["sentiment"])
            # Clamp to reasonable range
            validated["sentiment"] = max(-1.0, min(1.0, sentiment))
        except (ValueError, TypeError):
            logger.warning(f"Invalid sentiment value: {review_data['sentiment']}")
            validated["sentiment"] = 0.0
    
    return validated

def validate_positive_number(value: Union[str, int, float], field_name: str) -> float:
    """Validate that a value is a positive number"""
    try:
        num_value = float(value)
        if num_value <= 0:
            raise ValidationError(f"{field_name} must be positive, got: {num_value}")
        return num_value
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid {field_name} format: {value}")

def validate_page_number(page: Union[str, int]) -> int:
    """Validate page number for API requests"""
    try:
        page_int = int(page)
        if not 1 <= page_int <= 100:  # Reasonable limit
            raise ValidationError(f"Page number must be between 1 and 100, got: {page_int}")
        return page_int
    except (ValueError, TypeError):
        raise ValidationError(f"Invalid page number format: {page}")