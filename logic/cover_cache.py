"""Server-side book cover cache.

Google Books thumbnails are hotlinked over plain HTTP (slow, and blocked as
mixed content on an https page) and are sometimes missing entirely. This
downloads a cover once, caches it via Streamlit's cache as a base64 data URI,
and serves that from then on — so the same book never triggers a second
download, and the browser never renders a broken image or empty box.

Fallback chain: Google Books cover -> Open Library cover (by ISBN) ->
a generated monogram placeholder.
"""

import base64

import requests
import streamlit as st

_TIMEOUT = 6
_MIN_BYTES = 500  # Google/Open Library serve a tiny stub image for "no cover"


def _https(url: str) -> str:
    return "https://" + url[len("http://"):] if url.startswith("http://") else url


def _download(url: str) -> bytes | None:
    try:
        resp = requests.get(url, timeout=_TIMEOUT)
    except requests.RequestException:
        return None
    if resp.status_code != 200 or len(resp.content) < _MIN_BYTES:
        return None
    return resp.content


def _placeholder_data_uri(title: str) -> str:
    initial = (title or "?").strip()[:1].upper() or "?"
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="300" height="450">'
        '<rect width="100%" height="100%" fill="#23262F"/>'
        '<text x="50%" y="53%" font-family="Inter, sans-serif" font-size="150" '
        'font-weight="700" fill="#3A3D4A" text-anchor="middle" dominant-baseline="middle">'
        f"{initial}</text></svg>"
    )
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


@st.cache_data(show_spinner=False, max_entries=1000)
def _fetch_cover_data_uri(cache_key: str, google_cover_url: str, isbn: str, title: str) -> str:
    candidates = [_https(google_cover_url)] if google_cover_url else []
    if isbn:
        candidates.append(f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false")

    for url in candidates:
        content = _download(url)
        if content:
            return "data:image/jpeg;base64," + base64.b64encode(content).decode("ascii")

    return _placeholder_data_uri(title)


def _cache_key(book: dict) -> str:
    return book.get("google_id") or f"{book.get('title', '')}|{book.get('author', '')}"


def get_cover_data_uri(book: dict) -> str:
    """Returns a cached, self-contained data URI for this book's cover — never
    a broken image or empty space, and never re-downloaded once cached."""
    return _fetch_cover_data_uri(
        _cache_key(book), book.get("cover_url") or "", book.get("isbn") or "", book.get("title") or ""
    )


def warm_covers(books: list, max_workers: int = 8) -> None:
    """Prefetches covers for a batch concurrently so rendering doesn't pay for
    each download one at a time. Cache hits resolve near-instantly, so this is
    cheap to call on every rerun — only genuinely new books cost real time."""
    from concurrent.futures import ThreadPoolExecutor

    if not books:
        return
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        list(executor.map(get_cover_data_uri, books))
