"""E2E tests for Docling extraction — require docling installed and may download large models."""
import os
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from content_core.config import ContentCoreConfig
from content_core.extraction import extract_content

pytestmark = pytest.mark.e2e_heavy

FIXTURE_PATH = Path(__file__).parent.parent / "input_content"


@pytest.fixture
def pdf_file():
    path = FIXTURE_PATH / "file.pdf"
    if not path.exists():
        pytest.skip(f"Fixture file not found: {path}")
    return str(path)


@pytest.mark.asyncio
async def test_docling_pdf_extraction(pdf_file):
    """Test basic Docling PDF extraction with default settings."""
    config = ContentCoreConfig(document_engine="docling")
    result = await extract_content(file_path=pdf_file, config=config)

    assert result.source_type == "file"
    assert len(result.content) > 0
    assert "Buenos Aires" in result.content


@pytest.mark.asyncio
async def test_docling_with_formulas(pdf_file):
    """Test Docling extraction with formula enrichment enabled."""
    config = ContentCoreConfig(
        document_engine="docling",
        docling_formulas=True,
    )
    result = await extract_content(file_path=pdf_file, config=config)

    assert result.source_type == "file"
    assert len(result.content) > 0


@pytest.mark.asyncio
async def test_docling_with_vision(pdf_file):
    """Test Docling extraction with vision enrichment enabled (image description + charts)."""
    config = ContentCoreConfig(
        document_engine="docling",
        docling_vision=True,
    )
    result = await extract_content(file_path=pdf_file, config=config)

    assert result.source_type == "file"
    assert len(result.content) > 0


@pytest.fixture
def scanned_pdf_file(tmp_path):
    """A PDF whose only page is an image, so its text can only come from OCR."""
    page = Image.new("RGB", (1654, 2339), "white")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default(size=60)
    draw.text((150, 250), "The warehouse received forty boxes", fill="black", font=font)
    draw.text((150, 430), "Inspection was completed on Monday", fill="black", font=font)
    path = tmp_path / "scanned.pdf"
    page.save(path, resolution=200)
    return str(path)


@pytest.fixture
def default_config(tmp_path, monkeypatch):
    """Ignore the developer's CCORE_* variables and config file."""
    for var in list(os.environ):
        if var.startswith("CCORE_"):
            monkeypatch.delenv(var)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")


@pytest.mark.asyncio
async def test_docling_reads_scanned_pdf_with_rapidocr(
    scanned_pdf_file, default_config, monkeypatch
):
    """OCR works with the installed Docling and RapidOCR versions.

    When the two are incompatible, Docling only logs "No OCR engine found" and
    the content comes back empty.
    """
    # On macOS Docling prefers the system OCR; hide it so RapidOCR runs there too.
    monkeypatch.setitem(sys.modules, "ocrmac", None)
    config = ContentCoreConfig(document_engine="docling", docling_ocr=True)
    result = await extract_content(file_path=scanned_pdf_file, config=config)

    assert "warehouse" in result.content
    assert "Monday" in result.content
