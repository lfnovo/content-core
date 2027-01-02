# Content Core Processors

This document describes how Content Core extracts content from different source types. Processors are organized into three categories: URL, document, and media.

## Overview

Content Core automatically selects the appropriate processor based on input:

- **URL provided** -- routes to a URL processor (or YouTube processor for YouTube links)
- **File path provided** -- file type is detected, then routed to the matching document or media processor
- **Text provided** -- handled by the text processor

File type detection is done in pure Python using binary signatures and content analysis. No system library (like libmagic) is required.

## URL Processors

Located in `src/content_core/processors/url/`.

Requests that Content Core makes itself to a URL you pass (the `simple` engine, type detection, file downloads and Reddit) send the User-Agent `content-core/<version> (+https://github.com/lfnovo/content-core)`. Some sites, such as Wikipedia, refuse an HTTP library's default User-Agent; a site that blocks bots in other ways can still answer `403`.

### Engine Selection

The `url_engine` setting controls which processor handles web URLs. When set to `auto` (the default), Content Core tries engines in this order:

1. **Firecrawl** -- if `FIRECRAWL_API_KEY` is set
2. **Jina** -- uses Jina Reader API (works without API key, but `JINA_API_KEY` avoids rate limits)
3. **Crawl4AI** -- if installed (`pip install content-core[crawl4ai]`)
4. **BeautifulSoup** -- always available as the final fallback

### BeautifulSoup (`simple`)

- File: `bs4.py`
- Fetches HTML via aiohttp and extracts meaningful text
- No external API keys required
- Suitable for simple pages; may struggle with JavaScript-heavy sites

### Jina (`jina`)

- File: `jina.py`
- Uses Jina Reader API for clean content extraction
- Works without an API key, but setting `JINA_API_KEY` avoids rate limits
- Good for articles and documentation pages
- Jina answers `200` even when the target site fails, and reports the target's status in its metadata (`Warning: Target URL returned error <code>`). Content Core raises `NotFoundError` for a target 404/410 and `ExternalServiceError` for any other target error, so `auto` moves on to the next engine instead of returning the error page as content

### Firecrawl (`firecrawl`)

- File: `firecrawl.py`
- Uses the Firecrawl API for high-quality web extraction
- Requires `FIRECRAWL_API_KEY`
- Supports self-hosted instances via `FIRECRAWL_API_URL`
- Configurable proxy (`CCORE_FIRECRAWL_PROXY`, default: `auto`) — retries with stealth proxies on anti-bot blocks
- Configurable wait time (`CCORE_FIRECRAWL_WAIT_FOR`, default: `3000`ms) — waits for dynamic content before extraction

### Reddit (automatic)

- File: `reddit.py`
- Automatically detects Reddit post URLs and extracts via the public `.json` endpoint
- Extracts post title, body, metadata (author, score, subreddit), and full comment tree with nested replies
- No API key or authentication needed for public posts
- Falls back to the configured URL engine if JSON extraction fails
- Supports `www.reddit.com`, `old.reddit.com`, and `new.reddit.com`

### Crawl4AI (`crawl4ai`)

- File: `crawl4ai.py`
- Two modes: local browser automation or Docker API
- **Local mode** (default): Requires `pip install content-core[crawl4ai]` and `python -m playwright install --with-deps`
- **Docker mode**: Set `CRAWL4AI_API_URL` (e.g., `http://localhost:11235`) to use a remote Crawl4AI container — no local Playwright needed. Crawl4AI >= 0.9.0 requires a bearer token for external connections: set `CRAWL4AI_API_TOKEN` (or `crawl4ai_api_token` in the config file) and it is sent as `Authorization: Bearer <token>`; leave it unset for older or unauthenticated instances
- No third-party API keys needed; all processing happens locally or on your server
- Handles JavaScript-heavy sites well

## Document Processors

Located in `src/content_core/processors/document/`.

### Engine Selection

The `document_engine` setting controls document processing. When set to `auto` (the default):

1. **Docling** -- tried first if installed
2. **Simple** -- pdfplumber for PDF, fast-ebook for EPUB, native parsers for Office formats

### PDF (Simple Engine)

