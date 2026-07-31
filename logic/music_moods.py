"""AI mood generation for LQMusic — turns a book's title/author/genre/description
into a handful of named listening moods (mood name + short description + search
keywords), using the Groq LLM. No Spotify/YouTube API involved — moods are just
turned into public search links (see logic/music_links.py).
"""

import json
import os
import re

from dotenv import load_dotenv
from groq import Groq

load_dotenv()

MODEL = "llama-3.3-70b-versatile"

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


def _client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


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


def generate_moods(book: dict, count: int = 5, fresh: bool = False):
    """Returns a list of {'label', 'description', 'search_terms'} dicts, or []."""
    client = _client()
    if client is None:
        return []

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

    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0.9 if fresh else 0.6,
            max_tokens=1200,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
        )
        parsed = json.loads(_extract_json_object(response.choices[0].message.content))
    except Exception:
        return []

    moods = parsed.get("moods", [])
    if not isinstance(moods, list):
        return []

    cleaned = [_clean_mood(m) for m in moods]
    return [m for m in cleaned if m]


def regenerate_one_mood(book: dict, existing_labels: list):
    """Returns a single new {'label', 'description', 'search_terms'} dict, or None."""
    client = _client()
    if client is None:
        return None

    prompt = REGENERATE_ONE_TEMPLATE.format(
        title=book.get("title", "Unknown title"),
        author=book.get("author", "Unknown author"),
        genre=_genre_text(book),
        description=(book.get("description") or "")[:600] or "No description available.",
        existing_labels=", ".join(existing_labels) or "none",
    )

    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0.9,
            max_tokens=400,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
        )
        parsed = json.loads(_extract_json_object(response.choices[0].message.content))
    except Exception:
        return None

    return _clean_mood(parsed)
