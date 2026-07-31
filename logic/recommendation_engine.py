"""AI recommendation engine for the Recommendations page.

Pipeline: build a taste profile from local data (works even with zero library
books, using quiz answers alone) -> ask Groq for real book titles spread across
several thematic sections -> resolve each one against Google Books, falling back
to Open Library (logic/book_matcher.py) -> score every resolved book into an
"AI Match %" -> cache the merged result for 24 hours (or until the library/quiz
changes, or a manual refresh) so we don't re-call Groq/Google Books constantly.
"""

import hashlib
import json
import math
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from difflib import SequenceMatcher

from dotenv import load_dotenv
from groq import Groq

from logic import book_matcher, storage, taste_profile

load_dotenv()

MODEL = "llama-3.3-70b-versatile"
FINGERPRINT_VERSION = 2
DEFAULT_COUNT = 40
CACHE_TTL_HOURS = 24

SECTION_ORDER = [
    "recommended", "genre_match", "hidden_gem", "trending",
    "readers_also_loved", "award_winner", "new_release",
]
SECTION_TITLES = {
    "recommended": "Recommended For You",
    "genre_match": "Because You Like {genre}",
    "hidden_gem": "Hidden Gems",
    "trending": "Trending",
    "readers_also_loved": "Readers Also Loved",
    "award_winner": "Award Winners",
    "new_release": "New Releases",
}

_LENGTH_BANDS = {
    "Quick, easy read": (0, 300),
    "Moderate": (250, 480),
    "Immersive, advanced read": (420, 10_000),
}

