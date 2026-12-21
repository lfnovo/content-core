"""Unit tests for content_core.processors.text."""

from unittest.mock import AsyncMock, patch

import pytest

from content_core.common.exceptions import FileOperationError
from content_core.config import ContentCoreConfig
from content_core.processors.text import (
    conversion_lost_content,
    detect_html,
    extract_html_title,
    extract_text_file,
    process_text,
    strip_html_head,
)


@pytest.fixture
def config():
    return ContentCoreConfig()


class TestProcessText:
    async def test_plain_text_returned_unchanged(self, config):
        result = await process_text("Hello, world!", config)
        assert result.content == "Hello, world!"
        assert result.source_type == "text"
        assert result.identified_type == "text/plain"

    async def test_html_content_converted_to_markdown(self, config):
        html = "<h1>Title</h1><p>Body</p>"
        result = await process_text(html, config)
        # markdownify converts h1 to "# Title\n\n" and p to "Body\n\n"
        assert "Title" in result.content
        assert "Body" in result.content
        assert result.source_type == "text"

    async def test_minimal_html_below_threshold_unchanged(self, config):
        text = "Hello <br> world"
        result = await process_text(text, config)
        # Only 1 tag, below threshold of 2
        assert result.content == text

    async def test_empty_string_returns_empty_output(self, config):
        result = await process_text("", config)
        assert result.content == ""
        assert result.source_type == "text"
        assert result.identified_type == "text/plain"

    async def test_html_conversion_runs_off_the_event_loop(self, config):
        import threading

        import content_core.processors.text as text_module

        loop_thread = threading.current_thread()
        seen = []
        real_md = text_module.md

        def recording_md(*args, **kwargs):
            seen.append(threading.current_thread())
            return real_md(*args, **kwargs)

        with patch.object(text_module, "md", side_effect=recording_md):
            result = await process_text("<h1>Title</h1><p>Body</p>", config)

        assert "Body" in result.content
        assert seen and seen[0] is not loop_thread

    async def test_html_conversion_failure_keeps_original(self, config):
        html = "<h1>Title</h1><p>Body</p>"
        with patch("content_core.processors.text.md", side_effect=RuntimeError("boom")):
            result = await process_text(html, config)
        assert result.content == html


    async def test_prose_quoting_tags_returned_in_full(self, config):
        # CCORE-105: prose that mentions tags, including an unclosed <script>,
        # used to be converted and truncated at the <script>.
        text = (
            'The page is wrapped in <html> and the title sits in <div class="title"> '
            "with a <span> inside.\n\n"
            "We filter out all DOM element nodes with <script> and <style>, "
            "as well as delete all attributes.\n\n"
            "Paragraph three, after the tag. Lorem ipsum dolor sit amet."
        )
        result = await process_text(text, config)
        assert result.content == text

    async def test_conversion_that_loses_text_keeps_original(self, config):
        # Real HTML with an unclosed <script>: markdownify drops everything
        # after it, so the original is kept instead.
        html = (
            "<h1>Title</h1><p>Intro</p><script>\n"
            + "<p>" + "Lots of text that comes after the script tag. " * 20 + "</p>"
        )
        result = await process_text(html, config)
        assert result.content == html

    async def test_conversion_loss_guard_uses_converted_output(self, config):
        html = "<h1>Title</h1><p>" + "body words " * 50 + "</p>"
        with patch("content_core.processors.text.md", return_value="# Title"):
            result = await process_text(html, config)
        assert result.content == html


class TestConversionLostContent:
    def test_full_conversion_not_lost(self):
        assert conversion_lost_content("<p>Hello world</p>", "Hello world") is False

    def test_truncated_conversion_lost(self):
        original = "<p>" + "word " * 100 + "</p>"
        assert conversion_lost_content(original, "word word") is True

    def test_script_and_style_content_not_counted(self):
        original = (
            "<style>" + "body{color:red}" * 50 + "</style>"
            "<script>" + "var x = 1;" * 50 + "</script><p>Visible text</p>"
        )
        assert conversion_lost_content(original, "Visible text") is False

    def test_empty_original_not_lost(self):
        assert conversion_lost_content("<br><hr>", "") is False


