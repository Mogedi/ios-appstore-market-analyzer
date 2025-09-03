import time
import datetime as dt
import logging
from typing import Dict, List, Optional

from helpers.config import APPLE_RSS, ITUNES_LOOKUP
from scripts.database import upsert_app, upsert_version, insert_chart_row, upsert_metrics
from helpers.web_requests import get_json, HTTPError
from helpers.data_validation import validate_app_metadata, validate_country_code, validate_chart_type, ValidationError

logger = logging.getLogger(__name__)

def fetch_chart(country: str, chart: str, limit: int = 100):
    # Validate inputs
    try:
        country = validate_country_code(country)
        chart = validate_chart_type(chart)
        limit = min(max(1, int(limit)), 100)  # Clamp between 1-100
    except (ValidationError, ValueError) as e:
        logger.error(f"Invalid input parameters: {e}")
        raise
        
    url = APPLE_RSS.format(country=country.lower(), chart=chart, limit=limit)
    try:
        data = get_json(url)
    except HTTPError as e:
        logger.error(f"Failed to fetch chart {chart} for {country}: {e}")
        raise
    items = data.get("feed", {}).get("results", [])
    for idx, item in enumerate(items, start=1):
        yield {
            "trackId": int(item["id"]),
            "rank": idx,
            "chart": chart,
            "country": country.upper(),
            "name": item.get("name"),
            "artistName": item.get("artistName"),
            "url": item.get("url"),
        }

def itunes_lookup(track_id: int, country: str = "US") -> Optional[Dict]:
    params = {"id": track_id, "country": country}
    try:
        data = get_json(ITUNES_LOOKUP, params=params)
        results = data.get("results", [])
        return results[0] if results else None
    except HTTPError as e:
        logger.error(f"Failed iTunes lookup for {track_id} in {country}: {e}")
        return None

def upsert_from_lookup(conn, track_id: int, country: str):
    meta = itunes_lookup(track_id, country=country)
    if not meta:
        logger.warning(f"No metadata found for trackId {track_id} in country {country}")
        return
    
    # Build app row with raw data
    app_row = {
        "trackId": meta.get("trackId"),
        "bundleId": meta.get("bundleId"),
        "name": meta.get("trackName"),
        "sellerName": meta.get("sellerName") or meta.get("artistName"),
        "primaryGenre": meta.get("primaryGenreName"),
        "genres": ",".join(meta.get("genres") or []),
        "contentAdvisory": meta.get("contentAdvisoryRating"),
        "price": meta.get("price"),
        "currency": meta.get("currency"),
        "description": meta.get("description"),
        "languageCodes": ",".join(meta.get("languageCodesISO2A") or []),
        "minimumOsVersion": meta.get("minimumOsVersion"),
        "supportedDevices": ",".join(meta.get("supportedDevices") or []),
        "artworkUrl": meta.get("artworkUrl512"),
    }
    
    # Validate and sanitize data
    try:
        validated_app = validate_app_metadata(app_row)
        upsert_app(conn, validated_app)
    except ValidationError as e:
        logger.error(f"Failed to validate app metadata for {track_id}: {e}")
        return
    upsert_version(conn,
                   trackId=meta.get("trackId"),
                   version=meta.get("version"),
                   releaseDate=meta.get("releaseDate"),
                   currentVersionReleaseDate=meta.get("currentVersionReleaseDate"),
                   releaseNotes=meta.get("releaseNotes"))

    # Daily metrics snapshot (rating count, average rating, version release date)
    today = dt.date.today().isoformat()
    upsert_metrics(conn, date=today, trackId=meta.get("trackId"),
                   averageUserRating=meta.get("averageUserRating"),
                   userRatingCount=meta.get("userRatingCount"),
                   currentVersionReleaseDate=meta.get("currentVersionReleaseDate"))

def harvest_daily(conn, countries: List[str], charts: List[str], sleep: float = 0.2):
    today = dt.date.today().isoformat()
    seen = set()
    for country in countries:
        for chart in charts:
            try:
                for row in fetch_chart(country, chart):
                    tid = row["trackId"]
                    if tid not in seen:
                        seen.add(tid)
                        upsert_from_lookup(conn, tid, country=country)
                        time.sleep(sleep)
                    # Always insert today's chart position (even if app seen before)
                    insert_chart_row(conn, today, country, chart, row["rank"], tid)
                time.sleep(sleep)
            except Exception as e:
                logger.error(f"Error processing {country} {chart}: {e}")
                continue
    return len(seen)