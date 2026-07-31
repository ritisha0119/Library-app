import streamlit as st

from logic import storage

st.set_page_config(page_title="LoreQ AI", page_icon="📚", layout="wide")

st.title("📚 LoreQ AI")
st.caption("Where Every Book Finds Its Reader")

profile = storage.load_profile()

if not profile.get("quiz_complete"):
    st.info(
        "👋 New here? Take the 4-question Reader Preference Quiz to unlock your "
        "Reading DNA and personalized recommendations."
    )
    st.page_link("pages/1_Quiz.py", label="Take the Quiz", icon="🧬")
else:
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

    st.page_link("pages/1_Quiz.py", label="Retake the quiz", icon="🧬")

st.divider()
st.markdown(
    """
Use the sidebar to explore:
- ✨ **Recommendations** — an AI-picked feed of books chosen for your reading taste
- 🧬 **Quiz** — (re)take your Reading DNA quiz
- 📚 **Library** — search, add, rate and organize your books
- 📸 **Scanner** — scan a bookshelf photo to bulk-add books (experimental)
- 💬 **Companion** — chat with your AI Reading Companion
- 📊 **Dashboard** — track reading progress, streaks and goals
- 🎧 **LQMusic** — AI-picked listening moods with one-click Spotify & YouTube searches
"""
)
