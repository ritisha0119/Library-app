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
    """Reads a JSON file, falling back to (and re-saving) a fresh copy of
    `default` if the file is missing, has malformed JSON, or -- the case
    that slipped through before -- contains syntactically valid JSON of the
    wrong shape (e.g. `null` or `[]` where a profile dict is expected,
    which crashed every caller with an AttributeError/TypeError instead of
    a clean, self-healing recovery)."""
    if not path.exists():
        _save(path, default)
        return json.loads(json.dumps(default))
    with open(path, "r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            data = None
    if not isinstance(data, type(default)):
        data = json.loads(json.dumps(default))
        _save(path, data)
    return data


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
