# Legacy constants for backward compatibility
# These will be populated from settings

from helpers.configuration import get_settings

# Initialize settings
_settings = get_settings()

# Legacy constants for backward compatibility
DEFAULT_COUNTRIES = _settings.default_countries
DEFAULT_CHARTS = _settings.default_charts
APPLE_RSS = _settings.apple_rss_url
ITUNES_LOOKUP = _settings.itunes_lookup_url
REVIEWS_RSS = _settings.reviews_rss_url