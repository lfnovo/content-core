---
id: D-004
title: "Synchronous parsing runs in the executor"
status: active
refines: ["D-003"]
---

# D-004: Synchronous parsing runs in the executor

## Context
Most parsing libraries (pdfplumber, python-docx, openpyxl) are synchronous. Run on the event loop, one large file blocks every concurrent caller.

## Decision
A processor that calls a synchronous third-party library wraps the call in an `_extract()` closure and dispatches it with `run_in_executor(None, _extract)`.

## Alternatives considered
- Call the library directly: blocks the loop for the whole parse.

## Consequences
- Concurrent extractions stay concurrent.
- The closure is the place to look for what runs off the loop.
