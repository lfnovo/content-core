---
id: D-013
title: "The Python API is the complete surface"
status: active
refines: ["D-001"]
---

# D-013: The Python API is the complete surface

## Context
Content Core is used as a Python library, from the terminal and by agents through MCP. v1's MCP server exposed only part of the API ([REFACTOR.md](../REFACTOR.md), 2.5).

## Decision
The Python API is the complete surface. The CLI and the MCP server follow it where it makes sense for how each is used, and every new option is evaluated for all three in the same change.

## Alternatives considered
- Expose new options on the API first and the rest later: the surfaces drift apart.
- The same options everywhere, without exception: some inputs make no sense on a surface (raw content through MCP).

## Consequences
- A change to an operation says, for the CLI and the MCP server, whether the option reaches them and why not if it does not.
