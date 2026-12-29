"""Unit tests for content_core.processors.document.docling."""

import asyncio
import json
import os
import signal
import sys
import threading
import time
from unittest.mock import MagicMock, patch

import pytest

from content_core.common.exceptions import ConfigurationError, FileOperationError
from content_core.config import ContentCoreConfig
from content_core.extraction import extract_content
from content_core.processors.document.docling import extract_docling


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    """Keep the developer's CCORE_* env vars and config file out."""
    for var in list(os.environ):
        if var.startswith("CCORE_"):
            monkeypatch.delenv(var)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")


@pytest.fixture
def mock_document():
    doc = MagicMock()
    doc.export_to_markdown.return_value = "# Markdown Content\n\nSome text"
    doc.export_to_html.return_value = "<h1>HTML Content</h1><p>Some text</p>"
    return doc


@pytest.fixture
def mock_converter(mock_document):
    converter = MagicMock()
    result = MagicMock()
    result.document = mock_document
    converter.convert.return_value = result
    return converter


class TestExtractDocling:
    async def test_markdown_output(self, mock_converter):
        config = ContentCoreConfig(docling_output_format="markdown")
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            result = await extract_docling("/fake/doc.pdf", config)
            assert result.content == "# Markdown Content\n\nSome text"
            assert result.source_type == "file"
            assert result.metadata["docling_format"] == "markdown"

    async def test_html_output(self, mock_converter):
        config = ContentCoreConfig(docling_output_format="html")
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            result = await extract_docling("/fake/doc.pdf", config)
            assert "<h1>" in result.content
            assert result.metadata["docling_format"] == "html"

    async def test_json_output(self, mock_converter):
        """On a real DoclingDocument: a mock accepts any export method."""
        docling_document = pytest.importorskip("docling_core.types.doc.document")
        doc = docling_document.DoclingDocument(name="doc")
        doc.add_text(label=docling_document.DocItemLabel.TEXT, text="Grüße, 世界")
        mock_converter.convert.return_value.document = doc
        config = ContentCoreConfig(docling_output_format="json")
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            result = await extract_docling("/fake/doc.pdf", config)
            assert json.loads(result.content) == doc.export_to_dict()
            assert "Grüße, 世界" in result.content
            assert result.metadata["docling_format"] == "json"

    async def test_default_format_is_markdown(self, mock_converter):
        config = ContentCoreConfig()  # defaults to "markdown"
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            result = await extract_docling("/fake/doc.pdf", config)
            mock_converter.convert.assert_called_once_with("/fake/doc.pdf")
            assert "Markdown Content" in result.content

    async def test_returns_extraction_output(self, mock_converter):
        config = ContentCoreConfig()
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            result = await extract_docling("/fake/doc.pdf", config)
            from content_core.common.state import ExtractionOutput

            assert isinstance(result, ExtractionOutput)

    async def test_empty_source_raises_value_error(self, mock_converter):
        config = ContentCoreConfig()
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            with pytest.raises(ValueError, match="No input provided"):
                await extract_docling("", config)

    async def test_ocr_enabled_by_default(self):
        """Default config has OCR enabled."""
        config = ContentCoreConfig()
        assert config.docling_ocr is True

    async def test_formulas_disabled_by_default(self):
        """Default config has formulas disabled."""
        config = ContentCoreConfig()
        assert config.docling_formulas is False

    async def test_vision_disabled_by_default(self):
        """Default config has vision disabled."""
        config = ContentCoreConfig()
        assert config.docling_vision is False

    async def test_formulas_flag_passed_to_pipeline(self):
        """docling_formulas=True should pass do_formula_enrichment=True."""
        config = ContentCoreConfig(docling_formulas=True)
        mock_result = MagicMock()
        mock_result.document.export_to_markdown.return_value = "content"
        mock_pipeline_options_cls = MagicMock()
        mock_pdf_format_option_cls = MagicMock()
        mock_input_format = MagicMock()
        with patch(
            "content_core.processors.document.docling.DocumentConverter"
        ) as MockConverter, patch(
            "content_core.processors.document.docling.DOCLING_AVAILABLE", True
        ), patch(
            "content_core.processors.document.docling.PdfPipelineOptions", mock_pipeline_options_cls
        ), patch(
            "content_core.processors.document.docling.PdfFormatOption", mock_pdf_format_option_cls
        ), patch(
            "content_core.processors.document.docling.InputFormat", mock_input_format
        ):
            MockConverter.return_value.convert.return_value = mock_result
            await extract_docling("/fake/doc.pdf", config)
            # Verify DocumentConverter was called with format_options
            call_kwargs = MockConverter.call_args[1]
            assert "format_options" in call_kwargs
            # Verify pipeline option values match config
            pipeline_call_kwargs = mock_pipeline_options_cls.call_args[1]
            assert pipeline_call_kwargs["do_ocr"] == config.docling_ocr
            assert pipeline_call_kwargs["do_formula_enrichment"] is True
            assert pipeline_call_kwargs["do_picture_description"] == config.docling_vision
            assert pipeline_call_kwargs["do_chart_extraction"] == config.docling_vision

    async def test_vision_flag_passed_to_pipeline(self):
        """docling_vision=True should enable picture description and chart extraction."""
        config = ContentCoreConfig(docling_vision=True)
        mock_result = MagicMock()
        mock_result.document.export_to_markdown.return_value = "content"
        mock_pipeline_options_cls = MagicMock()
        mock_pdf_format_option_cls = MagicMock()
        mock_input_format = MagicMock()
        with patch(
            "content_core.processors.document.docling.DocumentConverter"
        ) as MockConverter, patch(
            "content_core.processors.document.docling.DOCLING_AVAILABLE", True
        ), patch(
            "content_core.processors.document.docling.PdfPipelineOptions", mock_pipeline_options_cls
        ), patch(
            "content_core.processors.document.docling.PdfFormatOption", mock_pdf_format_option_cls
        ), patch(
            "content_core.processors.document.docling.InputFormat", mock_input_format
        ):
            MockConverter.return_value.convert.return_value = mock_result
            await extract_docling("/fake/doc.pdf", config)
            call_kwargs = MockConverter.call_args[1]
            assert "format_options" in call_kwargs
            # Verify pipeline option values match config
            pipeline_call_kwargs = mock_pipeline_options_cls.call_args[1]
            assert pipeline_call_kwargs["do_ocr"] == config.docling_ocr
            assert pipeline_call_kwargs["do_formula_enrichment"] == config.docling_formulas
            assert pipeline_call_kwargs["do_picture_description"] is True
            assert pipeline_call_kwargs["do_chart_extraction"] is True


