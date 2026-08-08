"""Reading Journey — LoreQ's "personal reading sanctuary" page (not a data
dashboard). UI + light orchestration only; all real logic lives in
logic/dashboard.py and logic/journal.py (goal tracking, streaks, journal
entries, Reading Capsule generation) or logic/library.py (book records) —
this file just renders them and wires user actions to those functions.

Same dark-purple glassmorphism visual language as pages/6_LQMusic.py /
pages/4_Companion.py / logic/onboarding.py. SVG illustrations reuse that
established technique (gradient + blurred blobs + particles + line-art
icon) rather than introducing a new art style.
"""

import html as html_lib
from datetime import date

import streamlit as st

from logic import chatbot, cover_cache, dashboard, journal, quiz, storage, theme

st.set_page_config(page_title="Reading Journal - LoreQ AI", page_icon="📔", layout="wide")

_palette = theme.get_palette()
BG = _palette["BG"]
CARD = _palette["CARD"]
BORDER = _palette["BORDER"]
ACCENT = _palette["ACCENT"]
ACCENT2 = _palette["ACCENT2"]
TEXT = _palette["TEXT"]
TEXT_SOFT = _palette["TEXT_SOFT"]
GLASS_BORDER = _palette["GLASS_BORDER"]
SHADOW_45 = theme.shadow_rgba(0.45, _palette)
SHADOW_50 = theme.shadow_rgba(0.5, _palette)
ACCENT_GLOW_14 = theme.accent_rgba(0.14, _palette)
ACCENT_GLOW_16 = theme.accent_rgba(0.16, _palette)
ACCENT_GLOW_22 = theme.accent_rgba(0.22, _palette)
ACCENT_GLOW_25 = theme.accent_rgba(0.25, _palette)
ACCENT_GLOW_35 = theme.accent_rgba(0.35, _palette)
HERO_STOP_1 = _palette["HERO_STOP_1"]
HERO_STOP_2 = _palette["HERO_STOP_2"]
CAPSULE_STOP = _palette["CAPSULE_STOP"]
ACCENT_DEEP = _palette["ACCENT_DEEP"]

# ---------------------------------------------------------------------------
# SVG motif library — same technique as pages/6_LQMusic.py's card_art():
# gradient fill + soft blurred blob glows + seeded particles + a simple
# stroked line-art icon. Kept local (pages/ files aren't importable as
# modules) rather than duplicated speculatively into a shared module.
# ---------------------------------------------------------------------------

_ICONS = {
    "moon": '<path d="M62 20 A34 34 0 1 0 62 82 A26 26 0 0 1 62 20 Z"/>',
    "book": '<path d="M50 25 L50 82 Q30 74 14 80 L14 30 Q30 22 50 25 Z"/><path d="M50 25 L50 82 Q70 74 86 80 L86 30 Q70 22 50 25 Z"/>',
    "sparkle": '<path d="M50 15 L58 42 L85 50 L58 58 L50 85 L42 58 L15 50 L42 42 Z"/>',
    "trophy": '<path d="M35 22 L65 22 L62 52 Q50 62 38 52 Z"/><path d="M35 25 Q16 25 16 40 Q16 50 35 48"/><path d="M65 25 Q84 25 84 40 Q84 50 65 48"/><line x1="50" y1="62" x2="50" y2="76"/><line x1="34" y1="84" x2="66" y2="84"/><line x1="38" y1="84" x2="38" y2="76"/><line x1="62" y1="84" x2="62" y2="76"/>',
    "feather": '<path d="M78 14 Q42 20 30 62 Q26 78 18 88 L34 80 Q28 71 39 55 Q60 28 78 14 Z"/><line x1="44" y1="57" x2="60" y2="41"/><line x1="36" y1="68" x2="51" y2="52"/>',
}


