"""Unit tests for content_core.processors.text."""

import time
from unittest.mock import AsyncMock, patch

import pytest

from content_core.common.exceptions import FileOperationError
from content_core.config import ContentCoreConfig
from content_core.processors.text import (
    _converted_text_length,
    _visible_text_length,
    detect_html,
    extract_html_title,
    extract_text_file,
    process_text,
    strip_html_head,
)


@pytest.fixture
def config():
    return ContentCoreConfig()


# Reproduction from lfnovo/content-core#105: prose that quotes HTML tags.
ISSUE_105_TEXT = (
    "# A paper about web scrapers\n"
    'The page is wrapped in <html> and the title sits in <div class="title"> '
    "with a <span> inside. We parse the DOM with BeautifulSoup.\n\n"
    "We filter out all DOM element nodes with <script> and <style>, as well as "
    "delete all attributes.\n\n"
    "Paragraph three, after the tag. Lorem ipsum dolor sit amet."
)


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

    async def test_prose_quoting_html_tags_returned_in_full(self, config):
        result = await process_text(ISSUE_105_TEXT, config)
        assert result.content == ISSUE_105_TEXT
        assert "Paragraph three, after the tag." in result.content

    async def test_conversion_losing_most_text_keeps_original(self, config):
        # Well-formed elements trip detection, then an unclosed <script> makes
        # markdownify drop everything after it.
        text = (
            "<p>Intro paragraph.</p><p>Second paragraph.</p>"
            "<p>The parser sees <script> here and swallows the rest. "
            + "Important trailing content. " * 20
            + "</p>"
        )
        assert detect_html(text) is True
        result = await process_text(text, config)
        assert result.content == text
        assert result.source_type == "text"
        assert result.identified_type == "text/plain"

    @pytest.mark.parametrize("construct", ["<script>", "<style>", "<!--", "<span"])
    async def test_unclosed_construct_past_midpoint_keeps_original(self, config, construct):
        # Two closed paragraphs trip detection; the unclosed raw-text element,
        # comment or tag sits past the midpoint, so the ratio guard alone would
        # keep the truncated conversion.
        text = (
            "<p>" + "alpha " * 20 + "</p><p>" + "beta " * 20 + "</p>"
            f"<p>quoted {construct} and then " + "tail words " * 10
        )
        assert detect_html(text) is True
        assert _visible_text_length(text)[1] is True
        with patch("content_core.processors.text.logger") as mock_logger:
            result = await process_text(text, config)
        assert result.content == text
        mock_logger.warning.assert_called_once()

    @pytest.mark.parametrize(
        "self_closing", ['<script src="app.js"/>', '<style type="text/css"/>']
    )
    async def test_self_closing_raw_text_tag_does_not_discard_conversion(
        self, config, self_closing
    ):
        # XHTML pages carry self-closing tags; they are not unclosed elements.
        html = (
            "<!DOCTYPE html><html><head><title>Page</title></head><body>"
            f"<p>One</p><p>Two</p>{self_closing}</body></html>"
        )
        assert _visible_text_length(html)[1] is False
        result = await process_text(html, config)
        assert result.title == "Page"
        assert "One" in result.content
        assert "Two" in result.content
        assert "<p>" not in result.content

    async def test_unquoted_slash_raw_text_tag_is_not_self_closing(self, config):
        # HTML keeps <script src=app.js/> open: the slash belongs to the
        # unquoted attribute value, so the loss guard must stay decisive.
        text = "<p>One</p><p>Two</p><script src=app.js/>tail words"
        assert detect_html(text) is True
        assert _visible_text_length(text)[1] is True
        with patch("content_core.processors.text.logger") as mock_logger:
            result = await process_text(text, config)
        assert result.content == text
        mock_logger.warning.assert_called_once()

    async def test_long_link_destination_does_not_mask_lost_text(self, config):
        href = "https://example.com/" + "a" * 500
        text = (
            f'<p>Intro.</p><p>See <a href="{href}">the link</a>.</p>'
            "<p>x <script> " + "lost words " * 40 + "</p>"
        )
        assert detect_html(text) is True
        result = await process_text(text, config)
        assert result.content == text

    async def test_gt_in_quoted_attribute_is_not_counted_as_text(self, config):
        title = "a > " + "attribute words " * 30
        text = f'<p title="{title}">Hello visible world.</p><p>Second paragraph.</p>'
        result = await process_text(text, config)
        assert "Hello visible world." in result.content
        assert "attribute words" not in result.content

    async def test_gt_in_quoted_attribute_of_link_converts_to_just_the_text(self, config):
        text = (
            '<html><div data-note="x > this is a long attribute value">OK</div>'
            '<a title="a > long title text here" href="https://example.com/">OK2</a></html>'
        )
        result = await process_text(text, config)
        assert "attribute value" not in result.content
        assert "OK" in result.content
        assert "OK2" in result.content
        assert "<div" not in result.content

    async def test_image_alt_text_does_not_mask_lost_text(self, config):
        alt = "alt words " * 40
        text = (
            f'<p>Intro.</p><p>Look <img src="a.png" alt="{alt}"> here.</p>'
            "<p>x <script> " + "lost words " * 10 + "</p>"
        )
        result = await process_text(text, config)
        assert result.content == text

    async def test_markdown_link_example_in_pre_block_converts(self, config):
        url = "https://example.com/" + "a" * 300
        text = f"<p>Intro.</p><pre>[label]({url})</pre><p>Tail.</p>"
        result = await process_text(text, config)
        assert result.content != text
        assert f"[label]({url})" in result.content
        assert "<pre>" not in result.content

    async def test_markdown_link_example_in_inline_code_converts(self, config):
        url = "https://example.com/" + "a" * 300
        text = f"<p>Use <code>[label]({url})</code> syntax.</p><p>Tail.</p>"
        result = await process_text(text, config)
        assert result.content != text
        assert f"`[label]({url})`" in result.content
        assert "<code>" not in result.content

    async def test_loss_guard_logs_warning(self, config):
        text = "<p>Intro.</p><p>Second.</p><p>x <script> " + "lost words " * 40 + "</p>"
        with patch("content_core.processors.text.logger") as mock_logger:
            await process_text(text, config)
        mock_logger.warning.assert_called_once()

    async def test_scripts_styles_and_head_are_not_counted_as_loss(self, config):
        html = (
            "<html><head><title>T</title><style>"
            + "p { color: red; } " * 50
            + "</style></head><body><h1>Heading</h1><p>Body text.</p>"
            "<script>" + "var x = 1; " * 50 + "</script></body></html>"
        )
        result = await process_text(html, config)
        assert result.title == "T"
        assert "Heading" in result.content
        assert "Body text." in result.content
        assert "var x" not in result.content
        assert "color: red" not in result.content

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

    def test_html_mentioned_mid_text_not_detected(self):
        assert detect_html("the <html> tag is where a document starts") is False

    def test_prose_quoting_unclosed_tags_not_detected(self):
        assert detect_html(ISSUE_105_TEXT) is False

    def test_quoted_opening_tags_without_closers_not_detected(self):
        assert detect_html("Use <div> and <span> and <p> to lay out a page.") is False

    @pytest.mark.parametrize(
        "text",
        ["<body>one</b> <body>two</b>", "<abbr>one</a> <blink>two</b>"],
    )
    def test_tag_names_are_matched_whole(self, text):
        assert detect_html(text) is False

    def test_repeated_openers_with_one_closer_not_detected(self):
        assert detect_html("Quote <div> and <div> then </div> in prose.") is False

    def test_each_closer_pairs_with_one_opener(self):
        assert detect_html("<div>one<div>two</div></div>") is True

    def test_closed_elements_detected(self):
        assert detect_html("<div>one</div>\n<span>two</span>") is True

    def test_nested_closed_elements_detected(self):
        assert detect_html("<div><p>nested</p></div>") is True

    def test_closing_tag_before_opening_tag_not_counted(self):
        assert detect_html("</p> stray, then <p> and <div> with no closers") is False

    def test_unclosed_paragraphs_with_one_final_closer_not_detected(self):
        assert detect_html("<p>one<p>two</p>") is False


