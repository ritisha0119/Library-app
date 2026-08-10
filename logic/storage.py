"""Per-user Postgres storage layer (Supabase). Every public function name
and signature below is unchanged from the old local-JSON-file version --
load_profile() still returns a dict, save_books(books) still takes a list,
etc. -- so none of the ~50 call sites across the app that use these
functions needed to change. Only what backs them changed: each data type
now lives in its own Postgres table (one row per user, a single JSONB
`data` column holding exactly the shape the JSON file used to hold), scoped
to the currently authenticated user (see logic/auth.py) and enforced
server-side by that table's Row-Level-Security policy -- not by anything
this file does. A user who was never authenticated, or whose token is
invalid, gets an empty/default result here, never another user's row.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from logic import auth

# Kept as a plain path constant (not created/used for writing anymore)
# purely because logic/library.py's migrate_wishlist_once() reads
# DATA_DIR / "wishlist.json" directly, bypassing this file's load/save
# functions on purpose (see that function's own docstring) -- it already
# no-ops safely if the path doesn't exist, which is every deployment today.
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

TABLE_BOOKS = "user_books"
TABLE_PROFILE = "user_profile"
TABLE_SAVED_MOODS = "user_saved_moods"
TABLE_RECS_CACHE = "user_recs_cache"
TABLE_DISLIKES = "user_dislikes"
TABLE_JOURNAL = "user_journal"
TABLE_SETTINGS = "user_settings"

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


def _load(table: str, default):
    """Reads this user's row from `table`, falling back to (and best-effort
    re-inserting) a fresh copy of `default` if the row doesn't exist yet,
    has the wrong shape, or -- same self-healing contract the old
    file-based version had, extended to the new failure modes -- any other
    read/write failure (no authenticated user, a network hiccup, Supabase
    briefly unavailable). Every failure mode collapses to the same safe
    outcome: the caller always gets back a usable in-memory copy of
    `default`, even if persisting it isn't currently possible, rather than
    the page crashing with an AttributeError/TypeError on whatever the
    caller does next (almost always a dict method like .setdefault)."""
    try:
        user = auth.get_current_user()
        if user is None:
            return json.loads(json.dumps(default))
        resp = (
            auth.get_client()
            .table(table)
            .select("data")
            .eq("user_id", user["id"])
            .maybe_single()
            .execute()
        )
        row = resp.data if resp else None
        if row is None:
            fresh = json.loads(json.dumps(default))
            _save(table, fresh)
            return fresh
        data = row["data"]
        if not isinstance(data, type(default)):
            raise ValueError(f"{table}: expected {type(default).__name__}, got {type(data).__name__}")
        return data
    except Exception:
        fresh = json.loads(json.dumps(default))
        try:
            _save(table, fresh)
        except Exception:
            pass
        return fresh


def _save(table: str, data) -> None:
    user = auth.get_current_user()
    if user is None:
        return  # mirrors the old best-effort "swallow it" behavior
    auth.get_client().table(table).upsert({
        "user_id": user["id"],
        "data": data,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }).execute()


def load_books():
    return _load(TABLE_BOOKS, [])


def save_books(books) -> None:
    _save(TABLE_BOOKS, books)


def load_profile():
    profile = _load(TABLE_PROFILE, DEFAULT_PROFILE)
    for key, value in DEFAULT_PROFILE.items():
        profile.setdefault(key, value)
    return profile


def save_profile(profile) -> None:
    _save(TABLE_PROFILE, profile)


def load_saved_moods():
    return _load(TABLE_SAVED_MOODS, [])


def save_saved_moods(moods) -> None:
    _save(TABLE_SAVED_MOODS, moods)


def load_recommendations_cache():
    cache = _load(TABLE_RECS_CACHE, DEFAULT_RECS_CACHE)
    for key, value in DEFAULT_RECS_CACHE.items():
        cache.setdefault(key, value)
    return cache


def save_recommendations_cache(cache) -> None:
    _save(TABLE_RECS_CACHE, cache)


def load_dislikes():
    return _load(TABLE_DISLIKES, [])


def save_dislikes(items) -> None:
    _save(TABLE_DISLIKES, items)


def load_journal_entries():
    return _load(TABLE_JOURNAL, [])


def save_journal_entries(entries) -> None:
    _save(TABLE_JOURNAL, entries)


def load_settings():
    settings = _load(TABLE_SETTINGS, DEFAULT_SETTINGS)
    for key, value in DEFAULT_SETTINGS.items():
        settings.setdefault(key, value)
    return settings


def save_settings(settings) -> None:
    _save(TABLE_SETTINGS, settings)
