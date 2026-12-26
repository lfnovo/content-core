---
id: D-007
title: "Total failure raises; only partial failure degrades"
status: active
refines: ["D-002"]
---

# D-007: Total failure raises; only partial failure degrades

## Context
Returning empty content when the network failed hides the error: the caller cannot tell it from an empty page. The old habit came from a batch context, but one call handles one source ([D-002](D-002-one-source-per-call.md), [#52](https://github.com/lfnovo/content-core/issues/52)).

## Decision
The orchestrator receives content or a typed exception, never an empty success. Any failure to produce the requested content (routing, input, configuration, network, parsing) raises. Degrading is allowed only inside one source and inside the code that reads it: a failed page, sheet or audio chunk may be skipped, and if every unit fails, it raises. This holds for an implementation named explicitly too. Empty content means the source is really empty. How a partial result tells the caller what was skipped is open in [Discussion #133](https://github.com/lfnovo/content-core/discussions/133).

## Alternatives considered
- Return empty on error and log it: hides failures from every caller.
- Raise on any failed unit: one unreadable page would cost the caller a whole document.

## Consequences
- Callers catch typed errors per source in their own batch loop.
- Hiding an error is a bug, fixed without a major version.
