---
id: D-007
title: "Total failure raises; only partial failure degrades"
status: active
refines: ["D-001"]
---

# D-007: Total failure raises; only partial failure degrades

## Context
Returning empty content when the network failed hides the error: the caller cannot tell it from an empty page. The old habit came from a batch context; `extract_content` handles one source per call ([#52](https://github.com/lfnovo/content-core/issues/52)).

## Decision
Any failure to produce the requested content (routing, input, configuration, network, parsing) raises a typed exception from `common/exceptions.py`. Degrading is allowed only inside one source: a failed page, an audio chunk, the next engine of an `auto` chain; if every part fails, it raises. `content=""` means the source is really empty.

## Alternatives considered
- Return empty on error and log it: hides failures from every caller.

## Consequences
- Callers catch typed errors per source in their own batch loop.
- Hiding an error is a bug, fixed without a major version.
