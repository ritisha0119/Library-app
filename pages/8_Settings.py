"""Settings — appearance controls (Dark/Light mode, 3 accent colors) plus a
feature-guide grid linking out to every existing LoreQ page.

UI + a thin persistence layer only. All appearance state lives in
logic/theme.py (get_palette/get_settings/set_mode/set_accent), backed by
data/settings.json via logic/storage.py -- the same load/save pattern every
other piece of app state already uses. Nothing here touches recommendation
scoring, search, Scanner/OCR, Companion chat, LQMusic links, Wishlist, or
Reading Journal logic; the "Try it ->" buttons are pure st.switch_page calls
to pages that already exist and are otherwise untouched.
"""

import html as html_lib
import random

import streamlit as st

from logic import theme

st.set_page_config(page_title="Settings - LoreQ AI", page_icon="⚙️", layout="wide")

_palette = theme.get_palette()
_settings = theme.get_settings()

BG = _palette["BG"]
CARD = _palette["CARD"]
BORDER = _palette["BORDER"]
GLASS_BORDER = _palette["GLASS_BORDER"]
ACCENT = _palette["ACCENT"]
ACCENT2 = _palette["ACCENT2"]
TEXT = _palette["TEXT"]
TEXT_SOFT = _palette["TEXT_SOFT"]
HERO_STOP_1 = _palette["HERO_STOP_1"]
HERO_STOP_2 = _palette["HERO_STOP_2"]
SHADOW_35 = theme.shadow_rgba(0.35, _palette)
SHADOW_45 = theme.shadow_rgba(0.45, _palette)
ACCENT_GLOW_10 = theme.accent_rgba(0.10, _palette)
ACCENT_GLOW_16 = theme.accent_rgba(0.16, _palette)
ACCENT_GLOW_22 = theme.accent_rgba(0.22, _palette)
ACCENT_GLOW_35 = theme.accent_rgba(0.35, _palette)


# ---------------------------------------------------------------------------
# Decorative header art -- same gradient + blur-blob + particles + line-icon
# technique already established in pages/5_Dashboard.py / pages/6_LQMusic.py,
# colored from the *current* accent so it visibly previews the choice being
# made on this page (unlike the per-mood/per-book decorative art elsewhere,
# which is intentionally left tied to its own fixed palette).
# ---------------------------------------------------------------------------

def _particles(seed: int, count: int = 8, w: int = 260, h: int = 180) -> str:
    rng = random.Random(seed)
    return "".join(
        f'<circle cx="{rng.randint(10, w - 10)}" cy="{rng.randint(10, h - 10)}" '
        f'r="{rng.uniform(1, 2.4):.1f}" fill="#ffffff" opacity="{rng.uniform(0.25, 0.6):.2f}"/>'
        for _ in range(count)
    )


def _hero_art() -> str:
    w, h = 260, 180
    return f"""<svg width="100%" height="100%" viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="setg1" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="{ACCENT}"/><stop offset="100%" stop-color="{ACCENT2}"/>
        </linearGradient>
        <filter id="setblur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="14"/></filter>
      </defs>
      <circle cx="{w * 0.7:.0f}" cy="{h * 0.35:.0f}" r="70" fill="url(#setg1)" opacity="0.35" filter="url(#setblur)"/>
      {_particles(11, w=w, h=h)}
      <g transform="translate(70,40) rotate(-3)" opacity="0.95">
        <rect x="0" y="60" width="110" height="16" rx="3" fill="{ACCENT}"/>
        <rect x="8" y="44" width="94" height="16" rx="3" fill="{ACCENT2}"/>
        <rect x="18" y="28" width="74" height="16" rx="3" fill="{ACCENT}" opacity="0.85"/>
      </g>
      <g transform="translate(178,54)" fill="none" stroke="#ffffff" stroke-width="2.6" stroke-linecap="round" opacity="0.85">
        <rect x="0" y="18" width="12" height="34" rx="2.5"/>
        <path d="M6 0 Q11 8 6 14 Q1 8 6 0 Z" fill="#ffffff" stroke="none"/>
      </g>
    </svg>"""


