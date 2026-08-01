"""LoreQ's on-demand metadata enrichment pipeline.

Enriches a single master-database book (moods, themes, tropes, pacing, etc.)
via Groq the first time it's asked for, then caches the result permanently
to database/enriched/<book_id>.json so it's never sent to Groq again. Does
NOT bulk-enrich the ~257K-book master database -- only whichever books the
caller actually requests via get_enriched_book().
"""

import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq, RateLimitError

from logic import book_db

load_dotenv()

DATABASE_DIR = Path(__file__).resolve().parent.parent / "database"
ENRICHED_DIR = DATABASE_DIR / "enriched"
ENRICHED_DIR.mkdir(parents=True, exist_ok=True)

MODEL = "llama-3.3-70b-versatile"

PACING_OPTIONS = {"slow", "moderate", "fast"}
DIFFICULTY_OPTIONS = {"easy", "moderate", "challenging"}
TARGET_AGE_OPTIONS = {"children", "middle_grade", "young_adult", "adult"}
ENDING_TYPE_OPTIONS = {"happy", "bittersweet", "tragic", "ambiguous", "cliffhanger"}

ENRICHMENT_PROMPT_TEMPLATE = """You are a literary analyst. Classify the following book using ONLY what you
already know about it. Do not invent specific plot events -- if you don't
recognize this exact book, give your best genre-informed estimate instead
of fabricated specifics.

Title: {title}
Author: {author}
Publisher: {publisher}
Publication year: {publication_year}
Page count: {page_count}
Average rating: {average_rating}

Respond with ONLY valid JSON in this exact shape, nothing else, no markdown fences:
{{
  "genre": ["1-3 primary genre tags, e.g. \\"Fantasy\\", \\"Mystery\\", \\"Literary Fiction\\""],
  "moods": ["2-4 short mood tags, e.g. \\"dark\\", \\"whimsical\\""],
  "themes": ["2-5 short theme tags"],
  "tropes": ["0-5 short trope tags, [] if none apply"],
  "pacing": "one of: slow, moderate, fast",
  "reading_difficulty": "one of: easy, moderate, challenging",
  "emotional_intensity": "integer 1-5 (1=light/comforting, 5=intense/heavy)",
  "target_age": "one of: children, middle_grade, young_adult, adult",
  "writing_style": "short descriptor, e.g. \\"lyrical and descriptive\\"",
  "character_focus": "short descriptor, e.g. \\"single introspective protagonist\\"",
  "ending_type": "one of: happy, bittersweet, tragic, ambiguous, cliffhanger",
  "recommended_for": ["2-4 short reader-persona tags, e.g. \\"fans of slow-burn romance\\""]
}}
"""

_SEARCH_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)

_last_enrichment_error = None


def get_last_enrichment_error():
    return _last_enrichment_error


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _client():
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        return None
    return Groq(api_key=api_key)


def get_book_by_id(book_id: str) -> dict | None:
    """Looks up a book's raw master-database record by id."""
    return book_db.get_book_by_id(book_id)


def _enriched_path(book_id: str) -> Path:
    return ENRICHED_DIR / f"{book_id}.json"


def is_enriched(book_id: str) -> bool:
    return _enriched_path(book_id).exists()


def _load_enriched(book_id: str) -> dict | None:
    path = _enriched_path(book_id)
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_enriched(book_id: str, data: dict) -> None:
    with open(_enriched_path(book_id), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _coerce_str_list(value, max_len: int) -> list:
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()][:max_len]


def _coerce_enum(value, options: set, default: str) -> str:
    value = str(value or "").strip().lower()
    return value if value in options else default


