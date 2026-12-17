---
id: D-002
title: "Orchestration is plain async functions"
status: active
refines: ["D-001"]
---

# D-002: Orchestration is plain async functions

## Context
v1 ran extraction through LangGraph. For a one-pass routing job the graph added a heavy dependency, indirection and state handling without a branch it needed ([REFACTOR.md](../REFACTOR.md), 2.1).

## Decision
Routing and orchestration are plain async Python functions in `extraction.py`. No workflow or graph framework sits between the input and the processor.

## Alternatives considered
- Keep LangGraph: removed in v2, it cost more than it gave for a linear flow.

## Consequences
- Reading the flow means reading one module.
- A step that really needs orchestration (retries across sources, fan-out) belongs to the caller.
