"""Local (no-login) persistence for 'Save Mood' / 'Favorite Mood' on LQMusic.

There's no Spotify account to save a playlist to anymore, so saved moods just
live in this app's own local data file instead.
"""

import uuid
from datetime import datetime

from logic import storage


def list_saved():
    """Favorites first, then most recently saved first."""
    saved = storage.load_saved_moods()
    by_recency = sorted(saved, key=lambda e: e.get("saved_at", ""), reverse=True)
    return sorted(by_recency, key=lambda e: e.get("favorite", False), reverse=True)


def save_mood(book_title: str, mood: dict, spotify_url: str, youtube_url: str):
    saved = storage.load_saved_moods()
    entry = {
        "id": str(uuid.uuid4())[:8],
        "book_title": book_title,
        "label": mood["label"],
        "description": mood.get("description", ""),
        "spotify_url": spotify_url,
        "youtube_url": youtube_url,
        "favorite": False,
        "saved_at": datetime.now().isoformat(timespec="seconds"),
    }
    saved.append(entry)
    storage.save_saved_moods(saved)
    return entry


def toggle_favorite(entry_id: str):
    saved = storage.load_saved_moods()
    for e in saved:
        if e["id"] == entry_id:
            e["favorite"] = not e.get("favorite", False)
            storage.save_saved_moods(saved)
            return e
    return None


def remove_saved(entry_id: str) -> None:
    saved = storage.load_saved_moods()
    saved = [e for e in saved if e["id"] != entry_id]
    storage.save_saved_moods(saved)
