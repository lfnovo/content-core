---
id: D-012
title: "Configuration precedence"
status: active
---

# D-012: Configuration precedence

## Context
Settings arrive from code, the environment and a user config file; the order has to be the same for every setting.

## Decision
Constructor arguments win over `CCORE_*` environment variables, which win over `~/.content-core/config.toml`, which wins over defaults. Every new setting follows this order.

## Alternatives considered
- Per-setting precedence: unpredictable for users and tests.

## Consequences
- Tests pass a `ContentCoreConfig` instead of patching globals.
