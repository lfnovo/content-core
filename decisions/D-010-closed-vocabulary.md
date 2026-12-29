---
id: D-010
title: "A vocabulary Content Core defines is validated where it is set"
status: active
refines: ["D-009"]
---

# D-010: A vocabulary Content Core defines is validated where it is set

## Context
A typo found only at extraction time, or swallowed, looks like an empty page ([#51](https://github.com/lfnovo/content-core/issues/51)).

## Decision
An invalid value for a closed set of values that Content Core defines is rejected where it is set, through any entry point, and the error lists the valid values. A vocabulary defined by a third party (a provider's proxy mode, an engine's output format) is passed through, so a new value on their side does not need a release here.

## Alternatives considered
- Validate only when the setting is used: the error arrives late and far from the cause.
- Validate third-party vocabularies too: every new mode upstream waits for a Content Core release.

## Consequences
- The error lists the valid values while the user is still configuring.