def _particles(seed: int, count: int = 6, w: int = 300, h: int = 200) -> str:
    import random
    rng = random.Random(seed)
    return "".join(
        f'<circle cx="{rng.randint(10, w - 10)}" cy="{rng.randint(10, h - 10)}" '
        f'r="{rng.uniform(1, 2.6):.1f}" fill="#ffffff" opacity="{rng.uniform(0.25, 0.65):.2f}"/>'
        for _ in range(count)
    )


def _art(icon_key: str, c1: str, c2: str, seed: int, width: int = 300, height: int = 180) -> str:
    icon = _ICONS.get(icon_key, _ICONS["sparkle"])
    gid = f"ryg{seed}"
    return f"""<svg width="100%" height="100%" viewBox="0 0 {width} {height}" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="{c1}"/><stop offset="100%" stop-color="{c2}"/>
        </linearGradient>
        <filter id="blur{gid}" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="16"/></filter>
      </defs>
      <rect width="{width}" height="{height}" fill="url(#{gid})"/>
      <circle cx="{width * 0.18:.0f}" cy="{height * 0.28:.0f}" r="60" fill="#ffffff" opacity="0.10" filter="url(#blur{gid})"/>
      <circle cx="{width * 0.88:.0f}" cy="{height * 0.8:.0f}" r="70" fill="#000000" opacity="0.20" filter="url(#blur{gid})"/>
      {_particles(seed, w=width, h=height)}
      <g transform="translate({width / 2 - 42:.0f},{height / 2 - 46:.0f}) scale(0.85)" fill="none" stroke="#ffffff"
         stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" opacity="0.92">
        {icon}
      </g>
    </svg>"""


_HERO_ART = f"""<svg width="100%" height="100%" viewBox="0 0 400 320" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <radialGradient id="ryHeroGlow" cx="50%" cy="50%" r="60%">
      <stop offset="0%" stop-color="{ACCENT}" stop-opacity="0.4"/><stop offset="100%" stop-color="{ACCENT}" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <circle cx="220" cy="140" r="150" fill="url(#ryHeroGlow)"/>
  <g opacity="0.9" transform="translate(230,60)" fill="none" stroke="#E9D8FD" stroke-width="3">
    <path d="M62 20 A34 34 0 1 0 62 82 A26 26 0 0 1 62 20 Z"/>
  </g>
  <g fill="#E9D8FD" opacity="0.75">
    <circle cx="60" cy="40" r="2.4"/><circle cx="330" cy="90" r="3"/><circle cx="90" cy="110" r="2"/>
    <circle cx="300" cy="230" r="2.6"/><circle cx="360" cy="160" r="2"/><circle cx="150" cy="60" r="2"/>
  </g>
</svg>"""


def _format_date_short(iso: str | None) -> str:
    if not iso:
        return "Not set"
    try:
        return date.fromisoformat(iso).strftime("%d %b")
    except ValueError:
        return iso


def _format_date_full(iso: str | None) -> str:
    if not iso:
        return ""
    try:
        return date.fromisoformat(iso).strftime("%d %b %Y")
    except ValueError:
        return iso


PAGE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&display=swap');

.stApp {{ background: {BG} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ padding-top: 1.5rem; padding-bottom: 80px; max-width: 1100px; }}
* {{ font-family: 'Inter', sans-serif; }}

@keyframes ry-fade-up {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: translateY(0); }} }}
.ry-fade {{ animation: ry-fade-up 480ms ease both; }}

/* ---- Hero ---- */
.ry-hero {{
    position: relative; border-radius: 24px; overflow: hidden; min-height: 220px;
    display: flex; align-items: center; padding: 36px 44px; margin-bottom: 22px;
    border: 1px solid {GLASS_BORDER}; box-shadow: 0 10px 35px {SHADOW_45};
    background: radial-gradient(ellipse at 75% 30%, {HERO_STOP_1} 0%, {HERO_STOP_2} 55%, {BG} 100%);
}}
.ry-hero-art {{ position: absolute; right: -6%; top: 0; width: 46%; height: 100%; opacity: 0.9; pointer-events: none; }}
.ry-hero-left {{ position: relative; z-index: 2; max-width: 600px; }}
.ry-hero-kicker {{ color: {TEXT}; font-size: 1.7rem; font-weight: 800; margin-bottom: 4px; }}
.ry-hero-sub {{ color: {TEXT_SOFT}; font-size: 0.92rem; margin-bottom: 18px; }}
.ry-hero-quote {{ font-family: 'Playfair Display', serif; color: {TEXT}; font-size: 1.35rem; line-height: 1.4;
    font-weight: 600; border-left: 3px solid {ACCENT}; padding-left: 16px; margin-bottom: 6px; }}
