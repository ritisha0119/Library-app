"""Wishlist — a dedicated view over the "want_to_read" books already in the
user's library. No separate wishlist storage: reuses library.py's existing
status model (a book's status is exactly one of want_to_read/currently_reading/
read) and library.delete_book for removal, exactly like Home's library grid
does for full removal. Same dark-purple glassmorphism visual language as
pages/3_Scanner.py / pages/5_Dashboard.py / pages/6_LQMusic.py.
"""

import html as html_lib

import streamlit as st

from logic import cover_cache, dashboard, journal, library, storage, theme

st.set_page_config(page_title="Wishlist - LoreQ AI", page_icon="💜", layout="wide")

_palette = theme.get_palette()
BG = _palette["BG"]
CARD = _palette["CARD"]
CARD2 = _palette["CARD2"]
BORDER = _palette["BORDER"]
ACCENT = _palette["ACCENT"]
ACCENT2 = _palette["ACCENT2"]
TEXT = _palette["TEXT"]
TEXT_SOFT = _palette["TEXT_SOFT"]
GLASS_BORDER = _palette["GLASS_BORDER"]
SHADOW_40 = theme.shadow_rgba(0.4, _palette)
ACCENT_GLOW_14 = theme.accent_rgba(0.14, _palette)
ACCENT_GLOW_22 = theme.accent_rgba(0.22, _palette)
ACCENT_GLOW_30 = theme.accent_rgba(0.3, _palette)
ACCENT_GLOW_35 = theme.accent_rgba(0.35, _palette)
ACCENT_GLOW_0 = theme.accent_rgba(0, _palette)
ACCENT_DEEP = _palette["ACCENT_DEEP"]

SORT_OPTIONS = ["Recently Added", "Title A-Z", "Author A-Z"]

PAGE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

.stApp {{
    background:
        radial-gradient(ellipse 700px 420px at 82% -8%, {ACCENT_GLOW_14} 0%, {ACCENT_GLOW_0} 60%),
        {BG} !important;
}}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ padding-top: 2rem; padding-bottom: 80px; max-width: 1200px; }}
* {{ font-family: 'Inter', sans-serif; }}

@keyframes wl-fade-up {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: translateY(0); }} }}
.wl-fade {{ animation: wl-fade-up 420ms ease both; }}

/* ---- Header ---- */
.wl-header {{ display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 18px; margin-bottom: 30px; }}
.wl-title {{ color: {TEXT}; font-size: 2.1rem; font-weight: 800; }}
.wl-title .wl-heart {{ color: {ACCENT}; }}
.wl-sub {{ color: {TEXT_SOFT}; font-size: 0.95rem; margin-top: 6px; }}
.wl-count-card {{
    background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 16px; padding: 14px 26px;
    text-align: center; box-shadow: 0 10px 30px {SHADOW_40}; min-width: 150px;
}}
.wl-count-num {{ color: {ACCENT}; font-size: 1.5rem; font-weight: 800; }}
.wl-count-label {{ color: {TEXT_SOFT}; font-size: 0.72rem; margin-top: 2px; letter-spacing: 0.02em; }}

/* ---- Search + sort ---- */
div[data-testid="stTextInputRootElement"] {{
    background: {CARD} !important; border: 1px solid {BORDER} !important;
    border-radius: 14px !important; box-shadow: 0 10px 30px {SHADOW_40} !important;
}}
div[data-testid="stTextInputRootElement"]:focus-within {{ border-color: {ACCENT} !important; }}
div[data-testid="stTextInputRootElement"] input {{ background: transparent !important; color: {TEXT} !important; }}
div[data-testid="stTextInputRootElement"] input::placeholder {{ color: {TEXT_SOFT} !important; }}

div[data-testid="stSelectbox"] > div > div {{
    background: {CARD} !important; border: 1px solid {BORDER} !important; border-radius: 14px !important;
    box-shadow: 0 10px 30px {SHADOW_40} !important;
}}
div[data-testid="stSelectbox"] span {{ color: {TEXT} !important; }}

