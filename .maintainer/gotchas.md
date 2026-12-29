# Gotchas

Fragile areas, learned from releases. One that holds three times becomes a test, a CI check or a rule. What concerns publishing is in `release/runbook.md`.

- Dependabot alerts are disabled in this repository, so their API answers HTTP 403. That means unverified, not "no alerts".
- Changing the version makes `uv lock` rewrite the platform conditions of unrelated packages, mostly NVIDIA's. For 2.4.0 the installed packages were the same. Keep only the `content-core` version line in the release PR, and confirm with `uv lock --check`.