- File: `document/pdf.py`
- Uses pdfplumber for text and table extraction
- Features:
  - Automatic table detection and conversion to markdown
  - Text cleaning (ligatures, whitespace, hyphenation normalization)
  - Words separated only by a gap, with no space character, as in many LaTeX papers, are kept apart when the gap is wider than 0.15 of the font size. Text with widely spaced letters can come out with spaces inside words, and a number whose thousands are separated only by a gap comes out as `98 452`
- Does not do OCR. A PDF with images and no text on any page, such as a scan, raises `FileOperationError`; use Docling for those. A PDF with neither text nor images returns empty content, and pages that are only images are left out when other pages have text

### PDF (Vision Engine)

- File: `document/pdf_vision.py`
- Activated automatically when `vision_provider` and `vision_model` are configured (overrides simple/auto-Docling routing for PDFs; explicit `document_engine="docling"` still wins)
- Pipeline:
  1. Render pages to PNG with `pdftoppm` (poppler) at 150 DPI
  2. Adaptive page sampling — keeps prompt cost bounded for long PDFs
  3. Analyze pages in parallel with the vision model (semaphore=5)
  4. Combine page descriptions into a single document under `## Page N` headings
- Adaptive sampling table:

  | Total Pages | Step       | Max Pages Analyzed |
  |-------------|------------|--------------------|
  | ≤ 20        | every page | 20                 |
  | 21 – 100    | every 2nd  | 50                 |
  | 101 – 500   | every 5th  | 100                |
  | > 500       | every 10th | 100                |
- Requires the `pdftoppm` binary on PATH

### EPUB

- File: `document/epub.py`
- Uses fast-ebook (Rust-powered) for EPUB2/EPUB3 extraction
- Converts EPUB content to markdown

### DOCX

- File: `document/docx.py`
- Extracts text from Word documents using python-docx
- Headings, lists, and runs that are bold or italic (not both: a bold-italic run keeps only the bold) become markdown; hyperlinks in body paragraphs become `[text](url)`
- Tables become markdown tables (first row as header) in their place in the document

### PPTX

- File: `document/pptx.py`
- Extracts text from PowerPoint slides: one block per slide (`# Slide N`, the title as `## ...`)
- Reads the text inside group shapes, nested groups included
- Slide tables become markdown tables (first row as header)

### XLSX

- File: `document/xlsx.py`
- Extracts data from Excel spreadsheets: one markdown table per worksheet, preceded by `# Sheet: <sheet name>`
- Chart sheets have no cells and are skipped with a warning; a workbook with nothing else raises `FileOperationError`

### Image (Vision Engine)

- File: `document/image.py`
- Activated for `image/*` MIME types (jpeg, png, gif, webp, tiff, bmp) when `vision_provider` and `vision_model` are configured
- Sends the image to the vision model via Esperanto's `create_image_message` and returns a markdown description
- Without vision configured, image extraction is unsupported (the file is skipped/placeholdered)

### OpenDocument (ODT/ODS/ODP)

- File: `document/odf.py`
- Uses odfpy for LibreOffice/OpenOffice formats
- ODT: paragraphs, headings (by outline level), lists and tables as markdown
- ODS: one markdown table per sheet, preceded by `# Sheet: <sheet name>` (as for XLSX)
- ODP: one block per slide (`# Slide N` followed by its text frames, as for PPTX)

### Docling (Optional)

- File: `document/docling.py`
- Requires `pip install content-core[docling]`; selecting `document_engine="docling"` without it
  raises `ConfigurationError` (use `auto` or `simple` to proceed without Docling)
- Supports PDF, DOCX, PPTX, XLSX, Markdown, AsciiDoc, HTML, CSV, and images
- Configurable output format: markdown (default), HTML, or JSON
- Provides richer structural parsing than the simple engine
- With `docling_ocr` on (the default), a document without text raises `ConfigurationError` when Docling finds no OCR engine; install one with `pip install "docling[rapidocr]"`. This includes a blank PDF; turn `docling_ocr` off to accept documents without text. When OCR runs and finds nothing, markdown content is empty, and HTML and JSON keep the wrapper of an empty document
- Converts one document at a time per process, in a thread of its own: concurrent Docling extractions wait for each other, and other extractions keep running

