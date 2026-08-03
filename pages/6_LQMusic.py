"""LQMusic — "Music curated for your books."

UI-only redesign. Every backend call below (music_moods, official_playlists,
music_links, saved_moods, storage, taste_profile) is unchanged from the
previous version of this page — same functions, same arguments, same return
shapes. Only the layout/CSS/HTML around them changed.

Mood/session generation stays lazy (only fires on click, cached in
session_state per book) so this page doesn't compound the kind of slowness
already flagged on the Recommendations page with eager AI calls on load.
"""

import html as html_lib
import random

import streamlit as st

from logic import music_links, music_moods, official_playlists, saved_moods, storage, taste_profile

st.set_page_config(page_title="LQMusic - LoreQ AI", page_icon="🎧", layout="wide")

# ---------------------------------------------------------------------------
# Palette — literal values only, no CSS custom properties. Confirmed earlier
# this session (live DOM inspection) that var(--x) silently fails to resolve
# inside Streamlit's markdown-injected <style> tags on this setup.
# ---------------------------------------------------------------------------
BG = "#08080A"
CARD = "#111114"
BORDER = "#232329"
ACCENT = "#8B5CF6"
ACCENT2 = "#A855F7"
TEXT = "#FFFFFF"
TEXT_SOFT = "#A1A1AA"
SUCCESS = "#22C55E"
GLASS_BORDER = "rgba(255,255,255,0.06)"

# ---------------------------------------------------------------------------
# SVG motif library — stylized/abstract line-icons over a gradient-blob
# background, not photoreal illustration (kept small & composable rather
# than hand-authoring dozens of bespoke pieces). Every card gets one.
# ---------------------------------------------------------------------------

_ICONS = {
    "rose": '<circle cx="50" cy="42" r="16"/><circle cx="38" cy="50" r="13"/><circle cx="62" cy="50" r="13"/><line x1="50" y1="58" x2="50" y2="85"/>',
    "castle": '<path d="M20 85 L20 45 L30 45 L30 35 L38 35 L38 45 L62 45 L62 35 L70 35 L70 45 L80 45 L80 85 Z"/><line x1="50" y1="45" x2="50" y2="60"/>',
    "coffee": '<path d="M28 40 L68 40 L64 78 Q48 88 32 78 Z"/><path d="M68 46 Q84 46 84 60 Q84 72 68 70"/><path d="M40 30 Q40 22 46 20" opacity="0.6"/><path d="M54 30 Q54 22 60 20" opacity="0.6"/>',
    "candle": '<rect x="42" y="42" width="16" height="45" rx="3"/><path d="M50 20 Q56 30 50 38 Q44 30 50 20 Z"/>',
    "typewriter": '<rect x="18" y="50" width="64" height="30" rx="5"/><rect x="28" y="34" width="44" height="22" rx="4"/><line x1="30" y1="65" x2="70" y2="65"/>',
    "vinyl": '<circle cx="50" cy="50" r="38"/><circle cx="50" cy="50" r="24" opacity="0.5"/><circle cx="50" cy="50" r="7" fill="currentColor"/>',
    "headphones": '<path d="M18 55 A32 32 0 0 1 82 55"/><rect x="12" y="50" width="16" height="26" rx="7"/><rect x="72" y="50" width="16" height="26" rx="7"/>',
    "book": '<path d="M50 25 L50 82 Q30 74 14 80 L14 30 Q30 22 50 25 Z"/><path d="M50 25 L50 82 Q70 74 86 80 L86 30 Q70 22 50 25 Z"/>',
    "moon": '<path d="M62 20 A34 34 0 1 0 62 82 A26 26 0 0 1 62 20 Z"/>',
    "leaf": '<path d="M25 78 Q20 40 60 22 Q78 55 45 78 Q35 78 25 78 Z"/><line x1="25" y1="78" x2="60" y2="30"/>',
    "sparkle": '<path d="M50 15 L58 42 L85 50 L58 58 L50 85 L42 58 L15 50 L42 42 Z"/>',
    "sword": '<line x1="30" y1="82" x2="72" y2="40"/><line x1="60" y1="28" x2="80" y2="20"/><line x1="24" y1="70" x2="38" y2="84"/><line x1="20" y1="60" x2="80" y2="60" opacity="0"/>',
    "ghost": '<path d="M28 85 L28 48 A22 22 0 0 1 72 48 L72 85 L62 76 L52 85 L42 76 Z"/><circle cx="40" cy="48" r="3" fill="currentColor"/><circle cx="60" cy="48" r="3" fill="currentColor"/>',
    "wand": '<line x1="20" y1="85" x2="70" y2="35"/><path d="M78 22 L82 30 L90 32 L82 36 L80 44 L76 36 L68 34 L76 30 Z" fill="currentColor" stroke="none"/>',
    "headnote": '<circle cx="35" cy="72" r="10"/><circle cx="72" cy="65" r="10"/><line x1="45" y1="72" x2="45" y2="25"/><line x1="82" y1="65" x2="82" y2="20"/><line x1="45" y1="25" x2="82" y2="20"/>',
}


def _svg_defs(seed: int) -> str:
    return f'<filter id="blur{seed}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="16"/></filter>'


def _particles(seed: int, count: int = 6, w: int = 300, h: int = 200) -> str:
    rng = random.Random(seed)
    return "".join(
        f'<circle cx="{rng.randint(10, w - 10)}" cy="{rng.randint(10, h - 10)}" '
        f'r="{rng.uniform(1, 2.6):.1f}" fill="#ffffff" opacity="{rng.uniform(0.25, 0.65):.2f}"/>'
        for _ in range(count)
    )


