"""Home — the user's personal library + reading dashboard, and where
onboarding lands after the quiz (this page is registered with default=True
in app.py's navigation, which is the entire redirect mechanism).

VISUAL REDESIGN ONLY (premium midnight-purple / glassmorphism, matching a
supplied reference mockup: serif headings, a single segmented stats bar,
squiggle section flourishes, an overlay "..." menu on cover art, a circular
Continue Reading arrow). Every call into logic/library.py,
logic/dashboard.py, logic/journal.py, logic/storage.py, and
logic/ui_components.py below is unchanged from the prior version of this
file -- same functions, same arguments, same st.session_state keys, same
st.switch_page targets, same @st.dialog confirm flow. Only CSS, layout,
section order, and button placement changed.

The library grid now renders its own compact card markup (title/author/
genre only, no reuse of ui_components.book_card_html) because its layout
diverges structurally from Recommendations' cards (the "..." overlay needs
its own wrapper). The search-results section still calls
ui_components.render_search_bar in "inline_add" mode exactly as before --
that shared component itself is untouched, so Recommendations' appearance
and behavior are unaffected.
"""

import html as html_lib

import streamlit as st

from logic import chatbot, cover_cache, dashboard, journal, library, storage, theme, ui_components

st.set_page_config(page_title="Home - LoreQ AI", page_icon="🏠", layout="wide")

# One-shot post-onboarding redirect: the Reading DNA reveal screen's "See My
# Recommendations" CTA can't switch_page there directly (Recommendations
# isn't registered in app.py's navigation until onboarding_active flips
# False, which only happens on the rerun that lands here first) -- so it
# sets this flag instead, and Home, always the first page onboarding exits
# to, forwards the user on to Recommendations before rendering anything else.
if st.session_state.pop("post_onboarding_redirect", None):
    st.switch_page("pages/0_Recommendations.py")

# Palette -- sourced from logic/theme.py, shared by every page. BG/CARD/
# BORDER/TEXT_SOFT are normalized onto the same shared dark values every
# other page uses (previously a slightly divergent bespoke set here) so this
# page also gets a maintained light-mode counterpart; the dark-mode delta is
# tiny and near-invisible (near-black purple-tinted either way).
_palette = theme.get_palette()
BG = _palette["BG"]
CARD = _palette["CARD"]
CARD2 = _palette["CARD2"]
BORDER = _palette["BORDER"]
ACCENT = _palette["ACCENT"]
ACCENT2 = _palette["ACCENT2"]
ACCENT_DEEP = _palette["ACCENT_DEEP"]
TEXT = _palette["TEXT"]
TEXT_SOFT = _palette["TEXT_SOFT"]
SUCCESS = _palette["SUCCESS"]       # Read glow -- muted green, matches other pages' SUCCESS constant
READING_BLUE = _palette["READING_BLUE"]  # Currently Reading glow -- soft blue
SHADOW_55 = theme.shadow_rgba(0.55, _palette)
HAIRLINE_04 = theme.text_rgba(0.04, _palette)
HAIRLINE_05 = theme.text_rgba(0.05, _palette)
HAIRLINE_18 = theme.text_rgba(0.18, _palette)
HAIRLINE_45 = theme.text_rgba(0.45, _palette)
HAIRLINE_50 = theme.text_rgba(0.5, _palette)
ACCENT_GLOW_06 = theme.accent_rgba(0.06, _palette)
ACCENT_GLOW_12 = theme.accent_rgba(0.12, _palette)
ACCENT_GLOW_14 = theme.accent_rgba(0.14, _palette)
ACCENT_GLOW_16 = theme.accent_rgba(0.16, _palette)
ACCENT_GLOW_18 = theme.accent_rgba(0.18, _palette)
ACCENT_GLOW_22 = theme.accent_rgba(0.22, _palette)
ACCENT_GLOW_25 = theme.accent_rgba(0.25, _palette)
ACCENT_GLOW_28 = theme.accent_rgba(0.28, _palette)
ACCENT_GLOW_40 = theme.accent_rgba(0.4, _palette)
ACCENT_GLOW_45 = theme.accent_rgba(0.45, _palette)
ACCENT_GLOW_50 = theme.accent_rgba(0.5, _palette)
ACCENT_GLOW_55 = theme.accent_rgba(0.55, _palette)
SUCCESS_GLOW_16 = theme.success_rgba(0.16, _palette)
SUCCESS_GLOW_45 = theme.success_rgba(0.45, _palette)
SUCCESS_GLOW_50 = theme.success_rgba(0.5, _palette)
READING_GLOW_16 = theme.reading_blue_rgba(0.16, _palette)
READING_GLOW_45 = theme.reading_blue_rgba(0.45, _palette)
READING_GLOW_50 = theme.reading_blue_rgba(0.5, _palette)