## Media Processors

Located in `src/content_core/processors/media/`.

### Audio

- File: `media/audio.py`
- Transcribes audio files using speech-to-text (default: OpenAI `gpt-transcribe`)
- Supported formats: MP3, WAV, M4A, FLAC, OGG
- Uses ffmpeg/ffprobe for duration detection and segment splitting (stream copy, no re-encoding)
- Features:
  - Files longer than 10 minutes are automatically split into segments
  - Segments are transcribed in parallel with configurable concurrency (1-10, default 3)
  - Results are assembled in correct order regardless of completion time
  - Custom STT provider and model can be specified per call

### Video

- File: `media/video.py`
- Extracts audio from video files, then transcribes using the audio processor
- Supported formats: MP4, AVI, MOV, MKV
- Uses ffmpeg/ffprobe for audio stream selection and extraction

### Video (Vision Engine)

- File: `media/video_vision.py`
- Activated automatically when `vision_provider` and `vision_model` are configured
- Pipeline:
  1. Probe duration with `ffprobe`
  2. Extract frames with `ffmpeg` using adaptive fps (see table below)
  3. Analyze frames in parallel with the vision model (semaphore=5)
  4. Best audio stream is extracted and transcribed via the standard audio processor — this step is non-fatal: if it fails, only the visual section is returned
  5. Output combines `## Visual Content` (frame-by-frame with `[HH:MM:SS]` timestamps) with `## Audio Transcript` when available
- Adaptive frame sampling table:

  | Duration       | Sample Rate | Max Frames |
  |----------------|-------------|------------|
  | ≤ 60s          | 1.0 fps     | 60         |
  | 61s – 5 min    | 0.5 fps     | 150        |
  | 5 min – 15 min | 0.2 fps     | 180        |
  | > 15 min       | 0.1 fps     | 180        |

## YouTube Processor

- File: `processors/url/youtube.py`
- Extracts transcripts from YouTube videos, including `music.youtube.com` links
- Uses youtube-transcript-api (primary) with pytubefix as fallback
- Supports configurable language preferences via `CCORE_YOUTUBE_LANGUAGES`. A language also matches its regional captions (`pt` matches `pt-BR` or `pt-PT`) when the video has no captions under that exact code or that of an earlier language in the list
- Automatic retry with backoff for rate limiting

## Text Processor

- File: `processors/text.py`
- Handles direct text input
- Detects HTML and converts it to markdown using markdownify. Text is treated as HTML only if it starts with a doctype or `<html>`, or contains at least two closed structural elements (for example `<p>...</p>`). Prose that merely quotes tags such as `<div>` or `<script>` is not converted
- If a conversion would drop most of the visible text, a warning is logged and the original text is returned. An unclosed `<script>`, `<style>`, comment or tag is decisive on its own: the original text is kept even when the cut is past the midpoint. A self-closing raw-text tag such as `<script src="app.js"/>` (XHTML; the slash must be outside attribute values, so `<script src=app.js/>` stays open) is not an unclosed element. Visible text means letters and digits outside tags, where quoted attribute values (including a `>` inside quotes) are part of the tag and not text; comments, closed `<script>`/`<style>` elements and `<head>` are excluded from the expected retained-text count; link destinations and image alt text are not counted, while code blocks and inline code are
- Detection and the loss check scan the text once and stay linear in its size, so those scans stay fast on hostile input with thousands of unclosed openers (conversion runs off the event loop, D-004)
- Plain text passes through unchanged

## File Type Detection

- Located in `src/content_core/content/identification/file_detector.py`
- Pure Python implementation, no system dependencies
- Detection methods:
  - Binary signature matching for PDF, images, audio, video, and archives
  - ZIP structure inspection for Office formats (DOCX, XLSX, PPTX) and EPUB
  - OpenDocument (ODT, ODS, ODP) identified by the ZIP's `mimetype` member
  - A ZIP with `META-INF/container.xml` is EPUB unless its `mimetype` member names another type (HWPX has both)
  - Content analysis for text-based formats (HTML, XML, JSON, YAML, CSV, Markdown)
- Reads only the first 512 bytes for binary signatures and 1024 bytes for text content analysis
- Works regardless of file extension
