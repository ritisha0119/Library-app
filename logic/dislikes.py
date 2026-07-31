"""Persists 'Not Interested' clicks on the Recommendations page.

Once a book is marked Not Interested, it's removed from view immediately and its
title/author/genre feed into future recommendation generation so similar books
stop showing up too.
"""

from datetime import date

from logic import storage


def _key(title: str, author: str):
    return (title.strip().lower(), author.strip().lower())


def list_dislikes():
    return storage.load_dislikes()


def is_disliked(title: str, author: str) -> bool:
    target = _key(title, author)
    return any(_key(d["title"], d["author"]) == target for d in storage.load_dislikes())


def add_dislike(book: dict) -> None:
    items = storage.load_dislikes()
    target = _key(book.get("title", ""), book.get("author", ""))
    if any(_key(d["title"], d["author"]) == target for d in items):
        return
    items.append({
        "title": book.get("title", "Untitled"),
        "author": book.get("author", "Unknown"),
        "genre": book.get("genre", []),
        "disliked_at": date.today().isoformat(),
    })
    storage.save_dislikes(items)


def disliked_genres(limit: int = 8):
    counts = {}
    for d in storage.load_dislikes():
        for g in d.get("genre") or []:
            counts[g] = counts.get(g, 0) + 1
    return sorted(counts, key=counts.get, reverse=True)[:limit]


def disliked_authors(limit: int = 8):
    seen = []
    for d in storage.load_dislikes():
        author = d.get("author")
        if author and author not in seen:
            seen.append(author)
    return seen[:limit]


def disliked_titles():
    return {d["title"].strip().lower() for d in storage.load_dislikes()}
