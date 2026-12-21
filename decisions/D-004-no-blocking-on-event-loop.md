---
id: D-004
title: "Blocking work that grows with the source never runs on the event loop"
status: active
refines: ["D-003"]
---

# D-004: Blocking work that grows with the source never runs on the event loop

## Context
Most parsing libraries (pdfplumber, python-docx, openpyxl) are synchronous, and so are subprocesses and plain file reads. Run on the event loop, one large file blocks every concurrent caller.

## Decision
Blocking work whose cost grows with the source (synchronous parsing, conversion, subprocesses, reading the whole file) never runs on the event loop. Small reads of a fixed size, such as the header read to detect a file's type, may. How the code keeps work off the loop is a convention in [ARCHITECTURE.md](../ARCHITECTURE.md).

## Alternatives considered
- Native async libraries only: most parsing libraries have none.
- A process pool: isolates CPU-heavy parsing, but pays process start-up and data copying on every call. Threads are enough while one call handles one source ([D-002](D-002-one-source-per-call.md)); a pool is the next step if CPU-bound parsing starts to starve concurrent calls.

## Consequences
- Concurrent extractions stay concurrent.
- A new processor that calls a synchronous library is reviewed for where that call runs.
