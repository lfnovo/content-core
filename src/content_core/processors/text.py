import asyncio
import html
import re

from markdownify import markdownify as md

from content_core.common.exceptions import FileOperationError
from content_core.config import ContentCoreConfig
from content_core.logging import logger
from content_core.common.state import ExtractionOutput


# Minimum number of closed structural elements (an opening tag with a matching
# closing tag after it) required to treat text as HTML. Prose that merely quotes
# tags ("wrap it in <div> and <span>") has openers but no closers.
HTML_DETECTION_THRESHOLD = 2

# Non-void HTML tags that indicate meaningful structure. The name must end at a
# word boundary so that <body>, <abbr> or <blink> do not count as <b> or <a>.
_STRUCTURAL_TAG_NAMES = (
    r"p|div|h[1-6]|ul|ol|li|strong|em|b|i|a|code|pre|blockquote|table|thead|tbody"
    r"|tr|td|th|article|section|header|footer|nav|span"
)

# Opening and closing structural tags in document order; each closing tag pairs
# with at most one earlier opening tag of the same name.
HTML_STRUCTURAL_TAGS = re.compile(
    rf"<(/?)({_STRUCTURAL_TAG_NAMES})(?=[\s/>])[^>]*>", re.IGNORECASE
)

# If converting detected HTML to markdown keeps less than this share of the
# input's visible text, the conversion is discarded, a warning is logged and the
# original text is returned.
HTML_MIN_RETAINED_RATIO = 0.5


# A document that opens with a doctype or <html> tag is HTML regardless of how
# many structural tags its body has (a one-paragraph page is still a page).
HTML_DOCUMENT_START = re.compile(r"[\s\ufeff]*(?:<!--.*?-->\s*)*<(?:!doctype\s+html|html)\b", re.IGNORECASE | re.DOTALL)

# Declared charset in an HTML head, used only when the file is not valid UTF-8.
HTML_CHARSET_RE = re.compile(rb"<meta[^>]+charset\s*=\s*[\"']?\s*([\w.:-]+)", re.IGNORECASE)