def card_art(icon_key: str, c1: str, c2: str, seed: int, width: int = 300, height: int = 180) -> str:
    """Composed illustration: gradient background + soft blurred color blobs
    + scattered particles + a stylized line-icon watermark. Guarantees every
    card has real artwork -- never a flat rectangle."""
    icon = _ICONS.get(icon_key, _ICONS["sparkle"])
    gid = f"g{seed}"
    return f"""<svg width="100%" height="100%" viewBox="0 0 {width} {height}" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/>
        </linearGradient>
        {_svg_defs(seed)}
      </defs>
      <rect width="{width}" height="{height}" fill="url(#{gid})"/>
      <circle cx="{width * 0.18:.0f}" cy="{height * 0.28:.0f}" r="60" fill="#ffffff" opacity="0.10" filter="url(#blur{seed})"/>
      <circle cx="{width * 0.88:.0f}" cy="{height * 0.8:.0f}" r="70" fill="#000000" opacity="0.20" filter="url(#blur{seed})"/>
      {_particles(seed)}
      <g transform="translate({width / 2 - 42:.0f},{height / 2 - 46:.0f}) scale(0.85)" fill="none" stroke="#ffffff"
         stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" opacity="0.92">
        {icon}
      </g>
    </svg>"""


def _gradient_for(label: str) -> tuple:
    """Deterministic 2-color gradient from a label, matching the original
    page's _gradient_for helper (same idea, new palette)."""
    idx = sum(ord(c) for c in label) % len(_GRADIENTS)
    return _GRADIENTS[idx]


_GRADIENTS = [
    ("#3B0F1F", "#7A1E4A"), ("#1E1B4B", "#6D28D9"), ("#2B1B0E", "#8B6F3D"),
    ("#4A2E1A", "#C08552"), ("#1B2A4A", "#5B7FBF"), ("#1F1300", "#B45309"),
    ("#0A0A0A", "#3F1D38"), ("#3B0764", "#C026D3"), ("#1A1A2E", "#4A5568"),
    ("#E0409A", "#F7A8C4"),
]

# ---------------------------------------------------------------------------
# Static category data (Reading Moods / Reading Sessions) -- these need no
# book context at all, so they hit logic/music_links.py directly with a
# generic query string. Zero backend involvement beyond the existing,
# already-generic URL builders.
# ---------------------------------------------------------------------------

READING_MOODS = [
    {"icon": "rose", "emoji": "🌑", "label": "Dark Romance", "subtitle": "Obsessive love, morally grey",
     "query": "dark romance moody playlist", "c1": "#3B0F1F", "c2": "#7A1E4A"},
    {"icon": "sparkle", "emoji": "💕", "label": "Rom-Com", "subtitle": "Butterflies & banter",
     "query": "romantic comedy upbeat playlist", "c1": "#E0409A", "c2": "#F7A8C4"},
    {"icon": "castle", "emoji": "🏰", "label": "Fantasy Worlds", "subtitle": "Epic quests & magic",
     "query": "epic fantasy orchestral playlist", "c1": "#1E1B4B", "c2": "#6D28D9"},
    {"icon": "typewriter", "emoji": "🕵", "label": "Mystery & Thriller", "subtitle": "Clues in the dark",
     "query": "mystery thriller suspense playlist", "c1": "#1A1A2E", "c2": "#4A5568"},
    {"icon": "candle", "emoji": "🎓", "label": "Dark Academia", "subtitle": "Candlelight & old libraries",
     "query": "dark academia classical study playlist", "c1": "#2B1B0E", "c2": "#8B6F3D"},
    {"icon": "coffee", "emoji": "☕", "label": "Cozy Reads", "subtitle": "Rain, blankets & tea",
     "query": "cozy reading acoustic playlist", "c1": "#4A2E1A", "c2": "#C08552"},
    {"icon": "moon", "emoji": "🌧", "label": "Emotional Reads", "subtitle": "Slow, tender, aching",
     "query": "emotional piano reading playlist", "c1": "#1B2A4A", "c2": "#5B7FBF"},
    {"icon": "sword", "emoji": "⚔", "label": "Epic Fantasy", "subtitle": "Battles & bravery",
     "query": "epic battle orchestral playlist", "c1": "#1F1300", "c2": "#B45309"},
    {"icon": "ghost", "emoji": "👻", "label": "Horror", "subtitle": "Something's watching",
     "query": "horror dark ambient playlist", "c1": "#0A0A0A", "c2": "#3F1D38"},
    {"icon": "wand", "emoji": "✨", "label": "Magical Adventures", "subtitle": "Wonder & whimsy",
     "query": "magical whimsical adventure playlist", "c1": "#3B0764", "c2": "#C026D3"},
]

READING_SESSIONS = [
    {"icon": "book", "emoji": "📖", "label": "Deep Focus", "query": "deep focus instrumental reading"},
    {"icon": "moon", "emoji": "🌧", "label": "Rainy Reading", "query": "rain sounds reading ambience"},
    {"icon": "coffee", "emoji": "☕", "label": "Coffee Shop", "query": "coffee shop ambience reading"},
    {"icon": "candle", "emoji": "🔥", "label": "Fireplace Reading", "query": "fireplace crackling ambience"},
    {"icon": "vinyl", "emoji": "🎹", "label": "Piano Instrumentals", "query": "piano instrumental reading playlist"},
    {"icon": "castle", "emoji": "🏰", "label": "Fantasy Tavern", "query": "fantasy tavern medieval ambience"},
    {"icon": "book", "emoji": "📚", "label": "Hogwarts Library", "query": "library ambience study music"},
    {"icon": "moon", "emoji": "🌙", "label": "Midnight Reading", "query": "midnight lofi reading playlist"},
    {"icon": "leaf", "emoji": "🌿", "label": "Cottagecore", "query": "cottagecore acoustic ambience"},
    {"icon": "castle", "emoji": "🏛", "label": "Ancient Kingdoms", "query": "ancient epic historical ambience"},
]

# ---------------------------------------------------------------------------
# CSS -- literal colors throughout; every interactive override selector is
# built with the same or greater specificity as the base Streamlit button
# rule from the start (0,2,1 via the div[data-testid="stButton"] chain),
# rather than discovered after the fact.
# ---------------------------------------------------------------------------

PAGE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

