"""AI Reading Companion — a book-expert conversational chat page.

UI only; all retrieval/generation logic lives in logic/chatbot.py. No
history sidebar, no attachments/voice, no nav changes -- just a clean chat,
styled with LoreQ's established dark/purple visual language. Does show
starter-prompt chips on the empty state (a deliberate reversal of an earlier
"no suggested prompts" decision -- landing on a blank chat area with no cue
what to ask was a real dead end, especially arriving here via a book's "Ask
about this book" action with no visible confirmation Companion knows which
book).
"""

import html as html_lib

import streamlit as st

from logic import chatbot, storage, theme

st.set_page_config(page_title="AI Companion - LoreQ AI", page_icon="💬", layout="wide")

_palette = theme.get_palette()
BG = _palette["BG"]
CARD = _palette["CARD"]
BORDER = _palette["BORDER"]
ACCENT = _palette["ACCENT"]
ACCENT2 = _palette["ACCENT2"]
TEXT = _palette["TEXT"]
TEXT_SOFT = _palette["TEXT_SOFT"]
ACCENT_GLOW_12 = theme.accent_rgba(0.12, _palette)
SHADOW_35 = theme.shadow_rgba(0.35, _palette)
SHADOW_40 = theme.shadow_rgba(0.4, _palette)

PAGE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

.stApp {{ background: {BG} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ padding-top: 1.5rem; padding-bottom: 120px; max-width: 900px; }}
* {{ font-family: 'Inter', sans-serif; }}

.cmp-header {{ text-align: center; margin-bottom: 8px; }}
.cmp-title {{ color: {TEXT}; font-size: 1.7rem; font-weight: 800; }}
.cmp-sub {{ color: {TEXT_SOFT}; font-size: 0.88rem; margin-bottom: 8px; }}

@keyframes cmp-fade-up {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: translateY(0); }} }}
.cmp-fade {{ animation: cmp-fade-up 350ms ease both; }}

/* Chat bubbles */
div[data-testid="stChatMessage"] {{
    background: transparent !important; border: none !important; padding: 4px 0 !important;
}}
.cmp-bubble {{
    display: inline-block; max-width: 100%; padding: 14px 18px; border-radius: 20px;
    line-height: 1.55; font-size: 0.95rem; box-shadow: 0 8px 24px {SHADOW_35};
}}
.cmp-bubble-user {{
    background: linear-gradient(135deg, {ACCENT} 0%, #4C1D95 100%); color: #fff;
    border-bottom-right-radius: 6px;
}}
.cmp-bubble-assistant {{
    background: {CARD}; color: {TEXT}; border: 1px solid {BORDER};
    border-bottom-left-radius: 6px;
}}

.cmp-typing {{ display: inline-flex; gap: 5px; padding: 16px 20px; background: {CARD};
    border: 1px solid {BORDER}; border-radius: 20px; border-bottom-left-radius: 6px; }}
.cmp-typing span {{ width: 7px; height: 7px; border-radius: 50%; background: {ACCENT2};
    animation: cmp-bounce 1.2s infinite ease-in-out; }}
.cmp-typing span:nth-child(2) {{ animation-delay: 0.15s; }}
.cmp-typing span:nth-child(3) {{ animation-delay: 0.3s; }}
@keyframes cmp-bounce {{ 0%, 60%, 100% {{ transform: translateY(0); opacity: 0.5; }} 30% {{ transform: translateY(-6px); opacity: 1; }} }}

/* Book card */
.cmp-card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 20px;
    padding: 18px; margin: 8px 0 14px 0; box-shadow: 0 10px 30px {SHADOW_40}; }}
.cmp-card-top {{ display: flex; gap: 16px; }}
.cmp-card-cover {{ width: 96px; height: 144px; border-radius: 10px; object-fit: cover;
    background: {BORDER}; flex: 0 0 96px; box-shadow: 0 6px 18px {SHADOW_40}; }}
.cmp-card-title {{ color: {TEXT}; font-weight: 800; font-size: 1.15rem; line-height: 1.25; }}
.cmp-card-author {{ color: {ACCENT2}; font-size: 0.85rem; margin: 2px 0 8px 0; }}
.cmp-card-meta {{ display: flex; flex-wrap: wrap; gap: 6px 10px; }}
.cmp-card-chip {{ background: {ACCENT_GLOW_12}; color: {ACCENT2}; border-radius: 999px;
    padding: 3px 10px; font-size: 0.72rem; font-weight: 600; }}
.cmp-card-section-title {{ color: {TEXT}; font-weight: 700; font-size: 0.88rem; margin: 14px 0 4px 0; }}
.cmp-card-section-body {{ color: {TEXT_SOFT}; font-size: 0.85rem; line-height: 1.55; }}
.cmp-theme-chip {{ display: inline-block; background: {BORDER}; color: {TEXT}; border-radius: 999px;
    padding: 3px 10px; font-size: 0.74rem; margin: 2px 4px 2px 0; }}

