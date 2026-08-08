"""AI Book Scanner — UI-only redesign matching the dark-purple
glassmorphism visual language of pages/5_Dashboard.py / pages/6_LQMusic.py /
pages/4_Companion.py. Every backend call below (scanner, book_identifier,
book_matcher, book_api, library) is unchanged from the previous version of
this page — same functions, same arguments, same session_state key
(scan_results). Only the layout/CSS/HTML around them changed.
"""

import html as html_lib
import random

import streamlit as st
from PIL import Image

from logic import book_api, book_identifier, book_matcher, cover_cache, library, scanner, theme

st.set_page_config(page_title="Scanner - LoreQ AI", page_icon="📷", layout="wide")

# ---------------------------------------------------------------------------
# Palette — sourced from logic/theme.py, shared by every page.
# ---------------------------------------------------------------------------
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
SUCCESS = _palette["SUCCESS"]
AMBER = _palette["AMBER"]
GLASS_BORDER = _palette["GLASS_BORDER"]
SHADOW_45 = theme.shadow_rgba(0.45, _palette)
SHADOW_55 = theme.shadow_rgba(0.55, _palette)
HAIRLINE_03 = theme.text_rgba(0.028, _palette)
ACCENT_GLOW_0 = theme.accent_rgba(0, _palette)
ACCENT_GLOW_07 = theme.accent_rgba(0.07, _palette)
ACCENT_GLOW_08 = theme.accent_rgba(0.08, _palette)
ACCENT_GLOW_18 = theme.accent_rgba(0.18, _palette)
ACCENT_GLOW_20 = theme.accent_rgba(0.20, _palette)
ACCENT_GLOW_25 = theme.accent_rgba(0.25, _palette)
ACCENT_GLOW_28 = theme.accent_rgba(0.28, _palette)
ACCENT_GLOW_30 = theme.accent_rgba(0.3, _palette)
ACCENT_GLOW_35 = theme.accent_rgba(0.35, _palette)
ACCENT_GLOW_40 = theme.accent_rgba(0.4, _palette)
AMBER_GLOW_08 = theme.amber_rgba(0.08, _palette)
AMBER_GLOW_12 = theme.amber_rgba(0.12, _palette)
AMBER_GLOW_16 = theme.amber_rgba(0.16, _palette)
AMBER_GLOW_35 = theme.amber_rgba(0.35, _palette)
SUCCESS_GLOW_12 = theme.success_rgba(0.12, _palette)
SUCCESS_GLOW_14 = theme.success_rgba(0.14, _palette)
SUCCESS_GLOW_16 = theme.success_rgba(0.16, _palette)
SUCCESS_GLOW_30 = theme.success_rgba(0.3, _palette)

PAGE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

.stApp {{ background: {BG} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ padding-top: 1.5rem; padding-bottom: 80px; max-width: 1200px; }}
* {{ font-family: 'Inter', sans-serif; }}

