"""Regression tests for YouTube host detection and detect_remote_mime (issue #198)."""
from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from aiohttp import web

from content_core.common.exceptions import InvalidInputError
from content_core.common.state import ExtractionOutput
from content_core.config import ContentCoreConfig, reset_default_config
from content_core.extraction import extract_content
from content_core.processors.url import (
    YOUTUBE_HOSTS,
    detect_remote_mime,
    is_youtube_host,
    is_youtube_url,
)

SAMPLE_PDF = Path(__file__).resolve().parents[1] / "input_content" / "file.pdf"


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    """Keep the developer's CCORE_* env vars and config file out."""
    for var in list(os.environ):
        if var.startswith("CCORE_"):
            monkeypatch.delenv(var)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")
    reset_default_config()
    yield
    reset_default_config()


@pytest.fixture
async def pdf_server():
    """Local HTTP server serving a real PDF and an HTML page without network."""
    pdf_bytes = SAMPLE_PDF.read_bytes()

    async def serve_pdf(request):
        return web.Response(body=pdf_bytes, content_type="application/pdf")

    async def serve_article(request):
        html = (
            "<html><head><title>Article</title></head>"
            "<body><p>Hello world.</p></body></html>"
        )
        return web.Response(text=html, content_type="text/html")

    app = web.Application()
    app.router.add_get("/dummy.pdf", serve_pdf)
    app.router.add_get("/youtube.com/dummy.pdf", serve_pdf)
    app.router.add_get("/youtu.be/dummy.pdf", serve_pdf)
    app.router.add_get("/article", serve_article)
    runner = web.AppRunner(app)
    await runner.setup()
    tcp = web.TCPSite(runner, "127.0.0.1", 0)
    await tcp.start()
    port = tcp._server.sockets[0].getsockname()[1]
    yield f"http://127.0.0.1:{port}"
    await runner.cleanup()


# ---------------------------------------------------------------------------
# Shared YouTube host/URL helpers
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        "https://youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
        "https://WWW.YOUTUBE.COM/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com:443/shorts/dQw4w9WgXcQ",
        "http://m.youtube.com/live/dQw4w9WgXcQ",
    ],
)
def test_is_youtube_url_accepts_genuine_youtube_hosts(url):
    assert is_youtube_url(url) is True


@pytest.mark.parametrize(
    "url",
    [
        "https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf",
        "https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf?utm_source=youtube.com",
        "https://example.com/dummy.pdf?ref=youtu.be",
        "https://example.com/youtube.com/dummy.pdf",
        "https://example.com/youtu.be/dummy.pdf",
        "https://example.com/dummy.pdf#youtube.com",
        "https://youtube.com@example.com/dummy.pdf",
        "https://notyoutube.com/dummy.pdf",
        "https://youtube.com.evil.com/dummy.pdf",
        "https://evil-youtu.be/dummy.pdf",
    ],
)
def test_is_youtube_url_rejects_unrelated_hosts(url):
    assert is_youtube_url(url) is False


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "not-a-url",
        "/relative/path/youtube.com/file.pdf",
        "youtube.com/watch?v=dQw4w9WgXcQ",
        "http://[::1/page?utm_source=youtube.com",
        None,
    ],
)
def test_is_youtube_url_handles_malformed_inputs_safely(bad_url):
    assert is_youtube_url(bad_url) is False  # type: ignore[arg-type]


def test_is_youtube_host_covers_shared_set():
    for host in YOUTUBE_HOSTS:
        assert is_youtube_host(host) is True
        assert is_youtube_host(host.upper()) is True
    assert is_youtube_host("example.com") is False
    assert is_youtube_host("") is False


# ---------------------------------------------------------------------------
# detect_remote_mime behavior
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/dummy.pdf",
        "https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf?utm_source=youtube.com",
        "https://example.com/dummy.pdf?source=youtu.be",
        "https://example.com/youtube.com/dummy.pdf",
        "https://example.com/youtu.be/dummy.pdf",
        "https://example.com/dummy.pdf#youtube.com",
        "https://notyoutube.com/dummy.pdf",
    ],
)
async def test_detect_remote_mime_probes_pdf_urls_even_with_youtube_substring(url):
    with patch(
        "content_core.processors.url._fetch_url_mime_type",
        new_callable=AsyncMock,
        return_value="application/pdf",
    ) as mock_head:
        mime = await detect_remote_mime(url)
    mock_head.assert_awaited_once_with(url)
    assert mime == "application/pdf"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "url",
    [
        "https://youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
    ],
)
async def test_detect_remote_mime_returns_youtube_for_genuine_youtube_urls(url):
    with patch(
        "content_core.processors.url._fetch_url_mime_type",
        new_callable=AsyncMock,
    ) as mock_head:
        mime = await detect_remote_mime(url)
    mock_head.assert_not_awaited()
    assert mime == "youtube"


@pytest.mark.asyncio
async def test_detect_remote_mime_malformed_url_falls_back_to_article():
    mime = await detect_remote_mime("http://[::1/page?utm_source=youtube.com")
    assert mime == "article"


@pytest.mark.asyncio
async def test_detect_remote_mime_html_article_url_unchanged(pdf_server):
    mime = await detect_remote_mime(f"{pdf_server}/article?utm_source=youtube.com")
    assert mime == "text/html"


@pytest.mark.asyncio
async def test_extract_content_html_article_with_youtube_query_unchanged(pdf_server):
    cfg = ContentCoreConfig(document_engine="simple", url_engine="simple")
    result = await extract_content(
        url=f"{pdf_server}/article?utm_source=youtube.com", config=cfg
    )
    assert result.source_type == "url"
    assert result.identified_type == "article"
    assert "Hello world." in result.content


@pytest.mark.asyncio
async def test_detect_remote_mime_unknown_mime_returns_article():
    with patch(
        "content_core.processors.url._fetch_url_mime_type",
        new_callable=AsyncMock,
        return_value="application/x-unknown",
    ):
        mime = await detect_remote_mime("https://example.com/page")
    assert mime == "article"


# ---------------------------------------------------------------------------
# Full extract_content URL routing & download against a local server
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path_and_query",
    [
        "/dummy.pdf",
        "/dummy.pdf?utm_source=youtube.com",
        "/dummy.pdf?ref=youtu.be",
        "/youtube.com/dummy.pdf",
        "/youtu.be/dummy.pdf",
    ],
)
async def test_extract_content_downloads_pdf_with_youtube_in_query_or_path(
    pdf_server, path_and_query
):
    cfg = ContentCoreConfig(document_engine="simple", url_engine="simple")
    result = await extract_content(url=f"{pdf_server}{path_and_query}", config=cfg)

    assert result.source_type == "url"
    assert result.identified_type == "application/pdf"
    assert "Buenos Aires" in result.content


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "yt_url",
    [
        "https://youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
    ],
)
async def test_extract_content_routes_genuine_youtube_subdomains(yt_url):
    expected = ExtractionOutput(
        content="transcript", source_type="url", identified_type="youtube"
    )
    with patch(
        "content_core.extraction.extract_youtube",
        new_callable=AsyncMock,
        return_value=expected,
    ) as mock_yt, patch(
        "content_core.extraction.detect_remote_mime",
        new_callable=AsyncMock,
    ) as mock_mime:
        result = await extract_content(url=yt_url)

    mock_yt.assert_awaited_once()
    mock_mime.assert_not_awaited()
    assert result is expected


@pytest.mark.asyncio
async def test_extract_content_malformed_url_with_youtube_query_raises_invalid_input():
    with pytest.raises(InvalidInputError):
        await extract_content(url="http://[::1/dummy.pdf?utm_source=youtube.com")
