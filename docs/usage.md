# Using the Content Core Library

This guide covers the Python API, configuration, and usage patterns for Content Core v2.0.

## Basic Usage

### Extraction

The primary function is `extract_content`, which accepts keyword arguments and returns an `ExtractionOutput`:

```python
import content_core

# Extract from a URL
result = await content_core.extract_content(url="https://example.com")
print(result.content)

# Extract from a file
result = await content_core.extract_content(file_path="document.pdf")
print(result.content)

# Extract from raw text
result = await content_core.extract_content(content="Some text content.")
print(result.content)
```

### Summarization

```python
import content_core

summary = await content_core.summarize("Long article text here...", context="bullet points")
print(summary)

# Other context examples
summary = await content_core.summarize(text, context="explain to a child")
summary = await content_core.summarize(text, context="executive summary")
summary = await content_core.summarize(text, context="action items")
```

Empty or whitespace-only text raises `InvalidInputError` without calling the model. If the model returns no text, or only its reasoning, `summarize` raises `ExternalServiceError`.

## Extraction by Source Type

### URLs

```python
# Auto-detect best engine
result = await content_core.extract_content(url="https://example.com")

# Force a specific engine
from content_core import ContentCoreConfig
config = ContentCoreConfig(url_engine="firecrawl")
result = await content_core.extract_content(url="https://example.com", config=config)
```

### Documents

```python
# PDF
result = await content_core.extract_content(file_path="report.pdf")

# Word document
result = await content_core.extract_content(file_path="document.docx")

# PowerPoint
result = await content_core.extract_content(file_path="slides.pptx")

# Excel
result = await content_core.extract_content(file_path="data.xlsx")

# OpenDocument (LibreOffice): .odt, .ods, .odp
result = await content_core.extract_content(file_path="report.odt")

# Use Docling engine for richer parsing
from content_core import ContentCoreConfig
config = ContentCoreConfig(document_engine="docling", docling_output_format="html")
result = await content_core.extract_content(file_path="report.pdf", config=config)
```

A path that does not exist raises `FileNotFoundError`. An Office or OpenDocument file
that cannot be read, or a document Docling fails to convert or export, raises
`FileOperationError`. So does a scanned PDF (images and no text) read without Docling,
because the `simple` engine does not do OCR. If Docling needs a package that is not
installed, as `odfdo` for OpenDocument files, it raises `ConfigurationError`. It raises
the same error for a document without text, such as a scan, when `docling_ocr` is on and
Docling finds no OCR engine. A text document without text returns empty content; an
empty spreadsheet still returns its sheet headings:

```python
import content_core
from content_core import FileOperationError

try:
    result = await content_core.extract_content(file_path="document.docx")
except FileNotFoundError:
    print("No such file")
except FileOperationError as e:
    print(f"The file cannot be read: {e}")
```

### Audio and Video

```python
# Audio transcription
result = await content_core.extract_content(file_path="interview.mp3")

# Video (audio is extracted and transcribed automatically)
result = await content_core.extract_content(file_path="lecture.mp4")

# With custom speech-to-text model
from content_core import ContentCoreConfig
config = ContentCoreConfig(audio_provider="groq", audio_model="whisper-large-v3")
result = await content_core.extract_content(file_path="interview.mp3", config=config)
```

### YouTube

```python
result = await content_core.extract_content(url="https://www.youtube.com/watch?v=dQw4w9WgXcQ")
print(result.content)  # Video transcript
```

If the transcript cannot be read with `youtube-transcript-api`, the `pytubefix` fallback
verifies HTTPS certificates with the root certificates of your Python. When Python has
none, that fallback fails with `CERTIFICATE_VERIFY_FAILED`; point `SSL_CERT_FILE` to a
bundle, such as the one `python -m certifi` prints. The error message lists the failures of
both, so `CERTIFICATE_VERIFY_FAILED` can come after an `IpBlocked`.

#### YouTube on blocked networks

On IP-flagged networks (cloud hosts, some ISPs, VPNs) YouTube refuses transcript
requests even for public videos with captions — the extraction fails with
`IpBlocked`/`RequestBlocked` from `youtube-transcript-api`. Two settings help;
both are off by default, and with neither set the behavior is unchanged.

