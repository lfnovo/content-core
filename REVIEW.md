# Reviewing a pull request

What blocks a merge, for people and bots alike. Judge by the active [decisions](decisions/INDEX.md), then [ARCHITECTURE.md](ARCHITECTURE.md), then [AGENTS.md](AGENTS.md), and name the rule in the finding. A preference with no rule behind it does not block.

## Severity
<!-- shared: kept current by the oss-maintainer `setup` skill; delete both markers to make this text yours -->

| Level | Use it for |
|---|---|
| **P1, blocks** | A bug you can demonstrate with an input and its wrong result; a broken public contract; an active decision contradicted; a leaked secret; an acceptance criterion missing without a reason |
| **P2, fix or answer** | A missing test for changed behaviour; a sibling path left out; docs that contradict the code |
| **P3, optional** | Wording, style, naming. One comment for all of them |

## Every finding

- **One comment per root cause**, listing every place it appears. If a second fix lands on the same spot, question the design instead of asking for a third patch.
- **Proof.** Give the input, the result and the expected result. A claim about an external API links to its official docs; without a link, ask a question.
- **After a fix, read the whole diff again.** "Addressed" is a claim: check it in the code.
- An old bug the PR reveals: ask for it here if it is small and of the same kind, otherwise open an issue.
- When a finding repeats across PRs, say which document or check would have prevented it.
<!-- /shared -->

## What gets missed here

From the reviews of past PRs:

- **A failure that looks like an empty source.** Follow each new `except`, `return ""` and `return None` up to the caller, on the fallback path too: when every attempt fails, the first real error must not turn into "nothing found".
- **An error of the wrong type.** Bad input reported as a provider failure, a raw `OSError` or `ValueError` that escapes, a permanent failure that gets retried or a transient one that does not.
- **Docs and surfaces left behind.** `docs/processors.md` or `docs/usage.md` still describe the old output; an option exists in Python and nobody considered the CLI or MCP.
- **A set-but-empty setting taken as a value**, such as `CCORE_YOUTUBE_PROXY=`. Falling back to the default there is intended, not a bug.
- **A test that proves nothing.** It passes when the engine it names never ran, mocks away the call it should check, or reads the developer's own `CCORE_*` variables and config file.
- **A secret in a log.** URLs can carry credentials in the user part or the query; log the scheme and host.
- **An unbounded read** of a file or archive member from outside.

## Decisions that matter most

- [D-007](decisions/D-007-raise-or-degrade.md): total failure raises; only a unit inside a source may be skipped.
- [D-006](decisions/D-006-explicit-choice-is-honoured.md): an engine the caller named is used, or the call fails.
- [D-004](decisions/D-004-no-blocking-on-event-loop.md): blocking work that grows with the source stays off the event loop.
- [D-005](decisions/D-005-one-source-of-truth-for-support.md): one source of truth for what is supported.
- [D-008](decisions/D-008-formats-native-and-light.md): a new core dependency has to be the lightest that does the job; an alternative engine is optional.
- [D-013](decisions/D-013-python-is-the-complete-surface.md): every new option is evaluated for Python, the CLI and MCP.
- [D-014](decisions/D-014-url-fetch-guard.md): a user's URL never reaches a link-local address or AWS's IPv6 metadata address.

Code that already broke a decision before the PR is not the PR's finding. Look for its issue, and open one if there is none.

## Changelog

A missing entry for a change users can notice is a P2. Ask for **Breaking** only when working code has to change; a fix that restores the documented behaviour is not breaking.
