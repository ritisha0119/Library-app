import html as html_lib

import streamlit as st

from logic import music_links, music_moods, official_playlists, saved_moods, storage

st.set_page_config(page_title="LQMusic - LoreQ AI", page_icon="🎧", layout="wide")
st.title("🎧 LQMusic")
st.caption(
    "AI-picked listening moods for every book, with one-click Spotify and YouTube "
    "searches. No login, no Spotify account, no API keys required."
)

GRADIENTS = [
    ("#1DB954", "#191414"),
    ("#8E2DE2", "#4A00E0"),
    ("#F953C6", "#B91D73"),
    ("#00C9FF", "#2E7D32"),
    ("#FC5C7D", "#6A82FB"),
    ("#F7971E", "#8D6708"),
    ("#485563", "#0F2027"),
    ("#B24592", "#6A1B4D"),
]

CARD_CSS = """
<style>
.lq-gallery-wrap {
    background: #0c0c0c;
    border-radius: 20px;
    padding: 16px 12px;
    margin-bottom: 4px;
}
.lq-scroll-row {
    display: flex;
    gap: 16px;
    overflow-x: auto;
    padding: 4px 2px 14px 2px;
    scrollbar-width: thin;
}
.lq-card {
    flex: 0 0 220px;
    background: #181818;
    border-radius: 16px;
    padding: 14px;
    transition: transform 0.25s ease, box-shadow 0.25s ease, background 0.25s ease;
}
.lq-card:hover {
    background: #282828;
    transform: translateY(-6px);
    box-shadow: 0 14px 26px rgba(0, 0, 0, 0.45);
}
.lq-cover {
    width: 100%;
    height: 180px;
    border-radius: 12px;
    display: flex;
    align-items: center;
    justify-content: center;
    margin-bottom: 12px;
    box-shadow: 0 6px 14px rgba(0, 0, 0, 0.35);
}
.lq-emoji {
    font-size: 60px;
    filter: drop-shadow(0 2px 6px rgba(0, 0, 0, 0.35));
}
.lq-title {
    color: #FFFFFF;
    font-weight: 700;
    font-size: 1rem;
    margin-bottom: 4px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.lq-desc {
    color: #B3B3B3;
    font-size: 0.82rem;
    line-height: 1.35;
    min-height: 2.6em;
}
.lq-official-hero {
    background: linear-gradient(135deg, #1DB954, #0f2e1b);
    border-radius: 18px;
    padding: 22px 26px;
    margin-bottom: 4px;
}
.lq-official-badge {
    display: inline-block;
    background: #000000;
    color: #1DB954;
    font-weight: 800;
    font-size: 0.8rem;
    padding: 5px 14px;
    border-radius: 999px;
    margin-bottom: 12px;
    letter-spacing: 0.4px;
}
.lq-official-title {
    color: #FFFFFF;
    font-weight: 800;
    font-size: 1.3rem;
    margin-bottom: 4px;
}
.lq-official-desc {
    color: #E7F7EC;
    font-size: 0.9rem;
}
</style>
"""
st.markdown(CARD_CSS, unsafe_allow_html=True)


def _gradient_for(label: str):
    idx = sum(ord(c) for c in label) % len(GRADIENTS)
    return GRADIENTS[idx]


def _split_label(label: str):
    parts = (label or "🎵 Untitled Mood").split(" ", 1)
    return (parts[0], parts[1]) if len(parts) == 2 else ("🎵", parts[0])


def _mood_card_html(mood: dict) -> str:
    emoji, name = _split_label(mood.get("label", ""))
    c1, c2 = _gradient_for(mood.get("label", ""))
    description = html_lib.escape(mood.get("description", ""))
    name = html_lib.escape(name)
    return f"""
    <div class="lq-card">
        <div class="lq-cover" style="background: linear-gradient(135deg, {c1}, {c2});">
            <span class="lq-emoji">{emoji}</span>
        </div>
        <div class="lq-title" title="{name}">{name}</div>
        <div class="lq-desc">{description}</div>
    </div>
    """


def _render_gallery(moods: list) -> None:
    st.markdown(
        '<div class="lq-gallery-wrap"><div class="lq-scroll-row">'
        + "".join(_mood_card_html(m) for m in moods)
        + "</div></div>",
        unsafe_allow_html=True,
    )


