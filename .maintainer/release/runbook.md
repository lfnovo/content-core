# Release runbook

What a release needs that `profile.toml` cannot say. The commands, the gates and the distribution trigger are in the profile; the steps are in the plugin's `release` skill.

## Version

The maintainer decides the number. A new format or an addition to the public API is minor. A fix that makes a hidden extraction error raise is a fix, not a break ([D-007](../../decisions/D-007-raise-or-degrade.md)).

`.claude-plugin/marketplace.json` has its own version, which does not follow the package.

## Package gate

`uv build` alone does not pass it. `.github/workflows/package.yml` runs the wheel as a library, a CLI and an MCP server, and has the commands. Run them outside the checkout, with absolute paths to the wheel and the fixtures, and add what CI does not check:

- **Library:** the public exceptions import, and `extract_content` on `tests/input_content/file.txt` returns its text.
- **CLI:** `content-core --version` answers the candidate version, and the TXT and PDF extractions return the expected text, not only exit 0.
- **MCP:** `serverInfo.version` in the `initialize` answer is the candidate version.
- **Extras:** `docling`, `crawl4ai` and `langchain` each install with this wheel, using pip in a clean environment. pip takes the newest versions the limits allow, not the ones in `uv.lock`, so a new release of a dependency can break them with no change here. For `docling`, also extract a scanned PDF, such as the one the OCR test in `tests/e2e/test_docling.py` makes, and check its text; it downloads models, so it needs an ok first. For the other two, this proves the install, not that the engine works.
- **Sdist:** no local state or credentials. Hatch ignores the `export-ignore` in `.gitattributes`, so `.maintainer/` is in it.

## Checks that need an ok first

e2e tests call paid APIs or download large models. Agree on which ones and their cost before each run; approving the release plan or this file is not that ok. What each one needs is in `TEST_PLAN.md`.

`owner-checks` passes when the maintainer has read the results and the list of paths nobody verified.

## Publish

- `make tag` creates and pushes the version tag. It does not publish, and neither does a merge or a draft release.
- The draft must exist before the trigger, on the pushed tag: `gh release create <tag> --verify-tag --draft`.
- `make release` publishes that draft, and **that publishes to PyPI**. Publishing a release on the GitHub page does the same, pre-releases included. Editing a published release does not.
- Tags up to `v2.0.7` point to a workflow that published when the tag was pushed. Never push one of them again or cut from a commit that old.
- The workflow refuses a tag that differs from the project version, with or without the `v`.

## Verify

The Publish workflow builds the package again and uploads that build, so its files are not the ones tested before the GO. Compare the SHA-256 of the files on PyPI with both, report any difference, and repeat the package gate on the published wheel.