HEADER_ILLUSTRATION = """
<svg width="180" height="150" viewBox="0 0 180 150" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <radialGradient id="homeGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#8B5CF6" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#8B5CF6" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="homeMoon" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#E9D8FD"/>
      <stop offset="100%" stop-color="#C4B5FD"/>
    </linearGradient>
    <linearGradient id="homeBook1" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#7C3AED"/><stop offset="100%" stop-color="#5B21B6"/>
    </linearGradient>
    <linearGradient id="homeBook2" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#A855F7"/><stop offset="100%" stop-color="#8B5CF6"/>
    </linearGradient>
    <linearGradient id="homeBook3" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#C4B5FD"/><stop offset="100%" stop-color="#A855F7"/>
    </linearGradient>
  </defs>
  <circle cx="90" cy="75" r="72" fill="url(#homeGlow)"/>
  <circle cx="118" cy="42" r="26" fill="url(#homeMoon)"/>
  <circle cx="108" cy="34" r="21" fill="#0B0915"/>
  <circle cx="34" cy="24" r="1.8" fill="#FFFFFF" opacity="0.85"/>
  <circle cx="58" cy="14" r="1.3" fill="#FFFFFF" opacity="0.6"/>
  <circle cx="22" cy="50" r="1.5" fill="#FFFFFF" opacity="0.7"/>
  <circle cx="150" cy="26" r="1.3" fill="#FFFFFF" opacity="0.55"/>
  <circle cx="140" cy="66" r="1.6" fill="#FFFFFF" opacity="0.6"/>
  <g transform="translate(38,88) rotate(-4)">
    <rect x="0" y="26" width="92" height="14" rx="3" fill="url(#homeBook1)"/>
    <rect x="6" y="13" width="80" height="14" rx="3" fill="url(#homeBook2)"/>
    <rect x="14" y="0" width="64" height="14" rx="3" fill="url(#homeBook3)"/>
  </g>
  <g transform="translate(140,100)" opacity="0.9">
    <path d="M0 24 C0 12 8 4 16 4 C24 4 32 12 32 24 Z" fill="#3A2F55"/>
    <rect x="-2" y="24" width="36" height="4" rx="2" fill="#241a3d"/>
    <path d="M32 10 C40 10 40 22 30 20" stroke="#3A2F55" stroke-width="3" fill="none"/>
  </g>
  <g opacity="0.85" stroke="#A855F7" stroke-width="2" fill="none" stroke-linecap="round">
    <path d="M20 108 C 24 100, 30 100, 28 92" />
    <path d="M12 112 C 16 104, 22 104, 20 96" />
  </g>
</svg>
"""

SQUIGGLE_SVG = """
<svg class="home-squiggle" width="88" height="16" viewBox="0 0 88 16" fill="none" xmlns="http://www.w3.org/2000/svg">
  <path d="M2 10 Q 14 2, 26 10 T 50 10 T 74 7" stroke="#8B5CF6" stroke-width="2" stroke-linecap="round" opacity="0.55"/>
  <path d="M80 3 L82 7.5 L86.5 9 L82 10.5 L80 15 L78 10.5 L73.5 9 L78 7.5 Z" fill="#A855F7" opacity="0.85"/>
</svg>
"""

SEARCH_ICON_DATA_URI = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' "
    f"viewBox='0 0 24 24' fill='none' stroke='{HAIRLINE_45}' stroke-width='2' "
    "stroke-linecap='round' stroke-linejoin='round'%3E%3Ccircle cx='11' cy='11' r='7'/%3E"
    "%3Cline x1='21' y1='21' x2='16.65' y2='16.65'/%3E%3C/svg%3E"
)

PAGE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Playfair+Display:wght@600;700;800&display=swap');

