# Web Data Agent MCP

Collect quote text, authors, and tags from the public practice site
[Quotes to Scrape](https://quotes.toscrape.com/) with headless Chromium.

## Quick start (PowerShell)

From the project directory, without activating the virtual environment:

```powershell
& 'C:\Users\v-archanat\AppData\Local\Programs\Python\Python314\python.exe' -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
$env:PLAYWRIGHT_BROWSERS_PATH = '0'
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\web-agent.exe scrape --max-pages 2
.\.venv\Scripts\web-agent.exe search --tag life
```

Set `PLAYWRIGHT_BROWSERS_PATH=0` in each shell or MCP client that uses the
project-local Chromium install. Once Chromium is installed, the default tests
need no internet: the browser receives HTML from a saved fixture. To run the
optional live test explicitly, use `.\.venv\Scripts\python.exe -m pytest -m live`.

## Retries and validation

The collector follows the site's Next links until it reaches `max_pages` or
the end of the list. Each navigation attempt has a ten-second timeout. Browser
navigation failures, missing responses, HTTP 408/429, and HTTP 5xx are retried
up to three times, with delays of one, two, then four seconds. Other HTTP
errors stop the crawl immediately.

**HOLD** means no new data is published. This happens for a failed or empty
crawl, a row without nonblank text, author, or tags, or a duplicate
text-and-author pair (ignoring case and whitespace). The CLI exits with code
2 and reports the reason. Search still uses the last successful publication.

**PUBLISH** means all collected rows passed validation and were written to
`output\quotes.json` and `output\quotes.csv`. JSON stores tags as a list; CSV
stores the same list as JSON inside the `tags` cell. Use `web-agent --output
<directory>` before the subcommand to change the output directory.

## MCP (stdio)

Use the following launch settings in your MCP client's server configuration:

```json
{
  "command": "C:\\Users\\v-archanat\\Projects\\web-data-agent-mcp\\.venv\\Scripts\\web-agent.exe",
  "args": ["--output", "C:\\Users\\v-archanat\\Projects\\web-data-agent-mcp\\output", "serve"],
  "env": { "PLAYWRIGHT_BROWSERS_PATH": "0" }
}
```

- `collect_quotes(max_pages=2)` collects and returns `PUBLISH` or `HOLD`.
- `search_quotes(author=None, tag=None)` filters the published JSON. Supply
  exactly one filter. Author is a substring match; tag is an exact match.
  Both are case-insensitive.

## License

[MIT](./LICENSE) (Archana Tripathi).
