"""Wrapper around the Google Books API — search and metadata.

Works without an API key, but the no-key quota is shared by everyone on the same
network/IP. On a school or office network that shared quota can already be used up
for the day by other people, which looks identical to "no results found" unless we
check the response. Set GOOGLE_BOOKS_API_KEY in .env for a private quota instead.
"""

import os

import requests
from dotenv import load_dotenv

load_dotenv()

SEARCH_URL = "https://www.googleapis.com/books/v1/volumes"

_last_error = None


def get_last_error():
    """Returns a human-readable message for the most recent failed search, or None."""
    return _last_error


def search_books(query: str, max_results: int = 8):
    global _last_error
    _last_error = None

    if not query or not query.strip():
        return []

    # country=US -- some volumes are region-restricted, and Google Books
    # rejects the whole request with a 403 ("Cannot determine user location
    # for geographically restricted operation") when it can't geolocate the
    # caller's IP, which datacenter IPs (e.g. Streamlit Community Cloud)
    # never resolve to a real country. An explicit country sidesteps that
    # lookup entirely; it only affects region-availability metadata, not
    # which books are found.
    params = {"q": query.strip(), "maxResults": max_results, "country": "US"}
    api_key = os.environ.get("GOOGLE_BOOKS_API_KEY")
    if api_key:
        params["key"] = api_key

    try:
        resp = requests.get(SEARCH_URL, params=params, timeout=10)
    except requests.RequestException as exc:
        _last_error = f"Couldn't reach Google Books: {exc}"
        return []

    if resp.status_code != 200:
        try:
            message = resp.json().get("error", {}).get("message", resp.text[:200])
        except ValueError:
            message = resp.text[:200]
        if resp.status_code == 429:
            _last_error = (
                "Google Books' free daily quota has been used up on this network. "
                "Add your own GOOGLE_BOOKS_API_KEY to .env to get a private quota "
                "(see README.md)."
            )
        else:
            _last_error = f"Google Books API error ({resp.status_code}): {message}"
        return []

    data = resp.json()

    results = []
    for item in data.get("items", []):
        info = item.get("volumeInfo", {})
        results.append({
            "google_id": item.get("id"),
            "title": info.get("title", "Unknown title"),
            "subtitle": info.get("subtitle", ""),
            "author": ", ".join(info.get("authors", ["Unknown author"])),
            "genre": info.get("categories", []),
            "description": info.get("description", ""),
            "cover_url": info.get("imageLinks", {}).get("thumbnail", ""),
            "page_count": info.get("pageCount", 0),
            "publisher": info.get("publisher", ""),
            "average_rating": info.get("averageRating"),
            "ratings_count": info.get("ratingsCount", 0),
            "isbn": _extract_isbn(info.get("industryIdentifiers", [])),
            "language": info.get("language", ""),
            "preview_link": info.get("previewLink", ""),
            "published_date": info.get("publishedDate", ""),
        })
    return results


def _extract_isbn(identifiers: list) -> str:
    by_type = {i.get("type"): i.get("identifier", "") for i in identifiers if isinstance(i, dict)}
    return by_type.get("ISBN_13") or by_type.get("ISBN_10") or ""
