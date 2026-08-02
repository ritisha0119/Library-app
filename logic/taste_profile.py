"""Builds a reader taste profile from local data — no network calls.

Works even with an empty library: if the user hasn't added any books yet, the
profile is built entirely from their onboarding quiz answers so recommendations
never depend on having a library first.

This app never explicitly asks "who are your favorite authors?" or "what do you
dislike?" so those signals are derived from what we already have: the quiz and
the ratings/dislikes the user has given.
"""

from logic import dislikes, storage

RECENT_COUNT = 5
LIKED_RATING_THRESHOLD = 4
DISLIKED_RATING_THRESHOLD = 2

_LENGTH_TO_READING_LEVEL = {
    "Short": "Quick, easy read",
    "Medium": "Moderate",
    "Long": "Immersive, advanced read",
}


def _rated_books(books, predicate):
    return [b for b in books if b.get("rating") is not None and predicate(b["rating"])]


def _count_values(books, field) -> dict:
    counts = {}
    for b in books:
        values = b.get(field) or []
        if isinstance(values, str):
            values = [values]
        for v in values:
            if v:
                counts[v] = counts.get(v, 0) + 1
    return counts


def _top_authors(books, limit=5):
    counts = {}
    for b in books:
        author = b.get("author")
        if author:
            counts[author] = counts.get(author, 0) + 1
    return sorted(counts, key=counts.get, reverse=True)[:limit]


def build_user_profile() -> dict:
    books = storage.load_books()
    profile = storage.load_profile()
    dna = profile.get("reading_dna", {})

    liked_books = _rated_books(books, lambda r: r >= LIKED_RATING_THRESHOLD)
    disliked_books = _rated_books(books, lambda r: r <= DISLIKED_RATING_THRESHOLD)

    quiz_genres = dna.get("primary_genres", [])
    liked_genres = list(_count_values(liked_books, "genre").keys())
    genres = list(dict.fromkeys(quiz_genres + liked_genres))  # dedupe, keep order

    quiz_answers = profile.get("quiz_answers", {})
    moods = []
    if quiz_answers.get("mood"):
        moods.append(quiz_answers["mood"])
    if dna.get("emotional_depth"):
        moods.append(f"{dna['emotional_depth']} emotional depth")
    moods = list(dict.fromkeys(moods))

    # Onboarding Q4 picks -- the reader's explicit favorite books, the
    # strongest personalization signal per the recommendation-priority
    # ordering. `favorite_books_enriched` is resolved once at onboarding
    # completion (logic/enrichment.py's resolve_favorite_books) and stored
    # alongside the raw picks -- pure reads here, no network call, keeping
    # this module's "no network calls" contract true.
    favorite_books = dna.get("favorite_books", [])
    favorite_books_enriched = dna.get("favorite_books_enriched", [])
    favorite_book_authors = list(dict.fromkeys(
        fb["author"] for fb in favorite_books if fb.get("author")
    ))

    favorite_authors = _top_authors(liked_books)
    themes = dna.get("favorite_themes", [])
    reading_level = _LENGTH_TO_READING_LEVEL.get(dna.get("book_length", ""), "")
    pacing = dna.get("preferred_pace", "")

    disliked_genre_list = list(dict.fromkeys(list(_count_values(disliked_books, "genre").keys()) + dislikes.disliked_genres()))
    disliked_author_list = list(dict.fromkeys(_top_authors(disliked_books) + dislikes.disliked_authors()))

    recent_books = sorted(books, key=lambda b: b.get("date_added", ""), reverse=True)[:RECENT_COUNT]

    return {
        # Spec-shaped profile
        "genres": genres,
        "moods": moods,
        "favoriteAuthors": favorite_authors,
        "readingLevel": reading_level,
        "pacing": pacing,
        "themes": themes,
        "favorite_books": favorite_books,
        "favorite_books_enriched": favorite_books_enriched,
        "favorite_book_authors": favorite_book_authors,
        # Extra signal the recommendation engine also needs
        "reader_type": dna.get("reader_type", ""),
        "has_quiz_preferences": bool(quiz_genres),
        "has_library": bool(books),
        "disliked_genres": disliked_genre_list,
        "disliked_authors": disliked_author_list,
        "disliked_titles": dislikes.disliked_titles(),
        "recently_added": [f"{b['title']} by {b['author']}" for b in recent_books],
        "reading_history": [f"{b['title']} by {b['author']}" for b in books if b["status"] == "read"],
        "wishlist": [f"{b['title']} by {b['author']}" for b in books if b["status"] == "want_to_read"],
        "owned_books": [{"title": b["title"], "author": b["author"]} for b in books],
        # Wishlist is now just the library's want_to_read status -- the
        # separate logic/wishlist.py bookmark store was retired and
        # one-time-migrated into the library (see
        # logic/library.py::migrate_wishlist_once). Kept as its own field
        # (not folded into owned_books) because recommendation_engine.py's
        # _build_candidate_pool() also mines author affinity from it
        # specifically.
        "wishlist_entries": [{"title": b["title"], "author": b["author"]} for b in books if b["status"] == "want_to_read"],
    }