.ry-hero-quote-author {{ color: {ACCENT2}; font-size: 0.82rem; margin-bottom: 16px; padding-left: 19px; }}
.ry-hero-encouragement {{ color: {TEXT_SOFT}; font-size: 0.88rem; font-style: italic; }}

/* ---- Generic glass card ---- */
.ry-card {{ background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 20px; padding: 24px;
    box-shadow: 0 10px 35px {SHADOW_45}; margin-bottom: 18px; position: relative; overflow: hidden; }}
.ry-card:hover {{ box-shadow: 0 0 22px {ACCENT_GLOW_22}, 0 10px 35px {SHADOW_45}; }}

/* ---- Current Reading Goal ---- */
.ry-goal-kicker {{ color: {ACCENT2}; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; font-size: 0.78rem; margin-bottom: 16px; }}
.ry-goal-body {{ display: flex; gap: 22px; position: relative; z-index: 2; }}
.ry-goal-cover {{ width: 130px; height: 195px; border-radius: 12px; object-fit: cover; background: {BORDER};
    flex: 0 0 130px; box-shadow: 0 10px 24px {SHADOW_50}; }}
.ry-goal-info {{ flex: 1; min-width: 0; padding-top: 4px; }}
.ry-goal-title {{ font-family: 'Playfair Display', serif; color: {TEXT}; font-size: 1.5rem; font-weight: 700; line-height: 1.2; }}
.ry-goal-author {{ color: {ACCENT2}; font-size: 0.88rem; margin: 4px 0 18px 0; }}
.ry-goal-progress-row {{ display: flex; justify-content: space-between; color: {TEXT_SOFT}; font-size: 0.85rem; margin-bottom: 6px; }}
.ry-goal-percent {{ color: {ACCENT2}; font-weight: 700; }}
.ry-progress-track {{ background: {BORDER}; border-radius: 999px; height: 10px; overflow: hidden; }}
.ry-progress-fill {{ background: linear-gradient(90deg, {ACCENT}, {ACCENT2}); height: 100%; border-radius: 999px; transition: width 400ms ease; }}
.ry-goal-pages {{ color: {TEXT_SOFT}; font-size: 0.8rem; margin: 8px 0 18px 0; }}
.ry-goal-meta {{ display: flex; gap: 28px; }}
.ry-goal-meta-item {{ color: {TEXT_SOFT}; font-size: 0.82rem; line-height: 1.7; }}
.ry-goal-meta-item b {{ color: {TEXT}; }}
.ry-goal-art {{ position: absolute; right: -10px; top: -10px; width: 190px; height: 100%; opacity: 0.5;
    -webkit-mask-image: linear-gradient(to left, black 20%, transparent 90%); mask-image: linear-gradient(to left, black 20%, transparent 90%); }}
.ry-goal-empty {{ text-align: center; padding: 46px 20px; }}
.ry-empty-text {{ color: {TEXT_SOFT}; font-size: 0.95rem; margin: 8px 0 4px 0; }}

/* ---- Celebration + Capsule ---- */
.ry-celebrate-badge {{ display: inline-block; background: {ACCENT_GLOW_16}; color: {ACCENT2}; font-weight: 700;
    font-size: 0.75rem; letter-spacing: 0.05em; padding: 5px 14px; border-radius: 999px; margin-bottom: 14px; }}
