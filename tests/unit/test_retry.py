"""
Unit tests for retry decorators and configuration.

Tests the retry module including:
- Configuration loading and environment variable overrides
- Decorator behavior (retries, backoff, logging)
- Exception handling after retry exhaustion
"""
import ssl
from unittest.mock import MagicMock, patch
from urllib.error import URLError

import aiohttp
import pytest
import requests
import urllib3

from content_core import NoTranscriptFound, NotFoundError
from content_core.common.retry import (
    is_retryable_exception,
    log_retry_attempt,
    retry_audio_transcription,
    retry_download,
    retry_llm,
    retry_url_api,
    retry_url_network,
    retry_youtube,
)
from content_core.common.retry import (
    DEFAULT_RETRY_CONFIG,
    get_retry_config,
)


class TestRetryConfig:
    """Tests for retry configuration loading."""

    def test_default_config_values(self):
        """Test that default configuration values are correct."""
        assert DEFAULT_RETRY_CONFIG["youtube"] == {
            "max_attempts": 5,
            "base_delay": 2,
            "max_delay": 60,
        }
        assert DEFAULT_RETRY_CONFIG["url_api"] == {
            "max_attempts": 3,
            "base_delay": 1,
            "max_delay": 30,
        }
        assert DEFAULT_RETRY_CONFIG["url_network"] == {
            "max_attempts": 3,
            "base_delay": 0.5,
            "max_delay": 10,
        }
        assert DEFAULT_RETRY_CONFIG["audio"] == {
            "max_attempts": 3,
            "base_delay": 2,
            "max_delay": 30,
        }
        assert DEFAULT_RETRY_CONFIG["llm"] == {
            "max_attempts": 3,
            "base_delay": 1,
            "max_delay": 30,
        }
        assert DEFAULT_RETRY_CONFIG["download"] == {
            "max_attempts": 3,
            "base_delay": 1,
            "max_delay": 15,
        }

    def test_get_retry_config_returns_defaults(self):
        """Test get_retry_config returns default values when no overrides."""
        config = get_retry_config("youtube")
        assert config["max_attempts"] == 5
        assert config["base_delay"] == 2
        assert config["max_delay"] == 60

    def test_get_retry_config_unknown_operation(self):
        """Test that unknown operation types fall back to url_network."""
        config = get_retry_config("unknown_operation")
        # Should return url_network defaults
        assert config["max_attempts"] == 3
        assert config["base_delay"] == 0.5


class TestRetryDecorators:
    """Tests for retry decorator behavior."""

    @pytest.mark.asyncio
    async def test_retry_youtube_success_first_try(self):
        """Test successful function call on first try."""
        call_count = 0

        @retry_youtube(max_attempts=3)
        async def mock_youtube_call():
            nonlocal call_count
            call_count += 1
            return "success"

        result = await mock_youtube_call()
        assert result == "success"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_retry_youtube_success_after_retry(self):
        """Test successful function call after one retry."""
        call_count = 0

        @retry_youtube(max_attempts=3, base_delay=0.01, max_delay=0.02)
        async def mock_youtube_call():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise aiohttp.ClientError("Temporary error")
            return "success"

        result = await mock_youtube_call()
        assert result == "success"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_youtube_exhausts_retries(self):
        """Test that function fails after exhausting retries."""
        call_count = 0

        @retry_youtube(max_attempts=3, base_delay=0.01, max_delay=0.02)
        async def mock_youtube_call():
            nonlocal call_count
            call_count += 1
            raise aiohttp.ClientError("Persistent error")

        with pytest.raises(aiohttp.ClientError):
            await mock_youtube_call()

        assert call_count == 3

    @pytest.mark.asyncio
    async def test_retry_url_network_retries_on_connection_error(self):
        """Test URL network retry on ConnectionError."""
        call_count = 0

        @retry_url_network(max_attempts=3, base_delay=0.01, max_delay=0.02)
        async def mock_url_call():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Connection failed")
            return "connected"

        result = await mock_url_call()
        assert result == "connected"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_retry_url_network_retries_on_timeout(self):
        """Test URL network retry on TimeoutError."""
        call_count = 0

        @retry_url_network(max_attempts=2, base_delay=0.01, max_delay=0.02)
        async def mock_url_call():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise TimeoutError("Request timed out")
            return "completed"

        result = await mock_url_call()
        assert result == "completed"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_url_api_success(self):
        """Test URL API retry decorator."""
        call_count = 0

        @retry_url_api(max_attempts=3, base_delay=0.01, max_delay=0.02)
        async def mock_api_call():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ConnectionError("API connection error")
            return {"data": "success"}

        result = await mock_api_call()
        assert result == {"data": "success"}
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_audio_transcription(self):
        """Test audio transcription retry decorator."""
        call_count = 0

        @retry_audio_transcription(max_attempts=3, base_delay=0.01, max_delay=0.02)
        async def mock_transcribe():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise TimeoutError("Transcription timeout")
            return "transcribed text"

        result = await mock_transcribe()
        assert result == "transcribed text"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_llm_success(self):
        """Test LLM retry decorator."""
        call_count = 0

        @retry_llm(max_attempts=3, base_delay=0.01, max_delay=0.02)
        async def mock_llm_call():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise Exception("LLM API rate limit exceeded")
            return "LLM response"

        result = await mock_llm_call()
        assert result == "LLM response"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_download_success(self):
        """Test download retry decorator."""
        call_count = 0

        @retry_download(max_attempts=3, base_delay=0.01, max_delay=0.02)
        async def mock_download():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise aiohttp.ClientError("Download failed")
            return b"file content"

        result = await mock_download()
        assert result == b"file content"
        assert call_count == 2


