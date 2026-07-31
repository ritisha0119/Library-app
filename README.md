# LoreQ AI

Where Every Book Finds Its Reader — a personal AI librarian app. See `PROPOSAL.md` for
the full architecture and design write-up.

## Running it

```powershell
cd "Library app"
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# paste your Groq API key into .env (needed for the AI Companion chat and the
# Bookshelf Scanner's AI book identification)
streamlit run app.py
```

A browser tab opens at `http://localhost:8501`.

A virtual environment already exists in `.venv/` with all packages installed, and
Tesseract OCR is installed system-wide (used by the Bookshelf Scanner page). If you set
this project up on a different machine, install Tesseract from
https://github.com/UB-Mannheim/tesseract/wiki (Windows) first.

## Getting a Groq API key

1. Go to https://console.groq.com and sign in / sign up.
2. Create an API key.
3. Paste it into `.env` as `GROQ_API_KEY=gsk_...`.

The Companion chat uses Groq's `llama-3.3-70b-versatile` model — fast, and Groq's
free tier is generous enough for a school project.

Every other feature (library, search, quiz, dashboard) works without this key. The
Bookshelf Scanner and LQMusic also use it — without a key, the Scanner falls back to
searching Google Books with raw, uncorrected OCR text (much less accurate), and
LQMusic can't generate listening moods (the official-playlist database still works).

## About LQMusic

LQMusic needs **no Spotify account, login, or API key of any kind**. For each book it
asks Groq to invent a handful of listening moods (name + description + search
keywords), then turns those into plain public search links:
`https://open.spotify.com/search/...` and `https://www.youtube.com/results?...`.
Clicking a mood's Spotify/YouTube button just opens that search in your browser.

**Official playlists:** `content/official_playlists.json` is a small, hand-curated
lookup table (ships empty — `{}`) of *verified* official book/author/publisher
playlists. LoreQ AI never invents a link here; add an entry only once you have a real
URL:
```json
{
  "Exact Book Title": {
    "spotify": "https://open.spotify.com/playlist/...",
    "youtube": "https://youtube.com/playlist?list=...",
    "description": "Official playlist mentioned by the author."
  }
}
```
When a book's title matches an entry, that official playlist is shown first (and AI
mood generation is skipped for that book) — otherwise LQMusic falls back to
AI-generated moods.

## If book search or the Bookshelf Scanner returns no results

Two separate things can cause this, and the app now tells you which one it hit (as a
red error box instead of a plain "no results"):

1. **SSL certificate errors** — common on school/office networks with antivirus or a
   proxy that inspects HTTPS traffic. Fixed by installing `pip-system-certs` (already in
   `requirements.txt`), which makes Python trust the same certificates Windows does.
2. **Google Books' free quota exhausted** — the no-key quota is shared by everyone on
   the same network/IP, so on a busy shared network it can run out for the day. Fix:
   get your own free key at https://console.cloud.google.com (enable "Books API", create
   an API key under Credentials) and add it to `.env` as `GOOGLE_BOOKS_API_KEY=...`.

## Project layout

```
Library app/
├── PROPOSAL.md          # architecture & design document
├── app.py                # Streamlit entry point (Home)
├── pages/                 # one file per feature page
├── logic/                 # application logic, one module per responsibility
├── content/               # official_playlists.json (hand-curated, ships with the app)
├── data/                  # books.json / user_profile.json / chat_history.json /
│                          # saved_moods.json (all gitignored, your local data)
├── requirements.txt
├── .env.example
└── .gitignore
```
