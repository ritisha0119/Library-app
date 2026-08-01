import os

import streamlit as st

try:
    for _key, _value in st.secrets.items():
        os.environ.setdefault(_key, str(_value))
except Exception:
    pass

from logic import onboarding, storage


def home_page():
    st.title("📚 LoreQ AI")
    st.caption("Where Every Book Finds Its Reader")

    profile = storage.load_profile()
    dna = profile["reading_dna"]
    st.subheader("Your Reading DNA")

    col1, col2, col3 = st.columns(3)
    col1.metric("Reader Type", dna.get("reader_type") or "—")
    col2.metric("Preferred Pace", dna.get("preferred_pace") or "—")
    col3.metric("Emotional Depth", dna.get("emotional_depth") or "—")

    genres_text = ", ".join(dna.get("primary_genres", [])) or "—"
    themes_text = ", ".join(dna.get("favorite_themes", [])) or "—"
    st.write(f"**Primary Genres:** {genres_text}")
    st.write(f"**Favorite Themes:** {themes_text}")

    books = storage.load_books()
    st.divider()
    c1, c2, c3 = st.columns(3)
    c1.metric("Books in Library", len(books))
    c2.metric("Currently Reading", len([b for b in books if b["status"] == "currently_reading"]))
    c3.metric("Books Read", len([b for b in books if b["status"] == "read"]))

    st.divider()
    st.markdown(
        """
Use the sidebar to explore:
- ✨ **Recommendations** — an AI-picked feed of books chosen for your reading taste
- 📚 **Library** — search, add, rate and organize your books
- 📸 **Scanner** — scan a bookshelf photo to bulk-add books (experimental)
- 💬 **Companion** — chat with your AI Reading Companion
- 📊 **Reading Journey** — your current goal, streak, reflections and milestones
- 🎧 **LQMusic** — AI-picked listening moods with one-click Spotify & YouTube searches
"""
    )


profile = storage.load_profile()
onboarding_active = not profile.get("quiz_complete")

st.set_page_config(
    page_title="LoreQ AI",
    page_icon="📚",
    layout="centered" if onboarding_active else "wide",
    initial_sidebar_state="collapsed" if onboarding_active else "expanded",
)

if onboarding_active:
    st.navigation([st.Page(onboarding.run_onboarding, title="Onboarding")], position="hidden").run()
else:
    st.navigation([
        st.Page(home_page, title="Home", icon="🏠", default=True),
        st.Page("pages/0_Recommendations.py", title="Recommendations", icon="✨"),
        st.Page("pages/2_Library.py", title="Library", icon="📚"),
        st.Page("pages/3_Scanner.py", title="Scanner", icon="📸"),
        st.Page("pages/4_Companion.py", title="Companion", icon="💬"),
        st.Page("pages/5_Dashboard.py", title="Reading Journey", icon="📊"),
        st.Page("pages/6_LQMusic.py", title="LQMusic", icon="🎧"),
        st.Page("pages/7_Reading_Journal.py", title="Reading Journal", icon="📔", visibility="hidden"),
    ]).run()
