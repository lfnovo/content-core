"""Tests for the new unified CLI."""
import json
import os
import sys
from unittest.mock import AsyncMock, patch

import pytest
from click.testing import CliRunner

from content_core.cli import cli
from content_core.config import reset_default_config


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch, tmp_path):
    for name in list(os.environ):
        if name.startswith("CCORE_"):
            monkeypatch.delenv(name)
    monkeypatch.delenv("LOGURU_LEVEL", raising=False)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")
    reset_default_config()
    yield
    reset_default_config()


def _pipe(args, raw, errors):
    # Exercise both modes. With surrogateescape, a bad byte can survive
    # a text-mode read and break JSON serialization later.
    with CliRunner().isolation(input=raw) as (stdout, stderr, _):
        sys.stdin.reconfigure(errors=errors)
        cli.main(args, standalone_mode=False)
        assert stderr.getvalue() == b""
        return stdout.getvalue()


class TestCLI:
    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "extract" in result.output
        assert "summarize" in result.output
        assert "mcp" in result.output

    def test_extract_text(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["extract", "Hello world"])
        assert result.exit_code == 0
        assert "Hello world" in result.output

    def test_extract_json_format(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["extract", "--format", "json", "Hello world"])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert "content" in data

    def test_extract_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["extract", "--help"])
        assert result.exit_code == 0
        assert "--format" in result.output
        assert "--engine" in result.output

    def test_summarize_help(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["summarize", "--help"])
        assert result.exit_code == 0
        assert "--context" in result.output

    @pytest.mark.parametrize("command", ["extract", "summarize"])
    @pytest.mark.parametrize("raw", [b"", b" \t\r\n", b"\xef\xbb\xbf"])
    def test_empty_stdin(self, command, raw):
        with patch(
            "content_core.content.summary.summarize", new_callable=AsyncMock
        ) as summarize:
            result = CliRunner().invoke(cli, [command], input=raw)
        assert result.exit_code == 1
        assert result.stdout == ""
        assert result.stderr == "Error: Empty input.\n"
        summarize.assert_not_called()

    def test_extract_with_engine_flag(self):
        """Test --engine flag is accepted."""
        runner = CliRunner()
        result = runner.invoke(cli, ["extract", "--engine", "simple", "Hello"])
        assert result.exit_code == 0

    def test_extract_file_input(self, fixtures_dir):
        """Test extracting from a local file."""
        md_file = fixtures_dir / "file.md"
        if not md_file.exists():
            pytest.skip("Fixture not found")
        runner = CliRunner()
        result = runner.invoke(cli, ["extract", str(md_file)])
        assert result.exit_code == 0
        assert len(result.output) > 0

    @pytest.mark.parametrize("errors", ["strict", "surrogateescape"])
    @pytest.mark.parametrize(
        "raw, expected",
        [
            (b"caf\xe9", "café"),
            ("雪\nétage\nfin".encode(), "雪\nétage\nfin"),
            ("Grüße".encode("utf-16"), "Grüße"),
        ],
    )
    def test_extract_stdin_matches_text_file(self, tmp_path, errors, raw, expected):
        note = tmp_path / "note.txt"
        note.write_bytes(raw)
        args = ["extract", "-f", "json"]
        file_result = CliRunner().invoke(cli, [*args, str(note)])
        assert file_result.exit_code == 0, file_result.output
        piped = _pipe(args, raw, errors)
        assert json.loads(file_result.stdout)["content"] == expected
        assert json.loads(piped)["content"] == expected

    @pytest.mark.parametrize("errors", ["strict", "surrogateescape"])
    @pytest.mark.parametrize(
        "raw, expected",
        [
            (b"caf\xe9\n2 \x80\r\n", "café\n2 €"),
            ("  雪\nétage\r\n".encode(), "雪\nétage"),
        ],
    )
    def test_summarize_stdin(self, errors, raw, expected):
        with patch(
            "content_core.content.summary.summarize",
            new_callable=AsyncMock,
            return_value="summary",
        ) as summarize:
            _pipe(["summarize", "--context", "brief"], raw, errors)
        summarize.assert_awaited_once_with(expected, "brief")

    def test_extract_debug_flag(self):
        """Test --debug flag is accepted."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--debug", "extract", "Hello"])
        assert result.exit_code == 0
