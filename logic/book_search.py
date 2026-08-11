"""Shared book search -- the single search implementation used everywhere a
user types a book title/author to find (not discover) a book: onboarding's
Q4 picker, the Recommendations page's search bar, and (future) library
search/autocomplete.

Google Books is the primary provider, per spec. Plain single-strategy
Google Books search is unreliable for short/common-word titles -- confirmed
live: `q=Verity` never returns Colleen Hoover's *Verity* in the top 40
results under any query strategy, because the book genuinely isn't ranked
into Google's own response, not because of anything a re-ranker on our side
could fix. So: two Google Books query strategies are merged and re-ranked
by exact-match/similarity, and only when that combined result is still low-
confidence does one supplementary Open Library call get folded in -- a
narrow, confidence-gated fallback, not a replacement for Google Books as
the default path.

Recommendations are NOT sourced from this module -- search only ever
finds books for the user to view/select; discovery stays on LoreQ's own
local database (logic/book_db.py + logic/recommendation_engine.py).
"""

import re
from difflib import SequenceMatcher

import streamlit as st

from logic import book_api, open_library

# st.session_state, not a module global -- see logic/book_api.py's
# _LAST_ERROR_KEY comment for why.
_LAST_ERROR_KEY = "book_search_last_error"

_STRATEGY_A_BONUS = 0.15
_CONFIDENCE_THRESHOLD = 0.6
_MIN_DISTINCT_TITLES = 5


def get_last_error():
    return st.session_state.get(_LAST_ERROR_KEY)


def _normalize(text: str) -> str:
    text = (text or "").strip().lower()
    return re.sub(r"[^a-z0-9 ]", "", text)


def _score(query_norm: str, result: dict, strategy_bonus: float) -> float:
    title_norm = _normalize(result.get("title", ""))
    if not title_norm or not query_norm:
        return 0.0
    if title_norm == query_norm:
        return 1.0
    ratio = SequenceMatcher(None, query_norm, title_norm).ratio()
    return min(1.0, ratio + strategy_bonus)


def _merge(existing: list, new: list, strategy_bonus: float, query_norm: str, seen_ids: set) -> None:
    for r in new:
        gid = r.get("google_id")
        if not gid or gid in seen_ids:
            continue
        seen_ids.add(gid)
        r["_score"] = _score(query_norm, r, strategy_bonus)
        existing.append(r)


def search_books(query: str, max_results: int = 12) -> list:
    """Returns up to `max_results` book dicts (same shape as
    logic/book_api.py's: google_id/title/author/cover_url/genre/isbn/...),
    best match first."""
    st.session_state[_LAST_ERROR_KEY] = None

    query = (query or "").strip()
    if not query:
        return []
    query_norm = _normalize(query)

    results = []
    seen_ids = set()

    strategy_a = book_api.search_books(f'intitle:"{query}"', max_results=max_results)
    _merge(results, strategy_a, _STRATEGY_A_BONUS, query_norm, seen_ids)

    strategy_b = book_api.search_books(query, max_results=max_results)
    _merge(results, strategy_b, 0.0, query_norm, seen_ids)

    if not results:
        st.session_state[_LAST_ERROR_KEY] = book_api.get_last_error()

    results.sort(key=lambda r: (r["_score"], r.get("ratings_count") or 0), reverse=True)
    distinct_titles = {_normalize(r.get("title", "")) for r in results}
    best_score = results[0]["_score"] if results else 0.0

    if best_score < _CONFIDENCE_THRESHOLD or len(distinct_titles) < _MIN_DISTINCT_TITLES:
        ol_results = open_library.search_books(query, max_results=max_results)
        seen_keys = {(_normalize(r.get("title", "")), _normalize(r.get("author", ""))) for r in results}
        for r in ol_results:
            key = (_normalize(r.get("title", "")), _normalize(r.get("author", "")))
            if key in seen_keys or r.get("google_id") in seen_ids:
                continue
            seen_keys.add(key)
            r["_score"] = _score(query_norm, r, 0.0)
            results.append(r)
        results.sort(key=lambda r: (r["_score"], r.get("ratings_count") or 0), reverse=True)
        if not results and not st.session_state.get(_LAST_ERROR_KEY):
            st.session_state[_LAST_ERROR_KEY] = open_library.get_last_error()

    for r in results:
        r.pop("_score", None)
    return results[:max_results]
