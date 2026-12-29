"""summarize() rejects empty input and empty results, on every surface."""
import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from click.testing import CliRunner
from esperanto.common_types import ChatCompletion
from fastmcp import Client

from content_core import summarize
from content_core.cli import cli
from content_core.common.exceptions import ExternalServiceError, InvalidInputError
from content_core.mcp.server import mcp

NO_CONTENT = "No content to summarize"
NO_RESULT = "Summarization returned no result"
BLANK = [None, "", " \n\t "]


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch, tmp_path):
    """Keep the developer's CCORE_* variables and config file out of the tests."""
    for key in list(os.environ):
        if key.startswith("CCORE_"):
            monkeypatch.delenv(key)
    monkeypatch.setattr("content_core.config.CONFIG_FILE", tmp_path / "config.toml")


@pytest.fixture
def model():
    """A model whose answer is set with ``model.answer(text)``."""
    fake = MagicMock()

    def answer(content):
        fake.achat_complete = AsyncMock(
            return_value=ChatCompletion(
                id="1",
                model="any",
                provider="any",
                choices=[
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": content},
                        "finish_reason": "stop",
                    }
                ],
            )
        )

    fake.answer = answer
    fake.answer("A summary.")
    with patch(
        "content_core.content.summary.core.ModelFactory.get_model", return_value=fake
    ):
        yield fake


async def _call_mcp(content):
    async with Client(mcp) as client:
        result = await client.call_tool_mcp("summarize_content", {"content": content})
    return result.model_dump(by_alias=True)["isError"], result.content[0].text


class TestPython:
    @pytest.mark.parametrize("content", BLANK)
    async def test_blank_input_raises_before_the_model(self, content):
        with patch(
            "content_core.content.summary.core.ModelFactory.get_model"
        ) as get_model:
            with pytest.raises(InvalidInputError, match=NO_CONTENT):
                await summarize(content, "")
        get_model.assert_not_called()

    @pytest.mark.parametrize("answer", BLANK)
    async def test_blank_result_raises(self, model, answer):
        model.answer(answer)
        with pytest.raises(ExternalServiceError, match=NO_RESULT):
            await summarize("text", "")
        model.achat_complete.assert_awaited_once()

    async def test_reasoning_without_an_answer_raises(self, model):
        model.answer("<think>The user wants a summary.</think>")
        with pytest.raises(ExternalServiceError, match=NO_RESULT):
            await summarize("text", "")

    async def test_reasoning_is_left_out_of_the_summary(self, model):
        model.answer("<think>The user wants a summary.</think>\n\nA summary.")
        assert await summarize("text", "") == "A summary."

    @pytest.mark.parametrize("content", ["0", "False", " text "])
    async def test_other_content_reaches_the_model_unchanged(self, model, content):
        assert await summarize(content, "") == "A summary."
        prompt = model.achat_complete.await_args.args[0][0]["content"]
        assert f"CONTENT:\n\n{content}\n" in prompt


class TestLangChainTool:
    @pytest.fixture
    def tool(self):
        pytest.importorskip("langchain_core")
        from content_core.tools.summarize import summarize_content_tool

        return summarize_content_tool

    async def test_blank_input_raises(self, model, tool):
        with pytest.raises(InvalidInputError, match=NO_CONTENT):
            await tool.ainvoke({"content": "  "})
        model.achat_complete.assert_not_awaited()

    async def test_blank_result_raises(self, model, tool):
        model.answer(" ")
        with pytest.raises(ExternalServiceError, match=NO_RESULT):
            await tool.ainvoke({"content": "text"})


class TestMcp:
    @pytest.mark.parametrize("content", ["", " \n "])
    async def test_blank_input_is_flagged(self, model, content):
        assert await _call_mcp(content) == (True, NO_CONTENT)
        model.achat_complete.assert_not_awaited()

    @pytest.mark.parametrize("answer", BLANK)
    async def test_blank_result_is_flagged(self, model, answer):
        model.answer(answer)
        assert await _call_mcp("text") == (True, NO_RESULT)


class TestCli:
    def test_blank_argument_fails(self, model):
        result = CliRunner().invoke(cli, ["summarize", "  "])
        assert result.exit_code == 1
        assert f"Error: {NO_CONTENT}" in result.output
        model.achat_complete.assert_not_awaited()

    @pytest.mark.parametrize("answer", BLANK)
    def test_blank_result_fails(self, model, answer):
        model.answer(answer)
        result = CliRunner().invoke(cli, ["summarize", "text"])
        assert result.exit_code == 1
        assert f"Error: {NO_RESULT}" in result.output

    def test_empty_file_does_not_summarize_its_path(self, model, tmp_path):
        path = tmp_path / "empty.txt"
        path.write_text("")
        result = CliRunner().invoke(cli, ["summarize", str(path)])
        assert result.exit_code == 1
        assert f"Error: {NO_CONTENT}" in result.output
        model.achat_complete.assert_not_awaited()

    def test_empty_page_does_not_summarize_its_url(self, model):
        from content_core.common.state import ExtractionOutput

        with patch(
            "content_core.extraction.extract_content",
            new_callable=AsyncMock,
            return_value=ExtractionOutput(content=""),
        ):
            result = CliRunner().invoke(cli, ["summarize", "https://example.com"])
        assert result.exit_code == 1
        assert f"Error: {NO_CONTENT}" in result.output
        model.achat_complete.assert_not_awaited()