div[data-testid="stChatInput"] {{ background: {CARD} !important; border: 1px solid {BORDER} !important;
    border-radius: 16px !important; }}

/* Empty state -- same structural pattern as pages/2_Wishlist.py / pages/6_LQMusic.py:
   centered icon, bold title, soft supporting line, then action buttons. */
.cmp-empty {{ text-align: center; padding: 50px 20px 30px 20px; }}
.cmp-empty-icon {{ font-size: 2.6rem; color: {ACCENT}; opacity: 0.9; margin-bottom: 14px; }}
.cmp-empty-title {{ color: {TEXT}; font-size: 1.15rem; font-weight: 800; margin-bottom: 6px; }}
.cmp-empty-sub {{ color: {TEXT_SOFT}; font-size: 0.88rem; margin-bottom: 22px; }}
[class*="st-key-cmp_starter_"] div[data-testid="stButton"] > button {{
    background: {CARD} !important; color: {TEXT} !important; border: 1px solid {BORDER} !important;
    border-radius: 14px !important; font-weight: 500 !important; font-size: 0.85rem !important;
    padding: 0.7rem 1rem !important; white-space: normal !important;
}}
[class*="st-key-cmp_starter_"] div[data-testid="stButton"] > button:hover {{
    border-color: {ACCENT} !important; transform: translateY(-2px);
}}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)

st.markdown(
    '<div class="cmp-header cmp-fade">'
    '<div class="cmp-title">💬 AI Reading Companion</div>'
    '<div class="cmp-sub">Talk books — characters, endings, themes, recommendations, anything.</div>'
    '</div>',
    unsafe_allow_html=True,
)

if not chatbot.is_configured():
    st.warning(
        "No Groq API key found. Add `GROQ_API_KEY` to your `.env` file to enable this chat."
    )

if "companion_messages" not in st.session_state:
    st.session_state.companion_messages = []
if "companion_context" not in st.session_state:
    st.session_state.companion_context = {"current_book": None}


def _bubble(role: str, text: str) -> None:
    """`text` is always raw/unescaped -- user text is plain input (escaped
    here, once, so it can never be re-escaped or left unescaped depending
    on call site); assistant text is LLM-generated markdown meant to render
    (bold/lists/etc.), so it's passed through as-is."""
    css_class = "cmp-bubble-user" if role == "user" else "cmp-bubble-assistant"
    safe_text = html_lib.escape(text) if role == "user" else text
    st.markdown(f'<div class="cmp-bubble {css_class} cmp-fade">{safe_text}</div>', unsafe_allow_html=True)


