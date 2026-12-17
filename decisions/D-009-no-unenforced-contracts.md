---
id: D-009
title: "Code declares only contracts something enforces"
status: active
---

# D-009: Code declares only contracts something enforces

## Context
A `Processor` Protocol born in the v2 rewrite had no implementor and no check. Self-referential tests made it look real, and agent docs pointed at it for two releases ([#53](https://github.com/lfnovo/content-core/issues/53)).

## Decision
A `Protocol`, ABC, `Callable` alias or interface merges only if code calls it or checks against it. An aspirational contract is written as a decision, not as code.

## Alternatives considered
- Keep documentary Protocols: they drift into lies that borrow credibility from the test suite.

## Consequences
- Contracts in code are the ones that hold.
- Design intent lives in `decisions/`.
