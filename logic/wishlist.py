"""A lightweight bookmark list, separate from the Library.

"Add to Library" and "Wishlist" are two different actions on the Recommendations
page: Add to Library formally tracks a book (want_to_read/reading/read, progress,
rating). Wishlist is just "I might want this later" — a bookmark that doesn't
touch the Library at all. Kept as its own small store rather than reusing the
Library's want_to_read status, since the two are meant to be independent here.
"""

from datetime import date

from logic import storage


def _key(title: str, author: str):
    return (title.strip().lower(), author.strip().lower())


def list_wishlist():
    return storage.load_wishlist()


def is_wishlisted(title: str, author: str) -> bool:
    target = _key(title, author)
    return any(_key(w["title"], w["author"]) == target for w in storage.load_wishlist())


def add_to_wishlist(book: dict):
    items = storage.load_wishlist()
    target = _key(book.get("title", ""), book.get("author", ""))
    if any(_key(w["title"], w["author"]) == target for w in items):
        return False
    items.append({
        "title": book.get("title", "Untitled"),
        "author": book.get("author", "Unknown"),
        "cover_url": book.get("cover_url", ""),
        "genre": book.get("genre", []),
        "date_added": date.today().isoformat(),
    })
    storage.save_wishlist(items)
    return True


def remove_from_wishlist(title: str, author: str) -> None:
    target = _key(title, author)
    items = [w for w in storage.load_wishlist() if _key(w["title"], w["author"]) != target]
    storage.save_wishlist(items)