def _mood_controls(book: dict, mood: dict, key_prefix: str) -> None:
    primary_term = mood["search_terms"][0]
    spotify_url = music_links.spotify_search_url(primary_term)
    youtube_url = music_links.youtube_search_url(primary_term)

    st.markdown(f"**{mood['label']}**")
    st.caption(mood.get("description", ""))

    cols = st.columns(4)
    cols[0].link_button("🎧 Spotify", spotify_url, width="stretch")
    cols[1].link_button("▶ YouTube", youtube_url, width="stretch")

    if cols[2].button("🔄 Again", key=f"{key_prefix}_again", width="stretch"):
        result = st.session_state.get("lqmusic")
        if result:
            existing_labels = [m["label"] for m in result["moods"]]
            with st.spinner("Thinking of a new mood..."):
                new_mood = music_moods.regenerate_one_mood(book, existing_labels)
            if new_mood:
                idx = int(key_prefix.split("_")[1])
                result["moods"][idx] = new_mood
                st.rerun()
            else:
                st.warning("Couldn't come up with a new mood — try again in a moment.")

    if cols[3].button("💾 Save", key=f"{key_prefix}_save", width="stretch"):
        saved_moods.save_mood(book["title"], mood, spotify_url, youtube_url)
        st.success(f"Saved '{mood['label']}'!")

    with st.expander(f"🔑 Copy search keywords — {mood['label']}"):
        st.code("\n".join(mood["search_terms"]))


with st.expander("⭐ My Saved Moods"):
    saved = saved_moods.list_saved()
    if not saved:
        st.caption("Nothing saved yet — hit 💾 Save on any mood card below.")
    for entry in saved:
        star = "⭐" if entry.get("favorite") else "☆"
        st.markdown(f"**{entry['label']}** — _{entry['book_title']}_")
        st.caption(entry.get("description", ""))
        c1, c2, c3, c4 = st.columns(4)
        c1.link_button("🎧 Spotify", entry["spotify_url"], width="stretch")
        c2.link_button("▶ YouTube", entry["youtube_url"], width="stretch")
        if c3.button(f"{star} Favorite", key=f"fav_{entry['id']}", width="stretch"):
            saved_moods.toggle_favorite(entry["id"])
            st.rerun()
        if c4.button("🗑 Remove", key=f"rm_{entry['id']}", width="stretch"):
            saved_moods.remove_saved(entry["id"])
            st.rerun()
        st.divider()

if not music_moods.is_configured():
    st.warning(
        "No Groq API key found — AI mood generation needs `GROQ_API_KEY` in your "
        "`.env` file. The official-playlist database still works without it."
    )

books = storage.load_books()
if not books:
    st.info("Your library is empty. Add some books first on the Library page.")
    st.page_link("pages/2_Library.py", label="Go to Library", icon="📚")
else:
    options = {f"{b['title']} — {b['author']}": b for b in books}
    choice = st.selectbox("Pick a book", list(options.keys()))
    selected_book = options[choice]

    col_a, col_b = st.columns(2)
    generate_clicked = col_a.button("🎧 Generate LQMusic", type="primary")
    regenerate_clicked = col_b.button("🎲 Generate New Moods")

    if generate_clicked or regenerate_clicked:
        official = official_playlists.find_official_playlist(selected_book["title"])
        moods = []
        if not official:
            if music_moods.is_configured():
                with st.spinner("Dreaming up listening moods..."):
                    moods = music_moods.generate_moods(
                        selected_book, count=5, fresh=regenerate_clicked
                    )
                if not moods:
                    st.warning("Couldn't generate moods for this book — try again in a moment.")
            else:
                st.error("Add `GROQ_API_KEY` to `.env` to generate AI moods for this book.")

        st.session_state["lqmusic"] = {
            "book_id": selected_book["id"],
            "official": official,
            "moods": moods,
        }

    result = st.session_state.get("lqmusic")
    if result and result["book_id"] == selected_book["id"]:
        if result["official"]:
            official = result["official"]
            emoji, name = _split_label("⭐ " + selected_book["title"])
            st.markdown(
                f"""
                <div class="lq-official-hero">
                    <div class="lq-official-badge">⭐ OFFICIAL PLAYLIST</div>
                    <div class="lq-official-title">{html_lib.escape(selected_book['title'])}</div>
                    <div class="lq-official-desc">{html_lib.escape(official.get('description', 'Official playlist mentioned by the author.'))}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            c1, c2, c3 = st.columns(3)
            c1.link_button("🎧 Open in Spotify", official["spotify"], width="stretch")
            c2.link_button("▶ Open in YouTube", official["youtube"], width="stretch")
            if c3.button("💾 Save", key="official_save", width="stretch"):
                saved_moods.save_mood(
                    selected_book["title"],
                    {"label": "⭐ Official Playlist", "description": official.get("description", "")},
                    official["spotify"],
                    official["youtube"],
                )
                st.success("Saved!")
            st.caption(
                "This book has a verified official playlist, so AI-generated moods are "
                "skipped for it — official picks always come first."
            )
        elif result["moods"]:
            _render_gallery(result["moods"])
            st.divider()
            for i, mood in enumerate(result["moods"]):
                _mood_controls(selected_book, mood, key_prefix=f"mood_{i}")
                st.divider()
        else:
            st.info("No moods generated yet for this book — click Generate LQMusic above.")
