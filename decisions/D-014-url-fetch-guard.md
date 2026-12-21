---
id: D-014
title: "A fetched URL never reaches link-local or known metadata addresses"
status: active
---

# D-014: A fetched URL never reaches link-local or known metadata addresses

## Context
Callers pass URLs they did not choose, and the fetch runs from inside their network. A URL that points at a cloud metadata service can hand out the host's credentials.

## Decision
A URL given to Content Core never reaches a link-local address (which covers the usual cloud metadata services, such as 169.254.169.254) or AWS's IPv6 metadata address, whoever fetches it. A provider whose metadata service sits elsewhere, such as Alibaba Cloud's 100.100.100.200, is not covered. When Content Core fetches the URL, it checks the first request and every redirect. When it hands the URL to an engine that fetches it, the host of the URL as given is checked before it is handed over, and a refusal is final: no fallback to another engine. Private and loopback addresses stay allowed, because self-hosted deployments fetch from their own network.

## Alternatives considered
- Block private and loopback addresses too, the usual default: breaks self-hosted deployments that read documents from their own network.
- No check: any caller that accepts URLs from users exposes the host's cloud credentials.

## Consequences
- A deployment that must also keep its private network out, or a metadata service outside link-local, does it at the network layer or a proxy.
- Covering another metadata address is a change to this decision, not a fix.
- Every new way of fetching a URL, or of handing one to an engine, goes through the same check.
- Content Core cannot check the redirects an external engine follows; what a delegated engine does after the first host is the engine's. The gap in the current code is tracked in [#145](https://github.com/lfnovo/content-core/issues/145).
