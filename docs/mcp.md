# MCP Server

Content Core includes a Model Context Protocol (MCP) server that exposes content extraction and summarization to Claude Desktop and other MCP-compatible applications.

## What is MCP?

The [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) is an open standard that lets AI applications connect to external tools and data sources. Content Core's MCP server gives Claude the ability to extract content from URLs and files, and to summarize text, directly within a conversation.

## Installation

### With pip

```bash
pip install content-core
```

### With uvx (zero install)

```bash
uvx content-core mcp
```

## Claude Desktop Setup

Add the following to your `claude_desktop_config.json`:

**Config file location:**
- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

### Minimal Configuration (extraction only, no API key needed)

Most extraction sources (URLs, PDFs, documents, YouTube transcripts) work without any API key:

```json
{
  "mcpServers": {
    "content-core": {
      "command": "uvx",
      "args": ["content-core", "mcp"]
    }
  }
}
```

### Recommended Configuration (extraction + summarization)

Add `OPENAI_API_KEY` to enable summarization and audio/video transcription:

```json
{
  "mcpServers": {
    "content-core": {
      "command": "uvx",
      "args": ["content-core", "mcp"],
      "env": {
        "OPENAI_API_KEY": "sk-your-key-here"
      }
    }
  }
}
```

### With Additional API Keys

For best results with URL extraction, add web crawling API keys:

```json
{
  "mcpServers": {
    "content-core": {
      "command": "uvx",
      "args": ["content-core", "mcp"],
      "env": {
        "OPENAI_API_KEY": "sk-your-key-here",
        "FIRECRAWL_API_KEY": "fc-your-key-here",
        "JINA_API_KEY": "jina-your-key-here"
      }
    }
  }
}
```

### Local Development Configuration

```json
{
  "mcpServers": {
    "content-core": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/your/content-core",
        "run",
        "content-core",
        "mcp"
      ]
    }
  }
}
```

## Available Tools

The MCP server provides two tools. Both return plain text responses. When a call fails or its arguments are invalid, the result has `isError: true` and its text is the error message.

### extract_content

Extracts content from a URL or file. **Does not require an API key** for most sources (web pages, PDFs, documents, YouTube transcripts). An API key is only needed for audio/video transcription.

**Parameters:**
- `url` (string, optional) -- URL to extract content from
- `file_path` (string, optional) -- local file path to extract content from
- `engine` (string, optional) -- extraction engine override, routed by input type:
  - with `url`: `auto`, `simple`, `firecrawl`, `jina`, `crawl4ai`
  - with `file_path`: `auto`, `simple`, `docling`
  An engine outside the list for that input type is rejected with an error
  naming the accepted values. `docling` requires the optional extra
  (`pip install "content-core[docling]"`); without it, use `auto` or `simple`.
- `formulas` (bool, optional) -- Enable formula extraction via Docling
- `pictures` (bool, optional) -- Enable image description + chart data extraction via Docling
- `no_ocr` (bool, optional) -- Disable OCR in Docling

Exactly one of `url` or `file_path` must be provided.

### summarize_content

Summarizes text content using an LLM. **Always requires an LLM API key** (e.g., `OPENAI_API_KEY`). If no API key is configured, use `extract_content` to get the raw content instead.

**Parameters:**
- `content` (string, required) -- the text to summarize. Empty or whitespace-only text returns an error, and so does a model answer without text
- `context` (string, optional) -- guidance for the summary style (e.g., "bullet points", "explain to a child", "action items")

## Usage Examples

Once configured, you can use these tools naturally in Claude Desktop conversations:

**Extracting a web page:**
> "Extract the content from https://example.com/article"

**Extracting a local file:**
> "Read the content of /path/to/document.pdf"

**Transcribing a video:**
> "Extract the transcript from /path/to/lecture.mp4"

**Summarizing extracted content:**
> "Extract https://example.com/long-article and summarize it in bullet points"

Claude will call the appropriate MCP tools automatically based on your request.

## Configuration via Environment Variables

Engine selection and other settings can be passed through the `env` block in the Claude Desktop config:

