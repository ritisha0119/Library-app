"""Wrapper around the free, no-key Open Library search API.

Used as a fallback when Google Books doesn't resolve a recommended title —
Open Library's catalog sometimes has books Google Books' free tier misses.
"""

import requests
import streamlit as st

SEARCH_URL = "https://openlibrary.org/search.json"

# st.session_state, not a module global -- see logic/book_api.py's
# _LAST_ERROR_KEY comment for why a module-level global would leak one
# concurrent user's error state into another's under Streamlit's
# one-process-many-sessions threading model.
_LAST_ERROR_KEY = "open_library_last_error"


def get_last_error():
    return st.session_state.get(_LAST_ERROR_KEY)


def _cover_url(cover_id):
    return f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else ""


def search_books(query: str, max_results: int = 5):
    st.session_state[_LAST_ERROR_KEY] = None

    if not query or not query.strip():
        return []

    params = {"q": query.strip(), "limit": max_results}
    try:
        resp = requests.get(SEARCH_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Couldn't reach Open Library: {exc}"
        return []
    except ValueError as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Open Library returned an unexpected response: {exc}"
        return []

    results = []
    for doc in data.get("docs", []):
        results.append({
            "google_id": f"ol:{doc.get('key', '')}",  # not a real Google Books id — kept unique/prefixed
            "title": doc.get("title", "Unknown title"),
            "subtitle": "",
            "author": ", ".join(doc.get("author_name", ["Unknown author"])),
            "genre": doc.get("subject", [])[:5],
            "description": "",
            "cover_url": _cover_url(doc.get("cover_i")),
            "page_count": doc.get("number_of_pages_median", 0) or 0,
            "publisher": ", ".join(doc.get("publisher", [])[:1]),
            "average_rating": doc.get("ratings_average"),
            "ratings_count": doc.get("ratings_count", 0) or 0,
            "isbn": (doc.get("isbn") or [""])[0],
            "language": (doc.get("language") or [""])[0],
            "preview_link": f"https://openlibrary.org{doc.get('key', '')}" if doc.get("key") else "",
            "published_date": str(doc.get("first_publish_year", "")),
        })
    return results


def get_description(title: str, author: str) -> str:
    """Looks up a work on Open Library and returns its description, if any.
    Used as the second-choice blurb source when Google Books has none —
    search.json (used above) doesn't include descriptions, so this needs a
    separate lookup against the matched work's detail endpoint."""
    query = f"{title} {author}".strip()
    if not query:
        return ""

    try:
        resp = requests.get(SEARCH_URL, params={"q": query, "limit": 1}, timeout=10)
        resp.raise_for_status()
        docs = resp.json().get("docs", [])
    except (requests.RequestException, ValueError):
        return ""

    key = docs[0].get("key") if docs else None
    if not key:
        return ""

    try:
        work_resp = requests.get(f"https://openlibrary.org{key}.json", timeout=10)
        work_resp.raise_for_status()
        description = work_resp.json().get("description", "")
    except (requests.RequestException, ValueError):
        return ""

    if isinstance(description, dict):
        return description.get("value", "") or ""
    return description or ""
