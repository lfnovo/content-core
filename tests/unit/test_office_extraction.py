"""Unit tests for content_core.processors.document (office extraction)."""

import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from content_core.common.exceptions import FileOperationError
from content_core.config import ContentCoreConfig
from content_core.processors.document import extract_office


@pytest.fixture
def config():
    return ContentCoreConfig()


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class TestExtractOfficeRouting:
    async def test_docx_calls_docx_extractor(self, config):
        with patch(
            "content_core.processors.document.extract_docx_content_detailed",
            new_callable=AsyncMock,
            return_value="# Heading\n\nDocx content",
        ) as mock_docx:
            result = await extract_office("/fake/doc.docx", DOCX_MIME, config)
            mock_docx.assert_called_once_with("/fake/doc.docx")
            assert result.content == "# Heading\n\nDocx content"
            assert result.source_type == "file"
            assert result.identified_type == DOCX_MIME

    async def test_pptx_calls_pptx_extractor(self, config):
        with patch(
            "content_core.processors.document.extract_pptx_content",
            new_callable=AsyncMock,
            return_value="# Slide 1\n\n## Title\n\nSlide content",
        ) as mock_pptx:
            result = await extract_office("/fake/pres.pptx", PPTX_MIME, config)
            mock_pptx.assert_called_once_with("/fake/pres.pptx")
            assert "Slide content" in result.content
            assert result.identified_type == PPTX_MIME

    async def test_xlsx_calls_xlsx_extractor(self, config):
        with patch(
            "content_core.processors.document.extract_xlsx_content",
            new_callable=AsyncMock,
            return_value="| Col1 | Col2 |\n| --- | --- |\n| A | B |",
        ) as mock_xlsx:
            result = await extract_office("/fake/data.xlsx", XLSX_MIME, config)
            mock_xlsx.assert_called_once_with("/fake/data.xlsx")
            assert "Col1" in result.content
            assert result.identified_type == XLSX_MIME

    async def test_unknown_mime_raises_value_error(self, config):
        with pytest.raises(ValueError, match="Unsupported Office MIME type"):
            await extract_office("/fake/file.odt", "application/odt", config)

    async def test_docx_returns_extraction_output(self, config):
        with patch(
            "content_core.processors.document.extract_docx_content_detailed",
            new_callable=AsyncMock,
            return_value="# Report\n\nContent here",
        ):
            result = await extract_office("/fake/report.docx", DOCX_MIME, config)
            assert result.source_type == "file"
            assert result.identified_type == DOCX_MIME
            assert "Report" in result.content

    async def test_pptx_returns_slide_content(self, config):
        slide_content = "# Slide 1\n\n## Intro\n\nWelcome to the presentation"
        with patch(
            "content_core.processors.document.extract_pptx_content",
            new_callable=AsyncMock,
            return_value=slide_content,
        ):
            result = await extract_office("/fake/deck.pptx", PPTX_MIME, config)
            assert "Welcome to the presentation" in result.content

    async def test_xlsx_returns_table_content(self, config):
        table_content = "| Name | Age |\n| --- | --- |\n| Alice | 30 |"
        with patch(
            "content_core.processors.document.extract_xlsx_content",
            new_callable=AsyncMock,
            return_value=table_content,
        ):
            result = await extract_office("/fake/sheet.xlsx", XLSX_MIME, config)
            assert "Alice" in result.content
            assert "30" in result.content

    async def test_none_content_returns_empty_string(self, config):
        with patch(
            "content_core.processors.document.extract_docx_content_detailed",
            new_callable=AsyncMock,
            return_value=None,
        ):
            result = await extract_office("/fake/empty.docx", DOCX_MIME, config)
            assert result.content == ""


ODT_MIME = "application/vnd.oasis.opendocument.text"
ODS_MIME = "application/vnd.oasis.opendocument.spreadsheet"
ODP_MIME = "application/vnd.oasis.opendocument.presentation"