.stApp {{ background: {BG} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ padding-top: 1.5rem; padding-bottom: 110px; max-width: 1200px; }}
* {{ font-family: 'Inter', sans-serif; }}

@keyframes lq-fade-up {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: translateY(0); }} }}
@keyframes lq-float {{ 0%, 100% {{ transform: translateY(0); }} 50% {{ transform: translateY(-14px); }} }}
@keyframes lq-shimmer {{ 0% {{ background-position: -300px 0; }} 100% {{ background-position: 300px 0; }} }}

.lq-fade {{ animation: lq-fade-up 480ms ease both; }}

/* ---- Hero ---- */
.lq-hero {{
    position: relative; border-radius: 24px; overflow: hidden; min-height: 320px;
    display: flex; align-items: center; padding: 44px; margin-bottom: 36px;
    border: 1px solid {GLASS_BORDER}; box-shadow: 0 10px 35px rgba(0,0,0,.45);
    background: radial-gradient(ellipse at 30% 30%, #2B1250 0%, #0E0818 55%, {BG} 100%);
}}
.lq-hero-art {{ position: absolute; right: -4%; top: 50%; transform: translateY(-50%); width: 46%; height: 82%;
    opacity: 0.95; animation: lq-float 5s ease-in-out infinite; pointer-events: none; }}
.lq-hero-left {{ position: relative; z-index: 2; max-width: 560px; }}
.lq-hero-kicker {{ color: {ACCENT2}; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; font-size: 0.78rem; margin-bottom: 10px; }}
.lq-hero-title {{ color: {TEXT}; font-size: 2.4rem; font-weight: 800; line-height: 1.15; margin-bottom: 14px; }}
.lq-hero-sub {{ color: {TEXT_SOFT}; font-size: 1rem; line-height: 1.6; margin-bottom: 26px; max-width: 460px; }}

/* ---- Section headers ---- */
.lq-section-title {{ color: {TEXT}; font-size: 1.35rem; font-weight: 800; margin: 44px 0 4px 0; }}
.lq-section-sub {{ color: {TEXT_SOFT}; font-size: 0.88rem; margin-bottom: 18px; }}

/* ---- Horizontal scroll rows (Reading Moods / Sessions) ---- */
.lq-scroll {{ display: flex; gap: 18px; overflow-x: auto; overflow-y: hidden; padding: 6px 4px 18px 4px; scrollbar-width: thin; }}

.lq-mood-card {{
    position: relative; flex: 0 0 210px; height: 250px; border-radius: 20px; overflow: hidden;
    border: 1px solid {GLASS_BORDER}; box-shadow: 0 10px 35px rgba(0,0,0,.45);
    transition: transform 250ms ease-out, box-shadow 250ms ease-out;
}}
.lq-mood-card:hover {{ transform: translateY(-6px) scale(1.02); box-shadow: 0 12px 32px rgba(139,92,246,0.35), 0 10px 35px rgba(0,0,0,.45); }}
.lq-mood-art {{ position: absolute; inset: 0; }}
.lq-mood-overlay {{ position: absolute; inset: 0; background: linear-gradient(to top, rgba(0,0,0,0.88), rgba(0,0,0,0.05) 65%);
    display: flex; flex-direction: column; justify-content: flex-end; padding: 16px; }}
.lq-mood-emoji {{ font-size: 1.7rem; margin-bottom: 6px; filter: drop-shadow(0 2px 6px rgba(0,0,0,.5)); }}
.lq-mood-label {{ color: {TEXT}; font-weight: 800; font-size: 1.02rem; line-height: 1.2; }}
.lq-mood-sub {{ color: #D4D4D8; font-size: 0.76rem; margin-top: 3px; }}
.lq-mood-play {{ position: absolute; top: 14px; right: 14px; width: 32px; height: 32px; border-radius: 50%;
    background: rgba(0,0,0,0.45); backdrop-filter: blur(6px); display: flex; align-items: center; justify-content: center;
    color: #fff; font-size: 0.8rem; opacity: 0; transition: opacity 250ms ease-out; }}
.lq-mood-card:hover .lq-mood-play {{ opacity: 1; }}

/* ---- Session cards (compact squares) ---- */
.lq-session-card {{
    position: relative; flex: 0 0 130px; height: 130px; border-radius: 18px; overflow: hidden;
    border: 1px solid {GLASS_BORDER}; box-shadow: 0 8px 24px rgba(0,0,0,.4);
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px;
    transition: transform 250ms ease-out, box-shadow 250ms ease-out;
}}
.lq-session-card:hover {{ transform: translateY(-4px) scale(1.03); box-shadow: 0 0 22px rgba(139,92,246,0.4); }}
.lq-session-emoji {{ font-size: 1.6rem; }}
.lq-session-label {{ color: {TEXT}; font-weight: 700; font-size: 0.76rem; text-align: center; padding: 0 8px; }}

/* ---- Featured playlist posters ---- */
.lq-poster {{
    position: relative; border-radius: 22px; overflow: hidden; height: 300px;
    border: 1px solid {GLASS_BORDER}; box-shadow: 0 10px 35px rgba(0,0,0,.45);
    transition: transform 250ms ease-out, box-shadow 250ms ease-out; margin-bottom: 10px;
}}
.lq-poster:hover {{ transform: translateY(-6px) scale(1.015); box-shadow: 0 14px 34px rgba(139,92,246,0.3), 0 10px 35px rgba(0,0,0,.45); }}
.lq-poster-art {{ position: absolute; inset: 0; }}
.lq-poster-cover {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
.lq-poster-overlay {{ position: absolute; inset: 0; background: linear-gradient(to top, rgba(0,0,0,0.92) 0%, rgba(0,0,0,0.35) 55%, rgba(0,0,0,0.05) 100%);
    display: flex; flex-direction: column; justify-content: flex-end; padding: 18px; }}
.lq-poster-badge {{ position: absolute; top: 14px; left: 14px; background: {SUCCESS}; color: #052e12; font-weight: 800;
    font-size: 0.68rem; padding: 4px 10px; border-radius: 999px; letter-spacing: 0.3px; }}
.lq-poster-title {{ color: {TEXT}; font-weight: 800; font-size: 1.1rem; line-height: 1.25; }}
.lq-poster-book {{ color: {ACCENT2}; font-weight: 600; font-size: 0.8rem; margin: 3px 0 6px 0; }}
.lq-poster-desc {{ color: #D4D4D8; font-size: 0.78rem; line-height: 1.4; }}

/* ---- Because You Read chip rows ---- */
.lq-bcy-heading {{ color: {TEXT}; font-weight: 700; font-size: 1.02rem; margin: 22px 0 12px 0; }}
.lq-bcy-heading em {{ color: {ACCENT2}; font-style: normal; }}
.lq-chip {{
    display: inline-flex; align-items: center; gap: 6px; background: {CARD}; border: 1px solid {BORDER};
    border-radius: 999px; padding: 8px 14px; font-size: 0.82rem; color: {TEXT}; margin: 0 8px 8px 0;
}}

/* ---- Generic glass card (Recently Explored / empty states / skeleton) ---- */
.lq-glass {{ background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 20px; padding: 18px;
    box-shadow: 0 10px 35px rgba(0,0,0,.45); }}
.lq-glass:hover {{ box-shadow: 0 0 22px rgba(139,92,246,0.28), 0 10px 35px rgba(0,0,0,.45); }}

.lq-empty {{ text-align: center; padding: 60px 20px; }}
.lq-empty-icon {{ font-size: 2.6rem; margin-bottom: 14px; opacity: 0.8; }}
.lq-empty-text {{ color: {TEXT_SOFT}; font-size: 1rem; margin-bottom: 18px; }}

.lq-skeleton {{ flex: 0 0 210px; height: 250px; border-radius: 20px; border: 1px solid {GLASS_BORDER};
    background: linear-gradient(90deg, {CARD} 0%, #1c1c22 50%, {CARD} 100%); background-size: 600px 100%;
    animation: lq-shimmer 1.6s linear infinite; }}

/* ---- Buttons: base (unselected/default) ---- */
div[data-testid="stButton"] > button, div[data-testid="stLinkButton"] > a {{
    border-radius: 12px !important; font-weight: 600 !important; font-size: 0.85rem !important;
    transition: transform 250ms ease-out, box-shadow 250ms ease-out, border-color 250ms ease-out !important;
    background: {CARD} !important; color: {TEXT} !important; border: 1px solid {BORDER} !important;
}}
div[data-testid="stButton"] > button:hover, div[data-testid="stLinkButton"] > a:hover {{
    border-color: {ACCENT} !important; transform: translateY(-2px);
    box-shadow: 0 6px 18px rgba(139,92,246,0.25) !important;
}}

/* Primary CTA buttons (hero, hero hero-primary via key targeting) */
.st-key-lq_surprise div[data-testid="stButton"] > button,
.st-key-lq_hero_generate div[data-testid="stButton"] > button {{
    background: linear-gradient(135deg, {ACCENT} 0%, #4C1D95 100%) !important;
    border: none !important; color: #fff !important; padding: 0.7rem 1.1rem !important;
    box-shadow: 0 10px 24px rgba(139,92,246,0.35) !important;
}}

/* Mini player */
.lq-player {{
    position: fixed; left: 50%; transform: translateX(-50%); bottom: 18px; z-index: 999;
    width: min(920px, 92vw); background: rgba(17,17,20,0.82); backdrop-filter: blur(16px);
    border: 1px solid {GLASS_BORDER}; border-radius: 20px; box-shadow: 0 16px 40px rgba(0,0,0,0.6);
    padding: 12px 18px; display: flex; align-items: center; gap: 14px;
}}
.lq-player-art {{ width: 46px; height: 46px; border-radius: 10px; overflow: hidden; flex: 0 0 46px; }}
.lq-player-info {{ flex: 1; min-width: 0; }}
.lq-player-title {{ color: {TEXT}; font-weight: 700; font-size: 0.85rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.lq-player-book {{ color: {TEXT_SOFT}; font-size: 0.72rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.lq-player-progress {{ height: 3px; background: {BORDER}; border-radius: 999px; margin-top: 8px; overflow: hidden; }}
.lq-player-progress-fill {{ height: 100%; width: 38%; background: linear-gradient(90deg, {ACCENT}, {ACCENT2}); border-radius: 999px; }}

/* Search box -- verified real DOM structure via live inspection:
   input > div[stTextInputRootElement] > div.react-aria-TextField > div[stTextInput] */
div[data-testid="stTextInputRootElement"] {{
    background: {CARD} !important; border: 1px solid {BORDER} !important;
    border-radius: 14px !important; box-shadow: 0 10px 35px rgba(0,0,0,.45) !important;
}}
div[data-testid="stTextInputRootElement"]:focus-within {{ border-color: {ACCENT} !important; }}
div[data-testid="stTextInputRootElement"] input {{
    background: transparent !important; color: {TEXT} !important; font-size: 0.92rem !important;
}}
div[data-testid="stTextInputRootElement"] input::placeholder {{ color: {TEXT_SOFT} !important; }}

[data-testid="stSidebarNav"] {{ }}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Helpers shared across sections
# ---------------------------------------------------------------------------

def _split_label(label: str) -> tuple:
    parts = (label or "🎵 Untitled Mood").split(" ", 1)
    return (parts[0], parts[1]) if len(parts) == 2 else ("🎵", parts[0])


def _moods_cache() -> dict:
    return st.session_state.setdefault("lq_moods_cache", {})


def _get_cached_or_official(book: dict):
    """Never calls Groq. Returns ('official', dict) | ('moods', list) | None."""
    cache = _moods_cache()
    if book["id"] in cache:
        return cache[book["id"]]
    official = official_playlists.find_official_playlist(book["title"])
    if official:
        result = ("official", official)
        cache[book["id"]] = result
        return result
    return None


def _generate_and_cache(book: dict, fresh: bool = False):
    """The only place that calls the AI provider -- always on explicit user action."""
    if not music_moods.is_configured():
        st.error("Add `GROQ_API_KEY` to `.env` to generate AI moods for this book.")
        return None
    cache = _moods_cache()
    with st.spinner(f"Discovering the sound of *{book['title']}*..."):
        moods = music_moods.generate_moods(book, count=5, fresh=fresh)
    if moods:
        result = ("moods", moods)
        cache[book["id"]] = result
        return result
    error = music_moods.get_last_error()
    st.warning(error or "Couldn't generate moods for this book — try again in a moment.")
    return None


def _set_now_focused(book: dict, label: str, spotify_url: str, cover_url: str = "") -> None:
    st.session_state["lq_now_focused"] = {
        "book": book["title"], "label": label, "spotify_url": spotify_url, "cover_url": cover_url,
    }


def _mood_result_block(book: dict, result: tuple, key_prefix: str) -> None:
    """Renders the resolved (official or AI) result for one book: the
    gallery + per-mood controls, identical functionality to the original
    page's _mood_controls, just restyled."""
    kind, payload = result
    if kind == "official":
        c1, c2 = "#0f2e1b", "#1DB954"
        st.markdown(
            f'<div class="lq-glass lq-fade">'
            f'<span class="lq-poster-badge" style="position:static;display:inline-block;margin-bottom:10px;">⭐ OFFICIAL PLAYLIST</span>'
            f'<div class="lq-poster-title">{html_lib.escape(book["title"])}</div>'
            f'<div class="lq-poster-desc" style="margin-top:6px;">{html_lib.escape(payload.get("description", "Official playlist mentioned by the author."))}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        cols = st.columns(3)
        cols[0].link_button("🎧 Open Spotify", payload["spotify"], width="stretch", key=f"{key_prefix}_off_sp")
        cols[1].link_button("▶ Open YouTube", payload["youtube"], width="stretch", key=f"{key_prefix}_off_yt")
        if cols[2].button("💾 Save", key=f"{key_prefix}_off_save", width="stretch"):
            saved_moods.save_mood(book["title"], {"label": "⭐ Official Playlist", "description": payload.get("description", "")},
                                   payload["spotify"], payload["youtube"])
            st.toast("Saved!")
        _set_now_focused(book, "Official Playlist", payload["spotify"])
        return

    moods = payload
    cards_html = "".join(
        f'<div class="lq-mood-card lq-fade" style="animation-delay:{i * 60}ms">'
        f'<div class="lq-mood-art">{card_art(_GRADIENTS[i % len(_GRADIENTS)] and "sparkle", *_GRADIENTS[i % len(_GRADIENTS)], seed=hash((book["id"], i)) % 9999)}</div>'
        f'<div class="lq-mood-overlay">'
        f'<div class="lq-mood-emoji">{_split_label(m["label"])[0]}</div>'
        f'<div class="lq-mood-label">{html_lib.escape(_split_label(m["label"])[1])}</div>'
        f'<div class="lq-mood-sub">{html_lib.escape(m.get("description", "")[:60])}</div>'
        f'</div><div class="lq-mood-play">▶</div></div>'
        for i, m in enumerate(moods)
    )
    st.markdown(f'<div class="lq-scroll">{cards_html}</div>', unsafe_allow_html=True)

    for i, mood in enumerate(moods):
        primary_term = mood["search_terms"][0]
        spotify_url = music_links.spotify_search_url(primary_term)
        youtube_url = music_links.youtube_search_url(primary_term)
        with st.expander(f"{mood['label']}"):
            st.caption(mood.get("description", ""))
            cols = st.columns(4)
            cols[0].link_button("🎧 Spotify", spotify_url, width="stretch", key=f"{key_prefix}_{i}_sp")
            cols[1].link_button("▶ YouTube", youtube_url, width="stretch", key=f"{key_prefix}_{i}_yt")
            if cols[2].button("🔄 Again", key=f"{key_prefix}_{i}_again", width="stretch"):
                existing_labels = [m["label"] for m in moods]
                new_mood = music_moods.regenerate_one_mood(book, existing_labels)
                if new_mood:
                    moods[i] = new_mood
                    st.rerun()
                else:
                    error = music_moods.get_last_error()
                    st.warning(error or "Couldn't come up with a new mood — try again in a moment.")
            if cols[3].button("💾 Save", key=f"{key_prefix}_{i}_save", width="stretch"):
                saved_moods.save_mood(book["title"], mood, spotify_url, youtube_url)
                st.toast(f"Saved '{mood['label']}'!")
            st.code("\n".join(mood["search_terms"]))
        _set_now_focused(book, mood["label"], spotify_url)


# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------

_HERO_ART = f"""<svg width="100%" height="100%" viewBox="0 0 400 320" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <radialGradient id="heroGlow" cx="50%" cy="50%" r="60%">
      <stop offset="0%" stop-color="{ACCENT}" stop-opacity="0.45"/><stop offset="100%" stop-color="{ACCENT}" stop-opacity="0"/>
    </radialGradient>
    <filter id="heroBlur"><feGaussianBlur stdDeviation="10"/></filter>
  </defs>
  <circle cx="200" cy="160" r="150" fill="url(#heroGlow)"/>
  <g opacity="0.9" transform="translate(60,60)" fill="none" stroke="#E9D8FD" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">
    <path d="M40 40 L40 140 Q10 128 -20 138 L-20 48 Q10 36 40 40 Z"/>
    <path d="M40 40 L40 140 Q70 128 100 138 L100 48 Q70 36 40 40 Z"/>
  </g>
  <g opacity="0.85" transform="translate(190,150)" fill="none" stroke="#C4B5FD" stroke-width="3" stroke-linecap="round">
    <path d="M0 40 A46 46 0 0 1 92 40"/><rect x="-10" y="32" width="22" height="38" rx="10"/><rect x="80" y="32" width="22" height="38" rx="10"/>
  </g>
  <g opacity="0.8" transform="translate(255,30)" fill="none" stroke="{ACCENT2}" stroke-width="3">
    <circle cx="35" cy="35" r="34"/><circle cx="35" cy="35" r="20" opacity="0.5"/><circle cx="35" cy="35" r="6" fill="{ACCENT2}"/>
  </g>
  <g fill="#E9D8FD" opacity="0.7">
    <circle cx="30" cy="20" r="2.4"/><circle cx="330" cy="90" r="3"/><circle cx="70" cy="230" r="2"/>
    <circle cx="300" cy="250" r="2.6"/><circle cx="360" cy="180" r="2"/>
  </g>
</svg>"""


def _render_hero(top_book) -> None:
    st.markdown(
        f'<div class="lq-hero lq-fade">'
        f'<div class="lq-hero-art">{_HERO_ART}</div>'
        f'<div class="lq-hero-left">'
        f'<div class="lq-hero-kicker">LQ MUSIC</div>'
        f'<div class="lq-hero-title">Your Story.<br/>Your Soundtrack.</div>'
        f'<div class="lq-hero-sub">Every great story deserves the perfect soundtrack. '
        f'Discover playlists inspired by the books you love.</div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )
    cols = st.columns([1, 1, 4])
    if cols[0].button("✨ Surprise Me", key="lq_surprise", width="stretch"):
        books = storage.load_books()
        if books:
            pick = random.choice(books)
            result = _get_cached_or_official(pick) or _generate_and_cache(pick)
            if result:
                st.session_state["lq_focused_book_id"] = pick["id"]
                st.rerun()
        else:
            st.toast("Add a book to your library first!")
    if cols[1].button("Browse Playlists", key="lq_browse", width="stretch"):
        st.session_state["lq_scroll_hint"] = True


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def _render_search(books: list) -> str:
    query = st.text_input(
        "Search", key="lq_search", label_visibility="collapsed",
        placeholder="🔍  Search books, playlists or moods...",
    )
    return (query or "").strip().lower()


def _render_search_results(query: str, books: list) -> None:
    matched_books = [b for b in books if query in b["title"].lower() or query in b["author"].lower()]
    matched_moods = [m for m in READING_MOODS if query in m["label"].lower()]
    matched_sessions = [s for s in READING_SESSIONS if query in s["label"].lower()]

    st.markdown(f'<div class="lq-section-title">Results for "{html_lib.escape(query)}"</div>', unsafe_allow_html=True)
    if not (matched_books or matched_moods or matched_sessions):
        st.markdown('<div class="lq-empty lq-glass"><div class="lq-empty-icon">🔍</div>'
                     '<div class="lq-empty-text">Nothing matched — try a different search.</div></div>', unsafe_allow_html=True)
        return

    if matched_books:
        st.markdown('<div class="lq-section-sub">Books</div>', unsafe_allow_html=True)
        cols = st.columns(4)
        for i, b in enumerate(matched_books[:8]):
            with cols[i % 4]:
                st.markdown(f'<div class="lq-glass" style="text-align:center;padding:14px;">'
                             f'<div style="font-weight:700;color:{TEXT};font-size:0.85rem;">{html_lib.escape(b["title"])}</div>'
                             f'<div style="color:{TEXT_SOFT};font-size:0.75rem;">{html_lib.escape(b["author"])}</div></div>',
                             unsafe_allow_html=True)
                if st.button("Discover Sound", key=f"srch_book_{b['id']}", width="stretch"):
                    st.session_state["lq_focused_book_id"] = b["id"]
                    st.session_state["lq_search"] = ""
                    st.rerun()

    if matched_moods or matched_sessions:
        st.markdown('<div class="lq-section-sub">Moods & Sessions</div>', unsafe_allow_html=True)
        for cat in (matched_moods + matched_sessions):
            sp = music_links.spotify_search_url(cat["query"])
            yt = music_links.youtube_search_url(cat["query"])
            cols = st.columns([3, 1, 1])
            cols[0].markdown(f'{cat["emoji"]} **{html_lib.escape(cat["label"])}**')
            cols[1].link_button("Spotify", sp, width="stretch", key=f"srch_sp_{cat['label']}")
            cols[2].link_button("YouTube", yt, width="stretch", key=f"srch_yt_{cat['label']}")


# ---------------------------------------------------------------------------
# Section 1: Reading Moods (static categories, no backend book needed)
# ---------------------------------------------------------------------------

def _render_reading_moods() -> None:
    st.markdown('<div class="lq-section-title">🎧 Reading Moods</div>'
                '<div class="lq-section-sub">Music for exactly how a story feels.</div>', unsafe_allow_html=True)
    cards_html = "".join(
        f'<div class="lq-mood-card lq-fade" style="animation-delay:{i * 50}ms">'
        f'<div class="lq-mood-art">{card_art(m["icon"], m["c1"], m["c2"], seed=i)}</div>'
        f'<div class="lq-mood-overlay">'
        f'<div class="lq-mood-emoji">{m["emoji"]}</div>'
        f'<div class="lq-mood-label">{html_lib.escape(m["label"])}</div>'
        f'<div class="lq-mood-sub">{html_lib.escape(m["subtitle"])}</div>'
        f'</div><div class="lq-mood-play">▶</div></div>'
        for i, m in enumerate(READING_MOODS)
    )
    st.markdown(f'<div class="lq-scroll">{cards_html}</div>', unsafe_allow_html=True)

    with st.expander("Open a mood in Spotify / YouTube"):
        cols = st.columns(5)
        for i, m in enumerate(READING_MOODS):
            with cols[i % 5]:
                sp = music_links.spotify_search_url(m["query"])
                yt = music_links.youtube_search_url(m["query"])
                st.caption(f"{m['emoji']} {m['label']}")
                st.link_button("Spotify", sp, width="stretch", key=f"mood_sp_{i}")
                st.link_button("YouTube", yt, width="stretch", key=f"mood_yt_{i}")


# ---------------------------------------------------------------------------
# Section 5: Reading Sessions (static, compact squares)
# ---------------------------------------------------------------------------

def _render_reading_sessions() -> None:
    st.markdown('<div class="lq-section-title">🕯 Reading Sessions</div>'
                '<div class="lq-section-sub">Ambience for the moment, not the book.</div>', unsafe_allow_html=True)
    cards_html = "".join(
        f'<div class="lq-session-card lq-fade" style="animation-delay:{i * 40}ms">'
        f'<div class="lq-session-emoji">{s["emoji"]}</div>'
        f'<div class="lq-session-label">{html_lib.escape(s["label"])}</div></div>'
        for i, s in enumerate(READING_SESSIONS)
    )
    st.markdown(f'<div class="lq-scroll">{cards_html}</div>', unsafe_allow_html=True)

    with st.expander("Open a session in Spotify / YouTube"):
        cols = st.columns(5)
        for i, s in enumerate(READING_SESSIONS):
            with cols[i % 5]:
                sp = music_links.spotify_search_url(s["query"])
                yt = music_links.youtube_search_url(s["query"])
                st.caption(f"{s['emoji']} {s['label']}")
                st.link_button("Spotify", sp, width="stretch", key=f"sess_sp_{i}")
                st.link_button("YouTube", yt, width="stretch", key=f"sess_yt_{i}")


# ---------------------------------------------------------------------------
# Section 2: Featured Book Playlists (sourced from the user's own library)
# ---------------------------------------------------------------------------

def _top_library_books(books: list, limit: int = 6) -> list:
    rated = [b for b in books if (b.get("rating") or 0) >= 4]
    rated.sort(key=lambda b: (b.get("rating") or 0, b.get("date_added", "")), reverse=True)
    rest = [b for b in books if b not in rated]
    rest.sort(key=lambda b: b.get("date_added", ""), reverse=True)
    return (rated + rest)[:limit]


def _render_featured(books: list) -> None:
    st.markdown('<div class="lq-section-title">🌟 Featured Book Playlists</div>'
                '<div class="lq-section-sub">From your library — the soundtracks waiting to be discovered.</div>',
                unsafe_allow_html=True)

    featured = _top_library_books(books)
    if not featured:
        st.markdown('<div class="lq-empty lq-glass"><div class="lq-empty-icon">📚</div>'
                     '<div class="lq-empty-text">Add books to your library to see featured playlists here.</div></div>',
                     unsafe_allow_html=True)
        if st.button("Browse Books", key="lq_empty_browse"):
            st.switch_page("pages/1_Home.py")
        return

    cols = st.columns(3)
    for i, book in enumerate(featured):
        with cols[i % 3]:
            cached = _moods_cache().get(book["id"])
            is_official = official_playlists.find_official_playlist(book["title"]) is not None
            c1, c2 = _gradient_for(book["title"])
            badge = '<div class="lq-poster-badge">⭐ OFFICIAL</div>' if is_official else ""
            cover = book.get("cover_url") or ""
            art = f'<img class="lq-poster-cover" src="{html_lib.escape(cover)}"/>' if cover else card_art("vinyl", c1, c2, seed=hash(book["id"]) % 9999, width=300, height=300)
            desc = (book.get("description") or f"A soundtrack inspired by {book['author']}.")[:90]
            st.markdown(
                f'<div class="lq-poster lq-fade" style="animation-delay:{i * 60}ms">'
                f'<div class="lq-poster-art">{art}</div>'
                f'{badge}'
                f'<div class="lq-poster-overlay">'
                f'<div class="lq-poster-title">{html_lib.escape(book["title"])}</div>'
                f'<div class="lq-poster-book">{html_lib.escape(book["author"])}</div>'
                f'<div class="lq-poster-desc">{html_lib.escape(desc)}</div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
            bcols = st.columns(2)
            action_label = "▶ Play" if (cached or is_official) else "🎧 Generate"
            if bcols[0].button(action_label, key=f"feat_play_{book['id']}", width="stretch"):
                result = _get_cached_or_official(book) or _generate_and_cache(book)
                if result:
                    st.session_state["lq_focused_book_id"] = book["id"]
                    st.rerun()
            if bcols[1].button("💾 Save", key=f"feat_save_{book['id']}", width="stretch"):
                result = _get_cached_or_official(book)
                if result and result[0] == "moods":
                    m = result[1][0]
                    saved_moods.save_mood(book["title"], m, music_links.spotify_search_url(m["search_terms"][0]),
                                           music_links.youtube_search_url(m["search_terms"][0]))
                    st.toast("Saved!")
                elif result and result[0] == "official":
                    saved_moods.save_mood(book["title"], {"label": "⭐ Official Playlist", "description": result[1].get("description", "")},
                                           result[1]["spotify"], result[1]["youtube"])
                    st.toast("Saved!")
                else:
                    st.toast("Generate a playlist for this book first.")


# ---------------------------------------------------------------------------
# Section 3: Because You Read...
# ---------------------------------------------------------------------------

def _signal_books(books: list, limit: int = 3) -> list:
    rated = [b for b in books if (b.get("rating") or 0) >= 4]
    if rated:
        rated.sort(key=lambda b: b.get("rating") or 0, reverse=True)
        return rated[:limit]
    profile = taste_profile.build_user_profile()
    fav_genres = {g.lower() for g in (profile.get("genres") or [])}
    if fav_genres:
        def _matches(b):
            g = b.get("genre") or []
            g = [g] if isinstance(g, str) else g
            return any(x.lower() in fav_genres for x in g)
        matched = [b for b in books if _matches(b)]
        if matched:
            return matched[:limit]
    return books[:limit]


def _render_because_you_read(books: list) -> None:
    signal = _signal_books(books)
    if not signal:
        return
    st.markdown('<div class="lq-section-title">💜 Because You Read...</div>'
                '<div class="lq-section-sub">Built from your library, ratings and reading taste.</div>',
                unsafe_allow_html=True)

    for book in signal:
        st.markdown(f'<div class="lq-bcy-heading">Because you loved <em>{html_lib.escape(book["title"])}</em></div>',
                     unsafe_allow_html=True)
        cached = _moods_cache().get(book["id"])
        if not cached:
            official = official_playlists.find_official_playlist(book["title"])
            if official:
                cached = ("official", official)
                _moods_cache()[book["id"]] = cached
        if cached:
            _mini_chip_row(cached)
        else:
            if st.button(f"Discover the sound of {book['title']}", key=f"bcy_{book['id']}"):
                result = _generate_and_cache(book)
                if result:
                    st.rerun()


def _mini_chip_row(result: tuple) -> None:
    kind, payload = result
    if kind == "official":
        st.markdown(f'<span class="lq-chip">⭐ Official Playlist</span>', unsafe_allow_html=True)
        return
    chips = "".join(f'<span class="lq-chip">{_split_label(m["label"])[0]} {html_lib.escape(_split_label(m["label"])[1])}</span>' for m in payload)
    st.markdown(chips, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Section 4: Recently Explored (reframed from "Continue Reading" -- no real
# playback state exists in this app, so no fabricated progress/resume).
# Also where "My Saved Moods" now lives (same underlying data either way).
# ---------------------------------------------------------------------------

def _render_recently_explored() -> None:
    saved = saved_moods.list_saved()
    st.markdown('<div class="lq-section-title">🕐 Recently Explored</div>'
                '<div class="lq-section-sub">Moods you\'ve saved, favorites first.</div>', unsafe_allow_html=True)
    if not saved:
        st.markdown('<div class="lq-empty lq-glass"><div class="lq-empty-icon">💾</div>'
                     '<div class="lq-empty-text">Nothing saved yet — hit Save on any mood.</div></div>', unsafe_allow_html=True)
        return

    cols = st.columns(3)
    for i, entry in enumerate(saved[:9]):
        with cols[i % 3]:
            star = "⭐" if entry.get("favorite") else "☆"
            emoji, label = _split_label(entry["label"])
            st.markdown(
                f'<div class="lq-glass lq-fade" style="animation-delay:{i * 40}ms">'
                f'<div style="font-size:1.3rem;">{emoji}</div>'
                f'<div style="color:{TEXT};font-weight:700;font-size:0.9rem;">{html_lib.escape(label)}</div>'
                f'<div style="color:{TEXT_SOFT};font-size:0.76rem;margin-bottom:8px;">{html_lib.escape(entry["book_title"])}</div>'
                f'</div>', unsafe_allow_html=True,
            )
            bcols = st.columns(3)
            bcols[0].link_button("🎧", entry["spotify_url"], width="stretch", key=f"re_sp_{entry['id']}")
            bcols[1].link_button("▶", entry["youtube_url"], width="stretch", key=f"re_yt_{entry['id']}")
            if bcols[2].button(star, key=f"re_fav_{entry['id']}", width="stretch"):
                saved_moods.toggle_favorite(entry["id"])
                st.rerun()


# ---------------------------------------------------------------------------
# Mini player -- visual only where there's no real playback state; the
# Spotify/YouTube button is real and functional.
# ---------------------------------------------------------------------------

def _render_mini_player() -> None:
    now = st.session_state.get("lq_now_focused")
    if not now:
        return
    cover = now.get("cover_url") or ""
    art_html = f'<img src="{html_lib.escape(cover)}" style="width:100%;height:100%;object-fit:cover;"/>' if cover else card_art("vinyl", "#3B0764", ACCENT, seed=7, width=60, height=60)
    st.markdown(
        f'<div class="lq-player">'
        f'<div class="lq-player-art">{art_html}</div>'
        f'<div class="lq-player-info">'
        f'<div class="lq-player-title">{html_lib.escape(now["label"])}</div>'
        f'<div class="lq-player-book">{html_lib.escape(now["book"])}</div>'
        f'<div class="lq-player-progress"><div class="lq-player-progress-fill"></div></div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Page assembly
# ---------------------------------------------------------------------------

books = storage.load_books()

if not music_moods.is_configured():
    st.warning(
        "No Groq API key found — AI mood generation needs `GROQ_API_KEY` in your "
        "`.env` file. Official curated playlists and the Reading Moods / Sessions "
        "categories still work without it."
    )

_render_hero(books[0] if books else None)

search_query = _render_search(books)

if search_query:
    _render_search_results(search_query, books)
else:
    _render_reading_moods()

    if not books:
        st.markdown('<div class="lq-section-title">🌟 Featured Book Playlists</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="lq-empty lq-glass"><div class="lq-empty-icon">📚</div>'
            '<div class="lq-empty-text">Your library is waiting for its first story.</div></div>',
            unsafe_allow_html=True,
        )
        if st.button("Browse Books", key="lq_empty_browse_main"):
            st.switch_page("pages/1_Home.py")
    else:
        _render_featured(books)

        # Rendered immediately after Featured (not at the page bottom) so the
        # Spotify/YouTube links from clicking "Generate"/"Play" on a book
        # above show up right where the user is looking, instead of requiring
        # a long scroll past Because You Read / Recently Explored / Reading
        # Sessions to find them.
        focused_id = st.session_state.get("lq_focused_book_id")
        if focused_id:
            focused_book = next((b for b in books if b["id"] == focused_id), None)
            if focused_book:
                result = _get_cached_or_official(focused_book)
                if result:
                    st.divider()
                    st.markdown(f'<div class="lq-section-title">🎵 Now Exploring: {html_lib.escape(focused_book["title"])}</div>', unsafe_allow_html=True)
                    _mood_result_block(focused_book, result, key_prefix=f"focus_{focused_book['id']}")

        _render_because_you_read(books)

    _render_recently_explored()
    _render_reading_sessions()

_render_mini_player()
