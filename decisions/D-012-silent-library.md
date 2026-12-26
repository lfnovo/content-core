---
id: D-012
title: "The library is silent and leaves the host's logging alone"
status: active
---

# D-012: The library is silent and leaves the host's logging alone

## Context
Loguru's logger is a process-wide singleton. A library that configures it changes the host application's output.

## Decision
Content Core is silent by default and does not change the host application's logging configuration. The application opts in to Content Core's logs.

## Alternatives considered
- Log by default: noisy, and overrides the application's own configuration.

## Consequences
- Debugging a user report starts with asking them to turn Content Core's logs on.
