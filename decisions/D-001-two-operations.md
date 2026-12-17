---
id: D-001
title: "Content Core does two things: extract and summarize"
status: active
---

# D-001: Content Core does two things: extract and summarize

## Context
Content Core v1 carried a cleanup operation and a graph runtime around a job that is simple: work out what a source is, send it to the code that reads it, and return the content. The v2 rewrite cut the scope back to that job ([REFACTOR.md](../REFACTOR.md)).

## Decision
The public operations are `extract_content` and `summarize`. Extraction detects the source type, routes it to one processor and returns an `ExtractionOutput`. A new capability either fits one of these two operations or is a new product decision, not an addition to the API.

## Alternatives considered
- Keep cleanup as a third operation: removed in v2; it duplicated what the caller's own LLM step does better.

## Consequences
- The API, the CLI and the MCP server stay small and mirror each other.
- A feature request outside extract and summarize needs its own decision first.