PAGE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

.stApp {{ background: {BG} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ padding-top: 1.5rem; padding-bottom: 90px; max-width: 1100px; }}
* {{ font-family: 'Inter', sans-serif; }}

@keyframes set-fade-up {{ from {{ opacity: 0; transform: translateY(12px); }} to {{ opacity: 1; transform: translateY(0); }} }}
.set-fade {{ animation: set-fade-up 420ms ease both; }}

/* ---- Hero ---- */
.set-hero {{
    position: relative; border-radius: 24px; overflow: hidden; min-height: 150px;
    display: flex; align-items: center; padding: 34px 40px; margin-bottom: 26px;
    border: 1px solid {GLASS_BORDER}; box-shadow: 0 10px 35px {SHADOW_45};
    background: radial-gradient(ellipse at 78% 25%, {HERO_STOP_1} 0%, {HERO_STOP_2} 55%, {BG} 100%);
}}
.set-hero-art {{ position: absolute; right: -2%; top: 50%; transform: translateY(-50%); width: 38%; height: 90%; opacity: 0.9; pointer-events: none; }}
.set-hero-left {{ position: relative; z-index: 2; max-width: 600px; }}
.set-hero-title {{ color: {TEXT}; font-size: 2.1rem; font-weight: 800; margin-bottom: 4px; }}
.set-hero-sub {{ color: {TEXT_SOFT}; font-size: 0.95rem; }}

/* ---- Section labels ---- */
.set-section-label {{ color: {TEXT_SOFT}; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; font-size: 0.78rem; margin-bottom: 6px; }}
.set-section-sub {{ color: {TEXT_SOFT}; font-size: 0.85rem; margin-bottom: 18px; }}

/* ---- Appearance card -- a real st.container(key=...), not a raw HTML div,
   since splitting one card's HTML open/close tag across multiple
   st.markdown() calls with real widgets in between doesn't nest correctly
   (subsequent Streamlit elements render as siblings, not children). ---- */
.st-key-set_appearance_card {{ background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 22px; padding: 28px;
    box-shadow: 0 10px 35px {SHADOW_45}; margin-bottom: 26px; }}
.set-subsection-title {{ color: {TEXT}; font-weight: 800; font-size: 1.02rem; margin-bottom: 2px; }}
.set-subsection-sub {{ color: {TEXT_SOFT}; font-size: 0.82rem; margin-bottom: 16px; }}

/* ---- Theme / accent tiles ---- */
.set-tile {{
    position: relative; border-radius: 16px; padding: 20px 18px 16px 18px; text-align: center;
    background: {CARD}; border: 2px solid {BORDER}; transition: border-color 200ms ease, box-shadow 200ms ease;
    margin-bottom: 8px;
}}
.set-tile.selected {{ border-color: {ACCENT}; box-shadow: 0 0 0 1px {ACCENT}, 0 0 22px {ACCENT_GLOW_35}; }}
.set-tile-check {{
    position: absolute; top: 10px; right: 10px; width: 20px; height: 20px; border-radius: 50%;
    background: {ACCENT}; color: #fff; font-size: 0.7rem; font-weight: 800;
    display: flex; align-items: center; justify-content: center;
}}
.set-tile-icon {{ font-size: 1.6rem; margin-bottom: 8px; }}
.set-tile-title {{ color: {TEXT}; font-weight: 700; font-size: 0.95rem; margin-bottom: 3px; }}
.set-tile-sub {{ color: {TEXT_SOFT}; font-size: 0.78rem; }}
.set-tile-default {{ color: {ACCENT2}; font-size: 0.68rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; margin-top: 4px; }}
.set-swatch {{ width: 34px; height: 34px; border-radius: 50%; margin: 0 auto 10px auto; box-shadow: inset 0 0 0 3px rgba(255,255,255,0.25); }}

