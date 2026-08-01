"""Shared read access to LoreQ's local master book database
(database/books.json manifest + database/shards/*.json, 257K+ books).

Loaded once per process and kept in memory (a Streamlit server process stays
alive across reruns, so this is a one-time cost, not a per-request one) --
every other module that needs to look up local books (logic/enrichment.py,
logic/recommendation_engine.py) goes through this instead of each keeping
its own copy of the index.
"""

import json
import math
from pathlib import Path

DATABASE_DIR = Path(__file__).resolve().parent.parent / "database"
MANIFEST_PATH = DATABASE_DIR / "books.json"

_by_id: dict | None = None
_by_author: dict | None = None
_by_popularity: list | None = None
_by_title_author: dict | None = None


def _popularity(book: dict) -> float:
    ratings_count = book.get("ratings_count") or 0
    average_rating = book.get("average_rating") or 0
    return math.log10(ratings_count + 1) * max(average_rating, 0.1)


def ensure_loaded() -> None:
    """Scans every shard once and builds the id/author/popularity indexes.
    Safe to call repeatedly -- a no-op once already loaded."""
    global _by_id, _by_author, _by_popularity, _by_title_author
    if _by_id is not None:
        return

    with open(MANIFEST_PATH, encoding="utf-8") as f:
        manifest = json.load(f)

    by_id = {}
    by_author = {}
    by_title_author = {}
    for shard_path in manifest["shards"]:
        with open(DATABASE_DIR / shard_path, encoding="utf-8") as f:
            for record in json.load(f):
                by_id[record["id"]] = record
                author_key = record["author"].strip().lower()
                by_author.setdefault(author_key, []).append(record["id"])
                title_author_key = (record["title"].strip().lower(), author_key)
                by_title_author[title_author_key] = record["id"]

    _by_id = by_id
    _by_author = by_author
    _by_popularity = sorted(by_id.values(), key=_popularity, reverse=True)
    _by_title_author = by_title_author


def get_book_by_id(book_id: str) -> dict | None:
    ensure_loaded()
    return _by_id.get(book_id)


def books_by_author(author: str) -> list:
    """Exact (case-insensitive) author match -- local DB author strings are
    already normalized/deduped by the build script, so this is precise
    without needing fuzzy matching."""
    ensure_loaded()
    ids = _by_author.get(author.strip().lower(), [])
    return [_by_id[i] for i in ids]


def top_by_popularity(limit: int, offset: int = 0) -> list:
    """Books ranked by log(ratings_count+1) * average_rating, highest first."""
    ensure_loaded()
    return _by_popularity[offset:offset + limit]


def get_id_by_title_author(title: str, author: str) -> str | None:
    """Exact (case-insensitive) title+author match against the local
    corpus -- lets a book resolved via an external API (Google Books/Open
    Library) be checked for local enrichment data (genre/themes/mood/etc.)
    without a second fuzzy-matching pass."""
    ensure_loaded()
    return _by_title_author.get((title.strip().lower(), author.strip().lower()))
