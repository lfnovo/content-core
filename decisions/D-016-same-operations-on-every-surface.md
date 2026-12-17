---
id: D-016
title: "Every core operation is on every surface"
status: active
refines: ["D-001"]
---

# D-016: Every core operation is on every surface

## Context
Content Core is used as a Python library, from the terminal and by agents through MCP. v1's MCP server exposed only part of the API ([REFACTOR.md](../REFACTOR.md), 2.5).

## Decision
Each core operation is available in the Python API, the `content-core` CLI and the MCP server, with the same options where the surface allows. A new option on an operation reaches all three in the same change.

## Alternatives considered
- Expose new options on the API first and the rest later: the surfaces drift apart.

## Consequences
- A change to an operation touches three places; reviews check all of them.
