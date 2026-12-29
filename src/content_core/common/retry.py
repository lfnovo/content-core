"""
Retry decorators for handling transient failures in external operations.

This module provides pre-configured retry decorators using tenacity for different
operation types (YouTube, URL extraction, audio transcription, LLM calls, downloads).

Each decorator uses exponential backoff with jitter to prevent thundering herd problems.

Usage:
    from content_core.common.retry import retry_youtube, retry_url_api

    @retry_youtube()
    async def get_video_title(video_id):
        ...

    @retry_url_api()
    async def extract_url_jina(url):
        ...
"""

import re
import ssl
from typing import Callable, Optional
from urllib.error import URLError

import aiohttp
import requests
import youtube_transcript_api as yta  # type: ignore
from tenacity import (
    RetryError,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_random_exponential,
)

from content_core.common.exceptions import (
    ConfigurationError,
    FileOperationError,
    InvalidInputError,
    NetworkError,
    NoTranscriptFound,
    NotFoundError,
    UnsupportedTypeException,
)
from content_core.logging import logger

# Default retry configurations per operation type
DEFAULT_RETRY_CONFIG = {
    "youtube": {"max_attempts": 5, "base_delay": 2, "max_delay": 60},
    "url_api": {"max_attempts": 3, "base_delay": 1, "max_delay": 30},
    "url_network": {"max_attempts": 3, "base_delay": 0.5, "max_delay": 10},
    "audio": {"max_attempts": 3, "base_delay": 2, "max_delay": 30},
    "llm": {"max_attempts": 3, "base_delay": 1, "max_delay": 30},
    "download": {"max_attempts": 3, "base_delay": 1, "max_delay": 15},
}


def get_retry_config(operation_type: str) -> dict:
    """Get retry configuration for a specific operation type.

    Args:
        operation_type: One of 'youtube', 'url_api', 'url_network', 'audio', 'llm', 'download'

    Returns:
        dict with 'max_attempts', 'base_delay', 'max_delay'
    """
    return DEFAULT_RETRY_CONFIG.get(
        operation_type, DEFAULT_RETRY_CONFIG["url_network"]
    )


# Exceptions that should NOT be retried (permanent failures)
NON_RETRYABLE_EXCEPTIONS = (
    NoTranscriptFound,
    NotFoundError,
    ConfigurationError,
    UnsupportedTypeException,
    InvalidInputError,
    FileOperationError,
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
)


def _wraps_certificate_failure(exception: BaseException) -> bool:
    """Whether urllib or requests raised this for a certificate that failed.

    Both use the same error for other TLS failures, such as a cut connection.
    """
    if isinstance(exception, URLError):  # urllib, used by pytubefix
        return isinstance(exception.reason, ssl.SSLCertVerificationError)
    if isinstance(exception, requests.exceptions.SSLError):
        # youtube-transcript-api. The ``ssl`` error is below urllib3's own.
        inner: Optional[BaseException] = exception
        while inner is not None:
            if isinstance(inner, ssl.SSLCertVerificationError):
                return True
            inner = inner.__cause__ or inner.__context__
    return False


def is_retryable_exception(exception: BaseException) -> bool:
    """
    Determine if an exception should trigger a retry.

    Returns True for transient/network errors, False for permanent failures.
    """
    # Never retry these - they indicate permanent failures
    if isinstance(exception, NON_RETRYABLE_EXCEPTIONS):
        return False

    # A certificate that failed verification fails again. ``ssl`` and aiohttp
    # raise a ValueError for it, covered above.
    if _wraps_certificate_failure(exception):
        return False

    # Always retry network-related errors
    if isinstance(exception, NetworkError):
        return True

    # youtube-transcript-api: a blocked request (IpBlocked is a subclass) can
    # succeed on the next attempt through a rotating proxy; every other
    # CouldNotRetrieveTranscript names a state of the video (unavailable,
    # transcripts disabled, age-restricted...) that a retry will not change.
    # YouTubeRequestFailed wraps an HTTP error: judged by its status, which the
    # library keeps only as the leading code of ``reason`` ("429 Client Error").
    if isinstance(exception, yta.RequestBlocked):
        return True
    if isinstance(exception, yta.YouTubeRequestFailed):
        match = re.match(r"\s*(\d{3})\b", getattr(exception, "reason", "") or "")
        if match:
            status = int(match.group(1))
            return status >= 500 or status == 429
    elif isinstance(exception, yta.CouldNotRetrieveTranscript):
        return False
    if isinstance(exception, (aiohttp.ClientError, ConnectionError, TimeoutError, OSError)):
        # But not if it's a client error (4xx) - those are usually permanent
        if isinstance(exception, aiohttp.ClientResponseError):
            status = exception.status
            # Retry server errors (5xx) and rate limits (429)
            return status >= 500 or status == 429
        return True

    # For generic exceptions, check if they look like transient errors
    exc_msg = str(exception).lower()
    transient_indicators = [
        "timeout", "timed out", "connection", "network", "temporary",
        "unavailable", "rate limit", "too many requests", "503", "502", "500"
    ]
    return any(indicator in exc_msg for indicator in transient_indicators)


