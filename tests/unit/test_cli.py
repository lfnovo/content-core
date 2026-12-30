"""Unit tests for CLI — mocked, no I/O."""
import io
import os
from unittest.mock import AsyncMock, patch

import pytest
from click.testing import CliRunner

from content_core import NetworkError
from content_core.cli import cli, _build_input, _get_content
from content_core.config import reset_default_config


class TestBuildInput:
    """Test the _build_input helper."""

    def test_url_detected(self):
        inp = _build_input("https://example.com")
        assert inp.url == "https://example.com"
        assert inp.file_path is None
        assert inp.content is None

    def test_file_detected(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_text("hello")
        inp = _build_input(str(f))
        assert inp.file_path == str(f)
        assert inp.url is None

    def test_text_fallback(self):
        inp = _build_input("just some text")
        assert inp.content == "just some text"
        assert inp.url is None
        assert inp.file_path is None


class TestGetContent:
    """Test the _get_content helper."""

    def test_returns_content_when_provided(self):
        assert _get_content("hello") == "hello"

    def test_exits_on_empty_content(self):
        with pytest.raises(SystemExit):
            _get_content("")

    def test_already_decoded_stdin(self):
        with patch("sys.stdin", io.StringIO("  café\n")):
            assert _get_content(None) == "café"

    @pytest.mark.parametrize("platform", ["linux", "win32"])
    def test_preserves_stdin_line_endings(self, platform):
        raw = b"one\r\ntwo\rthree\nfour\n"
        newline = None if platform == "win32" else "\n"
        with patch("content_core.cli.sys") as system:
            system.platform = platform
            system.stdin = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", newline=newline)
            expected = system.stdin.read().strip()
            system.stdin.seek(0)
            assert _get_content(None) == expected


class TestExtractCommand:
    """Test extract command with mocked extraction."""

    def test_extract_calls_extract_content(self):
        runner = CliRunner()
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content="extracted"),
        ):
            result = runner.invoke(cli, ["extract", "hello"])
            assert result.exit_code == 0
            assert "extracted" in result.output

    def test_extract_json_format(self):
        runner = CliRunner()
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content="test", title="t"),
        ):
            result = runner.invoke(cli, ["extract", "--format", "json", "hello"])
            assert result.exit_code == 0
            assert '"content"' in result.output

    def test_extract_with_engine_passes_config(self):
        runner = CliRunner()
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content="ok"),
        ) as mock_extract:
            result = runner.invoke(cli, ["extract", "--engine", "firecrawl", "hello"])
            assert result.exit_code == 0
            # Verify config was passed with the engine
            _, kwargs = mock_extract.call_args
            assert kwargs["config"] is not None
            assert kwargs["config"].url_engine == "firecrawl"

    def test_extract_with_engine_file_routes_to_document_engine(self, tmp_path):
        runner = CliRunner()
        from content_core.common.state import ExtractionOutput

        f = tmp_path / "test.pdf"
        f.write_bytes(b"%PDF-1.4 fake")
        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content="ok"),
        ) as mock_extract:
            result = runner.invoke(
                cli, ["extract", "--engine", "docling", str(f)]
            )
            assert result.exit_code == 0
            _, kwargs = mock_extract.call_args
            assert kwargs["config"] is not None
            assert kwargs["config"].document_engine == "docling"

    def test_extract_without_engine_no_config(self):
        runner = CliRunner()
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content="ok"),
        ) as mock_extract:
            result = runner.invoke(cli, ["extract", "hello"])
            assert result.exit_code == 0
            # config should be None (no --engine flag)
            _, kwargs = mock_extract.call_args
            assert kwargs.get("config") is None

    def test_extract_with_formulas_flag(self):
        runner = CliRunner()
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content="ok"),
        ) as mock_extract:
            result = runner.invoke(cli, ["extract", "--formulas", "hello"])
            assert result.exit_code == 0
            _, kwargs = mock_extract.call_args
            assert kwargs["config"] is not None
            assert kwargs["config"].docling_formulas is True

    def test_extract_with_pictures_flag(self):
        runner = CliRunner()
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content="ok"),
        ) as mock_extract:
            result = runner.invoke(cli, ["extract", "--pictures", "hello"])
            assert result.exit_code == 0
            _, kwargs = mock_extract.call_args
            assert kwargs["config"] is not None
            assert kwargs["config"].docling_vision is True

    def test_extract_with_no_ocr_flag(self):
        runner = CliRunner()
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content="ok"),
        ) as mock_extract:
            result = runner.invoke(cli, ["extract", "--no-ocr", "hello"])
            assert result.exit_code == 0
            _, kwargs = mock_extract.call_args
            assert kwargs["config"] is not None
            assert kwargs["config"].docling_ocr is False


