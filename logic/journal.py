"""Reading Journal — reflections, daily rotating quote/prompt, on-demand AI
insight per entry, and the once-only "Reading Capsule" generated when a book
is finished.

Uses Groq (same SDK pattern as logic/music_moods.py). Previously used
OpenRouter directly, but that account has never had credits and every call
402'd ("Insufficient credits") -- migrated to Groq, already used elsewhere
in the app (recommendation engine, enrichment, Companion, LQMusic) with no
separate billing setup needed. AI calls are never automatic on save: an
entry always saves instantly, and insight generation only happens when the
user explicitly asks for it (see generate_and_save_insight).
"""

import json
import os
import re
import uuid
from datetime import date

import groq
import streamlit as st
from dotenv import load_dotenv

from logic import book_db, enrichment, storage

load_dotenv()

MODEL = "llama-3.3-70b-versatile"

# st.session_state, not a module global -- see logic/book_api.py's
# _LAST_ERROR_KEY comment for why.
_LAST_ERROR_KEY = "journal_last_error"


def get_last_error():
    return st.session_state.get(_LAST_ERROR_KEY)


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _extract_json_object(text: str) -> str:
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else text


def _call_groq(prompt: str, temperature: float, max_tokens: int, json_mode: bool = False):
    """Returns the raw text (or parsed dict if json_mode) from the model, or
    None (with `_last_error` set) on any failure. Never raises."""
    st.session_state[_LAST_ERROR_KEY] = None

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        st.session_state[_LAST_ERROR_KEY] = "Add GROQ_API_KEY to .env to generate AI insights."
        return None

    kwargs = {
        "model": MODEL, "temperature": temperature, "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}], "timeout": 30,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    try:
        resp = groq.Groq(api_key=api_key).chat.completions.create(**kwargs)
    except groq.RateLimitError:
        st.session_state[_LAST_ERROR_KEY] = "Groq's rate limit was hit. Try again in a moment."
        return None
    except groq.APIStatusError as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Groq request failed ({exc.status_code}): {exc.message}"
        return None
    except groq.APIConnectionError as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Couldn't reach Groq: {exc}"
        return None
    except Exception as exc:
        # Catches errors below the SDK's own exception hierarchy -- e.g. a
        # PermissionError surfacing from the local network/security stack
        # (antivirus HTTPS interception, VPN, etc.) during the TLS handshake,
        # which groq.APIConnectionError does not wrap.
        st.session_state[_LAST_ERROR_KEY] = f"Couldn't reach Groq: {exc}"
        return None

    try:
        content = resp.choices[0].message.content
    except (KeyError, IndexError, AttributeError) as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Groq returned an unexpected response: {exc}"
        return None

    if not json_mode:
        return content.strip()
    try:
        return json.loads(_extract_json_object(content))
    except ValueError as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Groq returned malformed JSON: {exc}"
        return None


# ---------------------------------------------------------------------------
# Daily rotating quote / prompt -- deterministic by day-of-year, no storage.
# ---------------------------------------------------------------------------

QUOTES = [
    ("Books are mirrors: you only see what you already have inside you.", "Carlos Ruiz Zafón"),
    ("A reader lives a thousand lives before he dies.", "George R.R. Martin"),
    ("There is no friend as loyal as a book.", "Ernest Hemingway"),
    ("Once you learn to read, you will be forever free.", "Frederick Douglass"),
    ("A room without books is like a body without a soul.", "Marcus Tullius Cicero"),
    ("I have always imagined that Paradise will be a kind of library.", "Jorge Luis Borges"),
    ("Until I feared I would lose it, I never loved to read. One does not love breathing.", "Harper Lee"),
    ("That's the thing about books. They let you travel without moving your feet.", "Jhumpa Lahiri"),
    ("We read to know we are not alone.", "C.S. Lewis"),
    ("A book is a dream that you hold in your hand.", "Neil Gaiman"),
    ("Reading is escape, and the opposite of escape; it's a way to make contact with reality.", "Nora Ephron"),
    ("Sometimes you read a book so special that you want to carry it around with you.", "Harper Lee"),
    ("The world was hers for the reading.", "Betty Smith"),
    ("Books are the plane, and the train, and the road. They are the destination and the journey.", "Anna Quindlen"),
    ("There is more treasure in books than in all the pirate's loot on Treasure Island.", "Walt Disney"),
    ("Reading gives us someplace to go when we have to stay where we are.", "Mason Cooley"),
    ("You can never get a cup of tea large enough or a book long enough to suit me.", "C.S. Lewis"),
    ("A great book should leave you with many experiences, and slightly exhausted.", "William Styron"),
    ("It is what you read when you don't have to that determines what you will be when you can't help it.", "Oscar Wilde"),
    ("Not all those who wander are lost.", "J.R.R. Tolkien"),
    ("If you only read the books that everyone else is reading, you can only think what everyone else is thinking.", "Haruki Murakami"),
    ("Fiction reveals truths that reality obscures.", "Jessamyn West"),
    ("A book is a gift you can open again and again.", "Garrison Keillor"),
    ("Books fall open, you fall in.", "David T.W. McCord"),
    ("There is no such thing as a moral or an immoral book. Books are well written, or badly written.", "Oscar Wilde"),
]

PROMPTS = [
    "What surprised you today?",
    "Which character stayed in your mind?",
    "Predict what happens next.",
    "Did today's chapter remind you of anything?",
    "Write one sentence you'll remember forever.",
    "What would you have done differently than the main character?",
    "What's the mood of the story right now?",
    "Is there a line or passage you want to remember?",
    "What question do you want answered by the end?",
    "How has your opinion of a character changed?",
]


def get_daily_quote() -> tuple:
    return QUOTES[date.today().toordinal() % len(QUOTES)]


def get_daily_prompt() -> str:
    return PROMPTS[date.today().toordinal() % len(PROMPTS)]


# ---------------------------------------------------------------------------
# Entries
# ---------------------------------------------------------------------------

def has_reflection_today(book_id: str | None = None) -> bool:
    today = date.today().isoformat()
    entries = storage.load_journal_entries()
    return any(
        e["date"] == today and (book_id is None or e["book_id"] == book_id)
        for e in entries
    )


def add_entry(book: dict, page_number: int, reflection_text: str) -> dict:
    """Saves instantly, no model call -- AI insight is only ever generated
    on explicit user request via generate_and_save_insight, so a heavy
    journaler's Nth save is never slower or less reliable than their 1st."""
    entry = {
        "id": str(uuid.uuid4())[:8],
        "date": date.today().isoformat(),
        "book_id": book.get("id", ""),
        "book_title": book.get("title", ""),
        "book_author": book.get("author", ""),
        "page_number": page_number,
        "reflection_text": reflection_text,
        "ai_summary": "",
    }
    entries = storage.load_journal_entries()
    entries.append(entry)
    storage.save_journal_entries(entries)
    return entry


INSIGHT_PROMPT = """A reader wrote this personal reflection while reading "{book_title}":

"{reflection_text}"

In one short sentence (max 20 words), name the main themes or feelings their \
reflection focused on -- e.g. "themes of sacrifice, hope, and emotional growth." \
Respond with ONLY that fragment, no preamble, no quotes around it."""


def generate_insight(reflection_text: str, book_title: str) -> str:
    """Returns just the analytical fragment (e.g. "themes of sacrifice and
    hope") -- the caller wraps it with the "LoreQ noticed..." framing so
    that branding is deterministic UI text, not dependent on the model
    saying it verbatim. Returns "" on any failure, never raises."""
    if not is_configured() or not reflection_text.strip():
        return ""
    prompt = INSIGHT_PROMPT.format(book_title=book_title or "this book", reflection_text=reflection_text[:800])
    text = _call_groq(prompt, temperature=0.5, max_tokens=60)
    return (text or "").strip().strip('"')


def generate_and_save_insight(entry_id: str) -> str:
    entries = storage.load_journal_entries()
    entry = next((e for e in entries if e["id"] == entry_id), None)
    if not entry:
        return ""
    insight = generate_insight(entry["reflection_text"], entry["book_title"])
    if insight:
        entry["ai_summary"] = insight
        storage.save_journal_entries(entries)
    return insight


def delete_entries_for_book(book_id: str) -> None:
    """Called when a book is removed from the library so its reflections
    don't survive as orphaned data with nothing to attach to."""
    entries = [e for e in storage.load_journal_entries() if e["book_id"] != book_id]
    storage.save_journal_entries(entries)


def search_entries(query: str, book_id: str | None = None) -> list:
    """Newest-first, case-insensitive substring match over reflection text /
    AI summary / book title, optionally scoped to one book."""
    entries = storage.load_journal_entries()
    if book_id:
        entries = [e for e in entries if e["book_id"] == book_id]
    q = (query or "").strip().lower()
    if q:
        entries = [
            e for e in entries
            if q in e["reflection_text"].lower() or q in e["ai_summary"].lower() or q in e["book_title"].lower()
        ]
    return sorted(entries, key=lambda e: e["date"], reverse=True)


def get_reading_memory(book_id: str | None = None) -> dict | None:
    """Latest reflection preview + total count, for the Dashboard's Reading
    Memory card. None when there are no entries yet (empty state)."""
    entries = search_entries("", book_id=book_id)
    if not entries:
        return None
    latest = entries[0]
    preview = latest["reflection_text"].strip()
    if len(preview) > 90:
        preview = preview[:90].rstrip() + "…"
    return {"preview": preview, "count": len(entries), "book_title": latest["book_title"]}


# ---------------------------------------------------------------------------
# Reading Capsule -- generated exactly once, immediately after a book is
# completed (see logic/dashboard.py update_goal_progress), persisted on the
# finished book record, and never regenerated automatically.
# ---------------------------------------------------------------------------

CAPSULE_PROMPT = """A reader just finished "{book_title}". Here are their journal reflections \
while reading it, in chronological order:

{reflections}

Respond with ONLY valid JSON in this exact shape, nothing else, no markdown fences:
{{"favorite_theme": "1-3 words for the theme most present across these reflections, or empty string if unclear", \
"most_mentioned_character": "the character mentioned most often, or empty string if none stands out", \
"summary": "2-3 sentences, in a warm and perceptive voice, describing how the reader's reflections evolved over the course of the book"}}"""


def generate_capsule_insights(book_title: str, reflections_chronological: list) -> dict:
    """One JSON-mode call for all three narrative fields at once. Any field
    the model can't confidently answer comes back empty and is simply
    omitted from the Capsule UI -- never invented."""
    fallback = {"favorite_theme": "", "most_mentioned_character": "", "summary": ""}
    if not is_configured() or not reflections_chronological:
        return fallback
    reflections_text = "\n".join(f"- {r[:300]}" for r in reflections_chronological[:30])
    prompt = CAPSULE_PROMPT.format(book_title=book_title, reflections=reflections_text)
    parsed = _call_groq(prompt, temperature=0.6, max_tokens=300, json_mode=True)
    if not isinstance(parsed, dict):
        return fallback
    return {**fallback, **parsed}


def _local_favorite_theme(book: dict) -> str:
    book_id = book_db.get_id_by_title_author(book.get("title", ""), book.get("author", ""))
    if not book_id:
        return ""
    enriched = enrichment.get_enriched_book(book_id)
    if not enriched:
        return ""
    themes = enriched.get("themes") or enriched.get("genre") or []
    return themes[0] if themes else ""


def generate_capsule(book: dict, entries: list, streak_days: int) -> dict:
    """Assembles the full Reading Capsule. Deterministic fields never
    depend on the model; favorite_theme prefers local enrichment data over
    the LLM's guess. Caller is responsible for persisting this via
    library.update_book(book_id, reading_capsule=capsule) exactly once."""
    entries_sorted = sorted(entries, key=lambda e: e["date"])
    reflections_chronological = [e["reflection_text"] for e in entries_sorted if e["reflection_text"].strip()]

    insights = generate_capsule_insights(book.get("title", ""), reflections_chronological)
    favorite_theme = _local_favorite_theme(book) or insights["favorite_theme"]

    return {
        "book_title": book.get("title", ""),
        "book_author": book.get("author", ""),
        "started": book.get("date_started") or "",
        "finished": date.today().isoformat(),
        "pages": book.get("total_pages", 0),
        "streak_days": streak_days,
        "reflections_count": len(entries),
        "favorite_theme": favorite_theme,
        "most_mentioned_character": insights["most_mentioned_character"],
        "summary": insights["summary"],
    }
