"""Builds LoreQ's permanent master book database from the raw Kaggle CSVs in
database/raw/, merging and deduping them into database/shards/*.json plus a
database/books.json manifest that indexes the shards.

Rerun any time the raw CSVs change:
    .venv/Scripts/python.exe database/build_database.py
"""

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).parent / "raw"
SHARDS_DIR = Path(__file__).parent / "shards"
MANIFEST_PATH = Path(__file__).parent / "books.json"

GOODREADS_CSV = RAW_DIR / "goodreads_books.csv"
BOOKCROSSING_CSV = RAW_DIR / "bookcrossing_books.csv"

SHARD_SIZE = 20_000
MIN_YEAR, MAX_YEAR = 1450, datetime.now().year

SCHEMA_FIELDS = [
    "id", "title", "author", "isbn", "isbn13", "all_isbns", "edition_count",
    "publisher", "publication_year", "language", "page_count",
    "average_rating", "ratings_count", "text_reviews_count", "cover_url",
    "genre", "description", "source",
]

_WHITESPACE_RE = re.compile(r"\s+")
_NON_ALNUM_RE = re.compile(r"[^A-Za-z0-9]")


def _clean_str(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).strip().strip("\"'")
    return _WHITESPACE_RE.sub(" ", text).strip()


def _clean_isbn(value) -> str:
    text = _NON_ALNUM_RE.sub("", str(value or "")).upper()
    return text if len(text) in (10, 13) else ""


def _clean_int(value, default=0) -> int:
    try:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return default
        return int(float(value))
    except (ValueError, TypeError):
        return default


def _clean_year(value) -> int | None:
    year = _clean_int(value, default=None)
    if year is None or not (MIN_YEAR <= year <= MAX_YEAR):
        return None
    return year


def _clean_rating(value):
    try:
        if value is None or (isinstance(value, float) and pd.isna(value)):
            return None
        return round(float(value), 2)
    except (ValueError, TypeError):
        return None


def _make_id(key: str) -> str:
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def _dedup_key(title: str, author: str) -> str:
    return f"{title.strip().lower()}|{author.strip().lower()}"


def load_goodreads() -> list[dict]:
    df = pd.read_csv(GOODREADS_CSV, on_bad_lines="skip")
    df.columns = [c.strip() for c in df.columns]

    records = []
    for row in df.itertuples(index=False, name=None):
        row = dict(zip(df.columns, row))
        title = _clean_str(row.get("title"))
        author = _clean_str(row.get("authors")).replace("/", ", ")
        if not title or not author:
            continue

        isbn = _clean_isbn(row.get("isbn"))
        isbn13 = _clean_isbn(row.get("isbn13"))

        pub_year = None
        pub_date = _clean_str(row.get("publication_date"))
        for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
            try:
                pub_year = _clean_year(datetime.strptime(pub_date, fmt).year)
                break
            except ValueError:
                continue

        records.append({
            "title": title,
            "author": author,
            "isbn": isbn,
            "isbn13": isbn13,
            "publisher": _clean_str(row.get("publisher")),
            "publication_year": pub_year,
            "language": _clean_str(row.get("language_code")).lower(),
            "page_count": _clean_int(row.get("num_pages")),
            "average_rating": _clean_rating(row.get("average_rating")),
            "ratings_count": _clean_int(row.get("ratings_count")),
            "text_reviews_count": _clean_int(row.get("text_reviews_count")),
            "cover_url": "",
            "genre": [],
            "description": "",
            "source": "goodreads",
        })
    return records


def load_bookcrossing() -> list[dict]:
    df = pd.read_csv(
        BOOKCROSSING_CSV, sep=";", quotechar='"', encoding="cp1252",
        on_bad_lines="skip", low_memory=False,
    )

    records = []
    for row in df.itertuples(index=False, name=None):
        row = dict(zip(df.columns, row))
        title = _clean_str(row.get("Book-Title"))
        author = _clean_str(row.get("Book-Author"))
        if not title or not author:
            continue

        cover_url = (
            _clean_str(row.get("Image-URL-L"))
            or _clean_str(row.get("Image-URL-M"))
            or _clean_str(row.get("Image-URL-S"))
        )

        records.append({
            "title": title,
            "author": author,
            "isbn": _clean_isbn(row.get("ISBN")),
            "isbn13": "",
            "publisher": _clean_str(row.get("Publisher")),
            "publication_year": _clean_year(row.get("Year-Of-Publication")),
            "language": "",
            "page_count": 0,
            "average_rating": None,
            "ratings_count": 0,
            "text_reviews_count": 0,
            "cover_url": cover_url,
            "genre": [],
            "description": "",
            "source": "book_crossing",
        })
    return records