.st-key-set_theme_dark button, .st-key-set_theme_light button,
[class*="st-key-set_accent_"] button {{
    background: transparent !important; color: {TEXT_SOFT} !important; border: 1px solid {BORDER} !important;
    border-radius: 10px !important; font-size: 0.78rem !important; font-weight: 600 !important;
    padding: 0.35rem 0 !important; margin-top: -4px !important;
}}
.st-key-set_theme_dark button:hover, .st-key-set_theme_light button:hover,
[class*="st-key-set_accent_"] button:hover {{
    border-color: {ACCENT} !important; color: {TEXT} !important;
}}

/* ---- Feature guide cards ---- */
.set-feature-card {{
    background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 20px; padding: 22px;
    box-shadow: 0 10px 35px {SHADOW_45}; height: 100%; transition: transform 200ms ease-out, box-shadow 200ms ease-out;
}}
.set-feature-card:hover {{ transform: translateY(-4px); box-shadow: 0 0 22px {ACCENT_GLOW_22}, 0 10px 35px {SHADOW_45}; }}
.set-feature-icon-circle {{
    width: 52px; height: 52px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-size: 1.4rem; background: {ACCENT_GLOW_16}; margin-bottom: 14px;
}}
.set-feature-title {{ color: {TEXT}; font-weight: 800; font-size: 1.05rem; margin-bottom: 6px; }}
.set-feature-desc {{ color: {TEXT_SOFT}; font-size: 0.85rem; line-height: 1.5; margin-bottom: 14px; min-height: 62px; }}

.set-feature-card--featured {{ display: flex; align-items: center; gap: 22px; padding: 26px 30px; }}
.set-feature-card--featured .set-feature-icon-circle {{ width: 64px; height: 64px; font-size: 1.7rem; margin-bottom: 0; flex-shrink: 0; }}
.set-feature-card--featured .set-feature-body {{ flex: 1; min-width: 0; }}
.set-feature-card--featured .set-feature-desc {{ min-height: 0; margin-bottom: 0; }}

[class*="st-key-set_try_"] div[data-testid="stButton"] > button {{
    background: transparent !important; color: {ACCENT2} !important; border: none !important;
    font-weight: 700 !important; font-size: 0.85rem !important; text-align: left !important;
    justify-content: flex-start !important; padding: 0 !important; margin-top: -8px !important;
}}
[class*="st-key-set_try_"] div[data-testid="stButton"] > button:hover {{ color: {ACCENT} !important; transform: translateX(2px); }}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------