```json
{
  "mcpServers": {
    "content-core": {
      "command": "uvx",
      "args": ["content-core", "mcp"],
      "env": {
        "OPENAI_API_KEY": "sk-...",
        "CCORE_URL_ENGINE": "firecrawl",
        "CCORE_DOCUMENT_ENGINE": "simple",
        "CCORE_AUDIO_CONCURRENCY": "5",
        "FIRECRAWL_API_URL": "http://localhost:3002"
      }
    }
  }
}
```

See the [usage guide](usage.md) for the full list of `CCORE_` environment variables.

## API Keys

| Key | Purpose | Required? |
|-----|---------|-----------|
| An LLM/STT API key (e.g., `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`) | Audio/video transcription, summarization | **Required** for `summarize_content` and audio/video extraction. **Not needed** for URL, PDF, document, or YouTube extraction. Any provider supported by [Esperanto](https://github.com/lfnovo/esperanto) works. |
| `FIRECRAWL_API_KEY` | High-quality web extraction | Optional (improves URL extraction) |
| `JINA_API_KEY` | Alternative web extraction | Optional (avoids Jina rate limits) |

**When no API key is configured**, the AI agent should prefer `extract_content` over `summarize_content`. Most extraction sources (URLs, PDFs, Office documents, YouTube transcripts) work without any API key. Only audio/video transcription and summarization require `OPENAI_API_KEY` (or another LLM provider key). Without web crawling API keys, URL extraction falls back to BeautifulSoup.

**Getting API keys:**
- OpenAI: [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
- Firecrawl: [firecrawl.dev](https://www.firecrawl.dev/) or [self-host](https://github.com/mendableai/firecrawl/blob/main/SELF_HOST.md)
- Jina: [jina.ai](https://jina.ai/)

## Stopping the Server

MCP clients such as Claude Desktop and the official MCP SDKs start and stop the server for you. If your own code starts `content-core mcp` as a subprocess, stop it in this order, which follows the [shutdown sequence in the MCP specification](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle#shutdown):

1. Wait for the replies you still need, then close the server's stdin. A request still running at that point loses its result: depending on the FastMCP version, the server answers with a `Connection closed` error or does not answer at all. The server exits on its own when its input ends.
2. Wait for the process to exit, with a timeout. Keep reading its stdout until then: a server blocked on a full pipe cannot exit.
3. Only if the timeout expires, terminate the whole process tree, not just the process you started. On Linux and macOS, send `SIGTERM` first and `SIGKILL` only if the server still does not exit.

```python
import os
import signal
import subprocess
import sys
import threading

server = subprocess.Popen(
    ["content-core", "mcp"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    cwd="/path/to/a/stable/directory",
    start_new_session=True,  # own process group on Linux/macOS, ignored on Windows
)


def read_messages():
    for line in server.stdout:
        ...  # handle one MCP message


# Reads until the server exits, so a large reply never fills the pipe
reader = threading.Thread(target=read_messages, daemon=True)
reader.start()

# ... send MCP messages to server.stdin and wait for their replies ...

server.stdin.close()
try:
    server.wait(timeout=10)
except subprocess.TimeoutExpired:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(server.pid), "/T", "/F"])
    else:
        os.killpg(server.pid, signal.SIGTERM)
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(server.pid, signal.SIGKILL)
    server.wait()

# Let the reader finish the last messages
reader.join(timeout=5)
```

Run the server from a stable working directory, not from a temporary one that you delete afterwards, and pass absolute paths in `file_path`. This matters most on Windows, where a directory cannot be deleted while a running process uses it as its working directory. The installed `content-core.exe` is a launcher that runs Python in a child process, so terminating only the launcher may leave that directory in use for a while.

## Troubleshooting

**"Unexpected token" errors in Claude Desktop:**
- Usually caused by library output leaking to stdout. Update to the latest version of content-core.

**Connection failures:**
```bash
# Test the MCP server directly
content-core mcp

# Or with uvx
uvx content-core mcp
```

**`PermissionError` when deleting a temporary directory on Windows:**
- The server may still be running with that directory as its working directory. See [Stopping the Server](#stopping-the-server).

**Audio/video extraction failing:**
- Verify `OPENAI_API_KEY` is set and has sufficient credits.

**Poor web extraction quality:**
- Add `FIRECRAWL_API_KEY` or `JINA_API_KEY` for better results.

**Debug logging:**
```bash
export LOGURU_LEVEL=DEBUG
content-core mcp
```
