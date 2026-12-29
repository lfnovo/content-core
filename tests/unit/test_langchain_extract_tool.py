"""extract_content_tool returns the source's content or raises, like extract_content()."""
import os
from unittest.mock import AsyncMock, patch

import pytest

from content_core.common.state import ExtractionOutput

pytest.importorskip("langchain_core")

from content_core.tools import extract_content_tool


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch, tmp_path):
    """Keep the developer's CCORE_* variables and config file out of the tests."""
    for key in list(os.environ):
        if key.startswith("CCORE_"):
            monkeypatch.delenv(key)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")


async def test_file_content_is_returned_as_a_dict(tmp_path):
    source = tmp_path / "note.txt"
    source.write_text("Text of the note.")

    result = await extract_content_tool.ainvoke({"file_path_or_url": str(source)})

    assert isinstance(result, dict)
    assert result["content"] == "Text of the note."
    assert result["source_type"] == "file"


async def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        await extract_content_tool.ainvoke(
            {"file_path_or_url": str(tmp_path / "missing.txt")}
        )


@pytest.mark.parametrize("url", ["http://example.com/a", "https://example.com/a"])
async def test_url_is_extracted_as_a_url(url):
    output = ExtractionOutput(content="Text of the page.", source_type="url")
    with patch(
        "content_core.extraction.extract_from_url", AsyncMock(return_value=output)
    ) as fetch, patch(
        "content_core.extraction.detect_remote_mime",
        AsyncMock(return_value="text/html"),
    ):
        result = await extract_content_tool.ainvoke({"file_path_or_url": url})

    assert fetch.await_args.args[0] == url
    assert result["content"] == "Text of the page."
    assert result["source_type"] == "url"
