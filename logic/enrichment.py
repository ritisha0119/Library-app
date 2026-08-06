"""LoreQ's on-demand metadata enrichment pipeline.

Enriches a single master-database book (moods, themes, tropes, pacing, etc.)
via a local Ollama model the first time it's asked for, then caches the
result permanently to database/enriched/<book_id>.json so it's never sent to
the model again. Does NOT bulk-enrich the ~257K-book master database --
only whichever books the caller actually requests via get_enriched_book()
(see database/enrich_remaining.py for the separate, explicit opt-in batch
job that gradually works through the rest of the catalog in the background).

Migrated from Gemini to a local Ollama instance (qwen3:8b) -- runs fully
offline, no API key, no quota. Only this file's provider call changed; the
cache format, schema, and every public function signature
(get_enriched_book, get_or_enrich_by_metadata, resolve_favorite_books) are
unchanged, so logic/chatbot.py, logic/journal.py, and
logic/recommendation_engine.py all keep working without modification.

Confirmed live: this is CPU-bound local inference, not GPU-accelerated --
roughly 10s per output token measured on this machine, so a single 12-field
enrichment response can take several minutes. There is no rate limit to
retry around (unlike the OpenRouter/Gemini providers this replaced); a
failure here is almost always Ollama not running or a genuinely slow
response, not something a short backoff fixes, so retries are limited and
mostly guard against transient connection blips.
"""

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as FutureTimeoutError
from datetime import datetime
from pathlib import Path

import requests

from logic import book_db

logger = logging.getLogger(__name__)

DATABASE_DIR = Path(__file__).resolve().parent.parent / "database"
ENRICHED_DIR = DATABASE_DIR / "enriched"
ENRICHED_DIR.mkdir(parents=True, exist_ok=True)

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "qwen3:8b"
_OLLAMA_TIMEOUT_SECONDS = 3600  # confirmed live: this machine runs the model
# on CPU only (size_vram: 0 in `ollama ps`, no GPU detected), measured at
# roughly 10s per output token -- a single 12-field enrichment response can
# take 30-70+ minutes. This is a hardware ceiling, not a code bug.
_OLLAMA_NUM_PREDICT = 800  # safety ceiling on output length, not a tight
# budget -- unlike the Gemini provider this replaced, no hidden "thinking"
# tokens were observed eating into this, so it's just a runaway-generation
# guard, not a truncation risk in normal operation.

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

_MAX_RATE_LIMIT_RETRIES = 1  # not a rate-limit provider anymore -- this only
# guards against a transient connection blip, not something worth retrying
# many times against a compute-bound local model (retrying slow == still slow).
_RETRY_DELAY_SECONDS = 3.0

# Per-process, in-memory only -- a book whose enrichment call failed is not
# re-attempted (and re-failed) on every single request for
# _NEGATIVE_CACHE_TTL_SECONDS. Never written to database/enriched/*.json, so
# that directory's "always valid, complete data" contract is preserved.
_negative_cache: dict[str, float] = {}
_NEGATIVE_CACHE_TTL_SECONDS = 300


def is_configured() -> bool:
    """Whether the local Ollama server is actually reachable right now --
    there's no API key for a local provider, so this is a real connectivity
    check instead."""
    try:
        resp = requests.get("http://localhost:11434/api/tags", timeout=3)
        return resp.status_code == 200
    except requests.RequestException:
        return False


def _call_ollama(prompt: str, temperature: float):
    """Returns (parsed_dict_or_None, error_or_None, is_retryable). Never
    raises -- same never-fail contract the rest of this app's AI calls use."""
    try:
        resp = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL, "prompt": prompt, "stream": False, "format": "json",
                "options": {"temperature": temperature, "num_predict": _OLLAMA_NUM_PREDICT},
            },
            timeout=_OLLAMA_TIMEOUT_SECONDS,
        )
    except requests.ConnectionError:
        return None, "Couldn't reach Ollama at localhost:11434 -- is `ollama serve` running?", True
    except requests.Timeout:
        return None, f"Ollama request timed out after {_OLLAMA_TIMEOUT_SECONDS}s.", False
    except requests.RequestException as exc:
        return None, f"Couldn't reach Ollama: {exc}", True

    if resp.status_code != 200:
        return None, f"Ollama request failed ({resp.status_code}): {resp.text[:200]}", False

    try:
        data = resp.json()
    except ValueError as exc:
        return None, f"Ollama returned a malformed response envelope: {exc}", False

    text = (data.get("response") or "").strip()
    if not text:
        return None, "Ollama returned an empty response.", True
    try:
        return json.loads(text), None, None
    except ValueError as exc:
        return None, f"Ollama returned malformed JSON: {exc}", False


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
    """Calls the local Ollama model for this book. Returns None if Ollama
    isn't reachable, the request fails, or the response isn't valid JSON.
    Retries a transient connection blip once; a slow-but-working response
    is not something a retry helps with (see module docstring)."""
    if not is_configured():
        logger.warning(
            "enrichment skipped for %r by %r: Ollama not reachable at localhost:11434",
            book.get("title"), book.get("author"),
        )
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
        parsed, error, is_retryable = _call_ollama(prompt, temperature=0.4)
        if parsed is not None:
            break
        if is_retryable and attempt < _MAX_RATE_LIMIT_RETRIES:
            time.sleep(_RETRY_DELAY_SECONDS)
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
    skipped and logged, never blocks onboarding.

    8s matches the old OpenRouter/Gemini providers' real-API-call latency,
    enough for fast local cache hits to resolve. It is NOT enough for a
    *newly generated* enrichment on this machine's measured Ollama
    throughput (CPU-only, ~10s/output-token, 30-70+ minutes for one
    uncached book) -- that's fine, this timeout-and-skip design is exactly
    the safety valve meant for a slow/unavailable provider, so onboarding
    still completes normally with those books simply left unresolved
    (recommendation scoring already degrades gracefully when
    favorite_books_enriched is empty). Newly added books not yet in the
    local DB will still pick up real enrichment later via Phase 2
    (recommendation candidate pools) or Phase 4
    (database/enrich_remaining.py) once Ollama has had time to process
    them in the background.

    CRITICAL: does NOT use `with ThreadPoolExecutor(...) as executor`.
    That context manager's __exit__ calls shutdown(wait=True), which
    blocks until every submitted thread finishes -- completely defeating
    the `timeout` on as_completed() below, since Python can't forcibly
    kill a running thread. A single uncached book was silently turning an
    "8 second" (or, before this fix, "90 second") wait into a 30-70+
    *minute* freeze of the whole app (Streamlit is single-threaded).
    shutdown(wait=False) lets this function return on schedule while the
    straggler(s) keep running in the background -- their result still
    gets cached via _save_enriched for next time, so no work is wasted."""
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
    executor = ThreadPoolExecutor(max_workers=min(10, len(favorite_books)))
    try:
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
    finally:
        executor.shutdown(wait=False)
    return resolved