class TestDoclingRunsOffTheEventLoop:
    @pytest.mark.parametrize("fmt,method", [
        ("markdown", "export_to_markdown"),
        ("html", "export_to_html"),
        ("json", "export_to_dict"),
    ])
    async def test_no_step_runs_on_the_event_loop(
        self, mock_converter, mock_document, fmt, method
    ):
        threads = {}

        def record(step, value):
            def call(*args, **kwargs):
                threads[step] = threading.current_thread()
                return value

            return call

        mock_converter.convert.side_effect = record(
            "convert", mock_converter.convert.return_value
        )
        getattr(mock_document, method).side_effect = record(
            "export", {} if fmt == "json" else "content"
        )
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            side_effect=record("build", mock_converter),
        ):
            await extract_docling(
                "/fake/doc.pdf", ContentCoreConfig(docling_output_format=fmt)
            )

        assert set(threads) == {"build", "convert", "export"}
        assert threading.current_thread() not in threads.values()

    async def test_conversions_run_one_at_a_time(self, mock_converter):
        """Two at once abort the process on Apple GPUs.

        They share one thread, so the ones waiting hold no default executor thread.
        """
        threads = set()
        running = 0
        most_running = 0
        result = mock_converter.convert.return_value

        def convert(source):
            nonlocal running, most_running
            threads.add(threading.current_thread())
            running += 1
            most_running = max(most_running, running)
            time.sleep(0.02)
            running -= 1
            return result

        mock_converter.convert.side_effect = convert
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            await asyncio.gather(
                *(extract_docling(f"/fake/{i}.pdf", ContentCoreConfig()) for i in range(4))
            )

        assert mock_converter.convert.call_count == 4
        assert most_running == 1
        assert len(threads) == 1

    async def test_config_changed_while_waiting_is_ignored(self, mock_converter):
        config = ContentCoreConfig(docling_output_format="markdown")
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            release = threading.Event()
            result = mock_converter.convert.return_value

            def convert(source):
                release.wait(5)
                return result

            mock_converter.convert.side_effect = convert
            tasks = [
                asyncio.create_task(extract_docling(f"/fake/{i}.pdf", config))
                for i in range(2)
            ]
            await asyncio.sleep(0)
            config.docling_output_format = "html"
            release.set()
            results = await asyncio.gather(*tasks)

        for result in results:
            assert result.content.startswith("# Markdown Content")
            assert result.metadata["docling_format"] == "markdown"

    @pytest.mark.skipif(not hasattr(os, "fork"), reason="needs os.fork")
    def test_works_in_a_process_forked_after_a_conversion(self, mock_converter):
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            asyncio.run(extract_docling("/fake/parent.pdf", ContentCoreConfig()))
            pid = os.fork()
            if pid == 0:
                signal.signal(signal.SIGALRM, signal.SIG_DFL)
                signal.alarm(5)  # ends the child if the conversion never runs
                try:
                    asyncio.run(extract_docling("/fake/child.pdf", ContentCoreConfig()))
                except BaseException:
                    os._exit(1)
                os._exit(0)
            _, status = os.waitpid(pid, 0)

        assert status == 0


