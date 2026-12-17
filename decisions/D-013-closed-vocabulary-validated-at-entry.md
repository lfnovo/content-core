---
id: D-013
title: "Closed-vocabulary settings are validated where they are set"
status: active
refines: ["D-012"]
---

# D-013: Closed-vocabulary settings are validated where they are set

## Context
A typo found only at extraction time, or swallowed, looks like an empty page ([#51](https://github.com/lfnovo/content-core/issues/51)).

## Decision
A setting with a closed set of values is declared as `Literal` or `Enum` on the model and validated at every entry point: constructor, environment variable and `config set`. Checks at run time stay only as a second defence. Open values (URLs, third-party model names) are exempt.

## Alternatives considered
- Validate only when the setting is used: the error arrives late and far from the cause.

## Consequences
- The error lists the valid values while the user is still configuring.