.ry-celebrate-title {{ color: {TEXT_SOFT}; font-size: 0.95rem; }}
.ry-celebrate-book {{ font-family: 'Playfair Display', serif; color: {TEXT}; font-size: 1.7rem; font-weight: 700; margin: 4px 0 18px 0; }}
.ry-celebrate-stats {{ display: flex; gap: 40px; }}
.ry-celebrate-num {{ display: block; color: {ACCENT2}; font-size: 1.6rem; font-weight: 800; }}
.ry-celebrate-label {{ color: {TEXT_SOFT}; font-size: 0.78rem; }}
.ry-celebrate-ask {{ color: {TEXT}; font-size: 1rem; font-weight: 600; text-align: center; margin: 4px 0 14px 0; }}

.ry-capsule {{ background: linear-gradient(160deg, {CAPSULE_STOP} 0%, {CARD} 60%); border: 1px solid {ACCENT_GLOW_25}; }}
.ry-capsule-kicker {{ color: {ACCENT2}; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; font-size: 0.75rem; margin-bottom: 10px; }}
.ry-capsule-title {{ font-family: 'Playfair Display', serif; color: {TEXT}; font-size: 1.3rem; margin-bottom: 18px; }}
.ry-capsule-title em {{ color: {ACCENT2}; font-style: normal; }}
.ry-capsule-row {{ display: flex; justify-content: space-between; padding: 9px 0; border-bottom: 1px solid {GLASS_BORDER}; font-size: 0.88rem; }}
.ry-capsule-row:last-of-type {{ border-bottom: none; }}
.ry-capsule-row-label {{ color: {TEXT_SOFT}; }}
.ry-capsule-row-value {{ color: {TEXT}; font-weight: 600; }}
.ry-capsule-summary {{ color: {TEXT_SOFT}; font-size: 0.86rem; line-height: 1.6; font-style: italic; margin-top: 16px; }}

/* ---- Small 2x2 grid cards ---- */
.ry-small-card {{ min-height: 168px; }}
.ry-small-kicker {{ color: {ACCENT2}; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; font-size: 0.72rem; }}
.ry-small-big {{ color: {TEXT}; font-size: 1.6rem; font-weight: 800; margin: 10px 0 4px 0; }}
.ry-small-sub {{ color: {TEXT_SOFT}; font-size: 0.82rem; line-height: 1.5; }}
.ry-streak-ring {{ width: 44px; height: 44px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    font-size: 1.3rem; background: conic-gradient({ACCENT} 0deg, {ACCENT2} 200deg, {BORDER} 200deg);
    margin-bottom: 10px; box-shadow: 0 0 16px {ACCENT_GLOW_35}; }}
.ry-streak-ring::before {{ content: ""; position: absolute; }}
.ry-memory-quote {{ font-family: 'Playfair Display', serif; color: {TEXT}; font-size: 1rem; line-height: 1.5; margin: 10px 0 10px 0; font-style: italic; }}
.ry-milestone-text {{ color: {TEXT}; font-size: 0.95rem; margin: 10px 0 4px 0; }}

/* ---- Reading DNA card ---- */
.ry-dna-kicker {{ color: {ACCENT2}; font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; font-size: 0.78rem; margin-bottom: 10px; }}
.ry-dna-headline {{ font-family: 'Playfair Display', serif; color: {TEXT}; font-size: 1.35rem; font-weight: 700; margin-bottom: 18px; }}
.ry-dna-block {{ margin-bottom: 14px; }}
.ry-dna-label {{ color: {TEXT_SOFT}; font-weight: 700; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 6px; }}
.ry-dna-chip {{ display: inline-block; background: {ACCENT_GLOW_14}; border: 1px solid {ACCENT_GLOW_35};
    color: {ACCENT2}; border-radius: 999px; padding: 4px 12px; font-size: 0.78rem; font-weight: 600; margin: 2px 6px 2px 0; }}
.ry-dna-text {{ color: {TEXT}; font-size: 0.95rem; font-weight: 600; }}

