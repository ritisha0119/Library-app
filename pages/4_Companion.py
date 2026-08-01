"""AI Reading Companion — a book-expert conversational chat page.

UI only; all retrieval/generation logic lives in logic/chatbot.py. Kept
deliberately minimal per spec: no history sidebar, no suggested prompts, no
extra buttons/toolbars, no attachments/voice, no nav changes — just a clean
chat, styled with LoreQ's established dark/purple visual language.
"""

import html as html_lib

import streamlit as st

from logic import chatbot, storage

st.set_page_config(page_title="AI Companion - LoreQ AI", page_icon="💬", layout="wide")

BG = "#08080A"
CARD = "#111114"
BORDER = "#232329"
ACCENT = "#8B5CF6"
ACCENT2 = "#A855F7"
TEXT = "#FFFFFF"
TEXT_SOFT = "#A1A1AA"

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
    line-height: 1.55; font-size: 0.95rem; box-shadow: 0 8px 24px rgba(0,0,0,.35);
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
    padding: 18px; margin: 8px 0 14px 0; box-shadow: 0 10px 30px rgba(0,0,0,.4); }}
.cmp-card-top {{ display: flex; gap: 16px; }}
.cmp-card-cover {{ width: 96px; height: 144px; border-radius: 10px; object-fit: cover;
    background: {BORDER}; flex: 0 0 96px; box-shadow: 0 6px 18px rgba(0,0,0,.4); }}
.cmp-card-title {{ color: {TEXT}; font-weight: 800; font-size: 1.15rem; line-height: 1.25; }}
.cmp-card-author {{ color: {ACCENT2}; font-size: 0.85rem; margin: 2px 0 8px 0; }}
.cmp-card-meta {{ display: flex; flex-wrap: wrap; gap: 6px 10px; }}
.cmp-card-chip {{ background: rgba(139,92,246,0.12); color: {ACCENT2}; border-radius: 999px;
    padding: 3px 10px; font-size: 0.72rem; font-weight: 600; }}
.cmp-card-section-title {{ color: {TEXT}; font-weight: 700; font-size: 0.88rem; margin: 14px 0 4px 0; }}
.cmp-card-section-body {{ color: {TEXT_SOFT}; font-size: 0.85rem; line-height: 1.55; }}
.cmp-theme-chip {{ display: inline-block; background: {BORDER}; color: {TEXT}; border-radius: 999px;
    padding: 3px 10px; font-size: 0.74rem; margin: 2px 4px 2px 0; }}

div[data-testid="stChatInput"] {{ background: {CARD} !important; border: 1px solid {BORDER} !important;
    border-radius: 16px !important; }}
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
        "No OpenRouter API key found. Add `OPENROUTER_API_KEY` to your `.env` file to enable this chat."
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


for msg in st.session_state.companion_messages:
    with st.chat_message(msg["role"], avatar="🧑" if msg["role"] == "user" else "💬"):
        if msg.get("card"):
            _render_card(msg["card"])
        _bubble(msg["role"], msg["content"])

prompt = st.chat_input("Ask about a book, author, or character...")
if prompt:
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