def _collapse_editions(key: str, editions: list[dict]) -> dict:
    """Collapses every raw row sharing a title+author key (i.e. every edition
    -- hardcover, paperback, reprint, etc.) into one master book record."""
    goodreads_eds = [r for r in editions if r["source"] == "goodreads"]
    # The richest single edition (highest ratings_count) supplies the
    # numeric/rich fields; Book-Crossing never has these, so only Goodreads
    # editions are candidates.
    primary = max(goodreads_eds, key=lambda r: r["ratings_count"]) if goodreads_eds else editions[0]

    all_isbns = sorted({r["isbn"] for r in editions if r["isbn"]} | {r["isbn13"] for r in editions if r["isbn13"]})
    isbn = next((r["isbn"] for r in editions if r["isbn"]), "")
    isbn13 = next((r["isbn13"] for r in editions if r["isbn13"]), "")
    cover_url = next((r["cover_url"] for r in editions if r["cover_url"]), "")

    valid_years = [r["publication_year"] for r in editions if r["publication_year"]]
    publication_year = min(valid_years) if valid_years else None

    publisher = ""
    if publication_year is not None:
        publisher = next(
            (r["publisher"] for r in editions if r["publication_year"] == publication_year and r["publisher"]), ""
        )
    if not publisher:
        publisher = next((r["publisher"] for r in editions if r["publisher"]), "")

    sources = {r["source"] for r in editions}
    source = "goodreads+book_crossing" if len(sources) > 1 else sources.pop()

    return {
        "id": _make_id(key),
        "title": primary["title"],
        "author": primary["author"],
        "isbn": isbn,
        "isbn13": isbn13,
        "all_isbns": all_isbns,
        "edition_count": len(editions),
        "publisher": publisher,
        "publication_year": publication_year,
        "language": primary["language"],
        "page_count": primary["page_count"],
        "average_rating": primary["average_rating"],
        "ratings_count": primary["ratings_count"],
        "text_reviews_count": primary["text_reviews_count"],
        "cover_url": cover_url,
        "genre": [],
        "description": "",
        "source": source,
    }


def merge(goodreads: list[dict], bookcrossing: list[dict]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for rec in goodreads + bookcrossing:
        key = _dedup_key(rec["title"], rec["author"])
        groups.setdefault(key, []).append(rec)

    return [_collapse_editions(key, editions) for key, editions in groups.items()]


def main():
    goodreads = load_goodreads()
    bookcrossing = load_bookcrossing()
    total_imported = len(goodreads) + len(bookcrossing)

    final_records = merge(goodreads, bookcrossing)
    final_records.sort(key=lambda r: (r["title"].lower(), r["author"].lower()))

    final_count = len(final_records)
    duplicates_removed = total_imported - final_count

    shutil.rmtree(SHARDS_DIR, ignore_errors=True)
    SHARDS_DIR.mkdir(parents=True, exist_ok=True)
    shard_paths = []
    for i in range(0, final_count, SHARD_SIZE):
        chunk = final_records[i:i + SHARD_SIZE]
        shard_name = f"books_part_{i // SHARD_SIZE + 1:03d}.json"
        with open(SHARDS_DIR / shard_name, "w", encoding="utf-8") as f:
            json.dump(chunk, f, ensure_ascii=False, indent=2)
        shard_paths.append(f"shards/{shard_name}")

    manifest = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "total_books_imported": total_imported,
        "duplicates_removed": duplicates_removed,
        "final_book_count": final_count,
        "fields": SCHEMA_FIELDS,
        "shard_size": SHARD_SIZE,
        "shard_count": len(shard_paths),
        "shards": shard_paths,
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("=" * 50)
    print("LoreQ Master Book Database — Build Summary")
    print("=" * 50)
    print(f"Total books imported:  {total_imported:,}")
    print(f"Duplicates removed:    {duplicates_removed:,}")
    print(f"Final book count:      {final_count:,}")
    print(f"Available metadata fields ({len(SCHEMA_FIELDS)}): {', '.join(SCHEMA_FIELDS)}")
    print(f"Shards written:        {len(shard_paths)} -> database/shards/")
    print(f"Manifest:              database/books.json")


if __name__ == "__main__":
    main()