class TestExtractOfficeOdfRouting:
    @pytest.mark.parametrize(
        "mime, extractor",
        [
            (ODT_MIME, "extract_odt_content"),
            (ODS_MIME, "extract_ods_content"),
            (ODP_MIME, "extract_odp_content"),
        ],
    )
    async def test_odf_calls_odf_extractor(self, config, mime, extractor):
        with patch(
            f"content_core.processors.document.{extractor}",
            new_callable=AsyncMock,
            return_value="## ODF content",
        ) as mock_extract:
            result = await extract_office("/fake/file.odf", mime, config)
            mock_extract.assert_called_once_with("/fake/file.odf")
            assert result.content == "## ODF content"
            assert result.source_type == "file"
            assert result.identified_type == mime

    async def test_unsupported_odf_mime_raises_value_error(self, config):
        with pytest.raises(ValueError, match="Unsupported Office MIME type"):
            await extract_office(
                "/fake/drawing.odg", "application/vnd.oasis.opendocument.graphics", config
            )


# ---------------------------------------------------------------------------
# odf.py parsing, with odfpy's `load` mocked to return in-memory documents
# ---------------------------------------------------------------------------
from odf.draw import Frame, Page, TextBox  # noqa: E402
from odf.opendocument import (  # noqa: E402
    OpenDocumentPresentation,
    OpenDocumentSpreadsheet,
    OpenDocumentText,
)
from odf.presentation import Notes  # noqa: E402
from odf.table import CoveredTableCell, Table, TableCell, TableRow  # noqa: E402
from odf.text import H, List, ListItem, P  # noqa: E402

from odf import teletype  # noqa: E402

from content_core.processors.document import odf as odf_processor  # noqa: E402
from content_core.processors.document.odf import (  # noqa: E402
    extract_odp_content,
    extract_ods_content,
    extract_odt_content,
)

LOAD = "content_core.processors.document.odf._load"


def _row(*values, repeat=None):
    row = TableRow(numberrowsrepeated=repeat) if repeat else TableRow()
    for value in values:
        cell = TableCell()
        if value:
            cell.addElement(P(text=value))
        row.addElement(cell)
    return row


def _table(name, *rows):
    table = Table(name=name)
    for row in rows:
        table.addElement(row)
    return table


def _slide(*texts):
    page = Page(masterpagename="Default")
    for text in texts:
        frame = Frame()
        box = TextBox()
        box.addElement(P(text=text))
        frame.addElement(box)
        page.addElement(frame)
    return page


class TestOdtContent:
    async def test_headings_paragraphs_lists_and_tables(self):
        doc = OpenDocumentText()
        doc.text.addElement(H(outlinelevel=1, text="Title"))
        doc.text.addElement(P(text="Intro paragraph."))
        doc.text.addElement(H(outlinelevel=2, text="Section"))
        doc.text.addElement(P(text="   "))
        items = List()
        for text in ("First", "Second"):
            item = ListItem()
            item.addElement(P(text=text))
            items.addElement(item)
        doc.text.addElement(items)
        doc.text.addElement(_table("T", _row("A", "B"), _row("1", "2")))

        with patch(LOAD, return_value=doc) as mock_load:
            content = await extract_odt_content("/fake/doc.odt")

        mock_load.assert_called_once_with("/fake/doc.odt")
        assert content == (
            "# Title\n\nIntro paragraph.\n\n## Section\n\n"
            "* First\n* Second\n\n"
            "| A | B |\n| --- | --- |\n| 1 | 2 |"
        )

    async def test_nested_list_is_indented(self):
        doc = OpenDocumentText()
        outer, inner = List(), List()
        inner_item = ListItem()
        inner_item.addElement(P(text="Child"))
        inner.addElement(inner_item)
        outer_item = ListItem()
        outer_item.addElement(P(text="Parent"))
        outer_item.addElement(inner)
        outer.addElement(outer_item)
        doc.text.addElement(outer)

        with patch(LOAD, return_value=doc):
            content = await extract_odt_content("/fake/doc.odt")

        assert content == "* Parent\n    * Child"

    async def test_whole_file_failure_propagates(self):
        with patch(LOAD, side_effect=ValueError("not an ODF file")):
            with pytest.raises(FileOperationError, match="not an ODF file"):
                await extract_odt_content("/fake/broken.odt")


