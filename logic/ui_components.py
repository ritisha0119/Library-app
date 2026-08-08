"""Shared search bar + book-card rendering, used by both the Recommendations
page and the Home page so there is exactly one search implementation and one
visual card style across the app (per the "reuse, don't recreate" design
requirement) -- not two similar-looking copies that could drift apart.

Extracted verbatim (behavior-preserving) from pages/0_Recommendations.py:
search_books_cached, popup_meta_items, open_book_popup, action_controls,
why_reasons, and the .reco-grid-*/.reco-popup-* CSS. Recommendations-specific
behavior ("More Like This", session-state hidden-id tracking) is kept intact
inside action_controls/open_book_popup via optional callback parameters that
only the Recommendations page passes in -- Home never triggers that branch,
since a book already in the library isn't a "recommendation candidate" to
hide/dislike/expand on.
"""

import html as html_lib

import streamlit as st

from logic import book_search, chatbot, cover_cache, dislikes, library, recommendation_engine, theme

_css_injected_key = "_ui_components_css_injected"


def _css() -> str:
    """Built fresh per call (not a module-level constant) so it always
    reflects the current theme/accent -- cheap, pure string formatting."""
    p = theme.get_palette()
    accent_glow_14 = theme.accent_rgba(0.14, p)
    accent_glow_28 = theme.accent_rgba(0.28, p)
    return f"""
<style>
.reco-grid-card {{
    font-family: 'Inter', sans-serif;
    background: {p['CARD']};
    border: 1px solid {p['CARD2']};
    border-radius: 14px;
    padding: 10px;
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}}
.reco-grid-card:hover {{
    transform: translateY(-4px);
    box-shadow: 0 12px 24px {accent_glow_28};
}}
.reco-grid-cover-wrap {{ position: relative; margin-bottom: 8px; }}
.reco-grid-cover {{
    width: 100%;
    height: 200px;
    border-radius: 10px;
    object-fit: cover;
    background: {p['CARD2']};
    animation: reco-fade-in 400ms ease;
}}
@keyframes reco-fade-in {{
    from {{ opacity: 0; }}
    to {{ opacity: 1; }}
}}
.reco-grid-match {{
    position: absolute;
    top: 8px;
    right: 8px;
    background: {p['ACCENT']};
    color: {p['TEXT']};
    font-weight: 700;
    font-size: 0.7rem;
    padding: 3px 8px;
    border-radius: 8px;
}}
.reco-grid-title {{
    color: {p['TEXT']};
    font-weight: 700;
    font-size: 0.9rem;
    margin-bottom: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.reco-grid-author {{
    color: {p['TEXT_SOFT']};
    font-size: 0.78rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.reco-grid-sub {{
    color: {p['TEXT_SOFT']};
    font-size: 0.74rem;
    margin-top: 2px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.reco-popup-meta {{
    display: flex;
    flex-wrap: wrap;
    gap: 6px 10px;
    margin-bottom: 12px;
}}
.reco-popup-meta-item {{
    color: {p['ACCENT2']};
    background: {accent_glow_14};
    border-radius: 999px;
    padding: 3px 10px;
    font-size: 0.72rem;
    font-weight: 600;
}}
.reco-popup-blurb {{
    color: {p['TEXT_SOFT']};
    font-size: 0.88rem;
    line-height: 1.5;
    margin-bottom: 10px;
}}
.reco-popup-blurb-source {{
    color: {p['TEXT_SOFT']};
    font-size: 0.68rem;
    font-style: italic;
    margin-bottom: 10px;
}}
.reco-popup-why {{
    color: {p['TEXT_SOFT']};
    font-size: 0.8rem;
    line-height: 1.6;
    margin-bottom: 14px;
}}
div[data-testid="stDialog"] {{
    animation: reco-pop-in 180ms ease;
}}
@keyframes reco-pop-in {{
    from {{ opacity: 0; transform: scale(0.94); }}
    to {{ opacity: 1; transform: scale(1); }}
}}
</style>
"""


