"""AI mood generation for LQMusic — turns a book's title/author/genre/description
into a handful of named listening moods (mood name + short description + search
keywords), using an LLM via Groq. No Spotify/YouTube API involved — moods are
just turned into public search links (see logic/music_links.py).

Migrated from OpenRouter back to Groq -- the OpenRouter account backing
OPENROUTER_API_KEY never had credits (every call 402'd) and occasionally
failed at the connection level entirely. Groq is already used elsewhere in
the app (recommendation engine, enrichment, Companion) and needs no separate
billing setup.
"""

import json
import os
import re

import groq
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

MODEL = "llama-3.3-70b-versatile"

# st.session_state, not a module global -- see logic/book_api.py's
# _LAST_ERROR_KEY comment for why.
_LAST_ERROR_KEY = "music_moods_last_error"


def get_last_error():
    """Returns a human-readable message for the most recent failed
    generate_moods/regenerate_one_mood call, or None."""
    return st.session_state.get(_LAST_ERROR_KEY)


PROMPT_TEMPLATE = """You are a music supervisor picking listening moods to go with a book, \
the way a reader might build a playlist to match its atmosphere.

Book:
Title: {title}
Author: {author}
Genre: {genre}
Description: {description}

Based on this book's genre, themes, atmosphere, emotional tone, and pacing, invent \
{count} distinct listening moods for it (e.g. for Harry Potter you might say \
"Magical Adventure", "Cozy Hogwarts", "Late Night Reading", "Dark Academia", "Epic Battle").

For each mood, give:
- "label": a short mood name, 1-3 words, with ONE fitting emoji in front (e.g. "✨ Magical Adventure")
- "description": one short sentence on why this mood fits the book
- "search_terms": 3-4 different music-search phrases likely to find real matching \
playlists/tracks for this mood (e.g. "Harry Potter ambience", "Fantasy instrumental", \
"Wizard orchestra", "Magical reading playlist")
{variety_instruction}

Respond with ONLY valid JSON in this exact shape, nothing else, no markdown fences:
{{"moods": [{{"label": "string", "description": "string", "search_terms": ["string", "string"]}}]}}
"""

REGENERATE_ONE_TEMPLATE = """You are a music supervisor picking a listening mood for a book.

Book:
Title: {title}
Author: {author}
Genre: {genre}
Description: {description}

These moods already exist for this book, so invent ONE new, different mood not \
already in this list: {existing_labels}

Give:
- "label": a short mood name, 1-3 words, with ONE fitting emoji in front
- "description": one short sentence on why this mood fits the book
- "search_terms": 3-4 music-search phrases likely to find matching playlists/tracks

Respond with ONLY valid JSON in this exact shape, nothing else, no markdown fences:
{{"label": "string", "description": "string", "search_terms": ["string", "string"]}}
"""


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _extract_json_object(text: str) -> str:
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else text


def _genre_text(book: dict) -> str:
    genre = book.get("genre", "")
    if isinstance(genre, list):
        return ", ".join(genre) or "unknown"
    return genre or "unknown"


def _clean_mood(m):
    if not isinstance(m, dict):
        return None
    label = str(m.get("label") or "").strip()
    if not label:
        return None
    description = str(m.get("description") or "").strip()
    terms = m.get("search_terms") or []
    if not isinstance(terms, list):
        terms = []
    terms = [str(t).strip() for t in terms if str(t).strip()]
    if not terms:
        terms = [label]
    return {"label": label, "description": description, "search_terms": terms}


def _call_groq(prompt: str, temperature: float, max_tokens: int):
    """Returns the parsed JSON dict from the model, or None (with
    `_last_error` set) on any failure -- missing key, network error, rate
    limit, or a malformed response. Shared by generate_moods and
    regenerate_one_mood so there's one place that talks to Groq."""
    st.session_state[_LAST_ERROR_KEY] = None

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        st.session_state[_LAST_ERROR_KEY] = "Add GROQ_API_KEY to .env to generate AI moods."
        return None

    try:
        resp = groq.Groq(api_key=api_key).chat.completions.create(
            model=MODEL,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
            timeout=30,
        )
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
        return json.loads(_extract_json_object(content))
    except (KeyError, IndexError, ValueError) as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Groq returned an unexpected response: {exc}"
        return None


def generate_moods(book: dict, count: int = 5, fresh: bool = False):
    """Returns a list of {'label', 'description', 'search_terms'} dicts, or [].
    On failure, sets `_last_error` (see `get_last_error`)."""
    variety_instruction = (
        "Give a different, less obvious set of moods than the most predictable choices."
        if fresh else ""
    )
    prompt = PROMPT_TEMPLATE.format(
        title=book.get("title", "Unknown title"),
        author=book.get("author", "Unknown author"),
        genre=_genre_text(book),
        description=(book.get("description") or "")[:600] or "No description available.",
        count=count,
        variety_instruction=variety_instruction,
    )

    parsed = _call_groq(prompt, temperature=0.9 if fresh else 0.6, max_tokens=1200)
    if not isinstance(parsed, dict):
        return []

    moods = parsed.get("moods", [])
    if not isinstance(moods, list):
        return []

    cleaned = [_clean_mood(m) for m in moods]
    return [m for m in cleaned if m]


def regenerate_one_mood(book: dict, existing_labels: list):
    """Returns a single new {'label', 'description', 'search_terms'} dict, or
    None. On failure, sets `_last_error` (see `get_last_error`)."""
    prompt = REGENERATE_ONE_TEMPLATE.format(
        title=book.get("title", "Unknown title"),
        author=book.get("author", "Unknown author"),
        genre=_genre_text(book),
        description=(book.get("description") or "")[:600] or "No description available.",
        existing_labels=", ".join(existing_labels) or "none",
    )

    parsed = _call_groq(prompt, temperature=0.9, max_tokens=400)
    if not isinstance(parsed, dict):
        return None

    return _clean_mood(parsed)
