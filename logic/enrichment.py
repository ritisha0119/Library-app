"""LoreQ's on-demand metadata enrichment pipeline.

Enriches a single master-database book (moods, themes, tropes, pacing, etc.)
via Gemini the first time it's asked for, then caches the result
permanently to database/enriched/<book_id>.json so it's never sent to the
model again. Does NOT bulk-enrich the ~257K-book master database -- only
whichever books the caller actually requests via get_enriched_book().

Migrated from OpenRouter to Gemini -- the OpenRouter account started
returning 402 Insufficient Credits, blocking enrichment entirely. Only this
file's provider call changed; the cache format, schema, and every public
function signature (get_enriched_book, get_or_enrich_by_metadata,
resolve_favorite_books) are unchanged, so logic/chatbot.py, logic/journal.py,
and logic/recommendation_engine.py all keep working without modification.
"""

import json
import logging
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FutureTimeoutError
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types

from logic import book_db

load_dotenv()
logger = logging.getLogger(__name__)

DATABASE_DIR = Path(__file__).resolve().parent.parent / "database"
ENRICHED_DIR = DATABASE_DIR / "enriched"
ENRICHED_DIR.mkdir(parents=True, exist_ok=True)

# "-latest" alias so this always resolves to Google's current stable Flash
# model rather than a hand-pinned version number -- confirmed live that the
# pinned model this app previously might have used (gemini-2.5-flash) is
# already retired for new callers, so hardcoding a specific version here
# would just repeat that problem later.
MODEL = "gemini-flash-latest"
_GEMINI_MAX_OUTPUT_TOKENS = 2000  # newer Gemini models spend an unpredictable
# chunk of this on internal "thinking" tokens before the visible JSON output,
# confirmed live (a trivial one-line prompt used 135 thinking tokens) -- a
# tight budget silently truncates the response mid-JSON rather than erroring.

PACING_OPTIONS = {"slow", "moderate", "fast"}
DIFFICULTY_OPTIONS = {"easy", "moderate", "challenging"}
TARGET_AGE_OPTIONS = {"children", "middle_grade", "young_adult", "adult"}
ENDING_TYPE_OPTIONS = {"happy", "bittersweet", "tragic", "ambiguous", "cliffhanger"}

# {categories}/{description} are only populated for books resolved via
# get_or_enrich_by_metadata (onboarding picks not in the local master DB) --
# for ordinary master-DB books they stay "unknown"/"" and the prompt reads
# exactly as it always has.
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
Categories (if known): {categories}
Description (if known): {description}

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

_MAX_RATE_LIMIT_RETRIES = 3
_RETRY_DELAY_RE = re.compile(r"retry in ([0-9.]+)s")

# Per-process, in-memory only -- a book whose enrichment call failed is not
# re-attempted (and re-failed, burning more quota) on every single request
# for _NEGATIVE_CACHE_TTL_SECONDS. Never written to database/enriched/*.json,
# so that directory's "always valid, complete data" contract is preserved.
_negative_cache: dict[str, float] = {}
_NEGATIVE_CACHE_TTL_SECONDS = 300


def is_configured() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


_gemini_client_instance = None


def _gemini_client():
    global _gemini_client_instance
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    if _gemini_client_instance is None:
        _gemini_client_instance = genai.Client(api_key=api_key)
    return _gemini_client_instance


def _call_gemini(prompt: str, temperature: float, max_output_tokens: int):
    """Returns (parsed_dict_or_None, error_or_None, is_retryable). Never
    raises -- same never-fail contract the rest of this app's AI calls use
    (see logic/ai_client.py's call_openrouter, the pattern this mirrors)."""
    client = _gemini_client()
    if client is None:
        return None, "Add GEMINI_API_KEY to .env to enable enrichment.", False

    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=genai_types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            ),
        )
    except genai_errors.APIError as exc:
        if exc.code in (429, 500, 503):
            # Gemini's 429 body includes its own suggested wait ("Please
            # retry in 46.8s") -- confirmed live this free-tier key's quota
            # is only 20 requests/minute, far tighter than a fixed short
            # backoff can absorb, so honor the model's own number rather
            # than guessing.
            match = _RETRY_DELAY_RE.search(exc.message or "")
            retry_after = min(float(match.group(1)), 65.0) if match else 15.0
        else:
            retry_after = None
        return None, f"Gemini request failed ({exc.code}): {exc.message}", retry_after
    except Exception as exc:  # network errors, etc.
        return None, f"Couldn't reach Gemini: {exc}", 5.0

    text = (response.text or "").strip()
    if not text:
        return None, "Gemini returned an empty response.", 5.0
    try:
        return json.loads(text), None, None
    except ValueError as exc:
        return None, f"Gemini returned malformed JSON: {exc}", 5.0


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


