# LoreQ AI — Project Proposal
### "Where Every Book Finds Its Reader"

**Prepared for:** School project (Class 12) — AI Librarian App
**Status:** Design & planning stage — no code written yet
**Source requirement:** `LoreQ AI app.pdf`

---

## 1. What this app is

LoreQ AI is a personal AI librarian. A reader can:

- build a digital library of the books they own or want to read,
- get a short quiz that generates a **Reading DNA** profile,
- receive book recommendations based on that profile,
- chat with an AI "Reading Companion" about their books,
- track reading progress on a dashboard,
- rate/wishlist books, and
- get mood-based book playlists.

This document turns the requirement PDF into something buildable: an architecture, a tech stack sized for a student project, the software you need to install, and a phased build plan. **No app code is written yet** — step 6 is a green light for that, once this proposal looks right to you.

> **One inconsistency worth flagging:** page 3 of the PDF says the opening quiz can have "up to 10 questions," but page 4 (the definitive feature list) caps the **Reader Preference Quiz at 3–4 questions**. This proposal follows page 4 (the feature list) since it's the authoritative scope — 3–4 questions, fast onboarding. Easy to expand later if you want the fuller 10-question version.

---

## 2. Tech stack (decisions made together)

| Layer | Choice | Why |
|---|---|---|
| Language | **Python 3.11+** | As requested — one language for everything. |
| UI | **Streamlit** | Turns Python scripts into a browser-based app with almost no HTML/CSS/JS. Runs locally at `http://localhost:8501`. |
| Data storage | **Plain JSON files** | No database server, no SQL — just Python dictionaries saved to `.json` files. Easy to open, read, and debug by hand. |
| AI chatbot ("Reading Companion") | **Anthropic Claude API** (`claude-haiku-4-5`) | Real conversational AI, not a canned script. Haiku is the fast/cheap model — plenty for book chat, keeps API cost near-zero for a school project. |
| Bookshelf Scanner (OCR) | **Tesseract OCR** + `pytesseract` + `Pillow`/`OpenCV` | Best-effort text extraction from a shelf photo. Flagged as experimental (see §6). |
| Book metadata / search | **Google Books API** | Free, no login required for normal use, returns title/author/genre/cover/description from a search string. Powers the search bar and fills in book details after OCR. |
| Recommendation engine | **Rule-based scoring in Python** | Matches Reading DNA (genres, pace, themes) against library/catalog data with a simple point system. Deliberately *not* machine learning — transparent, debuggable, and appropriate for the "basic technology" brief. |

---

## 3. Architecture

```mermaid
flowchart TB
    subgraph UI["Streamlit UI (pages)"]
        P1[Onboarding Quiz]
        P2[Library / Search & Add]
        P3[Bookshelf Scanner]
        P4[AI Reading Companion Chat]
        P5[Dashboard]
        P6[Mood Playlists]
    end

    subgraph LOGIC["Application logic (Python modules)"]
        quiz[quiz.py]
        library[library.py]
        recommender[recommender.py]
        scanner[scanner.py]
        chatbot[chatbot.py]
        bookapi[book_api.py]
        dashboard[dashboard.py]
        storage[storage.py]
    end

    subgraph DATA["Local data (JSON files)"]
        books[(books.json)]
        profile[(user_profile.json)]
        chat[(chat_history.json)]
    end

    subgraph EXT["External services"]
        claude[Anthropic Claude API]
        googlebooks[Google Books API]
        tesseract[Tesseract OCR engine]
    end

    P1 --> quiz --> storage --> profile
    P2 --> library --> bookapi --> googlebooks
    library --> storage --> books
    P3 --> scanner --> tesseract
    scanner --> bookapi
    P4 --> chatbot --> claude
    chatbot --> storage --> chat
    P5 --> dashboard --> storage
    recommender --> storage
    P2 --> recommender
```

**Layer summary:**

1. **UI layer** — a multi-page Streamlit app. Each PDF feature becomes one page.
2. **Logic layer** — plain Python modules, each responsible for one job (single-responsibility, easy to test/debug independently).
3. **Data layer** — three JSON files acting as your "database":
   - `books.json` — every book in the user's library, with status/rating/progress
   - `user_profile.json` — quiz answers + derived Reading DNA + streak/goal data
   - `chat_history.json` — saved conversation with the AI Companion
4. **External services** — the only three things that need the internet: Claude (chat), Google Books (search/metadata), and Tesseract (runs locally, no internet needed).

---

## 4. Data model (JSON shape)

**`books.json`**
```json
[
  {
    "id": "b001",
    "title": "The Name of the Wind",
    "author": "Patrick Rothfuss",
    "genre": ["Fantasy"],
    "cover_url": "https://...",
    "status": "currently_reading",
    "rating": null,
    "progress_pages": 120,
    "total_pages": 662,
    "date_added": "2026-07-20"
  }
]
```

