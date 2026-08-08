"""First-launch onboarding flow: 6 full-screen steps (welcome -> 3 card
questions -> live book search -> loading -> Reading DNA reveal), no
sidebar/nav chrome (that's suppressed by app.py's `position="hidden"`
navigation call around this).

logic/quiz.py owns the question data and the Reading DNA model; this module
owns the screens, the step state machine, and saving the result.

The reveal step deliberately stays inside this same onboarding shell rather
than handing off to the main app immediately after "loading" -- app.py's
navigation only registers Recommendations (or any other real page) once
`quiz_complete` is True AND `reveal_pending` is False, so the reveal screen's
own "See My Recommendations" CTA is what actually completes onboarding and
redirects, not the loading step. See profile["reveal_pending"] in
logic/storage.py and the redirect check at the top of pages/1_Home.py.
"""

import html
import re
import time

import streamlit as st

from logic import book_search, enrichment, library, quiz, storage

_STEP_ORDER = ["welcome", "q1", "q2", "q3", "q4", "loading", "reveal"]

_LIGHT_COLORS = {
    "BG": "#FBF6EC",
    "BG_SOFT": "#F3ECDF",
    "TEXT": "#2D1B4E",
    "TEXT_SOFT": "#6B5B87",
    "ACCENT": "#6B21A8",
    "ACCENT_SOFT": "rgba(107, 33, 168, 0.14)",
    "CARD_BG": "#FFFFFF",
    "CARD_BORDER": "#E7DFCF",
}
_DARK_COLORS = {
    "BG": "#1B0F30",
    "BG_SOFT": "#241640",
    "TEXT": "#FFFFFF",
    "TEXT_SOFT": "#C9B8FF",
    "ACCENT": "#8B5CF6",
    "ACCENT_SOFT": "rgba(139, 92, 246, 0.22)",
    "CARD_BG": "#241640",
    "CARD_BORDER": "#3A2860",
}

# NOTE: deliberately NOT using CSS custom properties (var(--x)) -- confirmed
# via live DOM inspection (Playwright) that `getComputedStyle(document.documentElement)
# .getPropertyValue('--onb-card-border')` came back as an EMPTY STRING even
# though the :root {...} block was verifiably present in the DOM as a <style>
# tag, so every rule depending on var(--onb-*) was silently resolving to
# nothing. Literal color values below avoid that failure mode entirely.
_SHARED_CSS_TEMPLATE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

.stApp { background: __BG__ !important; }
[data-testid="stHeader"] { background: transparent !important; }
.block-container { max-width: 760px; padding-top: 2rem; }

* { font-family: 'Inter', sans-serif; }

.onb-fade { animation: onb-fade-in 420ms ease; }
@keyframes onb-fade-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }

.onb-kicker { color: __ACCENT__; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; font-size: 0.8rem; text-align: center; }
.onb-title { color: __TEXT__; font-size: 2.1rem; font-weight: 800; text-align: center; line-height: 1.25; margin: 6px 0 14px 0; }
.onb-title em { color: __ACCENT__; font-style: normal; }
.onb-subtitle { color: __TEXT_SOFT__; font-size: 1rem; text-align: center; margin-bottom: 28px; }

.onb-progress-label { color: __ACCENT__; font-weight: 700; font-size: 0.85rem; text-align: center; margin-bottom: 6px; }
.onb-progress-track { background: __BG_SOFT__; border-radius: 999px; height: 8px; overflow: hidden; margin-bottom: 22px; }
.onb-progress-fill { background: __ACCENT__; height: 100%; border-radius: 999px; transition: width 300ms ease; }

.onb-question-title { color: __TEXT__; font-size: 1.5rem; font-weight: 800; margin-bottom: 4px; }
.onb-question-sub { color: __TEXT_SOFT__; font-size: 0.9rem; margin-bottom: 18px; }

/* Card-style option buttons -- unselected/default state. Selected state is
   applied per-option via a dynamically injected style block keyed on each
   button's `st-key-<key>` class (see _inject_selected_style below); this
   base rule must NOT be more specific than that override. */