def inject_css() -> None:
    """Idempotent per theme/accent combo -- safe to call from every page
    that uses these components without duplicating the <style> block on
    each rerun, but still re-injects the moment the user changes theme or
    accent on Settings and navigates back (a plain once-per-session guard
    would otherwise leave this page stuck on whatever was active on first
    visit until a hard refresh)."""
    settings = theme.get_settings()
    fingerprint = f"{settings['theme_mode']}:{settings['accent']}"
    if st.session_state.get(_css_injected_key) != fingerprint:
        st.markdown(_css(), unsafe_allow_html=True)
        st.session_state[_css_injected_key] = fingerprint


@st.cache_data(show_spinner=False, ttl=300)
def search_books_cached(query: str) -> list:
    return book_search.search_books(query, max_results=12)


def why_reasons(rec: dict, profile: dict) -> list:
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


def popup_meta_items(rec: dict) -> list:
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


def action_controls(
    rec: dict, key_prefix: str, hidden_ids_key: str = "reco_hidden_ids",
    add_label: str = "💜 Add to Wishlist",
) -> None:
    """Add to Wishlist / Share / More row, used on Recommendations' hero card
    and inside open_book_popup. `add_label` lets a caller relabel the add
    action for context."""
    already_owned = library.is_in_library(rec["title"], rec["author"])

    cols = st.columns(3)
    with cols[0]:
        if already_owned:
            st.button("✓ In Library", key=f"{key_prefix}_add", disabled=True, width="stretch")
        elif st.button(add_label, key=f"{key_prefix}_add", width="stretch"):
            library.add_book(rec, status="want_to_read")
            st.toast(f"Added \"{rec['title']}\" to your wishlist!")
            st.rerun()
    with cols[1]:
        with st.popover("🔗", help="Share", use_container_width=False):
            link = rec.get("preview_link")
            if link:
                st.caption("Copy this link to share:")
                st.code(link, language=None)
            else:
                st.caption("No shareable link available for this book.")
    with cols[2]:
        with st.popover("⋯", help="More", use_container_width=False):
            if st.button("💬 Ask about this book", key=f"{key_prefix}_ask"):
                st.session_state["companion_context"] = {"current_book": chatbot.build_companion_context(rec)}
                st.switch_page("pages/4_Companion.py")
            if already_owned:
                st.button("✓ In Library", key=f"{key_prefix}_add2", disabled=True)
            elif st.button("📚 Add to Library", key=f"{key_prefix}_add2"):
                library.add_book(rec, status="read")
                st.toast(f"Added \"{rec['title']}\" to your library!")
                st.rerun()
            if st.button("Not Interested", key=f"{key_prefix}_ni"):
                dislikes.add_dislike(rec)
                st.session_state.setdefault(hidden_ids_key, set()).add(rec["google_id"])
                st.rerun()


def open_book_popup(rec: dict, profile: dict, add_label: str = "💜 Add to Wishlist") -> None:
    @st.dialog(rec.get("title", "Book Details"))
    def _dialog():
        meta_html = "".join(f'<span class="reco-popup-meta-item">{item}</span>' for item in popup_meta_items(rec))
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

        why = why_reasons(rec, profile)
        why_html = "<br>".join(f"✔ {html_lib.escape(w)}" for w in why)
        st.markdown(
            f'<div class="reco-popup-why">Why LoreQ recommends this:<br>{why_html}</div>',
            unsafe_allow_html=True,
        )

        action_controls(rec, key_prefix=f"popup_{rec['google_id']}", add_label=add_label)

    _dialog()


