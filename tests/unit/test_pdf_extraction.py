"""Unit tests for content_core.processors.document.pdf."""

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from content_core.common.exceptions import FileOperationError
from content_core.config import ContentCoreConfig
from content_core.extraction import extract_content
from content_core.processors.document.pdf import clean_pdf_text, extract_pdf_file


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    """Keep the developer's CCORE_* env vars and config file out."""
    for var in list(os.environ):
        if var.startswith("CCORE_"):
            monkeypatch.delenv(var)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")


class TestCleanPdfText:
    def test_ligature_fi(self):
        assert "fi" in clean_pdf_text("ﬁnd")

    def test_ligature_fl(self):
        assert "fl" in clean_pdf_text("ﬂow")

    def test_excessive_whitespace_collapsed(self):
        result = clean_pdf_text("hello     world")
        assert "hello world" in result

    def test_hyphenation_at_line_break(self):
        result = clean_pdf_text("word-\nbreak")
        assert "wordbreak" in result

    def test_empty_string_returns_as_is(self):
        assert clean_pdf_text("") == ""

    def test_none_returns_none(self):
        assert clean_pdf_text(None) is None

    def test_multiple_newlines_collapsed(self):
        result = clean_pdf_text("para1\n\n\n\n\npara2")
        assert "\n\n\n" not in result
        assert "para1" in result
        assert "para2" in result


class TestExtractPdfFile:
    @pytest.fixture
    def config(self):
        return ContentCoreConfig()

    async def test_successful_extraction(self, config):
        with patch(
            "content_core.processors.document.pdf._extract_text_from_pdf",
            new_callable=AsyncMock,
            return_value="Extracted PDF content",
        ):
            result = await extract_pdf_file("/fake/document.pdf", config)
            assert result.content == "Extracted PDF content"
            assert result.source_type == "file"
            assert result.identified_type == "application/pdf"

    async def test_file_not_found_raises(self, config):
        with patch(
            "content_core.processors.document.pdf._extract_text_from_pdf",
            new_callable=AsyncMock,
            side_effect=FileNotFoundError("not found"),
        ):
            with pytest.raises(FileNotFoundError):
                await extract_pdf_file("/no/such/file.pdf", config)

    async def test_corrupted_pdf_raises_file_operation_error(self, config, tmp_path):
        corrupted = tmp_path / "corrupted.pdf"
        corrupted.write_bytes(b"%PDF-1.4 this is not really a pdf")
        with pytest.raises(FileOperationError) as exc_info:
            await extract_pdf_file(str(corrupted), config)
        assert exc_info.value.__cause__ is not None

    async def test_valid_but_empty_pdf_returns_empty_content(self, config):
        page = MagicMock()
        page.extract_text.return_value = None
        page.extract_tables.return_value = []
        page.images = []
        pdf = MagicMock()
        pdf.pages = [page]
        pdf.__enter__.return_value = pdf
        with patch(
            "content_core.processors.document.pdf.pdfplumber.open", return_value=pdf
        ):
            result = await extract_pdf_file("/fake/blank.pdf", config)
        assert result.content == ""


TEXT = b"BT /F1 24 Tf 72 700 Td (Page text) Tj ET"
IMAGE = b"q 500 0 0 700 50 50 cm /Im1 Do Q"
IMAGE_IN_FORM = b"q /Fm1 Do Q"
BLANK = b""


def _write_pdf(path, *pages):
    """Write a PDF with one page per content stream."""

    def stream(entries, data):
        return b"<< %s /Length %d >>\nstream\n%s\nendstream" % (
            entries,
            len(data),
            data,
        )

    kids = b" ".join(b"%d 0 R" % (6 + 2 * i) for i in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(pages)),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        stream(
            b"/Type /XObject /Subtype /Image /Width 1 /Height 1 "
            b"/ColorSpace /DeviceGray /BitsPerComponent 8",
            b"\x00",
        ),
        stream(
            b"/Type /XObject /Subtype /Form /BBox [0 0 612 792] "
            b"/Resources << /XObject << /Im1 4 0 R >> >>",
            IMAGE,
        ),
    ]
    for i, content in enumerate(pages):
        objects.append(
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents %d 0 R /Resources << /Font << /F1 3 0 R >> "
            b"/XObject << /Im1 4 0 R /Fm1 5 0 R >> >> >>" % (7 + 2 * i)
        )
        objects.append(stream(b"", content))

    data = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(data))
        data += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(data)
    data += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    data += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    data += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref,
    )
    path.write_bytes(data)
    return str(path)


