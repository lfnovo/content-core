---
id: D-008
title: "Formats are supported natively, with the fewest heavy dependencies"
status: active
refines: ["D-001"]
---

# D-008: Formats are supported natively, with the fewest heavy dependencies

## Context
A user who installs Content Core expects common files such as `.docx` and `.pdf` to work. Alternative engines (Docling, Crawl4AI) are heavy and a matter of trade-off, and a user who meets a missing one is blocked right now.

## Decision
There is a set of formats Content Core supports natively, and that support uses the lightest dependencies that do the job. An alternative engine for something already supported is optional. When something optional is missing, the error says how to install it and how to go on without it.

## Alternatives considered
- Everything in the base install: installs get slow and fragile.
- Formats as optional extras: the basic promise breaks on a plain install.

## Consequences
- A heavy library (ML models, browsers) is questioned even when it reads a format.
- Every optional piece ships with an error that names both exits.
- Whether engines move out to plugins is open in [Discussion #136](https://github.com/lfnovo/content-core/discussions/136).