class TestOdsContent:
    async def test_one_table_per_sheet(self):
        doc = OpenDocumentSpreadsheet()
        doc.spreadsheet.addElement(_table("People", _row("Name", "Age"), _row("Alice", "30")))
        doc.spreadsheet.addElement(_table("Empty"))

        with patch(LOAD, return_value=doc):
            content = await extract_ods_content("/fake/data.ods")

        assert content == (
            "# Sheet: People\n\n| Name | Age |\n| --- | --- |\n| Alice | 30 |\n\n# Sheet: Empty"
        )

    async def test_repeated_cells_and_rows_are_expanded_and_padding_trimmed(self):
        doc = OpenDocumentSpreadsheet()
        header = _row("Key", "Value")
        header.addElement(TableCell(numbercolumnsrepeated=16000))  # grid padding
        repeated = TableRow(numberrowsrepeated=2)
        cell = TableCell(numbercolumnsrepeated=2)
        cell.addElement(P(text="x"))
        repeated.addElement(cell)
        doc.spreadsheet.addElement(
            _table(
                "Grid",
                header,
                _row(repeat=3),  # interior empty rows are kept
                repeated,
                _row(repeat=1048000),  # trailing grid padding is dropped
            )
        )

        with patch(LOAD, return_value=doc):
            content = await extract_ods_content("/fake/grid.ods")

        assert content == (
            "# Sheet: Grid\n\n| Key | Value |\n| --- | --- |\n"
            "|  |  |\n|  |  |\n|  |  |\n| x | x |\n| x | x |"
        )

    async def test_covered_cells_and_pipes(self):
        doc = OpenDocumentSpreadsheet()
        row = _row("a|b")
        row.addElement(CoveredTableCell())
        row.addElement(_row("c").childNodes[0])
        doc.spreadsheet.addElement(_table("S", row))

        with patch(LOAD, return_value=doc):
            content = await extract_ods_content("/fake/s.ods")

        assert content == "# Sheet: S\n\n| a\\|b |  | c |\n| --- | --- | --- |"

    async def test_failed_sheet_is_skipped(self):
        doc = OpenDocumentSpreadsheet()
        doc.spreadsheet.addElement(_table("Bad", _row("x")))
        doc.spreadsheet.addElement(_table("Good", _row("y")))
        real = odf_processor._table_to_markdown

        def flaky(table, *args, **kwargs):
            if table.getAttribute("name") == "Bad":
                raise RuntimeError("corrupt sheet")
            return real(table, *args, **kwargs)

        with patch(LOAD, return_value=doc), patch(
            "content_core.processors.document.odf._table_to_markdown", side_effect=flaky
        ):
            content = await extract_ods_content("/fake/data.ods")

        assert "Bad" not in content
        assert content == "# Sheet: Good\n\n| y |\n| --- |"

    async def test_raises_when_every_sheet_fails(self):
        doc = OpenDocumentSpreadsheet()
        doc.spreadsheet.addElement(_table("One", _row("x")))
        doc.spreadsheet.addElement(_table("Two", _row("y")))

        with patch(LOAD, return_value=doc), patch(
            "content_core.processors.document.odf._table_to_markdown",
            side_effect=RuntimeError("corrupt sheet"),
        ), pytest.raises(FileOperationError, match="no sheet could be read"):
            await extract_ods_content("/fake/data.ods")

    async def test_no_sheets_returns_empty_content(self):
        with patch(LOAD, return_value=OpenDocumentSpreadsheet()):
            assert await extract_ods_content("/fake/data.ods") == ""


class TestOdpContent:
    async def test_one_block_per_slide(self):
        doc = OpenDocumentPresentation()
        doc.presentation.addElement(_slide("Welcome", "Body text"))
        second = _slide("Second")
        notes = Notes()
        notes.addElement(_slide("Speaker notes").childNodes[0])
        second.addElement(notes)
        doc.presentation.addElement(second)

        with patch(LOAD, return_value=doc):
            content = await extract_odp_content("/fake/deck.odp")

        assert content == (
            "# Slide 1\n\nWelcome\n\nBody text\n\n# Slide 2\n\nSecond"
        )

    async def test_failed_slide_is_skipped(self):
        doc = OpenDocumentPresentation()
        doc.presentation.addElement(_slide("Broken"))
        doc.presentation.addElement(_slide("Fine"))
        real = odf_processor._paragraphs_of

        def flaky(node):
            if teletype.extractText(node) == "Broken":
                raise RuntimeError("corrupt slide")
            return real(node)

        with patch(LOAD, return_value=doc), patch(
            "content_core.processors.document.odf._paragraphs_of", side_effect=flaky
        ):
            content = await extract_odp_content("/fake/deck.odp")

        assert content == "# Slide 2\n\nFine"

    async def test_raises_when_every_slide_fails(self):
        doc = OpenDocumentPresentation()
        doc.presentation.addElement(_slide("One"))
        doc.presentation.addElement(_slide("Two"))

        with patch(LOAD, return_value=doc), patch(
            "content_core.processors.document.odf._paragraphs_of",
            side_effect=RuntimeError("corrupt slide"),
        ), pytest.raises(FileOperationError, match="no slide could be read"):
            await extract_odp_content("/fake/deck.odp")


