---
id: D-003
title: "The public API is async"
status: active
refines: ["D-002"]
---

# D-003: The public API is async

## Context
Callers use Content Core inside async applications and agents, often extracting several sources at once.

## Decision
Every public entry point that does I/O or parsing is `async`. The CLI wraps it with `asyncio.run`; the library does not offer parallel sync variants.

## Alternatives considered
- Sync and async twins: doubles the surface for a library whose callers are already async.

## Consequences
- Blocking work inside the library has to leave the event loop (see [D-004](D-004-sync-parsing-in-executor.md)).
