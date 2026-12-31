"""E2E tests for Docling extraction — require docling installed and may download large models."""
import os
import re
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

from content_core.config import ContentCoreConfig
from content_core.extraction import extract_content

pytestmark = pytest.mark.e2e_heavy

FIXTURE_PATH = Path(__file__).parent.parent / "input_content"


@pytest.fixture(autouse=True)
def default_config(tmp_path, monkeypatch):
    """Ignore the developer's CCORE_* variables and config file."""
    for var in list(os.environ):
        if var.startswith("CCORE_"):
            monkeypatch.delenv(var)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")


@pytest.fixture
def generation_cache(monkeypatch):
    """Turn on the generation cache of the formula and picture models.

    Their own settings turn it off, and transformers 4 follows them although
    Docling asks for it. Without it, one formula takes about 45 minutes on a CPU
    instead of one. transformers 5 does not need this: remove it with #103.
    """
    from transformers import GenerationMixin

    generate = GenerationMixin.generate

    def generate_with_cache(self, *args, **kwargs):
        self.generation_config.use_cache = True
        return generate(self, *args, **kwargs)

    monkeypatch.setattr(GenerationMixin, "generate", generate_with_cache)


@pytest.mark.asyncio
async def test_docling_pdf_extraction():
    """Test basic Docling PDF extraction with default settings."""
    config = ContentCoreConfig(document_engine="docling")
    result = await extract_content(
        file_path=str(FIXTURE_PATH / "file.pdf"), config=config
    )

    assert result.source_type == "file"
    assert "Buenos Aires" in result.content


@pytest.mark.asyncio
async def test_docling_with_formulas(generation_cache):
    """The quadratic formula on the page comes back as LaTeX.

    Without the formula model, or when it fails, Docling still succeeds and
    writes ``<!-- formula-not-decoded -->`` in its place.
    """
    config = ContentCoreConfig(
        document_engine="docling",
        docling_formulas=True,
    )
    result = await extract_content(
        file_path=str(FIXTURE_PATH / "formula.pdf"), config=config
    )

    assert "formula-not-decoded" not in result.content
    assert "\\frac" in result.content
    assert "\\sqrt" in result.content


@pytest.mark.asyncio
async def test_docling_with_vision(generation_cache):
    """The bar chart on the page comes back as a description and a table.

    Its title and values are only in the picture. Without the models, or when
    they fail, Docling still succeeds and writes only ``<!-- image -->``.
    """
    config = ContentCoreConfig(
        document_engine="docling",
        docling_vision=True,
    )
    result = await extract_content(
        file_path=str(FIXTURE_PATH / "chart.pdf"), config=config
    )

    assert "Sales" in result.content  # the description names the title
    assert re.search(r"\|\s*Q4\s*\|\s*50\s*\|", result.content)  # the table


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


@pytest.mark.asyncio
async def test_docling_reads_scanned_pdf_with_rapidocr(scanned_pdf_file, monkeypatch):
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