st.markdown(
    f'<div class="set-hero set-fade">'
    f'<div class="set-hero-art">{_hero_art()}</div>'
    f'<div class="set-hero-left">'
    f'<div class="set-hero-title">Settings</div>'
    f'<div class="set-hero-sub">Customize your experience. Discover everything LoreQ has to offer.</div>'
    f'</div></div>',
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Appearance
# ---------------------------------------------------------------------------

st.markdown('<div class="set-section-label">Appearance</div>', unsafe_allow_html=True)

with st.container(key="set_appearance_card"):
    st.markdown('<div class="set-subsection-title">Theme</div>', unsafe_allow_html=True)
    theme_cols = st.columns(2)
    theme_options = [
        ("dark", "🌙", "Dark Mode", "The signature LoreQ dark experience.", True),
        ("light", "☀️", "Light Mode", "A clean and bright reading experience.", False),
    ]
    for col, (mode_key, icon, title, desc, is_default) in zip(theme_cols, theme_options):
        with col:
            selected = _settings["theme_mode"] == mode_key
            st.markdown(
                f'<div class="set-tile{" selected" if selected else ""}">'
                + (f'<div class="set-tile-check">✓</div>' if selected else "")
                + f'<div class="set-tile-icon">{icon}</div>'
                f'<div class="set-tile-title">{html_lib.escape(title)}</div>'
                f'<div class="set-tile-sub">{html_lib.escape(desc)}</div>'
                + (f'<div class="set-tile-default">Default</div>' if is_default else "")
                + "</div>",
                unsafe_allow_html=True,
            )
            with st.container(key=f"set_theme_{mode_key}"):
                if st.button(
                    "Selected" if selected else "Select",
                    key=f"set_theme_{mode_key}_btn", width="stretch", disabled=selected,
                ):
                    theme.set_mode(mode_key)
                    st.rerun()

    st.markdown('<div style="margin-top:20px;"></div>', unsafe_allow_html=True)
    st.markdown('<div class="set-subsection-title">Accent Color</div>', unsafe_allow_html=True)
    st.markdown('<div class="set-subsection-sub">Pick your favorite vibe</div>', unsafe_allow_html=True)

    accent_cols = st.columns(3)
    for col, (accent_key, info) in zip(accent_cols, theme.ACCENTS.items()):
        with col:
            selected = _settings["accent"] == accent_key
            st.markdown(
                f'<div class="set-tile{" selected" if selected else ""}">'
                + (f'<div class="set-tile-check">✓</div>' if selected else "")
                + f'<div class="set-swatch" style="background:{info["accent"]};"></div>'
                f'<div class="set-tile-title">{info["emoji"]} {html_lib.escape(info["label"])}</div>'
                + (f'<div class="set-tile-default">Default</div>' if accent_key == "purple" else "")
                + "</div>",
                unsafe_allow_html=True,
            )
            with st.container(key=f"set_accent_{accent_key}"):
                if st.button(
                    "Selected" if selected else "Select",
                    key=f"set_accent_{accent_key}_btn", width="stretch", disabled=selected,
                ):
                    theme.set_accent(accent_key)
                    st.rerun()


# ---------------------------------------------------------------------------
# Explore LoreQ
# ---------------------------------------------------------------------------

st.markdown('<div class="set-section-label" style="margin-top:6px;">Explore LoreQ</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="set-section-sub">Learn about all the features that make your reading journey magical.</div>',
    unsafe_allow_html=True,
)

FEATURES = [
    ("home", "🏠", "Home", "Your personal reading space. View your library, currently reading books, progress, goals and more.", "pages/1_Home.py"),
    ("companion", "🤖", "Reading Companion", "Chat with your AI companion about books, characters, themes and your reading experience.", "pages/4_Companion.py"),
    ("music", "🎧", "LQ Music", "Get a personalized music experience based on your books, reading mood and vibe.", "pages/6_LQMusic.py"),
    ("journal", "📔", "Reading Journal", "Reflect on the books you read. Write your thoughts, favorite quotes and memories.", "pages/5_Dashboard.py"),
    ("scanner", "📸", "AI Scanner", "Upload photos of your books and LoreQ identifies and adds them to your library.", "pages/3_Scanner.py"),
    ("wishlist", "💜", "Wishlist", "Save books you want to read later and keep track of your dream reading list.", "pages/2_Wishlist.py"),
]

for row_start in range(0, len(FEATURES), 3):
    row = FEATURES[row_start:row_start + 3]
    cols = st.columns(3)
    for col, (slug, icon, title, desc, target) in zip(cols, row):
        with col:
            st.markdown(
                f'<div class="set-feature-card set-fade">'
                f'<div class="set-feature-icon-circle">{icon}</div>'
                f'<div class="set-feature-title">{html_lib.escape(title)}</div>'
                f'<div class="set-feature-desc">{html_lib.escape(desc)}</div>'
                "</div>",
                unsafe_allow_html=True,
            )
            with st.container(key=f"set_try_{slug}"):
                if st.button("Try it →", key=f"set_try_{slug}_btn"):
                    st.switch_page(target)

st.markdown(
    f'<div class="set-feature-card set-feature-card--featured set-fade">'
    f'<div class="set-feature-icon-circle">🔮</div>'
    f'<div class="set-feature-body">'
    f'<div class="set-feature-title">Recommendations</div>'
    f'<div class="set-feature-desc">Discover your next favorite read with personalized book recommendations '
    f'based on your preferences, Reading DNA, moods, themes and genres.</div>'
    f'</div></div>',
    unsafe_allow_html=True,
)
with st.container(key="set_try_recommendations"):
    if st.button("Try it →", key="set_try_recommendations_btn"):
        st.switch_page("pages/0_Recommendations.py")
