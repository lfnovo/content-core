# Architecture — Content Core

Code conventions: how code is written here, and the mould for a new module.
Product rules live in [`decisions/`](decisions/); this file does not restate them.

## Processors

### Two-layer contract

A processor has two layers with deliberately different contracts:

- **Outer layer** (`extract_<fmt>_file(file_path, config) ->
  ExtractionOutput`) — called by the orchestrator, **raises** an exception
  on failure.
- **Inner layer** (`extract_<fmt>_content(file_path) -> str | None`) —
  library-level parsing; may degrade **per unit** (page, sheet, slide) by
  logging and skipping the unit, but failure of the **entire** file
  propagates to the outer layer to type and raise.

Normalization happens at the boundary: `content=content or ""`.

**Why:** This is the current way of meeting
[D-007](decisions/D-007-raise-or-degrade.md): the orchestrator receives content or
a typed exception, and per-unit tolerance stays inside the processor. "I couldn't
parse the file" is total failure — it raises, it doesn't turn into an empty string.

**Scope:** Every document processor. Single-library formats (EPUB) may
collapse the two layers.

**Origin:** Encoded from the state of the code, 2026-07-20; amended by the
raise/degrade boundary review (issue #52), 2026-07-22.

### Synchronous parsing goes to the executor

Synchronous work is wrapped in a closure (usually `_extract()`) and dispatched
via `run_in_executor(None, ...)`; `functools.partial` or `asyncio.to_thread` are
equivalent.

**Why:** This is the current way of meeting
[D-004](decisions/D-004-no-blocking-on-event-loop.md): blocking work that grows with the source never runs on
the event loop.

**Scope:** Any processor that calls a synchronous library, a subprocess or a
file read.

**Origin:** Encoded from the state of the code, 2026-07-20.

### Code doesn't declare contracts nobody enforces

An aspirational contract lives here, in `ARCHITECTURE.md`, as a principle;
code only declares contracts that are actually called or checked. A
`Protocol`/ABC/interface with no implementor and no `isinstance` check is
documentation pretending to be code — and it drifts into a lie.

**Why:** The dead `Processor` Protocol was born unused in the v2.0 rewrite,
got "legitimized" by self-referential coverage tests, and pointed agent
docs at the wrong contract for two release cycles (#53). Prose gets
reviewed as prose; dead code borrows credibility from the test suite.

**Scope:** Any `Protocol`, ABC, `Callable` alias, or interface. If nothing
calls it or checks against it, it doesn't merge.

**Origin:** Issue #53, 2026-07-22.
