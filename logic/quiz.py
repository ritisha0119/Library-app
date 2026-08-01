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
        # second migration. preferred_pace/book_length have no equivalent
        # question in this quiz anymore, so they're left empty.
        "primary_genres": genres,
        "preferred_pace": "",
        "emotional_depth": _MOOD_TO_DEPTH.get(mood, "Medium"),
        "book_length": "",
        "favorite_themes": elements,
        "reader_type": _READER_TYPES.get(top_genre, _DEFAULT_READER_TYPE),
        # New signal this quiz collects that the old one didn't.
        "favorite_elements": elements,
        "reading_mood": mood,
        "favorite_books": books,
    }