class TestLossMeasurement:
    def test_visible_text_ignores_markup_comments_scripts_and_head(self):
        text = (
            "<head><title>T</title></head><!-- hidden --><p class='x'>Ab1</p>"
            "<script>var x = 1;</script><style>p{}</style>&amp;c"
        )
        assert _visible_text_length(text) == (4, False)

    def test_visible_text_keeps_unclosed_constructs_as_text(self):
        assert _visible_text_length("<p>a</p><script>bcd") == (4, True)
        assert _visible_text_length("<p>a</p><style>bcd") == (4, True)
        assert _visible_text_length("<p>a</p><!-- bcd") == (4, True)
        assert _visible_text_length("<p>a</p><b title='x") == (8, True)
        assert _visible_text_length('a < b and c > d') == (7, False)
        assert _visible_text_length('<p>a</p><script src="app.js"/>') == (1, False)
        assert _visible_text_length("<p>a</p><!-- bcd -->") == (1, False)

    def test_visible_text_self_closing_marker_only_outside_attribute_values(self):
        # Slash inside an unquoted value: the raw-text element stays open.
        assert _visible_text_length("<p>a</p><script src=app.js/>tail") == (5, True)
        assert _visible_text_length("<p>a</p><style src=x/>tail") == (5, True)
        # Slash after a quoted value, whitespace or a boolean attribute is a marker.
        assert _visible_text_length('<p>a</p><script src="app.js"/>tail') == (5, False)
        assert _visible_text_length('<p>a</p><script src="app.js" />tail') == (5, False)
        assert _visible_text_length("<p>a</p><script defer/>tail") == (5, False)

    def test_visible_text_skips_gt_inside_quoted_attributes(self):
        assert _visible_text_length('<div data-note="x > long value">OK</div>') == (2, False)
        assert _visible_text_length("<a title='a > b'>OK</a>") == (2, False)

    def test_converted_length_ignores_link_destinations_and_image_alt(self):
        html = (
            '<p>See <a href="https://example.com/abc">the link</a> '
            'and <img src="img.png" alt="alt text"> end</p>'
        )
        assert _converted_text_length(html) == len("Seethelinkandend")

    def test_converted_length_keeps_code_as_is(self):
        html = "<p>Intro</p><pre>[a](http://x)</pre><p>Tail <a href='http://y'>b</a></p>"
        assert _converted_text_length(html) == len("Intro") + len("ahttpx") + len("Tail") + 1


