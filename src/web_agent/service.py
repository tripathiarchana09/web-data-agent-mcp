from pathlib import Path
from typing import Literal, TypedDict

from playwright.sync_api import Error as PlaywrightError

from .scraper import CollectionError, collect
from .storage import publish, validate


class CollectionResult(TypedDict, total=False):
    status: Literal["HOLD", "PUBLISH"]
    reason: str
    pages: int
    rows: int


def collect_and_publish(max_pages: int, output: Path) -> CollectionResult:
    try:
        rows, pages = collect(max_pages)
    except (CollectionError, PlaywrightError) as error:
        return {"status": "HOLD", "reason": str(error)}
    if reason := validate(rows):
        return {"status": "HOLD", "reason": reason, "pages": pages, "rows": len(rows)}
    publish(rows, output)
    return {"status": "PUBLISH", "pages": pages, "rows": len(rows)}