class TestSummarizeCommand:
    """Test summarize command with mocked summarization."""

    def test_summarize_calls_summarize_fn(self):
        runner = CliRunner()
        with patch(
            "content_core.content.summary.summarize",
            new_callable=AsyncMock,
            return_value="summary text",
        ):
            result = runner.invoke(cli, ["summarize", "long text"])
            assert result.exit_code == 0

    def test_summarize_with_stdin(self):
        runner = CliRunner()
        with patch(
            "content_core.content.summary.summarize",
            new_callable=AsyncMock,
            return_value="summary",
        ):
            result = runner.invoke(cli, ["summarize"], input="piped text")
            assert result.exit_code == 0


class TestErrorOutput:
    """A failure is one `Error:` line on stderr, not a traceback."""

    @pytest.fixture(autouse=True)
    def _isolated_settings(self, monkeypatch, tmp_path):
        for name in list(os.environ):
            if name.startswith("CCORE_"):
                monkeypatch.delenv(name)
        monkeypatch.delenv("LOGURU_LEVEL", raising=False)
        monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")
        reset_default_config()
        yield
        reset_default_config()

    @pytest.fixture
    def bad_pdf(self, tmp_path):
        path = tmp_path / "bad.pdf"
        path.write_bytes(b"%PDF-1.4\ngarbage")
        return str(path)

    @staticmethod
    def _assert_clean_failure(result, message):
        assert result.exit_code == 1
        assert isinstance(result.exception, SystemExit)
        assert result.stdout == ""
        assert result.stderr.count("Error:") == 1
        assert f"Error: {message}" in result.stderr
        assert "Traceback" not in result.stderr

    @pytest.mark.parametrize("command", ["extract", "summarize"])
    def test_stdin_decode_error(self, command):
        with patch(
            "content_core.processors.text._decode_text_file",
            side_effect=UnicodeError("unsupported charset"),
        ), patch("content_core.content.summary.summarize", new_callable=AsyncMock) as summarize:
            result = CliRunner().invoke(cli, [command], input=b"caf\xe9")
        self._assert_clean_failure(result, "unsupported charset")
        summarize.assert_not_called()

    @pytest.mark.parametrize("fmt", ["text", "json"])
    def test_extract_typed_error(self, bad_pdf, fmt):
        result = CliRunner().invoke(
            cli, ["extract", bad_pdf, "--engine", "simple", "--format", fmt]
        )
        self._assert_clean_failure(result, f"PDF extraction failed for {bad_pdf}: ")

    def test_summarize_reports_extraction_error(self, bad_pdf, monkeypatch):
        monkeypatch.setenv("CCORE_DOCUMENT_ENGINE", "simple")
        with patch(
            "content_core.content.summary.summarize", new_callable=AsyncMock
        ) as summarize:
            result = CliRunner().invoke(cli, ["summarize", bad_pdf])
        self._assert_clean_failure(result, f"PDF extraction failed for {bad_pdf}: ")
        summarize.assert_not_called()

    def test_summarize_reports_url_extraction_error(self):
        url = "https://example.com/page"
        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            side_effect=NetworkError(f"simple could not reach {url}"),
        ) as extract, patch(
            "content_core.content.summary.summarize", new_callable=AsyncMock
        ) as summarize:
            result = CliRunner().invoke(cli, ["summarize", url])
        self._assert_clean_failure(result, f"simple could not reach {url}")
        extract.assert_awaited_once_with(url=url)
        summarize.assert_not_called()

    @pytest.mark.parametrize("options", [[], ["--engine", "simple"]])
    def test_extract_invalid_setting(self, monkeypatch, tmp_path, options):
        """Settings are validated by the CLI with an option, in extract_content without."""
        monkeypatch.setenv("CCORE_AUDIO_CONCURRENCY", "99")
        source = tmp_path / "note.txt"
        source.write_text("some text")
        result = CliRunner().invoke(cli, ["extract", str(source), *options])
        self._assert_clean_failure(result, "1 validation error for ContentCoreConfig")

    def test_error_without_message_shows_its_type(self):
        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            side_effect=TimeoutError(),
        ):
            result = CliRunner().invoke(cli, ["extract", "some text"])
        self._assert_clean_failure(result, "TimeoutError")

    def test_debug_shows_the_traceback(self, bad_pdf):
        result = CliRunner().invoke(
            cli, ["--debug", "extract", bad_pdf, "--engine", "simple"]
        )
        assert result.exit_code == 1
        assert "Traceback" in result.stderr
        assert f"\nError: PDF extraction failed for {bad_pdf}: " in result.stderr

    def test_invalid_option_is_still_a_usage_error(self):
        result = CliRunner().invoke(cli, ["extract", "some text", "--engine", "bogus"])
        assert result.exit_code == 2
        assert "Usage:" in result.stderr