# ---------------------------------------------------------------------------
# docx.py parsing, on real .docx files written with python-docx
# ---------------------------------------------------------------------------
from docx import Document as WordDocument  # noqa: E402
from docx.opc.constants import RELATIONSHIP_TYPE  # noqa: E402
from docx.oxml import parse_xml  # noqa: E402
from docx.oxml.ns import nsdecls  # noqa: E402

from content_core.processors.document.docx import (  # noqa: E402
    extract_docx_content_detailed,
)


def _add_hyperlink(doc, paragraph, text, url):
    r_id = doc.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    paragraph._p.append(
        parse_xml(
            f'<w:hyperlink {nsdecls("w", "r")} r:id="{r_id}">'
            f"<w:r><w:t>{text}</w:t></w:r></w:hyperlink>"
        )
    )


class TestDocxContent:
    async def test_tables_are_kept_in_document_order(self, tmp_path):
        # doc.paragraphs leaves every table out, so a table's text was lost.
        doc = WordDocument()
        doc.add_paragraph("Before the table.")
        table = doc.add_table(rows=2, cols=2)
        for (row, col), text in {
            (0, 0): "City",
            (0, 1): "Population",
            (1, 0): "Berlin",
            (1, 1): "3.7M | metro",
        }.items():
            table.cell(row, col).text = text
        doc.add_paragraph("After the table.")
        path = tmp_path / "table.docx"
        doc.save(path)

        content = await extract_docx_content_detailed(str(path))

        assert content == (
            "Before the table.\n\n"
            "| City | Population |\n| --- | --- |\n| Berlin | 3.7M \\| metro |\n\n"
            "After the table."
        )

    async def test_hyperlink_text_is_kept(self, tmp_path):
        # paragraph.runs leaves out the runs inside a hyperlink.
        doc = WordDocument()
        paragraph = doc.add_paragraph("See ")
        _add_hyperlink(doc, paragraph, "the docs", "https://example.com/docs")
        paragraph.add_run(" for ")
        paragraph.add_run("details").bold = True
        path = tmp_path / "link.docx"
        doc.save(path)

        content = await extract_docx_content_detailed(str(path))

        assert content == "See [the docs](https://example.com/docs) for **details**"


# ---------------------------------------------------------------------------
# pptx.py parsing, on real .pptx files written with python-pptx
# ---------------------------------------------------------------------------
from PIL import Image  # noqa: E402
from pptx import Presentation as PowerPointPresentation  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.util import Inches  # noqa: E402

from content_core.processors.document.pptx import extract_pptx_content  # noqa: E402


