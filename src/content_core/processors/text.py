import asyncio
import html
import re

from markdownify import markdownify as md

from content_core.common.exceptions import FileOperationError
from content_core.config import ContentCoreConfig
from content_core.logging import logger
from content_core.common.state import ExtractionOutput


# Minimum number of closed structural elements (an opening tag followed later by
# its closing tag) required to treat text as an HTML fragment. Opening tags alone
# are not enough: prose about HTML quotes them ("the title sits in <div>").
HTML_DETECTION_THRESHOLD = 2

_STRUCTURAL_TAG_NAMES = (
    "p|div|h[1-6]|ul|ol|li|strong|em|b|i|a|code|pre|blockquote|table|thead|tbody|tr|td|th"
    "|article|section|header|footer|nav|span"
)

# Opening and closing structural tags, with the tag name in group 2 and the
# slash (if any) in group 1.
HTML_STRUCTURAL_TAGS = re.compile(
    rf"<(/?)({_STRUCTURAL_TAG_NAMES})\b[^>]*>",
    re.IGNORECASE,
)

# If the converted markdown keeps less than this share of the input's visible
# text, the conversion is discarded and the original content is kept, so no
# text is ever lost silently (e.g. an unclosed <script> swallowing the rest).
MIN_CONVERSION_RETENTION = 0.5

# Elements whose content is not visible text and that markdownify drops.
_INVISIBLE_ELEMENTS_RE = re.compile(
    r"<(script|style|head|template|noscript)\b[^>]*>.*?</\1\s*>|<!--.*?-->",
    re.IGNORECASE | re.DOTALL,
)
_ANY_TAG_RE = re.compile(r"</?[A-Za-z!][^>]*>")
_WORD_CHAR_RE = re.compile(r"\w")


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

    Content that starts with a doctype or ``<html>`` tag is HTML. Otherwise it
    needs at least HTML_DETECTION_THRESHOLD closed structural elements: an
    opening tag followed later by the matching closing tag. Text that only
    mentions tags (``<div class="title">``, ``<span>``) stays plain text.

    Args:
        content: Text content to analyze

    Returns:
        True if the content should be converted from HTML to markdown
    """
    if HTML_DOCUMENT_START.match(content):
        return True
    open_tags: dict[str, int] = {}
    closed = 0
    for match in HTML_STRUCTURAL_TAGS.finditer(content):
        is_closing, name = match.group(1), match.group(2).lower()
        if not is_closing:
            open_tags[name] = open_tags.get(name, 0) + 1
        elif open_tags.get(name):
            open_tags[name] -= 1
            closed += 1
            if closed >= HTML_DETECTION_THRESHOLD:
                return True
    return False


def _visible_text_size(html_content: str) -> int:
    """Rough count of the word characters a reader would see in ``html_content``."""
    text = _INVISIBLE_ELEMENTS_RE.sub(" ", html_content)
    text = html.unescape(_ANY_TAG_RE.sub(" ", text))
    return len(_WORD_CHAR_RE.findall(text))


def conversion_lost_content(original: str, converted: str) -> bool:
    """True when ``converted`` keeps less than MIN_CONVERSION_RETENTION of the
    visible text in ``original``."""
    expected = _visible_text_size(original)
    if expected == 0:
        return False
    kept = len(_WORD_CHAR_RE.findall(converted))
    return kept < expected * MIN_CONVERSION_RETENTION


TITLE_RE = re.compile(
    r"<title[^>]*>(.*?)</title>",
    re.IGNORECASE | re.DOTALL,
)

# <head> carries metadata (title, scripts, styles) that markdownify would
# otherwise render as text at the top of the body.
HEAD_RE = re.compile(r"<head[^>]*>.*?</head>", re.IGNORECASE | re.DOTALL)


def extract_html_title(content: str) -> str:
    """Extract the HTML document title."""
    match = TITLE_RE.search(content)
    if not match:
        return ""

    return html.unescape(match.group(1)).strip()


def strip_html_head(content: str) -> str:
    """Remove the <head>...</head> block so its contents don't leak into the body."""
    return HEAD_RE.sub("", content, count=1)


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
    if conversion_lost_content(content, converted):
        logger.warning(
            "HTML conversion dropped most of the text, keeping the original content"
        )
        return None
    return converted, title


async def process_text(content: str, config: ContentCoreConfig) -> ExtractionOutput:
    """Process text content -- detect and convert HTML to markdown if present."""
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
