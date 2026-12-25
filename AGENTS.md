# Content Core

Extracts the content of one source (a URL, a file or text) and can summarize it, from Python, the CLI or MCP. **The promise a change must not break: the caller gets the source's content or a typed error, never an empty success** ([D-007](decisions/D-007-raise-or-degrade.md)).

- What your change reaches: @ARCHITECTURE.md
- How to start and how to open a PR: @CONTRIBUTING.md
- Why it is this way: @decisions/INDEX.md. Open the files that touch your change; `features.json` maps features to them. An active decision wins over any other document. If your change contradicts one, stop and ask.
- What blocks a merge: `REVIEW.md`.

## Commands

```bash
uv sync --group dev
make test                          # the gate: unit + integration, no network, no credentials
uv run pytest -k "youtube"         # one area while you work
python3 scripts/decisions.py check --base origin/main   # when decisions/ or features.json change
```

CI runs the gate on Python 3.10, 3.11 and 3.12, then builds the wheel and exercises the library, the CLI and the MCP server from it (`.github/workflows/package.yml`). Changes to `pyproject.toml`, entry points or package data can fail only there.

- Do not run `make test-e2e*` or `make test-all` unasked: they call paid APIs or download large models. `TEST_PLAN.md` says what each needs.
- `make ruff` rewrites files across the repository. Ruff and mypy are not gates; a cleanup is its own PR.

## A change is done when
<!-- shared: kept current by the oss-maintainer `setup` skill; delete both markers to make this text yours -->

- Every place with the same pattern is fixed. Search the code; a list in the issue may be incomplete.
- Its tests fail without it, and cover `None`, empty, `0`, `False`, malformed data and the limits.
- No input or data is dropped silently.
- Claims about an external API, yours or a reviewer's, link to its official docs.
- `docs/` and `CHANGELOG.md` match what the user will notice.
- You read the whole diff again after the last fix.

An old bug found on the way: fix it here if it is small and of the same kind, otherwise open an issue.
<!-- /shared -->

## A change to extraction is also done when

- A total failure raises a typed error on every path, fallbacks included, and `common/retry.py` retries it only if it can pass.
- A new option or output was considered for Python, the CLI and MCP, and `docs/processors.md` and `docs/usage.md` describe it.
- An optional text setting that is set but empty (`CCORE_X=`) behaves as unset.
- Each test reaches the path it names, and does not read the developer's `CCORE_*` variables or `~/.content-core/config.toml`.

Release, triage and discussions follow `.maintainer/`.
