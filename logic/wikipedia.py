"""Wikipedia REST API — free, keyless. Used only as an extra description
fallback for the popup blurb (see `recommendation_engine.get_book_summary`)
when neither Google Books nor Open Library has one; Wikipedia isn't a book
catalog, so it isn't used for book discovery/filtering.
"""

import requests

SEARCH_URL = "https://en.wikipedia.org/w/api.php"
SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"


def get_description(title: str, author: str) -> str:
    query = f"{title} novel {author}".strip()
    if not query:
        return ""

    try:
        resp = requests.get(
            SEARCH_URL,
            params={"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": 1},
            timeout=8,
        )
        resp.raise_for_status()
        hits = resp.json().get("query", {}).get("search", [])
    except (requests.RequestException, ValueError):
        return ""

    page_title = hits[0].get("title", "") if hits else ""
    if not page_title:
        return ""

    try:
        summary_resp = requests.get(SUMMARY_URL.format(title=requests.utils.quote(page_title)), timeout=8)
        if summary_resp.status_code != 200:
            return ""
        return summary_resp.json().get("extract", "") or ""
    except (requests.RequestException, ValueError):
        return ""
