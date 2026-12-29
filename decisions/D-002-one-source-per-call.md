---
id: D-002
title: "One call extracts one source, with plain async code"
status: active
refines: ["D-001"]
---

# D-002: One call extracts one source, with plain async code

## Context
v1 ran extraction through LangGraph. For a one-pass job the graph added a heavy dependency, indirection and state handling without a branch it needed ([REFACTOR.md](../REFACTOR.md), 2.1).

## Decision
One call handles one source. Batches, fan-out and retries across sources belong to the caller. Inside one call the flow is plain async Python, with no workflow or graph framework between the input and the code that reads the source. Retries and the `auto` fallback chain within one source are not orchestration and are allowed.

## Alternatives considered
- Keep LangGraph: removed in v2; it cost more than it gave for a linear flow.
- Accept a list of sources per call: the library would own concurrency limits, partial batch failure and progress reporting, which every caller already handles its own way.

## Consequences
- Reading the flow of one extraction means reading plain functions.
- A caller that extracts many sources writes its own loop and decides what a failed source means for the batch.
