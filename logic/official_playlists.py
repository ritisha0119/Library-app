"""Static, manually-curated database of verified official book/author/publisher
playlists — checked BEFORE any AI mood generation happens. LoreQ AI never guesses
or invents a link here; an entry only appears if a real, verified URL was added to
content/official_playlists.json.

To add one, edit content/official_playlists.json with entries shaped like:

{
  "Exact Book Title": {
    "spotify": "https://open.spotify.com/playlist/...",
    "youtube": "https://youtube.com/playlist?list=...",
    "description": "Official playlist mentioned by the author."
  }
}

The file ships empty ({}) — it's a lookup table you (or whoever maintains this
project) populate by hand as real official playlists are found, not something
this code fabricates on its own.
"""

import json
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "content" / "official_playlists.json"


def _load_db() -> dict:
    if not DB_PATH.exists():
        return {}
    try:
        with open(DB_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def find_official_playlist(title: str):
    """Case/whitespace-insensitive exact title lookup. Returns the entry dict
    ('spotify', 'youtube', 'description') or None if this book isn't in the
    database yet."""
    if not title:
        return None
    normalized = title.strip().lower()
    for key, entry in _load_db().items():
        if key.strip().lower() == normalized and isinstance(entry, dict):
            return entry
    return None