/* ---- Buttons ---- */
div[data-testid="stButton"] > button {{
    border-radius: 12px !important; font-weight: 600 !important; font-size: 0.85rem !important;
    transition: transform 200ms ease-out, box-shadow 200ms ease-out, border-color 200ms ease-out !important;
    background: {CARD} !important; color: {TEXT} !important; border: 1px solid {BORDER} !important;
}}
div[data-testid="stButton"] > button:hover {{ border-color: {ACCENT} !important; transform: translateY(-2px); box-shadow: 0 6px 18px {ACCENT_GLOW_25} !important; }}

.st-key-ry_update_progress div[data-testid="stButton"] > button,
.st-key-ry_choose_first div[data-testid="stButton"] > button,
.st-key-ry_choose_new div[data-testid="stButton"] > button,
.st-key-ry_progress_save div[data-testid="stButton"] > button,
.st-key-ry_retake_quiz div[data-testid="stButton"] > button {{
    background: linear-gradient(135deg, {ACCENT} 0%, {ACCENT_DEEP} 100%) !important; border: none !important; color: #fff !important;
    box-shadow: 0 10px 24px {ACCENT_GLOW_35} !important;
}}

div[data-testid="stDialog"] {{ animation: ry-pop-in 180ms ease; }}
@keyframes ry-pop-in {{ from {{ opacity: 0; transform: scale(0.94); }} to {{ opacity: 1; transform: scale(1); }} }}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)


def _render_hero(profile: dict) -> None:
    quote, author = journal.get_daily_quote()
    encouragement = dashboard.get_encouragement_message(profile)
    st.markdown(
        f'<div class="ry-hero ry-fade">'
        f'<div class="ry-hero-art">{_HERO_ART}</div>'
        f'<div class="ry-hero-left">'
        f'<div class="ry-hero-kicker">✨ Your Reading Journal</div>'
        f'<div class="ry-hero-sub">Small pages every day, create big stories.</div>'
        f'<div class="ry-hero-quote">"{html_lib.escape(quote)}"</div>'
        f'<div class="ry-hero-quote-author">— {html_lib.escape(author)}</div>'
        f'<div class="ry-hero-encouragement">{html_lib.escape(encouragement)}</div>'
        f'</div></div>', unsafe_allow_html=True,
    )


def _choose_book_dialog(books: list, key_prefix: str) -> None:
    @st.dialog("Choose a Book")
    def _dialog():
        target = st.date_input("Target finish date (optional)", value=None, key=f"{key_prefix}_target")
        eligible = [b for b in books if b.get("status") != "read"]
        if not eligible:
            st.info("Your library doesn't have an unfinished book yet.")
            if st.button("Go to Home", key=f"{key_prefix}_golib", width="stretch"):
                st.switch_page("pages/1_Home.py")
            return
        for b in eligible:
            cols = st.columns([1, 3, 1.3])
            cover = cover_cache.get_cover_data_uri(b)
            cols[0].markdown(f'<img src="{html_lib.escape(cover)}" style="width:100%;border-radius:6px;"/>', unsafe_allow_html=True)
            cols[1].markdown(
                f"<b>{html_lib.escape(b['title'])}</b><br><span style='color:{TEXT_SOFT};font-size:0.8rem;'>{html_lib.escape(b['author'])}</span>",
                unsafe_allow_html=True,
            )
            if cols[2].button("Select", key=f"{key_prefix}_pick_{b['id']}", width="stretch"):
                dashboard.set_reading_goal(b["id"], target.isoformat() if target else None)
                st.session_state.pop("ry_just_completed", None)
                st.rerun()
    _dialog()