class TestLogRetryAttempt:
    """Tests for retry logging."""

    def test_log_retry_attempt_with_exception(self):
        """Test that retry attempts are logged with exception details."""
        mock_state = MagicMock()
        mock_state.fn.__name__ = "test_function"
        mock_state.attempt_number = 2
        mock_state.outcome.exception.return_value = ValueError("Test error")

        with patch("content_core.common.retry.logger") as mock_logger:
            log_retry_attempt(mock_state)
            mock_logger.warning.assert_called_once()
            call_args = mock_logger.warning.call_args[0][0]
            assert "Retry 2" in call_args
            assert "test_function" in call_args
            assert "ValueError" in call_args

    def test_log_retry_attempt_no_exception(self):
        """Test logging when no exception is available."""
        mock_state = MagicMock()
        mock_state.fn.__name__ = "test_function"
        mock_state.attempt_number = 1
        mock_state.outcome = None

        with patch("content_core.common.retry.logger") as mock_logger:
            log_retry_attempt(mock_state)
            mock_logger.warning.assert_called_once()
            call_args = mock_logger.warning.call_args[0][0]
            assert "unknown error" in call_args


class TestSyncDecorators:
    """Tests for sync function retry decorators."""

    def test_retry_youtube_sync_function(self):
        """Test that retry decorators work with sync functions."""
        call_count = 0

        @retry_youtube(max_attempts=3, base_delay=0.01, max_delay=0.02)
        def mock_sync_call():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ConnectionError("Sync connection error")
            return "sync success"

        result = mock_sync_call()
        assert result == "sync success"
        assert call_count == 2


