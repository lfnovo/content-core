---
id: D-014
title: "A fetched URL never reaches link-local or cloud metadata addresses"
status: active
---

# D-014: A fetched URL never reaches link-local or cloud metadata addresses

## Context
Callers pass URLs they did not choose, and the fetch runs from inside their network. A URL that points at a cloud metadata service can hand out the host's credentials.

## Decision
When Content Core fetches a URL, it refuses link-local and cloud metadata addresses, on the first request and on every redirect. Private and loopback addresses stay allowed, because self-hosted deployments fetch from their own network.

## Alternatives considered
- Block private and loopback addresses too, the usual default: breaks self-hosted deployments that read documents from their own network.
- No check: any caller that accepts URLs from users exposes the host's cloud credentials.

## Consequences
- A deployment that must also keep its private network out does it at the network layer or a proxy.
- Every new way of fetching a URL goes through the same check.
