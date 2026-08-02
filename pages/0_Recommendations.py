import html as html_lib

import streamlit as st

from logic import book_api, book_search, cover_cache, dislikes, library, recommendation_engine, storage, taste_profile, wishlist

st.set_page_config(page_title="Recommendations - LoreQ AI", page_icon="✨", layout="wide")

GRID_TARGET_COUNT = 18
GRID_COLUMNS = 4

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

/* Hero */
.reco-hero {
    font-family: 'Inter', sans-serif;
    display: flex;
    gap: 24px;
    align-items: flex-start;
    background: linear-gradient(135deg, #1B1730 0%, #171923 65%);
    border: 1px solid #2A2740;
    border-radius: 18px;
    padding: 22px;
    margin-bottom: 10px;
    flex-wrap: wrap;
}
.reco-hero-left { flex: 1 1 220px; min-width: 200px; }
.reco-hero-kicker {
    color: #C9B8FF;
    font-size: 0.8rem;
    font-weight: 600;
    letter-spacing: 0.03em;
    text-transform: uppercase;
    margin-bottom: 4px;
}
.reco-hero-title {
    color: #FFFFFF;
    font-size: 1.6rem;
    font-weight: 700;
    line-height: 1.2;
    margin-bottom: 10px;
}
.reco-hero-blurb {
    color: #C9CCD3;
    font-size: 0.88rem;
    line-height: 1.5;
}
.reco-hero-center { flex: 0 0 auto; }
.reco-hero-cover {
    width: 150px;
    height: 220px;
    border-radius: 12px;
    object-fit: cover;
    background: #23262F;
    box-shadow: 0 10px 30px rgba(139, 92, 246, 0.25);
    animation: reco-fade-in 400ms ease;
}
@keyframes reco-fade-in {
    from { opacity: 0; }
    to { opacity: 1; }
}
.reco-hero-right {
    flex: 1 1 200px;
    min-width: 180px;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
}
.reco-hero-why-title {
    color: #FFFFFF;
    font-weight: 700;
    font-size: 0.85rem;
    margin-bottom: 2px;
}
.reco-why-item {
    color: #C9CCD3;
    font-size: 0.82rem;
    line-height: 1.5;
}
.reco-why-item::marker { color: #8B5CF6; }
.reco-ring {
    --pct: 0;
    width: 78px;
    height: 78px;
    border-radius: 50%;
    background: conic-gradient(#8B5CF6 calc(var(--pct) * 1%), #2A2740 0);
    display: flex;
    align-items: center;
    justify-content: center;
    margin-top: 6px;
}
.reco-ring-inner {
    width: 60px;
    height: 60px;
    border-radius: 50%;
    background: #171923;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 0.88rem;
}
.reco-ring-label {
    color: #A0A4AE;
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.03em;
}

/* Grid cards */
.reco-grid-card {
    font-family: 'Inter', sans-serif;
    background: #171923;
    border: 1px solid #23262F;
    border-radius: 14px;
    padding: 10px;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.reco-grid-card:hover {
    transform: translateY(-4px);
    box-shadow: 0 12px 24px rgba(139, 92, 246, 0.28);
}
.reco-grid-cover-wrap { position: relative; margin-bottom: 8px; }
.reco-grid-cover {
    width: 100%;
    height: 200px;
    border-radius: 10px;
    object-fit: cover;
    background: #23262F;
    animation: reco-fade-in 400ms ease;
}
.reco-grid-match {
    position: absolute;
    top: 8px;
    right: 8px;
    background: #8B5CF6;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 0.7rem;
    padding: 3px 8px;
    border-radius: 8px;
}
.reco-grid-title {
    color: #FFFFFF;
    font-weight: 700;
    font-size: 0.9rem;
    margin-bottom: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.reco-grid-author {
    color: #A0A4AE;
    font-size: 0.78rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

/* Right filter panel */
.reco-panel-title {
    font-family: 'Inter', sans-serif;
    color: #FFFFFF;
    font-weight: 700;
    font-size: 1.05rem;
    margin-bottom: 10px;
}

/* Popup blurb */
.reco-popup-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 10px;
    margin-bottom: 12px;
}
.reco-popup-meta-item {
    color: #C9B8FF;
    background: rgba(139, 92, 246, 0.14);
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 0.72rem;
    font-weight: 600;
}
.reco-popup-blurb {
    color: #C9CCD3;
    font-size: 0.88rem;
    line-height: 1.5;
    margin-bottom: 10px;
}
.reco-popup-blurb-source {
    color: #6E7180;
    font-size: 0.68rem;
    font-style: italic;
    margin-bottom: 10px;
}
.reco-popup-why {
    color: #A0A4AE;
    font-size: 0.8rem;
    line-height: 1.6;
    margin-bottom: 14px;
}

/* Buttons */
div[data-testid="stButton"] > button {
    background-color: #8B5CF6;
    color: #FFFFFF;
    border-radius: 8px;
    border: none;
    font-family: 'Inter', sans-serif;
    font-weight: 600;
    font-size: 0.8rem;
    transition: background-color 150ms ease, transform 150ms ease;
}
div[data-testid="stButton"] > button:hover {
    background-color: #A78BFA;
    color: #FFFFFF;
    transform: translateY(-1px);
}
div[data-testid="stButton"] > button:disabled {
    background-color: #3A3D4A;
    color: #A0A4AE;
}

/* Dialog fade + scale */
div[data-testid="stDialog"] {
    animation: reco-pop-in 180ms ease;
}
@keyframes reco-pop-in {
    from { opacity: 0; transform: scale(0.94); }
    to { opacity: 1; transform: scale(1); }
}

/* Dropdown open transition */
div[data-baseweb="popover"] {
    transition: opacity 150ms ease;
}
</style>
"""
st.markdown(PAGE_CSS, unsafe_allow_html=True)


def _truncate(text, length=110):
    text = text or ""
    return text if len(text) <= length else text[:length].rstrip() + "…"


def _track_seen(books: list) -> None:
    """Records every book ever shown this session so Apply Filters and Refresh
    never resurface the same 'safe' picks — without this, a fetch that lands
    on the same popular books each time looks identical to the user even
    though it technically re-ran."""
    seen_ids = st.session_state.setdefault("reco_seen_ids", set())
    seen_titles = st.session_state.setdefault("reco_seen_titles", [])
    for b in books:
        gid = b.get("google_id")
        if gid and gid not in seen_ids:
            seen_ids.add(gid)
            seen_titles.append(f"{b.get('title', '')} by {b.get('author', '')}")


def _more_like_this(rec: dict) -> None:
    genre = (rec.get("genre") or [None])[0]
    if not genre:
        st.toast("No genre to base similar picks on.")
        return
    hidden = st.session_state.setdefault("reco_hidden_ids", set())
    seen_ids = st.session_state.get("reco_seen_ids", set())
    shown_ids = {r["google_id"] for r in st.session_state.get("recs_batch", [])}
    candidates = book_api.search_books(f"subject:{genre}", max_results=8)
    added = []
    for raw in candidates:
        if raw["google_id"] in shown_ids or raw["google_id"] in hidden or raw["google_id"] in seen_ids:
            continue
        # Re-grounds this live Google Books candidate in real genre/moods/
        # themes data before it can reach a filter check -- raw Google
        # `categories` text was the confirmed source of filter leakage
        # (e.g. "Sapiens" surfacing under a Fantasy filter).
        c = recommendation_engine.normalize_external_candidate(raw)
        c["reason"] = f"Because you liked '{rec['title']}'"
        c["mood"] = rec.get("mood", "")
        c["section"] = "recommended"
        profile = st.session_state.get("recs_profile", {})
        c["ai_match"] = recommendation_engine.compute_ai_match(c, profile)
        st.session_state["recs_batch"].insert(0, c)
        shown_ids.add(c["google_id"])
        added.append(c)
        if len(added) >= 3:
            break
    _track_seen(added)
    st.toast(f"Added {len(added)} more books like this." if added else "Couldn't find more like this right now.")


def _why_reasons(rec: dict, profile: dict) -> list:
    reasons = []
    book_genres = rec.get("genre") or []
    if isinstance(book_genres, str):
        book_genres = [book_genres]
    profile_genres = profile.get("genres") or []
    matched_genres = [g for g in book_genres if any(pg.lower() in g.lower() or g.lower() in pg.lower() for pg in profile_genres)]
    if matched_genres:
        reasons.append(f"You enjoy {matched_genres[0]}")
    moods = profile.get("moods") or []
    if moods:
        reasons.append(f"Matches your taste for {moods[0].lower()} stories")
    themes = profile.get("themes") or []
    if themes:
        reasons.append(f"Features themes you love: {themes[0]}")
    reasons.append("Based on your Reading DNA")
    return reasons[:4]


def _action_controls(rec: dict, key_prefix: str) -> None:
    owned_keys = {(b["title"].strip().lower(), b["author"].strip().lower()) for b in storage.load_books()}
    already_owned = (rec["title"].strip().lower(), rec["author"].strip().lower()) in owned_keys
    already_wishlisted = wishlist.is_wishlisted(rec["title"], rec["author"])

    cols = st.columns(4)
    with cols[0]:
        if already_wishlisted:
            st.button("✓", key=f"{key_prefix}_wish", disabled=True, help="Wishlisted")
        elif st.button("♡", key=f"{key_prefix}_wish", help="Add to Wishlist"):
            wishlist.add_to_wishlist(rec)
            st.rerun()
    with cols[1]:
        if already_owned:
            st.button("✓", key=f"{key_prefix}_add", disabled=True, help="In Library")
        elif st.button("📚", key=f"{key_prefix}_add", help="Add to Library"):
            library.add_book(rec, status="want_to_read")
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
            if st.button("Hide Recommendation", key=f"{key_prefix}_hide"):
                st.session_state.setdefault("reco_hidden_ids", set()).add(rec["google_id"])
                st.rerun()
            if st.button("Not Interested", key=f"{key_prefix}_ni"):
                dislikes.add_dislike(rec)
                st.session_state.setdefault("reco_hidden_ids", set()).add(rec["google_id"])
                st.rerun()


def _popup_meta_items(rec: dict) -> list:
    items = []
    author = rec.get("author")
    if author:
        items.append(html_lib.escape(author))
    rating = rec.get("average_rating")
    if rating:
        items.append(f"★ {rating:.1f}")
    year = (rec.get("published_date") or "")[:4]
    if year.isdigit():
        items.append(year)
    genres = rec.get("genre") or []
    if isinstance(genres, str):
        genres = [genres]
    if genres:
        items.append(html_lib.escape(genres[0]))
    length_label = recommendation_engine.reading_length_label(rec.get("page_count"))
    if length_label != "Length unknown":
        items.append(html_lib.escape(length_label))
    return items


def _open_book_popup(rec: dict, profile: dict) -> None:
    @st.dialog(rec.get("title", "Book Details"))
    def _dialog():
        meta_html = "".join(f'<span class="reco-popup-meta-item">{item}</span>' for item in _popup_meta_items(rec))
        st.markdown(f'<div class="reco-popup-meta">{meta_html}</div>', unsafe_allow_html=True)

        genre_text = ", ".join(rec.get("genre") or []) if isinstance(rec.get("genre"), list) else str(rec.get("genre") or "")
        with st.spinner("Loading summary..."):
            summary, source = recommendation_engine.get_book_summary(
                rec.get("title", ""), rec.get("author", ""), rec.get("description", ""), genre_text
            )
        title = rec.get("title", "This book")
        intro = f"{title} is a {genre_text.split(',')[0].strip().lower()} book by {rec.get('author', 'an unknown author')}." if genre_text else f"{title} by {rec.get('author', 'an unknown author')}."
        blurb = summary or rec.get("reason", "") or "No summary available for this book yet."
        st.markdown(
            f'<div class="reco-popup-blurb"><strong>{html_lib.escape(intro)}</strong><br><br>{html_lib.escape(blurb)}</div>',
            unsafe_allow_html=True,
        )
        source_label = {
            "google": "Google Books", "open_library": "Open Library",
            "wikipedia": "Wikipedia", "ai": "AI-generated", "none": "",
        }.get(source, "")
        if source_label:
            st.markdown(f'<div class="reco-popup-blurb-source">Summary source: {source_label}</div>', unsafe_allow_html=True)

        why = _why_reasons(rec, profile)
        why_html = "<br>".join(f"✔ {html_lib.escape(w)}" for w in why)
        st.markdown(
            f'<div class="reco-popup-why">Why LoreQ recommends this:<br>{why_html}</div>',
            unsafe_allow_html=True,
        )

        _action_controls(rec, key_prefix=f"popup_{rec['google_id']}")

    _dialog()


def _render_hero(rec: dict, profile: dict) -> None:
    title = html_lib.escape(rec.get("title", "Untitled"))
    cover = html_lib.escape(cover_cache.get_cover_data_uri(rec))
    match = rec.get("ai_match", 0)
    blurb = html_lib.escape(_truncate(rec.get("reason") or rec.get("description", ""), 280))
    why_html = "".join(f'<div class="reco-why-item">✔ {html_lib.escape(w)}</div>' for w in _why_reasons(rec, profile))

    hero_html = (
        '<div class="reco-hero">'
        '<div class="reco-hero-left">'
        '<div class="reco-hero-kicker">Because you loved</div>'
        f'<div class="reco-hero-title">{title}</div>'
        f'<div class="reco-hero-blurb">{blurb}</div>'
        "</div>"
        '<div class="reco-hero-center">'
        f'<img class="reco-hero-cover" src="{cover}" onerror="this.style.visibility=\'hidden\'" />'
        "</div>"
        '<div class="reco-hero-right">'
        '<div class="reco-hero-why-title">Why we recommended this</div>'
        f"{why_html}"
        f'<div class="reco-ring" style="--pct:{match}"><div class="reco-ring-inner">{match}%</div></div>'
        '<div class="reco-ring-label">Match</div>'
        "</div>"
        "</div>"
    )
    st.markdown(hero_html, unsafe_allow_html=True)
    _action_controls(rec, key_prefix=f"hero_{rec['google_id']}")


def _grid_card_html(rec: dict) -> str:
    title = html_lib.escape(rec.get("title", "Untitled"))
    author = html_lib.escape(rec.get("author", "Unknown"))
    cover = html_lib.escape(cover_cache.get_cover_data_uri(rec))
    match = rec.get("ai_match", 0)
    return (
        '<div class="reco-grid-card">'
        '<div class="reco-grid-cover-wrap">'
        f'<img class="reco-grid-cover" src="{cover}" onerror="this.style.visibility=\'hidden\'" />'
        f'<div class="reco-grid-match">{match}% Match</div>'
        "</div>"
        f'<div class="reco-grid-title" title="{title}">{title}</div>'
        f'<div class="reco-grid-author">{author}</div>'
        "</div>"
    )


def _render_grid(recs: list, profile: dict) -> None:
    for row_start in range(0, len(recs), GRID_COLUMNS):
        row = recs[row_start:row_start + GRID_COLUMNS]
        cols = st.columns(GRID_COLUMNS)
        for col, rec in zip(cols, row):
            with col:
                st.markdown(_grid_card_html(rec), unsafe_allow_html=True)
                if st.button("View", key=f"grid_view_{rec['google_id']}", width="stretch"):
                    _open_book_popup(rec, profile)


def _current_filters() -> dict:
    return {
        "genres": st.session_state.get("reco_filter_genres", []),
        "moods": st.session_state.get("reco_filter_moods", []),
        "themes": st.session_state.get("reco_filter_themes", []),
    }


def _render_filter_panel() -> None:
    with st.container(border=True):
        st.markdown('<div class="reco-panel-title">Refine Recommendations</div>', unsafe_allow_html=True)
        st.multiselect("Genre", recommendation_engine.FILTER_GENRE_OPTIONS, key="reco_filter_genres")
        st.multiselect("Mood", recommendation_engine.FILTER_MOOD_OPTIONS, key="reco_filter_moods")
        st.multiselect("Theme", recommendation_engine.FILTER_THEME_OPTIONS, key="reco_filter_themes")
        if st.button("Apply Filters", key="reco_apply_filters", width="stretch"):
            filters = _current_filters()
            batch = st.session_state.get("recs_batch", [])
            profile = st.session_state.get("recs_profile", {})
            # Always source fresh candidates for the selected filters (not just
            # when the cached batch comes up short) — the batch was built from
            # the quiz/DNA profile alone and can easily contain zero books in a
            # newly selected genre, so merely re-scoring it can't surface one.
            # Excludes every book already shown this session (across Google
            # Books, Open Library, and Gutendex) so re-applying filters keeps
            # surfacing genuinely new books instead of the same popular ones.
            if any(filters.values()):
                seen_ids = st.session_state.get("reco_seen_ids", set())
                with st.spinner("Finding books that match your filters..."):
                    extra = recommendation_engine.source_filter_candidates(
                        batch, profile, filters, needed=GRID_TARGET_COUNT, exclude_ids=seen_ids
                    )
                if extra:
                    st.session_state["recs_batch"] = batch + extra
                    _track_seen(extra)
                else:
                    st.toast("Couldn't find more new books for this filter combination right now — try again shortly.")
            st.rerun()


@st.cache_data(show_spinner=False, ttl=300)
def _search_books_cached(query: str) -> list:
    return book_search.search_books(query, max_results=12)


def _render_search_bar() -> None:
    """Search finds books -- it never feeds the recommendation pipeline
    (that stays local-DB-driven, see logic/recommendation_engine.py).
    Reuses the existing, unmodified book-detail popup for results."""
    query = st.text_input(
        "Search", key="reco_search_query", label_visibility="collapsed",
        placeholder="🔍 Search for any book...",
    )
    if not query or len(query.strip()) < 2:
        return
    with st.spinner("Searching..."):
        results = _search_books_cached(query.strip())
    error = book_search.get_last_error() if not results else None
    if error:
        st.error(error)
    elif not results:
        st.caption("No results — try a different search.")
        return
    else:
        cols = st.columns(6)
        for i, r in enumerate(results[:6]):
            with cols[i % 6]:
                cover = html_lib.escape(cover_cache.get_cover_data_uri(r))
                st.markdown(
                    f'<img src="{cover}" style="width:100%;border-radius:8px;margin-bottom:4px;" '
                    f'onerror="this.style.visibility=\'hidden\'"/>',
                    unsafe_allow_html=True,
                )
                st.caption(r["title"][:32])
                if st.button("View", key=f"search_view_{r['google_id']}", width="stretch"):
                    profile = st.session_state.get("recs_profile") or taste_profile.build_user_profile()
                    _open_book_popup(r, profile)
    st.divider()


st.markdown('<div class="reco-header-title">✨ Recommendations</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="reco-header-sub">Books selected especially for your reading taste.</div>',
    unsafe_allow_html=True,
)
_render_search_bar()

if not recommendation_engine.is_configured():
    st.warning(
        "No OpenRouter API key found — add `OPENROUTER_API_KEY` to your `.env` file to generate "
        "personalized recommendations (enrichment now runs on OpenRouter)."
    )
else:
    current_fp = recommendation_engine.compute_fingerprint()

    if "recs_batch" not in st.session_state:
        with st.spinner("Generating your personalised recommendations..."):
            batch, error = recommendation_engine.get_recommendations(force_refresh=False)
        st.session_state["recs_batch"] = batch
        st.session_state["recs_fingerprint"] = current_fp
        st.session_state["recs_error"] = error
        st.session_state["recs_profile"] = taste_profile.build_user_profile()
        _track_seen(batch)

    stale = current_fp != st.session_state.get("recs_fingerprint")

    refresh_clicked = st.button("🔄 Refresh Recommendations")
    if refresh_clicked:
        # Tell Groq what's already been shown so a manual refresh doesn't just
        # hand back the same "safe" popular picks it gravitates to by default.
        avoid_titles = st.session_state.get("reco_seen_titles", [])
        with st.spinner("Generating your personalised recommendations..."):
            new_batch, error = recommendation_engine.get_recommendations(force_refresh=True, avoid_titles=avoid_titles)
        st.session_state["recs_batch"] = new_batch
        st.session_state["recs_fingerprint"] = recommendation_engine.compute_fingerprint()
        st.session_state["recs_error"] = error
        st.session_state["reco_hidden_ids"] = set()
        _track_seen(new_batch)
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
        _track_seen(batch)

    if not batch:
        st.info("Still working on your recommendations — click Refresh in a moment.")
    else:
        profile = st.session_state.get("recs_profile", {})
        hidden = st.session_state.get("reco_hidden_ids", set())

        main_col, side_col = st.columns([7, 3], gap="large")

        with side_col:
            _render_filter_panel()

        with main_col:
            visible_batch = [r for r in st.session_state.get("recs_batch", []) if r["google_id"] not in hidden]
            filters = _current_filters()
            ranked = recommendation_engine.rank_with_filters(visible_batch, profile, filters, target_count=GRID_TARGET_COUNT)

            if not ranked:
                st.info("No books match your filters yet — try adjusting your selections and applying again.")
            else:
                with st.spinner("Loading covers...", show_time=False):
                    cover_cache.warm_covers(ranked)
                hero, grid = ranked[0], ranked[1:GRID_TARGET_COUNT]
                _render_hero(hero, profile)
                if grid:
                    _render_grid(grid, profile)