def _validate(parsed: dict) -> dict:
    """Coerces a parsed AI response into the strict enrichment schema so a
    malformed field (wrong enum value, wrong type, out-of-range number)
    can't corrupt the permanent cache -- unrecognized values fall back to a
    safe default rather than being dropped or raising."""
    try:
        emotional_intensity = int(parsed.get("emotional_intensity"))
    except (TypeError, ValueError):
        emotional_intensity = 3
    emotional_intensity = max(1, min(5, emotional_intensity))

    return {
        "genre": _coerce_str_list(parsed.get("genre"), 3),
        "moods": _coerce_str_list(parsed.get("moods"), 4),
        "themes": _coerce_str_list(parsed.get("themes"), 5),
        "tropes": _coerce_str_list(parsed.get("tropes"), 5),
        "pacing": _coerce_enum(parsed.get("pacing"), PACING_OPTIONS, "moderate"),
        "reading_difficulty": _coerce_enum(parsed.get("reading_difficulty"), DIFFICULTY_OPTIONS, "moderate"),
        "emotional_intensity": emotional_intensity,
        "target_age": _coerce_enum(parsed.get("target_age"), TARGET_AGE_OPTIONS, "adult"),
        "writing_style": str(parsed.get("writing_style") or "").strip()[:200],
        "character_focus": str(parsed.get("character_focus") or "").strip()[:200],
        "ending_type": _coerce_enum(parsed.get("ending_type"), ENDING_TYPE_OPTIONS, "ambiguous"),
        "recommended_for": _coerce_str_list(parsed.get("recommended_for"), 4),
    }


def _extract_json_object(text: str) -> str:
    text = text.strip()
    match = _SEARCH_JSON_RE.search(text)
    return match.group(0) if match else text


_RATE_LIMIT_WAIT_RE = re.compile(r"try again in ([0-9.]+)s\b")
_MAX_RATE_LIMIT_RETRIES = 3


def _generate_enrichment(book: dict) -> dict | None:
    """Calls Groq for this book. Returns None (never caches) on a missing
    API key, a request failure, or a response that isn't valid JSON -- those
    are retried on the next call rather than permanently cached.

    A concurrent batch of new (uncached) enrichment calls can easily exceed
    Groq's free-tier tokens-per-minute budget -- rather than silently
    dropping those candidates to neutral scoring, a 429 is retried a few
    times using the server's own suggested wait time."""
    global _last_enrichment_error
    _last_enrichment_error = None

    client = _client()
    if client is None:
        _last_enrichment_error = "Add GROQ_API_KEY to .env to enable enrichment."
        return None

    prompt = ENRICHMENT_PROMPT_TEMPLATE.format(
        title=book.get("title") or "Unknown",
        author=book.get("author") or "Unknown",
        publisher=book.get("publisher") or "unknown",
        publication_year=book.get("publication_year") or "unknown",
        page_count=book.get("page_count") or "unknown",
        average_rating=book.get("average_rating") if book.get("average_rating") is not None else "unknown",
    )

    for attempt in range(_MAX_RATE_LIMIT_RETRIES + 1):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                temperature=0.4,
                max_tokens=700,
                response_format={"type": "json_object"},
                messages=[{"role": "user", "content": prompt}],
            )
            parsed = json.loads(_extract_json_object(response.choices[0].message.content))
            break
        except RateLimitError as exc:
            if attempt >= _MAX_RATE_LIMIT_RETRIES:
                _last_enrichment_error = f"Groq rate limit exceeded after {attempt} retries: {exc}"
                return None
            wait_match = _RATE_LIMIT_WAIT_RE.search(str(exc))
            time.sleep(min(float(wait_match.group(1)), 10.0) if wait_match else 2.0)
        except Exception as exc:
            _last_enrichment_error = f"Groq enrichment request failed: {exc}"
            return None

    if not isinstance(parsed, dict):
        _last_enrichment_error = "Groq returned a non-object response."
        return None

    return _validate(parsed)


def get_enriched_book(book_id: str) -> dict | None:
    """Returns this book's enriched metadata, generating and permanently
    caching it on first request. Returns None if book_id isn't in the
    master database, or if enrichment couldn't be generated (see
    get_last_enrichment_error() for why)."""
    cached = _load_enriched(book_id)
    if cached is not None:
        return cached

    book = get_book_by_id(book_id)
    if book is None:
        return None

    fields = _generate_enrichment(book)
    if fields is None:
        return None

    enriched = {
        "book_id": book_id,
        "title": book["title"],
        "author": book["author"],
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        **fields,
    }
    _save_enriched(book_id, enriched)
    return enriched