div[data-testid="stButton"] > button {
    border-radius: 14px !important;
    padding: 0.7rem 0.9rem !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    transition: transform 150ms ease, box-shadow 150ms ease, background 150ms ease, border-color 150ms ease !important;
    white-space: normal !important;
    background: __CARD_BG__ !important;
    color: __TEXT__ !important;
    border: 1.5px solid __CARD_BORDER__ !important;
}
div[data-testid="stButton"] > button:hover {
    border-color: __ACCENT__ !important;
    transform: translateY(-2px);
}

.onb-nav-row { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.onb-count { color: __TEXT_SOFT__; font-size: 0.85rem; margin: 10px 0; text-align: center; }

.onb-cta-wrap { margin-top: 22px; }
.onb-cta-wrap .st-key-onb_begin button,
.onb-cta-wrap [class*="st-key-onb_next"] button,
.onb-cta-wrap [class*="st-key-onb_next"],
.onb-cta-wrap .st-key-onb_begin {
    background: linear-gradient(135deg, __ACCENT__ 0%, #4C1D95 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    padding: 0.85rem !important;
    font-size: 1rem !important;
    box-shadow: 0 10px 24px __ACCENT_SOFT__ !important;
}
.onb-cta-wrap button:disabled {
    background: __BG_SOFT__ !important;
    color: __TEXT_SOFT__ !important;
    box-shadow: none !important;
    border: 1.5px solid __CARD_BORDER__ !important;
}

.onb-illustration { display: flex; justify-content: center; margin: 18px 0 26px 0; }

.onb-chip { background: __ACCENT_SOFT__; border: 1px solid __ACCENT__; color: __ACCENT__;
    border-radius: 999px; padding: 4px 10px; font-size: 0.78rem; font-weight: 600;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-align: center; }

.onb-result-card { background: __CARD_BG__; border: 1px solid __CARD_BORDER__; border-radius: 12px;
    padding: 8px; text-align: center; }
.onb-result-title { color: __TEXT__; font-weight: 700; font-size: 0.82rem; margin-top: 6px;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.onb-result-author { color: __TEXT_SOFT__; font-size: 0.74rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.onb-loading-wrap { text-align: center; padding: 60px 0 20px 0; }
.onb-loading-icon { font-size: 3.2rem; filter: drop-shadow(0 0 24px __ACCENT__); animation: onb-pulse 1.6s ease-in-out infinite; }
@keyframes onb-pulse { 0%, 100% { transform: scale(1); opacity: 0.85; } 50% { transform: scale(1.08); opacity: 1; } }
.onb-loading-title { color: __TEXT__; font-size: 1.6rem; font-weight: 800; margin: 18px 0 26px 0; }
.onb-loading-msg { color: __TEXT_SOFT__; font-size: 0.95rem; margin-bottom: 10px; opacity: 0;
    animation: onb-msg-in 400ms ease forwards; }
@keyframes onb-msg-in { from { opacity: 0; transform: translateX(-8px); } to { opacity: 1; transform: translateX(0); } }
.onb-loading-foot { color: __TEXT_SOFT__; font-size: 0.8rem; margin-top: 20px; opacity: 0.7; }

.onb-reveal-block { margin-bottom: 20px; }
.onb-reveal-label { color: __TEXT_SOFT__; font-weight: 700; font-size: 0.78rem; text-transform: uppercase;
    letter-spacing: 0.04em; margin-bottom: 8px; }
.onb-reveal-chips { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 4px; }
.onb-reveal-text { color: __TEXT__; font-size: 1rem; font-weight: 600; margin-bottom: 4px; }

[data-testid="stSidebarNav"], [data-testid="stSidebar"] { display: none !important; }
</style>
"""


def _render_theme_css(colors: dict) -> str:
    css = _SHARED_CSS_TEMPLATE
    for token, value in colors.items():
        css = css.replace(f"__{token}__", value)
    return css

_BOOK_SVG = """
<svg width="220" height="160" viewBox="0 0 220 160" fill="none" xmlns="http://www.w3.org/2000/svg">
  <ellipse cx="110" cy="145" rx="90" ry="10" fill="#6B21A8" opacity="0.08"/>
  <path d="M20 40 C 60 25, 95 30, 110 45 L 110 130 C 95 118, 60 113, 20 128 Z" fill="#6B21A8" opacity="0.9"/>
  <path d="M200 40 C 160 25, 125 30, 110 45 L 110 130 C 125 118, 160 113, 200 128 Z" fill="#8B5CF6" opacity="0.9"/>
  <path d="M110 45 L110 130" stroke="#4C1D95" stroke-width="2"/>
  <circle cx="45" cy="20" r="3" fill="#C9B8FF"/>
  <circle cx="175" cy="15" r="4" fill="#C9B8FF"/>
  <circle cx="190" cy="50" r="2.5" fill="#C9B8FF"/>
  <circle cx="30" cy="55" r="2" fill="#C9B8FF"/>
</svg>
"""


def _inject_css(step: str) -> None:
    colors = _DARK_COLORS if step in ("loading", "reveal") else _LIGHT_COLORS
    st.markdown(_render_theme_css(colors), unsafe_allow_html=True)


def _init_state(profile: dict) -> None:
    # Resume on "reveal" (not "welcome") if the quiz is done but the reveal
    # screen hasn't been dismissed yet -- reveal_pending is persisted to
    # disk specifically so a refresh/crash on this screen doesn't lose the
    # user's just-completed answers or restart the whole flow.
    default_step = "reveal" if profile.get("quiz_complete") and profile.get("reveal_pending") else "welcome"
    st.session_state.setdefault("onb_step", default_step)
    st.session_state.setdefault("onb_genres", [])
    st.session_state.setdefault("onb_elements", [])
    st.session_state.setdefault("onb_mood", None)
    st.session_state.setdefault("onb_books", [])


def _goto(step: str) -> None:
    st.session_state["onb_step"] = step
    st.rerun()


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _option_key(selected_key: str, label: str) -> str:
    return f"{selected_key}-{_slug(label)}"


def _inject_selected_style(widget_keys: list) -> None:
    """Highlights every option whose widget key is in `widget_keys` --
    driven fresh from session_state on every render, so the highlight always
    reflects current selection state and survives reruns. Targets the
    officially documented `st-key-<key>` CSS class Streamlit assigns to any
    widget given an explicit `key` (stable across Streamlit versions, unlike
    internal data-testid attributes).

    Selector specificity matters here: the base card rule in
    _SHARED_CSS_TEMPLATE is `div[data-testid="stButton"] > button`
    (specificity 0,1,2 -- two elements + one attribute selector). A naive
    `.st-key-X button` override is only 0,1,1 (one class + one element) --
    LOWER specificity, so even with !important the base rule kept winning
    regardless of source order (confirmed via live DOM/CSSOM inspection:
    both rules matched, override was last in the stylesheet, and the base
    rule still won on computed style). Repeating the `div[data-testid=
    "stButton"]` attribute selector inside the override brings it to 0,2,1,
    which reliably beats the base rule."""
    if not widget_keys:
        return
    # Q1/Q2/Q3 (the only callers) always run on the light theme -- literal
    # colors here for the same reason _SHARED_CSS_TEMPLATE uses them instead
    # of var(--onb-*): CSS custom properties were confirmed (via live DOM
    # inspection) to not resolve inside Streamlit's markdown-injected <style>
    # tags on this setup.
    accent = _LIGHT_COLORS["ACCENT"]
    accent_soft = _LIGHT_COLORS["ACCENT_SOFT"]
    selectors = ", ".join(
        f'.st-key-{k} div[data-testid="stButton"] > button, .st-key-{k}' for k in widget_keys
    )
    st.markdown(
        f"""<style>
        {selectors} {{
            background: {accent_soft} !important;
            color: {accent} !important;
            border: 1.5px solid {accent} !important;
            box-shadow: 0 4px 14px {accent_soft} !important;
        }}
        </style>""",
        unsafe_allow_html=True,
    )


def _card_grid(options: list, selected_key: str, max_choices: int, columns: int = 3) -> None:
    selected = st.session_state[selected_key]

    cols = st.columns(columns)
    for i, opt in enumerate(options):
        label = opt["label"]
        is_selected = label in selected
        with cols[i % columns]:
            if st.button(f"{opt['icon']}  {label}", key=_option_key(selected_key, label), width="stretch"):
                if is_selected:
                    selected.remove(label)
                elif len(selected) >= max_choices:
                    st.toast(f"You can select up to {max_choices}.")
                else:
                    selected.append(label)
                st.rerun()

    # Injected AFTER the buttons render (not before) -- Streamlit's own
    # Emotion CSS-in-JS styles for these buttons land in the DOM as they're
    # drawn; a style tag injected earlier loses cascade ties to styles that
    # appear later in document order, even with matching !important/specificity.
    _inject_selected_style([_option_key(selected_key, label) for label in selected])


def _single_choice_grid(options: list, selected_key: str, columns: int = 3) -> None:
    selected = st.session_state.get(selected_key)

    cols = st.columns(columns)
    for i, opt in enumerate(options):
        label = opt["label"]
        with cols[i % columns]:
            if st.button(f"{opt['icon']}  {label}", key=_option_key(selected_key, label), width="stretch"):
                st.session_state[selected_key] = label
                st.rerun()

    if selected:
        _inject_selected_style([_option_key(selected_key, selected)])


def _question_header(step_number: int, title: str, subtitle: str, skip_to: str = None) -> None:
    left, mid, right = st.columns([1, 5, 1])
    with left:
        prev_step = _STEP_ORDER[_STEP_ORDER.index(f"q{step_number}") - 1]
        if st.button("←", key=f"onb_back_{step_number}"):
            _goto(prev_step)
    with right:
        if skip_to and st.button("Skip", key=f"onb_skip_{step_number}"):
            _goto(skip_to)
    with mid:
        st.markdown(f'<div class="onb-progress-label">Question {step_number} of 4</div>', unsafe_allow_html=True)
    pct = round(step_number / 4 * 100)
    st.markdown(f'<div class="onb-progress-track"><div class="onb-progress-fill" style="width:{pct}%"></div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="onb-fade"><div class="onb-question-title">{html.escape(title)}</div>'
                f'<div class="onb-question-sub">{html.escape(subtitle)}</div></div>', unsafe_allow_html=True)


def _cta(label: str, key: str, disabled: bool, on_click_step: str) -> None:
    st.markdown('<div class="onb-cta-wrap">', unsafe_allow_html=True)
    if st.button(label, key=key, disabled=disabled, type="primary", width="stretch"):
        _goto(on_click_step)
    st.markdown('</div>', unsafe_allow_html=True)


def _render_welcome() -> None:
    st.markdown(
        '<div class="onb-fade">'
        '<div class="onb-kicker">LoreQ AI</div>'
        '<div class="onb-title">Welcome to LoreQ AI ✨</div>'
        '<div class="onb-title">Let\'s find books you\'ll <em>actually</em> love.</div>'
        '<div class="onb-subtitle">Answer 4 quick questions to personalize your library.</div>'
        f'<div class="onb-illustration">{_BOOK_SVG}</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        _cta("Let's Begin  →", "onb_begin", False, "q1")


def _render_q1() -> None:
    _question_header(1, "What kind of stories keep you hooked?", "Select up to 3", skip_to="q2")
    _card_grid(quiz.GENRE_OPTIONS, "onb_genres", max_choices=3)
    _cta("Next  →", "onb_next_1", len(st.session_state["onb_genres"]) < 1, "q2")


def _render_q2() -> None:
    _question_header(2, "What makes you love a book?", "Choose up to 3", skip_to="q3")
    _card_grid(quiz.ELEMENT_OPTIONS, "onb_elements", max_choices=3)
    _cta("Next  →", "onb_next_2", len(st.session_state["onb_elements"]) < 1, "q3")


def _render_q3() -> None:
    _question_header(3, "What's your reading mood most of the time?", "Choose one", skip_to="q4")
    _single_choice_grid(quiz.MOOD_OPTIONS, "onb_mood")
    _cta("Next  →", "onb_next_3", st.session_state["onb_mood"] is None, "q4")


@st.cache_data(show_spinner=False, ttl=300)
def _search_books_cached(query: str) -> list:
    return book_search.search_books(query, max_results=12)


def _render_book_chips() -> None:
    selected = st.session_state["onb_books"]
    if not selected:
        return
    rows = [selected[i:i + 5] for i in range(0, len(selected), 5)]
    for row in rows:
        cols = st.columns(len(row) * 2)
        for i, book in enumerate(row):
            with cols[i * 2]:
                st.markdown(f'<div class="onb-chip">{html.escape(book["title"][:24])}</div>', unsafe_allow_html=True)
            with cols[i * 2 + 1]:
                if st.button("✕", key=f"onb_remove_{book['google_id']}"):
                    selected.remove(book)
                    st.rerun()


def _render_q4() -> None:
    _question_header(
        4, "Which books have you loved?",
        "Search and select 3-10 books — or skip, you can add favorites later.",
        skip_to="loading",
    )
    _render_book_chips()

    query = st.text_input(
        "Search", key="onb_search_query", label_visibility="collapsed",
        placeholder="Search any book or author...",
    )
    st.caption("Type a title or author, then press Enter to search.")

    selected = st.session_state["onb_books"]
    if query and len(query.strip()) >= 2:
        with st.spinner("Searching..."):
            results = _search_books_cached(query.strip())
        error = None
        if not results:
            error = book_search.get_last_error()
        if error:
            st.error(error)
        selected_ids = {b["google_id"] for b in selected}
        candidates = [r for r in results if r["google_id"] not in selected_ids][:8]
        if not candidates and not error:
            st.caption("No results — try a different search.")
        cols = st.columns(4)
        for i, r in enumerate(candidates):
            with cols[i % 4]:
                st.markdown('<div class="onb-result-card">', unsafe_allow_html=True)
                if r.get("cover_url"):
                    st.image(r["cover_url"], width="stretch")
                st.markdown(
                    f'<div class="onb-result-title">{html.escape(r["title"])}</div>'
                    f'<div class="onb-result-author">{html.escape(r.get("author", ""))}</div>',
                    unsafe_allow_html=True,
                )
                if st.button("+ Add", key=f"onb_add_{r['google_id']}", width="stretch"):
                    if len(selected) >= 10:
                        st.toast("You can select up to 10 books.")
                    else:
                        selected.append({
                            "title": r["title"], "author": r.get("author", ""),
                            "cover_url": r.get("cover_url", ""), "google_id": r["google_id"],
                            "isbn": r.get("isbn", ""), "categories": r.get("genre") or [],
                            "description": r.get("description", ""),
                        })
                        st.rerun()
                st.markdown('</div>', unsafe_allow_html=True)

    st.markdown(f'<div class="onb-count">{len(selected)} of 3-10 books selected</div>', unsafe_allow_html=True)
    _cta("Continue  →", "onb_next_4", len(selected) < 3, "loading")


def _render_loading() -> None:
    st.markdown(
        '<div class="onb-loading-wrap onb-fade">'
        '<div class="onb-loading-icon">📖</div>'
        '<div class="onb-loading-title">Learning your taste...</div>'
        '<div class="onb-loading-msgs">'
        '<div class="onb-loading-msg" style="animation-delay:0.1s">✓ Analyzing your favorite genres...</div>'
        '<div class="onb-loading-msg" style="animation-delay:0.7s">✓ Finding similar readers...</div>'
        '<div class="onb-loading-msg" style="animation-delay:1.3s">✓ Building your Reading DNA...</div>'
        '<div class="onb-loading-msg" style="animation-delay:1.9s">✓ Personalizing your experience...</div>'
        '</div>'
        '<div class="onb-loading-foot">This will just take a few seconds ✨</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    answers = {
        "genres": st.session_state["onb_genres"],
        "elements": st.session_state["onb_elements"],
        "mood": st.session_state["onb_mood"],
        "books": st.session_state["onb_books"],
    }
    dna = quiz.build_reading_dna(answers)

    # Q4's picks are books the reader says they've already loved -- add them
    # straight to the library as "read", not the want_to_read/wishlist
    # default every other add-to-library entry point uses (Scanner, search,
    # Recommendations), since those are books just found, not necessarily
    # read yet. library.add_book's own dedup (source_id/title+author match)
    # makes this safe to call unconditionally, including on a skipped Q4
    # (empty list, loop does nothing).
    for fb in answers["books"]:
        library.add_book(
            {
                "title": fb.get("title", ""),
                "author": fb.get("author", ""),
                "genre": fb.get("categories") or [],
                "cover_url": fb.get("cover_url", ""),
                "description": fb.get("description", ""),
                "google_id": fb.get("google_id", ""),
            },
            status="read",
        )

    # Resolve each favorite pick to real genre/theme/mood/trope metadata --
    # the strongest personalization signal the recommendation engine uses
    # (logic/taste_profile.py). Bounded/best-effort: an unresolved book is
    # skipped, never blocks onboarding. Loading-screen timing stays stable
    # regardless of network speed -- resolve first, then sleep whatever's
    # left of the minimum 2.5s so the animated messages above don't flash by.
    start = time.monotonic()
    dna["favorite_books_enriched"] = enrichment.resolve_favorite_books(answers["books"])
    elapsed = time.monotonic() - start
    if elapsed < 2.5:
        time.sleep(2.5 - elapsed)

    profile = storage.load_profile()
    profile["quiz_answers"] = answers
    profile["reading_dna"] = dna
    profile["quiz_complete"] = True
    profile["reveal_pending"] = True
    storage.save_profile(profile)
    _goto("reveal")


def _render_reveal(profile: dict) -> None:
    """The onboarding payoff moment: show what LoreQ understood about the
    reader's taste before handing them off to Recommendations, instead of
    silently dropping them on Home with no visible result from the quiz they
    just took. Reads raw dna["favorite_books"] via quiz.dna_display_items(),
    never favorite_books_enriched -- the raw picks always save regardless of
    whether background enrichment finished in time (see
    logic/enrichment.py::resolve_favorite_books), so this screen stays
    correct even when enrichment timed out."""
    dna = profile.get("reading_dna", {})
    reader_type = dna.get("reader_type") or "The Curious Reader"
    st.markdown(
        '<div class="onb-fade">'
        '<div class="onb-kicker">Your Reading DNA</div>'
        f'<div class="onb-title">You\'re {html.escape(reader_type)} ✨</div>'
        '<div class="onb-subtitle">LoreQ understood your taste. Here\'s what stood out:</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    for item in quiz.dna_display_items(dna):
        if item["label"] == "Reader Type":
            continue  # already the headline above, don't repeat it
        st.markdown('<div class="onb-reveal-block">', unsafe_allow_html=True)
        st.markdown(f'<div class="onb-reveal-label">{html.escape(item["label"])}</div>', unsafe_allow_html=True)
        if item["kind"] == "chips":
            chips_html = "".join(f'<span class="onb-chip">{html.escape(str(v))}</span> ' for v in item["value"])
            st.markdown(f'<div class="onb-reveal-chips">{chips_html}</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="onb-reveal-text">{html.escape(str(item["value"]))}</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    _, mid, _ = st.columns([1, 2, 1])
    with mid:
        if st.button("See My Recommendations  →", key="onb_reveal_cta", type="primary", width="stretch"):
            profile["reveal_pending"] = False
            storage.save_profile(profile)
            st.session_state["post_onboarding_redirect"] = "pages/0_Recommendations.py"
            st.rerun()
        if st.button("Maybe Later", key="onb_reveal_later", width="stretch"):
            profile["reveal_pending"] = False
            storage.save_profile(profile)
            st.rerun()


def run_onboarding() -> None:
    """Entrypoint called by app.py while onboarding hasn't been completed."""
    profile = storage.load_profile()
    _init_state(profile)
    step = st.session_state["onb_step"]
    _inject_css(step)

    if step == "welcome":
        _render_welcome()
    elif step == "q1":
        _render_q1()
    elif step == "q2":
        _render_q2()
    elif step == "q3":
        _render_q3()
    elif step == "q4":
        _render_q4()
    elif step == "loading":
        _render_loading()
    elif step == "reveal":
        _render_reveal(profile)
