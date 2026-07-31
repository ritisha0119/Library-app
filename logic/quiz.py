"""Reader Preference Quiz (4 questions) and Reading DNA derivation."""

QUESTIONS = [
    {
        "key": "genres",
        "question": "Which genres do you enjoy most? (pick up to 3)",
        "type": "multiselect",
        "options": ["Fantasy", "Mystery", "Romance", "Sci-Fi", "Thriller",
                    "Historical Fiction", "Horror", "Non-fiction"],
        "max_choices": 3,
    },
    {
        "key": "pace",
        "question": "What pace do you like your books to move at?",
        "type": "select",
        "options": ["Fast-paced", "Steady", "Slow & immersive"],
    },
    {
        "key": "draw",
        "question": "What usually pulls you into a story?",
        "type": "select",
        "options": [
            "Big emotions & feelings",
            "Plot twists & mystery",
            "Big ideas & world-building",
            "Humor & light-heartedness",
        ],
    },
    {
        "key": "length",
        "question": "What's your ideal book length?",
        "type": "select",
        "options": ["Short (under 250 pages)", "Medium (250-450 pages)", "Long (450+ pages)"],
    },
]

_GENRE_THEMES = {
    "Fantasy": ["Magic", "Found Family", "Epic Quests"],
    "Mystery": ["Mystery", "Secrets", "Twists"],
    "Romance": ["Found Family", "Slow Burn", "Second Chances"],
    "Sci-Fi": ["Technology", "Future Worlds", "Big Ideas"],
    "Thriller": ["Suspense", "Twists", "High Stakes"],
    "Historical Fiction": ["War & Survival", "Real Events", "Coming of Age"],
    "Horror": ["Fear", "The Unknown", "Survival"],
    "Non-fiction": ["Real Life", "Self Growth", "Big Ideas"],
}

_DRAW_TO_DEPTH = {
    "Big emotions & feelings": "High",
    "Plot twists & mystery": "Medium",
    "Big ideas & world-building": "Medium",
    "Humor & light-heartedness": "Low",
}

_READER_TYPES = {
    ("Fantasy", "Fast-paced"): "The Curious Explorer",
    ("Fantasy", "Slow & immersive"): "The World Wanderer",
    ("Mystery", "Fast-paced"): "The Puzzle Solver",
    ("Romance", "Slow & immersive"): "The Hopeless Romantic",
    ("Sci-Fi", "Steady"): "The Visionary",
    ("Thriller", "Fast-paced"): "The Thrill Seeker",
    ("Horror", "Fast-paced"): "The Fearless Reader",
    ("Non-fiction", "Steady"): "The Lifelong Learner",
}

_DEFAULT_READER_TYPE = "The Curious Explorer"


def build_reading_dna(answers: dict) -> dict:
    genres = answers.get("genres") or []
    pace = answers.get("pace") or "Steady"
    draw = answers.get("draw") or "Plot twists & mystery"
    length = answers.get("length") or "Medium (250-450 pages)"

    themes = []
    for g in genres:
        for t in _GENRE_THEMES.get(g, []):
            if t not in themes:
                themes.append(t)
    themes = themes[:5]

    top_genre = genres[0] if genres else "Fantasy"
    reader_type = _READER_TYPES.get((top_genre, pace), _DEFAULT_READER_TYPE)

    book_length = length.split(" ")[0]

    return {
        "primary_genres": genres,
        "preferred_pace": pace,
        "emotional_depth": _DRAW_TO_DEPTH.get(draw, "Medium"),
        "book_length": book_length,
        "favorite_themes": themes,
        "reader_type": reader_type,
    }
