---
id: D-014
title: "AI models come through Esperanto"
status: active
refines: ["D-001"]
---

# D-014: AI models come through Esperanto

## Context
Summarization needs an LLM and media extraction needs speech-to-text, and users bring different providers.

## Decision
Every model call Content Core makes, summarization, speech-to-text and image description included, gets its model from Esperanto's `AIFactory`, through `models.py`. No module imports a provider SDK or calls a provider API directly; provider and model are settings passed to Esperanto. An optional engine that needs a model receives one built from Esperanto, through that engine's extension point.

## Alternatives considered
- Call provider SDKs directly: one integration per provider, and a new provider means new code here.

## Consequences
- Any provider Esperanto supports works without changes in Content Core.
- Provider-specific behaviour is fixed in Esperanto, not here.
