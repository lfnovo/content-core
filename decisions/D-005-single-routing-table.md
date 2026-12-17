---
id: D-005
title: "Routing lives in one function"
status: active
refines: ["D-001"]
---

# D-005: Routing lives in one function

## Context
`check_file_support` promises the caller what extraction will do with a file. If routing were written twice, the promise and the behaviour would drift apart.

## Decision
The mapping from MIME type to processor lives only in `_route_for_mime()` in `extraction.py`. Every consumer of that mapping, `_extract_file` and `check_file_support` included, calls it. A new format or engine adds its branch there, never in a caller.

## Alternatives considered
- One table per caller: the two drift, and `check_file_support` starts lying.

## Consequences
- Adding a format is one change in one place.
- A branch added outside `_route_for_mime` is a bug in review.