def log_retry_attempt(retry_state) -> None:
    """
    Log retry attempts with detailed information.

    This is used as the before_sleep callback for tenacity decorators.

    Args:
        retry_state: Tenacity retry state containing attempt info and exception
    """
    func_name = retry_state.fn.__name__ if retry_state.fn else "unknown"
    attempt_num = retry_state.attempt_number
    exception = retry_state.outcome.exception() if retry_state.outcome else None

    if exception:
        exc_type = type(exception).__name__
        exc_msg = str(exception)[:200]  # Truncate long messages
        logger.warning(
            f"Retry {attempt_num} for {func_name}: {exc_type}: {exc_msg}"
        )
    else:
        logger.warning(f"Retry {attempt_num} for {func_name}: unknown error")


def log_retry_exhausted(retry_state) -> None:
    """
    Log when all retry attempts have been exhausted.

    Args:
        retry_state: Tenacity retry state containing final attempt info
    """
    func_name = retry_state.fn.__name__ if retry_state.fn else "unknown"
    attempt_num = retry_state.attempt_number
    exception = retry_state.outcome.exception() if retry_state.outcome else None

    if exception:
        exc_type = type(exception).__name__
        exc_msg = str(exception)[:500]
        logger.error(
            f"All {attempt_num} retries exhausted for {func_name}: {exc_type}: {exc_msg}"
        )
    else:
        logger.error(f"All {attempt_num} retries exhausted for {func_name}")


def retry_youtube(
    max_attempts: Optional[int] = None,
    base_delay: Optional[float] = None,
    max_delay: Optional[float] = None,
) -> Callable:
    """
    Retry decorator for YouTube operations.

    Uses longer delays due to YouTube's aggressive rate limiting.
    Does NOT retry permanent failures like NoTranscriptFound.

    Args:
        max_attempts: Override max retry attempts (default from config: 5)
        base_delay: Override base delay in seconds (default from config: 2)
        max_delay: Override max delay in seconds (default from config: 60)

    Returns:
        Configured tenacity retry decorator
    """
    config = get_retry_config("youtube")
    attempts = max_attempts if max_attempts is not None else config["max_attempts"]
    base = base_delay if base_delay is not None else config["base_delay"]
    max_wait = max_delay if max_delay is not None else config["max_delay"]

    return retry(
        stop=stop_after_attempt(attempts),
        wait=wait_random_exponential(multiplier=base, max=max_wait),
        retry=retry_if_exception(is_retryable_exception),
        before_sleep=log_retry_attempt,
        reraise=True,
    )


def retry_url_api(
    max_attempts: Optional[int] = None,
    base_delay: Optional[float] = None,
    max_delay: Optional[float] = None,
) -> Callable:
    """
    Retry decorator for API-based URL extraction (Jina, Firecrawl).

    Retries on network errors and server errors (5xx, 429), but not client errors (4xx).

    Args:
        max_attempts: Override max retry attempts (default from config: 3)
        base_delay: Override base delay in seconds (default from config: 1)
        max_delay: Override max delay in seconds (default from config: 30)

    Returns:
        Configured tenacity retry decorator
    """
    config = get_retry_config("url_api")
    attempts = max_attempts if max_attempts is not None else config["max_attempts"]
    base = base_delay if base_delay is not None else config["base_delay"]
    max_wait = max_delay if max_delay is not None else config["max_delay"]

    return retry(
        stop=stop_after_attempt(attempts),
        wait=wait_random_exponential(multiplier=base, max=max_wait),
        retry=retry_if_exception(is_retryable_exception),
        before_sleep=log_retry_attempt,
        reraise=True,
    )


