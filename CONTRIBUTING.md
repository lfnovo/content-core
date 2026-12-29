# Contributing to Content Core

How work enters the repository and what a PR needs to leave it. Coding rules, for people and agents alike: [AGENTS.md](AGENTS.md). Map of the code: [ARCHITECTURE.md](ARCHITECTURE.md). When documents disagree, an active [decision](decisions/README.md) wins, then ARCHITECTURE.md.

Be respectful, and take criticism of the work as criticism of the work. Report a vulnerability [in private](https://github.com/lfnovo/content-core/security/advisories/new), never in an issue.

## Before you start
<!-- shared: kept current by the oss-maintainer `setup` skill; delete both markers to make this text yours -->

| You have | Do |
|---|---|
| A small bug fix or a docs fix | Open a PR directly |
| A feature or a change to a public interface | Propose it in a discussion. Once someone will implement it, it becomes an issue; wait for its `ready` label |
| A question | Open a discussion |

Search open issues **and open PRs** for the same work first. To take an issue, ask for it in a comment and wait to be assigned.

An issue is **ready** when it has:

- a problem anyone can reproduce, or a use case with example code;
- a settled design. If a question appears later, ask in the issue;
- acceptance criteria that can be checked one by one;
- the search that finds every affected place, not only a list of files;
- links to the external API's docs, when it depends on one.
<!-- /shared -->

Ideas go to [Ideas](https://github.com/lfnovo/content-core/discussions/new?category=ideas), questions to [Q&A](https://github.com/lfnovo/content-core/discussions/new?category=q-a), and bugs to the [issue forms](https://github.com/lfnovo/content-core/issues/new/choose).

## Setup

You need Python 3.10 or later and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
uv sync --group dev
make test
```

## Before you open the PR
<!-- shared: kept current by the oss-maintainer `setup` skill; delete both markers to make this text yours -->

- [ ] One subject per PR, with a [conventional](https://www.conventionalcommits.org/) title (`fix:`, `feat:`, `docs:`)
- [ ] Every acceptance criterion of the issue is done, or the PR says which is not and why
- [ ] The checks and "done" lists in AGENTS.md pass, and the diff holds up against `REVIEW.md`
- [ ] `CHANGELOG.md` has an entry under `Unreleased` if a user can notice the change
- [ ] The description lists the decisions the PR follows, contradicts or adds, or says "none"

**Changelog entry.** One or two sentences on what changes for the user and what they must do, with the issue number, in the existing section for its type. Mark it **Breaking** only when working code has to change.

**CI on a first PR** waits for a maintainer to approve it. If it does not start, comment on the PR.

**Review.** Answer each finding with the commit that fixes it or the reason it does not apply. Bots can be wrong; check before you change code.
<!-- /shared -->

## Maintainers

Release, labels and triage: [`.maintainer/`](.maintainer/README.md).

Contributions are licensed under the [MIT License](LICENSE).
