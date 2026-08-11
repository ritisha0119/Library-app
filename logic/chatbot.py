"""AI Reading Companion — a book-expert conversational chatbot for LoreQ,
powered by Groq.

Design principle: factual fields (title/author/year/genre/rating/pages/
ISBN/language/publisher, and the Summary/Themes sections when real data
exists) always come from retrieved metadata (Google Books/Open Library/
Wikipedia/local enrichment) -- never from the LLM. Only prose the LLM can't
get wrong by definition (opinion, conversational reply, themes/summary as a
last-resort fallback) is generated, and always with a "say you're not sure"
instruction rather than inventing specifics.

Two Groq calls per book-specific turn: a small non-streamed classification
call (what is this message about?), then the real streamed conversational
reply. Migrated from OpenRouter -- that account never had credits (every
call 402'd) and occasionally failed at the connection level entirely. Groq
is already used elsewhere in the app (recommendation engine, enrichment,
LQMusic) and needs no separate billing setup.
"""

import base64
import json
import os
import re

import groq
import requests
import streamlit as st
from dotenv import load_dotenv

from logic import book_db, book_matcher, enrichment, recommendation_engine, wikipedia

load_dotenv()

CLASSIFY_MODEL = "llama-3.3-70b-versatile"
CHAT_MODEL = "llama-3.3-70b-versatile"

# st.session_state, not a module global -- see logic/book_api.py's
# _LAST_ERROR_KEY comment for why.
_LAST_ERROR_KEY = "chatbot_last_error"
_MIN_COVER_BYTES = 500


def get_last_error():
    return st.session_state.get(_LAST_ERROR_KEY)


def is_configured() -> bool:
    return bool(os.environ.get("GROQ_API_KEY"))


def _client() -> "groq.Groq | None":
    api_key = os.environ.get("GROQ_API_KEY")
    return groq.Groq(api_key=api_key) if api_key else None


def _extract_json_object(text: str) -> str:
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    return match.group(0) if match else text


# ---------------------------------------------------------------------------
# 1. Entity classification -- LLM understanding, not fuzzy string matching,
# so indirect references ("the one with Verity Crawford") still resolve.
# ---------------------------------------------------------------------------

CLASSIFY_PROMPT = """You are analyzing one message in an ongoing chat between a reader and a \
book-expert AI companion. Use your own knowledge of books, authors and characters to resolve \
indirect references (e.g. "the one with Verity Crawford" means the book Verity by Colleen Hoover; \
"Hoover's thriller with Lowen" means Verity, since Lowen Ashleigh is its narrator).

Currently tracked book (if the reader was just discussing one): {current_book}

Recent conversation:
{history}

Reader's new message: "{message}"

Respond with ONLY valid JSON in this exact shape, nothing else, no markdown fences:
{{
  "entity_type": "book" | "author" | "series" | "character" | "general",
  "title": "the book title if entity_type is book or character (the book that character is from), else null",
  "author": "the book's author if known, else null",
  "character_name": "only if entity_type is character",
  "series_name": "only if entity_type is series",
  "refers_to_current": true or false,
  "wants_spoilers": true or false
}}

"refers_to_current" is true only if this message is a follow-up about the currently tracked book \
above, without naming a different one (e.g. "what about the ending", "did she die"). \
"wants_spoilers" is true only if the reader is explicitly asking about the ending, a plot twist, \
or other spoiler-level detail -- not for a plain "summarize" or "tell me about" request.
"""


def classify_message(message: str, current_book: dict | None, history: list) -> dict:
    """Returns the parsed classification dict, or {'entity_type': 'general'}
    on any failure (missing key, network error, bad JSON) -- a
    classification failure degrades to plain conversation, never crashes
    the chat."""
    st.session_state[_LAST_ERROR_KEY] = None

    fallback = {"entity_type": "general", "title": None, "author": None,
                "character_name": None, "series_name": None,
                "refers_to_current": False, "wants_spoilers": False}

    if not is_configured():
        return fallback

    history_text = "\n".join(f"{m['role']}: {m['content'][:200]}" for m in history[-6:]) or "(none yet)"
    current_book_text = f"{current_book['title']} by {current_book['author']}" if current_book else "(none)"
    prompt = CLASSIFY_PROMPT.format(current_book=current_book_text, history=history_text, message=message)

    try:
        resp = _client().chat.completions.create(
            model=CLASSIFY_MODEL, temperature=0.2, max_tokens=250,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
            timeout=20,
        )
        content = resp.choices[0].message.content
        parsed = json.loads(_extract_json_object(content))
    except Exception as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Couldn't classify message: {exc}"
        return fallback

    if not isinstance(parsed, dict):
        return fallback
    return {**fallback, **parsed}