def _update_progress_dialog(goal: dict) -> None:
    book = goal["book"]
    @st.dialog("Update Progress")
    def _dialog():
        st.markdown(f"<b>{html_lib.escape(book['title'])}</b>", unsafe_allow_html=True)
        total_pages = goal["total_pages"]
        if not total_pages:
            st.caption("This book's page count wasn't captured when it was added — enter it to track progress as a percentage.")
            total_pages = int(st.number_input("Total Pages", min_value=1, max_value=100000, value=300))
        max_val = total_pages if total_pages else 100000
        new_page = st.number_input("Current Page", min_value=0, max_value=max_val, value=min(goal["progress_pages"], max_val))
        if st.button("Save", key="ry_progress_save", width="stretch"):
            corrected_total = total_pages if not goal["total_pages"] else None
            result = dashboard.update_goal_progress(book["id"], int(new_page), total_pages=corrected_total)
            if result.get("completed"):
                st.session_state["ry_just_completed"] = result
            st.rerun()
    _dialog()


def _render_goal_card(goal: dict) -> None:
    book = goal["book"]
    cover = cover_cache.get_cover_data_uri(book)
    art = _art("book", "#1E1B4B", "#4C1D95", seed=hash(book["id"]) % 9999, width=200, height=280)
    st.markdown(
        f'<div class="ry-card ry-fade">'
        f'<div class="ry-goal-kicker">🎯 CURRENT READING GOAL</div>'
        f'<div class="ry-goal-body">'
        f'<img class="ry-goal-cover" src="{html_lib.escape(cover)}"/>'
        f'<div class="ry-goal-info">'
        f'<div class="ry-goal-title">{html_lib.escape(book["title"])}</div>'
        f'<div class="ry-goal-author">{html_lib.escape(book["author"])}</div>'
        f'<div class="ry-goal-progress-row"><span>Progress</span><span class="ry-goal-percent">{goal["percent_complete"]}%</span></div>'
        f'<div class="ry-progress-track"><div class="ry-progress-fill" style="width:{goal["percent_complete"]}%"></div></div>'
        f'<div class="ry-goal-pages">{goal["progress_pages"]} / {goal["total_pages"] or "?"} pages</div>'
        f'<div class="ry-goal-meta">'
        f'<div class="ry-goal-meta-item">📅 <b>Target Date</b><br>{html_lib.escape(_format_date_short(goal["target_date"]))}</div>'
        f'<div class="ry-goal-meta-item">🎯 <b>Today\'s Goal</b><br>Read {goal["daily_goal_pages"]} pages</div>'
        f'</div></div></div>'
        f'<div class="ry-goal-art">{art}</div>'
        f'</div>', unsafe_allow_html=True,
    )
    cols = st.columns(2)
    if cols[0].button("Update Progress", key="ry_update_progress", width="stretch"):
        _update_progress_dialog(goal)
    if cols[1].button("Open Reading Companion", key="ry_open_companion", width="stretch"):
        st.session_state["companion_context"] = {"current_book": chatbot.build_companion_context(book)}
        st.switch_page("pages/4_Companion.py")


def _render_empty_goal(books: list) -> None:
    st.markdown(
        '<div class="ry-card ry-goal-empty ry-fade">'
        '<div class="ry-goal-kicker">🎯 CURRENT READING GOAL</div>'
        '<div class="ry-empty-text">You haven\'t set a reading goal yet — choose a book to start your journey.</div>'
        '</div>', unsafe_allow_html=True,
    )
    if st.button("Choose a Book", key="ry_choose_first", width="stretch"):
        _choose_book_dialog(books, key_prefix="ry_first")


