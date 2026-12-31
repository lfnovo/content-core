# Changelog

All notable changes to Content Core will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed
- A damaged `styles.xml`, `meta.xml`, `settings.xml`, or embedded object in an ODT, ODS or ODP file no longer prints XML to stdout with the `simple` engine (#197). Content Core now parses only `content.xml` instead of letting `odfpy` load unused parts that print parse errors to stdout; the document's content is still extracted, and a damaged `content.xml` still raises `FileOperationError`.

## [2.4.0] - 2026-12-29

### Changed
- Content Core now requires Python 3.11 or later (#162). Python 3.10 reached end of life in October 2026 and cannot install the Pillow release with the latest security fixes. On 3.10, pip and uv keep installing 2.3.0, the last version that supports it. CI now also tests Python 3.13 and 3.14.
- The minimum Esperanto version is 2.30.0, the first that declares support for Python 3.14 (#219). With 2.29.0, `pip` could not install Content Core on 3.14.
- Raised the `aiohttp` floor to `>=3.14.4`, which fixes 17 advisories that affect 3.14.3.
- The default speech-to-text model is now `gpt-transcribe`, because OpenAI [shuts down `whisper-1`](https://developers.openai.com/api/docs/deprecations) on 2027-02-26 (#189). If you never set `stt_model`, audio and video transcripts will read differently; if you also use another `stt_provider` or your own OpenAI-compatible server, set `stt_model` to a model it serves.
- Removed `pandas`, `jinja2` and `langdetect` from the dependencies; Content Core never imported them (#134). `pandas` no longer comes with a plain install. `jinja2` still arrives through `ai-prompter`, and `pandas` through the `docling` extra. Code that imported them through content-core's install must now declare them itself.
- Raised the `pillow` floor to `>=13.0.0`, the first release with fixes for the advisories published in October and November 2026. Content Core does not import Pillow; the floor protects `pdfplumber` and `python-pptx`, which do (#134).
- MCP tools report failures with `isError: true` instead of a successful result (#142). This covers failed extractions and summaries, invalid arguments or settings, and a summary that comes back empty. Clients that looked for the `Error: ` prefix, which is gone, should read `isError`.
- The default summary model is now `gpt-5.4-mini`, because OpenAI [shuts down `gpt-4o-mini`](https://developers.openai.com/api/docs/deprecations) on 2027-01-14 (#149). If you never set `llm_model` or `summary_model`, summaries will read differently and cost more per token; set one of them to choose another model.

### Fixed
- Plain text that quotes HTML tags is no longer converted as HTML (#105): text is treated as HTML only when it starts with a doctype or `<html>`, or contains at least two closed structural elements. If a conversion would drop most of the visible text, or the input has an unclosed `<script>`, `<style>`, comment or tag, the original text is kept and a warning is logged.
- A corrupt DOCX, XLSX, PPTX, ODT, ODS or ODP raises `FileOperationError` (#167). With the simple engine, the first three returned empty content, which looked like an empty document, and the OpenDocument ones raised an untyped error. An ODS sheet or ODP slide that cannot be read is still skipped with a warning, unless none can be read. A missing DOCX or PPTX raises `FileNotFoundError` instead of an error of the parsing library. A failed Docling conversion raises `FileOperationError` too, and `ConfigurationError` when a package Docling needs for the format is not installed, such as `odfdo` for OpenDocument.
- A scanned PDF raises `FileOperationError` with the `simple` engine, and with `auto` when Docling is not installed (#178). It returned empty content, the same as a blank PDF. The message says that the file needs OCR and how to install Docling; a PDF with neither text nor images still returns empty content.
- An ODT, ODS or ODP whose `content.xml` is damaged raises `FileOperationError` with the simple engine (#186). It returned empty content, or only the text before the damage, and `odfpy` printed the XML to stdout. This includes a `content.xml` that uses a namespace prefix without declaring it; `odfpy` could supply some of those, such as `table`, so a few such files that were read before now raise.
- Docling JSON output (`docling_output_format="json"`) works. It called a method `DoclingDocument` does not have, so it always failed (#167).
- Converting HTML to Markdown no longer blocks the event loop (#148). It runs in a thread, so other extractions keep going while a large page converts.
- Docling no longer blocks the event loop (#170). Loading its models, converting and exporting run in a thread, so other extractions keep going while a document converts. Docling still converts one document at a time.
- DOCX extraction keeps tables, as markdown tables in their place in the document, and the text of hyperlinks, written as `[text](url)`. Tables were left out entirely, and a linked phrase disappeared from its paragraph.
- PPTX extraction keeps the text of grouped shapes, nested groups included, and of slide tables, written as markdown tables. Only shapes with text of their own were read, so both were lost.
- Docling OCR works with RapidOCR 3.10 again. RapidOCR 3.10.0 removed the `PP_OCRV6_LANGS` constant that Docling 2.118.0 to 2.136.0 imports, so those versions logged "No OCR engine found" and scanned pages came back without text. The `docling` extra now requires `docling>=2.137.0`, the first version with the fix. The `pillow>=13.0.0` floor already rules out the affected versions.
- OCR works again in new installs of the `docling` extra. PyTorch 2.16 cannot load [RapidOCR's models](https://github.com/RapidAI/RapidOCR/issues/808), so a scanned PDF failed on systems where Docling uses RapidOCR with PyTorch. The extra now requires `torch<2.16`.
- The Jina engine no longer returns a target's error page as content (#125). `r.jina.ai` answers `200 OK` even when the target site fails and reports the target's status as `Warning: Target URL returned error <code>`; that now raises `NotFoundError` for 404/410 and `ExternalServiceError` otherwise, so `auto` moves on to the next engine and a named `jina` fails cleanly. Jina's metadata lines (`URL Source:`, `Warning:`, `Markdown Content:`...) are also no longer included in the extracted content. Thanks to @mvanhorn for the earlier fix in #127.
- Wikipedia pages and Wikimedia files no longer fail with HTTP 403 (#179). The `simple` engine, type detection, file downloads and Reddit now send a User-Agent that names Content Core, its version and the project URL; Reddit used to send a fixed `content-core/2.0`.
- HWPX files (Hancom Office) are no longer identified as EPUB and extracted as an empty placeholder (#128); they now raise `UnsupportedTypeException`. A ZIP with `META-INF/container.xml` counts as EPUB only when its `mimetype` member says so or is missing or empty.
- `ContentCoreConfig` validates values on assignment, not only on construction (#147). `cfg.url_engine = "typo"` was accepted and surfaced at extraction time or not at all; it now raises the same `ValidationError` as the constructor, listing the valid values. This applies to every field, so out-of-range numbers and values that cannot be converted to the field's type are rejected too.
- The MCP tool `summarize_content` no longer reports unrelated errors as a missing API key (#171). Any message containing "auth", such as "Unknown author field", got the API key hint and lost the original error. The hint now appears only for API key and authentication errors, including the Anthropic and Mistral ones it missed, and always includes the original error.
- `summarize()` raises `InvalidInputError` for empty or whitespace-only content, without calling the model, and `ExternalServiceError` when the model returns no text or only its reasoning (#183). With no content the model could answer with invented text, returned as a successful summary. The CLI, the MCP tool and the LangChain tool now fail in the same cases, and `content-core summarize` no longer summarizes the URL or path itself when the source has no content.
- YouTube: a language in `youtube_languages` also matches its regional captions (#177). With `["pt"]`, a video with captions in `ar`, `pt-BR` and `pt-PT` returned `ar`, the first of the list. An exact match still wins over a regional one of the same language or of a later one. A manual regional caption of an earlier language now wins over an exact match of a later one: with the default `en, es, pt`, `en-GB` is returned before `es`.
- `music.youtube.com` links return the video's transcript, like any other YouTube link, instead of a notice that YouTube Music is not optimized for the browser (#180). A link without a video, such as a playlist, raises `InvalidInputError`, as it already does on `www.youtube.com`.
- `content-core extract` prints `Error: <message>` on stderr and exits 1 when it fails, instead of a Python traceback (#204). `content-core summarize` does the same when it cannot extract the URL or file it was given. Run with `--debug` to see the traceback.
- A scanned PDF or an image raises `ConfigurationError` when Docling has no OCR engine to read it with, instead of returning empty content (#173). This applies to `document_engine="docling"` and to `auto` with Docling installed, in every output format. The message says how to install an engine. A blank PDF raises too; turn `docling_ocr` off to accept documents without text. A document with a text layer, and any document with `docling_ocr` off, work as before.
- Chart sheets, unclassified shapes and pictures in a title placeholder no longer fail the whole Office file (#169). XLSX: a chart sheet is skipped with a warning and the worksheets are read; a workbook with only chart sheets still raises `FileOperationError`. PPTX: a deck is read when a picture fills a title placeholder or python-pptx cannot classify a shape, and that shape's text is kept.
- PDFs whose words are separated by narrow gaps instead of space characters, such as many LaTeX papers, keep the spaces between words with the `simple` engine, in the text and in tables (#193). They came out glued together, like `Strongtensilestresscanbe`. Text with widely spaced letters, such as some justified Chinese, can now get more spaces between characters, and a number whose thousands are separated only by a gap now reads `98 452` instead of `98452`.

### Security
- Importing Content Core no longer turns off HTTPS certificate verification for `urllib` in the whole process (#202). Any request your application made with `urllib` and the default context accepted invalid certificates, and so did `pytubefix`, the fallback for YouTube transcripts. On a Python without root certificates, these requests now fail with `CERTIFICATE_VERIFY_FAILED`; set `SSL_CERT_FILE` to a bundle, such as the one `python -m certifi` prints. When both ways to read a YouTube transcript fail, the error message now has both failures, and a certificate failure is no longer retried.

## [2.3.0] - 2026-11-07

### Added
- Docling image descriptions can use any OpenAI-compatible chat completions endpoint (vLLM, Ollama, LM Studio, MLX servers...) instead of Docling's small inline model (#111, building on #104 by PhantombrainM). Set `docling_vision_url` (`CCORE_DOCLING_VISION_URL`), with optional `docling_vision_model`, `docling_vision_api_key`, `docling_vision_prompt`, `docling_vision_max_tokens` (default 400), `docling_vision_timeout` (default 20s) and `docling_vision_token_param` (`max_completion_tokens` or `max_tokens`). Applies only when `docling_vision` is on; without the URL, behavior is unchanged and nothing leaves the machine. Chart data extraction still uses Docling's own model. All settings work from the constructor, env vars and `content-core config set`.

## [2.2.1] - 2026-11-03

### Security
- URL fetches made directly by content-core (the `simple` engine, the MIME-type probe, remote file downloads and Reddit posts) refuse link-local and cloud-metadata addresses, including on every redirect hop and for hostnames that resolve to them. Private and loopback addresses are still allowed. A refused URL raises `InvalidInputError` (`BlockedAddressError`).

## [2.2.0] - 2026-10-03

### Added
- OpenDocument extraction for `.odt`, `.ods` and `.odp` through the office route, using `odfpy` (new core dependency). Text documents become markdown paragraphs, headings, lists and tables; spreadsheets become one markdown table per sheet; presentations become one block per slide. Detection reads the ZIP's `mimetype` member, so a wrong or missing extension still works (#43).
- YouTube cookie and proxy support for the transcript path (#46). `youtube_cookies_file` (`CCORE_YOUTUBE_COOKIES_FILE`) loads a Netscape `cookies.txt` into the `youtube-transcript-api` session, unblocking IP-flagged networks; a missing or unreadable file raises `ConfigurationError`. `youtube_proxy` (`CCORE_YOUTUBE_PROXY`) routes both `youtube-transcript-api` and the `pytubefix` fallback through a proxy URL — use a residential proxy, as datacenter proxies are blocked. With neither set, behavior is unchanged. Cookie values are never logged.
- `audio_segment_minutes` setting (`CCORE_AUDIO_SEGMENT_MINUTES`) controls the length of the segments long audio is split into before transcription. The default stays 10 minutes; `0` sends the file whole, for self-hosted STT endpoints without an upload size limit (#94).

### Changed
- **URL extraction failures now raise instead of returning empty output** (#60). `content=""` now only means the source was genuinely empty. A named `url_engine` that fails raises `NetworkError` (connection/timeout/DNS), `NotFoundError` (HTTP 404/410 from the page, `simple` engine), `ExternalServiceError` (engine API or HTTP errors) or `ConfigurationError` (`crawl4ai` not installed). `auto` still falls through firecrawl → jina → crawl4ai → simple and raises the last error only when every engine failed. A malformed URL raises `InvalidInputError`. The `simple` engine no longer returns `"Failed to extract content: ..."` or `"No content found"` as page content. Remote-file downloads raise the same typed errors, and a download that cannot be saved locally raises `FileOperationError`.
- File extraction failures raise typed errors (#60): corrupted PDF, EPUB or unreadable text files raise `FileOperationError` (chained to the original cause) instead of bare `Exception`/`RuntimeError`; a missing file still raises `FileNotFoundError`. ffmpeg/ffprobe failures in audio and video processing raise `FileOperationError`: video extraction no longer returns empty content when ffprobe or ffmpeg fails. Speech-to-text provider failures (after retries) raise `ExternalServiceError`, and an STT model that cannot be created raises `ConfigurationError`.
- Retry classification now treats `ConfigurationError`, `UnsupportedTypeException`, `InvalidInputError` and `FileOperationError` as permanent and `NetworkError` as transient (#60).
- YouTube extraction raises instead of returning empty content when no transcript can be fetched (#60): `NoTranscriptFound` when neither youtube-transcript-api nor pytubefix finds a transcript, `ExternalServiceError` (chained to the provider error) when YouTube blocks or fails the request on both paths, e.g. `IpBlocked`, and `InvalidInputError` for a YouTube URL without a video ID. Provider errors from `get_best_transcript` and `extract_transcript_pytubefix` now propagate after retries instead of being swallowed (`extract_transcript_pytubefix` still returns `(None, None)` for a video without captions); a failure of the first path still falls back to the second.
- An explicit `audio_provider`/`audio_model` that cannot be created now raises `ConfigurationError` instead of silently transcribing with the default STT model, per "Explicit choice is a requirement" (#99).
- youtube-transcript-api failures are retried by type: blocked requests (`RequestBlocked`/`IpBlocked`) are retried, so a rotating proxy can get a new IP; other transcript errors that name a state of the video (unavailable, transcripts disabled, age-restricted...) are not (#99).

### Fixed
- `youtube_proxy` now also applies to the YouTube video title lookup, which previously used only env-var proxies (#99).
- `requests`, imported directly for the YouTube cookie session, is declared as a dependency instead of arriving transitively (#99).
- A failed Crawl4AI crawl (navigation timeout, blocked page) now raises `ExternalServiceError` instead of failing with a pydantic `ValidationError` on `content=None`, and `auto` falls through to the next engine. Applies to both the local browser and the Docker API mode (#101).

### Security
- Raised minimum versions to releases without known vulnerabilities: `aiohttp>=3.14.3`, `pillow>=12.3.0`, `click>=8.3.3`, `pydantic-settings>=2.14.2`, and in the extras `docling>=2.94.0`, `crawl4ai>=0.9.0` and `langchain-core>=1.3.3`. Upgrading content-core upgrades these packages in an existing environment. The development lock was refreshed; it now also exercises `fastmcp` 4 and `mcp` 2, which fresh installs already resolve to (#102).

## [2.1.0] - 2026-09-06

### Added
- Local HTML file ingestion through the simple engine, including `.html`/`.htm` routing, HTML-to-Markdown conversion, document titles, minimal HTML documents, BOMs and legacy character encodings (#59, #66).
- Public exception exports from `content_core`: `ContentCoreError`, `UnsupportedTypeException`, `InvalidInputError`, `ConfigurationError`, `NotFoundError`, `NoTranscriptFound`, `NetworkError`, `ExternalServiceError` and `FileOperationError` (#50, #52). Typed failures can be caught through the public API. Some existing failures still escape as untyped exceptions until #60; exporting the taxonomy does not complete that migration.

### Changed
- PyPI publication starts when a GitHub Release is published, including publishing a draft. Creating or pushing a tag alone no longer publishes. The packaging gate verifies that the release tag matches the package version (#93).
- Library imports no longer configure process-wide Loguru handlers. Content Core logging is disabled by default for library consumers; use `logger.enable("content_core")` with the host application's handlers, or `content_core.configure_logging()` from an application entry point. CLI and MCP entry points configure their own stderr logging and honor debug settings (#47).
- Published wheel and sdist now come directly from the artifacts validated by the publishing workflow's packaging job, rather than being rebuilt in the upload job (#57).

### Removed
- Unused `asciidoc` dependency (#58).
- Unused internal `Processor` Protocol; processor contracts remain documented in `ARCHITECTURE.md` (#53).
- Unused internal exception classes `DatabaseOperationError`, `AuthenticationError` and `RateLimitError` (#52). None had a raise site; direct imports from `content_core.common.exceptions` must be updated. The replacement taxonomy is public, but provider error wrapping is still incomplete pending #60.

### Fixed
- Explicit `document_engine="docling"` now raises `ConfigurationError` when the optional engine is unavailable, instead of silently using the simple engine. The error names `pip install "content-core[docling]"` and the `CCORE_DOCUMENT_ENGINE=simple` alternative. `auto` still permits fallback, and `check_file_support` returns an unsupported verdict with the reason (#50).
- Invalid engine names are rejected at configuration entry points, including constructor arguments, environment variables, TOML files and `content-core config set`. Misspelled boolean values are also rejected before writing; CLI/MCP validate engine names for the input type (#51).
- MCP `serverInfo.version` reports the installed Content Core version instead of FastMCP's version (#56).

### Documentation
- Documented Firecrawl-compatible backends through `FIRECRAWL_API_URL` (#86).

## [2.0.7] - 2026-09-02

### Added
- `crawl4ai_api_token` setting (env var `CRAWL4AI_API_TOKEN`, mirroring `CRAWL4AI_API_URL`) for the Crawl4AI Docker API (#80)

### Fixed
- Video extraction wrote its intermediate `<name>_audio.mp3` next to the user's source video and deleted it afterwards (#74), silently destroying a pre-existing file of that name, failing on read-only source directories, and colliding across concurrent extractions. The intermediate now lives in a temporary directory, mirroring audio transcription
- Crawl4AI Docker mode was rejected by any Crawl4AI >= 0.9.0 instance (#80): the client posted to `/crawl` with no `Authorization` header, and recent versions require a bearer token for external connections by default. The token is now sent as `Authorization: Bearer <token>` when configured; unset keeps the previous unauthenticated behavior

## [2.0.6] - 2026-07-30

### Fixed
- `.opus` audio still failed on 2.0.5, one step later in the pipeline (#69): OpenAI validates transcription uploads by filename extension and rejects `opus` while accepting `ogg`/`oga`, even though `.opus` is Opus-in-Ogg and the bytes are identical. Confirmed by varying only the filename with the `Content-Type` held constant. Ogg-family audio is now presented to the provider under an accepted extension — via a symlink for unsplit files, so the user's own file is never renamed or copied

## [2.0.5] - 2026-07-30

### Added
- Plugin marketplace support for Claude Code and Codex (#63): the repository now carries `.claude-plugin/` (plugin + marketplace manifests) and `.codex-plugin/` + `.agents/plugins/` manifests, so the agent skill installs natively via `/plugin marketplace add lfnovo/content-core` (Claude Code) or via the Codex marketplace catalog

### Changed
- Agent skill moved from the repository root (`SKILL.md`) to `skills/content-core/SKILL.md` and refreshed (#63): Reddit capability documented, YouTube `live`/`shorts` URL forms, portable frontmatter, `--version`, updated model examples. The old raw-file URL no longer resolves — the README documents the new path and the marketplace install
- Minimum `esperanto` version raised to 2.26.0 (#70), which fixes every non-Whisper OpenAI and Azure transcription model: `verbose_json` was requested for anything that didn't match a narrow `gpt-4o-*-transcribe` name shape, so `gpt-transcribe` and friends failed before transcription started

### Fixed
- `.opus` files (the common export format for WhatsApp voice messages) raised `UnsupportedTypeException` instead of being transcribed (#69) — the extension was missing from the MIME mapping, and the Ogg container had no magic-byte signature at all. Ogg files are now detected by content as well as extension, with Opus/Vorbis/FLAC routed to audio and Theora to video
- Audio longer than 10 minutes failed for any non-MP3 source, including the already-supported `.flac` and `.ogg` (#69): segments were stream-copied but named `.mp3`, so ffmpeg refused to mux them. Segments now keep the source container

## [2.0.4] - 2026-07-12

### Added
- `check_file_support(file_path, config)` public API for cheap pre-flight validation of whether a file can be extracted, without running extraction; returns a `FileSupport` verdict

### Fixed
- YouTube `youtube.com/live/<id>` and `youtube.com/shorts/<id>` URLs were not recognized, causing title and transcript extraction to fail

## [2.0.3] - 2026-04-13

### Added
- `--version` flag to CLI (`content-core --version`)

## [2.0.2] - 2026-04-13

### Fixed
- LLM errors silently swallowed during summarization — errors now propagate with clear messages
- Thinking models (e.g., Ollama Qwen 3.5) return empty content — now uses `cleaned_content` from Esperanto 2.20.1
- Default LLM temperature changed from 0 to 0.5 and max_tokens from 600 to 4096 for compatibility with thinking models
- LLM timeout increased to 120s for local model providers

### Changed
- Bumped esperanto dependency to >=2.20.1 (thinking model support, trailing slash fix)

## [2.0.1] - 2026-04-13

### Fixed
- Summarize command fails via `uvx`/`pip install` — Jinja template was not packaged in the wheel

## [2.0.0] - 2026-04-11

### Added
- Docling enrichment flags: `docling_ocr`, `docling_formulas`, `docling_vision` for controlling OCR, formula extraction, and image/chart processing
- `ContentCoreConfig` based on pydantic-settings with `CCORE_` environment variable prefix for configuration (note: `FIRECRAWL_API_URL` and `CRAWL4AI_API_URL` use their standard names without the `CCORE_` prefix)
- Unified CLI command `content-core` with subcommands: `extract`, `summarize`, `mcp`
- `summarize_content` MCP tool for text summarization directly in Claude Desktop
- New configuration fields: `CCORE_LLM_PROVIDER`, `CCORE_LLM_MODEL`, `CCORE_STT_PROVIDER`, `CCORE_STT_MODEL`, `CCORE_STT_TIMEOUT`, `CCORE_YOUTUBE_LANGUAGES`
- Crawl4AI Docker mode (#23) — set `CRAWL4AI_API_URL` to use a remote Crawl4AI server instead of local Playwright
- Reddit post extraction via public JSON endpoint (#35) — extracts post content and comments, with fallback to normal URL extraction
- Firecrawl `proxy` and `wait_for` options (#34) — defaults to `auto` proxy and 3000ms wait for better out-of-the-box extraction
- CLI `--engine` flag routes automatically to `url_engine` or `document_engine` based on input type
- Persistent config file at `~/.content-core/config.toml` with CLI management (`config list`, `config set`, `config delete`)
- Configuration priority: constructor args > env vars (`CCORE_*`) > config file > defaults
- New EPUB processor using fast-ebook (MIT, Rust-powered) for EPUB extraction

### Changed
- **Breaking**: `extract_content()` now uses keyword-only arguments instead of `ExtractionInput`/dict positional parameter:
  ```python
  # Before
  await extract_content({"url": "https://example.com"})
  await extract_content(ExtractionInput(file_path="doc.pdf"))

  # After
  await extract_content(url="https://example.com")
  await extract_content(file_path="doc.pdf")
  ```
- **Breaking**: Engine overrides are now passed via `ContentCoreConfig` instead of input dict:
  ```python
  # Before
  await extract_content({"url": "...", "url_engine": "firecrawl"})

  # After
  config = ContentCoreConfig(url_engine="firecrawl")
  await extract_content(url="...", config=config)
  ```
- Bumped Docling optional dependency to >=2.86.0
- Replaced PyMuPDF (AGPL3) with pdfplumber (MIT) for PDF extraction
- EPUB extraction now uses fast-ebook (MIT) instead of PyMuPDF — separate `processors/document/epub.py` processor
- Replaced moviepy with direct ffmpeg/ffprobe calls for audio processing — faster (stream copy, no re-encoding), fixes chapter metadata parsing bug (#33)
- Replaced LangGraph orchestration with plain async Python orchestrator in `extraction.py`
- Restructured processors into `url/` (bs4, jina, firecrawl, crawl4ai), `document/` (docx, pptx, xlsx, docling), and `media/` (audio, video)
- MCP server now returns plain text instead of structured JSON
- MCP server invoked via `content-core mcp` instead of `content-core-mcp` (the `content-core-mcp` entry point is kept for backward compatibility)
- Public API simplified to `content_core.extract_content()`, `content_core.summarize()`, `content_core.ContentCoreConfig`
- Configuration uses pydantic-settings instead of YAML files and `CONFIG` dict
- `langchain-core` moved to optional dependency (`pip install content-core[langchain]`)

### Removed
- LangGraph dependency and state graph workflow
- YAML configuration files (`cc_config.yaml`, `models_config.yaml`)
- `CONFIG` dict and `set_*()` configuration functions
- Cleanup/clean functionality (`clean()`, `cleanup_content()`, `cclean` CLI command)
- Old CLI entry points: `ccore`, `cclean`, `csum`
- Raycast extension
- macOS Services integration
- `ExtractionInput` as required parameter (model still available for internal use)
- PyMuPDF dependency (AGPL3 license)
- moviepy dependency (replaced with direct ffmpeg/ffprobe calls)
- `pymupdf_enable_formula_ocr`, `pymupdf_formula_threshold`, `pymupdf_ocr_fallback` config fields and `CCORE_PYMUPDF_*` environment variables
- Built-in OCR support for formula-heavy PDFs (was disabled by default)

### Fixed
- Audio processing crashes on MP3 files with chapter metadata (#33) — replaced moviepy with direct ffmpeg calls
- Firecrawl API URL now uses `FIRECRAWL_API_URL` env var (#13) — consistent with `FIRECRAWL_API_KEY` naming convention
- MCP `engine` parameter now correctly routes to `document_engine` for file inputs
- Office documents (DOCX, PPTX, XLSX) no longer extracted twice in certain conditions
- Docling processor returns correct type consistently

## [1.14.1] - 2026-01-29

### Fixed
- **YouTube Transcript Extraction** - Updated to youtube-transcript-api v1.0+ API
  - The library removed deprecated static methods (`list_transcripts`, `get_transcript`) in v1.0
  - Now uses instance-based API: `YouTubeTranscriptApi().list()` and `.fetch()`
  - Restored youtube-transcript-api as primary engine with pytubefix as fallback
- **Video Processor Error Handling** - Fixed LangGraph compatibility issue
  - Video extraction now returns proper dict on error instead of `False`
  - Prevents `InvalidUpdateError: Expected dict, got False` when ffprobe is missing

## [1.14.0] - 2026-01-29

### Changed
- **Simplified Proxy Configuration** - Removed custom proxy infrastructure in favor of standard environment variables
  - Now uses standard `HTTP_PROXY` / `HTTPS_PROXY` environment variables (same as most HTTP clients)
  - Removed custom `CCORE_HTTP_PROXY` environment variable
  - Removed `proxy` field from `ProcessSourceInput` and `ProcessSourceState`
  - Removed programmatic API: `set_proxy()`, `clear_proxy()`, `get_proxy()`, `get_no_proxy()`
  - Removed proxy section from YAML configuration
  - All HTTP clients (aiohttp) now use `trust_env=True` to automatically read proxy settings
  - Crawl4AI bridges `HTTP_PROXY` to its `ProxyConfig` for consistent behavior
  - Aligns with Esperanto library's proxy handling approach

### Removed
- `proxy` parameter from extraction API
- Custom proxy configuration functions from `content_core.config`
- Proxy-related unit and integration tests (proxy now handled by underlying HTTP clients)

## [1.13.0] - 2026-01-25

### Added
- **HTML to Markdown Conversion** - Auto-detect and convert HTML content to markdown
  - Detects HTML structure in text content (headings, paragraphs, lists, links, code, etc.)
  - Uses `markdownify` library for deterministic conversion
  - Useful for processing "rendered markdown" copied from preview panes (VS Code, Obsidian reading mode, browsers)
  - Plain text without HTML passes through unchanged
  - New exports in `processors/text.py`: `process_text_content`, `detect_html`

## [1.12.0] - 2026-01-25

### Changed
- **LangGraph v1 Migration** - Updated to LangGraph v1.0+ (from v0.3.x)
  - Minimum requirement now `langgraph>=1.0.0`
  - Updated StateGraph API: `input` -> `input_schema`, `output` -> `output_schema`
  - No breaking changes for users - same API surface maintained

## [1.11.0] - 2026-01-25

### Added
- **Self-Hosted Firecrawl Support** - Configure a custom Firecrawl API URL for self-hosted instances
  - Environment variable: `FIRECRAWL_API_BASE_URL`
  - YAML config: `extraction.firecrawl.api_url`
  - Programmatic API: `set_firecrawl_api_url()`, `get_firecrawl_api_url()`
  - Debug logging when using a custom base URL
  - Documentation with link to [Firecrawl self-hosting guide](https://github.com/mendableai/firecrawl/blob/main/SELF_HOST.md)

## [1.10.0] - 2026-01-16

### Added
- **HTTP/HTTPS Proxy Support** - Route all network requests through a configured proxy
  - 4-level configuration priority: Per-request > Programmatic > Environment variable > YAML config
  - Environment variables: `CCORE_HTTP_PROXY`, `HTTP_PROXY`, `HTTPS_PROXY`
  - Programmatic API: `set_proxy()`, `clear_proxy()`, `get_proxy()`
  - Per-request override via `proxy` parameter in `ProcessSourceState`
  - Bypass list support via `NO_PROXY` environment variable
  - Full proxy support for: aiohttp requests, Esperanto LLM/STT models, Crawl4AI, pytubefix, youtube-transcript-api
  - Warning logged when using Firecrawl (no client-side proxy support)
- Pure Python file type detection via the new `FileDetector` class
- Comprehensive file signature detection for 25+ file formats
- Smart detection for ZIP-based formats (DOCX, XLSX, PPTX, EPUB)
- Custom audio model configuration - override speech-to-text provider and model at runtime
  - Pass `audio_provider` and `audio_model` parameters through `extract_content()` API
  - Supports any provider/model combination available through Esperanto library
  - Maintains full backward compatibility - existing code works unchanged
  - Includes validation with helpful warnings and error messages

### Changed
- File type detection now uses pure Python implementation instead of libmagic
- Improved cross-platform compatibility - no system dependencies required

### Removed
- Dependency on `python-magic` and `python-magic-bin`
- System requirement for libmagic library

### Technical Details
- New proxy configuration module in `content_core/config.py`
- Proxy support integrated into all network-making components
- Replaced libmagic dependency with custom `FileDetector` implementation
- File detection based on binary signatures and content analysis
- Maintains same API surface - no breaking changes for users
- Significantly simplified installation process across all platforms

## Previous Releases

For releases prior to this changelog, please see the [GitHub releases page](https://github.com/lfnovo/content-core/releases).