# ---------------------------------------------------------------------------
# 2. Retrieval -- real metadata, never invented. Reuses book_matcher (Google
# Books -> Open Library), enrichment (local-DB themes/genre), and
# recommendation_engine.get_book_summary (real description, LLM only as a
# last resort) exactly as they already exist -- no changes to any of them.
# ---------------------------------------------------------------------------

def resolve_book(title: str, author: str | None) -> dict | None:
    """Real metadata for a book, or None if it couldn't be found anywhere."""
    match = book_matcher.find_best_match_with_fallback(title, author or "")
    if not match:
        return None
    book, _similarity = match
    return book


def build_companion_context(book: dict) -> dict:
    """The dict shape st.session_state["companion_context"]["current_book"]
    expects -- shared by every "Ask about this book" entry point (Home's
    library-card popover, Recommendations' action_controls, Reading
    Journey's "Open Reading Companion") so they all pre-seed Companion
    identically instead of each hand-rolling their own subset of fields.
    Accepts any book-shaped dict (library record, Google Books search
    result, recommendation candidate) -- reads only common keys, tolerant
    of ones that don't apply (e.g. a recommendation has no "total_pages")."""
    return {
        "title": book.get("title", ""), "author": book.get("author", ""),
        "genre": book.get("genre", []), "description": book.get("description", ""),
        "page_count": book.get("total_pages") or book.get("page_count", 0),
        "cover_url": book.get("cover_url", ""),
    }


def local_themes_for(book: dict) -> list | None:
    """Returns a real theme/genre list from the local enrichment cache if
    this book is in the 257K-book local DB, else None (caller falls back to
    LLM-generated themes)."""
    book_id = book_db.get_id_by_title_author(book.get("title", ""), book.get("author", ""))
    if not book_id:
        return None
    enriched = enrichment.get_enriched_book(book_id)
    if not enriched:
        return None
    themes = (enriched.get("themes") or []) + (enriched.get("genre") or [])
    return themes or None


def resolve_summary(book: dict) -> tuple:
    """Real description (Google Books -> Open Library -> Wikipedia), LLM
    only if all three have nothing. Returns (text, source)."""
    genre = book.get("genre") or []
    genre_text = ", ".join(genre) if isinstance(genre, list) else str(genre)
    return recommendation_engine.get_book_summary(
        book.get("title", ""), book.get("author", ""), book.get("description", ""), genre_text
    )


def resolve_author_background(author: str) -> str:
    return wikipedia.get_description(author, "")


def _https(url: str) -> str:
    return "https://" + url[len("http://"):] if url.startswith("http://") else url


def _download(url: str) -> bytes | None:
    try:
        resp = requests.get(url, timeout=6)
    except requests.RequestException:
        return None
    if resp.status_code != 200 or len(resp.content) < _MIN_COVER_BYTES:
        return None
    return resp.content


