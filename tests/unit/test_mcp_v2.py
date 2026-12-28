"""Tests for the MCP server v2."""
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from content_core.mcp.server import extract_content as _extract_tool
from content_core.mcp.server import summarize_content as _summarize_tool

# In fastmcp 3.x, @mcp.tool returns the function directly
# In fastmcp 2.x, it returned a FunctionTool wrapper with a .fn attribute
extract_content_fn = getattr(_extract_tool, "fn", _extract_tool)
summarize_content_fn = getattr(_summarize_tool, "fn", _summarize_tool)


class TestExtractContent:
    @pytest.mark.asyncio
    async def test_extract_url(self):
        with patch(
            "content_core.extraction.extract_content", new_callable=AsyncMock
        ) as mock:
            from content_core.common.state import ExtractionOutput

            mock.return_value = ExtractionOutput(content="extracted text")
            result = await extract_content_fn(url="https://example.com")
            assert result == "extracted text"

    @pytest.mark.asyncio
    async def test_extract_file(self):
        with patch(
            "content_core.extraction.extract_content", new_callable=AsyncMock
        ) as mock:
            from content_core.common.state import ExtractionOutput

            mock.return_value = ExtractionOutput(content="file content")
            result = await extract_content_fn(file_path="/tmp/test.pdf")
            assert result == "file content"

    @pytest.mark.asyncio
    async def test_no_params_returns_error(self):
        result = await extract_content_fn()
        assert "Error" in result

    @pytest.mark.asyncio
    async def test_both_params_returns_error(self):
        result = await extract_content_fn(
            url="https://example.com", file_path="/tmp/test.pdf"
        )
        assert "Error" in result

    @pytest.mark.asyncio
    async def test_engine_param_forwarded(self):
        with patch(
            "content_core.extraction.extract_content", new_callable=AsyncMock
        ) as mock_extract, patch(
            "content_core.config.ContentCoreConfig"
        ) as mock_config:
            from content_core.common.state import ExtractionOutput

            mock_extract.return_value = ExtractionOutput(content="text")
            await extract_content_fn(url="https://example.com", engine="firecrawl")
            mock_config.assert_called_once_with(url_engine="firecrawl")

    @pytest.mark.asyncio
    async def test_invalid_url_engine_returns_error(self):
        result = await extract_content_fn(url="https://example.com", engine="jinaa")
        assert "Error" in result
        for valid in ("auto", "simple", "firecrawl", "jina", "crawl4ai", "specstream"):
            assert valid in result

    @pytest.mark.asyncio
    async def test_document_engine_rejected_for_url(self):
        """A URL takes URL engines only — matching the CLI's contract."""
        result = await extract_content_fn(url="https://example.com/a.pdf", engine="docling")
        assert "Error" in result
        assert "Invalid URL engine" in result

    @pytest.mark.asyncio
    async def test_invalid_document_engine_returns_error(self):
        result = await extract_content_fn(file_path="/tmp/test.pdf", engine="firecrawl")
        assert "Error" in result
        for valid in ("auto", "simple", "docling"):
            assert valid in result

    @pytest.mark.asyncio
    async def test_extract_error(self):
        with patch(
            "content_core.extraction.extract_content", new_callable=AsyncMock
        ) as mock:
            mock.side_effect = Exception("Network error")
            result = await extract_content_fn(url="https://example.com")
            assert "Error" in result
            assert "Network error" in result

    @pytest.mark.asyncio
    async def test_extract_file_with_engine_routes_to_document_engine(self):
        """engine param with file_path should set document_engine, not url_engine."""
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content", new_callable=AsyncMock
        ) as mock:
            mock.return_value = ExtractionOutput(content="ok")
            await extract_content_fn(file_path="/tmp/test.pdf", engine="docling")
            _, kwargs = mock.call_args
            assert kwargs["config"].document_engine == "docling"

    @pytest.mark.asyncio
    async def test_extract_with_docling_flags(self):
        """Docling enrichment flags should be passed to config."""
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content", new_callable=AsyncMock
        ) as mock:
            mock.return_value = ExtractionOutput(content="ok")
            await extract_content_fn(
                file_path="/tmp/test.pdf",
                engine="docling",
                formulas=True,
                pictures=True,
            )
            _, kwargs = mock.call_args
            assert kwargs["config"].docling_formulas is True
            assert kwargs["config"].docling_vision is True


API_KEY_HINT = "Summarization requires a valid LLM API key"


class TestSummarizeContent:
    @pytest.mark.asyncio
    async def test_summarize(self):
        with patch(
            "content_core.content.summary.summarize", new_callable=AsyncMock
        ) as mock:
            mock.return_value = "summary text"
            result = await summarize_content_fn(
                content="long text", context="bullet points"
            )
            assert result == "summary text"
            mock.assert_called_once_with("long text", "bullet points")

    @pytest.mark.asyncio
    async def test_summarize_error(self):
        with patch(
            "content_core.content.summary.summarize", new_callable=AsyncMock
        ) as mock:
            mock.side_effect = Exception("LLM failed")
            result = await summarize_content_fn(content="text")
            assert "Error" in result

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "message",
        [
            "OpenAI API key not found",
            "Set the ANTHROPIC_API_KEY environment variable.",
            "OpenAI API error: Missing Authentication header",
            "OpenAI API error: No auth credentials found",
            "401 Unauthorized",
            "Failed to authenticate",
            "Request could not be authenticated",
            "No API keys configured",
            "InvalidApiKey",
        ],
    )
    async def test_api_key_error_gets_the_hint_and_the_original(self, message):
        with patch(
            "content_core.content.summary.summarize",
            new_callable=AsyncMock,
            side_effect=Exception(message),
        ):
            result = await summarize_content_fn(content="text")
        assert API_KEY_HINT in result
        assert message in result

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "message",
        [
            "Unknown author field",
            "Certificate signed by unknown authority",
            "Provider error: HTTP 4010",
            "Unknown field: fastapi_key",
            "Not authorized",
            "",
        ],
    )
    async def test_unrelated_error_does_not_get_the_hint(self, message):
        with patch(
            "content_core.content.summary.summarize",
            new_callable=AsyncMock,
            side_effect=Exception(message),
        ):
            result = await summarize_content_fn(content="text")
        assert result == f"Error: {message}"

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "provider, status, body, original, is_key_error",
        [
            (
                "anthropic",
                401,
                {"error": {"message": "invalid x-api-key"}},
                "Anthropic API error: invalid x-api-key",
                True,
            ),
            # No "error" object, so Esperanto reports only the status.
            (
                "mistral",
                401,
                {"detail": "Invalid API Key"},
                "Mistral API error: HTTP 401",
                True,
            ),
            (
                "anthropic",
                400,
                {"error": {"message": "Unknown author field"}},
                "Anthropic API error: Unknown author field",
                False,
            ),
        ],
    )
    async def test_provider_response_through_esperanto(
        self, provider, status, body, original, is_key_error
    ):
        """The hint depends on the text Esperanto builds from a real response."""
        from esperanto import AIFactory

        model = AIFactory.create_language(
            provider, "any-model", config={"api_key": "bad"}
        )
        transport = httpx.MockTransport(lambda _: httpx.Response(status, json=body))
        async with httpx.AsyncClient(transport=transport) as client:
            model.async_client = client
            with patch(
                "content_core.content.summary.core.ModelFactory.get_model",
                return_value=model,
            ):
                result = await summarize_content_fn(content="text")
        assert original in result
        assert (API_KEY_HINT in result) is is_key_error
