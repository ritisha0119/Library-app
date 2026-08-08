"""Reading Journal — the reader's personal reflection diary, reached only
via "Continue Writing / Write Today's Reflection" on the Reading Journey
page (hidden from the sidebar in app.py, st.switch_page-only).

All storage/AI logic lives in logic/journal.py; this file is UI + wiring.
Saving a reflection never calls the model (instant save, see
logic/journal.py's add_entry docstring) -- AI insight is always opt-in,
per entry, via the "Generate Insight" button.
"""

import html as html_lib

import streamlit as st

from logic import cover_cache, dashboard, journal, storage, theme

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
ACCENT_GLOW_10 = theme.accent_rgba(0.1, _palette)
ACCENT_GLOW_25 = theme.accent_rgba(0.25, _palette)

PAGE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&display=swap');

.stApp {{ background: {BG} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ padding-top: 1.5rem; padding-bottom: 80px; max-width: 900px; }}
* {{ font-family: 'Inter', sans-serif; }}

@keyframes rj-fade-up {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: translateY(0); }} }}
.rj-fade {{ animation: rj-fade-up 400ms ease both; }}

.rj-title {{ color: {TEXT}; font-size: 1.7rem; font-weight: 800; }}
.rj-sub {{ color: {TEXT_SOFT}; font-size: 0.9rem; margin-bottom: 18px; }}

.rj-card {{ background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 20px; padding: 22px;
    box-shadow: 0 10px 35px {SHADOW_45}; margin-bottom: 18px; }}

.rj-book-strip {{ display: flex; gap: 16px; align-items: center; }}
.rj-book-cover {{ width: 56px; height: 84px; border-radius: 8px; object-fit: cover; background: {BORDER}; flex: 0 0 56px; }}
.rj-book-title {{ color: {TEXT}; font-weight: 700; font-size: 1.05rem; }}
.rj-book-author {{ color: {ACCENT2}; font-size: 0.82rem; margin: 2px 0 6px 0; }}
.rj-book-progress {{ color: {TEXT_SOFT}; font-size: 0.78rem; }}

.rj-prompt {{ font-family: 'Playfair Display', serif; color: {ACCENT2}; font-size: 1.15rem; font-style: italic; margin-bottom: 12px; }}

.rj-insight {{ background: {ACCENT_GLOW_10}; border: 1px solid {ACCENT_GLOW_25}; border-radius: 14px;
    padding: 12px 16px; margin-top: 10px; color: {TEXT}; font-size: 0.86rem; line-height: 1.5; }}
.rj-insight b {{ color: {ACCENT2}; }}

.rj-entry {{ border-bottom: 1px solid {GLASS_BORDER}; padding: 16px 0; }}
.rj-entry:last-child {{ border-bottom: none; }}
.rj-entry-head {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 6px; }}
.rj-entry-book {{ color: {TEXT}; font-weight: 700; font-size: 0.95rem; }}
.rj-entry-meta {{ color: {TEXT_SOFT}; font-size: 0.76rem; }}
.rj-entry-text {{ color: {TEXT_SOFT}; font-size: 0.87rem; line-height: 1.6; margin-bottom: 4px; }}

.rj-capsule-summary-item {{ background: {CARD}; border: 1px solid {GLASS_BORDER}; border-radius: 14px; padding: 14px 18px; margin-bottom: 10px; }}
.rj-capsule-summary-title {{ color: {TEXT}; font-weight: 700; font-size: 0.92rem; }}
.rj-capsule-summary-sub {{ color: {TEXT_SOFT}; font-size: 0.78rem; }}

div[data-testid="stButton"] > button {{
    border-radius: 12px !important; font-weight: 600 !important; font-size: 0.85rem !important;
    transition: transform 200ms ease-out, box-shadow 200ms ease-out, border-color 200ms ease-out !important;
    background: {CARD} !important; color: {TEXT} !important; border: 1px solid {BORDER} !important;
}}
div[data-testid="stButton"] > button:hover {{ border-color: {ACCENT} !important; transform: translateY(-2px); box-shadow: 0 6px 18px {ACCENT_GLOW_25} !important; }}
.st-key-rj_save div[data-testid="stButton"] > button {{
    background: linear-gradient(135deg, {ACCENT} 0%, #4C1D95 100%) !important; border: none !important; color: #fff !important;
}}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)