def _render_capsule(capsule: dict) -> None:
    rows = []
    if capsule.get("started"):
        rows.append(("Started", _format_date_full(capsule["started"])))
    if capsule.get("finished"):
        rows.append(("Finished", _format_date_full(capsule["finished"])))
    if capsule.get("pages"):
        rows.append(("Pages Read", str(capsule["pages"])))
    if capsule.get("streak_days"):
        rows.append(("Reading Streak", f'{capsule["streak_days"]} Days'))
    rows.append(("Reflections Written", str(capsule.get("reflections_count", 0))))
    if capsule.get("favorite_theme"):
        rows.append(("Favorite Theme", capsule["favorite_theme"]))
    if capsule.get("most_mentioned_character"):
        rows.append(("Most Mentioned Character", capsule["most_mentioned_character"]))

    rows_html = "".join(
        f'<div class="ry-capsule-row"><span class="ry-capsule-row-label">{html_lib.escape(label)}</span>'
        f'<span class="ry-capsule-row-value">{html_lib.escape(str(value))}</span></div>'
        for label, value in rows
    )
    summary_html = (
        f'<div class="ry-capsule-summary">{html_lib.escape(capsule["summary"])}</div>'
        if capsule.get("summary") else ""
    )
    st.markdown(
        f'<div class="ry-card ry-capsule ry-fade">'
        f'<div class="ry-capsule-kicker">📖 YOUR READING CAPSULE</div>'
        f'<div class="ry-capsule-title">Your Journey Through <em>{html_lib.escape(capsule.get("book_title", ""))}</em></div>'
        f'{rows_html}{summary_html}'
        f'</div>', unsafe_allow_html=True,
    )