PROMPT_TEMPLATE = """You are an expert librarian recommending books based ONLY on this reader's profile.

Favorite genres: {genres}
Moods/vibes they enjoy: {moods}
Favorite themes: {themes}
Favorite authors: {favorite_authors}
Preferred pacing: {pacing}
Preferred reading length: {reading_level}
Recently added books: {recently_added}
Reading history (books they've finished): {reading_history}
Wishlist (books they want to read): {wishlist}
{signal_note}

Avoid genres they dislike: {disliked_genres}
Avoid authors they dislike: {disliked_authors}
Do NOT recommend any book already in their library or marked Not Interested:
{owned_titles}

Recommend {count} real, existing, published books for this reader, spread roughly
evenly across these 7 categories so they can be grouped into sections:
- "recommended": your single best overall picks for this specific reader
- "genre_match": strong matches for their single favorite genre specifically
- "hidden_gem": lesser-known books they likely haven't heard of but would love
- "trending": currently popular/buzzy books that fit their taste
- "readers_also_loved": books that readers with similar taste also loved
- "award_winner": award-winning books that fit their taste
- "new_release": books published in roughly the last 2 years that fit their taste

For each book, return:
- "title": the book's real title
- "author": the book's real author
- "genre": the book's primary genre
- "mood": one short mood/vibe descriptor (e.g. "emotional slow-burn", "fast-paced dark mystery")
- "reason": one short sentence explaining why it fits THIS reader specifically
- "section": one of the 7 category keys above

Never invent a title or author — only recommend books you're confident really exist.

Respond with ONLY valid JSON in this exact shape, nothing else, no markdown fences:
{{"recommendations": [{{"title": "string", "author": "string", "genre": "string", "mood": "string", "reason": "string", "section": "string"}}]}}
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


def _fmt_list(values, empty="none") -> str:
    return ", ".join(values) if values else empty


def generate_with_groq(profile: dict, count: int = DEFAULT_COUNT):
    """Returns a list of {'title','author','genre','mood','reason','section'} dicts, or []."""
    client = _client()
    if client is None:
        return []

    if profile.get("has_quiz_preferences") or profile.get("has_library"):
        signal_note = ""
    else:
        signal_note = (
            "This reader hasn't taken the preference quiz yet and has no library — "
            "recommend a well-rounded mix of widely acclaimed, popular books across "
            "major genres instead."
        )

    prompt = PROMPT_TEMPLATE.format(
        genres=_fmt_list(profile.get("genres")),
        moods=_fmt_list(profile.get("moods")),
        themes=_fmt_list(profile.get("themes")),
        favorite_authors=_fmt_list(profile.get("favoriteAuthors")),
        pacing=profile.get("pacing") or "unknown",
        reading_level=profile.get("readingLevel") or "unknown",
        recently_added=_fmt_list(profile.get("recently_added")),
        reading_history=_fmt_list(profile.get("reading_history")),
        wishlist=_fmt_list(profile.get("wishlist")),
        signal_note=signal_note,
        disliked_genres=_fmt_list(profile.get("disliked_genres")),
        disliked_authors=_fmt_list(profile.get("disliked_authors")),
        owned_titles=_fmt_list([f"{b['title']} by {b['author']}" for b in profile.get("owned_books", [])]),
        count=count,
    )

    try:
        response = client.chat.completions.create(
            model=MODEL,
            temperature=0.8,
            max_tokens=9000,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
        )
        parsed = json.loads(_extract_json_object(response.choices[0].message.content))
    except Exception:
        return []

    recs = parsed.get("recommendations", [])
    if not isinstance(recs, list):
        return []

    cleaned = []
    for r in recs:
        if not isinstance(r, dict):
            continue
        title = str(r.get("title") or "").strip()
        author = str(r.get("author") or "").strip()
        if not title:
            continue
        section = str(r.get("section") or "").strip()
        cleaned.append({
            "title": title,
            "author": author,
            "genre": str(r.get("genre") or "").strip(),
            "mood": str(r.get("mood") or "").strip(),
            "reason": str(r.get("reason") or "").strip(),
            "section": section if section in SECTION_ORDER else "recommended",
        })
    return cleaned


# ---------------------------------------------------------------------------
# Scoring: Genre 35% / Mood 25% / Reading Difficulty 10% / Popularity 15% / Rating 15%
# ---------------------------------------------------------------------------

def _genre_score(book_genres, profile_genres) -> float:
    if not profile_genres:
        return 0.5
    book_genres_l = [g.lower() for g in (book_genres or [])]
    if not book_genres_l:
        return 0.5
    profile_l = [g.lower() for g in profile_genres]
    # Scored against how much of what the BOOK is matches favorites, not how much
    # of the user's whole favorites list one single book happens to cover — a book
    # tagged only "Sci-Fi" should score near-perfect genre match for a Sci-Fi fan,
    # not get capped at 1/3 just because the user also likes Romance and Mystery.
    matches = sum(1 for bg in book_genres_l if any(pg in bg or bg in pg for pg in profile_l))
    return min(1.0, matches / len(book_genres_l))


def _mood_score(book_mood, book_description, profile_moods, profile_themes) -> float:
    signals = " ".join((profile_moods or []) + (profile_themes or [])).lower().strip()
    haystack = f"{book_mood or ''} {book_description or ''}".lower().strip()
    if not signals or not haystack:
        return 0.5
    return SequenceMatcher(None, signals, haystack[:300]).ratio()


def _difficulty_score(page_count, reading_level) -> float:
    if not page_count:
        return 0.5
    lo, hi = _LENGTH_BANDS.get(reading_level, (0, 10_000))
    if lo <= page_count <= hi:
        return 1.0
    distance = min(abs(page_count - lo), abs(page_count - hi))
    return max(0.0, 1.0 - distance / 400)


def _popularity_score(ratings_count) -> float:
    if not ratings_count:
        return 0.0
    return min(1.0, math.log10(ratings_count + 1) / 4.0)


def _rating_score(average_rating) -> float:
    if average_rating is None:
        return 0.5
    return max(0.0, min(1.0, average_rating / 5.0))


def compute_ai_match(book: dict, profile: dict) -> int:
    genre = _genre_score(book.get("genre"), profile.get("genres"))
    mood = _mood_score(book.get("mood"), book.get("description"), profile.get("moods"), profile.get("themes"))
    difficulty = _difficulty_score(book.get("page_count"), profile.get("readingLevel"))
    popularity = _popularity_score(book.get("ratings_count"))
    rating = _rating_score(book.get("average_rating"))

    combined = 0.35 * genre + 0.25 * mood + 0.10 * difficulty + 0.15 * popularity + 0.15 * rating

    disliked_genres = {g.lower() for g in profile.get("disliked_genres", [])}
    disliked_authors = {a.lower() for a in profile.get("disliked_authors", [])}
    if any(g.lower() in disliked_genres for g in (book.get("genre") or []) if isinstance(book.get("genre"), list)):
        combined *= 0.5
    if (book.get("author") or "").lower() in disliked_authors:
        combined *= 0.3

    combined = max(0.0, min(1.0, combined))
    # The mood/difficulty sub-scores are inherently fuzzy text/number comparisons
    # that rarely hit a clean 1.0 even for a genuinely great match, which would
    # otherwise make every "AI Match %" read as an unimpressively middling number.
    # A gentle sqrt stretch preserves ordering (monotonic) while making a clearly
    # good match actually look like one.
    return round((combined ** 0.6) * 100)


def enrich_with_sources(groq_recs: list, existing_keys: set, profile: dict, target_count: int = DEFAULT_COUNT):
    """Resolves each Groq guess via Google Books, falling back to Open Library,
    scores it, and drops anything unresolved, already-owned, or disliked.

    Resolution is I/O-bound (each guess can cost several HTTP calls across two
    APIs), so a batch of 60-100+ guesses is resolved concurrently rather than
    one at a time — otherwise reaching 40+ real books takes minutes.
    """
    disliked_titles = profile.get("disliked_titles", set())

    def resolve(rec):
        return rec, book_matcher.find_best_match_with_fallback(rec["title"], rec["author"])

    with ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(resolve, groq_recs))

    resolved = []
    seen_ids = set()
    seen_keys = set()

    for rec, match in results:
        if len(resolved) >= target_count:
            break
        if not match:
            continue
        book, _similarity = match

        gid = book.get("google_id")
        key = (book["title"].strip().lower(), book["author"].strip().lower())
        if not gid or gid in seen_ids or key in seen_keys or key in existing_keys:
            continue
        if key[0] in disliked_titles:
            continue

        seen_ids.add(gid)
        seen_keys.add(key)

        merged = dict(book)
        merged["reason"] = rec.get("reason", "")
        merged["mood"] = rec.get("mood", "")
        merged["section"] = rec.get("section", "recommended")
        merged["ai_match"] = compute_ai_match(merged, profile)
        resolved.append(merged)

    return resolved


def group_into_sections(recs: list) -> dict:
    """Returns {section_key: [recs...]}. Each book appears in exactly one
    section so its card and controls are never shown twice: books Groq tagged
    for a specific section go there, and 'recommended' picks up everything
    else, ranked by AI Match."""
    all_sorted = sorted(recs, key=lambda r: r.get("ai_match", 0), reverse=True)
    sections = {}
    for key in SECTION_ORDER:
        if key == "recommended":
            continue
        bucket = [r for r in all_sorted if r.get("section") == key]
        if bucket:
            sections[key] = bucket

    tagged_ids = {r["google_id"] for bucket in sections.values() for r in bucket}
    leftover = [r for r in all_sorted if r["google_id"] not in tagged_ids]
    sections["recommended"] = leftover or all_sorted
    return sections


def compute_fingerprint() -> str:
    books = storage.load_books()
    dna = storage.load_profile().get("reading_dna", {})
    dislikes_count = len(storage.load_dislikes())
    payload = {
        "v": FINGERPRINT_VERSION,
        "books": sorted(
            [{"id": b["id"], "status": b["status"], "rating": b.get("rating")} for b in books],
            key=lambda x: x["id"],
        ),
        "dna": dna,
        "dislikes_count": dislikes_count,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _cache_is_fresh(cache: dict, current_fp: str) -> bool:
    if not cache.get("recommendations"):
        return False
    if cache.get("fingerprint") != current_fp:
        return False
    generated_at = cache.get("generated_at")
    if not generated_at:
        return False
    try:
        generated_time = datetime.fromisoformat(generated_at)
    except ValueError:
        return False
    return datetime.now() - generated_time < timedelta(hours=CACHE_TTL_HOURS)


def get_recommendations(force_refresh: bool = False, count: int = DEFAULT_COUNT):
    """Returns (recommendations, error_or_None). Always attempts generation, even
    with an empty library — falls back to a quiz-only (or fully generic) profile.
    Cache is valid for 24h as long as the library/quiz/dislikes haven't changed."""
    cache = storage.load_recommendations_cache()
    current_fp = compute_fingerprint()

    if not force_refresh and _cache_is_fresh(cache, current_fp):
        return cache["recommendations"], None

    if not is_configured():
        note = "Add GROQ_API_KEY to .env to generate recommendations." if not cache.get("recommendations") else None
        return cache.get("recommendations", []), note

    profile = taste_profile.build_user_profile()
    # Buffer for resolution attrition, capped so the request stays within Groq's
    # per-request token budget (see max_tokens in generate_with_groq).
    request_count = min(count * 2, 80)
    groq_recs = generate_with_groq(profile, count=request_count)

    if groq_recs:
        existing_keys = {(b["title"].strip().lower(), b["author"].strip().lower()) for b in storage.load_books()}
        enriched = enrich_with_sources(groq_recs, existing_keys, profile, target_count=count)
    else:
        enriched = []

    if not enriched:
        error = (
            "Couldn't refresh recommendations right now — showing your last saved ones."
            if cache.get("recommendations")
            else "Couldn't generate recommendations right now. Try again in a moment."
        )
        cache["last_error"] = error
        storage.save_recommendations_cache(cache)
        return cache.get("recommendations", []), error

    new_cache = {
        "fingerprint": current_fp,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "recommendations": enriched,
        "last_error": None,
    }
    storage.save_recommendations_cache(new_cache)
    return enriched, None
