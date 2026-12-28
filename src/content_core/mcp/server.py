"""Content Core MCP Server — extract and summarize content."""
import re
from importlib.metadata import PackageNotFoundError, version
from typing import get_args

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from loguru import logger

from content_core.common.types import DocumentEngine, UrlEngine
from content_core.logging import configure_logging

VALID_URL_ENGINES = frozenset(get_args(UrlEngine))
VALID_DOC_ENGINES = frozenset(get_args(DocumentEngine))

# Esperanto reports a provider failure as a RuntimeError with the provider's
# message, or "HTTP <status>" when it finds none, and no status attribute. The
# text is all there is to tell a rejected key from any other failure.
# "api" must start a word, or a camel-case part of one: InvalidApiKey counts,
# fastapi_key does not.
_API_KEY_ERROR = re.compile(
    r"(?:(?<![A-Za-z])(?i:api)|(?<=[a-z])A(?:pi|PI))[ _-]?(?i:key)"
    r"|(?i:\bauth\b|\bauthenticat(?:e|ed|ion)\b|\bunauthorized\b|\bHTTP 401\b)"
)


def _package_version() -> str:
    try:
        return version("content-core")
    except PackageNotFoundError:
        return "0.0.0"


mcp = FastMCP("Content Core", version=_package_version())


@mcp.tool
async def extract_content(
    url: str = None,
    file_path: str = None,
    engine: str = None,
    formulas: bool = False,
    pictures: bool = False,
    no_ocr: bool = False,
) -> str:
    """Extract content from a URL or file. Does not require an API key for most sources (web pages, PDFs, documents, YouTube transcripts). API key is only needed for audio/video transcription.

    Args:
        url: URL to extract content from (web page, YouTube video, PDF link, etc.)
        file_path: Local file path to extract content from
        engine: Optional extraction engine override, routed by input type.
            With `url`: auto, simple, firecrawl, jina, crawl4ai.
            With `file_path`: auto, simple, docling — `docling` requires
            `pip install "content-core[docling]"` and fails with a
            configuration error when the extra is missing, in which case use
            `auto` or `simple`.
            Any other value is rejected with an error naming the accepted ones.
        formulas: Enable formula extraction via Docling (requires engine=docling)
        pictures: Enable image description + chart data extraction via Docling (requires engine=docling)
        no_ocr: Disable OCR in Docling (requires engine=docling)

    Returns:
        Extracted text content
    """
    from content_core.config import ContentCoreConfig
    from content_core.extraction import extract_content as _extract

    if not url and not file_path:
        raise ToolError("Provide either 'url' or 'file_path'")
    if url and file_path:
        raise ToolError("Provide only one of 'url' or 'file_path', not both")

    kwargs = {}
    if engine:
        if file_path:
            if engine not in VALID_DOC_ENGINES:
                raise ToolError(
                    f"Invalid document engine '{engine}'. "
                    f"Choose from: {', '.join(sorted(VALID_DOC_ENGINES))}"
                )
            kwargs["document_engine"] = engine
        else:
            if engine not in VALID_URL_ENGINES:
                raise ToolError(
                    f"Invalid URL engine '{engine}'. "
                    f"Choose from: {', '.join(sorted(VALID_URL_ENGINES))}"
                )
            kwargs["url_engine"] = engine
    if formulas:
        kwargs["docling_formulas"] = True
    if pictures:
        kwargs["docling_vision"] = True
    if no_ocr:
        kwargs["docling_ocr"] = False

    try:
        config = ContentCoreConfig(**kwargs) if kwargs else None
        result = await _extract(url=url, file_path=file_path, config=config)
        return result.content or ""
    except Exception as e:
        logger.error(f"Extraction failed: {e}")
        raise ToolError(str(e) or type(e).__name__) from e


@mcp.tool
async def summarize_content(
    content: str,
    context: str = "",
) -> str:
    """Summarize content using LLM with optional context. Requires OPENAI_API_KEY (or another LLM provider key) to be configured.

    Args:
        content: The text content to summarize
        context: Optional context to guide summarization (e.g., "summarize as bullet points")

    Returns:
        Summarized text
    """
    from content_core.content.summary import summarize

    try:
        result = await summarize(content, context)
    except Exception as e:
        if _API_KEY_ERROR.search(str(e)):
            logger.error(f"Summarization failed — missing or invalid API key: {e}")
            raise ToolError(
                "Summarization requires a valid LLM API key (e.g., OPENAI_API_KEY). "
                "The extract_content tool does not require an API key for most sources. "
                "Consider using extract_content instead if you only need the raw content. "
                f"Original error: {e}"
            ) from e
        logger.error(f"Summarization failed: {e}")
        raise ToolError(str(e) or type(e).__name__) from e
    if not result or not result.strip():
        logger.error("Summarization returned no result")
        raise ToolError("Summarization returned no result")
    return result


def main(debug: bool = False):
    """Entry point for the MCP server.

    Args:
        debug: Force DEBUG level. Forwarded by ``content-core --debug mcp``; the
            bare ``content-core-mcp`` console script has no click context and
            takes the default, configuring itself since nothing else will.
    """
    # Configure logging here, not at import time: stderr only, so nothing ever
    # contaminates the stdout JSON-RPC stream.
    configure_logging(debug=debug)
    logger.info("Starting Content Core MCP Server")
    mcp.run()


if __name__ == "__main__":
    main()
