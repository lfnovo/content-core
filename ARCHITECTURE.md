# Architecture

How the pieces fit today, and what a change in one reaches. The reasons are in [`decisions/`](decisions/), one rule per file; an active decision wins over this page. `features.json` maps each feature to its code.

## The path of an extraction

```
Python API ─┐
CLI ────────┼─> extraction.py ─> processor ─> ExtractionOutput, or a typed error
MCP server ─┘   (routing)        url/ document/ media/ text.py
```

| Layer | Owns |
|---|---|
| Surfaces: `__init__.py`, `cli.py`, `mcp/`, `tools/` | Turning input into one call and a config. No extraction logic ([D-013](decisions/D-013-python-is-the-complete-surface.md)) |
| `extraction.py` | What kind of source it is and which processor reads it ([D-002](decisions/D-002-one-source-per-call.md), [D-005](decisions/D-005-one-source-of-truth-for-support.md)) |
| `processors/` | Reading one kind of source. A fallback, where there is one, lives here ([D-006](decisions/D-006-explicit-choice-is-honoured.md)) |
| `common/` | Error types, retry, the URL guard, input and output models |
| `config.py` | Every setting and its precedence ([D-009](decisions/D-009-configuration-precedence.md)) |
| `models.py`, `content/summary/` | Model calls, through Esperanto ([D-011](decisions/D-011-models-through-esperanto.md)) |

A URL takes one more step. YouTube and Reddit have their own processors; any other URL is probed for its type, and a document is downloaded and handled as a file, while a page goes to the URL engine.

## Processors

**Two layers with different contracts.** This is what [D-007](decisions/D-007-raise-or-degrade.md) requires; DOCX, XLSX and PPTX do not meet it yet ([#167](https://github.com/lfnovo/content-core/issues/167)):

- the outer function, `extract_<fmt>_file(file_path, config) -> ExtractionOutput`, is what routing calls. It **raises** on failure; empty content means the source is really empty;
- the inner function, usually `extract_<fmt>_content(file_path)`, parses. It may skip a failed page, sheet or slide and log it, but a failure of the whole file propagates.

A format read by a single library call may collapse the two. The Office and OpenDocument formats share one outer function, `extract_office`.

**Blocking work goes to a thread** ([D-004](decisions/D-004-no-blocking-on-event-loop.md)): synchronous parsing, subprocesses and whole-file reads sit in a closure sent through `run_in_executor`; `asyncio.to_thread` is equivalent.

**No contract that nobody enforces.** A `Protocol`, an ABC or a type alias that nothing calls or checks does not merge. An intended shape is described here, in prose: a dead `Processor` protocol once pointed contributors at the wrong contract ([#53](https://github.com/lfnovo/content-core/issues/53)).

## Errors and retry

Errors derive from `ContentCoreError` (`common/exceptions.py`); a missing local file is `FileNotFoundError`. A processor maps a library's error to one of them at its edge; Docling and the OpenDocument formats do not yet ([#167](https://github.com/lfnovo/content-core/issues/167)).

The retry decorators see the error **before** that mapping, because they wrap the inner network call. `is_retryable_exception` decides by type and HTTP status first. An error it does not know is judged by words in its message ("timeout", "503"), so a permanent failure can be retried by accident: check how a new error is classified.

With `url_engine="auto"`, a typed error moves the chain to the next engine, and only the last error reaches the caller. A named engine has no such chain, and neither does `document_engine="auto"`: it picks one parser, and that parser's failure is final.

## Fetching a URL

A request Content Core makes to a URL from the user goes through `guarded_session()` and `guarded_request_url()` in `common/http.py`, redirects included ([D-014](decisions/D-014-url-fetch-guard.md)). A plain `aiohttp.ClientSession` is only for a fixed or configured service, such as an engine's API. An engine that fetches the URL itself needs the host checked before the hand-over; [#145](https://github.com/lfnovo/content-core/issues/145) tracks where that is missing.

## What your change reaches

| You change | Also look at |
|---|---|
| A document format | File detection (`content/identification/`), `_route_for_mime`, and the separate list of downloadable types in `_extract_url` ([#144](https://github.com/lfnovo/content-core/issues/144)) |
| One Office or OpenDocument parser | Its siblings: they look alike and inherit nothing. Row and column limits are meant to match |
| A URL engine | `UrlEngine` in `common/types.py`, the `auto` chain, error mapping, the URL guard, and the engine lists in the CLI help and the MCP tool description |
| A setting | CLI flag, MCP parameter, `docs/usage.md`, and the README table when it is common. The config file and `CCORE_*` come with the field |
| An error type | The public exports, the retry classification, and what the CLI and MCP show |
| Audio | Video, which extracts a track and hands it over |
| Anything in the CLI, MCP or packaging | `.github/workflows/package.yml`, which runs the built wheel |
| What an agent can do with the tool | `skills/content-core/SKILL.md`, shipped by the Claude and Codex plugins |
