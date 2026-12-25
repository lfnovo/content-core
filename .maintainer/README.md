# .maintainer

How this repository is maintained, for the maintainer and for the [oss-maintainer](https://github.com/lfnovo/oss-maintainer) plugin. It is not a list of people. What anyone needs in order to contribute is in the files at the root.

| File | Purpose |
|---|---|
| `profile.toml` | the choices the plugin reads |
| `PROFILE.md` | scope, tone, what is never published |
| `triage.md` | triage rules of this repository |
| `gotchas.md` | verified limits and lessons from releases |
| `release/runbook.md` | what a release needs beyond the profile |
| `release/test-matrix.md` | risks checked at every release |

Everything here is committed. Commands live in the `Makefile`, `AGENTS.md` and the GitHub workflows, and are referenced, not copied. PyPI publication starts when a GitHub Release is published; `make release` does that and needs the maintainer's GO.
