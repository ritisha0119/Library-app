"""Wrapper around Gutendex (gutendex.com) — a free, keyless REST API over
Project Gutenberg's public-domain catalog. Used as a third-tier source when
Google Books and Open Library come up short, and as the strongest source for
the Classics filter specifically (Gutenberg is almost entirely pre-1929
public-domain work). `download_count` doubles as a popularity signal since
these books have no Google/Open Library ratings.
"""

import requests
import streamlit as st

SEARCH_URL = "https://gutendex.com/books/"

# st.session_state, not a module global -- see logic/book_api.py's
# _LAST_ERROR_KEY comment for why.
_LAST_ERROR_KEY = "gutendex_last_error"


def get_last_error():
    return st.session_state.get(_LAST_ERROR_KEY)


def search_books(query: str, max_results: int = 20):
    st.session_state[_LAST_ERROR_KEY] = None

    if not query or not query.strip():
        return []

    try:
        resp = requests.get(SEARCH_URL, params={"search": query.strip()}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Couldn't reach Gutendex: {exc}"
        return []
    except ValueError as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Gutendex returned an unexpected response: {exc}"
        return []

    results = []
    for item in data.get("results", [])[:max_results]:
        authors = ", ".join(a.get("name", "") for a in item.get("authors", []) if a.get("name")) or "Unknown author"
        gid = item.get("id")
        results.append({
            "google_id": f"gutendex:{gid}",
            "title": item.get("title", "Unknown title"),
            "subtitle": "",
            "author": authors,
            "genre": (item.get("subjects") or [])[:5],
            "description": (item.get("summaries") or [""])[0],
            "cover_url": (item.get("formats") or {}).get("image/jpeg", ""),
            "page_count": 0,
            "publisher": "Project Gutenberg",
            "average_rating": None,
            "ratings_count": item.get("download_count", 0) or 0,
            "isbn": "",
            "language": (item.get("languages") or [""])[0],
            "preview_link": f"https://www.gutenberg.org/ebooks/{gid}" if gid else "",
            "published_date": "",
        })
    return results