/* ---- Cards ---- */
.wl-card {{
    background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 18px; padding: 14px;
    transition: transform 200ms ease-out, box-shadow 200ms ease-out, border-color 200ms ease-out;
}}
.wl-card:hover {{ transform: translateY(-4px); box-shadow: 0 14px 30px {ACCENT_GLOW_22}; border-color: {ACCENT_GLOW_30}; }}
.wl-cover-wrap {{ border-radius: 10px; overflow: hidden; margin-bottom: 10px; aspect-ratio: 2 / 3; background: {CARD2}; }}
.wl-cover {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.wl-title-text {{
    color: {TEXT}; font-weight: 700; font-size: 0.92rem; line-height: 1.3; margin-bottom: 2px;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}}
.wl-author {{ color: {TEXT_SOFT}; font-size: 0.8rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.wl-heart-indicator {{
    background: {CARD2}; border: 1px solid {ACCENT_GLOW_35}; border-radius: 10px; height: 38px;
    display: flex; align-items: center; justify-content: center; color: {ACCENT}; font-size: 1.05rem; margin-top: 10px;
}}

/* Remove ("-") button: same dark base as everywhere else, styled to match the
   heart indicator. Targets [data-testid^="stBaseButton"] rather than the
   ">  button" direct-child pattern used elsewhere on this page -- a button
   with `help=` set (this one has a tooltip) gets wrapped in extra
   stTooltipIcon/stTooltipHoverTarget markup by Streamlit, so the actual
   <button> is no longer a direct child of div[data-testid="stButton"]. */
[class*="st-key-wl_remove_"] [data-testid^="stBaseButton"] {{
    background: {CARD2} !important; color: {TEXT_SOFT} !important; border: 1px solid {BORDER} !important;
    border-radius: 10px !important; height: 38px !important; font-weight: 700 !important; font-size: 1.1rem !important;
    margin-top: 10px !important;
}}
[class*="st-key-wl_remove_"] [data-testid^="stBaseButton"]:hover {{
    border-color: #EF4444 !important; color: #F87171 !important;
}}

/* ---- Empty state ---- */
.wl-empty {{ text-align: center; padding: 90px 20px; }}
.wl-empty-icon {{ font-size: 3rem; color: {ACCENT}; opacity: 0.9; margin-bottom: 16px; }}
.wl-empty-title {{ color: {TEXT}; font-size: 1.3rem; font-weight: 800; margin-bottom: 8px; }}
.wl-empty-text {{ color: {TEXT_SOFT}; font-size: 0.92rem; max-width: 420px; margin: 0 auto 24px auto; line-height: 1.6; }}

div[data-testid="stButton"] > button {{
    border-radius: 12px !important; font-weight: 600 !important; font-size: 0.85rem !important;
    transition: transform 200ms ease-out, box-shadow 200ms ease-out, border-color 200ms ease-out !important;
}}
.st-key-wl_browse_lib div[data-testid="stButton"] > button,
.st-key-wl_browse_reco div[data-testid="stButton"] > button {{
    background: linear-gradient(135deg, {ACCENT} 0%, {ACCENT_DEEP} 100%) !important; border: none !important; color: #fff !important;
    box-shadow: 0 10px 24px {ACCENT_GLOW_35} !important;
}}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)


def _wishlist_card_html(book: dict) -> str:
    title = html_lib.escape(book.get("title", "Untitled"))
    author = html_lib.escape(book.get("author", "Unknown"))
    cover = html_lib.escape(cover_cache.get_cover_data_uri(book))
    return (
        '<div class="wl-card wl-fade">'
        '<div class="wl-cover-wrap">'
        f'<img class="wl-cover" src="{cover}" onerror="this.style.visibility=\'hidden\'"/>'
        "</div>"
        f'<div class="wl-title-text" title="{title}">{title}</div>'
        f'<div class="wl-author">{author}</div>'
        "</div>"
    )


def _remove_from_wishlist(book: dict) -> None:
    library.delete_book(book["id"])
    journal.delete_entries_for_book(book["id"])
    profile = storage.load_profile()
    if profile.get("current_goal_book_id") == book["id"]:
        dashboard.clear_reading_goal()
    st.toast(f"Removed \"{book['title']}\" from your wishlist.")


def _render_empty_state() -> None:
    st.markdown(
        '<div class="wl-empty wl-fade">'
        '<div class="wl-empty-icon">♡</div>'
        '<div class="wl-empty-title">Your wishlist is waiting.</div>'
        '<div class="wl-empty-text">Add books from your library to save them for later.</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    cols = st.columns([1, 1, 1])
    with cols[1]:
        bcols = st.columns(2)
        with bcols[0]:
            with st.container(key="wl_browse_lib"):
                if st.button("Browse Library", width="stretch"):
                    st.switch_page("pages/1_Home.py")
        with bcols[1]:
            with st.container(key="wl_browse_reco"):
                if st.button("Get Recommendations", width="stretch"):
                    st.switch_page("pages/0_Recommendations.py")


def _sort_books(books: list, sort_by: str) -> list:
    if sort_by == "Title A-Z":
        return sorted(books, key=lambda b: (b.get("title") or "").lower())
    if sort_by == "Author A-Z":
        return sorted(books, key=lambda b: (b.get("author") or "").lower())
    return sorted(books, key=lambda b: b.get("date_added") or "", reverse=True)


wishlist_books = library.get_books_by_status("want_to_read")

st.markdown(
    '<div class="wl-header wl-fade">'
    '<div><div class="wl-title">My Wishlist <span class="wl-heart">♡</span></div>'
    '<div class="wl-sub">Books you want to read someday.</div></div>'
    '<div class="wl-count-card">'
    f'<div class="wl-count-num">♥ {len(wishlist_books)}</div>'
    '<div class="wl-count-label">BOOKS IN WISHLIST</div>'
    "</div></div>",
    unsafe_allow_html=True,
)

if not wishlist_books:
    _render_empty_state()
else:
    ctrl_cols = st.columns([3, 1])
    with ctrl_cols[0]:
        query = st.text_input(
            "Search", key="wl_search", label_visibility="collapsed",
            placeholder="🔍 Search your wishlist...",
        )
    with ctrl_cols[1]:
        sort_by = st.selectbox("Sort", SORT_OPTIONS, key="wl_sort", label_visibility="collapsed")

    filtered = wishlist_books
    if query and query.strip():
        q = query.strip().lower()
        filtered = [b for b in filtered if q in (b.get("title") or "").lower() or q in (b.get("author") or "").lower()]

    filtered = _sort_books(filtered, sort_by)

    if not filtered:
        st.markdown(
            '<div class="wl-empty wl-fade">'
            '<div class="wl-empty-icon">🔍</div>'
            '<div class="wl-empty-title">No matches</div>'
            '<div class="wl-empty-text">No wishlist books match your search.</div>'
            "</div>",
            unsafe_allow_html=True,
        )
    else:
        GRID_COLS = 4
        for row_start in range(0, len(filtered), GRID_COLS):
            row = filtered[row_start:row_start + GRID_COLS]
            cols = st.columns(GRID_COLS)
            for col, book in zip(cols, row):
                with col:
                    st.markdown(_wishlist_card_html(book), unsafe_allow_html=True)
                    acols = st.columns(2)
                    with acols[0]:
                        st.markdown('<div class="wl-heart-indicator">♥</div>', unsafe_allow_html=True)
                    with acols[1]:
                        with st.container(key=f"wl_remove_{book['id']}"):
                            if st.button("−", key=f"wl_remove_btn_{book['id']}", width="stretch", help="Remove from wishlist"):
                                _remove_from_wishlist(book)
                                st.rerun()
