---
id: D-009
title: "Configuration precedence"
status: active
---

# D-009: Configuration precedence

## Context
Settings arrive from code, the environment and a user config file; the order has to be the same for every setting.

## Decision
Constructor arguments win over `CCORE_*` environment variables, which win over `~/.content-core/config.toml`, which wins over defaults. Every Content Core setting follows this order. Credentials named by their provider (such as `FIRECRAWL_API_KEY`, `JINA_API_KEY` and the model keys) are read from the environment by the code that uses them and are outside this order.

## Alternatives considered
- Per-setting precedence: unpredictable for users and tests.

## Consequences
- Tests pass a configuration object instead of patching globals.
- A setting read straight from the environment by the code that uses it, instead of through the configuration, breaks this rule: a constructor argument could no longer override it.