st.markdown(
    '<div class="rj-title rj-fade">📔 Reading Journal</div>'
    '<div class="rj-sub rj-fade">Your thoughts deserve a place beside every story.</div>',
    unsafe_allow_html=True,
)

if st.button("← Back to Reading Journal", key="rj_back"):
    st.switch_page("pages/5_Dashboard.py")

profile = storage.load_profile()
books = storage.load_books()
goal = dashboard.get_current_goal(profile, books)

# One-shot override from Home's "📔 Journal this" book-card action -- lets
# the user journal about any library book, not just the active reading
# goal, WITHOUT changing that goal (dashboard.set_reading_goal would flip
# the book's status to currently_reading and stamp date_started as a side
# effect, which is wrong for a book someone just wants to jot a note about).
# Popped, not just read, so it only applies to this one visit.
journal_override_book = st.session_state.pop("journal_target_book", None)
entry_book = journal_override_book or (goal["book"] if goal else None)

if entry_book:
    cover = cover_cache.get_cover_data_uri(entry_book)
    if goal and not journal_override_book:
        progress_line = f'<div class="rj-book-progress">{goal["progress_pages"]} / {goal["total_pages"] or "?"} pages · {goal["percent_complete"]}% complete</div>'
    else:
        progress_line = ""
    st.markdown(
        f'<div class="rj-card rj-fade">'
        f'<div class="rj-book-strip">'
        f'<img class="rj-book-cover" src="{html_lib.escape(cover)}"/>'
        f'<div>'
        f'<div class="rj-book-title">{html_lib.escape(entry_book["title"])}</div>'
        f'<div class="rj-book-author">{html_lib.escape(entry_book["author"])}</div>'
        f'{progress_line}'
        f'</div></div></div>', unsafe_allow_html=True,
    )

    # -----------------------------------------------------------------------
    # Write a reflection -- saves instantly, no model call (see journal.py).
    # -----------------------------------------------------------------------

    st.markdown(f'<div class="rj-prompt">{html_lib.escape(journal.get_daily_prompt())}</div>', unsafe_allow_html=True)
    # A widget's session_state value can't be reassigned after it's been
    # instantiated in the same run -- clearing the box after save instead
    # uses a version-suffixed key, so the next rerun creates a fresh,
    # genuinely empty widget rather than reusing the just-submitted one.
    text_key = f"rj_text_{st.session_state.get('rj_text_version', 0)}"
    reflection_text = st.text_area("Reflection", key=text_key, label_visibility="collapsed",
                                    placeholder="Write freely...", height=140)
    entry_total_pages = goal["total_pages"] if (goal and not journal_override_book) else entry_book.get("total_pages")
    entry_progress_pages = goal["progress_pages"] if (goal and not journal_override_book) else (entry_book.get("progress_pages") or 0)
    page_number = st.number_input(
        "Page you're on", min_value=0,
        max_value=entry_total_pages if entry_total_pages else 100000,
        value=entry_progress_pages, key="rj_page",
    )

    if st.button("Save Reflection", key="rj_save", width="stretch"):
        if reflection_text.strip():
            entry = journal.add_entry(entry_book, int(page_number), reflection_text.strip())
            st.session_state["rj_last_saved_id"] = entry["id"]
            st.session_state["rj_text_version"] = st.session_state.get("rj_text_version", 0) + 1
            st.rerun()
        else:
            st.toast("Write something before saving.")

    last_saved_id = st.session_state.get("rj_last_saved_id")
    if last_saved_id:
        entries_now = storage.load_journal_entries()
        saved_entry = next((e for e in entries_now if e["id"] == last_saved_id), None)
        if saved_entry:
            st.markdown(
                f'<div class="rj-insight rj-fade"><b>Saved</b> — {html_lib.escape(saved_entry["book_title"])}, '
                f'Page {saved_entry["page_number"]}, {saved_entry["date"]}</div>',
                unsafe_allow_html=True,
            )
            if saved_entry["ai_summary"]:
                st.markdown(
                    f'<div class="rj-insight"><b>✨ LoreQ noticed…</b> Your reflection explored {html_lib.escape(saved_entry["ai_summary"])}.</div>',
                    unsafe_allow_html=True,
                )
            elif st.button("✨ Generate Insight", key=f"rj_insight_{saved_entry['id']}"):
                with st.spinner("Reading between the lines..."):
                    insight = journal.generate_and_save_insight(saved_entry["id"])
                if not insight:
                    st.toast(journal.get_last_error() or "Couldn't generate an insight right now.")
                st.rerun()
