"""Recommendation engine for the Recommendations page.

Pipeline: build a taste profile from local data (quiz, Reading DNA, library,
wishlist, reading history) -> source candidates from LoreQ's local master
database (database/books.json + database/shards/*.json, 257K+ books) using
cheap already-indexed signals (author affinity + popularity) -> enrich only
that shortlist (logic/enrichment.py, cached permanently per book, one Groq
call ever per book) -> score every candidate into an "AI Match %" -> cache
the merged result for 24 hours (or until the library/quiz/wishlist/dislikes
change, or a manual refresh).

Groq is never asked "what should I recommend" -- book *selection* is a
deterministic local search + scoring formula. Groq only classifies
individual books once each (logic/enrichment.py, permanently cached) and
writes prose (the popup description fallback below). Google Books/Open
Library/Wikipedia are similarly never used for *discovery* here, only to
fill in metadata (covers via logic/cover_cache.py, descriptions via
get_book_summary below) for books the local scoring already selected.
"""

import hashlib
import html
import json
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from difflib import SequenceMatcher

import streamlit as st
from dotenv import load_dotenv
from groq import Groq

from logic import book_db, enrichment, open_library, storage, taste_profile, wikipedia

load_dotenv()

MODEL = "llama-3.3-70b-versatile"
FINGERPRINT_VERSION = 3
DEFAULT_COUNT = 15
CACHE_TTL_HOURS = 24

POOL_MULTIPLIER = 4  # candidate pool = count * POOL_MULTIPLIER, capped at MAX_POOL_SIZE
MAX_POOL_SIZE = 100
PER_AUTHOR_CAP = 5  # at most this many local-DB books per favorite/wishlisted author
ENRICHMENT_WORKERS = 10  # concurrent Groq enrichment calls (cache hits return instantly)

_LENGTH_BANDS = {
    "Quick, easy read": (0, 300),
    "Moderate": (250, 480),
    "Immersive, advanced read": (420, 10_000),
}
_READING_LEVEL_TO_DIFFICULTY = {
    "Quick, easy read": "easy",
    "Moderate": "moderate",
    "Immersive, advanced read": "challenging",
}


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


# ---------------------------------------------------------------------------
# Scoring: Genre 35% / Mood 25% / Reading Difficulty 10% / Popularity 15% / Rating 15%
# ---------------------------------------------------------------------------

def _genre_score(book_genres, profile_genres) -> float:
    if not profile_genres:
        return 0.5
    book_genres_l = [g.lower() for g in (book_genres or [])]
    if not book_genres_l:
        return 0.5
    profile_l = [g.lower() for g in profile_genres]
    # Scored against how much of what the BOOK is matches favorites, not how much
    # of the user's whole favorites list one single book happens to cover — a book
    # tagged only "Sci-Fi" should score near-perfect genre match for a Sci-Fi fan,
    # not get capped at 1/3 just because the user also likes Romance and Mystery.
    matches = sum(1 for bg in book_genres_l if any(pg in bg or bg in pg for pg in profile_l))
    return min(1.0, matches / len(book_genres_l))


def _mood_score(book_mood, book_description, profile_moods, profile_themes) -> float:
    signals = " ".join((profile_moods or []) + (profile_themes or [])).lower().strip()
    haystack = f"{book_mood or ''} {book_description or ''}".lower().strip()
    if not signals or not haystack:
        return 0.5
    return SequenceMatcher(None, signals, haystack[:300]).ratio()


def _difficulty_score(page_count, reading_level, reading_difficulty=None) -> float:
    if not page_count:
        # No page count (true for most Book-Crossing-sourced local books) --
        # fall back to the enriched categorical difficulty if we have one.
        expected = _READING_LEVEL_TO_DIFFICULTY.get(reading_level)
        if reading_difficulty and expected:
            return 1.0 if reading_difficulty == expected else 0.4
        return 0.5
    lo, hi = _LENGTH_BANDS.get(reading_level, (0, 10_000))
    if lo <= page_count <= hi:
        return 1.0
    distance = min(abs(page_count - lo), abs(page_count - hi))
    return max(0.0, 1.0 - distance / 400)


