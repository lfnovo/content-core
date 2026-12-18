---
id: D-014
title: "A fetched URL never reaches link-local or cloud metadata addresses"
status: active
---

# D-014: A fetched URL never reaches link-local or cloud metadata addresses

## Context
Callers pass URLs they did not choose, and the fetch runs from inside their network. A URL that points at a cloud metadata service can hand out the host's credentials.

## Decision
A URL given to Content Core never reaches link-local or cloud metadata addresses, whoever fetches it. When Content Core fetches the URL, it checks the first request and every redirect. When it hands the URL to an engine that fetches it, the host of the URL as given is checked before it is handed over, and a refusal is final: no fallback to another engine. Private and loopback addresses stay allowed, because self-hosted deployments fetch from their own network.

## Alternatives considered
- Block private and loopback addresses too, the usual default: breaks self-hosted deployments that read documents from their own network.
- No check: any caller that accepts URLs from users exposes the host's cloud credentials.

## Consequences
- A deployment that must also keep its private network out does it at the network layer or a proxy.
- Every new way of fetching a URL, or of handing one to an engine, goes through the same check.
- Content Core cannot check the redirects an external engine follows; what a delegated engine does after the first host is the engine's. The gap in the current code is tracked in [#145](https://github.com/lfnovo/content-core/issues/145).