/* ---- Ambient background: radial glow, faint grid, vignette, particles ---- */
.scan-bg {{
    position: fixed; inset: 0; z-index: -1; pointer-events: none; overflow: hidden;
    background:
        radial-gradient(ellipse 900px 600px at 88% -6%, {ACCENT_GLOW_20} 0%, {ACCENT_GLOW_0} 60%),
        radial-gradient(circle at 50% 50%, transparent 40%, {BG} 100%),
        {BG};
}}
.scan-bg::before {{
    content: ""; position: absolute; inset: 0; opacity: 0.5;
    background-image:
        linear-gradient({HAIRLINE_03} 1px, transparent 1px),
        linear-gradient(90deg, {HAIRLINE_03} 1px, transparent 1px);
    background-size: 42px 42px;
    mask-image: radial-gradient(ellipse 70% 60% at 60% 10%, #000 0%, transparent 75%);
}}
.scan-particle {{ position: absolute; border-radius: 50%; background: {ACCENT}; filter: blur(1px); animation: scan-drift 14s ease-in-out infinite; }}
@keyframes scan-drift {{ 0%, 100% {{ transform: translateY(0) translateX(0); opacity: 0.35; }} 50% {{ transform: translateY(-22px) translateX(10px); opacity: 0.7; }} }}

@keyframes scan-fade-up {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: translateY(0); }} }}
@keyframes scan-pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.45; }} }}
@keyframes scan-shimmer {{ 0% {{ background-position: -300px 0; }} 100% {{ background-position: 300px 0; }} }}
@keyframes scan-spin {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
.scan-fade {{ animation: scan-fade-up 480ms ease both; }}

/* ---- Header ---- */
.scan-header {{ display: flex; align-items: flex-start; gap: 18px; margin-bottom: 32px; }}
.scan-header-icon {{
    width: 60px; height: 60px; flex: 0 0 60px; border-radius: 18px; display: flex; align-items: center;
    justify-content: center; font-size: 1.7rem; background: linear-gradient(135deg, {ACCENT} 0%, {ACCENT_DEEP} 100%);
    box-shadow: 0 10px 24px {ACCENT_GLOW_35};
}}
.scan-header-title {{ color: {TEXT}; font-size: 2rem; font-weight: 800; line-height: 1.2; margin-bottom: 6px; }}
.scan-header-sub {{ color: {TEXT_SOFT}; font-size: 0.95rem; line-height: 1.6; max-width: 680px; }}

/* ---- Generic glass card ---- */
.scan-glass {{ background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 22px; padding: 24px;
    box-shadow: 0 10px 35px {SHADOW_45}; }}

/* ---- OCR-missing warning card (amber) ---- */
.scan-warn-card {{
    background: linear-gradient(180deg, {AMBER_GLOW_08} 0%, {CARD} 65%);
    border: 1px solid {AMBER_GLOW_35}; border-radius: 22px; padding: 34px; text-align: center;
    box-shadow: 0 10px 35px {SHADOW_45}; max-width: 620px; margin: 12px auto;
}}
.scan-warn-icon {{ font-size: 2.4rem; margin-bottom: 12px; }}
.scan-warn-title {{ color: {TEXT}; font-weight: 800; font-size: 1.2rem; margin-bottom: 10px; }}
.scan-warn-text {{ color: {TEXT_SOFT}; font-size: 0.9rem; line-height: 1.6; margin-bottom: 22px; }}

/* ---- Groq-missing soft notice ---- */
.scan-info-card {{
    background: {ACCENT_GLOW_08}; border: 1px solid {ACCENT_GLOW_25}; border-radius: 16px;
    padding: 14px 18px; color: {ACCENT2}; font-size: 0.84rem; line-height: 1.5; margin-bottom: 20px;
}}

/* ---- Upload card ---- */
.st-key-scan_upload_card {{
    background: {CARD} !important; border: 2px dashed {ACCENT_GLOW_40} !important; border-radius: 22px !important;
    padding: 30px 22px 14px 22px !important; text-align: center; transition: border-color 250ms ease-out, box-shadow 250ms ease-out, transform 250ms ease-out;
    box-shadow: 0 10px 35px {SHADOW_45};
}}
.st-key-scan_upload_card:hover {{
    border-color: {ACCENT} !important; box-shadow: 0 0 32px {ACCENT_GLOW_28}, 0 10px 35px {SHADOW_45};
    transform: translateY(-2px);
}}
.st-key-scan_upload_card [data-testid="stFileUploaderDropzone"] {{
    background: transparent !important; border: none !important; box-shadow: none !important;
}}
.st-key-scan_upload_card [data-testid="stFileUploaderDropzoneInstructions"] span,
.st-key-scan_upload_card [data-testid="stFileUploaderDropzoneInstructions"] small {{
    color: {TEXT_SOFT} !important; font-size: 0.78rem !important;
}}
.st-key-scan_upload_card [data-testid="stFileUploaderDropzone"] [data-testid^="stBaseButton"] {{
    background: linear-gradient(135deg, {ACCENT} 0%, {ACCENT_DEEP} 100%) !important; border: none !important;
    border-radius: 12px !important; box-shadow: 0 10px 24px {ACCENT_GLOW_35} !important;
}}
.st-key-scan_upload_card [data-testid="stFileUploaderDropzone"] [data-testid^="stBaseButton"] p,
.st-key-scan_upload_card [data-testid="stFileUploaderDropzone"] [data-testid^="stBaseButton"] span {{
    color: #fff !important; font-weight: 700 !important;
}}
.scan-upload-icon {{ font-size: 2.6rem; margin-bottom: 6px; animation: scan-pulse 3s ease-in-out infinite; }}
.scan-upload-title {{ color: {TEXT}; font-weight: 800; font-size: 1.15rem; margin-bottom: 2px; }}
.scan-upload-or {{ color: {TEXT_SOFT}; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 8px; }}

[data-testid="stImage"] img {{
    border-radius: 18px !important; border: 1px solid {GLASS_BORDER}; box-shadow: 0 10px 35px {SHADOW_45} !important;
}}

/* ---- How AI Works: horizontal numbered stepper ---- */
.scan-howai-title {{ color: {TEXT}; font-weight: 800; font-size: 1.1rem; margin-bottom: 20px; }}
.scan-step-row {{ display: flex; align-items: flex-start; justify-content: space-between; flex-wrap: wrap; gap: 10px 0; }}
.scan-step {{ display: flex; flex-direction: column; align-items: center; text-align: center; width: 66px;
    transition: transform 200ms ease-out; }}
.scan-step:hover {{ transform: translateY(-3px); }}
.scan-step-icon {{
    position: relative; width: 42px; height: 42px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-size: 1.05rem; background: {CARD2}; border: 1px solid {GLASS_BORDER}; margin-bottom: 8px;
    box-shadow: 0 0 0 4px {ACCENT_GLOW_07};
}}
.scan-step-num {{
    position: absolute; top: -4px; right: -4px; width: 17px; height: 17px; border-radius: 50%; font-size: 0.58rem; font-weight: 800;
    display: flex; align-items: center; justify-content: center; color: #fff;
    background: linear-gradient(135deg, {ACCENT} 0%, {ACCENT_DEEP} 100%); border: 2px solid {CARD};
}}
.scan-step-title {{ color: {TEXT}; font-weight: 700; font-size: 0.72rem; line-height: 1.2; }}
.scan-step-arrow {{ color: {ACCENT}; font-size: 1rem; opacity: 0.55; align-self: center; margin-top: 13px; }}

/* ---- Progress card ---- */
.scan-progress-card {{ background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 22px; padding: 26px;
    box-shadow: 0 10px 35px {SHADOW_45}; margin: 18px 0; }}
.scan-progress-title {{ color: {TEXT}; font-weight: 800; font-size: 1.05rem; margin-bottom: 14px; }}
.scan-progress-track {{ height: 8px; border-radius: 999px; background: {BORDER}; overflow: hidden; margin-bottom: 18px; }}
.scan-progress-fill {{
    height: 100%; width: 40%; border-radius: 999px;
    background: linear-gradient(90deg, {CARD} 0%, {ACCENT} 50%, {CARD} 100%);
    background-size: 600px 100%; animation: scan-shimmer 1.4s linear infinite;
}}
.scan-stage-list {{ display: flex; flex-direction: column; gap: 10px; }}
.scan-stage-item {{ font-size: 0.86rem; display: flex; align-items: center; gap: 10px; }}
.scan-stage-done {{ color: {SUCCESS}; }}
.scan-stage-active {{ color: {TEXT}; font-weight: 700; animation: scan-pulse 1.3s ease-in-out infinite; }}
.scan-stage-pending {{ color: {TEXT_SOFT}; opacity: 0.55; }}

/* ---- Empty state ---- */
.scan-empty {{ text-align: center; padding: 70px 20px; }}
.scan-empty-icon {{ font-size: 3rem; margin-bottom: 16px; opacity: 0.85; }}
.scan-empty-text {{ color: {TEXT_SOFT}; font-size: 0.95rem; line-height: 1.6; max-width: 420px; margin: 0 auto; }}

/* ---- Detected books ---- */
.scan-section-title {{ color: {TEXT}; font-size: 1.25rem; font-weight: 800; margin: 40px 0 4px 0; }}
.scan-section-sub {{ color: {TEXT_SOFT}; font-size: 0.86rem; margin-bottom: 18px; }}
.scan-book-card {{
    background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 22px; padding: 16px; height: 100%;
    box-shadow: 0 10px 35px {SHADOW_45}; transition: transform 220ms ease-out, box-shadow 220ms ease-out, border-color 220ms ease-out;
}}
.scan-book-card:hover {{ transform: translateY(-5px); box-shadow: 0 14px 32px {ACCENT_GLOW_25}, 0 10px 35px {SHADOW_45}; border-color: {ACCENT_GLOW_30}; }}
.scan-book-top {{ display: flex; gap: 12px; margin-bottom: 10px; }}
.scan-book-cover {{ width: 72px; height: 104px; flex: 0 0 72px; border-radius: 8px; object-fit: cover; background: {CARD2}; }}
.scan-book-info {{ flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }}
.scan-book-title {{ color: {TEXT}; font-weight: 700; font-size: 0.92rem; line-height: 1.25;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }}
.scan-book-author {{ color: {TEXT_SOFT}; font-size: 0.78rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.scan-book-rating {{ color: {AMBER}; font-size: 0.76rem; }}
.scan-badge-row {{ display: flex; gap: 6px; flex-wrap: wrap; margin-top: 2px; }}
.scan-badge {{ font-size: 0.68rem; font-weight: 800; padding: 3px 9px; border-radius: 999px; letter-spacing: 0.02em; }}
.scan-badge-green {{ background: {SUCCESS_GLOW_16}; color: {SUCCESS}; }}
.scan-badge-purple {{ background: {ACCENT_GLOW_18}; color: {ACCENT2}; }}
.scan-badge-amber {{ background: {AMBER_GLOW_16}; color: {AMBER}; }}
.scan-status {{ font-size: 0.68rem; font-weight: 700; padding: 3px 9px; border-radius: 999px; }}
.scan-status-verified {{ background: {SUCCESS_GLOW_12}; color: {SUCCESS}; }}
.scan-status-review {{ background: {AMBER_GLOW_12}; color: {AMBER}; }}
.scan-book-caption {{ color: {TEXT_SOFT}; font-size: 0.78rem; line-height: 1.5; margin: 10px 0 4px 0; }}
.scan-detail-meta {{ color: {TEXT_SOFT}; font-size: 0.78rem; line-height: 1.6; }}
.scan-detail-alt-row {{ display: flex; align-items: center; gap: 10px; padding: 6px 0; }}
.scan-detail-alt-cover {{ width: 34px; height: 50px; border-radius: 4px; object-fit: cover; background: {CARD2}; }}

/* ---- Buttons ---- */
div[data-testid="stButton"] > button, div[data-testid="stLinkButton"] > a {{
    border-radius: 12px !important; font-weight: 600 !important; font-size: 0.85rem !important;
    transition: transform 200ms ease-out, box-shadow 200ms ease-out, border-color 200ms ease-out !important;
    background: {CARD} !important; color: {TEXT} !important; border: 1px solid {BORDER} !important;
}}
div[data-testid="stButton"] > button:hover, div[data-testid="stLinkButton"] > a:hover {{
    border-color: {ACCENT} !important; transform: translateY(-2px); box-shadow: 0 6px 18px {ACCENT_GLOW_25} !important;
}}
div[data-testid="stButton"] > button:disabled {{ opacity: 0.6 !important; transform: none !important; }}
.st-key-scan_button div[data-testid="stButton"] > button,
.st-key-scan_lib_btn div[data-testid="stButton"] > button {{
    background: linear-gradient(135deg, {ACCENT} 0%, {ACCENT_DEEP} 100%) !important; border: none !important; color: #fff !important;
    box-shadow: 0 10px 24px {ACCENT_GLOW_35} !important;
}}
[class*="st-key-scan_add_"] div[data-testid="stButton"] > button {{
    background: linear-gradient(135deg, {ACCENT} 0%, {ACCENT_DEEP} 100%) !important; border: none !important; color: #fff !important;
}}
[class*="st-key-scan_add_"] div[data-testid="stButton"] > button:disabled {{
    background: {SUCCESS_GLOW_14} !important; color: {SUCCESS} !important; border: 1px solid {SUCCESS_GLOW_30} !important;
}}
[class*="st-key-scan_wish_"] div[data-testid="stButton"] > button {{
    background: transparent !important; border: 1px solid {BORDER} !important; color: {ACCENT2} !important;
    font-size: 1.1rem !important; padding: 0 !important;
}}
[class*="st-key-scan_wish_"] div[data-testid="stButton"] > button:hover {{
    border-color: {ACCENT} !important; color: {ACCENT} !important;
}}

/* ---- Popover ("Details") ---- */
[data-testid="stPopoverButton"] {{
    background: {CARD} !important; color: {TEXT} !important; border: 1px solid {BORDER} !important;
    border-radius: 12px !important; font-weight: 600 !important; font-size: 0.85rem !important;
    transition: border-color 200ms ease-out !important;
}}
[data-testid="stPopoverButton"]:hover {{ border-color: {ACCENT} !important; }}
[data-testid="stPopoverBody"] {{
    background: {CARD2} !important; border: 1px solid {GLASS_BORDER} !important; border-radius: 16px !important;
    box-shadow: 0 14px 34px {SHADOW_55} !important;
}}
[data-testid="stPopoverBody"] p, [data-testid="stPopoverBody"] span,
[data-testid="stPopoverBody"] label, [data-testid="stPopoverBody"] div {{ color: {TEXT}; }}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)


def _particles_html(seed: int = 7, count: int = 10) -> str:
    rng = random.Random(seed)
    dots = []
    for _ in range(count):
        top = rng.uniform(0, 90)
        left = rng.uniform(0, 100)
        size = rng.uniform(2, 5)
        delay = rng.uniform(0, 6)
        dots.append(
            f'<div class="scan-particle" style="top:{top:.1f}%; left:{left:.1f}%; '
            f'width:{size:.1f}px; height:{size:.1f}px; animation-delay:{delay:.1f}s;"></div>'
        )
    return "".join(dots)


st.markdown(f'<div class="scan-bg">{_particles_html()}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.markdown(
    '<div class="scan-header scan-fade">'
    '<div class="scan-header-icon">📷</div>'
    '<div>'
    '<div class="scan-header-title">AI Book Scanner</div>'
    '<div class="scan-header-sub">Upload photos of your books and let LoreQ AI identify every '
    'title, correct OCR mistakes, verify matches with Google Books, and instantly add them to your '
    'digital library.</div>'
    '</div></div>',
    unsafe_allow_html=True,
)

ai_ready = book_identifier.is_configured()

# ---------------------------------------------------------------------------
# OCR unavailable -- blocking state, nothing below can work without it.
# ---------------------------------------------------------------------------

if not scanner.is_available():
    st.markdown(
        '<div class="scan-warn-card scan-fade">'
        '<div class="scan-warn-icon">⚠️</div>'
        '<div class="scan-warn-title">OCR Engine Not Installed</div>'
        '<div class="scan-warn-text">Tesseract OCR is required for book scanning.<br>'
        'Install it to enable automatic book recognition.<br>'
        'You can still manually add books from your Library.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    warn_cols = st.columns([1, 1, 1])
    with warn_cols[1]:
        bcols = st.columns(2)
        with bcols[0]:
            st.link_button("Installation Guide", "https://github.com/UB-Mannheim/tesseract/wiki", width="stretch")
        with bcols[1]:
            with st.container(key="scan_lib_btn"):
                if st.button("Go to Library", width="stretch"):
                    st.switch_page("pages/1_Home.py")
    st.stop()

if not ai_ready:
    st.markdown(
        '<div class="scan-info-card scan-fade">ℹ️ No Groq API key found — falling back to basic OCR text '
        'search, which handles misspellings much worse. Add <code>GROQ_API_KEY</code> to your '
        '<code>.env</code> file to enable AI-powered book identification.</div>',
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Main layout: Upload | How AI Works
# ---------------------------------------------------------------------------

left, right = st.columns([1.25, 1], gap="large")

with left:
    with st.container(key="scan_upload_card"):
        st.markdown(
            '<div class="scan-upload-icon">☁️</div>'
            '<div class="scan-upload-title">Drop your book photos here</div>'
            '<div class="scan-upload-or">or use the button below</div>',
            unsafe_allow_html=True,
        )
        uploaded = st.file_uploader(
            "Upload a book photo", type=["png", "jpg", "jpeg"],
            key="scan_uploader", label_visibility="collapsed",
        )

    image = None
    if uploaded:
        image = Image.open(uploaded)
        st.image(image, width="stretch", caption="Uploaded photo")
        with st.container(key="scan_button"):
            scan_clicked = st.button("🔍 Scan for books", width="stretch")
    else:
        scan_clicked = False

with right:
    steps = [
        ("📷", "Upload photos"),
        ("🔍", "OCR reads spines"),
        ("🧠", "AI fixes mistakes"),
        ("📚", "Add to Library"),
    ]
    step_html = []
    for idx, (emoji, title) in enumerate(steps):
        step_html.append(
            f'<div class="scan-step"><div class="scan-step-icon">{emoji}'
            f'<div class="scan-step-num">{idx + 1}</div></div>'
            f'<div class="scan-step-title">{html_lib.escape(title)}</div></div>'
        )
        if idx < len(steps) - 1:
            step_html.append('<div class="scan-step-arrow">→</div>')
    st.markdown(
        '<div class="scan-glass scan-fade">'
        '<div class="scan-howai-title">✨ How AI Works</div>'
        f'<div class="scan-step-row">{"".join(step_html)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Scan orchestration -- identical backend calls/session_state keys as before,
# now reporting progress into a live-updating custom card instead of
# st.spinner.
# ---------------------------------------------------------------------------

STAGES = ["Reading book spines", "Correcting OCR mistakes", "Matching Google Books"]


def _render_progress(ph, current: int) -> None:
    items = []
    for idx, label in enumerate(STAGES):
        if idx < current:
            items.append(f'<div class="scan-stage-item scan-stage-done">✔ {html_lib.escape(label)}</div>')
        elif idx == current:
            items.append(f'<div class="scan-stage-item scan-stage-active">◐ {html_lib.escape(label)}</div>')
        else:
            items.append(f'<div class="scan-stage-item scan-stage-pending">○ {html_lib.escape(label)}</div>')
    ph.markdown(
        '<div class="scan-progress-card scan-fade">'
        '<div class="scan-progress-title">Scanning your books...</div>'
        '<div class="scan-progress-track"><div class="scan-progress-fill"></div></div>'
        f'<div class="scan-stage-list">{"".join(items)}</div>'
        '</div>',
        unsafe_allow_html=True,
    )


if uploaded and scan_clicked:
    progress_ph = st.empty()
    _render_progress(progress_ph, current=0)

    raw_text = scanner.extract_raw_text(image)
    _render_progress(progress_ph, current=1)

    if not raw_text.strip():
        progress_ph.empty()
        st.warning(
            "Couldn't read any text from this photo. Try a clearer, closer, "
            "well-lit photo, or add books manually from the Library page."
        )
        st.session_state.pop("scan_results", None)
    else:
        if ai_ready:
            candidates = book_identifier.identify_books(raw_text)
        else:
            candidates = [
                {"title": line, "author": "", "confidence": 0.5}
                for line in scanner.extract_text_guesses(image)
            ]
        _render_progress(progress_ph, current=2)

        if not candidates:
            progress_ph.empty()
            st.warning(
                "Couldn't confidently identify any real books from this photo's "
                "text. Try a clearer photo, or add books manually."
            )
            st.session_state.pop("scan_results", None)
        else:
            results = []
            for cand in candidates:
                matches = book_matcher.find_matches(cand["title"], cand["author"], limit=5)
                results.append({"candidate": cand, "matches": matches})
            st.session_state["scan_results"] = results
            progress_ph.empty()

# ---------------------------------------------------------------------------
# Results / empty state
# ---------------------------------------------------------------------------

_TIER = [(95, "scan-badge-green"), (80, "scan-badge-purple"), (0, "scan-badge-amber")]


def _tier_class(pct: int) -> str:
    for threshold, css_class in _TIER:
        if pct >= threshold:
            return css_class
    return "scan-badge-amber"


def _status_badge(confidence: float) -> str:
    if confidence >= 0.7:
        return '<span class="scan-status scan-status-verified">✔ Verified</span>'
    return '<span class="scan-status scan-status-review">⚠ Needs Review</span>'


def _book_card_html(m: dict, similarity: float, confidence: float) -> str:
    cover = html_lib.escape(cover_cache.get_cover_data_uri(m))
    title = html_lib.escape(m.get("title", "Untitled"))
    author = html_lib.escape(m.get("author", "Unknown"))
    pct = round(similarity * 100)
    badge_class = _tier_class(pct)
    rating = m.get("average_rating")
    rating_html = f'<div class="scan-book-rating">★ {rating:.1f}</div>' if rating else ""
    return (
        '<div class="scan-book-card scan-fade">'
        f'{_status_badge(confidence)}'
        '<div class="scan-book-top" style="margin-top:8px;">'
        f'<img class="scan-book-cover" src="{cover}"/>'
        '<div class="scan-book-info">'
        f'<div class="scan-book-title" title="{title}">{title}</div>'
        f'<div class="scan-book-author">{author}</div>'
        f'{rating_html}'
        '<div class="scan-badge-row">'
        f'<span class="scan-badge {badge_class}">{pct}% Match</span>'
        '</div></div></div></div>'
    )


def _no_match_card_html(header: str, note: str) -> str:
    return (
        '<div class="scan-book-card scan-fade">'
        f'<div class="scan-book-title">{html_lib.escape(header)}</div>'
        '<div class="scan-status scan-status-review" style="display:inline-block;margin-top:6px;">⚠ No Match</div>'
        f'<div class="scan-book-caption">{html_lib.escape(note)}</div>'
        '</div>'
    )


if st.session_state.get("scan_results"):
    st.markdown('<div class="scan-section-title">Detected Books</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="scan-section-sub">Confirm the right match before it\'s added — always double-check.</div>',
        unsafe_allow_html=True,
    )

    results = st.session_state["scan_results"]
    added_ids = st.session_state.setdefault("scan_added_ids", set())

    COLS = 3
    for row_start in range(0, len(results), COLS):
        row = results[row_start:row_start + COLS]
        cols = st.columns(COLS)
        for col_idx, item in enumerate(row):
            i = row_start + col_idx
            cand, matches = item["candidate"], item["matches"]
            title, author, confidence = cand["title"], cand["author"], cand["confidence"]
            header = title + (f" — {author}" if author else "")

            with cols[col_idx]:
                with st.container(key=f"scan_slot_{i}"):
                    if not matches:
                        error = book_api.get_last_error()
                        note = error or (
                            "No confident matches found for this one — it may not be a real, "
                            "findable book, or the photo was too unclear."
                        )
                        st.markdown(_no_match_card_html(header, note), unsafe_allow_html=True)
                        continue

                    pick_key = f"scan_pick_{i}"
                    pick_idx = st.session_state.get(pick_key, 0)
                    pick_idx = min(pick_idx, len(matches) - 1)
                    m, similarity = matches[pick_idx]

                    st.markdown(_book_card_html(m, similarity, confidence), unsafe_allow_html=True)

                    already_added = m["google_id"] in added_ids
                    btn_cols = st.columns([3, 1, 2])
                    with btn_cols[0]:
                        with st.container(key=f"scan_add_{i}_{m['google_id']}"):
                            if st.button(
                                "✓ Added" if already_added else "📚 Add to Library",
                                key=f"scan_add_btn_{i}_{m['google_id']}",
                                width="stretch", disabled=already_added,
                            ):
                                _, created = library.add_book(m, status="read")
                                added_ids.add(m["google_id"])
                                if created:
                                    st.toast(f"Added \"{m['title']}\" to your library!")
                                else:
                                    st.toast(f"'{m['title']}' already in library")
                    with btn_cols[1]:
                        with st.container(key=f"scan_wish_{i}_{m['google_id']}"):
                            if st.button(
                                "♥", key=f"scan_wish_btn_{i}_{m['google_id']}",
                                width="stretch", disabled=already_added, help="Add to Wishlist",
                            ):
                                _, created = library.add_book(m, status="want_to_read")
                                added_ids.add(m["google_id"])
                                if created:
                                    st.toast(f"Added \"{m['title']}\" to your wishlist!")
                                else:
                                    st.toast(f"'{m['title']}' already in library")
                    with btn_cols[2]:
                        with st.popover("Details", width="stretch"):
                            st.markdown(f"**AI read:** _{html_lib.escape(header)}_ · {confidence:.0%} confidence")
                            desc = (m.get("description") or "").strip()
                            if desc:
                                st.markdown(f'<div class="scan-detail-meta">{html_lib.escape(desc[:280])}{"…" if len(desc) > 280 else ""}</div>', unsafe_allow_html=True)
                            meta_bits = []
                            if m.get("publisher"):
                                meta_bits.append(f"Publisher: {m['publisher']}")
                            if m.get("published_date"):
                                meta_bits.append(f"Published: {m['published_date'][:4]}")
                            if m.get("isbn"):
                                meta_bits.append(f"ISBN: {m['isbn']}")
                            if meta_bits:
                                st.markdown(f'<div class="scan-detail-meta">{" · ".join(meta_bits)}</div>', unsafe_allow_html=True)

                            alternates = [(idx, mm, sim) for idx, (mm, sim) in enumerate(matches) if idx != pick_idx]
                            if alternates:
                                st.markdown("---")
                                st.caption("Not the right edition? Pick another match:")
                                for alt_idx, alt_m, alt_sim in alternates:
                                    acols = st.columns([1, 4, 2])
                                    with acols[0]:
                                        st.markdown(
                                            f'<img class="scan-detail-alt-cover" src="{html_lib.escape(cover_cache.get_cover_data_uri(alt_m))}"/>',
                                            unsafe_allow_html=True,
                                        )
                                    with acols[1]:
                                        st.caption(f"{alt_m['title']} — {alt_m.get('author', '')}")
                                        st.caption(f"{alt_sim:.0%} match")
                                    with acols[2]:
                                        if st.button("Use this", key=f"scan_use_{i}_{alt_m['google_id']}", width="stretch"):
                                            st.session_state[pick_key] = alt_idx
                                            st.rerun()

elif not uploaded:
    st.markdown(
        '<div class="scan-empty scan-fade">'
        '<div class="scan-empty-icon">📚</div>'
        '<div class="scan-empty-text">Your scanned books will appear here.<br>'
        'Take a picture of your books to begin building your digital library.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