class TestPptxContent:
    async def test_grouped_shapes_and_tables_are_kept(self, tmp_path):
        # Only shapes with a `text` attribute were read, and neither a group
        # shape nor a table has one: their text was lost.
        prs = PowerPointPresentation()
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        slide.shapes.title.text = "Quarterly results"
        group = slide.shapes.add_group_shape()
        box = group.shapes.add_textbox(Inches(1), Inches(2), Inches(3), Inches(1))
        box.text_frame.text = "Revenue grew 12%"
        inner = group.shapes.add_group_shape()
        nested = inner.shapes.add_textbox(Inches(1), Inches(3), Inches(3), Inches(1))
        nested.text_frame.text = "Costs fell 3%"
        table = slide.shapes.add_table(
            2, 2, Inches(1), Inches(4), Inches(4), Inches(1)
        ).table
        for (row, col), text in {
            (0, 0): "Region",
            (0, 1): "Sales",
            (1, 0): "EMEA",
            (1, 1): "4.2M | net",
        }.items():
            table.cell(row, col).text = text
        path = tmp_path / "deck.pptx"
        prs.save(path)

        content = await extract_pptx_content(str(path))

        assert content == (
            "\n# Slide 1\n\n\n## Quarterly results\n\n\n"
            "Revenue grew 12%\n\nCosts fell 3%\n\n"
            "| Region | Sales |\n| --- | --- |\n| EMEA | 4.2M \\| net |"
        )

    async def test_shape_python_pptx_cannot_classify_keeps_its_text(self, tmp_path):
        # Such a shape has no geometry of its own, and python-pptx raises
        # NotImplementedError from its `shape_type`. It failed the whole deck.
        prs = PowerPointPresentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        group = slide.shapes.add_group_shape()
        for shapes, text in ((slide.shapes, "On the slide"), (group.shapes, "In a group")):
            shape = shapes.add_shape(
                MSO_SHAPE.RECTANGLE, Inches(1), Inches(1), Inches(3), Inches(1)
            )
            shape.text_frame.text = text
            shape._element.spPr.remove(shape._element.spPr.prstGeom)
            with pytest.raises(NotImplementedError):
                shape.shape_type
        box = slide.shapes.add_textbox(Inches(1), Inches(3), Inches(3), Inches(1))
        box.text_frame.text = "After them"
        path = tmp_path / "deck.pptx"
        prs.save(path)

        content = await extract_pptx_content(str(path))

        assert content == "\n# Slide 1\n\n\nIn a group\n\nOn the slide\n\nAfter them"

    async def test_picture_in_the_title_placeholder_does_not_fail_the_deck(self, tmp_path):
        # The picture takes the place of the title and has no `text`.
        png = tmp_path / "logo.png"
        Image.new("RGB", (10, 10), "red").save(png)
        prs = PowerPointPresentation()
        slide = prs.slides.add_slide(prs.slide_layouts[5])
        title = slide.shapes.title._element
        picture = slide.shapes.add_picture(str(png), Inches(1), Inches(1))._element
        picture.nvPicPr.nvPr.append(title.nvSpPr.nvPr.ph)
        title.getparent().remove(title)
        assert not hasattr(slide.shapes.title, "text")
        box = slide.shapes.add_textbox(Inches(1), Inches(3), Inches(3), Inches(1))
        box.text_frame.text = "Below the picture"
        path = tmp_path / "deck.pptx"
        prs.save(path)

        content = await extract_pptx_content(str(path))

        assert content == "\n# Slide 1\n\n\nBelow the picture"


# ---------------------------------------------------------------------------
# xlsx.py parsing, on real .xlsx files written with openpyxl
# ---------------------------------------------------------------------------
from openpyxl import Workbook  # noqa: E402
from openpyxl.chart import BarChart, Reference  # noqa: E402

from content_core.processors.document.xlsx import extract_xlsx_content  # noqa: E402


def _add_chart_sheet(wb, data, title, index=None):
    chart = BarChart()
    chart.add_data(Reference(data, min_col=2, min_row=1, max_row=2), titles_from_data=True)
    wb.create_chartsheet(title, index).add_chart(chart)


class TestXlsxContent:
    async def test_chart_sheet_does_not_fail_the_workbook(self, tmp_path):
        # A chart sheet has no cells: reading its rows failed every sheet.
        wb = Workbook()
        sales = wb.active
        sales.title = "Sales"
        sales.append(["Region", "Total"])
        sales.append(["EMEA", 42])
        notes = wb.create_sheet("Notes")
        notes.append(["Checked"])
        _add_chart_sheet(wb, sales, "First chart", 0)
        _add_chart_sheet(wb, sales, "Middle chart", 2)
        path = tmp_path / "chart.xlsx"
        wb.save(path)

        with patch("content_core.processors.document.xlsx.logger") as mock_logger:
            content = await extract_xlsx_content(str(path))

        assert [call.args[0] for call in mock_logger.warning.call_args_list] == [
            "Skipping XLSX chart sheet 'First chart'",
            "Skipping XLSX chart sheet 'Middle chart'",
        ]
        assert content == (
            "\n# Sheet: Sales\n\n| Region | Total |\n| --- | --- |\n| EMEA | 42 |\n"
            "\n# Sheet: Notes\n\n| Checked |\n| --- |"
        )

    async def test_only_chart_sheets_raises(self, tmp_path):
        # Nothing could be read, so it must not look like an empty workbook.
        wb = Workbook()
        _add_chart_sheet(wb, wb.active, "Chart")
        wb.remove(wb.active)
        path = tmp_path / "only-chart.xlsx"
        wb.save(path)

        with pytest.raises(FileOperationError, match="no worksheet to read"):
            await extract_xlsx_content(str(path))


