---
id: D-011
title: "A missing optional dependency says how to install it and how to go on without it"
status: active
refines: ["D-010"]
---

# D-011: A missing optional dependency says how to install it and how to go on without it

## Context
A user who hits a guarded import is blocked right now.

## Decision
The `ImportError` raised for a missing optional dependency names the exact install command and the way to proceed without it (for example, `document_engine="auto"`).

## Alternatives considered
- A bare ImportError: leaves the user to work out both exits.

## Consequences
- Every new extra ships with that message.
