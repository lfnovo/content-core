---
id: D-005
title: "One source of truth for what is supported"
status: active
refines: ["D-001"]
---

# D-005: One source of truth for what is supported

## Context
Content Core tells the caller, before extracting, whether a file is supported and what will read it. If the answer and the extraction were written separately, the promise and the behaviour would drift apart.

## Decision
There is a single source of truth for which inputs Content Core supports and what handles each one, for files and URLs alike. Everything that answers about support, or acts on it, consults that source.

## Alternatives considered
- One table per caller: the copies drift, and the support check starts to lie.

## Consequences
- Adding a format is one change to that source, plus the code that reads it.
- A second list of supported types anywhere else is a bug in review.
