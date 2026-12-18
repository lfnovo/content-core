---
id: D-006
title: "An implementation named explicitly is honoured or the call fails"
status: active
refines: ["D-001"]
---

# D-006: An implementation named explicitly is honoured or the call fails

## Context
Engines differ in quality, cost and what leaves the machine. A user who names one chose it for that reason ([#50](https://github.com/lfnovo/content-core/issues/50)).

## Decision
When the caller picks an implementation by name (`url_engine`, `document_engine`, and any setting where the user picks an implementation by name), Content Core uses it or raises. When the user chose nothing, a fallback is allowed only inside the code that reads that kind of source, which owns the whole chain and raises when every attempt fails.

## Alternatives considered
- Fall back silently when the named engine fails: indistinguishable from success, the worst failure mode.
- Let the orchestrator fall back after a reader gives up: the reader cannot tell a real failure from a reason to try the next one, and errors get swallowed between the two.

## Consequences
- A failing explicit engine is visible at once.
- `auto` stays the convenient default, and its chain is read in one place.