else:
    st.markdown(
        '<div class="rj-card rj-fade">'
        '<div class="rj-sub" style="margin:0;">You don\'t have an active reading goal right now, so there\'s '
        'nothing new to reflect on today — but your past reflections and Reading Capsules are still below.</div>'
        '</div>', unsafe_allow_html=True,
    )

st.divider()

# ---------------------------------------------------------------------------
# Search + filter + timeline
# ---------------------------------------------------------------------------

st.markdown(f'<div class="rj-sub" style="font-weight:700;color:{TEXT};font-size:1.05rem;">Your Reflections</div>', unsafe_allow_html=True)

scope_options = ["All Books", "Current Book Only"] if goal else ["All Books"]
search_cols = st.columns([3, 1.3])
query = search_cols[0].text_input("Search", key="rj_search", label_visibility="collapsed",
                                   placeholder="🔍 Search reflections, themes, book titles...")
scope = search_cols[1].selectbox("Scope", scope_options, key="rj_scope", label_visibility="collapsed")

book_filter = goal["book"]["id"] if (goal and scope == "Current Book Only") else None
entries = journal.search_entries(query, book_id=book_filter)

if not entries:
    st.markdown('<div class="rj-card rj-fade"><div class="rj-sub" style="margin:0;">No reflections yet — write your first one above.</div></div>',
                unsafe_allow_html=True)
else:
    rows_html = []
    for e in entries:
        insight_html = (
            f'<div class="rj-insight"><b>✨ LoreQ noticed…</b> Your reflection explored {html_lib.escape(e["ai_summary"])}.</div>'
            if e["ai_summary"] else ""
        )
        rows_html.append(
            f'<div class="rj-entry">'
            f'<div class="rj-entry-head"><span class="rj-entry-book">{html_lib.escape(e["book_title"])} · Page {e["page_number"]}</span>'
            f'<span class="rj-entry-meta">{e["date"]}</span></div>'
            f'<div class="rj-entry-text">{html_lib.escape(e["reflection_text"])}</div>'
            f'{insight_html}</div>'
        )
    st.markdown(f'<div class="rj-card rj-fade">{"".join(rows_html)}</div>', unsafe_allow_html=True)

    for e in entries:
        if not e["ai_summary"]:
            if st.button(f"✨ Generate Insight for {e['date']} entry", key=f"rj_gen_{e['id']}"):
                with st.spinner("Reading between the lines..."):
                    insight = journal.generate_and_save_insight(e["id"])
                if not insight:
                    st.toast(journal.get_last_error() or "Couldn't generate an insight right now.")
                st.rerun()

# ---------------------------------------------------------------------------
# Past Reading Capsules -- finished books with a stored reading_capsule.
# ---------------------------------------------------------------------------

finished_with_capsule = [b for b in books if b.get("status") == "read" and b.get("reading_capsule")]
if finished_with_capsule:
    st.divider()
    st.markdown(f'<div class="rj-sub" style="font-weight:700;color:{TEXT};font-size:1.05rem;">Past Reading Capsules</div>', unsafe_allow_html=True)
    for b in finished_with_capsule:
        capsule = b["reading_capsule"]
        with st.expander(f"📖 {b['title']}"):
            st.markdown(
                f'<div class="rj-capsule-summary-item">'
                f'<div class="rj-capsule-summary-title">Started {capsule.get("started", "?")} → Finished {capsule.get("finished", "?")}</div>'
                f'<div class="rj-capsule-summary-sub">{capsule.get("pages", 0)} pages · {capsule.get("reflections_count", 0)} reflections</div>'
                f'</div>', unsafe_allow_html=True,
            )
            if capsule.get("favorite_theme"):
                st.markdown(f"**Favorite Theme:** {html_lib.escape(capsule['favorite_theme'])}")
            if capsule.get("most_mentioned_character"):
                st.markdown(f"**Most Mentioned Character:** {html_lib.escape(capsule['most_mentioned_character'])}")
            if capsule.get("summary"):
                st.markdown(f"_{html_lib.escape(capsule['summary'])}_")
