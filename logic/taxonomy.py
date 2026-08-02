"""Taxonomy layer for recommendation filter matching.

The enrichment cache stores a book's genre/mood/theme/trope tags as flat,
LLM-generated free-text lists (2-5 words each, chosen somewhat arbitrarily
per book -- see logic/enrichment.py's schema). Exact-string filter matching
against that sparse vocabulary produces false negatives: two editions of
the same book, enriched independently, can come back with different mood
words for the same underlying tone (e.g. "dark" vs. "melancholic" for a
book most readers would call dark). This module doesn't change what gets
stored -- it expands a user-facing filter selection (e.g. "Dark") into a
cluster of related terms before matching, and normalizes a raw enrichment
record into one stable internal shape so the recommendation engine doesn't
care whether it's reading today's flat lists or a future richer schema.

Nothing here touches database/enriched/*.json or logic/enrichment.py's
generation pipeline -- expansion and normalization both happen only in
memory, at read time, for scoring/filtering.
"""

# Each table maps a lowercased filter option to the cluster of related
# terms to match against (always includes the option itself). Covers every
# option in recommendation_engine.py's FILTER_GENRE_OPTIONS/
# FILTER_MOOD_OPTIONS/FILTER_THEME_OPTIONS so nothing is left unexpanded.

GENRE_TAXONOMY = {
    "mystery": ["mystery", "murder mystery", "detective fiction", "crime", "whodunit", "cozy mystery"],
    "thriller": ["thriller", "psychological thriller", "crime thriller", "suspense", "romantic thriller", "legal thriller"],
    "romance": [
        "romance", "contemporary romance", "dark romance", "fantasy romance", "historical romance",
        "sports romance", "paranormal romance", "romantic comedy", "gothic romance", "romantic suspense",
        "psychological romance", "romantic thriller", "new adult romance", "romantic fiction",
    ],
    "fantasy": [
        "fantasy", "epic fantasy", "high fantasy", "urban fantasy", "dark fantasy", "fantasy romance",
        "young adult fantasy", "magical realism", "sword and sorcery", "fairy tale retelling",
    ],
    "sci-fi": ["sci-fi", "science fiction", "space opera", "dystopian", "cyberpunk", "post-apocalyptic"],
    "historical fiction": ["historical fiction", "historical romance", "war fiction", "family saga", "period drama"],
    "horror": ["horror", "gothic fiction", "supernatural fiction", "psychological horror", "gothic horror", "paranormal horror"],
    "literary fiction": ["literary fiction", "psychological fiction", "philosophical fiction", "contemporary fiction"],
    "young adult": ["young adult", "ya", "coming of age", "teen fiction", "young adult fantasy", "young adult romance"],
    "contemporary": ["contemporary", "contemporary romance", "contemporary fiction", "literary fiction"],
    "dark academia": ["dark academia", "gothic fiction", "literary fiction", "academic mystery"],
    "classics": ["classic", "classics", "literary classic"],
    "dystopian": ["dystopian", "science fiction", "post-apocalyptic", "speculative fiction"],
}

MOOD_TAXONOMY = {
    "dark": [
        "dark", "gothic", "gothic fiction", "dark romance", "psychological thriller", "psychological fiction",
        "suspenseful", "brooding", "haunting", "disturbing", "obsession", "obsessive",
        "morally grey characters", "morally grey", "tense", "sinister", "twisted", "unsettling",
    ],
    "cozy": ["cozy", "heartwarming", "comforting", "wholesome", "gentle", "feel-good"],
    "emotional": ["emotional", "sentimental", "heartfelt", "poignant", "moving", "tearjerker"],
    "fast-paced": ["fast-paced", "action-packed", "gripping", "page-turner", "propulsive"],
    "slow burn": ["slow burn", "slow-paced", "unhurried", "atmospheric", "character-driven"],
    "suspenseful": ["suspenseful", "tense", "thrilling", "nail-biting", "gripping"],
    "funny": ["funny", "humorous", "witty", "comedic", "lighthearted", "humor"],
    "heartwarming": ["heartwarming", "wholesome", "uplifting", "comforting", "feel-good"],
    "sad": ["sad", "melancholic", "tragic", "heartbreaking", "somber", "bittersweet"],
    "inspirational": ["inspirational", "uplifting", "motivational", "empowering", "hopeful"],
    "thought provoking": ["thought provoking", "thought-provoking", "philosophical", "introspective", "reflective"],
}

THEME_TAXONOMY = {
    "found family": ["found family", "chosen family", "friendship", "belonging"],
    "enemies to lovers": ["enemies to lovers", "rivals to lovers", "hate to love", "forbidden love"],
    "survival": ["survival", "endurance", "resilience", "against the odds"],
    "magic": ["magic", "magical", "supernatural", "witchcraft", "sorcery"],
    "space": ["space", "space opera", "interstellar", "space travel"],
    "crime": ["crime", "criminal underworld", "heist", "organized crime"],
    "murder mystery": ["murder mystery", "murder", "whodunit", "detective", "investigation"],
    "revenge": ["revenge", "vengeance", "retribution"],
    "politics": ["politics", "political intrigue", "power struggle", "court intrigue"],
    "time travel": ["time travel", "time loop", "alternate timeline"],
    "friendship": ["friendship", "found family", "loyalty", "camaraderie"],
    "coming of age": ["coming of age", "coming-of-age", "growing up", "self-discovery"],
    "mental health": ["mental health", "trauma", "healing", "psychological struggle", "grief"],
}

_ALL_TAXONOMIES = (GENRE_TAXONOMY, MOOD_TAXONOMY, THEME_TAXONOMY)


def expand(term: str) -> list:
    """Returns the related-term cluster for a filter option (always
    includes the term itself, lowercased). Falls back to just the term
    when it isn't in any taxonomy table (e.g. a future filter option this
    module hasn't been extended to cover yet -- degrades to today's
    exact-match behavior rather than failing)."""
    key = (term or "").strip().lower()
    if not key:
        return []
    for table in _ALL_TAXONOMIES:
        if key in table:
            return table[key]
    return [key]


def expand_all(terms: list) -> set:
    expanded = set()
    for t in terms or []:
        expanded.update(x.lower() for x in expand(t))
    return expanded


def normalize_enrichment(raw: dict) -> dict:
    """Adapts a raw enrichment record (from database/enriched/*.json, or a
    freshly-generated one) into one stable internal shape. Today's schema
    is a flat list per field -- read as-is. Prefers forward-looking richer
    keys if a future enrichment schema adds them (e.g. a primary_genre +
    subgenres split, or per-mood intensity), falling back to the flat list
    when absent, so old and new enrichment records normalize identically
    without a cache migration. Never writes anything back to disk."""
    raw = raw or {}

    if "primary_genre" in raw or "subgenres" in raw:
        genre = [g for g in ([raw.get("primary_genre")] + list(raw.get("subgenres") or [])) if g]
    else:
        genre = list(raw.get("genre") or [])

    if isinstance(raw.get("moods"), dict):
        # Forward-compat: a future {mood: intensity} shape collapses to
        # its keys for matching purposes -- intensity isn't used yet.
        moods = list(raw["moods"].keys())
    else:
        moods = list(raw.get("moods") or [])

    return {
        "genre": genre,
        "moods": moods,
        "themes": list(raw.get("themes") or []),
        "tropes": list(raw.get("tropes") or []),
        "pacing": raw.get("pacing"),
        "reading_difficulty": raw.get("reading_difficulty"),
        "recommended_for": list(raw.get("recommended_for") or []),
    }
