"""Simple JSON-file storage layer. No database, no server — just files on disk."""

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

BOOKS_FILE = DATA_DIR / "books.json"
PROFILE_FILE = DATA_DIR / "user_profile.json"
CHAT_FILE = DATA_DIR / "chat_history.json"
SAVED_MOODS_FILE = DATA_DIR / "saved_moods.json"
RECS_CACHE_FILE = DATA_DIR / "recommendations_cache.json"
DISLIKES_FILE = DATA_DIR / "disliked_books.json"
JOURNAL_FILE = DATA_DIR / "journal.json"
SETTINGS_FILE = DATA_DIR / "settings.json"

DEFAULT_SETTINGS = {
    "theme_mode": "dark",
    "accent": "purple",
}

DEFAULT_RECS_CACHE = {
    "fingerprint": None,
    "generated_at": None,
    "recommendations": [],
    "last_error": None,
}

DEFAULT_PROFILE = {
    "quiz_complete": False,
    "reveal_pending": False,  # True between finishing the quiz and dismissing
    # the onboarding Reading DNA reveal screen -- see logic/onboarding.py's
    # module docstring. Persisted (not session_state) so a refresh mid-reveal
    # resumes on the reveal screen instead of restarting onboarding.
    "quiz_answers": {},
    "reading_dna": {
        "primary_genres": [],
        "emotional_depth": "",
        "favorite_themes": [],
        "reader_type": "",
    },
    "reading_streak_days": 0,
    "last_read_date": None,
    "daily_goal_pages": 20,
    "pages_read_today": 0,
    "current_goal_book_id": None,
    "current_goal_target_date": None,
}


def _load(path: Path, default):
    """Reads a JSON file, falling back to (and best-effort re-saving) a
    fresh copy of `default` if the file is missing, has malformed JSON, has
    the wrong shape (e.g. `null` or `[]` where a dict is expected), or --
    the case that slipped through before, seen as a production crash on
    Streamlit Cloud's filesystem -- any other read/write failure (e.g. a
    permissions hiccup or a concurrent-write race on shared/ephemeral
    storage). Every failure mode collapses to the same safe outcome: the
    caller always gets back a usable in-memory copy of `default`, even if
    persisting it to disk isn't currently possible, rather than the whole
    page crashing with an AttributeError/TypeError on whatever the caller
    does next (almost always a dict method like .setdefault)."""
    try:
        if not path.exists():
            _save(path, default)
            return json.loads(json.dumps(default))
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, type(default)):
            raise ValueError(f"{path.name}: expected {type(default).__name__}, got {type(data).__name__}")
        return data
    except Exception:
        fresh = json.loads(json.dumps(default))
        try:
            _save(path, fresh)
        except Exception:
            pass
        return fresh


def _save(path: Path, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_books():
    return _load(BOOKS_FILE, [])


def save_books(books) -> None:
    _save(BOOKS_FILE, books)


def load_profile():
    profile = _load(PROFILE_FILE, DEFAULT_PROFILE)
    for key, value in DEFAULT_PROFILE.items():
        profile.setdefault(key, value)
    return profile


def save_profile(profile) -> None:
    _save(PROFILE_FILE, profile)


def load_chat_history():
    return _load(CHAT_FILE, [])


def save_chat_history(history) -> None:
    _save(CHAT_FILE, history)


def load_saved_moods():
    return _load(SAVED_MOODS_FILE, [])


def save_saved_moods(moods) -> None:
    _save(SAVED_MOODS_FILE, moods)


def load_recommendations_cache():
    cache = _load(RECS_CACHE_FILE, DEFAULT_RECS_CACHE)
    for key, value in DEFAULT_RECS_CACHE.items():
        cache.setdefault(key, value)
    return cache


def save_recommendations_cache(cache) -> None:
    _save(RECS_CACHE_FILE, cache)


def load_dislikes():
    return _load(DISLIKES_FILE, [])


def save_dislikes(items) -> None:
    _save(DISLIKES_FILE, items)


def load_journal_entries():
    return _load(JOURNAL_FILE, [])


def save_journal_entries(entries) -> None:
    _save(JOURNAL_FILE, entries)


def load_settings():
    settings = _load(SETTINGS_FILE, DEFAULT_SETTINGS)
    for key, value in DEFAULT_SETTINGS.items():
        settings.setdefault(key, value)
    return settings


def save_settings(settings) -> None:
    _save(SETTINGS_FILE, settings)
