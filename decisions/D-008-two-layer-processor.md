---
id: D-008
title: "A processor has two layers"
status: active
refines: ["D-007"]
---

# D-008: A processor has two layers

## Context
The orchestrator has to tell "I cannot process this" from "I processed it and it was empty", and parsing libraries fail per page or sheet ([#52](https://github.com/lfnovo/content-core/issues/52)).

## Decision
A document processor has an outer `extract_<fmt>_file(file_path, config) -> ExtractionOutput`, called by the orchestrator, which raises on failure; and an inner `extract_<fmt>_content(file_path) -> str | None`, which may skip a failed unit (page, sheet, slide) with a log line, while failure of the whole file propagates to the outer layer. The outer layer normalizes with `content=content or ""`. Single-library formats such as EPUB may collapse the layers.

## Alternatives considered
- One layer that both parses and decides: mixes per-unit tolerance with whole-file failure.

## Consequences
- New processors copy one shape.
- The raise or degrade choice is made in one known place.
