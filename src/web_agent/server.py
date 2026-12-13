from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .service import CollectionResult, collect_and_publish
from .storage import Quote, search_published


def create_server(output: Path) -> FastMCP:
    server = FastMCP("web-agent")

    @server.tool()
    def collect_quotes(max_pages: int = 2) -> CollectionResult:
        """Collect up to max_pages from Quotes to Scrape and publish valid data."""
        return collect_and_publish(max_pages, output)

    @server.tool()
    def search_quotes(author: str | None = None, tag: str | None = None) -> list[Quote]:
        """Search the last published dataset by exactly one author or tag filter."""
        return search_published(output, author, tag)

    return server
