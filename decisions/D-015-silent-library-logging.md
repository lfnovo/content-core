---
id: D-015
title: "The library does not configure logging"
status: active
---

# D-015: The library does not configure logging

## Context
Loguru's logger is a process-wide singleton. A library that configures it changes the host application's output.

## Decision
Content Core disables its own logger on import (`logger.disable("content_core")`). Applications opt in with `logger.enable("content_core")` or `content_core.configure_logging()`. No module adds handlers or changes levels on import.

## Alternatives considered
- Log by default: noisy, and overrides the application's own configuration.

## Consequences
- Debugging a user report starts with asking them to enable the logger.
