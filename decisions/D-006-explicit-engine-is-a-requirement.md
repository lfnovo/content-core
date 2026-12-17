---
id: D-006
title: "An engine named explicitly is honoured or the call fails"
status: active
refines: ["D-001"]
---

# D-006: An engine named explicitly is honoured or the call fails

## Context
Engines differ in quality, cost and what leaves the machine. A user who names one chose it for that reason ([#50](https://github.com/lfnovo/content-core/issues/50)).

## Decision
When the caller names an engine (`url_engine`, `document_engine`, and any future provider setting), Content Core uses it or raises. Only `auto` may fall back to another engine or degrade.

## Alternatives considered
- Fall back silently when the named engine fails: indistinguishable from success, the worst failure mode.

## Consequences
- A failing explicit engine is visible at once.
- `auto` stays the convenient default.
