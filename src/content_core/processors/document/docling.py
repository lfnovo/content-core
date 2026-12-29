"""
Docling-based document extraction processor.
"""

import asyncio
import json
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
from urllib.parse import urlsplit

from content_core.common.exceptions import ConfigurationError, FileOperationError
from content_core.config import ContentCoreConfig
from content_core.common.messages import (
    DOCLING_MISSING_MESSAGE,
    OCR_ENGINE_MISSING_MESSAGE,
)
from content_core.common.state import ExtractionOutput
from content_core.logging import logger

DOCLING_AVAILABLE = False
try:
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        PdfPipelineOptions,
        PictureDescriptionApiOptions,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption

    DOCLING_AVAILABLE = True
except ImportError:
    InputFormat = None  # type: ignore
    PdfPipelineOptions = None  # type: ignore
    PictureDescriptionApiOptions = None  # type: ignore
    PdfFormatOption = None  # type: ignore

    class DocumentConverter:  # type: ignore[no-redef]
        """Stub when docling is not installed."""

        def __init__(self, **kwargs):
            raise ImportError(DOCLING_MISSING_MESSAGE)

        def convert(self, source: str):
            raise ImportError(DOCLING_MISSING_MESSAGE)

# One conversion at a time: two at once abort the whole process on Apple GPUs,
# where PyTorch cannot be used from several threads. A thread of its own also
# keeps waiting conversions from filling the default executor.
def _create_executor() -> None:
    global _executor
    _executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="docling")


_create_executor()
if hasattr(os, "register_at_fork"):
    # Threads do not survive a fork: the child would wait on the parent's forever.
    os.register_at_fork(after_in_child=_create_executor)

# Supported MIME types for Docling extraction
DOCLING_SUPPORTED = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/markdown",
    # "text/plain", #docling currently not supporting txt
    "text/x-markdown",
    "text/csv",
    "text/html",
    "image/png",
    "image/jpeg",
    "image/tiff",
    "image/bmp",
}


def _picture_description_api_options(
    config: ContentCoreConfig,
) -> Optional["PictureDescriptionApiOptions"]:
    """Build the options that send picture description to an OpenAI-compatible
    endpoint, or return None to keep docling's inline default model.

    ``docling_vision_url`` is the switch: without it, nothing leaves the
    machine and the other ``docling_vision_*`` settings are ignored.
    """
    if not config.docling_vision_url or PictureDescriptionApiOptions is None:
        return None

    # The token limit field name differs across OpenAI-compatible servers:
    # newer ones expect max_completion_tokens, older ones only accept
    # max_tokens. docling_vision_token_param selects the name.
    params: dict = {config.docling_vision_token_param: config.docling_vision_max_tokens}
    if config.docling_vision_model:
        params["model"] = config.docling_vision_model

    # Only send an Authorization header when a key is configured; keyless
    # local servers may reject an empty bearer token.
    headers = {}
    if config.docling_vision_api_key:
        headers["Authorization"] = f"Bearer {config.docling_vision_api_key}"

    kwargs = {}
    if config.docling_vision_prompt:
        kwargs["prompt"] = config.docling_vision_prompt

    # Log only scheme and host: the URL may carry credentials in its
    # userinfo or query string.
    endpoint = urlsplit(config.docling_vision_url)
    logger.debug(
        f"Docling picture description via {endpoint.scheme}://{endpoint.hostname} "
        f"(model={config.docling_vision_model or 'server default'})"
    )
    return PictureDescriptionApiOptions(
        url=config.docling_vision_url,
        headers=headers,
        params=params,
        timeout=config.docling_vision_timeout,
        **kwargs,
    )


def _ocr_engine_missing(converter: "DocumentConverter") -> bool:
    """Whether Docling looked for an OCR engine and found none it can use.

    Docling only logs it, and the conversion still succeeds. It keeps the engine
    it picked in a private attribute. Checking which packages are installed
    instead would repeat its selection rules here. A format that needs no OCR,
    such as DOCX, has no ``ocr_model``.
    """
    models = (
        getattr(pipeline, "ocr_model", None)
        for pipeline in converter.initialized_pipelines.values()
    )
    return any(
        model.enabled and getattr(model, "_engine", model) is None
        for model in models
        if model is not None
    )


def _convert(source: str, config: ContentCoreConfig) -> str:
    """Convert ``source`` and return it in the configured output format.

    Loading the models, converting and exporting all block, so
    ``extract_docling`` runs this off the event loop (D-004).
    """
    if DOCLING_AVAILABLE and PdfPipelineOptions is not None:
        pipeline_kwargs = {}
        api_vision_options = None
        if config.docling_vision:
            api_vision_options = _picture_description_api_options(config)
            if api_vision_options is not None:
                pipeline_kwargs["picture_description_options"] = api_vision_options
        pipeline_options = PdfPipelineOptions(
            do_ocr=config.docling_ocr,
            do_formula_enrichment=config.docling_formulas,
            do_picture_description=config.docling_vision,
            do_chart_extraction=config.docling_vision,
            enable_remote_services=api_vision_options is not None,
            **pipeline_kwargs,
        )
        converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
            }
        )
    else:
        converter = DocumentConverter()

    fmt = config.docling_output_format
    try:
        doc = converter.convert(source).document
        # The document's text and not the output: HTML and JSON are never empty.
        if (
            config.docling_ocr
            and _ocr_engine_missing(converter)
            and not doc.export_to_markdown(image_placeholder="").strip()
        ):
            raise ConfigurationError(OCR_ENGINE_MISSING_MESSAGE.format(source=source))
        if fmt == "html":
            return doc.export_to_html()
        if fmt == "json":
            return json.dumps(doc.export_to_dict(), ensure_ascii=False)
        return doc.export_to_markdown()
    except (FileNotFoundError, ConfigurationError):
        raise
    except ImportError as e:
        # Docling is installed, but a package it needs for this format is not
        # (OpenDocument needs odfdo). The message names it.
        raise ConfigurationError(str(e)) from e
    except Exception as e:
        raise FileOperationError(f"Docling extraction failed for {source}: {e}") from e


async def extract_docling(source: str, config: ContentCoreConfig) -> ExtractionOutput:
    """Extract content using Docling."""
    if not source:
        raise ValueError("No input provided for Docling extraction.")

    # A copy: the caller may change its config while this conversion waits its turn.
    config = config.model_copy()
    output = await asyncio.get_event_loop().run_in_executor(
        _executor, _convert, source, config
    )
    return ExtractionOutput(
        content=output,
        source_type="file",
        identified_type="",
        metadata={"docling_format": config.docling_output_format},
    )