**Browser cookies** (`youtube_cookies_file` / `CCORE_YOUTUBE_COOKIES_FILE`) —
path to a Netscape-format `cookies.txt` exported from a browser that is logged
in to YouTube (use a "Get cookies.txt"-style browser extension, or let yt-dlp
dump its cookie jar: `yt-dlp --cookies-from-browser chrome --cookies cookies.txt
--skip-download <any YouTube URL>`). This unblocks the transcript path on the
same IP.

- Cookies are credentials: keep the file private. Content Core logs only the
  file path (at debug level), never cookie values.
- Session cookies expire. When extraction starts failing again, re-export the
  file.
- A missing, unreadable or malformed file raises `ConfigurationError` — Content
  Core does not silently fall back to anonymous requests.
- Cookies apply to the `youtube-transcript-api` path only; the `pytubefix`
  fallback has no cookies-file support.

**Proxy** (`youtube_proxy` / `CCORE_YOUTUBE_PROXY`) — a proxy URL such as
`http://user:pass@host:port`, used by every YouTube request: the
`youtube-transcript-api` transcript, the `pytubefix` fallback and the video
title lookup. The standard `HTTP_PROXY`/`HTTPS_PROXY` variables keep working
too; this setting scopes the proxy to YouTube.

Use a **residential** proxy — preferably a rotating one (e.g. Webshare
"Residential"), so a blocked IP is swapped on the next retry. In testing
against a blocked network, **datacenter proxies failed** (`IpBlocked`,
`RequestBlocked` or a Google CAPTCHA), while rotating and sticky residential
proxies returned the full transcript. See the test matrix in
[issue #46](https://github.com/lfnovo/content-core/issues/46).

```python
config = ContentCoreConfig(
    youtube_cookies_file="~/secrets/youtube-cookies.txt",
    youtube_proxy="http://user:pass@p.webshare.io:80",
)
result = await content_core.extract_content(url="https://youtu.be/dQw4w9WgXcQ", config=config)
```

```bash
CCORE_YOUTUBE_COOKIES_FILE=/path/to/cookies.txt
CCORE_YOUTUBE_PROXY=http://user:pass@host:port
```

### Local HTML Files

```python
# .html/.htm files are converted to markdown by the text processor (no docling needed).
# The title comes from the <title> tag, falling back to the file name.
result = await content_core.extract_content(file_path="page.html")
```

### Text with HTML Auto-Detection

```python
# Plain text passes through unchanged
result = await content_core.extract_content(content="Plain text here.")

# HTML content is automatically detected and converted to markdown
result = await content_core.extract_content(
    content="<h1>Title</h1><p>Paragraph with <a href='url'>link</a></p>"
)
```

Text counts as HTML when it starts with a doctype or `<html>`, or contains at least two closed elements such as `<p>...</p>`. Plain text that only quotes tags (`use <div> and <span>`) is returned as-is, and so is any text whose conversion would lose most of its content (a warning is logged). Link URLs, image alt text and tag attributes do not count towards that content, so they cannot hide lost text.

## Configuration

Content Core uses `ContentCoreConfig` backed by pydantic-settings. Configuration is resolved in priority order:

1. **Constructor args** (Python API) or **command flags** (CLI) — highest priority
2. **Environment variables** (`CCORE_*` prefix)
3. **Config file** (`~/.content-core/config.toml`)
4. **Defaults** — lowest priority

### Config File

Set persistent defaults via CLI or edit the file directly:

```bash
content-core config set llm_provider anthropic
content-core config set llm_model claude-sonnet-4-20250514
content-core config set url_engine firecrawl
```

Or edit `~/.content-core/config.toml`:

```toml
llm_provider = "anthropic"
llm_model = "claude-sonnet-4-20250514"
url_engine = "firecrawl"
youtube_languages = ["en", "pt"]
```

### In Code

```python
from content_core import ContentCoreConfig

config = ContentCoreConfig(
    url_engine="firecrawl",
    document_engine="docling",
    audio_concurrency=5,
    llm_provider="openai",
    llm_model="gpt-5.4-mini",
    stt_provider="openai",
    stt_model="gpt-transcribe",
    stt_timeout=3600,
    youtube_languages=["en", "pt"],
)

result = await content_core.extract_content(url="https://example.com", config=config)
```

### Via Environment Variables

All config fields use the `CCORE_` prefix:

```bash
CCORE_URL_ENGINE=firecrawl
CCORE_DOCUMENT_ENGINE=auto
CCORE_AUDIO_CONCURRENCY=5
CCORE_LLM_PROVIDER=openai
CCORE_LLM_MODEL=gpt-5.4-mini
CCORE_STT_PROVIDER=openai
CCORE_STT_MODEL=gpt-transcribe
CCORE_STT_TIMEOUT=3600
CCORE_YOUTUBE_LANGUAGES=en,pt
CCORE_YOUTUBE_COOKIES_FILE=/path/to/cookies.txt
CCORE_YOUTUBE_PROXY=http://user:pass@host:port
CCORE_FIRECRAWL_PROXY=auto
CCORE_FIRECRAWL_WAIT_FOR=3000
FIRECRAWL_API_URL=http://localhost:3002
CRAWL4AI_API_URL=http://localhost:11235
CRAWL4AI_API_TOKEN=your-crawl4ai-token
```

API keys for external services use their standard variable names:

```bash
OPENAI_API_KEY=sk-...
FIRECRAWL_API_KEY=fc-...
JINA_API_KEY=jina-...
```

## Engine Selection

### URL Engines

The `url_engine` setting controls how web pages are extracted:

| Engine | Description | Requirements |
|--------|-------------|-------------|
| `auto` (default) | Tries engines in order: Firecrawl, Jina, Crawl4AI, BeautifulSoup | Depends on available API keys |
| `simple` | BeautifulSoup-based extraction | None |
| `firecrawl` | Firecrawl API | `FIRECRAWL_API_KEY` |
| `jina` | Jina Reader API | Optional `JINA_API_KEY` |
| `crawl4ai` | Local browser-based extraction | `pip install content-core[crawl4ai]` + Playwright |

For self-hosted Firecrawl, set `FIRECRAWL_API_URL` to your instance URL.

The same setting works for Firecrawl-compatible backends such as [fastCRW](https://github.com/us/crw): point `FIRECRAWL_API_URL` at the instance root and keep `url_engine=firecrawl`. `FIRECRAWL_API_KEY` can be any non-empty value when the backend has authentication disabled.

```bash
FIRECRAWL_API_URL=http://localhost:3000
FIRECRAWL_API_KEY=anykey
```

### Document Engines

The `document_engine` setting controls how files (PDF, DOCX, PPTX, XLSX, ODT, ODS, ODP, HTML) are processed:

| Engine | Description | Requirements |
|--------|-------------|-------------|
| `auto` (default) | Tries Docling first, falls back to simple | Depends on installed extras |
| `simple` | pdfplumber for PDF, fast-ebook for EPUB, python-docx/openpyxl/python-pptx for Office, odfpy for OpenDocument, markdownify for HTML | None (included) |
| `docling` | Docling library for rich document parsing | `pip install content-core[docling]` |

`auto` is a preference: it uses Docling when installed and silently falls back to `simple` otherwise. `docling` is a requirement: if the extra is not installed, extraction raises `ConfigurationError` instead of silently producing simple-engine output. Install it with `pip install content-core[docling]`, or set `CCORE_DOCUMENT_ENGINE=simple` (or `auto`) to proceed without it.

## AI Providers

Content Core uses [Esperanto](https://github.com/lfnovo/esperanto) as a unified abstraction layer for LLM and Speech-to-Text providers. This means you can use any provider supported by Esperanto without changing your code — just update the config.

### Supported Providers

| Provider | LLM | STT | API Key |
|----------|-----|-----|---------|
| `openai` (default) | GPT-4o, GPT-4o-mini, etc. | `gpt-transcribe` (default), etc. | `OPENAI_API_KEY` |
| `anthropic` | Claude Sonnet, Claude Opus, etc. | — | `ANTHROPIC_API_KEY` |
| `google` | Gemini models | — | `GOOGLE_API_KEY` |
| `groq` | LLaMA, Mixtral, etc. | Whisper | `GROQ_API_KEY` |
| `deepseek` | DeepSeek models | — | `DEEPSEEK_API_KEY` |
| `ollama` | Local models | — | — (local) |
| `openrouter` | Multiple providers | — | `OPENROUTER_API_KEY` |

For a complete and up-to-date list of providers and models, see the [Esperanto documentation](https://github.com/lfnovo/esperanto).

### LLM Configuration (Summarization)

```bash
# Via config file (persistent)
content-core config set llm_provider anthropic
content-core config set llm_model claude-sonnet-4-20250514

# Via environment variables (per-session)
export CCORE_LLM_PROVIDER=anthropic
export CCORE_LLM_MODEL=claude-sonnet-4-20250514
```

```python
# Via Python API (per-call)
config = ContentCoreConfig(llm_provider="anthropic", llm_model="claude-sonnet-4-20250514")
summary = await content_core.summarize("text", "bullet points", config=config)
```

Use `summary_model` to set a different model specifically for summarization while keeping `llm_model` as the default for other LLM operations.

### STT Configuration (Audio/Video Transcription)

```bash
# Via config file (persistent)
content-core config set stt_provider openai
content-core config set stt_model gpt-transcribe

# Via environment variables (per-session)
export CCORE_STT_PROVIDER=openai
export CCORE_STT_MODEL=gpt-transcribe
```

```python
# Via Python API (per-call)
config = ContentCoreConfig(stt_provider="openai", stt_model="gpt-transcribe")
result = await content_core.extract_content(file_path="audio.mp3", config=config)
```

Use `audio_provider` and `audio_model` together to override the STT provider for a specific call without changing the default.

## Audio Processing

Long audio files are automatically split into segments and transcribed in parallel.

### Concurrency

Control the number of simultaneous transcriptions (1-10, default 3):

```bash
CCORE_AUDIO_CONCURRENCY=5
```

Or in code:

```python
config = ContentCoreConfig(audio_concurrency=5)
```

Higher values speed up processing of long files but may hit API rate limits.

### Segment Length

Long audio is split into 10-minute segments, a length that fits the upload
size limits of the cloud STT APIs (OpenAI rejects uploads over 25 MB). A
self-hosted endpoint has no such limit, and every cut costs it the context
that falls across it. Set a longer segment, or `0` to send the file whole:

```bash
CCORE_AUDIO_SEGMENT_MINUTES=0
```

Or in code:

```python
config = ContentCoreConfig(audio_segment_minutes=0)
```

Keep the default when using a cloud provider: with splitting off or a long
segment, a long file can exceed the provider's upload limit and the
transcription fails.

### Custom STT Models

Override the speech-to-text provider and model per call:

```python
config = ContentCoreConfig(audio_provider="groq", audio_model="whisper-large-v3")
result = await content_core.extract_content(file_path="audio.mp3", config=config)
```

Both `audio_provider` and `audio_model` should be specified together for a complete override. If only `audio_model` is provided, it is used with the default provider.

## Docling Integration

Docling provides advanced document parsing for PDF, DOCX, PPTX, XLSX, Markdown, AsciiDoc, HTML, CSV, and images.

### Installation

```bash
pip install content-core[docling]
```

If Docling is not installed, `document_engine="docling"` raises `ConfigurationError`
rather than falling back — an explicitly named engine is honored or it fails loudly:

```python
from content_core import ConfigurationError

try:
    result = await content_core.extract_content(file_path="report.pdf", config=config)
except ConfigurationError as e:
    print(e)
    # Docling not installed. Install with: pip install content-core[docling]
    # or use CCORE_DOCUMENT_ENGINE=simple to skip docling.
```

Use `document_engine="auto"` (the default) if you want Docling when available and a
silent fallback to the simple engine when it is not.

### Usage

```python
# Set globally via config
config = ContentCoreConfig(document_engine="docling")

# Or per-call
config = ContentCoreConfig(document_engine="docling", docling_output_format="html")
result = await content_core.extract_content(file_path="report.pdf", config=config)
```

### Enrichment Features

Docling supports optional enrichment features that require additional models. These are disabled by default to avoid extra download and processing time.

| Flag | What it does | Default | Impact |
|------|-------------|---------|--------|
| `docling_ocr` | OCR for scanned PDFs | `true` | Medium — runs per page |
| `docling_formulas` | Extract equations as LaTeX | `false` | High — downloads ~500MB model, CPU/CUDA only |
| `docling_vision` | Image descriptions + chart data extraction | `false` | High — downloads ~2GB model |

#### Via config file (persistent)

```bash
content-core config set docling_formulas true
content-core config set docling_vision true
```

#### Via CLI (per-call)

```bash
content-core extract --engine docling --formulas paper.pdf
content-core extract --engine docling --pictures --no-ocr paper.pdf
```

#### Via Python API

```python
from content_core import ContentCoreConfig

config = ContentCoreConfig(
    document_engine="docling",
    docling_formulas=True,
    docling_vision=True,
)
result = await content_core.extract_content(file_path="paper.pdf", config=config)
```

#### Via MCP

The `extract_content` MCP tool accepts `formulas`, `pictures`, and `no_ocr` parameters:

```
extract_content(file_path="paper.pdf", engine="docling", formulas=true, pictures=true)
```

> **Note:** Enrichment flags are only applied when `document_engine="docling"`. A warning is logged if flags are set without the Docling engine.

### Image descriptions via an OpenAI-compatible endpoint

By default, `docling_vision` describes images with Docling's small inline model, which often produces vague descriptions. You can send image descriptions to any OpenAI-compatible `/v1/chat/completions` endpoint instead (vLLM, Ollama, LM Studio, MLX servers, a hosted API...). Setting `docling_vision_url` is the switch: without it, nothing leaves the machine and the other settings below are ignored. `docling_vision` must still be on.

| Setting | Env var | What it does | Default |
|---------|---------|-------------|---------|
| `docling_vision_url` | `CCORE_DOCLING_VISION_URL` | Chat completions endpoint | — (inline model) |
| `docling_vision_model` | `CCORE_DOCLING_VISION_MODEL` | Model name sent in the request | — (server default) |
| `docling_vision_api_key` | `CCORE_DOCLING_VISION_API_KEY` | Bearer token; no `Authorization` header when unset | — |
| `docling_vision_prompt` | `CCORE_DOCLING_VISION_PROMPT` | Prompt sent with each image, e.g. to describe in another language | Docling's prompt |
| `docling_vision_max_tokens` | `CCORE_DOCLING_VISION_MAX_TOKENS` | Token limit per image | `400` |
| `docling_vision_timeout` | `CCORE_DOCLING_VISION_TIMEOUT` | Request timeout in seconds | `20` |
| `docling_vision_token_param` | `CCORE_DOCLING_VISION_TOKEN_PARAM` | Name of the token limit field: `max_completion_tokens`, or `max_tokens` for servers that don't accept the newer field | `max_completion_tokens` |

```bash
export CCORE_DOCLING_VISION_URL=http://localhost:11434/v1/chat/completions
export CCORE_DOCLING_VISION_MODEL=qwen2.5vl:7b
content-core extract --engine docling --pictures report.pdf
```

```python
config = ContentCoreConfig(
    document_engine="docling",
    docling_vision=True,
    docling_vision_url="http://localhost:11434/v1/chat/completions",
    docling_vision_model="qwen2.5vl:7b",
)
```

Only image descriptions go to the endpoint. Chart data extraction keeps using Docling's own model, because it depends on special output tokens that a general-purpose vision model does not produce.

## Vision Processing

Vision processing uses a multimodal LLM (via [Esperanto](https://github.com/lfnovo/esperanto)) to analyze PDFs, images, and video frames. It is opt-in: extraction behavior is unchanged unless both `vision_provider` and `vision_model` are configured.

### What it enables

| MIME / file type | Without vision config       | With vision config                                           |
|------------------|------------------------------|--------------------------------------------------------------|
| PDF              | pdfplumber text extraction   | Per-page rendered images analyzed by the vision model        |
| `image/*`        | Unsupported (placeholder)    | Image description from the vision model                      |
| `video/*`        | Audio-only transcription     | Frame-by-frame visual analysis + audio transcript (combined) |

For `document_engine="auto"`, vision takes precedence over auto-Docling on PDF / image / video MIME types. Explicit `document_engine="docling"` still routes to Docling.

### Configuration

```python
from content_core import ContentCoreConfig

config = ContentCoreConfig(
    vision_provider="openai",
    vision_model="gpt-4o-mini",
    # vision_config is optional — passed straight to AIFactory.create_language(...)
    vision_config={"temperature": 0.0},
)
```

Or via environment variables:

```bash
CCORE_VISION_PROVIDER=openai
CCORE_VISION_MODEL=gpt-4o-mini
```

Or via the config file:

```bash
content-core config set vision_provider openai
content-core config set vision_model gpt-4o-mini
```

### Usage examples

```python
import content_core
from content_core import ContentCoreConfig

config = ContentCoreConfig(vision_provider="openai", vision_model="gpt-4o-mini")

# Image — described by the vision model
result = await content_core.extract_content(file_path="diagram.png", config=config)

# PDF — pages rendered with pdftoppm and analyzed in parallel
result = await content_core.extract_content(file_path="paper.pdf", config=config)

# Video — frames analyzed visually + audio transcribed (combined output)
result = await content_core.extract_content(file_path="lecture.mp4", config=config)
```

### Adaptive sampling

To keep cost bounded on large inputs, the PDF and video pipelines sub-sample before sending content to the vision model:

- **PDFs** — every page up to 20, every 2nd up to 100, every 5th up to 500, every 10th beyond.
- **Videos** — 1.0 fps for ≤60s, 0.5 fps for ≤5 min, 0.2 fps for ≤15 min, 0.1 fps beyond. Capped at 180 frames.

Both pipelines analyze pages/frames concurrently with a semaphore of 5.

### System dependencies

- **PDFs**: `pdftoppm` (from poppler) on PATH.
- **Videos**: `ffmpeg` and `ffprobe` on PATH (already required for the standard audio/video pipeline).

### Failure modes

All vision processors degrade gracefully — if rendering, frame extraction, or the model call fails, the processor returns an `ExtractionOutput` with a placeholder message rather than raising. For videos, audio transcription failure is non-fatal: the visual analysis is still returned.

## Proxy Configuration

Content Core uses standard HTTP proxy environment variables:

```bash
HTTP_PROXY=http://proxy.example.com:8080
HTTPS_PROXY=http://proxy.example.com:8080
NO_PROXY=localhost,127.0.0.1,internal.example.com

# With authentication
HTTP_PROXY=http://user:password@proxy.example.com:8080
```

All network requests (aiohttp, YouTube fetching, Crawl4AI, Esperanto models) automatically use these variables. No additional Content Core configuration is needed.

Note: Firecrawl does not support client-side proxy configuration. Configure proxy on the Firecrawl server side instead.

## Summarization Prompt

The summarization prompt is built in and cannot be replaced. Use `context` to steer the result, for example `context="bullet points, in Portuguese"`.

## Retry Behavior

Content Core retries transient failures (timeouts, connection errors, rate limits, temporary server errors) with exponential backoff and jitter. Permanent failures, such as a 404, an unsupported file or a configuration error, are not retried. The limits are fixed:

| Operation | Attempts | Longest wait between attempts |
|---|---|---|
| YouTube | 5 | 60s |
| Firecrawl, Jina and Crawl4AI (local or Docker) | 3 | 30s |
| Direct page requests (`simple` engine, type detection, Reddit) | 3 | 10s |
| Remote file download | 3 | 15s |
| Audio transcription, per segment | 3 | 30s |
| Summarization | 3 | 30s |

## File Type Detection

Content Core uses a pure Python file type detector based on binary signatures and content analysis. No system dependencies (like libmagic) are required. Detection works regardless of file extension and supports 25+ formats across documents, images, media, text, and archives.
