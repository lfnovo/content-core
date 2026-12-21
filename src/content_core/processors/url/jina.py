import os
import re

import aiohttp

from content_core.common.exceptions import ExternalServiceError, NotFoundError
from content_core.common.retry import retry_url_api
from content_core.logging import logger

# r.jina.ai answers with a block of "Key: value" metadata lines, then a
# content marker, then the page itself:
#
#     Title: ...
#
#     URL Source: https://...
#
#     Warning: Target URL returned error 403: Forbidden
#
#     Markdown Content:
#     ...
#
# Only lines in a leading block that ends at the marker are metadata; the
# rest is the page's own text.
_METADATA_LINE = re.compile(
    r"^(Title|URL Source|Published Time|Number of Pages|Warning):[ \t]*(.*)$"
)
_CONTENT_MARKER = re.compile(r"^(Markdown|Text|HTML) Content:[ \t]*$")
# Jina answers 200 even when the target failed, and reports the target's
# status in a warning instead.
_TARGET_ERROR = re.compile(
    r"^Target URL returned error (\d{3})(?::[ \t]*(.*))?$", re.IGNORECASE
)


@retry_url_api()
async def _fetch_url_jina(url: str, headers: dict) -> str:
    """Internal function to fetch URL content via Jina - wrapped with retry logic."""
    async with aiohttp.ClientSession(trust_env=True) as session:
        async with session.get(
            f"https://r.jina.ai/{url}", headers=headers
        ) as response:
            # Raise ClientResponseError so retry logic can inspect status code
            # (5xx and 429 will be retried, 4xx will not)
            response.raise_for_status()
            return await response.text()


def _parse_jina_response(text: str) -> tuple[dict, list[str], str]:
    """Split a Jina response into (metadata, warnings, content).

    The leading block is metadata only when it ends at a content marker; that
    is the only way to tell Jina's header lines from page text that happens
    to look like them. Without a marker, the older shape applies: a first
    ``Title:`` line is the title and everything after it is content.
    """
    metadata: dict = {}
    warnings: list[str] = []
    lines = text.split("\n")
    for i, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if _CONTENT_MARKER.match(stripped):
            content = "\n".join(lines[i + 1 :]).strip()
            return metadata, warnings, content
        match = _METADATA_LINE.match(stripped)
        if not match:
            break
        key, value = match.group(1), match.group(2).strip()
        if key == "Warning":
            warnings.append(value)
        else:
            metadata[key] = value

    # No content marker: nothing here is trusted as metadata but a leading title.
    if text.startswith("Title:"):
        first, _, rest = text.partition("\n")
        return {"Title": first[len("Title:") :].strip()}, [], rest.strip()
    return {}, [], text.strip()


def _raise_for_target_error(url: str, warnings: list[str]) -> None:
    """Raise a typed error when Jina reports that the target itself failed."""
    for warning in warnings:
        match = _TARGET_ERROR.match(warning)
        if not match:
            continue
        status = int(match.group(1))
        reason = (match.group(2) or "").strip()
        detail = f"HTTP {status} {reason}".strip()
        if status in (404, 410):
            raise NotFoundError(f"{url} returned {detail} (via jina)")
        raise ExternalServiceError(f"jina failed for {url}: target returned {detail}")


async def extract_url_jina(url: str) -> dict:
    """
    Get the content of a URL using Jina. Uses Bearer token if JINA_API_KEY is set.
    Includes retry logic for transient API failures.

    Args:
        url (str): The URL to extract content from.

    Raises:
        NotFoundError: Jina reported that the target answered 404/410.
        ExternalServiceError: Jina reported any other error from the target.
    """
    headers = {}
    api_key = os.environ.get("JINA_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        text = await _fetch_url_jina(url, headers)
    except Exception as e:
        logger.error(f"Jina extraction failed for {url} after retries: {e}")
        raise

    metadata, warnings, content = _parse_jina_response(text)
    _raise_for_target_error(url, warnings)
    for warning in warnings:
        logger.debug(f"Jina warning for {url}: {warning}")

    title = metadata.get("Title")
    if title:
        logger.debug(
            f"Processed url: {url}, found title: {title}, content: {content[:100]}..."
        )
        return {"title": title, "content": content}
    logger.debug(f"Processed url: {url}, no title, content: {content[:100]}...")
    return {"content": content}
