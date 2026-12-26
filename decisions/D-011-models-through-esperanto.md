---
id: D-011
title: "Model calls Content Core makes go through Esperanto"
status: active
refines: ["D-001"]
---

# D-011: Model calls Content Core makes go through Esperanto

## Context
Summarization needs an LLM and media extraction needs speech-to-text, and users bring different providers.

## Decision
Every model call Content Core makes itself goes through Esperanto, and no module imports a provider SDK. Provider and model are settings passed to Esperanto. Models that run inside an engine, configured through that engine, are outside this rule; bringing picture description through Esperanto is open in [Discussion #139](https://github.com/lfnovo/content-core/discussions/139).

## Alternatives considered
- Call provider SDKs directly: one integration per provider, and a new provider means new code here.

## Consequences
- Any provider Esperanto supports works without changes in Content Core.
- Provider-specific behaviour is fixed in Esperanto, not here.
