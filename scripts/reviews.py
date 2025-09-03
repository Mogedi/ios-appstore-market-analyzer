import logging
from typing import List, Dict, Optional
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

from helpers.config import REVIEWS_RSS
from helpers.web_requests import make_request, HTTPError
from helpers.data_validation import validate_review_data, validate_track_id, validate_country_code, validate_page_number, ValidationError

logger = logging.getLogger(__name__)
analyzer = SentimentIntensityAnalyzer()

def fetch_reviews_for_app(track_id: int, country: str, max_pages: int = 10) -> List[Dict]:
    # Validate inputs
    try:
        track_id = validate_track_id(track_id)
        country = validate_country_code(country)
        max_pages = min(max(1, int(max_pages)), 20)  # Clamp to reasonable range
    except (ValidationError, ValueError) as e:
        logger.error(f"Invalid input parameters: {e}")
        raise
        
    all_reviews = []
    for page in range(1, max_pages + 1):
        url = REVIEWS_RSS.format(page=page, track_id=track_id, country=country.lower())
        try:
            response = make_request(url)
            data = response.json()
        except HTTPError as e:
            logger.error(f"Failed to fetch reviews page {page} for app {track_id} in {country}: {e}")
            break
        except ValueError as e:
            logger.error(f"Failed to parse JSON from reviews URL {url}: {e}")
            break
        
        entries = data.get("feed", {}).get("entry", [])
        if not entries or len(entries) <= 1:
            break
        
        # First entry is app metadata; skip it
        for e in entries[1:]:
            try:
                rating_raw = e.get("im:rating", {}).get("label", "0")
                rating = int(rating_raw) if rating_raw and rating_raw.isdigit() else None
                
                # Build raw review data
                review = {
                    "trackId": track_id,
                    "country": country.upper(),
                    "date": e.get("updated", {}).get("label"),
                    "rating": rating,
                    "version": e.get("im:version", {}).get("label") if e.get("im:version") else None,
                    "title": e.get("title", {}).get("label"),
                    "body": e.get("content", {}).get("label"),
                    "author": (e.get("author", {}) or {}).get("name", {}).get("label"),
                }
                text = (review["title"] or "") + " " + (review["body"] or "")
                sentiment = analyzer.polarity_scores(text).get("compound", 0.0)
                review["sentiment"] = sentiment
                
                # Validate and sanitize review data
                try:
                    validated_review = validate_review_data(review)
                    all_reviews.append(validated_review)
                except ValidationError as ve:
                    logger.warning(f"Review validation failed for app {track_id}: {ve}")
                    continue
                    
            except (ValueError, TypeError) as e:
                logger.warning(f"Failed to parse review entry for app {track_id}: {e}")
                continue
    return all_reviews