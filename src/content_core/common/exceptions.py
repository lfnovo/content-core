"""The public exception taxonomy for ``extract_content``.

Per the raise/degrade boundary in ``decisions/D-007-raise-or-degrade.md``, total failure raises
one of these; degradation only exists within a single source. Every one
derives from ``ContentCoreError``, the single handler for typed failures.
"""


class ContentCoreError(Exception):
    """Base exception for content-core errors."""

    pass


class UnsupportedTypeException(ContentCoreError):
    """Raised when a file/MIME type is not one we route."""

    pass


class InvalidInputError(ContentCoreError):
    """Raised when no source is provided, or the input is malformed."""

    pass


class ConfigurationError(ContentCoreError):
    """Raised when a configuration cannot be honored."""

    pass


class NotFoundError(ContentCoreError):
    """Raised when a requested resource is not found."""

    pass


class NoTranscriptFound(ContentCoreError):
    """Raised when no usable transcript is found for a video."""

    pass


class NetworkError(ContentCoreError):
    """Raised on a connection, timeout, or DNS failure."""

    pass


class ExternalServiceError(ContentCoreError):
    """Raised when an external service fails.

    Covers Firecrawl, Jina, STT and LLM providers, including their
    authentication and rate-limit responses -- the caller's remedy is the
    same in every case (check the provider); the message carries the detail.
    """

    pass


class FileOperationError(ContentCoreError):
    """Raised when a routed file exists but parsing or processing failed."""

    pass


class AudioTranscriptionError(ExternalServiceError):
    """Safe progress information for a checkpointed transcription failure."""

    def __init__(self, chunk: int, total: int, saved: int, status: int | None = None):
        self.chunk = chunk
        self.total = total
        self.saved = saved
        self.status = status
        detail = f"HTTP {status}" if status else "provider request failed"
        super().__init__(
            f"Audio chunk {chunk}/{total} failed ({detail}); {saved} chunks saved. "
            "Check provider status before retrying this source; saved chunks will be reused."
        )

    def __reduce__(self):
        """Preserve structured progress when copied or sent between processes."""
        return (self.__class__, (self.chunk, self.total, self.saved, self.status))
