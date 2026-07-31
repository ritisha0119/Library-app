import html as html_lib

import streamlit as st

from logic import book_api, dislikes, library, recommendation_engine, storage, wishlist

st.set_page_config(page_title="Recommendations - LoreQ AI", page_icon="✨", layout="wide")

SECTION_CARD_LIMIT = 8
INITIAL_MAIN_COUNT = 10
LOAD_MORE_STEP = 20

PAGE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

.reco-header-title {
    font-family: 'Inter', sans-serif;
    color: #FFFFFF;
    font-size: 2rem;
    font-weight: 700;
    margin-bottom: 2px;
}
.reco-header-sub {
    font-family: 'Inter', sans-serif;
    color: #A0A4AE;
    font-size: 0.95rem;
    margin-bottom: 10px;
}
.reco-section-title {
    font-family: 'Inter', sans-serif;
    color: #FFFFFF;
    font-size: 1.3rem;
    font-weight: 700;
    margin: 18px 0 8px 0;
}
.reco-scroll-row {
    display: flex;
    gap: 16px;
    overflow-x: auto;
    padding: 4px 2px 10px 2px;
    scrollbar-width: thin;
}
.reco-card {
    font-family: 'Inter', sans-serif;
    flex: 0 0 200px;
    background: #171923;
    border: 1px solid #23262F;
    border-radius: 14px;
    padding: 12px;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.reco-card:hover {
    transform: translateY(-4px);
    box-shadow: 0 12px 22px rgba(0, 0, 0, 0.4);
}
.reco-cover-wrap {
    position: relative;
    margin-bottom: 8px;
}
.reco-cover {
    width: 100%;
    height: 220px;
    border-radius: 10px;
    object-fit: cover;
    background: #23262F;
}
.reco-match {
    position: absolute;
    top: 8px;
    right: 8px;
    background: #8B5CF6;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 0.72rem;
    padding: 3px 8px;
    border-radius: 8px;
}
.reco-title {
    color: #FFFFFF;
    font-weight: 700;
    font-size: 0.95rem;
    margin-bottom: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.reco-author {
    color: #A0A4AE;
    font-size: 0.8rem;
    margin-bottom: 4px;
}
.reco-stars {
    color: #F5C518;
    font-size: 0.8rem;
    margin-bottom: 6px;
}
.reco-chip {
    display: inline-block;
    background: rgba(139, 92, 246, 0.18);
    color: #C9B8FF;
    border-radius: 999px;
    padding: 2px 9px;
    font-size: 0.68rem;
    margin: 0 4px 4px 0;
}
.reco-desc {
    color: #C9CCD3;
    font-size: 0.75rem;
    line-height: 1.3;
    margin-top: 4px;
}
div[data-testid="stButton"] > button {
    background-color: #8B5CF6;
    color: #FFFFFF;
    border-radius: 8px;
    border: none;
    font-family: 'Inter', sans-serif;
    font-weight: 600;
    font-size: 0.8rem;
}
div[data-testid="stButton"] > button:hover {
    background-color: #A78BFA;
    color: #FFFFFF;
}
div[data-testid="stButton"] > button:disabled {
    background-color: #3A3D4A;
    color: #A0A4AE;
}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)

st.markdown('<div class="reco-header-title">✨ Recommendations</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="reco-header-sub">Books selected especially for your reading taste.</div>',
    unsafe_allow_html=True,
)


def _star_string(rating):
    if not rating:
        return None
    full = max(0, min(5, round(rating)))
    return "★" * full + "☆" * (5 - full)


def _truncate(text, length=110):
    text = text or ""
    return text if len(text) <= length else text[:length].rstrip() + "…"


def _card_html(rec: dict) -> str:
    title = html_lib.escape(rec.get("title", "Untitled"))
    author = html_lib.escape(rec.get("author", "Unknown"))
    cover = html_lib.escape(rec.get("cover_url") or "")
    stars = _star_string(rec.get("average_rating"))
    stars_html = f'<div class="reco-stars">{stars}</div>' if stars else ""
    match = rec.get("ai_match", 0)
    genres = (rec.get("genre") or [])[:2]
    chips = "".join(f'<span class="reco-chip">{html_lib.escape(g)}</span>' for g in genres)
    desc = html_lib.escape(_truncate(rec.get("description") or rec.get("reason", "")))

    return (
        '<div class="reco-card">'
        '<div class="reco-cover-wrap">'
        f'<img class="reco-cover" src="{cover}" onerror="this.style.visibility=\'hidden\'" />'
        f'<div class="reco-match">{match}% Match</div>'
        "</div>"
        f'<div class="reco-title" title="{title}">{title}</div>'
        f'<div class="reco-author">{author}</div>'
        f"{stars_html}"
        f"<div>{chips}</div>"
        f'<div class="reco-desc">{desc}</div>'
        "</div>"
    )


def _render_gallery(recs: list) -> None:
    st.markdown(
        '<div class="reco-scroll-row">' + "".join(_card_html(r) for r in recs) + "</div>",
        unsafe_allow_html=True,
    )


def _more_like_this(rec: dict) -> None:
    genre = (rec.get("genre") or [None])[0]
    if not genre:
        st.toast("No genre to base similar picks on.")
        return
    hidden = st.session_state.setdefault("reco_hidden_ids", set())
    shown_ids = {r["google_id"] for r in st.session_state.get("recs_batch", [])}
    candidates = book_api.search_books(f"subject:{genre}", max_results=8)
    added = 0
    for c in candidates:
        if c["google_id"] in shown_ids or c["google_id"] in hidden:
            continue
        c["reason"] = f"Because you liked '{rec['title']}'"
        c["mood"] = rec.get("mood", "")
        c["section"] = "recommended"
        profile = st.session_state.get("recs_profile", {})
        c["ai_match"] = recommendation_engine.compute_ai_match(c, profile)
        st.session_state["recs_batch"].insert(0, c)
        shown_ids.add(c["google_id"])
        added += 1
        if added >= 3:
            break
    st.toast(f"Added {added} more books like this." if added else "Couldn't find more like this right now.")


def _card_controls(rec: dict, key_prefix: str) -> None:
    owned_keys = {(b["title"].strip().lower(), b["author"].strip().lower()) for b in storage.load_books()}
    already_owned = (rec["title"].strip().lower(), rec["author"].strip().lower()) in owned_keys
    already_wishlisted = wishlist.is_wishlisted(rec["title"], rec["author"])

    cols = st.columns(4)
    with cols[0]:
        if already_owned:
            st.button("✓", key=f"{key_prefix}_add", disabled=True, help="In Library")
        elif st.button("➕", key=f"{key_prefix}_add", help="Add to Library"):
            library.add_book(rec, status="want_to_read")
            st.rerun()
    with cols[1]:
        if already_wishlisted:
            st.button("✓", key=f"{key_prefix}_wish", disabled=True, help="Wishlisted")
        elif st.button("♡", key=f"{key_prefix}_wish", help="Add to Wishlist"):
            wishlist.add_to_wishlist(rec)
            st.rerun()
    with cols[2]:
        with st.popover("🔗", help="Share", use_container_width=False):
            link = rec.get("preview_link")
            if link:
                st.caption("Copy this link to share:")
                st.code(link, language=None)
            else:
                st.caption("No shareable link available for this book.")
    with cols[3]:
        with st.popover("⋯", help="More", use_container_width=False):
            if st.button("More Like This", key=f"{key_prefix}_more"):
                _more_like_this(rec)
                st.rerun()
            if st.button("Hide", key=f"{key_prefix}_hide"):
                st.session_state.setdefault("reco_hidden_ids", set()).add(rec["google_id"])
                st.rerun()
            if st.button("Not Interested", key=f"{key_prefix}_ni"):
                dislikes.add_dislike(rec)
                st.session_state.setdefault("reco_hidden_ids", set()).add(rec["google_id"])
                st.rerun()


def _render_section(title: str, recs: list, key_prefix: str, limit: int, show_load_more: bool = False) -> None:
    hidden = st.session_state.get("reco_hidden_ids", set())
    visible = [r for r in recs if r["google_id"] not in hidden]
    if not visible:
        return

    st.markdown(f'<div class="reco-section-title">{html_lib.escape(title)}</div>', unsafe_allow_html=True)

    shown_count = st.session_state.get(f"{key_prefix}_count", limit) if show_load_more else limit
    shown = visible[:shown_count]

    _render_gallery(shown)
    for i, rec in enumerate(shown):
        book_key = f"{key_prefix}_{i}_{rec['google_id']}"
        open_key = f"{book_key}_open"
        if st.button(f"📖 {rec.get('title', 'View')}", key=f"{book_key}_toggle"):
            st.session_state[open_key] = not st.session_state.get(open_key, False)
        if st.session_state.get(open_key, False):
            blurb_col, actions_col = st.columns([2, 3])
            with blurb_col:
                st.caption(rec.get("reason", ""))
            with actions_col:
                _card_controls(rec, key_prefix=book_key)

    if show_load_more and shown_count < len(visible):
        if st.button(f"⬇️ Load {LOAD_MORE_STEP} More", key=f"{key_prefix}_load_more"):
            st.session_state[f"{key_prefix}_count"] = shown_count + LOAD_MORE_STEP
            st.rerun()


if not recommendation_engine.is_configured():
    st.warning(
        "No Groq API key found — add `GROQ_API_KEY` to your `.env` file to generate "
        "personalized recommendations."
    )
else:
    current_fp = recommendation_engine.compute_fingerprint()

    if "recs_batch" not in st.session_state:
        with st.spinner("Generating your personalised recommendations..."):
            batch, error = recommendation_engine.get_recommendations(force_refresh=False)
        st.session_state["recs_batch"] = batch
        st.session_state["recs_fingerprint"] = current_fp
        st.session_state["recs_error"] = error
        from logic import taste_profile
        st.session_state["recs_profile"] = taste_profile.build_user_profile()

    stale = current_fp != st.session_state.get("recs_fingerprint")

    refresh_clicked = st.button("🔄 Refresh Recommendations")
    if refresh_clicked:
        with st.spinner("Generating your personalised recommendations..."):
            new_batch, error = recommendation_engine.get_recommendations(force_refresh=True)
        st.session_state["recs_batch"] = new_batch
        st.session_state["recs_fingerprint"] = recommendation_engine.compute_fingerprint()
        st.session_state["recs_error"] = error
        st.session_state["reco_hidden_ids"] = set()
        st.rerun()

    if stale and not refresh_clicked:
        st.caption("Your library or quiz answers changed since these were generated — refresh to update.")

    error = st.session_state.get("recs_error")
    batch = st.session_state.get("recs_batch") or []

    if error and not batch:
        st.error(error)
    elif error:
        st.caption(f"⚠️ {error}")

    if not batch:
        # Never show a dead end — retry once automatically.
        with st.spinner("Generating your personalised recommendations..."):
            batch, error = recommendation_engine.get_recommendations(force_refresh=True)
        st.session_state["recs_batch"] = batch
        st.session_state["recs_error"] = error

    if not batch:
        st.info("Still working on your recommendations — click Refresh in a moment.")
    else:
        profile = st.session_state.get("recs_profile", {})
        top_genre = (profile.get("genres") or ["Your Favorites"])[0]

        sections = recommendation_engine.group_into_sections(batch)

        for key in recommendation_engine.SECTION_ORDER:
            if key not in sections:
                continue
            title = recommendation_engine.SECTION_TITLES[key].format(genre=top_genre)
            if key == "recommended":
                _render_section(title, sections[key], key_prefix="rec", limit=INITIAL_MAIN_COUNT, show_load_more=True)
            else:
                _render_section(title, sections[key], key_prefix=key, limit=SECTION_CARD_LIMIT)