class TestDoclingConversionFailure:
    async def _extract(self, mock_converter, error):
        mock_converter.convert.side_effect = error
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ):
            await extract_docling("/fake/doc.pdf", ContentCoreConfig())

    async def test_failed_conversion_raises_typed_error(self, mock_converter):
        with pytest.raises(FileOperationError, match="/fake/doc.pdf: broken"):
            await self._extract(mock_converter, RuntimeError("broken"))

    async def test_missing_optional_package_raises_configuration_error(self, mock_converter):
        """Docling needs odfdo for OpenDocument files, and says so when converting."""
        message = "The 'odfdo' package is required to process OpenDocument files"
        with pytest.raises(ConfigurationError, match=message):
            await self._extract(mock_converter, ImportError(message))

    @pytest.mark.parametrize("fmt", ["markdown", "html", "dict"])
    async def test_failed_export_raises_typed_error(
        self, mock_converter, mock_document, fmt
    ):
        getattr(mock_document, f"export_to_{fmt}").side_effect = RuntimeError("broken")
        with patch(
            "content_core.processors.document.docling.DocumentConverter",
            return_value=mock_converter,
        ), pytest.raises(FileOperationError, match="/fake/doc.pdf: broken"):
            await extract_docling(
                "/fake/doc.pdf", ContentCoreConfig(docling_output_format="json" if fmt == "dict" else fmt)
            )

    async def test_missing_file_is_not_wrapped(self, mock_converter):
        with pytest.raises(FileNotFoundError):
            await self._extract(mock_converter, FileNotFoundError("/fake/doc.pdf"))


class TestDoclingWithoutOcrEngine:
    """On Docling's own OCR selection and document: mocks would hide a change in them."""

    @pytest.fixture
    def convert(self, monkeypatch):
        """Make conversions return ``text``, with or without an OCR engine."""
        # Not importorskip: a module that Docling moved must fail, not skip.
        from docling.datamodel.accelerator_options import AcceleratorOptions
        from docling.datamodel.pipeline_options import OcrAutoOptions
        from docling.models.stages.ocr.auto_ocr_model import OcrAutoModel
        from docling_core.types.doc.document import DocItemLabel, DoclingDocument

        def set_up(text="", engine=None, picture=False, ocr=True):
            for name in ("ocrmac", "nemotron_ocr", "onnxruntime", "rapidocr", "easyocr"):
                monkeypatch.setitem(sys.modules, name, None)
            model = OcrAutoModel(
                enabled=ocr,
                artifacts_path=None,
                options=OcrAutoOptions(),
                accelerator_options=AcceleratorOptions(),
            )
            assert model._engine is None
            model._engine = engine
            doc = DoclingDocument(name="doc")
            if text:
                doc.add_text(label=DocItemLabel.TEXT, text=text)
            if picture:
                doc.add_picture()
            converter = MagicMock()
            converter.convert.return_value.document = doc
            converter.initialized_pipelines = {"pdf": MagicMock(ocr_model=model)}
            monkeypatch.setattr(
                "content_core.processors.document.docling.DocumentConverter",
                lambda **kwargs: converter,
            )
            return converter

        return set_up

    @pytest.fixture(params=["pdf", "png"])
    def scan(self, request, tmp_path):
        from PIL import Image

        path = tmp_path / f"scan.{request.param}"
        Image.new("RGB", (100, 100), "white").save(path)
        return str(path)

    @pytest.mark.parametrize("engine", ["docling", "auto"])
    async def test_no_text_raises(self, convert, scan, engine):
        convert()
        with pytest.raises(ConfigurationError) as error:
            await extract_content(
                file_path=scan, config=ContentCoreConfig(document_engine=engine)
            )
        assert scan in str(error.value)
        assert 'pip install "docling[rapidocr]"' in str(error.value)
        assert "CCORE_DOCLING_OCR=false" in str(error.value)

    @pytest.mark.parametrize("fmt", ["markdown", "html", "json"])
    @pytest.mark.parametrize("picture", [False, True])
    async def test_no_text_raises_in_every_format(self, convert, fmt, picture):
        """HTML, JSON and the placeholder of a picture are output without content."""
        convert(picture=picture)
        with pytest.raises(ConfigurationError):
            await extract_docling(
                "/fake/scan.pdf", ContentCoreConfig(docling_output_format=fmt)
            )

    async def test_text_layer_needs_no_engine(self, convert):
        convert(text="From the text layer")
        result = await extract_docling("/fake/doc.pdf", ContentCoreConfig())
        assert result.content == "From the text layer"

    async def test_ocr_that_finds_no_text_returns_empty(self, convert):
        convert(engine=MagicMock())
        result = await extract_docling("/fake/scan.pdf", ContentCoreConfig())
        assert result.content == ""

    @pytest.mark.parametrize("model_enabled", [False, True])
    async def test_ocr_turned_off_returns_empty(self, convert, model_enabled):
        """Docling's own default leaves OCR on for images: the setting decides."""
        convert(ocr=model_enabled)
        result = await extract_docling(
            "/fake/scan.png", ContentCoreConfig(docling_ocr=False)
        )
        assert result.content == ""

    async def test_format_without_ocr_returns_empty(self, convert):
        converter = convert()
        converter.initialized_pipelines = {"docx": MagicMock(spec=[])}
        result = await extract_docling("/fake/blank.docx", ContentCoreConfig())
        assert result.content == ""