class TestDetectHtml:
    def test_headings_and_paragraphs_detected(self):
        html = "<h1>Title</h1><p>Paragraph text</p>"
        assert detect_html(html) is True

    def test_plain_text_not_detected(self):
        assert detect_html("Just some plain text with no tags") is False

    def test_single_tag_below_threshold(self):
        assert detect_html("Hello <br> world") is False

    def test_multiple_structural_tags_detected(self):
        html = "<div>Section</div><p>Text</p><ul><li>Item</li></ul>"
        assert detect_html(html) is True

    def test_doctype_document_detected_regardless_of_tag_count(self):
        html = "<!DOCTYPE html><html><head><title>T</title></head><body><p>Hi</p></body></html>"
        assert detect_html(html) is True

    def test_html_root_tag_detected(self):
        assert detect_html("<html><body>bare</body></html>") is True

    def test_leading_comment_before_doctype_detected(self):
        assert detect_html("<!-- generated -->\n<!doctype html><html></html>") is True

    def test_opening_tags_without_closing_not_detected(self):
        text = 'the title sits in <div class="title"> with a <span> and a <p> inside'
        assert detect_html(text) is False

    def test_single_closed_element_not_detected(self):
        assert detect_html("write <b>bold</b> text with <i> tags") is False

    def test_fragment_with_attributes_detected(self):
        html = '<p class="intro">Hi <a href="https://example.com">link</a></p>'
        assert detect_html(html) is True

    def test_closing_before_opening_not_counted(self):
        assert detect_html("</p> comes before <p>, and </div> before <div>") is False

    def test_html_mentioned_mid_text_not_detected(self):
        assert detect_html("the <html> tag is where a document starts") is False


class TestExtractTextFile:
    async def test_reads_file_content(self, config, tmp_path):
        file_content = "This is the file content."
        path = tmp_path / "file.txt"
        path.write_text(file_content, encoding="utf-8")

        result = await extract_text_file(str(path), config)
        assert result.content == file_content
        assert result.source_type == "file"
        assert result.identified_type == "text/plain"

    async def test_nonexistent_file_raises_error(self, config):
        with patch(
            "content_core.processors.text.asyncio.get_event_loop"
        ) as mock_loop:
            mock_loop.return_value.run_in_executor = AsyncMock(
                side_effect=FileNotFoundError("File not found at /no/such/file.txt")
            )

            with pytest.raises(FileNotFoundError):
                await extract_text_file("/no/such/file.txt", config)

    async def test_read_failure_raises_file_operation_error(self, config):
        with patch(
            "content_core.processors.text.asyncio.get_event_loop"
        ) as mock_loop:
            mock_loop.return_value.run_in_executor = AsyncMock(
                side_effect=PermissionError("denied")
            )

            with pytest.raises(FileOperationError) as exc_info:
                await extract_text_file("/locked/file.txt", config)
            assert isinstance(exc_info.value.__cause__, PermissionError)


class TestExtractHtmlTitle:
    def test_title_extracted(self):
        assert extract_html_title("<html><head><title>My Page</title></head></html>") == "My Page"

    def test_title_whitespace_stripped(self):
        html = "<html><head><title>\n   Spaced   Title \n</title></head></html>"
        assert extract_html_title(html) == "Spaced   Title"

    def test_title_entities_decoded(self):
        html = "<title>Tom &amp; Jerry&#39;s</title>"
        assert extract_html_title(html) == "Tom & Jerry's"

    def test_missing_title_returns_empty(self):
        assert extract_html_title("<html><body><p>No title</p></body></html>") == ""

    def test_empty_title_returns_empty(self):
        assert extract_html_title("<title>   </title>") == ""


class TestStripHtmlHead:
    def test_head_block_removed(self):
        html = "<html><HEAD><title>T</title>\n<style>p{}</style></HEAD><body><p>x</p></body></html>"
        assert strip_html_head(html) == "<html><body><p>x</p></body></html>"

    def test_no_head_unchanged(self):
        html = "<html><body><p>x</p></body></html>"
        assert strip_html_head(html) == html

    async def test_title_does_not_leak_into_content(self, config):
        html = "<html><head><title>Leaky</title></head><body><h1>Heading</h1><p>Body</p></body></html>"
        result = await process_text(html, config)
        assert result.title == "Leaky"
        assert not result.content.lstrip().startswith("Leaky")
        assert "Leaky" not in result.content
        assert "Heading" in result.content