def _popularity_score(ratings_count) -> float:
    if not ratings_count:
        return 0.0
    return min(1.0, math.log10(ratings_count + 1) / 4.0)


def _rating_score(average_rating) -> float:
    if average_rating is None:
        return 0.5
    return max(0.0, min(1.0, average_rating / 5.0))


def compute_ai_match(book: dict, profile: dict) -> int:
    genre = _genre_score(book.get("genre"), profile.get("genres"))
    mood = _mood_score(book.get("mood"), book.get("description"), profile.get("moods"), profile.get("themes"))
    difficulty = _difficulty_score(
        book.get("page_count"), profile.get("readingLevel"), book.get("reading_difficulty")
    )
    popularity = _popularity_score(book.get("ratings_count"))
    rating = _rating_score(book.get("average_rating"))

    combined = 0.35 * genre + 0.25 * mood + 0.10 * difficulty + 0.15 * popularity + 0.15 * rating

    disliked_genres = {g.lower() for g in profile.get("disliked_genres", [])}
    disliked_authors = {a.lower() for a in profile.get("disliked_authors", [])}
    if any(g.lower() in disliked_genres for g in (book.get("genre") or []) if isinstance(book.get("genre"), list)):
        combined *= 0.5
    if (book.get("author") or "").lower() in disliked_authors:
        combined *= 0.3

    combined = max(0.0, min(1.0, combined))
    # The mood/difficulty sub-scores are inherently fuzzy text/number comparisons
    # that rarely hit a clean 1.0 even for a genuinely great match, which would
    # otherwise make every "AI Match %" read as an unimpressively middling number.
    # A gentle sqrt stretch preserves ordering (monotonic) while making a clearly
    # good match actually look like one.
    return round((combined ** 0.6) * 100)


# ---------------------------------------------------------------------------
# Local candidate sourcing -- logic/book_db.py (the local master database) is
# the only source of book *discovery*. Genre/mood/theme data doesn't exist on
# a book until it's enriched, and enrichment is necessarily per-book/on-demand
# (enriching all 257K books upfront is exactly what we're avoiding), so a
# shortlist is built from cheap, already-indexed signals -- author affinity
# and popularity -- and only that shortlist gets enriched.
# ---------------------------------------------------------------------------

def _exclusion_sets(profile: dict) -> tuple:
    owned = {(b["title"].strip().lower(), b["author"].strip().lower()) for b in profile.get("owned_books", [])}
    wishlisted = {
        (e.get("title", "").strip().lower(), e.get("author", "").strip().lower())
        for e in (profile.get("wishlist_entries") or [])
    }
    disliked_titles = profile.get("disliked_titles") or set()
    return owned | wishlisted, disliked_titles


def _build_candidate_pool(profile: dict, avoid_titles: list = None, pool_size: int = MAX_POOL_SIZE) -> list:
    """Returns a list of (book, sourced_via_favorite_author) tuples."""
    exclude_keys, disliked_titles = _exclusion_sets(profile)
    avoid_lower = {t.strip().lower() for t in (avoid_titles or [])}

    def excluded(book: dict) -> bool:
        key = (book["title"].strip().lower(), book["author"].strip().lower())
        if key in exclude_keys or key[0] in disliked_titles:
            return True
        return f"{book['title']} by {book['author']}".strip().lower() in avoid_lower

    seen_ids = set()
    pool = []

    authors = list(dict.fromkeys(
        (profile.get("favoriteAuthors") or [])
        + [e.get("author", "") for e in (profile.get("wishlist_entries") or []) if e.get("author")]
    ))
    for author in authors:
        if not author or len(pool) >= pool_size:
            break
        candidates = sorted(book_db.books_by_author(author), key=lambda b: b.get("ratings_count") or 0, reverse=True)
        added = 0
        for book in candidates:
            if book["id"] in seen_ids or excluded(book):
                continue
            pool.append((book, True))
            seen_ids.add(book["id"])
            added += 1
            if added >= PER_AUTHOR_CAP or len(pool) >= pool_size:
                break

    if len(pool) < pool_size:
        # Backfill with popular books -- also what carries a cold-start reader
        # (no library, no quiz yet) who has no favorite authors at all.
        for book in book_db.top_by_popularity(pool_size * 3):
            if len(pool) >= pool_size:
                break
            if book["id"] in seen_ids or excluded(book):
                continue
            pool.append((book, False))
            seen_ids.add(book["id"])

    return pool[:pool_size]