# --- a file that cannot be read raises instead of returning empty content ---

from content_core import extract_content  # noqa: E402

INPUT_CONTENT = Path(__file__).parent.parent / "input_content"
OFFICE_EXTENSIONS = ["docx", "xlsx", "pptx", "odt", "ods", "odp"]


def _fixture_with_part(path, part, data_or_change):
    """Copy the OpenDocument fixture of the same extension, replacing or adding ``part``."""
    seen = False
    with (
        zipfile.ZipFile(INPUT_CONTENT / f"file{path.suffix}") as source,
        zipfile.ZipFile(path, "w") as target,
    ):
        for name in source.namelist():
            data = source.read(name)
            if name == part:
                data = data_or_change(data) if callable(data_or_change) else data_or_change
                seen = True
            elif name == "META-INF/manifest.xml" and part not in source.namelist():
                entry = (
                    f'<manifest:file-entry manifest:full-path="{part}"'
                    ' manifest:media-type="text/xml"/></manifest:manifest>'
                ).encode("utf-8")
                data = data.replace(b"</manifest:manifest>", entry)
            target.writestr(name, data)
        if not seen:
            target.writestr(
                part,
                data_or_change(b"") if callable(data_or_change) else data_or_change,
            )
    return path


def _fixture_with_embedded_object(path, object_content):
    """Copy the OpenDocument fixture and add a damaged embedded object."""
    with (
        zipfile.ZipFile(INPUT_CONTENT / f"file{path.suffix}") as source,
        zipfile.ZipFile(path, "w") as target,
    ):
        for name in source.namelist():
            data = source.read(name)
            if name == "META-INF/manifest.xml":
                entries = (
                    b'<manifest:file-entry manifest:full-path="Object 1/"'
                    b' manifest:media-type="application/vnd.oasis.opendocument.text"/>'
                    b'<manifest:file-entry manifest:full-path="Object 1/content.xml"'
                    b' manifest:media-type="text/xml"/>'
                )
                data = data.replace(b"</manifest:manifest>", entries + b"</manifest:manifest>")
            target.writestr(name, data)
        target.writestr("Object 1/content.xml", object_content)
    return path


def _fixture_with_content_xml(path, change):
    """Copy the OpenDocument fixture of the same extension, changing its content.xml."""
    return _fixture_with_part(path, "content.xml", change)


