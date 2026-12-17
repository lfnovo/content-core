---
id: D-010
title: "Formats are core; engines are extras"
status: active
refines: ["D-001"]
---

# D-010: Formats are core; engines are extras

## Context
A user who installs Content Core expects `.docx` to work. Alternative engines (Docling, Crawl4AI) are heavy and a matter of trade-off.

## Decision
A library that reads a file format (`python-docx`, `openpyxl`, `pdfplumber`) goes in `[project.dependencies]`. A library that is an alternative engine for something already supported becomes an optional extra behind a guarded import. A format library heavy enough to hurt installation (ML models, browsers) is reconsidered even so.

## Alternatives considered
- Everything in core: installs get slow and fragile.
- Formats as extras: the basic promise breaks on a plain install.

## Consequences
- Every guarded import needs an error that helps (see [D-011](D-011-missing-dependency-error.md)).