def _enrich_pool(pool: list) -> list:
    """Enriches a list of (book, via_author) tuples concurrently -- cache
    hits (logic/enrichment.py) return instantly, only genuinely new books
    cost a live Groq call. Returns [(book, via_author, enrichment_or_None)]."""
    if not pool:
        return []
    book_db.ensure_loaded()  # load once synchronously before fanning out threads

    def _fetch(item):
        book, via_author = item
        return book, via_author, enrichment.get_enriched_book(book["id"])

    with ThreadPoolExecutor(max_workers=ENRICHMENT_WORKERS) as executor:
        return list(executor.map(_fetch, pool))


def _shape_candidate(book: dict, enriched: dict | None) -> dict:
    """Shapes a local-DB record (+ its enrichment, if any) into the same
    book-dict shape logic/book_api.py and logic/open_library.py already
    produce, so the existing scoring/UI code works on it unmodified."""
    enriched = enriched or {}
    moods_themes = (enriched.get("moods") or []) + (enriched.get("themes") or [])[:2]
    publication_year = book.get("publication_year")
    return {
        "google_id": book["id"],
        "title": book["title"],
        "author": book["author"],
        "genre": enriched.get("genre") or [],
        "mood": ", ".join(moods_themes),
        "themes": enriched.get("themes") or [],
        "description": "",
        "cover_url": book.get("cover_url", ""),
        "page_count": book.get("page_count", 0),
        "publisher": book.get("publisher", ""),
        "average_rating": book.get("average_rating"),
        "ratings_count": book.get("ratings_count", 0),
        "isbn": book.get("isbn", ""),
        "language": book.get("language", ""),
        "preview_link": "",
        "published_date": str(publication_year) if publication_year else "",
        "reading_difficulty": enriched.get("reading_difficulty"),
        "recommended_for": enriched.get("recommended_for") or [],
    }


def _candidate_reason(book: dict, profile: dict, via_author: bool) -> str:
    """Short deterministic reason string -- real AI-generated "why LoreQ
    recommended this" explanations are a separate, later task."""
    if via_author:
        return f"More from {book['author']}, an author you love"
    profile_genres = [g.lower() for g in (profile.get("genres") or [])]
    for g in book.get("genre") or []:
        if any(pg in g.lower() or g.lower() in pg for pg in profile_genres):
            return f"Matches your love of {g}"
    return "Highly rated by readers with similar taste"


def _source_and_score(profile: dict, count: int, avoid_titles: list = None) -> list:
    pool_size = min(count * POOL_MULTIPLIER, MAX_POOL_SIZE)
    pool = _build_candidate_pool(profile, avoid_titles=avoid_titles, pool_size=pool_size)

    scored = []
    for book, via_author, enriched_data in _enrich_pool(pool):
        shaped = _shape_candidate(book, enriched_data)
        shaped["reason"] = _candidate_reason(shaped, profile, via_author)
        shaped["section"] = "recommended"
        shaped["ai_match"] = compute_ai_match(shaped, profile)
        scored.append(shaped)

    scored.sort(key=lambda b: b["ai_match"], reverse=True)
    return scored[:count]