def _pad(opener: str, count: int = 20_000, size: int = 1_000_000) -> str:
    return (opener + "x" * (size // count - len(opener))) * count


def _adversarial_inputs(size: int = 1_000_000) -> dict[str, str]:
    count = size // 50
    return {
        "unclosed_script": "<p>a</p><p>b</p>" + _pad("<script>", count, size),
        "unclosed_style": "<p>a</p><p>b</p>" + _pad("<style>", count, size),
        "unclosed_comment": "<p>a</p><p>b</p>" + _pad("<!--", count, size),
        "unterminated_tag": "<!doctype html>" + _pad("<x", count, size),
        "unterminated_structural_tag": _pad("<p ", count, size),
        "unclosed_quote": "<p>a</p><p>b</p>" + _pad('<a title="', count, size),
        "unclosed_head": "<p>a</p><p>b</p>" + _pad("<head>", count, size),
        "unclosed_title": "<p>a</p><p>b</p>" + _pad("<title>", count, size),
        "closed_comments_without_document": "<!--a-->" * (size // 8),
        "many_openers_no_closers": _pad("<div>", count, size),
    }


# Roughly 1 MB inputs with 20,000 unclosed openers. Scans that look ahead for a
# terminator from every opener take minutes on these; linear ones take a small
# fraction of a second. The bound leaves headroom for a loaded CI runner while
# still failing a slow regression, not only a hang.
ADVERSARIAL_INPUTS = _adversarial_inputs()
ADVERSARIAL_TIME_LIMIT_SECONDS = 5.0


class TestAdversarialInput:
    @pytest.mark.parametrize("name", ADVERSARIAL_INPUTS)
    def test_scans_stay_linear(self, name):
        text = ADVERSARIAL_INPUTS[name]
        started = time.perf_counter()
        detect_html(text)
        _visible_text_length(text)
        extract_html_title(text)
        strip_html_head(text)
        assert time.perf_counter() - started < ADVERSARIAL_TIME_LIMIT_SECONDS

    @pytest.mark.parametrize("name", ADVERSARIAL_INPUTS)
    def test_scans_scale_linearly(self, name):
        small = _adversarial_inputs(size=250_000)[name]
        large = ADVERSARIAL_INPUTS[name]

        def scan(text):
            started = time.perf_counter()
            detect_html(text)
            _visible_text_length(text)
            extract_html_title(text)
            strip_html_head(text)
            return time.perf_counter() - started

        small_time = scan(small)
        large_time = scan(large)
        # Four times the input should take about four times as long; quadratic
        # scans grow about sixteen times. The floor absorbs CI scheduling noise.
        assert large_time < small_time * 8 + 0.5, (small_time, large_time)

    @pytest.mark.parametrize("markdown", ["`" * 1_000_000, "](" * 500_000, "![a" * 300_000, "```\n" * 200_000])
    def test_converted_length_stays_linear(self, markdown):
        started = time.perf_counter()
        _converted_text_length(markdown)
        assert time.perf_counter() - started < ADVERSARIAL_TIME_LIMIT_SECONDS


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