.stApp {{ background: {BG} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.home-serif {{ font-family: 'Playfair Display', serif; }}
* {{ font-family: 'Inter', sans-serif; }}

/* ---------- Header ---------- */
.home-avatar-icon {{
    width: 46px;
    height: 46px;
    border-radius: 50%;
    background: {ACCENT_GLOW_12};
    border: 1px solid {BORDER};
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.2rem;
    margin-bottom: 14px;
}}
.home-header-title {{
    font-family: 'Playfair Display', serif;
    color: {TEXT};
    font-size: 2.4rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    margin-bottom: 6px;
}}
.home-header-sub {{
    color: {TEXT_SOFT};
    font-size: 1rem;
    margin-bottom: 4px;
}}
.home-section-title-row {{ display: flex; align-items: center; gap: 10px; margin: 44px 0 18px 0; }}
.home-section-emoji {{ font-size: 1.15rem; }}
.home-section-title-text {{
    font-family: 'Playfair Display', serif;
    color: {TEXT};
    font-size: 1.3rem;
    font-weight: 700;
}}
.home-squiggle {{ margin-top: 6px; }}

/* ---------- Search bar ---------- */
#home-search-anchor {{ position: relative; top: -80px; }}
.st-key-home_search_wrap {{ position: relative; }}
div[data-testid="stTextInput"] input {{
    background: {HAIRLINE_04};
    border: 1.5px solid {BORDER};
    border-radius: 20px;
    color: {TEXT};
    padding: 15px 54px !important;
    font-size: 0.98rem;
    background-image: url("{SEARCH_ICON_DATA_URI}");
    background-repeat: no-repeat;
    background-position: 18px center;
    transition: border-color 200ms ease, box-shadow 200ms ease, background-color 200ms ease;
}}
div[data-testid="stTextInput"] input::placeholder {{ color: {TEXT_SOFT}; }}
div[data-testid="stTextInput"] input:focus {{
    border-color: {ACCENT};
    box-shadow: 0 0 0 4px {ACCENT_GLOW_18}, 0 0 24px {ACCENT_GLOW_25};
}}
.home-search-filter-icon {{
    position: absolute;
    top: 12px;
    right: 14px;
    width: 36px;
    height: 36px;
    border-radius: 11px;
    background: {HAIRLINE_04};
    border: 1px solid {BORDER};
    display: flex;
    align-items: center;
    justify-content: center;
    pointer-events: none;
    z-index: 2;
}}

/* ---------- Stats bar (single segmented container) ---------- */
.home-stats-bar {{
    display: flex;
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 18px;
    overflow: hidden;
    margin: 22px 0 4px 0;
}}
.home-stat-seg {{
    flex: 1;
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 18px 20px;
    border-left: 1px solid {BORDER};
    transition: background 200ms ease;
}}
.home-stat-seg:first-child {{ border-left: none; }}
.home-stat-seg:hover {{ background: {ACCENT_GLOW_06}; }}

/* Narrow (phone) viewports: 4 segments at their natural width don't fit
   the screen, and with overflow:hidden above they were silently clipped
   with no way to reach them. Let this one row scroll horizontally instead
   -- desktop is untouched since this only applies under 640px. */
@media (max-width: 640px) {{
    .home-stats-bar {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
    .home-stat-seg {{ flex: 0 0 auto; min-width: 150px; }}
}}
.home-stat-badge {{
    width: 40px;
    height: 40px;
    border-radius: 12px;
    background: {ACCENT_GLOW_12};
    border: 1px solid {ACCENT_GLOW_25};
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.05rem;
    flex-shrink: 0;
}}
.home-stat-label {{ color: {TEXT_SOFT}; font-size: 0.78rem; font-weight: 500; margin-bottom: 2px; }}
.home-stat-value {{ color: {TEXT}; font-size: 1.5rem; font-weight: 800; }}

/* ---------- Library cards ---------- */
.home-card-cover-wrap {{ position: relative; margin-bottom: 10px; }}
.home-card-cover {{
    width: 100%;
    height: 190px;
    border-radius: 14px;
    object-fit: cover;
    background: {CARD2};
    animation: home-fade-in 400ms ease;
}}
.home-card-title {{
    font-family: 'Playfair Display', serif;
    color: {TEXT};
    font-weight: 700;
    font-size: 1rem;
    margin-bottom: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.home-card-author {{
    color: {TEXT_SOFT};
    font-size: 0.8rem;
    margin-bottom: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.home-card-genre {{ color: {ACCENT2}; font-size: 0.76rem; font-weight: 600; margin-bottom: 8px; }}
@keyframes home-fade-in {{
    from {{ opacity: 0; transform: translateY(8px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}

div[class*="st-key-lib_card_"] {{
    position: relative;
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 20px;
    padding: 12px;
    transition: transform 220ms ease, box-shadow 220ms ease, border-color 220ms ease;
}}
div[class*="st-key-lib_card_"]:hover {{
    transform: translateY(-6px);
    box-shadow: 0 16px 32px {ACCENT_GLOW_28};
    border-color: {ACCENT_GLOW_40};
}}

/* Overlay "..." menu on the cover -- absolutely positioned relative to the
   card container above; DOM order doesn't matter for this since absolute
   positioning is coordinate-based, not flow-based. */
div[class*="st-key-lib_more_wrap_"] {{
    position: absolute;
    top: 20px;
    right: 20px;
    z-index: 3;
}}
div[class*="st-key-lib_more_wrap_"] [data-testid="stPopoverButton"] {{
    width: 30px !important;
    height: 30px !important;
    min-height: unset !important;
    border-radius: 50% !important;
    padding: 0 !important;
    background: rgba(10,8,16,0.55) !important;
    border: 1px solid {HAIRLINE_18} !important;
    color: {TEXT} !important;
    font-size: 1rem !important;
    box-shadow: none !important;
}}
div[class*="st-key-lib_more_wrap_"] [data-testid="stPopoverButton"]:hover {{
    background: {ACCENT_GLOW_55} !important;
    transform: scale(1.06);
}}
/* Popover dropdown body -- unstyled default is light/white, breaks the
   dark theme (same fix as pages/2_Wishlist.py's Details popover). */
[data-testid="stPopoverBody"] {{
    background: {CARD} !important; border: 1px solid {BORDER} !important; border-radius: 14px !important;
    box-shadow: 0 14px 34px {SHADOW_55} !important;
}}
[data-testid="stPopoverBody"] div[data-testid="stButton"] > button {{
    background: transparent !important; color: {TEXT} !important; border: none !important;
    text-align: left !important; justify-content: flex-start !important; font-weight: 500 !important;
}}
[data-testid="stPopoverBody"] div[data-testid="stButton"] > button:hover {{
    background: {ACCENT_GLOW_14} !important;
}}

/* Compact 4-icon action row */
.st-key-home_library_actions div[data-testid="stButton"] > button {{
    background: {HAIRLINE_05};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 6px 0;
    font-size: 0.95rem;
    min-height: 34px;
    transition: transform 150ms ease, background 150ms ease, box-shadow 150ms ease;
}}
.st-key-home_library_actions div[data-testid="stButton"] > button:hover {{
    background: {ACCENT_GLOW_16};
    transform: scale(1.08);
}}
.st-key-home_library_actions [data-testid="stHorizontalBlock"] > div:nth-child(1) button:disabled {{
    background: {SUCCESS_GLOW_16} !important;
    border-color: {SUCCESS_GLOW_50} !important;
    color: {SUCCESS} !important;
    box-shadow: 0 0 14px {SUCCESS_GLOW_45};
    opacity: 1 !important;
}}
.st-key-home_library_actions [data-testid="stHorizontalBlock"] > div:nth-child(2) button:disabled {{
    background: {READING_GLOW_16} !important;
    border-color: {READING_GLOW_50} !important;
    color: {READING_BLUE} !important;
    box-shadow: 0 0 14px {READING_GLOW_45};
    opacity: 1 !important;
}}
.st-key-home_library_actions [data-testid="stHorizontalBlock"] > div:nth-child(3) button:disabled {{
    background: {ACCENT_GLOW_16} !important;
    border-color: {ACCENT_GLOW_50} !important;
    color: {ACCENT2} !important;
    box-shadow: 0 0 14px {ACCENT_GLOW_45};
    opacity: 1 !important;
}}

/* ---------- Continue Reading ---------- */
div[class*="st-key-cr_card_"] {{
    position: relative;
    display: flex;
    gap: 14px;
    background: {CARD};
    border: 1px solid {BORDER};
    border-radius: 18px;
    padding: 16px 60px 16px 16px;
    margin-bottom: 16px;
    transition: transform 200ms ease, box-shadow 200ms ease;
}}
div[class*="st-key-cr_card_"]:hover {{
    transform: translateY(-4px);
    box-shadow: 0 14px 28px {ACCENT_GLOW_22};
}}
.home-cr-cover {{
    width: 58px;
    height: 84px;
    border-radius: 8px;
    object-fit: cover;
    background: {CARD2};
    flex-shrink: 0;
}}
.home-cr-info {{ flex: 1; min-width: 0; }}
.home-cr-title {{
    font-family: 'Playfair Display', serif;
    color: {TEXT};
    font-weight: 700;
    font-size: 0.94rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.home-cr-author {{ color: {TEXT_SOFT}; font-size: 0.76rem; margin-bottom: 10px; }}
.home-cr-progress-track {{
    width: 100%;
    height: 5px;
    border-radius: 999px;
    background: {BORDER};
    overflow: hidden;
    margin-bottom: 5px;
}}
.home-cr-progress-fill {{
    height: 100%;
    background: linear-gradient(90deg, {READING_BLUE}, {ACCENT2});
    border-radius: 999px;
    transition: width 400ms ease;
}}
.home-cr-percent {{ color: {TEXT_SOFT}; font-size: 0.7rem; }}
.home-cr-target {{ color: {TEXT_SOFT}; font-size: 0.7rem; margin-top: 2px; }}

div[class*="st-key-cr_arrow_wrap_"] {{
    position: absolute;
    top: 50%;
    right: 16px;
    transform: translateY(-50%);
    z-index: 3;
}}
div[class*="st-key-cr_arrow_wrap_"] div[data-testid="stButton"] > button {{
    width: 36px !important;
    height: 36px !important;
    min-height: unset !important;
    border-radius: 50% !important;
    padding: 0 !important;
    background: {ACCENT_GLOW_14} !important;
    border: 1px solid {ACCENT_GLOW_45} !important;
    color: {ACCENT2} !important;
    font-size: 1.05rem !important;
    font-weight: 700 !important;
    box-shadow: none !important;
}}
div[class*="st-key-cr_arrow_wrap_"] div[data-testid="stButton"] > button:hover {{
    background: {ACCENT} !important;
    color: {TEXT} !important;
    transform: scale(1.08);
}}

/* ---------- Empty state ---------- */
.home-empty {{ text-align: center; padding: 80px 20px; }}
.home-empty-icon {{ font-size: 3rem; margin-bottom: 16px; opacity: 0.85; }}
.home-empty-title {{ font-family: 'Playfair Display', serif; color: {TEXT}; font-size: 1.4rem; font-weight: 700; margin-bottom: 10px; }}
.home-empty-sub {{ color: {TEXT_SOFT}; font-size: 0.98rem; }}

/* ---------- Baseline button + dialog styling ---------- */
div[data-testid="stButton"] > button {{
    border-radius: 10px;
    font-weight: 600;
    transition: background-color 150ms ease, transform 150ms ease;
}}
div[data-testid="stDialog"] {{
    animation: home-pop-in 180ms ease;
    border-radius: 20px !important;
}}
@keyframes home-pop-in {{
    from {{ opacity: 0; transform: scale(0.94); }}
    to {{ opacity: 1; transform: scale(1); }}
}}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)
ui_components.inject_css()

LIBRARY_GRID_COLUMNS = 4
CONTINUE_READING_COLUMNS = 2
STATUS_ICONS = [
    ("read", "📖", "Mark as Read"),
    ("currently_reading", "✓", "Mark as Currently Reading"),
    ("want_to_read", "♡", "Add to Wishlist"),
]
def _section_header_html(emoji: str, title: str) -> str:
    return (
        '<div class="home-section-title-row">'
        f'<span class="home-section-emoji">{emoji}</span>'
        f'<span class="home-section-title-text">{html_lib.escape(title)}</span>'
        f"{SQUIGGLE_SVG}"
        "</div>"
    )


def _continue_reading_card_html(book: dict, target_date: str | None) -> str:
    title = html_lib.escape(book.get("title", "Untitled"))
    author = html_lib.escape(book.get("author", "Unknown"))
    cover = html_lib.escape(cover_cache.get_cover_data_uri(book))
    total = book.get("total_pages") or 0
    progress = book.get("progress_pages") or 0
    percent = min(round((progress / total) * 100), 100) if total else 0
    pages_label = f" · {progress}/{total} pages" if total else ""
    target_html = f'<div class="home-cr-target">🎯 {html_lib.escape(target_date)}</div>' if target_date else ""
    return (
        f'<img class="home-cr-cover" src="{cover}" onerror="this.style.visibility=\'hidden\'" />'
        '<div class="home-cr-info">'
        f'<div class="home-cr-title" title="{title}">{title}</div>'
        f'<div class="home-cr-author">{author}</div>'
        '<div class="home-cr-progress-track">'
        f'<div class="home-cr-progress-fill" style="width:{percent}%;"></div>'
        "</div>"
        f'<div class="home-cr-percent">{percent}% complete{pages_label}</div>'
        f"{target_html}"
        "</div>"
    )


def _render_continue_reading() -> None:
    currently_reading = library.get_books_by_status("currently_reading")
    if not currently_reading:
        return
    profile = storage.load_profile()
    goal_book_id = profile.get("current_goal_book_id")
    target_date = profile.get("current_goal_target_date")

    st.markdown(_section_header_html("📖", "Continue Reading"), unsafe_allow_html=True)
    for row_start in range(0, len(currently_reading), CONTINUE_READING_COLUMNS):
        row = currently_reading[row_start:row_start + CONTINUE_READING_COLUMNS]
        cols = st.columns(CONTINUE_READING_COLUMNS)
        for col, book in zip(cols, row):
            with col:
                book_target = target_date if book["id"] == goal_book_id else None
                with st.container(key=f"cr_card_{book['id']}"):
                    st.markdown(_continue_reading_card_html(book, book_target), unsafe_allow_html=True)
                    with st.container(key=f"cr_arrow_wrap_{book['id']}"):
                        if st.button("→", key=f"cr_open_{book['id']}", help="Open Reading Journal"):
                            if goal_book_id != book["id"]:
                                dashboard.set_reading_goal(book["id"])
                            st.switch_page("pages/5_Dashboard.py")


def _render_stats_row(all_books: list) -> None:
    stats = [
        ("📚", "Total Books", len(all_books)),
        ("📖", "Currently Reading", len([b for b in all_books if b["status"] == "currently_reading"])),
        ("✨", "Read", len([b for b in all_books if b["status"] == "read"])),
        ("♡", "Wishlist", len([b for b in all_books if b["status"] == "want_to_read"])),
    ]
    segs_html = "".join(
        '<div class="home-stat-seg">'
        f'<div class="home-stat-badge">{icon}</div>'
        '<div>'
        f'<div class="home-stat-label">{label}</div>'
        f'<div class="home-stat-value">{value}</div>'
        "</div>"
        "</div>"
        for icon, label, value in stats
    )
    st.markdown(f'<div class="home-stats-bar">{segs_html}</div>', unsafe_allow_html=True)


def _render_empty_state() -> None:
    st.markdown(
        '<div class="home-empty">'
        '<div class="home-empty-icon">📚</div>'
        '<div class="home-empty-title">Build Your Library</div>'
        '<div class="home-empty-sub">Search for a book above and click &quot;+ Add to Library&quot; '
        "— takes 2 seconds.</div>"
        "</div>",
        unsafe_allow_html=True,
    )


def _library_card_html(book: dict) -> str:
    title = html_lib.escape(book.get("title", "Untitled"))
    author = html_lib.escape(book.get("author", "Unknown"))
    cover = html_lib.escape(cover_cache.get_cover_data_uri(book))
    genres = book.get("genre") or []
    if isinstance(genres, str):
        genres = [genres]
    genre_html = f'<div class="home-card-genre">{html_lib.escape(genres[0])}</div>' if genres else ""
    return (
        '<div class="home-card-cover-wrap">'
        f'<img class="home-card-cover" src="{cover}" onerror="this.style.visibility=\'hidden\'" />'
        "</div>"
        f'<div class="home-card-title" title="{title}">{title}</div>'
        f'<div class="home-card-author">{author}</div>'
        f"{genre_html}"
    )


def _confirm_remove_dialog(book: dict) -> None:
    @st.dialog("Remove Book")
    def _dialog():
        st.write(f"Remove **{book['title']}** from your library?")
        c1, c2 = st.columns(2)
        if c1.button("Yes", key=f"rm_yes_{book['id']}", width="stretch"):
            library.delete_book(book["id"])
            # Cascade cleanup so removing a book doesn't leave orphaned data
            # behind: journal reflections scoped to it, and the active
            # reading goal if it pointed here. reading_capsule/progress live
            # on the book record itself, so they're already gone with it.
            # Cached LQ Music (saved_moods.json, session mood cache) is
            # deliberately left untouched -- it's meant to survive so a
            # re-added book can reuse it instead of regenerating.
            journal.delete_entries_for_book(book["id"])
            profile = storage.load_profile()
            if profile.get("current_goal_book_id") == book["id"]:
                dashboard.clear_reading_goal()
            st.toast(f"Removed \"{book['title']}\" from your library.")
            st.rerun()
        if c2.button("Cancel", key=f"rm_no_{book['id']}", width="stretch"):
            st.rerun()
    _dialog()


def _render_library_card(book: dict) -> None:
    with st.container(key=f"lib_card_{book['id']}"):
        st.markdown(_library_card_html(book), unsafe_allow_html=True)
        with st.container(key=f"lib_more_wrap_{book['id']}"):
            with st.popover("⋮"):
                if st.button("💬 Ask about this book", key=f"lib_ask_{book['id']}", width="stretch"):
                    st.session_state["companion_context"] = {"current_book": chatbot.build_companion_context(book)}
                    st.switch_page("pages/4_Companion.py")
                if st.button("📔 Journal this", key=f"lib_journal_{book['id']}", width="stretch"):
                    st.session_state["journal_target_book"] = book
                    st.switch_page("pages/7_Reading_Journal.py")
                if st.button("🗑️ Remove from Library", key=f"lib_remove_{book['id']}", width="stretch"):
                    _confirm_remove_dialog(book)

        cols = st.columns(4)
        for col, (status, emoji, help_text) in zip(cols[:3], STATUS_ICONS):
            active = book["status"] == status
            with col:
                if st.button(emoji, key=f"lib_status_{book['id']}_{status}", width="stretch",
                             disabled=active, help=help_text):
                    library.set_status(book["id"], status)
                    st.rerun()
        with cols[3]:
            if st.button("🎧", key=f"lib_music_{book['id']}", width="stretch", help="LQ Music"):
                st.session_state["lq_focused_book_id"] = book["id"]
                st.switch_page("pages/6_LQMusic.py")


def _render_library_grid(books: list) -> None:
    st.markdown(_section_header_html("📚", "Your Library"), unsafe_allow_html=True)
    with st.container(key="home_library_actions"):
        for row_start in range(0, len(books), LIBRARY_GRID_COLUMNS):
            row = books[row_start:row_start + LIBRARY_GRID_COLUMNS]
            cols = st.columns(LIBRARY_GRID_COLUMNS)
            for col, item in zip(cols, row):
                with col:
                    _render_library_card(item)


header_cols = st.columns([3, 1])
with header_cols[0]:
    st.markdown('<div class="home-avatar-icon">🏠</div>', unsafe_allow_html=True)
    dna = storage.load_profile().get("reading_dna", {})
    greeting = f"Welcome back, {dna['reader_type']} ✨" if dna.get("reader_type") else "Welcome back, Reader ✨"
    st.markdown(f'<div class="home-header-title">{html_lib.escape(greeting)}</div>', unsafe_allow_html=True)
    st.markdown('<div class="home-header-sub">Your library, your story.</div>', unsafe_allow_html=True)
with header_cols[1]:
    st.markdown(HEADER_ILLUSTRATION, unsafe_allow_html=True)

st.markdown('<div id="home-search-anchor"></div>', unsafe_allow_html=True)
with st.container(key="home_search_wrap"):
    ui_components.render_search_bar(key_prefix="home", mode="inline_add")
    st.markdown(
        '<div class="home-search-filter-icon">'
        f'<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="{HAIRLINE_50}" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<polygon points="4,4 20,4 14,12 14,19 10,21 10,12"/></svg>'
        "</div>",
        unsafe_allow_html=True,
    )

all_books = library.get_library_sorted()
if not all_books:
    _render_empty_state()
else:
    _render_stats_row(all_books)
    _render_library_grid(all_books)

_render_continue_reading()
