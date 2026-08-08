"""CRUD operations for the user's digital library -- the single shared
service every page (Home, Recommendations, Reading Journey, LQ Music) reads
and writes through, backed by data/books.json via logic/storage.py."""

import uuid
from datetime import date

from logic import storage

STATUSES = ["want_to_read", "currently_reading", "read"]
STATUS_DISPLAY_ORDER = ["currently_reading", "want_to_read", "read"]  # Home's grid grouping order


def get_all_books():
    return storage.load_books()


def get_books_by_status(status: str):
    return [b for b in storage.load_books() if b["status"] == status]


def get_library_sorted():
    """Books grouped by status (Currently Reading, then Wishlist, then Read),
    newest-added first within each group. Recomputed fresh on every call
    (storage always reads from disk) so it stays correct across any
    add/remove/status-change without separate state to keep in sync."""
    books = sorted(storage.load_books(), key=lambda b: b.get("date_added", ""), reverse=True)
    rank = {status: i for i, status in enumerate(STATUS_DISPLAY_ORDER)}
    return sorted(books, key=lambda b: rank.get(b["status"], len(rank)))


def is_in_library(title: str, author: str) -> bool:
    t, a = title.strip().lower(), author.strip().lower()
    return any(b["title"].strip().lower() == t and b["author"].strip().lower() == a for b in storage.load_books())


def get_book(book_id: str) -> dict | None:
    return next((b for b in storage.load_books() if b["id"] == book_id), None)


def set_status(book_id: str, status: str) -> dict | None:
    assert status in STATUSES, f"unknown status: {status!r}"
    return update_book(book_id, status=status)


def add_book(book_data: dict, status: str = "read"):
    """Adds a book to the library. Returns (book, created) — created is False
    if a duplicate already exists. Dedup prefers matching on the originating
    source id (Google Books id / local-DB id, when the caller has one) since
    two editions of the same title/author can legitimately differ, and a
    matching source id is a stronger duplicate signal than a fuzzy text
    match; falls back to title+author (case-insensitive) when no source id
    is available on either side, preserving today's behavior for manual/
    legacy entries that don't carry one."""
    books = storage.load_books()

    source_id = book_data.get("google_id") or ""
    title = book_data.get("title", "Untitled")
    author = book_data.get("author", "Unknown")
    for b in books:
        if source_id and b.get("source_id") == source_id:
            return b, False
        if b["title"].lower() == title.lower() and b["author"].lower() == author.lower():
            return b, False

    new_book = {
        "id": str(uuid.uuid4())[:8],
        "source_id": source_id,
        "title": title,
        "author": author,
        "genre": book_data.get("genre", []),
        "cover_url": book_data.get("cover_url", ""),
        "isbn": book_data.get("isbn", ""),
        "description": book_data.get("description", ""),
        "status": status,
        "rating": None,
        "progress_pages": 0,
        "total_pages": book_data.get("page_count", 0) or 0,
        "date_added": date.today().isoformat(),
    }
    books.append(new_book)
    storage.save_books(books)
    return new_book, True


def update_book(book_id: str, **fields):
    books = storage.load_books()
    for b in books:
        if b["id"] == book_id:
            b.update(fields)
            storage.save_books(books)
            return b
    return None


def delete_book(book_id: str) -> None:
    books = storage.load_books()
    books = [b for b in books if b["id"] != book_id]
    storage.save_books(books)


def migrate_wishlist_once() -> None:
    """One-time: folds the retired data/wishlist.json bookmark store into the
    library as want_to_read ("Wishlist") books, then removes the old file.
    Idempotent -- a no-op on every boot after the first, since it only acts
    when the file still exists. Reads the raw path directly (not through
    storage.load_wishlist, which is being removed alongside wishlist.py) so
    this has no dependency on either surviving."""
    import json

    wishlist_path = storage.DATA_DIR / "wishlist.json"
    if not wishlist_path.exists():
        return
    try:
        items = json.loads(wishlist_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        items = []
    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict) and item.get("title") and item.get("author"):
                add_book(item, status="want_to_read")
    wishlist_path.unlink(missing_ok=True)