class TestConfigCommands:
    """Test config subcommands with temp config file."""

    @pytest.fixture(autouse=True)
    def use_temp_config(self, tmp_path):
        config_file = tmp_path / "config.toml"
        with (
            patch("content_core.config.CONFIG_DIR", tmp_path),
            patch("content_core.config.CONFIG_FILE", config_file),
        ):
            yield

    def test_config_list_empty(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["config", "list"])
        assert result.exit_code == 0
        assert "No values set" in result.output
        assert "config set" in result.output

    def test_config_set_and_list(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["config", "set", "llm_provider", "anthropic"])
        assert result.exit_code == 0
        assert "llm_provider = anthropic" in result.output

        result = runner.invoke(cli, ["config", "list"])
        assert result.exit_code == 0
        assert "llm_provider = anthropic" in result.output

    def test_config_secret_values_are_masked(self):
        runner = CliRunner()
        token = "crawl4ai-super-secret-token"
        result = runner.invoke(cli, ["config", "set", "crawl4ai_api_token", token])
        assert result.exit_code == 0
        assert token not in result.output
        assert "crawl4ai_api_token = ****oken" in result.output

        result = runner.invoke(cli, ["config", "list"])
        assert result.exit_code == 0
        assert token not in result.output
        assert "crawl4ai_api_token = ****oken" in result.output

        # Short secrets are fully masked; non-secret keys are untouched
        result = runner.invoke(cli, ["config", "set", "crawl4ai_api_token", "abc"])
        assert "crawl4ai_api_token = ****" in result.output
        assert "abc" not in result.output
        result = runner.invoke(cli, ["config", "set", "llm_provider", "anthropic"])
        assert "llm_provider = anthropic" in result.output

    def test_config_list_masks_uppercase_secret_keys(self, tmp_path):
        # Keys written by hand into the TOML may be uppercase; still masked.
        (tmp_path / "config.toml").write_text(
            'CRAWL4AI_API_TOKEN = "hand-written-secret-token"\n'
        )
        runner = CliRunner()
        result = runner.invoke(cli, ["config", "list"])
        assert result.exit_code == 0
        assert "hand-written-secret-token" not in result.output
        assert "CRAWL4AI_API_TOKEN = ****oken" in result.output

    def test_config_set_invalid_key(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["config", "set", "fake_key", "value"])
        assert result.exit_code == 1
        assert "Unknown config key" in result.output

    def test_config_set_invalid_engine_value(self, tmp_path):
        runner = CliRunner()
        result = runner.invoke(cli, ["config", "set", "url_engine", "jinaa"])
        assert result.exit_code == 1
        assert "Invalid value for url_engine" in result.output
        assert "jina" in result.output
        assert not (tmp_path / "config.toml").exists()

    def test_config_delete(self):
        runner = CliRunner()
        runner.invoke(cli, ["config", "set", "llm_provider", "anthropic"])
        result = runner.invoke(cli, ["config", "delete", "llm_provider"])
        assert result.exit_code == 0
        assert "Deleted" in result.output

    def test_config_delete_missing_key(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["config", "delete", "llm_provider"])
        assert result.exit_code == 1
        assert "not found" in result.output

    def test_config_help_shows_keys(self):
        runner = CliRunner()
        result = runner.invoke(cli, ["config", "--help"])
        assert result.exit_code == 0
        assert "llm_provider" in result.output
        assert "url_engine" in result.output
        assert "Available keys" in result.output
