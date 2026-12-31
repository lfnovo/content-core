# Coverage table

The risks every release of this repository checks. Each release starts from here and adds the risks of its own changes. Use commands that exist; no secret values.

| Check | Risk | How | What proves it worked | Needs | Who, and cost | When | Mandatory |
|---|---|---|---|---|---|---|---|
| Test suite | A regression in routing, configuration, errors, a processor, the CLI or MCP | `make test` | No failure on the candidate commit | Nothing | Agent, free | Before the GO | yes |
| Python versions | Code that fails on a supported version | The Test workflow on the candidate | 3.11, 3.12, 3.13 and 3.14 pass on that commit | GitHub | CI, free | Before the GO | yes |
| Package gate | A wheel that installs and does not work, or leaks a file | "Package gate" in the runbook | Each point listed there, and the SHA-256 of both files | Network | Agent, free | Before the GO | yes |
| Extras | An extra that no longer installs, or a new release of a package that breaks OCR for new installs | "Package gate" in the runbook | Each one installs with the candidate wheel, and `docling` reads a scanned PDF | Network, large downloads and models | After an ok, free | Before the GO | yes |
| Release workflow | A change that publishes early, or a wrong version | Read the triggers; run the version check with a tag that matches and one that does not | Only a published release uploads; the wrong tag is refused | Nothing | Agent, free | Before the GO | when a workflow or the Makefile changed |
| URL engines | An engine broken by its provider | `uv run pytest tests/e2e/test_url_engines.py -v -m e2e` | The result of each test; a skip is unverified | `TEST_PLAN.md` | After an ok, may be paid | Before the GO | no |
| YouTube and remote files | A change on YouTube, or a broken download | `uv run pytest tests/e2e/test_youtube.py tests/e2e/test_remote.py -v -m e2e` | A transcript and the text of the PDF | `TEST_PLAN.md` | After an ok, free, downloads models | Before the GO | no |
| Transcription | A change in the speech-to-text provider | `uv run pytest tests/e2e/test_media.py -v -m e2e` | The expected word in both transcripts | `TEST_PLAN.md` | After an ok, paid | Before the GO | no |
| Docling | A release of Docling or of a package it uses, such as PyTorch, that breaks extraction or OCR | `make test-e2e-heavy`, after any dependency update | All four pass: PDF, formulas, images and OCR | Large models | After an ok, free, slow (about 20 minutes on a Mac) | Before the GO | when a dependency changed, in `pyproject.toml` or `uv.lock` |
| Security alerts | A known vulnerability shipped | The Dependabot alerts API | The list of alerts, or why it could not be read | GitHub | Agent, free | Before the GO | no |
| Release notes | Wrong claims, or a contributor left out | The maintainer reads the exact notes and credits | An ok for that text | Maintainer | Maintainer | Before the GO | yes |
| Owner checks | A gap nobody noticed | The maintainer reads the results and the unverified paths | An explicit ok | Maintainer | Maintainer | Before the GO | yes |
| Published package | What users get is not what was tested | "Verify" in the runbook | Hashes compared, and the package gate passes on the PyPI wheel | Network | Agent, free | After publishing | yes |
