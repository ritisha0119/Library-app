import streamlit as st

from logic import quiz, storage

st.set_page_config(page_title="Reader Quiz - LoreQ AI", page_icon="🧬")
st.title("🧬 Reader Preference Quiz")
st.caption("A few quick questions to build your Reading DNA.")

profile = storage.load_profile()
answers = {}

with st.form("quiz_form"):
    for q in quiz.QUESTIONS:
        if q["type"] == "multiselect":
            answers[q["key"]] = st.multiselect(
                q["question"], q["options"], max_selections=q.get("max_choices")
            )
        else:
            answers[q["key"]] = st.radio(q["question"], q["options"])
    submitted = st.form_submit_button("Generate my Reading DNA")

if submitted:
    if not answers.get("genres"):
        st.error("Please pick at least one genre.")
    else:
        dna = quiz.build_reading_dna(answers)
        profile["quiz_answers"] = answers
        profile["reading_dna"] = dna
        profile["quiz_complete"] = True
        storage.save_profile(profile)

        st.success("Your Reading DNA has been generated!")
        st.subheader("Your Reading DNA")
        st.write(f"**Reader Type:** {dna['reader_type']}")
        st.write(f"**Primary Genres:** {', '.join(dna['primary_genres'])}")
        st.write(f"**Preferred Pace:** {dna['preferred_pace']}")
        st.write(f"**Emotional Depth:** {dna['emotional_depth']}")
        st.write(f"**Book Length:** {dna['book_length']}")
        st.write(f"**Favorite Themes:** {', '.join(dna['favorite_themes'])}")

        st.page_link("app.py", label="⬅ Back to Home")
