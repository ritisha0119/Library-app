"""Searches Google Books for an AI-identified (title, author) guess and ranks the
results by similarity — so a bad OCR read can't surface a completely unrelated book
(e.g. a law reference book matching misread fantasy-author text).

Search strategy (tried in order, stopping early once enough strong matches are found):
1. intitle:<title> inauthor:<author>   — most precise
2. intitle:<title>                     — title only
3. inauthor:<author>                   — author only
4. intitle:<first two words of title>  — partial title
5. "<title> <author>" as free text     — closest-spelling / last resort

Every result across all attempts is scored by text similarity against the guess and
merged into one ranked list; anything too dissimilar to be plausibly related is
dropped entirely rather than shown.
"""

from difflib import SequenceMatcher

from logic import book_api, open_library

MIN_SIMILARITY = 0.30
STRONG_MATCH = 0.55


def _similarity(a: str, b: str) -> float:
    a, b = (a or "").lower().strip(), (b or "").lower().strip()
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def _score(title: str, author: str, result: dict) -> float:
    title_sim = _similarity(title, result.get("title", ""))
    if author:
        author_sim = _similarity(author, result.get("author", ""))
        return 0.6 * title_sim + 0.4 * author_sim
    return title_sim


def _build_attempts(title: str, author: str):
    title = (title or "").strip()
    author = (author or "").strip()
    attempts = []

    if title and author:
        attempts.append(f"intitle:{title} inauthor:{author}")
    if title:
        attempts.append(f"intitle:{title}")
    if author:
        attempts.append(f"inauthor:{author}")
    words = title.split()
    if len(words) > 2:
        attempts.append(f"intitle:{' '.join(words[:2])}")
    if title or author:
        attempts.append(f"{title} {author}".strip())

    return attempts


def find_matches(title: str, author: str, limit: int = 5, min_similarity: float = MIN_SIMILARITY):
    """Returns up to `limit` (book_dict, similarity_0_to_1) pairs, best first."""
    if not title and not author:
        return []

    seen_ids = set()
    scored = []

    for query in _build_attempts(title, author):
        for r in book_api.search_books(query, max_results=10):
            gid = r.get("google_id")
            if not gid or gid in seen_ids:
                continue
            seen_ids.add(gid)
            scored.append((r, _score(title, author, r)))

        strong_matches = [pair for pair in scored if pair[1] >= STRONG_MATCH]
        if len(strong_matches) >= limit:
            break

    scored = [pair for pair in scored if pair[1] >= min_similarity]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored[:limit]


def find_best_match_with_fallback(title: str, author: str, min_similarity: float = STRONG_MATCH):
    """Google Books first; if nothing resolves, try Open Library. Returns a single
    (book_dict, similarity) pair, or None. Used by the recommendation engine, which
    needs "Google Books, then Open Library" ordering rather than the Scanner's
    Google-Books-only fuzzy search above.

    Defaults to the stricter STRONG_MATCH threshold (not Scanner's looser
    MIN_SIMILARITY) because the recommendation engine feeds in clean AI-generated
    titles/authors rather than noisy OCR text, so a weak fuzzy match here almost
    always means "wrong book" rather than "right book, garbled spelling" — a loose
    threshold let unrelated near-empty-metadata results (e.g. blank author) sneak in
    and rank artificially high once the AI Match formula's missing-data defaults kicked in."""
    matches = find_matches(title, author, limit=1, min_similarity=min_similarity)
    if matches:
        return matches[0]

    query = f"{title} {author}".strip()
    for result in open_library.search_books(query, max_results=5):
        score = _score(title, author, result)
        if score >= min_similarity:
            return (result, score)
    return None
