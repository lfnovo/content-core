# Test plan

What each group of tests proves, what it needs and when to run it. The tests themselves are the list of cases: `uv run pytest --collect-only -q`, with `-m "e2e or e2e_heavy"` for the e2e ones, which are left out by default.

| Group | Proves | Needs | When |
|---|---|---|---|
| `tests/unit` | One module at a time, with network, models and heavy libraries mocked | Nothing | Every change: `make test` |
| `tests/integration` | Real files in `tests/input_content/`, through the library and the CLI | Nothing | Every change: `make test` |
| `.github/workflows/package.yml` | The built wheel: library, CLI and MCP server outside the checkout | Nothing | CI, on every PR to `main` |
| `tests/e2e`, marked `e2e` | Real sites and real APIs | See below | Before a release: `make test-e2e` |
| `tests/e2e`, marked `e2e_heavy` | Docling with its real models | Large downloads | When Docling or other dependencies change: `make test-e2e-heavy` |

## What each e2e file needs

| File | Covers | Needs |
|---|---|---|
| `test_url_engines.py` | `simple`, Firecrawl, Jina, Crawl4AI and the `auto` fallback | Direct access to the target site; `FIRECRAWL_API_KEY`; for Crawl4AI, its package (in the dev group) and a local Playwright browser, or the package and `CRAWL4AI_API_URL` (and `CRAWL4AI_API_TOKEN` if the server asks for it) |
| `test_youtube.py` | A real transcript | An IP that YouTube does not block |
| `test_remote.py` | A PDF downloaded from arXiv | Network, and Docling's models: the dev group installs Docling, and `auto` uses it |
| `test_media.py` | MP3 and MP4 transcription | A key for the configured speech-to-text provider; each run is paid |

## Reading an e2e failure

- Look at the environment first. `simple` and a local Crawl4AI fetch from your machine, while Jina and Firecrawl fetch from their servers. When only the first two fail, open the target with `curl`. The `auto` test makes Jina fail on purpose, so it ends in Crawl4AI or `simple`.
- Run without your own `CCORE_*` variables and `~/.content-core/config.toml`: they change which engine, provider and model a test uses. When one is needed, record it with the result.
- A skipped or unrun test is unverified, not passed. Results of a release go on its PR.