class TestUnreadableOfficeFile:
    @pytest.mark.parametrize("extension", OFFICE_EXTENSIONS)
    async def test_corrupt_file_raises_typed_error(self, tmp_path, extension):
        path = tmp_path / f"bad.{extension}"
        path.write_text("not a real file")

        with pytest.raises(FileOperationError, match=f"bad.{extension}"):
            await extract_content(
                file_path=str(path), config=ContentCoreConfig(document_engine="simple")
            )

    @pytest.mark.parametrize("damage", ["cut at the start", "cut near the end", "undeclared prefix"])
    @pytest.mark.parametrize("extension", ["odt", "ods", "odp"])
    async def test_damaged_opendocument_content_raises(self, tmp_path, capsys, extension, damage):
        """odfpy accepts these files and returns what it read before the damage."""

        def break_xml(xml):
            if damage == "cut at the start":
                return xml[: xml.index(b"<office:body>") + 40]
            if damage == "cut near the end":
                return xml[: len(xml) * 9 // 10]
            return xml.replace(b" xmlns:text=", b" xmlns:other=")

        path = _fixture_with_content_xml(tmp_path / f"damaged.{extension}", break_xml)

        with pytest.raises(FileOperationError, match=f"damaged.{extension}"):
            await extract_content(
                file_path=str(path), config=ContentCoreConfig(document_engine="simple")
            )
        assert capsys.readouterr().out == ""

    @pytest.mark.parametrize("part", ["styles.xml", "meta.xml", "settings.xml"])
    @pytest.mark.parametrize("extension", ["odt", "ods", "odp"])
    async def test_damaged_opendocument_unused_part_is_silent(
        self, tmp_path, capsys, extension, part
    ):
        """A damaged styles/meta/settings part must not print XML to stdout or drop content."""
        baseline = await extract_content(
            file_path=str(INPUT_CONTENT / f"file.{extension}"),
            config=ContentCoreConfig(document_engine="simple"),
        )
        capsys.readouterr()

        broken_settings = b'<?xml version="1.0" encoding="UTF-8"?><office:document-settings'
        path = _fixture_with_part(
            tmp_path / f"bad-{part}-{extension}.{extension}",
            part,
            (lambda data: data[: len(data) // 2]) if part != "settings.xml" else broken_settings,
        )

        result = await extract_content(
            file_path=str(path), config=ContentCoreConfig(document_engine="simple")
        )

        assert capsys.readouterr().out == ""
        assert result.content == baseline.content

    @pytest.mark.parametrize("extension", ["odt", "ods", "odp"])
    async def test_damaged_embedded_object_is_silent(
        self, tmp_path, capsys, extension
    ):
        """A damaged part inside an embedded object must not print XML to stdout."""
        baseline = await extract_content(
            file_path=str(INPUT_CONTENT / f"file.{extension}"),
            config=ContentCoreConfig(document_engine="simple"),
        )
        capsys.readouterr()

        path = _fixture_with_embedded_object(
            tmp_path / f"bad-object-{extension}.{extension}",
            b'<?xml version="1.0"?><office:document-content',
        )
        result = await extract_content(
            file_path=str(path), config=ContentCoreConfig(document_engine="simple")
        )

        assert capsys.readouterr().out == ""
        assert result.content == baseline.content

    @pytest.mark.parametrize("extension", ["odt", "ods"])
    async def test_prefix_odfpy_would_declare_still_raises(self, tmp_path, extension):
        """odfpy declares a missing ``table`` itself; the file is malformed all the same."""
        path = _fixture_with_content_xml(
            tmp_path / f"no-table.{extension}",
            lambda xml: xml.replace(b" xmlns:table=", b" xmlns:other="),
        )

        with pytest.raises(FileOperationError, match="unbound prefix"):
            await extract_content(
                file_path=str(path), config=ContentCoreConfig(document_engine="simple")
            )

    @pytest.mark.parametrize(
        "extension, new_document",
        [
            ("odt", OpenDocumentText),
            ("ods", OpenDocumentSpreadsheet),
            ("odp", OpenDocumentPresentation),
        ],
    )
    async def test_opendocument_without_text_returns_empty_content(
        self, tmp_path, extension, new_document
    ):
        path = tmp_path / f"empty.{extension}"
        new_document().save(str(path))

        result = await extract_content(
            file_path=str(path), config=ContentCoreConfig(document_engine="simple")
        )

        assert result.content == ""

    @pytest.mark.parametrize("extension", OFFICE_EXTENSIONS)
    async def test_missing_file_raises_file_not_found(self, tmp_path, extension):
        with pytest.raises(FileNotFoundError):
            await extract_content(
                file_path=str(tmp_path / f"missing.{extension}"),
                config=ContentCoreConfig(document_engine="simple"),
            )

    @pytest.mark.parametrize(
        "extension, mime", [("docx", DOCX_MIME), ("pptx", PPTX_MIME), ("xlsx", XLSX_MIME)]
    )
    async def test_missing_file_reaching_the_extractor(self, tmp_path, config, extension, mime):
        """python-docx and python-pptx raise an error of their own for one."""
        with pytest.raises(FileNotFoundError, match=f"missing.{extension}"):
            await extract_office(str(tmp_path / f"missing.{extension}"), mime, config)

    async def test_document_without_text_returns_empty_content(self, tmp_path):
        path = tmp_path / "empty.docx"
        WordDocument().save(str(path))

        result = await extract_content(
            file_path=str(path), config=ContentCoreConfig(document_engine="simple")
        )

        assert result.content == ""

    async def test_empty_workbook_does_not_raise(self, tmp_path):
        path = tmp_path / "empty.xlsx"
        Workbook().save(str(path))

        result = await extract_content(
            file_path=str(path), config=ContentCoreConfig(document_engine="simple")
        )

        assert "# Sheet: Sheet" in result.content
