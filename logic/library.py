"""CRUD operations for the user's digital library."""

import uuid
from datetime import date

from logic import storage

STATUSES = ["want_to_read", "currently_reading", "read"]


def get_all_books():
    return storage.load_books()


def get_books_by_status(status: str):
    return [b for b in storage.load_books() if b["status"] == status]


def add_book(book_data: dict, status: str = "want_to_read"):
    """Adds a book to the library. Returns (book, created) — created is False if a
    book with the same title+author already exists (avoids duplicates)."""
    books = storage.load_books()

    title = book_data.get("title", "Untitled")
    author = book_data.get("author", "Unknown")
    for b in books:
        if b["title"].lower() == title.lower() and b["author"].lower() == author.lower():
            return b, False

    new_book = {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "author": author,
        "genre": book_data.get("genre", []),
        "cover_url": book_data.get("cover_url", ""),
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
