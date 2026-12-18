---
id: D-004
title: "No blocking work runs on the event loop"
status: active
refines: ["D-003"]
---

# D-004: No blocking work runs on the event loop

## Context
Most parsing libraries (pdfplumber, python-docx, openpyxl) are synchronous, and so are subprocesses and plain file reads. Run on the event loop, one large file blocks every concurrent caller.

## Decision
No blocking work runs on the event loop: synchronous parsing, subprocesses and file reads run in a worker thread. How the code does this today is a convention in [ARCHITECTURE.md](../ARCHITECTURE.md).

## Alternatives considered
- Native async libraries only: most parsing libraries have none.
- A process pool: isolates CPU-heavy parsing, but pays process start-up and data copying on every call. Threads are enough while one call handles one source ([D-002](D-002-one-source-per-call.md)); a pool is the next step if CPU-bound parsing starts to starve concurrent calls.

## Consequences
- Concurrent extractions stay concurrent.
- A new processor that calls a synchronous library is reviewed for where that call runs.