class TestPdfWithoutTextLayer:
    @pytest.mark.parametrize(
        "pages",
        [
            (IMAGE,),
            (IMAGE_IN_FORM,),
            (IMAGE, IMAGE),
            (BLANK, IMAGE),
        ],
        ids=["one-image", "image-in-form", "all-images", "blank-and-image"],
    )
    @pytest.mark.parametrize("engine", ["simple", "auto"])
    async def test_images_without_text_raise(self, tmp_path, pages, engine):
        path = _write_pdf(tmp_path / "scan.pdf", *pages)
        with patch("content_core.extraction.DOCLING_AVAILABLE", False):
            with pytest.raises(FileOperationError) as exc_info:
                await extract_content(
                    file_path=path, config=ContentCoreConfig(document_engine=engine)
                )
        message = str(exc_info.value)
        assert message.startswith(path)
        assert "OCR" in message
        assert "content-core[docling]" in message

    async def test_blank_pdf_returns_empty_content(self, tmp_path):
        path = _write_pdf(tmp_path / "blank.pdf", BLANK, BLANK)
        result = await extract_pdf_file(path, ContentCoreConfig())
        assert result.content == ""

    @pytest.mark.parametrize(
        "pages",
        [(IMAGE, TEXT), (TEXT, IMAGE), (TEXT + b"\n" + IMAGE,)],
        ids=["image-then-text", "text-then-image", "same-page"],
    )
    async def test_text_on_some_pages_is_returned(self, tmp_path, pages):
        path = _write_pdf(tmp_path / "mixed.pdf", *pages)
        result = await extract_pdf_file(path, ContentCoreConfig())
        assert result.content == "Page text"


def _text(x, y, size, operator):
    return b"BT /F1 %d Tf %d %d Td %s ET\n" % (size, x, y, operator)


# In a TJ array, -180 moves the next string right by 0.18 of the font size: a gap
# with no space character, just above WORD_GAP_RATIO so that raising it to 0.2 fails.
GAPS = b"[(Strong) -180 (tensile) -180 (stress)] TJ"
SPACED_LETTERS = b"[(S) -180 (t) -180 (r) -180 (o) -180 (n) -180 (g)] TJ"


class TestPdfWordSpacing:
    async def _extract(self, tmp_path, content):
        path = _write_pdf(tmp_path / "words.pdf", content)
        result = await extract_content(
            file_path=path, config=ContentCoreConfig(document_engine="simple")
        )
        return result.content

    @pytest.mark.parametrize("size", [6, 9, 11, 24])
    async def test_words_separated_only_by_gaps(self, tmp_path, size):
        content = await self._extract(tmp_path, _text(72, 700, size, GAPS))
        assert content == "Strong tensile stress"

    @pytest.mark.parametrize("size", [6, 9, 11, 24])
    async def test_widely_spaced_characters_are_split(self, tmp_path, size):
        """The documented cost of the ratio: these gaps look like word gaps."""
        content = await self._extract(tmp_path, _text(72, 700, size, SPACED_LETTERS))
        assert content == "S t r o n g"

    async def test_table_cells_with_words_separated_only_by_gaps(self, tmp_path):
        grid = b"".join(
            b"%d %d 150 20 re S\n" % (x, y) for x in (72, 222) for y in (680, 700)
        )
        content = await self._extract(
            tmp_path,
            grid
            + _text(76, 706, 9, GAPS)
            + _text(226, 706, 9, b"(Value) Tj")
            + _text(76, 686, 9, b"[(Peak) -180 (load)] TJ")
            + _text(226, 686, 9, b"(12) Tj"),
        )
        table = content.split("[Table 1 from page 1]")[1]
        assert "| Strong tensile stress | Value |" in table
        assert "| Peak load | 12 |" in table

    @pytest.mark.parametrize("size", [6, 9, 11, 24])
    @pytest.mark.parametrize(
        "operator",
        [b"(Normal word spacing) Tj", b"[(Nor) -100 (mal word) 80 ( spacing)] TJ"],
        ids=["spaces", "spaces-and-kerning"],
    )
    async def test_normal_spacing_is_unchanged(self, tmp_path, size, operator):
        content = await self._extract(tmp_path, _text(72, 700, size, operator))
        assert content == "Normal word spacing"