def book_card_html(book: dict, badge: str | None = None, subtitle: str | None = None) -> str:
    """The one card visual -- cover, title, author, optional top-right badge
    (Recommendations' AI Match %), optional subtitle line (rating/genre on
    Home's search results and library grid). Any interactive controls
    (View / Add / status buttons) render as real Streamlit widgets beneath
    this, by the caller -- kept out of this HTML since button behavior
    differs per context."""
    title = html_lib.escape(book.get("title", "Untitled"))
    author = html_lib.escape(book.get("author", "Unknown"))
    cover = html_lib.escape(cover_cache.get_cover_data_uri(book))
    badge_html = f'<div class="reco-grid-match">{html_lib.escape(badge)}</div>' if badge else ""
    subtitle_html = f'<div class="reco-grid-sub">{html_lib.escape(subtitle)}</div>' if subtitle else ""
    return (
        '<div class="reco-grid-card">'
        '<div class="reco-grid-cover-wrap">'
        f'<img class="reco-grid-cover" src="{cover}" onerror="this.style.visibility=\'hidden\'" />'
        f"{badge_html}"
        "</div>"
        f'<div class="reco-grid-title" title="{title}">{title}</div>'
        f'<div class="reco-grid-author">{author}</div>'
        f"{subtitle_html}"
        "</div>"
    )


def _search_result_subtitle(r: dict) -> str:
    parts = []
    rating = r.get("average_rating")
    if rating:
        parts.append(f"★ {rating:.1f}")
    genres = r.get("genre") or []
    if isinstance(genres, str):
        genres = [genres]
    if genres:
        parts.append(genres[0])
    return " · ".join(parts)


def _render_minimal_result_card(r: dict, key_prefix: str, profile: dict | None) -> None:
    """Recommendations' original search-result card: cover + truncated title
    + a "View" button that opens the full popup. Pixel-identical to the
    pre-extraction behavior."""
    cover = html_lib.escape(cover_cache.get_cover_data_uri(r))
    st.markdown(
        f'<img src="{cover}" style="width:100%;border-radius:8px;margin-bottom:4px;" '
        f'onerror="this.style.visibility=\'hidden\'"/>',
        unsafe_allow_html=True,
    )
    st.caption(r["title"][:32])
    if st.button("View", key=f"{key_prefix}_search_view_{r['google_id']}", width="stretch"):
        open_book_popup(r, profile or {})


def _render_inline_add_card(r: dict, key_prefix: str) -> None:
    """Home's search-result card: same visual as a library/recommendation
    card (via book_card_html), plus an instant Add-to-Library action with a
    success toast -- no popup detour."""
    st.markdown(book_card_html(r, subtitle=_search_result_subtitle(r)), unsafe_allow_html=True)
    already_owned = library.is_in_library(r["title"], r["author"])
    if already_owned:
        st.button("✓ In Library", key=f"{key_prefix}_sr_{r['google_id']}", disabled=True, width="stretch")
    elif st.button("+ Add to Library", key=f"{key_prefix}_sr_{r['google_id']}", width="stretch"):
        library.add_book(r, status="read")
        st.toast(f"Added \"{r['title']}\" to your library!")
        st.rerun()


def render_search_bar(key_prefix: str, mode: str = "popup", profile: dict | None = None) -> None:
    """The one search implementation, reused by Recommendations and Home.

    mode="popup": Recommendations' existing minimal card (cover + truncated
      title + View -> open_book_popup), unchanged from before extraction.
    mode="inline_add": Home's richer card (cover, title, author, rating,
      genre, instant "+ Add to Library" with toast, no dialog).

    Both modes call the exact same search_books_cached / book_search.search_books
    path -- only the per-card render differs. `key_prefix` namespaces the
    text-input widget key so Home and Recommendations (which share one
    session_state under st.navigation) never collide.
    """
    query = st.text_input(
        "Search", key=f"{key_prefix}_search_query", label_visibility="collapsed",
        placeholder="🔍 Search for any book...",
    )
    if not query or len(query.strip()) < 2:
        return
    with st.spinner("Searching..."):
        results = search_books_cached(query.strip())
    error = book_search.get_last_error() if not results else None
    if error:
        st.error(error)
        return
    if not results:
        st.caption("No results — try a different search.")
        return

    cols = st.columns(6)
    for i, r in enumerate(results[:6]):
        with cols[i % 6]:
            if mode == "popup":
                _render_minimal_result_card(r, key_prefix, profile)
            else:
                _render_inline_add_card(r, key_prefix)
    st.divider()