def _render_completion(result: dict, books: list) -> None:
    book = result["book"]
    st.markdown(
        f'<div class="ry-card ry-fade">'
        f'<div class="ry-celebrate-badge">✨ BOOK COMPLETED</div>'
        f'<div class="ry-celebrate-title">You finished</div>'
        f'<div class="ry-celebrate-book">{html_lib.escape(book["title"])}</div>'
        f'<div class="ry-celebrate-stats">'
        f'<div><span class="ry-celebrate-num">{result["days_reading"]}</span><span class="ry-celebrate-label">Days Reading</span></div>'
        f'<div><span class="ry-celebrate-num">{result["reflections_count"]}</span><span class="ry-celebrate-label">Reflections Written</span></div>'
        f'</div></div>', unsafe_allow_html=True,
    )
    _render_capsule(result["capsule"])
    st.markdown('<div class="ry-celebrate-ask">Ready for your next story?</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    if cols[0].button("Choose New Book", key="ry_choose_new", width="stretch"):
        _choose_book_dialog(books, key_prefix="ry_new")
    if cols[1].button("Maybe Later", key="ry_maybe_later", width="stretch"):
        st.session_state.pop("ry_just_completed", None)
        st.rerun()


def _render_streak_card(profile: dict) -> None:
    streak = profile.get("reading_streak_days", 0)
    st.markdown(
        f'<div class="ry-card ry-small-card ry-fade">'
        f'<div class="ry-streak-ring">🔥</div>'
        f'<div class="ry-small-kicker">READING STREAK</div>'
        f'<div class="ry-small-big">{streak} Day{"s" if streak != 1 else ""}</div>'
        f'<div class="ry-small-sub">{"You\'re doing great." if streak else "Start today to begin your streak."}</div>'
        f'</div>', unsafe_allow_html=True,
    )


def _render_reflection_card(current_book_id: str | None) -> None:
    has_today = journal.has_reflection_today(current_book_id)
    label = "Continue Writing →" if has_today else "Write Today's Reflection →"
    st.markdown(
        f'<div class="ry-card ry-small-card ry-fade">'
        f'<div class="ry-small-kicker">🪶 READING REFLECTION</div>'
        f'<div class="ry-small-sub" style="margin:10px 0 16px 0;">What did today\'s reading leave you thinking about?</div>'
        f'</div>', unsafe_allow_html=True,
    )
    if st.button(label, key="ry_goto_journal", width="stretch"):
        st.switch_page("pages/7_Reading_Journal.py")


def _render_memory_card(current_book_id: str | None) -> None:
    memory = journal.get_reading_memory(current_book_id)
    if not memory:
        st.markdown(
            '<div class="ry-card ry-small-card ry-fade">'
            '<div class="ry-small-kicker">📚 READING MEMORY</div>'
            '<div class="ry-small-sub" style="margin-top:10px;">Your reflections will appear here once you start writing.</div>'
            '</div>', unsafe_allow_html=True,
        )
        return
    count_label = f'You\'ve written {memory["count"]} reflection{"s" if memory["count"] != 1 else ""}.'
    st.markdown(
        f'<div class="ry-card ry-small-card ry-fade">'
        f'<div class="ry-small-kicker">📚 READING MEMORY</div>'
        f'<div class="ry-memory-quote">"{html_lib.escape(memory["preview"])}"</div>'
        f'<div class="ry-small-sub">{count_label}</div>'
        f'</div>', unsafe_allow_html=True,
    )


def _render_milestone_card(goal: dict | None) -> None:
    if not goal or not goal["total_pages"]:
        st.markdown(
            '<div class="ry-card ry-small-card ry-fade">'
            '<div class="ry-small-kicker">🏆 NEXT MILESTONE</div>'
            '<div class="ry-small-sub" style="margin-top:10px;">Set a reading goal to see your next milestone.</div>'
            '</div>', unsafe_allow_html=True,
        )
        return
    st.markdown(
        f'<div class="ry-card ry-small-card ry-fade">'
        f'<div class="ry-small-kicker">🏆 NEXT MILESTONE</div>'
        f'<div class="ry-milestone-text">Finish <b>{html_lib.escape(goal["book"]["title"])}</b></div>'
        f'<div class="ry-small-sub">{goal["pages_remaining"]} Pages Remaining</div>'
        f'<div class="ry-progress-track" style="margin-top:10px;"><div class="ry-progress-fill" style="width:{goal["percent_complete"]}%"></div></div>'
        f'</div>', unsafe_allow_html=True,
    )


def _render_dna_card(profile: dict) -> None:
    """Reading DNA, revisitable here since onboarding's reveal screen is a
    one-time thing -- uses the exact same quiz.dna_display_items() source so
    the fields/order never drift from what the reveal screen showed. Also
    the one user-facing entry point for retaking the quiz (previously only
    reachable via the undiscoverable ?reset_quiz=1 URL param)."""
    dna = profile.get("reading_dna", {})
    items = quiz.dna_display_items(dna)
    if not items:
        return

    reader_type = dna.get("reader_type") or "The Curious Reader"
    blocks_html = []
    for item in items:
        if item["label"] == "Reader Type":
            continue  # already the headline below
        if item["kind"] == "chips":
            value_html = "".join(f'<span class="ry-dna-chip">{html_lib.escape(str(v))}</span>' for v in item["value"])
        else:
            value_html = f'<div class="ry-dna-text">{html_lib.escape(str(item["value"]))}</div>'
        blocks_html.append(
            f'<div class="ry-dna-block">'
            f'<div class="ry-dna-label">{html_lib.escape(item["label"])}</div>'
            f'{value_html}'
            f'</div>'
        )

    st.markdown(
        f'<div class="ry-card ry-fade">'
        f'<div class="ry-dna-kicker">🧬 YOUR READING DNA</div>'
        f'<div class="ry-dna-headline">{html_lib.escape(reader_type)}</div>'
        f'{"".join(blocks_html)}'
        f'</div>',
        unsafe_allow_html=True,
    )

    with st.container(key="ry_retake_quiz"):
        if st.button("Retake Quiz", key="ry_retake_quiz_btn", width="stretch"):
            dashboard.reset_quiz()
            st.rerun()


# ---------------------------------------------------------------------------
# Page assembly
# ---------------------------------------------------------------------------

profile = storage.load_profile()
books = storage.load_books()
goal = dashboard.get_current_goal(profile, books)

_render_hero(profile)

completed = st.session_state.get("ry_just_completed")
if completed:
    _render_completion(completed, books)
elif goal:
    _render_goal_card(goal)
else:
    _render_empty_goal(books)

current_book_id = goal["book"]["id"] if goal else None
row1 = st.columns(2, gap="medium")
with row1[0]:
    _render_streak_card(profile)
with row1[1]:
    _render_reflection_card(current_book_id)
row2 = st.columns(2, gap="medium")
with row2[0]:
    _render_memory_card(current_book_id)
with row2[1]:
    _render_milestone_card(goal)

st.divider()
_render_dna_card(profile)
