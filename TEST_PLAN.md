# Test plan

What each group of tests proves, what it needs and when to run it. The tests themselves are the list of cases: `uv run pytest --collect-only -q`.

| Group | Proves | Needs | When |
|---|---|---|---|
| `tests/unit` | One module at a time, with network, models and heavy libraries mocked | Nothing | Every change: `make test` |
| `tests/integration` | Real files in `tests/input_content/`, through the library and the CLI | Nothing | Every change: `make test` |
| `.github/workflows/package.yml` | The built wheel: library, CLI and MCP server outside the checkout | Nothing | CI, on every PR to `main` |
| `tests/e2e`, marked `e2e` | Real sites and real APIs | See below | Before a release: `make test-e2e` |
| `tests/e2e`, marked `e2e_heavy` | Docling with its real models | Large downloads | When Docling changes: `make test-e2e-heavy` |

## What each e2e file needs

| File | Covers | Needs |
|---|---|---|
| `test_url_engines.py` | `simple`, Firecrawl, Jina, Crawl4AI and the `auto` fallback | Direct access to the target site; `FIRECRAWL_API_KEY`; a Playwright browser for Crawl4AI |
| `test_youtube.py` | A real transcript | An IP that YouTube does not block |
| `test_remote.py` | A PDF downloaded from arXiv | Network |
| `test_media.py` | MP3 and MP4 transcription | A key for the configured speech-to-text provider; each run is paid |

## Reading an e2e failure

- Look at the environment first. `simple`, Crawl4AI and `auto` fetch from your machine, while Jina and Firecrawl fetch from their servers: when only the first group fails, open the target with `curl`.
- `CCORE_*` variables and `~/.content-core/config.toml` change which provider and model a test uses.
- A skipped or unrun test is unverified, not passed. Results of a release go on its PR.