**`user_profile.json`**
```json
{
  "quiz_answers": {"favorite_genre": "Fantasy", "pace": "fast", "mood": "adventurous"},
  "reading_dna": {
    "primary_genres": ["Fantasy", "Mystery"],
    "preferred_pace": "Fast-paced",
    "emotional_depth": "High",
    "favorite_themes": ["Found Family", "Magic"],
    "reader_type": "The Curious Explorer"
  },
  "reading_streak_days": 4,
  "daily_goal_pages": 20
}
```

Every time the user rates a book, finishes one, or chats about one, the Reading DNA fields get nudged and re-saved — satisfying the PDF's request that the DNA "continuously update" rather than staying frozen after the quiz.

---

## 5. Feature-by-feature build plan (phased)

| Phase | Features | PDF section |
|---|---|---|
| **Phase 1 — Core** | JSON storage setup · Book search & manual add (Google Books API) · Digital library with read/reading/want-to-read status · Ratings & wishlist | Library |
| **Phase 2 — Personalization** | 3–4 question onboarding quiz → Reading DNA · Rule-based recommendation engine | AI / Reading DNA |
| **Phase 3 — AI Companion** | Claude-powered chat about the user's own library (explain chapters, compare books, discuss endings) | AI |
| **Phase 4 — Reading tracking** | Reading progress tracking · Dashboard (books/pages/streak/goals) · Daily goals | Reading |
| **Phase 5 — Engagement** | Mood-based playlists (curated static lists first, e.g. "Cozy Sunday Reads") | Engagement |
| **Phase 6 — Stretch** | AI Bookshelf Scanner (OCR, experimental) · Continuously-updating Reading DNA · optional real Spotify API integration | Bonus |

Building in this order means you always have a **working, demoable app** after each phase — never a half-finished pile with nothing runnable.

### A note on the two hardest features
- **Bookshelf Scanner:** shelf photos have angled, blurry, tiny spine text — even commercial apps struggle here. The plan is: OCR extracts *rough* text guesses → each guess is searched against Google Books → user gets a confirm/edit screen before anything is added to their library. It's built as "best effort assist," not "fully automatic," so it stays honest about its limits.
- **Spotify playlists:** true Spotify integration needs a Spotify Developer account, OAuth app registration, and the `spotipy` library — real but non-trivial setup. MVP ships with a small curated Python dictionary mapping moods → book lists (no Spotify account needed); real Spotify API is a documented stretch goal.

---

## 6. Prerequisites — what to install before coding starts

**Software:**
- [ ] **Python 3.11 or newer** — [python.org/downloads](https://python.org/downloads) (check "Add Python to PATH" during install)
- [ ] **VS Code** (or any editor) — for editing the code
- [ ] **Tesseract OCR engine** — a separate program (not a Python package) that does the actual text recognition. Windows installer: search "Tesseract at UB-Mannheim" — install it, then note the install path (needed in code as `pytesseract.pytesseract.tesseract_cmd`)

**Python packages** (installed via `pip install -r requirements.txt` once we scaffold the project):
```
streamlit
requests
pillow
pytesseract
opencv-python-headless
anthropic
python-dotenv
```

**Accounts / API keys:**
- [ ] **Anthropic API key** — sign up at [console.anthropic.com](https://console.anthropic.com), create a key. Needed for the AI Reading Companion chat. Stored in a local `.env` file, never typed directly into code.
- [ ] Google Books API — **no key required** for the volume of requests a school project makes; can add one later from Google Cloud Console if you hit rate limits.

**Good habits we'll follow from day one:**
- API keys live in a `.env` file (e.g. `ANTHROPIC_API_KEY=sk-...`), loaded with `python-dotenv` — never hardcoded in `.py` files.
- A `.gitignore` keeps `.env` and any personal data files out of version control, even before you set up Git.

---

## 7. Proposed project folder structure

```
Library app/
├── PROPOSAL.md          ← this file
├── app.py               ← Streamlit entry point (page router)
├── pages/
│   ├── 1_Quiz.py
│   ├── 2_Library.py
│   ├── 3_Scanner.py
│   ├── 4_Companion.py
│   ├── 5_Dashboard.py
│   └── 6_Playlists.py
├── logic/
│   ├── quiz.py
│   ├── library.py
│   ├── recommender.py
│   ├── scanner.py
│   ├── chatbot.py
│   ├── book_api.py
│   ├── dashboard.py
│   └── storage.py
├── data/
│   ├── books.json
│   ├── user_profile.json
│   └── chat_history.json
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## 8. What's next

This proposal covers the *design*. Per your step 6: **nothing gets coded until you say go.**

When you're ready, just confirm and I'll start with **Phase 1** (JSON storage + library + book search/add) as a working, runnable Streamlit app on your machine, then move phase by phase so you can test each piece as it lands.