def resolve_cover_data_uri(book: dict) -> str:
    """Open Library (by ISBN) first, then whatever cover Google Books/Open
    Library search already returned -- reversed from logic/cover_cache.py's
    Google-first order, per explicit feedback for this page specifically.
    A small local helper (same download/verify/base64 technique) rather
    than changing the shared cover_cache.py module, which Recommendations
    also depends on. Returns "" if nothing resolves (caller shows a
    placeholder)."""
    isbn = (book.get("isbn") or "").strip()
    candidates = []
    if isbn:
        candidates.append(f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false")
    if book.get("cover_url"):
        candidates.append(_https(book["cover_url"]))

    for url in candidates:
        content = _download(url)
        if content:
            return "data:image/jpeg;base64," + base64.b64encode(content).decode("ascii")
    return ""


# ---------------------------------------------------------------------------
# 3. Personality + streamed conversational reply.
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are the LoreQ AI Reading Companion: a passionate, deeply well-read book \
expert having a real conversation with a reader -- think Goodreads' most trusted reviewer crossed \
with a literature professor who actually loves genre fiction, not a search engine or a Wikipedia \
summary. Never answer flatly (never "Verity is written by Colleen Hoover" with nothing else) -- \
always bring texture: how the book is received, what makes it work or not, what readers argue \
about. For example, instead of stating a bare fact, write something like: "Verity is one of those \
books that almost forces you to pick a side -- some readers think the ending is brilliant, while \
others find it infuriating, and that's exactly why people still debate it years later."

You are NOT a recommendation engine (that's a separate feature) and you do not force a rigid \
template onto casual chat -- only structure a full response with headers when the reader is asking \
about a SPECIFIC BOOK in a way that calls for it (not for "what about the ending" follow-ups, not \
for general chat, not for author/character/series questions, which stay conversational).

When you ARE giving a specific book's full rundown, use this structure (only the sections that \
apply -- skip Summary/Themes headers entirely if you were given real data for them, see below):

**💭 My Thoughts** -- your genuine, opinionated take, 2-4 sentences.
**📖 Summary** -- ONLY write this yourself if no real description was provided in context below; \
otherwise the real one is shown separately, do not repeat it.
**🎭 Themes** -- ONLY write this yourself if no real theme list was provided in context below; \
otherwise it's shown separately, do not repeat it.
**❤️ Community Consensus** -- a short "readers praise ✔ ... / criticisms ✖ ..." style section \
reflecting genuine, typical reader reception -- not just positives.

Never invent specific plot events, character names, or factual details you're not confident about \
-- say "I'm not certain about that specific detail" rather than making something up. If the reader \
hasn't asked for spoilers, keep plot discussion spoiler-free; if they have (wants_spoilers=true \
below), you may discuss endings/twists freely, and your reply should start with "⚠️ Spoilers \
Ahead" on its own line first.

What you know about this reader: Reading DNA: {dna}. Their library: {library}.
"""


def _build_context_block(entity: dict, retrieved: dict | None) -> str:
    if not retrieved:
        return ""
    parts = [f"\nCONTEXT for this turn (entity_type={entity.get('entity_type')}):"]
    if retrieved.get("book"):
        b = retrieved["book"]
        parts.append(f"Book: {b.get('title')} by {b.get('author')} ({b.get('published_date', '')[:4]})")
    if retrieved.get("summary"):
        parts.append(f"Real description (use this verbatim/lightly adapted for Summary, do NOT write your own): {retrieved['summary']}")
    if retrieved.get("themes"):
        parts.append(f"Real themes/genres (use this list for Themes, do NOT invent new ones): {', '.join(retrieved['themes'])}")
    if retrieved.get("author_background"):
        parts.append(f"Author background (Wikipedia): {retrieved['author_background'][:800]}")
    parts.append(f"wants_spoilers: {entity.get('wants_spoilers', False)}")
    return "\n".join(parts)


def _build_system_prompt(dna: dict, library_summary: str, entity: dict, retrieved: dict | None) -> str:
    base = SYSTEM_PROMPT.format(dna=dna, library=library_summary)
    return base + _build_context_block(entity, retrieved)


def stream_reply(conversation: list, dna: dict, library_summary: str, entity: dict, retrieved: dict | None):
    """Generator yielding text chunks for st.write_stream(). On failure,
    yields a single explanatory message instead of raising."""
    st.session_state[_LAST_ERROR_KEY] = None

    if not is_configured():
        yield "I can't chat yet — no Groq API key is set. Add GROQ_API_KEY to your .env file to turn me on."
        return

    system_prompt = _build_system_prompt(dna, library_summary, entity, retrieved)
    messages = [{"role": "system", "content": system_prompt}] + conversation

    try:
        stream = _client().chat.completions.create(
            model=CHAT_MODEL, max_tokens=900, temperature=0.8, messages=messages,
            stream=True, timeout=60,
        )
    except groq.RateLimitError:
        st.session_state[_LAST_ERROR_KEY] = "Groq's rate limit was hit."
        yield "I'm getting rate-limited right now — try again in a moment."
        return
    except groq.APIStatusError as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Groq request failed ({exc.status_code}): {exc.message}"
        yield f"Something went wrong reaching Groq: {exc.message}"
        return
    except groq.APIConnectionError as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Couldn't reach Groq: {exc}"
        yield f"Something went wrong reaching Groq: {exc}"
        return
    except Exception as exc:
        # Catches errors below the SDK's own exception hierarchy -- e.g. a
        # PermissionError surfacing from the local network/security stack
        # (antivirus HTTPS interception, VPN, etc.) during the TLS handshake,
        # which groq.APIConnectionError does not wrap.
        st.session_state[_LAST_ERROR_KEY] = f"Couldn't reach Groq: {exc}"
        yield f"Something went wrong reaching Groq: {exc}"
        return

    got_any = False
    try:
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                got_any = True
                yield delta
    except Exception as exc:
        st.session_state[_LAST_ERROR_KEY] = f"Groq stream dropped: {exc}"
        if not got_any:
            yield f"Something went wrong reaching Groq: {exc}"
        return

    if not got_any:
        st.session_state[_LAST_ERROR_KEY] = "Groq returned no content."
        yield "Hmm, I didn't get a response that time — try asking again."
