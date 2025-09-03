import requests
import logging
from typing import Dict, Any, Optional
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from requests.exceptions import RequestException, Timeout, ConnectionError, HTTPError

logger = logging.getLogger(__name__)

class HTTPError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None, response_text: Optional[str] = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_text = response_text

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    retry=retry_if_exception_type((RequestException, Timeout, ConnectionError))
)
def make_request(
    url: str,
    method: str = "GET",
    params: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    timeout: int = 20,
    **kwargs
) -> requests.Response:
    try:
        logger.debug(f"Making {method} request to {url} with params: {params}")
        response = requests.request(
            method=method,
            url=url,
            params=params,
            headers=headers,
            timeout=timeout,
            **kwargs
        )
        response.raise_for_status()
        logger.debug(f"Request successful: {response.status_code}")
        return response
    except HTTPError as e:
        logger.error(f"HTTP error for {url}: {e.status_code} - {e.response_text}")
        raise HTTPError(
            f"HTTP {e.response.status_code} error for {url}",
            status_code=e.response.status_code,
            response_text=e.response.text
        )
    except Timeout:
        logger.error(f"Timeout error for {url}")
        raise
    except ConnectionError:
        logger.error(f"Connection error for {url}")
        raise
    except RequestException as e:
        logger.error(f"Request error for {url}: {str(e)}")
        raise

def get_json(url: str, params: Optional[Dict[str, Any]] = None, timeout: int = 20) -> Dict[str, Any]:
    try:
        response = make_request(url, params=params, timeout=timeout)
        return response.json()
    except ValueError as e:
        logger.error(f"Failed to parse JSON from {url}: {str(e)}")
        raise HTTPError(f"Invalid JSON response from {url}: {str(e)}")