def _decode_text_file(raw: bytes) -> str:
    """Decode a text/HTML file: UTF-16 by BOM, then strict UTF-8 (BOM stripped),
    then the declared charset, then cp1252 (superset of latin-1, the usual legacy
    encoding) with replacement."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    match = HTML_CHARSET_RE.search(raw[:4096])
    if match:
        codec = match.group(1).decode("ascii", "ignore")
        try:
            return raw.decode(codec, errors="replace")
        except LookupError:
            logger.debug(f"Unknown declared charset {codec!r}, falling back to cp1252")
    return raw.decode("cp1252", errors="replace")


def detect_html(content: str) -> bool:
    """
    Detect if content is an HTML document or fragment.

    Text is treated as HTML when it opens with a doctype or <html> tag, or when
    it contains at least HTML_DETECTION_THRESHOLD closed structural elements
    (each closing tag pairs with at most one earlier opening tag of the same
    name). Opening tags alone are not enough: prose about HTML routinely quotes
    them.

    Args:
        content: Text content to analyze

    Returns:
        True if the content looks like HTML
    """
    if HTML_DOCUMENT_START.match(content):
        return True

    open_counts: dict[str, int] = {}
    closed = 0
    for match in HTML_STRUCTURAL_TAGS.finditer(content):
        closing, name = match.group(1), match.group(2).lower()
        if not closing:
            open_counts[name] = open_counts.get(name, 0) + 1
        elif open_counts.get(name, 0) > 0:
            open_counts[name] -= 1
            closed += 1
            if closed >= HTML_DETECTION_THRESHOLD:
                return True
    return False


TITLE_RE = re.compile(
    r"<title[^>]*>(.*?)</title>",
    re.IGNORECASE | re.DOTALL,
)

# <head> carries metadata (title, scripts, styles) that markdownify would
# otherwise render as text at the top of the body.
HEAD_RE = re.compile(r"<head[^>]*>.*?</head>", re.IGNORECASE | re.DOTALL)

HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

# A tag whose attribute values may contain ">" inside quotes.
_TAG_BODY = r"""(?:[^>"']|"[^"]*"|'[^']*')*"""
HTML_SCRIPT_STYLE_RE = re.compile(
    rf"<(script|style)\b{_TAG_BODY}>.*?</\1\s*>", re.IGNORECASE | re.DOTALL
)
HTML_ANY_TAG_RE = re.compile(rf"<[!/?]?[A-Za-z]{_TAG_BODY}>")

# Markdown link/image destinations are generated, not visible, text.
MARKDOWN_LINK_DESTINATION_RE = re.compile(r"\]\([^)]*\)")


def extract_html_title(content: str) -> str:
    """Extract the HTML document title."""
    match = TITLE_RE.search(content)
    if not match:
        return ""

    return html.unescape(match.group(1)).strip()


def strip_html_head(content: str) -> str:
    """Remove the <head>...</head> block so its contents don't leak into the body."""
    return HEAD_RE.sub("", content, count=1)


def _alnum_length(text: str) -> int:
    """Count letters and digits so markup and markdown punctuation are ignored."""
    return sum(ch.isalnum() for ch in text)


def _visible_text_length(html_content: str) -> int:
    """Letters and digits a faithful conversion should keep.

    Ignores what markdownify legitimately discards: <head>, comments and closed
    <script>/<style> elements, plus the markup itself.
    """
    text = strip_html_head(html_content)
    text = HTML_COMMENT_RE.sub("", text)
    text = HTML_SCRIPT_STYLE_RE.sub("", text)
    text = HTML_ANY_TAG_RE.sub("", text)
    return _alnum_length(html.unescape(text))


def _converted_text_length(markdown: str) -> int:
    """Letters and digits in converted markdown, without link destinations."""
    return _alnum_length(MARKDOWN_LINK_DESTINATION_RE.sub("]", markdown))


async def extract_text_file(file_path: str, config: ContentCoreConfig) -> ExtractionOutput:
    """Extract content from a plain text file."""

    def _read_file():
        with open(file_path, "rb") as file:
            return _decode_text_file(file.read())

    try:
        content = await asyncio.get_event_loop().run_in_executor(None, _read_file)
        logger.debug(f"Extracted text from {file_path}: {content[:100]}")
        result = await process_text(content, config)
        result.source_type = "file"
        return result
    except FileNotFoundError:
        raise
    except Exception as e:
        raise FileOperationError(f"Failed to read text file {file_path}: {e}") from e


def _convert_html(content: str) -> tuple[str, str] | None:
    """Return (markdown, title) when ``content`` is HTML, else ``None``.

    Detection, title extraction and conversion all grow with the size of the
    content, so ``process_text`` runs this off the event loop (D-004).
    """
    if not detect_html(content):
        return None
    logger.debug("HTML detected in content, converting to markdown")
    title = extract_html_title(content)
    converted = md(strip_html_head(content), heading_style="ATX", bullets="-")
    expected = _visible_text_length(content)
    retained = _converted_text_length(converted)
    if expected and retained < expected * HTML_MIN_RETAINED_RATIO:
        logger.warning(
            f"HTML conversion kept only {retained} of {expected} letters and digits "
            "(unclosed <script>/<style> or quoted tags?); keeping original content"
        )
        return None
    return converted, title


async def process_text(content: str, config: ContentCoreConfig) -> ExtractionOutput:
    """Process text content -- detect and convert HTML to markdown if present.

    The original text is kept when no HTML is detected (see detect_html) or when
    the conversion would drop most of the visible text.
    """
    if not content:
        return ExtractionOutput(
            content=content,
            source_type="text",
            identified_type="text/plain",
        )

    try:
        converted = await asyncio.get_event_loop().run_in_executor(None, _convert_html, content)
    except Exception as e:
        logger.warning(f"HTML conversion failed, keeping original content: {e}")
        converted = None

    if converted is not None:
        markdown, title = converted
        return ExtractionOutput(
            content=markdown,
            title=title,
            source_type="text",
            identified_type="text/plain",
        )

    logger.debug("No HTML detected, keeping content as-is")
    return ExtractionOutput(
        content=content,
        source_type="text",
        identified_type="text/plain",
    )
