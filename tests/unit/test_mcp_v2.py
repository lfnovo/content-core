"""Tests for the MCP server v2."""
import os
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from content_core.mcp.server import extract_content as _extract_tool
from content_core.mcp.server import mcp
from content_core.mcp.server import summarize_content as _summarize_tool

# In fastmcp 3.x, @mcp.tool returns the function directly
# In fastmcp 2.x, it returned a FunctionTool wrapper with a .fn attribute
extract_content_fn = getattr(_extract_tool, "fn", _extract_tool)
summarize_content_fn = getattr(_summarize_tool, "fn", _summarize_tool)


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch, tmp_path):
    """Keep the developer's CCORE_* variables and config file out of the tests."""
    for key in list(os.environ):
        if key.startswith("CCORE_"):
            monkeypatch.delenv(key)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")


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
    async def test_no_params_raises(self):
        with pytest.raises(ToolError, match="Provide either"):
            await extract_content_fn()

    @pytest.mark.asyncio
    async def test_both_params_raises(self):
        with pytest.raises(ToolError, match="Provide only one"):
            await extract_content_fn(
                url="https://example.com", file_path="/tmp/test.pdf"
            )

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
    async def test_invalid_url_engine_raises(self):
        with pytest.raises(ToolError) as exc_info:
            await extract_content_fn(url="https://example.com", engine="jinaa")
        for valid in ("auto", "simple", "firecrawl", "jina", "crawl4ai"):
            assert valid in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_document_engine_rejected_for_url(self):
        """A URL takes URL engines only — matching the CLI's contract."""
        with pytest.raises(ToolError, match="Invalid URL engine"):
            await extract_content_fn(url="https://example.com/a.pdf", engine="docling")

    @pytest.mark.asyncio
    async def test_invalid_document_engine_raises(self):
        with pytest.raises(ToolError) as exc_info:
            await extract_content_fn(file_path="/tmp/test.pdf", engine="firecrawl")
        for valid in ("auto", "simple", "docling"):
            assert valid in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_extract_error(self):
        with patch(
            "content_core.extraction.extract_content", new_callable=AsyncMock
        ) as mock:
            mock.side_effect = Exception("Network error")
            with pytest.raises(ToolError, match="Network error"):
                await extract_content_fn(url="https://example.com")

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
            with pytest.raises(ToolError, match="LLM failed"):
                await summarize_content_fn(content="text")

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
            with pytest.raises(ToolError) as exc_info:
                await summarize_content_fn(content="text")
        assert API_KEY_HINT in str(exc_info.value)
        assert message in str(exc_info.value)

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
            with pytest.raises(ToolError) as exc_info:
                await summarize_content_fn(content="text")
        assert str(exc_info.value) == (message or "Exception")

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
            (
                "mistral",
                401,
                {"detail": "Invalid API Key"},
                "Mistral API error: Invalid API Key",
                True,
            ),
            # No reason in the body, so Esperanto reports the status.
            ("mistral", 401, {}, "Mistral API error: HTTP 401", True),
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
                with pytest.raises(ToolError) as exc_info:
                    await summarize_content_fn(content="text")
        assert original in str(exc_info.value)
        assert (API_KEY_HINT in str(exc_info.value)) is is_key_error


EXTRACT = (
    "extract_content",
    {"url": "https://example.com"},
    "content_core.extraction.extract_content",
)
SUMMARIZE = (
    "summarize_content",
    {"content": "text"},
    "content_core.content.summary.summarize",
)


async def _call(tool, arguments):
    """Make a real in-process ``tools/call`` and return the raw protocol result.

    ``call_tool_mcp`` raises on a top-level JSON-RPC error, so getting a result
    back also proves the failure was reported as a tool result.
    """
    async with Client(mcp) as client:
        return await client.call_tool_mcp(tool, arguments)


def _is_error(result):
    # The attribute is ``isError`` or ``is_error`` depending on the MCP SDK
    # version; the wire name is always ``isError``.
    return result.model_dump(by_alias=True)["isError"]


class TestToolCallErrorFlag:
    """What an MCP client sees: failures carry ``isError``, content never does."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool, arguments, backend", [EXTRACT, SUMMARIZE])
    async def test_content_that_looks_like_an_error_is_a_success(
        self, tool, arguments, backend
    ):
        from content_core.common.state import ExtractionOutput

        text = "Error: Atlas offline"
        value = ExtractionOutput(content=text) if tool == "extract_content" else text
        with patch(backend, new_callable=AsyncMock, return_value=value):
            result = await _call(tool, arguments)
        assert not _is_error(result)
        assert result.content[0].text == text

    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool, arguments, backend", [EXTRACT, SUMMARIZE])
    @pytest.mark.parametrize(
        "error, message",
        [(Exception("Atlas offline"), "Atlas offline"), (TimeoutError(), "TimeoutError")],
    )
    async def test_backend_failure_is_flagged(
        self, tool, arguments, backend, error, message
    ):
        with patch(backend, new_callable=AsyncMock, side_effect=error):
            result = await _call(tool, arguments)
        assert _is_error(result)
        assert message in result.content[0].text

    @pytest.mark.asyncio
    async def test_invalid_arguments_are_flagged(self):
        result = await _call(
            "extract_content", {"url": "https://example.com", "engine": "jinaa"}
        )
        assert _is_error(result)
        assert "firecrawl" in result.content[0].text

    @pytest.mark.asyncio
    async def test_invalid_environment_setting_is_flagged(self, monkeypatch):
        """Building the config fails here, before the extraction starts."""
        monkeypatch.setenv("CCORE_URL_ENGINE", "firecrwl")
        result = await _call(
            "extract_content", {"file_path": "/tmp/a.pdf", "no_ocr": True}
        )
        assert _is_error(result)
        assert "'firecrawl'" in result.content[0].text

    @pytest.mark.asyncio
    @pytest.mark.parametrize("summary", [None, "", " \n "])
    async def test_summary_without_a_result_is_flagged(self, summary):
        _, arguments, backend = SUMMARIZE
        with patch(backend, new_callable=AsyncMock, return_value=summary):
            result = await _call("summarize_content", arguments)
        assert _is_error(result)
        assert result.content[0].text == "Summarization returned no result"

    @pytest.mark.asyncio
    async def test_missing_api_key_keeps_the_hint(self):
        _, arguments, backend = SUMMARIZE
        with patch(
            backend, new_callable=AsyncMock, side_effect=Exception("Invalid API key")
        ):
            result = await _call("summarize_content", arguments)
        assert _is_error(result)
        assert "extract_content tool does not require an API key" in result.content[0].text
