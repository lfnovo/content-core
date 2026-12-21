---
id: D-003
title: "The implementation is async, and there is one of it"
status: active
refines: ["D-001"]
---

# D-003: The implementation is async, and there is one of it

## Context
Callers use Content Core inside async applications and agents. Keeping a synchronous and an asynchronous implementation side by side means every fix lands twice.

## Decision
The implementation is async and there is only one of it. A synchronous entry point, if one exists, is a thin wrapper with no behaviour of its own. Whether to offer one is open in [Discussion #130](https://github.com/lfnovo/content-core/discussions/130).

## Alternatives considered
- Sync and async twins: two implementations drift, and the surface doubles.

## Consequences
- Blocking work inside the library has to leave the event loop.
- A synchronous wrapper, if added, carries no logic a reviewer has to check twice.