def compute_fingerprint() -> str:
    books = storage.load_books()
    dna = storage.load_profile().get("reading_dna", {})
    dislikes_count = len(storage.load_dislikes())
    wishlist_items = sorted((w.get("title", ""), w.get("author", "")) for w in storage.load_wishlist())
    payload = {
        "v": FINGERPRINT_VERSION,
        "books": sorted(
            [{"id": b["id"], "status": b["status"], "rating": b.get("rating")} for b in books],
            key=lambda x: x["id"],
        ),
        "dna": dna,
        "dislikes_count": dislikes_count,
        "wishlist": wishlist_items,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _cache_is_fresh(cache: dict, current_fp: str) -> bool:
    if not cache.get("recommendations"):
        return False
    if cache.get("fingerprint") != current_fp:
        return False
    generated_at = cache.get("generated_at")
    if not generated_at:
        return False
    try:
        generated_time = datetime.fromisoformat(generated_at)
    except ValueError:
        return False
    return datetime.now() - generated_time < timedelta(hours=CACHE_TTL_HOURS)


def get_recommendations(force_refresh: bool = False, count: int = DEFAULT_COUNT, avoid_titles: list = None):
    """Returns (recommendations, error_or_None). Always attempts generation,
    even with an empty library/no quiz answers -- falls back to a
    popularity-only candidate pool. Cache is valid for 24h as long as the
    library/quiz/wishlist/dislikes haven't changed.

    `avoid_titles` (previously-shown titles) is only meaningful together with
    `force_refresh=True` -- it's what keeps a manual refresh from resurfacing
    the same picks."""
    cache = storage.load_recommendations_cache()
    current_fp = compute_fingerprint()

    if not force_refresh and _cache_is_fresh(cache, current_fp):
        return cache["recommendations"], None

    profile = taste_profile.build_user_profile()
    result = _source_and_score(profile, count, avoid_titles=avoid_titles)

    if not result:
        error = (
            "Couldn't find new recommendations right now — showing your last saved ones."
            if cache.get("recommendations")
            else "Couldn't generate recommendations right now. Try again in a moment."
        )
        cache["last_error"] = error
        storage.save_recommendations_cache(cache)
        return cache.get("recommendations", []), error

    new_cache = {
        "fingerprint": current_fp,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "recommendations": result,
        "last_error": None,
    }
    storage.save_recommendations_cache(new_cache)
    return result, None


# ---------------------------------------------------------------------------
# "Refine Recommendations" filters.
#
# Overall Score = 40% Quiz Match + 30% Reading DNA + 20% Selected Filters + 10% Popularity
#
# This is a separate weighted formula from `compute_ai_match` above (which
# still drives the unfiltered hero/default ranking) rather than a rewrite of
# it — Quiz/DNA/Filters/Popularity need to be visible as independent terms
# here so a Genre filter can redirect results (e.g. toward Fantasy) even when
# the quiz profile leans Mystery/Thriller, which a single blended score can't
# express.
# ---------------------------------------------------------------------------

FILTER_GENRE_OPTIONS = [
    "Mystery", "Thriller", "Romance", "Fantasy", "Sci-Fi", "Historical Fiction",
    "Horror", "Literary Fiction", "Young Adult", "Contemporary", "Dark Academia",
    "Classics", "Dystopian",
]
FILTER_MOOD_OPTIONS = [
    "Dark", "Cozy", "Emotional", "Fast-paced", "Slow Burn", "Suspenseful",
    "Funny", "Heartwarming", "Sad", "Inspirational", "Thought Provoking",
]
FILTER_THEME_OPTIONS = [
    "Found Family", "Enemies to Lovers", "Survival", "Magic", "Space", "Crime",
    "Murder Mystery", "Revenge", "Politics", "Time Travel", "Friendship",
    "Coming of Age", "Mental Health",
]

def _book_text_blob(book: dict) -> str:
    genre = book.get("genre") or []
    if isinstance(genre, str):
        genre = [genre]
    themes = book.get("themes") or []
    parts = [
        " ".join(genre), " ".join(themes), str(book.get("mood") or ""),
        str(book.get("description") or ""), str(book.get("reason") or ""),
    ]
    return " ".join(parts).lower()


def _quiz_match_score(book: dict, profile: dict) -> float:
    """Genre + mood alignment with what the reader told the quiz they like."""
    return 0.6 * _genre_score(book.get("genre"), profile.get("genres")) + 0.4 * _mood_score(
        book.get("mood"), book.get("description"), profile.get("moods"), profile.get("themes")
    )


def _theme_match_score(book: dict, profile: dict) -> float:
    themes = profile.get("themes") or []
    if not themes:
        return 0.5
    blob = _book_text_blob(book)
    hits = sum(1 for t in themes if t.lower() in blob)
    return min(1.0, hits / len(themes)) if hits else 0.3


def _dna_match_score(book: dict, profile: dict) -> float:
    """Reading DNA: favorite themes + preferred length/pacing, independent of
    the quiz's genre/mood answers."""
    return 0.6 * _theme_match_score(book, profile) + 0.4 * _difficulty_score(
        book.get("page_count"), profile.get("readingLevel"), book.get("reading_difficulty")
    )


def _category_filter_score(selected: list, blob: str) -> float:
    if not selected:
        return None
    hits = sum(1 for s in selected if s.lower() in blob)
    return hits / len(selected)


def _filters_match_score(book: dict, filters: dict) -> float:
    """Soft average across whichever filter categories are actually in use —
    unlike a strict AND, one category with no literal text match doesn't
    drag the whole score to zero. Neutral 1.0 when no filters are selected."""
    blob = _book_text_blob(book)
    scores = [
        s for s in (
            _category_filter_score(filters.get("genres"), blob),
            _category_filter_score(filters.get("moods"), blob),
            _category_filter_score(filters.get("themes"), blob),
        )
        if s is not None
    ]
    return sum(scores) / len(scores) if scores else 1.0


def _passes_filters(book: dict, filters: dict) -> bool:
    """Hard filter: a book must match at least one selected term in EVERY
    filter category that has a selection (AND across genres/moods/themes,
    OR within a category -- "Dark Romance" means Genre=Romance AND
    Mood=Dark, not either/or). No filters selected -> everything passes."""
    blob = _book_text_blob(book)
    for key in ("genres", "moods", "themes"):
        selected = filters.get(key) or []
        if selected and not any(s.lower() in blob for s in selected):
            return False
    return True


def score_overall(book: dict, profile: dict, filters: dict) -> int:
    quiz = _quiz_match_score(book, profile)
    dna = _dna_match_score(book, profile)
    filt = _filters_match_score(book, filters)
    pop = _popularity_score(book.get("ratings_count"))
    overall = 0.40 * quiz + 0.30 * dna + 0.20 * filt + 0.10 * pop
    return round(max(0.0, min(1.0, overall)) * 100)


def _score_and_sort(books: list, profile: dict, filters: dict) -> list:
    scored = []
    for book in books:
        merged = dict(book)
        merged["ai_match"] = score_overall(book, profile, filters)
        scored.append(merged)
    scored.sort(key=lambda b: b["ai_match"], reverse=True)
    return scored


def rank_with_filters(batch: list, profile: dict, filters: dict, target_count: int = 18) -> list:
    """Re-ranks `batch` (which by this point already includes any freshly
    sourced filter candidates — see `source_filter_candidates`) by the
    Quiz/DNA/Filters/Popularity formula above. No network calls.

    Selected Genre/Mood/Theme filters are a hard constraint: anything that
    doesn't match every selected category (`_passes_filters`) is dropped
    outright, never padded back in to reach `target_count` — a short or
    empty grid is correct when too few real matches exist; showing
    off-filter books to fill space is not (see `pages/0_Recommendations.py`'s
    "No books match your filters yet" fallback for the empty case)."""
    if not any(filters.values()):
        return _score_and_sort(batch, profile, filters)[:target_count]

    matching = [b for b in batch if _passes_filters(b, filters)]
    return _score_and_sort(matching, profile, filters)[:target_count]


FILTER_SEARCH_TIERS = [50, 100, 200, 500]


def source_filter_candidates(batch: list, profile: dict, filters: dict, needed: int, exclude_ids: set = None) -> list:
    """Fetches fresh candidates matching the selected genre/mood/theme
    filters from the local master database (logic/book_db.py) -- the local
    database is the only source of book discovery, the same as the main
    recommendation pipeline, rather than hitting external APIs.

    Genre/Mood/Theme are a hard filter (`_passes_filters`) -- a book that
    doesn't genuinely match is never returned, even to fill out `needed`.
    Instead of pulling one fixed-size pool, this searches progressively
    deeper popularity tiers (FILTER_SEARCH_TIERS) until either `needed`
    genuine matches are found or the search limit is reached, only
    enriching each book once regardless of how many tiers it takes.

    Called on every Apply Filters click when any filter is set (see
    `rank_with_filters`'s docstring for why: the cached batch was built from
    the quiz/DNA profile alone and can easily contain zero books in a newly
    selected genre).

    `exclude_ids` lets the caller keep excluding books already shown earlier
    in the session (e.g. from a previous Apply Filters or Refresh), so
    re-applying filters doesn't keep resurfacing the same picks."""
    if needed <= 0:
        return []
    existing_ids = {b["google_id"] for b in batch} | (exclude_ids or set())
    existing_keys = {(b["title"].strip().lower(), b["author"].strip().lower()) for b in batch}

    found = []
    found_ids = set()
    offset = 0
    for tier_limit in FILTER_SEARCH_TIERS:
        new_slice_size = tier_limit - offset
        if new_slice_size <= 0:
            continue

        pool = []
        for book in book_db.top_by_popularity(new_slice_size, offset=offset):
            if book["id"] in existing_ids or book["id"] in found_ids:
                continue
            key = (book["title"].strip().lower(), book["author"].strip().lower())
            if key in existing_keys:
                continue
            pool.append((book, False))
        offset = tier_limit

        for book, _via_author, enriched_data in _enrich_pool(pool):
            if enriched_data is None:
                continue
            shaped = _shape_candidate(book, enriched_data)
            if not _passes_filters(shaped, filters):
                continue
            shaped["reason"] = "Matches your selected filters"
            shaped["section"] = "recommended"
            shaped["ai_match"] = score_overall(shaped, profile, filters)
            found.append(shaped)
            found_ids.add(book["id"])
            if len(found) >= needed:
                return found

    return found


# ---------------------------------------------------------------------------
# Popup blurb — Google Books' own description first, then Open Library, then
# a conservative AI-generated fallback only when neither source has any text
# at all. Never invents specific plot details it can't verify.
# ---------------------------------------------------------------------------

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def _clean_description(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _limit_sentences(text: str, max_count: int = 5) -> str:
    sentences = [s.strip() for s in _SENTENCE_SPLIT.split(text) if s.strip()]
    return " ".join(sentences[:max_count])


def reading_length_label(page_count) -> str:
    if not page_count:
        return "Length unknown"
    for label, (lo, hi) in _LENGTH_BANDS.items():
        if lo <= page_count <= hi:
            return f"{page_count} pages · {label}"
    return f"{page_count} pages"


@st.cache_data(show_spinner=False, max_entries=500)
def _ai_fallback_summary(title: str, author: str, genre: str) -> str:
    """Last resort when no real metadata description exists anywhere. Stays
    deliberately generic about tone/appeal rather than inventing plot
    specifics we have no source for."""
    client = _client()
    if client is None:
        return ""
    prompt = (
        f'Write a 2-3 sentence, spoiler-free blurb for the book "{title}" by {author}'
        f"{f' (genre: {genre})' if genre else ''}. "
        "Do not invent specific plot events, character names, or twists you cannot verify — "
        "describe its general tone, appeal, and what kind of reader would enjoy it instead."
    )
    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0.4,
            max_tokens=200,
            messages=[{"role": "user", "content": prompt}],
        )
        return (response.choices[0].message.content or "").strip()
    except Exception:
        return ""


@st.cache_data(show_spinner=False, max_entries=500)
def get_book_summary(title: str, author: str, description: str, genre: str) -> tuple:
    """Returns (summary_text, source) — source is 'google', 'open_library',
    'wikipedia', 'ai', or 'none'. Cached per book so repeat popup opens are
    instant. Wikipedia isn't a book catalog, so it only appears here as a
    third-tier description fallback, never as a discovery/search source."""
    google_desc = _clean_description(description)
    if google_desc:
        return _limit_sentences(google_desc), "google"

    ol_desc = _clean_description(open_library.get_description(title, author))
    if ol_desc:
        return _limit_sentences(ol_desc), "open_library"

    wiki_desc = _clean_description(wikipedia.get_description(title, author))
    if wiki_desc:
        return _limit_sentences(wiki_desc), "wikipedia"

    ai_desc = _ai_fallback_summary(title, author, genre)
    if ai_desc:
        return ai_desc, "ai"

    return "", "none"