def _generate_enrichment(book: dict) -> dict | None:
    """Calls Gemini for this book. Returns None on a missing API key, a
    request failure, or a response that isn't valid JSON. Retries transient
    failures (429/500/503, network errors, malformed JSON) a few times with
    fixed backoff -- a concurrent batch of new (uncached) enrichment calls
    can easily exceed a free-tier budget, so retrying briefly beats
    silently dropping the candidate to neutral scoring."""
    if not is_configured():
        logger.warning("enrichment skipped for %r by %r: no GEMINI_API_KEY", book.get("title"), book.get("author"))
        return None

    prompt = ENRICHMENT_PROMPT_TEMPLATE.format(
        title=book.get("title") or "Unknown",
        author=book.get("author") or "Unknown",
        publisher=book.get("publisher") or "unknown",
        publication_year=book.get("publication_year") or "unknown",
        page_count=book.get("page_count") or "unknown",
        average_rating=book.get("average_rating") if book.get("average_rating") is not None else "unknown",
        categories=", ".join(book.get("categories") or []) or "unknown",
        description=(book.get("description") or "")[:500] or "unknown",
    )

    parsed = None
    for attempt in range(_MAX_RATE_LIMIT_RETRIES + 1):
        parsed, error, retry_after = _call_gemini(
            prompt, temperature=0.4, max_output_tokens=_GEMINI_MAX_OUTPUT_TOKENS,
        )
        if parsed is not None:
            break
        if retry_after is not None and attempt < _MAX_RATE_LIMIT_RETRIES:
            time.sleep(retry_after)
            continue
        logger.warning("enrichment failed for %r by %r: %s", book.get("title"), book.get("author"), error)
        return None

    if not isinstance(parsed, dict):
        logger.warning("enrichment failed for %r by %r: model returned a non-object response", book.get("title"), book.get("author"))
        return None

    return _validate(parsed)


def _generate_with_negative_cache(cache_key: str, book: dict) -> dict | None:
    failed_at = _negative_cache.get(cache_key)
    if failed_at is not None and time.time() - failed_at < _NEGATIVE_CACHE_TTL_SECONDS:
        return None
    fields = _generate_enrichment(book)
    if fields is None:
        _negative_cache[cache_key] = time.time()
        return None
    _negative_cache.pop(cache_key, None)
    return fields


def get_enriched_book(book_id: str) -> dict | None:
    """Returns this book's enriched metadata, generating and permanently
    caching it on first request. Returns None if book_id isn't in the
    master database, or if enrichment couldn't be generated (logged)."""
    cached = _load_enriched(book_id)
    if cached is not None:
        return cached

    book = get_book_by_id(book_id)
    if book is None:
        return None

    fields = _generate_with_negative_cache(book_id, book)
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


def get_or_enrich_by_metadata(
    title: str, author: str, google_id: str = "",
    categories: list | None = None, description: str = "",
) -> dict | None:
    """Enrichment for a book not present in the local master DB -- e.g. a
    recent/viral title the Goodreads/Book-Crossing snapshot predates.
    Cached permanently under a synthetic id derived from its Google Books
    id, using the same on-disk cache as get_enriched_book. Grounded with
    real Google Books categories/description already fetched at search
    time, for better classification than title/author alone."""
    synthetic_id = f"onb_{google_id}" if google_id else f"onb_{title.strip().lower()}_{author.strip().lower()}"
    cached = _load_enriched(synthetic_id)
    if cached is not None:
        return cached

    pseudo_book = {
        "title": title, "author": author,
        "categories": categories or [], "description": description or "",
    }
    fields = _generate_with_negative_cache(synthetic_id, pseudo_book)
    if fields is None:
        return None

    enriched = {
        "book_id": synthetic_id,
        "title": title,
        "author": author,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        **fields,
    }
    _save_enriched(synthetic_id, enriched)
    return enriched


def resolve_favorite_books(favorite_books: list, timeout: int = 8) -> list:
    """Resolves each onboarding Q4 pick to enrichment-quality metadata --
    local DB match first (reuses the normal cached-or-generate path), else
    a one-off grounded enrichment call using Google Books metadata already
    captured at search time. Runs concurrently (at most one call per book,
    ~3-10 books); a book that can't be resolved within `timeout` is
    skipped and logged, never blocks onboarding."""
    if not favorite_books:
        return []

    def _resolve_one(fb: dict):
        title = fb.get("title", "")
        author = fb.get("author", "")
        book_id = book_db.get_id_by_title_author(title, author)
        if book_id:
            return get_enriched_book(book_id)
        return get_or_enrich_by_metadata(
            title, author, fb.get("google_id", ""),
            categories=fb.get("categories"), description=fb.get("description"),
        )

    resolved = []
    with ThreadPoolExecutor(max_workers=min(10, len(favorite_books))) as executor:
        futures = {executor.submit(_resolve_one, fb): fb for fb in favorite_books}
        try:
            for future in as_completed(futures, timeout=timeout):
                fb = futures[future]
                try:
                    result = future.result()
                except Exception as exc:
                    logger.warning("failed to resolve favorite book %r by %r: %s", fb.get("title"), fb.get("author"), exc)
                    continue
                if result:
                    resolved.append(result)
                else:
                    logger.warning("no enrichment available for favorite book %r by %r", fb.get("title"), fb.get("author"))
        except FutureTimeoutError:
            logger.warning(
                "resolve_favorite_books timed out after %ss with %d/%d books resolved",
                timeout, len(resolved), len(favorite_books),
            )
    return resolved
