import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypeGuard, TypedDict

DEFAULT_OUTPUT = Path("output")


class Quote(TypedDict):
    text: str
    author: str
    tags: list[str]


def _has_fields(row: object) -> TypeGuard[Quote]:
    if not isinstance(row, dict) or set(row) != {"text", "author", "tags"}:
        return False
    tags = row["tags"]
    return (
        all(isinstance(row[key], str) and row[key].strip() for key in ("text", "author"))
        and isinstance(tags, list)
        and bool(tags)
        and all(isinstance(tag, str) and tag.strip() for tag in tags)
    )


def _normalize(value: str) -> str:
    return " ".join(value.split()).casefold()


def validate(rows: list[Quote]) -> str | None:
    if not rows:
        return "No quote rows were collected."
    seen = set()
    for number, row in enumerate(rows, start=1):
        if not _has_fields(row):
            return f"Row {number} requires nonblank text, author, and tags."
        key = (_normalize(row["text"]), _normalize(row["author"]))
        if key in seen:
            return f"Row {number} is a duplicate quote by the same author."
        seen.add(key)
    return None


def publish(rows: list[Quote], directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as staging:
        staged = Path(staging)
        json_path, csv_path = staged / "quotes.json", staged / "quotes.csv"
        json_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        with csv_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["text", "author", "tags"])
            writer.writeheader()
            writer.writerows(
                {**row, "tags": json.dumps(row["tags"], ensure_ascii=False)} for row in rows
            )
        csv_path.replace(directory / csv_path.name)
        json_path.replace(directory / json_path.name)


def search_published(
    directory: Path, author: str | None = None, tag: str | None = None
) -> list[Quote]:
    if (author is None) == (tag is None):
        raise ValueError("Provide exactly one of author or tag.")
    term = _normalize(author if author is not None else tag or "")
    if not term:
        raise ValueError("The author or tag filter must not be blank.")
    try:
        rows = json.loads((directory / "quotes.json").read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ValueError("No published quotes yet; collect quotes first.") from error
    if not isinstance(rows, list) or validate(rows) is not None:
        raise ValueError("Published JSON is not a valid quote dataset; collect quotes again.")
    if author is not None:
        return [row for row in rows if term in _normalize(row["author"])]
    return [row for row in rows if any(term == _normalize(value) for value in row["tags"])]