def retry_url_network(
    max_attempts: Optional[int] = None,
    base_delay: Optional[float] = None,
    max_delay: Optional[float] = None,
) -> Callable:
    """
    Retry decorator for network-only URL operations (BeautifulSoup, HEAD requests).

    Uses shorter delays as these are typically network-only issues.

    Args:
        max_attempts: Override max retry attempts (default from config: 3)
        base_delay: Override base delay in seconds (default from config: 0.5)
        max_delay: Override max delay in seconds (default from config: 10)

    Returns:
        Configured tenacity retry decorator
    """
    config = get_retry_config("url_network")
    attempts = max_attempts if max_attempts is not None else config["max_attempts"]
    base = base_delay if base_delay is not None else config["base_delay"]
    max_wait = max_delay if max_delay is not None else config["max_delay"]

    return retry(
        stop=stop_after_attempt(attempts),
        wait=wait_random_exponential(multiplier=base, max=max_wait),
        retry=retry_if_exception(is_retryable_exception),
        before_sleep=log_retry_attempt,
        reraise=True,
    )


def retry_audio_transcription(
    max_attempts: Optional[int] = None,
    base_delay: Optional[float] = None,
    max_delay: Optional[float] = None,
) -> Callable:
    """
    Retry decorator for audio transcription (speech-to-text API calls).

    Retries on transient errors, but not on permanent failures like invalid files.

    Args:
        max_attempts: Override max retry attempts (default from config: 3)
        base_delay: Override base delay in seconds (default from config: 2)
        max_delay: Override max delay in seconds (default from config: 30)

    Returns:
        Configured tenacity retry decorator
    """
    config = get_retry_config("audio")
    attempts = max_attempts if max_attempts is not None else config["max_attempts"]
    base = base_delay if base_delay is not None else config["base_delay"]
    max_wait = max_delay if max_delay is not None else config["max_delay"]

    return retry(
        stop=stop_after_attempt(attempts),
        wait=wait_random_exponential(multiplier=base, max=max_wait),
        retry=retry_if_exception(is_retryable_exception),
        before_sleep=log_retry_attempt,
        reraise=True,
    )


def retry_llm(
    max_attempts: Optional[int] = None,
    base_delay: Optional[float] = None,
    max_delay: Optional[float] = None,
) -> Callable:
    """
    Retry decorator for LLM API calls (summary, cleanup).

    Retries on transient errors like rate limits and timeouts, but not on
    permanent failures like invalid API keys or malformed requests.

    Args:
        max_attempts: Override max retry attempts (default from config: 3)
        base_delay: Override base delay in seconds (default from config: 1)
        max_delay: Override max delay in seconds (default from config: 30)

    Returns:
        Configured tenacity retry decorator
    """
    config = get_retry_config("llm")
    attempts = max_attempts if max_attempts is not None else config["max_attempts"]
    base = base_delay if base_delay is not None else config["base_delay"]
    max_wait = max_delay if max_delay is not None else config["max_delay"]

    return retry(
        stop=stop_after_attempt(attempts),
        wait=wait_random_exponential(multiplier=base, max=max_wait),
        retry=retry_if_exception(is_retryable_exception),
        before_sleep=log_retry_attempt,
        reraise=True,
    )


def retry_download(
    max_attempts: Optional[int] = None,
    base_delay: Optional[float] = None,
    max_delay: Optional[float] = None,
) -> Callable:
    """
    Retry decorator for remote file downloads.

    Retries on network errors and server errors (5xx, 429), but not client errors (4xx).

    Args:
        max_attempts: Override max retry attempts (default from config: 3)
        base_delay: Override base delay in seconds (default from config: 1)
        max_delay: Override max delay in seconds (default from config: 15)

    Returns:
        Configured tenacity retry decorator
    """
    config = get_retry_config("download")
    attempts = max_attempts if max_attempts is not None else config["max_attempts"]
    base = base_delay if base_delay is not None else config["base_delay"]
    max_wait = max_delay if max_delay is not None else config["max_delay"]

    return retry(
        stop=stop_after_attempt(attempts),
        wait=wait_random_exponential(multiplier=base, max=max_wait),
        retry=retry_if_exception(is_retryable_exception),
        before_sleep=log_retry_attempt,
        reraise=True,
    )


# Export RetryError for use in exception handling
__all__ = [
    "retry_youtube",
    "retry_url_api",
    "retry_url_network",
    "retry_audio_transcription",
    "retry_llm",
    "retry_download",
    "log_retry_attempt",
    "log_retry_exhausted",
    "RetryError",
]
