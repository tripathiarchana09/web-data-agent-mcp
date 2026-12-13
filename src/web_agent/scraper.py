import re
from time import sleep
from urllib.parse import urljoin, urlsplit

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, Route, sync_playwright

from .storage import Quote

START_URL = "https://quotes.toscrape.com/"
TIMEOUT_MS = 10_000
RETRIES = 3


class CollectionError(RuntimeError):
    """The requested crawl could not be completed."""


def _allowed(url: str) -> bool:
    parts = urlsplit(url)
    return (
        parts.scheme == "https"
        and parts.netloc == "quotes.toscrape.com"
        and not parts.query
        and not parts.fragment
        and (parts.path == "/" or re.fullmatch(r"/page/[1-9][0-9]*/", parts.path) is not None)
    )


def _allow_only_pages(route: Route) -> None:
    request = route.request
    if request.is_navigation_request() and _allowed(request.url):
        route.continue_()
    else:
        route.abort()


def _load(page: Page, url: str) -> None:
    for attempt in range(RETRIES + 1):
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
        except PlaywrightError as error:
            if attempt == RETRIES:
                raise CollectionError(
                    f"Navigation failed for {url} after {attempt + 1} attempts: {error}"
                ) from error
        else:
            if response is not None:
                if not _allowed(response.url):
                    raise CollectionError("Unexpected redirect outside the practice site's quote pages.")
                if response.ok:
                    return
                status = response.status
                if (status not in {408, 429} and status < 500) or attempt == RETRIES:
                    raise CollectionError(f"HTTP {status} for {url} after {attempt + 1} attempt(s).")
            elif attempt == RETRIES:
                raise CollectionError(f"No HTTP response for {url} after {attempt + 1} attempts.")
        sleep(2**attempt)


def scrape_pages(page: Page, max_pages: int) -> tuple[list[Quote], int]:
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1")
    page.set_default_timeout(TIMEOUT_MS)
    rows: list[Quote] = []
    seen: set[str] = set()
    url = START_URL
    for pages in range(1, max_pages + 1):
        if not _allowed(url) or url in seen:
            raise CollectionError("The next-page link was invalid or repeated.")
        _load(page, url)
        if page.url in seen:
            raise CollectionError("Pagination redirected to a page already visited.")
        seen.update((url, page.url))
        page_rows: list[Quote] = page.locator(".quote").evaluate_all(
            """cards => cards.map(card => ({
                text: card.querySelector('.text')?.textContent.trim() ?? '',
                author: card.querySelector('.author')?.textContent.trim() ?? '',
                tags: Array.from(card.querySelectorAll('.tag'), tag => tag.textContent.trim())
            }))"""
        )
        if not page_rows:
            raise CollectionError(f"No quote rows found at {page.url}.")
        rows.extend(page_rows)
        if pages == max_pages:
            break
        next_link = page.locator("li.next")
        if not next_link.count():
            break
        href = next_link.locator("a").first.get_attribute("href")
        if not href:
            raise CollectionError("The next-page link is missing its destination.")
        url = urljoin(page.url, href)
    return rows, pages


def collect(max_pages: int) -> tuple[list[Quote], int]:
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, timeout=TIMEOUT_MS)
        try:
            context = browser.new_context(java_script_enabled=False, service_workers="block")
            context.route("**/*", _allow_only_pages)
            return scrape_pages(context.new_page(), max_pages)
        finally:
            browser.close()
