import csv
import json
from pathlib import Path
from unittest.mock import Mock, call

import anyio
import pytest
from playwright.sync_api import Route, TimeoutError

from web_agent import scraper, service
from web_agent.scraper import START_URL, CollectionError
from web_agent.server import create_server
from web_agent.storage import search_published, validate

FIXTURE = Path(__file__).with_name("fixtures") / "quotes.html"


def test_offline_browser_collects_two_fixture_pages_and_publishes(tmp_path, monkeypatch):
    first = FIXTURE.read_text(encoding="utf-8")
    second = first.replace("Ada Comet", "Bo Lunar").replace(
        "A tiny telescope makes the sky feel bigger.", "The moon keeps its own calendar."
    ).replace('<ul class="pager"><li class="next"><a href="/page/2/">Next</a></li></ul>', "")
    responses = {START_URL: first, START_URL + "page/2/": second}
    visited = []

    def fixture_route(route: Route) -> None:
        url = route.request.url
        if url in responses and route.request.is_navigation_request():
            visited.append(url)
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=responses[url])
        else:
            route.abort()

    monkeypatch.setattr(scraper, "_allow_only_pages", fixture_route)
    assert service.collect_and_publish(2, tmp_path) == {"status": "PUBLISH", "pages": 2, "rows": 2}
    assert visited == list(responses)
    rows = json.loads((tmp_path / "quotes.json").read_text(encoding="utf-8"))
    assert rows[0] == {
        "text": "A tiny telescope makes the sky feel bigger.", "author": "Ada Comet",
        "tags": ["sky", "wonder"],
    }
    with (tmp_path / "quotes.csv").open(newline="", encoding="utf-8") as stream:
        csv_rows = list(csv.DictReader(stream))
    assert [{**row, "tags": json.loads(row["tags"])} for row in csv_rows] == rows
    assert search_published(tmp_path, author="COMET") == rows[:1]
    assert search_published(tmp_path, tag="SKY") == rows
    with pytest.raises(ValueError, match="exactly one"):
        search_published(tmp_path, author="Comet", tag="sky")

    async def check_mcp():
        server = create_server(tmp_path)
        assert {tool.name for tool in await server.list_tools()} == {"collect_quotes", "search_quotes"}
        _, structured = await server.call_tool("search_quotes", {"author": "Lunar"})
        assert structured == {"result": rows[1:]}

    anyio.run(check_mcp)


@pytest.mark.parametrize(
    ("rows", "reason"), [
        ([], "No quote rows"),
        ([{"text": "A", "author": "", "tags": ["tag"]}], "nonblank"),
        ([{"text": "A", "author": "B", "tags": []}], "nonblank"),
        ([{"text": "A", "author": "B", "tags": ["tag"]},
          {"text": " a ", "author": "b", "tags": ["other"]}], "duplicate"),
    ],
)
def test_invalid_collection_holds_without_replacing_last_publish(tmp_path, monkeypatch, rows, reason):
    previous = tmp_path / "quotes.json"
    previous.write_text("unchanged", encoding="utf-8")
    monkeypatch.setattr(service, "collect", lambda _: (rows, 1))
    result = service.collect_and_publish(2, tmp_path)
    assert result["status"] == "HOLD" and reason in result["reason"]
    assert previous.read_text(encoding="utf-8") == "unchanged"
    assert not (tmp_path / "quotes.csv").exists()


def test_retries_stop_after_three_with_backoff(monkeypatch):
    page = Mock()
    page.goto.side_effect = TimeoutError("test timeout")
    sleep = Mock()
    monkeypatch.setattr(scraper, "sleep", sleep)
    with pytest.raises(CollectionError, match="after 4 attempts"):
        scraper._load(page, START_URL)
    assert page.goto.call_args_list == [
        call(START_URL, wait_until="domcontentloaded", timeout=10_000)
    ] * 4
    assert sleep.call_args_list == [call(1), call(2), call(4)]


@pytest.mark.live
def test_collects_two_live_pages():
    rows, pages = scraper.collect(2)
    assert pages == 2 and len(rows) >= 2
    assert validate(rows) is None
