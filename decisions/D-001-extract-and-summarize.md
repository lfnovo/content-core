---
id: D-001
title: "Content Core extracts content and may summarize it"
status: active
---

# D-001: Content Core extracts content and may summarize it

## Context
Content Core v1 carried a cleanup operation and a graph runtime around a simple job: work out what a source is, read it, and return its content. The v2 rewrite cut the scope back to that job ([REFACTOR.md](../REFACTOR.md)). Requests to add one more transformation keep arriving, so the limit has to be written down.

## Decision
Content Core exists to extract the content of a source and, optionally, summarize it. Extraction returns what is already in the source. A model may be used to read the source (speech, pictures); rewriting what was read belongs to the caller, and summarization is the one exception. Which features do this is listed in `features.json`. A capability outside this purpose is a product decision and needs its own decision before code.

## Alternatives considered
- Keep cleanup as an operation: it rewrites content with a model, which the caller's own model does with its own prompt; removed in v2.
- Drop summarization too: it stays because it saves tokens. A model that needs the gist of a source asks for the summary instead of reading the whole content. Cleanup had no reason of that kind.

## Consequences
- A request to rewrite, translate or clean up content is answered "do it in the caller", unless a new decision widens this one.
- Adding a feature inside the purpose needs no decision; it is a change to `features.json`.
