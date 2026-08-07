"""Reading DNA model: the onboarding question data and the pure function that
turns raw answers into the saved Reading DNA dict (logic/onboarding.py owns
the screens/flow; this module owns what's being asked and what it means).
"""

GENRE_OPTIONS = [
    {"label": "Romance", "icon": "❤️"},
    {"label": "Thriller & Mystery", "icon": "🔪"},
    {"label": "Fantasy", "icon": "🐉"},
    {"label": "Science Fiction", "icon": "🚀"},
    {"label": "Horror", "icon": "😱"},
    {"label": "Comedy", "icon": "😂"},
    {"label": "Emotional", "icon": "🥹"},
    {"label": "Adventure", "icon": "🌍"},
    {"label": "Classics", "icon": "📖"},
    {"label": "Crime", "icon": "🕵️"},
    {"label": "Historical Fiction", "icon": "🏛️"},
    {"label": "Literary Fiction", "icon": "✍️"},
    {"label": "Self Help", "icon": "🧘"},
    {"label": "Business & Finance", "icon": "💼"},
    {"label": "Psychology", "icon": "🧠"},
    {"label": "Science", "icon": "🔬"},
    {"label": "History", "icon": "📜"},
    {"label": "Philosophy", "icon": "🌐"},
]

ELEMENT_OPTIONS = [
    {"label": "Romance & Chemistry", "icon": "❤️"},
    {"label": "Plot Twists", "icon": "😲"},
    {"label": "Strong Characters", "icon": "👥"},
    {"label": "World-building", "icon": "🌍"},
    {"label": "Emotional Moments", "icon": "🥹"},
    {"label": "Fast-paced Action", "icon": "⚡"},
    {"label": "Mystery & Suspense", "icon": "🔍"},
    {"label": "Beautiful Writing", "icon": "🖋️"},
    {"label": "Thought-provoking Ideas", "icon": "🧠"},
    {"label": "Humor", "icon": "😂"},
]

MOOD_OPTIONS = [
    {"label": "Cozy & Comforting", "icon": "😌"},
    {"label": "Romantic", "icon": "❤️"},
    {"label": "Dark & Intense", "icon": "😈"},
    {"label": "Mind-bending", "icon": "🌀"},
    {"label": "Emotional", "icon": "🥹"},
    {"label": "Epic Adventure", "icon": "⚔️"},
    {"label": "Suspenseful", "icon": "😰"},
    {"label": "Funny", "icon": "😂"},
    {"label": "I read anything", "icon": "📚"},
]

_MOOD_TO_DEPTH = {
    "Cozy & Comforting": "Low",
    "Romantic": "Medium",
    "Dark & Intense": "High",
    "Mind-bending": "High",
    "Emotional": "High",
    "Epic Adventure": "Medium",
    "Suspenseful": "Medium",
    "Funny": "Low",
    "I read anything": "Medium",
}

_READER_TYPES = {
    "Romance": "The Hopeless Romantic",
    "Thriller & Mystery": "The Puzzle Solver",
    "Fantasy": "The World Wanderer",
    "Science Fiction": "The Visionary",
    "Horror": "The Fearless Reader",
    "Comedy": "The Joy Seeker",
    "Emotional": "The Deep Feeler",
    "Adventure": "The Curious Explorer",
    "Classics": "The Timeless Reader",
    "Crime": "The Detective",
    "Historical Fiction": "The Time Traveler",
    "Literary Fiction": "The Storyteller's Scholar",
    "Self Help": "The Growth Seeker",
    "Business & Finance": "The Strategist",
    "Psychology": "The Mind Reader",
    "Science": "The Knowledge Hunter",
    "History": "The Chronicler",
    "Philosophy": "The Deep Thinker",
}
_DEFAULT_READER_TYPE = "The Curious Reader"


def build_reading_dna(answers: dict) -> dict:
    """answers: {"genres": [...up to 3], "elements": [...up to 3],
    "mood": "single string", "books": [{"title","author","cover_url","google_id"}...]}."""
    genres = answers.get("genres") or []
    elements = answers.get("elements") or []
    mood = answers.get("mood") or ""
    books = answers.get("books") or []

    top_genre = genres[0] if genres else None

    return {
        # Existing shape logic/taste_profile.py and logic/recommendation_engine.py
        # already depend on -- kept so the recommendation pipeline needs no
        # second migration.
        "primary_genres": genres,
        "emotional_depth": _MOOD_TO_DEPTH.get(mood, "Medium"),
        "favorite_themes": elements,
        "reader_type": _READER_TYPES.get(top_genre, _DEFAULT_READER_TYPE),
        # New signal this quiz collects that the old one didn't.
        "favorite_elements": elements,
        "reading_mood": mood,
        "favorite_books": books,
    }


def dna_display_items(dna: dict) -> list:
    """Ordered (label, value, kind) items for any page that shows a reader's
    Reading DNA -- single source of truth for which fields matter and what
    order they appear in, shared by logic/onboarding.py's reveal screen and
    pages/5_Dashboard.py's Reading DNA card so the two never drift apart.

    Uses dna["favorite_books"] (the user's raw Q4 picks, always saved) --
    never dna["favorite_books_enriched"], which can be empty if background
    enrichment timed out (see logic/enrichment.py::resolve_favorite_books).
    Fields are simply omitted when empty (e.g. Q4 was skipped), never shown
    as a blank/empty row."""
    items = []
    if dna.get("reader_type"):
        items.append({"label": "Reader Type", "value": dna["reader_type"], "kind": "text"})
    if dna.get("primary_genres"):
        items.append({"label": "Favorite Genres", "value": dna["primary_genres"], "kind": "chips"})
    if dna.get("favorite_themes"):
        items.append({"label": "What You Love", "value": dna["favorite_themes"], "kind": "chips"})
    if dna.get("reading_mood"):
        items.append({"label": "Reading Mood", "value": dna["reading_mood"], "kind": "text"})
    if dna.get("favorite_books"):
        items.append({
            "label": "Favorite Books",
            "value": [b.get("title", "") for b in dna["favorite_books"] if b.get("title")],
            "kind": "chips",
        })
    return items
