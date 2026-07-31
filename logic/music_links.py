"""Builds public Spotify and YouTube search URLs — no API keys, no login, no
authentication of any kind. Just plain search links that open in the browser.
"""

from urllib.parse import quote, quote_plus


def spotify_search_url(query: str) -> str:
    return f"https://open.spotify.com/search/{quote(query.strip())}"


def youtube_search_url(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={quote_plus(query.strip())}"