class TestIsRetryableException:
    """Tests for the is_retryable_exception function."""

    def test_network_errors_are_retryable(self):
        """Test that network-related errors are retryable."""
        assert is_retryable_exception(ConnectionError("Connection refused"))
        assert is_retryable_exception(TimeoutError("Request timed out"))
        assert is_retryable_exception(OSError("Network unreachable"))

    def test_aiohttp_client_error_is_retryable(self):
        """Test that generic aiohttp client errors are retryable."""
        assert is_retryable_exception(aiohttp.ClientError("Client error"))

    def test_permanent_failures_not_retryable(self):
        """Test that permanent failures are not retried."""
        assert not is_retryable_exception(NoTranscriptFound("No transcript"))
        assert not is_retryable_exception(NotFoundError("Resource not found"))
        assert not is_retryable_exception(ValueError("Invalid value"))
        assert not is_retryable_exception(TypeError("Wrong type"))
        assert not is_retryable_exception(KeyError("Missing key"))
        assert not is_retryable_exception(AttributeError("No attribute"))

    def test_certificate_failure_not_retryable(self):
        """urllib wraps it in an OSError, which is retried for any other reason."""
        bad_certificate = ssl.SSLCertVerificationError("self-signed certificate")
        assert not is_retryable_exception(bad_certificate)
        assert not is_retryable_exception(URLError(bad_certificate))
        assert is_retryable_exception(URLError(ssl.SSLEOFError("connection cut")))
        assert is_retryable_exception(URLError("Name or service not known"))

    @pytest.mark.parametrize(
        "tls_error, retryable",
        [
            (ssl.SSLCertVerificationError("self-signed certificate"), False),
            (ssl.SSLEOFError("connection cut"), True),
        ],
    )
    def test_requests_certificate_failure_not_retryable(self, tls_error, retryable):
        """requests has one SSLError for both; the cause is below urllib3's errors."""

        class FailedHandshake(urllib3.connection.HTTPSConnection):
            def connect(self):
                raise tls_error

        with (
            patch.object(
                urllib3.HTTPSConnectionPool, "ConnectionCls", FailedHandshake
            ),
            pytest.raises(requests.exceptions.SSLError) as exc_info,
        ):
            session = requests.Session()
            session.trust_env = False
            session.get("https://example.invalid/")
        assert is_retryable_exception(exc_info.value) is retryable

    def test_taxonomy_classification(self):
        """NetworkError retries; tested permanent taxonomy failures ignore transient-looking messages."""
        from content_core.common.exceptions import (
            ConfigurationError,
            FileOperationError,
            InvalidInputError,
            NetworkError,
            UnsupportedTypeException,
        )

        assert is_retryable_exception(NetworkError("dns failure"))
        # Even with a transient-looking message, these are permanent.
        assert not is_retryable_exception(ConfigurationError("connection timeout"))
        assert not is_retryable_exception(UnsupportedTypeException("503"))
        assert not is_retryable_exception(InvalidInputError("network"))
        assert not is_retryable_exception(FileOperationError("ffprobe timeout"))

    def test_generic_exception_with_transient_message_is_retryable(self):
        """Test that generic exceptions with transient-looking messages are retried."""
        assert is_retryable_exception(Exception("Connection timeout"))
        assert is_retryable_exception(Exception("Network unreachable"))
        assert is_retryable_exception(Exception("Service temporarily unavailable"))
        assert is_retryable_exception(Exception("Rate limit exceeded"))
        assert is_retryable_exception(Exception("Too many requests"))
        assert is_retryable_exception(Exception("503 Service Unavailable"))

    def test_youtube_blocks_retryable_by_type(self):
        """Blocks are retried by type, not by the wording of their message."""
        import youtube_transcript_api as yta

        for exc in (yta.IpBlocked("vid"), yta.RequestBlocked("vid")):
            assert is_retryable_exception(exc)
            with patch.object(type(exc), "__str__", lambda self: "blocked"):
                assert is_retryable_exception(exc)

    def test_youtube_video_states_not_retryable(self):
        """A state of the video will not change on retry, whatever the message says."""
        import youtube_transcript_api as yta

        for exc in (
            yta.VideoUnavailable("vid"),
            yta.TranscriptsDisabled("vid"),
            yta.AgeRestricted("vid"),
            yta.InvalidVideoId("vid"),
        ):
            with patch.object(
                type(exc), "__str__", lambda self: "temporarily unavailable"
            ):
                assert not is_retryable_exception(exc)

    def test_youtube_request_failed_judged_by_status(self):
        """YouTubeRequestFailed retries 429/5xx and not other 4xx, by status."""
        import requests
        import youtube_transcript_api as yta

        def failed(reason):
            return yta.YouTubeRequestFailed("vid", requests.HTTPError(reason))

        assert is_retryable_exception(failed("429 Client Error: Too Many Requests"))
        assert is_retryable_exception(failed("502 Server Error: Bad Gateway"))
        assert not is_retryable_exception(failed("403 Client Error: Forbidden"))

    def test_generic_exception_without_transient_message_not_retryable(self):
        """Test that generic exceptions without transient indicators are not retried."""
        assert not is_retryable_exception(Exception("Invalid input"))
        assert not is_retryable_exception(Exception("Not found"))
        assert not is_retryable_exception(Exception("Permission denied"))


class TestNoTranscriptFoundNotRetried:
    """Tests that NoTranscriptFound exceptions are not retried."""

    @pytest.mark.asyncio
    async def test_no_transcript_found_not_retried(self):
        """Test that NoTranscriptFound is immediately raised without retry."""
        call_count = 0

        @retry_youtube(max_attempts=5, base_delay=0.01, max_delay=0.02)
        async def mock_transcript_fetch():
            nonlocal call_count
            call_count += 1
            raise NoTranscriptFound("No transcript available for this video")

        with pytest.raises(NoTranscriptFound):
            await mock_transcript_fetch()

        # Should only be called once since NoTranscriptFound is not retryable
        assert call_count == 1


class TestRetryConfigAllOperations:
    """Test retry config for all operation types."""

    @pytest.mark.parametrize(
        "operation_type",
        ["youtube", "url_api", "url_network", "audio", "llm", "download"],
    )
    def test_get_retry_config_all_types(self, operation_type):
        """Test that all operation types return valid config."""
        config = get_retry_config(operation_type)
        assert "max_attempts" in config
        assert "base_delay" in config
        assert "max_delay" in config
        assert isinstance(config["max_attempts"], int)
        assert isinstance(config["base_delay"], (int, float))
        assert isinstance(config["max_delay"], (int, float))