def _render_card(card: dict) -> None:
    book = card["book"]
    cover = card.get("cover") or ""
    cover_html = (
        f'<img class="cmp-card-cover" src="{html_lib.escape(cover)}"/>' if cover
        else '<div class="cmp-card-cover"></div>'
    )
    year = (book.get("published_date") or "")[:4]
    genres = book.get("genre") or []
    if isinstance(genres, str):
        genres = [genres]

    chips = []
    if book.get("average_rating"):
        chips.append(f"⭐ {book['average_rating']:.1f}")
    if book.get("page_count"):
        chips.append(f"{book['page_count']} pages")
    if year.isdigit():
        chips.append(year)
    if book.get("isbn"):
        chips.append(f"ISBN {book['isbn']}")
    if book.get("language"):
        chips.append(book["language"].upper())
    if book.get("publisher"):
        chips.append(html_lib.escape(book["publisher"]))
    for g in genres[:3]:
        chips.append(html_lib.escape(g))
    chips_html = "".join(f'<span class="cmp-card-chip">{c}</span>' for c in chips)

    st.markdown(
        f'<div class="cmp-card cmp-fade">'
        f'<div class="cmp-card-top">{cover_html}'
        f'<div><div class="cmp-card-title">{html_lib.escape(book.get("title", ""))}</div>'
        f'<div class="cmp-card-author">{html_lib.escape(book.get("author", ""))}</div>'
        f'<div class="cmp-card-meta">{chips_html}</div></div></div>',
        unsafe_allow_html=True,
    )
    if card.get("summary"):
        st.markdown(
            f'<div class="cmp-card-section-title">📖 Summary</div>'
            f'<div class="cmp-card-section-body">{html_lib.escape(card["summary"])}</div>',
            unsafe_allow_html=True,
        )
    if card.get("themes"):
        theme_chips = "".join(f'<span class="cmp-theme-chip">{html_lib.escape(t)}</span>' for t in card["themes"][:8])
        st.markdown(f'<div class="cmp-card-section-title">🎭 Themes</div><div>{theme_chips}</div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)


def _build_retrieved(entity: dict, current_book: dict | None) -> tuple:
    """Returns (retrieved_dict_or_None, card_dict_or_None)."""
    entity_type = entity.get("entity_type")

    if entity_type == "book" or (entity.get("refers_to_current") and current_book):
        if entity.get("refers_to_current") and current_book and entity_type != "book":
            book = current_book
        else:
            book = chatbot.resolve_book(entity.get("title") or "", entity.get("author"))
        if not book:
            return None, None
        summary, _source = chatbot.resolve_summary(book)
        themes = chatbot.local_themes_for(book)
        cover = chatbot.resolve_cover_data_uri(book)
        retrieved = {"book": book, "summary": summary, "themes": themes}
        card = {"book": book, "cover": cover, "summary": summary, "themes": themes}
        return retrieved, card

    if entity_type == "character" and current_book:
        summary, _source = chatbot.resolve_summary(current_book)
        return {"book": current_book, "summary": summary}, None

    if entity_type == "author" and entity.get("author"):
        background = chatbot.resolve_author_background(entity["author"])
        return {"author_background": background}, None

    return None, None


def _handle_user_message(prompt: str) -> None:
    """The whole reply flow for one user turn -- shared by st.chat_input's
    normal submission and the empty-state starter-prompt buttons below,
    since st.chat_input can't be pre-filled or programmatically submitted."""
    st.session_state.companion_messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑"):
        _bubble("user", prompt)

    conversation = [{"role": m["role"], "content": m["content"]} for m in st.session_state.companion_messages]
    current_book = st.session_state.companion_context.get("current_book")

    with st.chat_message("assistant", avatar="💬"):
        entity = chatbot.classify_message(prompt, current_book, conversation[:-1])
        retrieved, card = _build_retrieved(entity, current_book)

        if card:
            _render_card(card)
            st.session_state.companion_context["current_book"] = card["book"]
        elif entity.get("entity_type") == "character" and current_book:
            pass  # stays grounded by current_book, no card
        elif entity.get("entity_type") == "book":
            # classified as a book but couldn't resolve it anywhere
            st.caption("I couldn't find that book to pull real details on — answering from general knowledge only.")

        profile = storage.load_profile()
        books = storage.load_books()
        dna = profile.get("reading_dna", {})
        library_summary = ", ".join(f"{b['title']} by {b['author']} ({b['status']})" for b in books) or "empty so far"

        indicator = st.empty()
        indicator.markdown('<div class="cmp-typing"><span></span><span></span><span></span></div>', unsafe_allow_html=True)

        def _stream_with_indicator(gen, placeholder):
            first = True
            for chunk in gen:
                if first:
                    placeholder.empty()
                    first = False
                yield chunk

        reply_stream = chatbot.stream_reply(conversation, dna, library_summary, entity, retrieved)
        full_reply = st.write_stream(_stream_with_indicator(reply_stream, indicator))

    st.session_state.companion_messages.append({"role": "assistant", "content": full_reply, "card": card})


def _render_empty_state() -> None:
    """Starter prompts for a blank conversation -- contextual to whether a
    book was already pre-seeded (e.g. via a book card's "Ask about this
    book" action, see logic/chatbot.py::build_companion_context) or this is
    a cold, general visit to Companion."""
    current_book = st.session_state.companion_context.get("current_book")
    if current_book:
        title = current_book.get("title") or "this book"
        st.markdown(
            '<div class="cmp-empty cmp-fade">'
            '<div class="cmp-empty-icon">💬</div>'
            f'<div class="cmp-empty-title">Ask me about {html_lib.escape(title)}</div>'
            '<div class="cmp-empty-sub">Pick a question below, or type your own.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        prompts = [
            f"What's {title} about?",
            "What do readers say about it?",
            "Are there any twists I should brace for?",
            "What should I read next if I love this one?",
        ]
    else:
        st.markdown(
            '<div class="cmp-empty cmp-fade">'
            '<div class="cmp-empty-icon">💬</div>'
            '<div class="cmp-empty-title">What would you like to talk about?</div>'
            '<div class="cmp-empty-sub">Ask about a book, an author, or your next read.</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        prompts = [
            "What should I read next?",
            "Recommend something similar to my favorites.",
            "Help me choose between two books.",
            "What themes show up across the books I love?",
        ]

    cols = st.columns(2)
    for i, chip in enumerate(prompts):
        with cols[i % 2]:
            with st.container(key=f"cmp_starter_{i}"):
                if st.button(chip, key=f"cmp_starter_btn_{i}", width="stretch"):
                    _handle_user_message(chip)
                    st.rerun()


for msg in st.session_state.companion_messages:
    with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "💬"):
        if msg.get("card"):
            _render_card(msg["card"])
        _bubble(msg["role"], msg["content"])

if not st.session_state.companion_messages:
    _render_empty_state()

prompt = st.chat_input("Ask about a book, author, or character...")
if prompt:
    _handle_user_message(prompt)
