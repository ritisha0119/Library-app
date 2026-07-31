import streamlit as st
from PIL import Image

from logic import book_api, book_identifier, book_matcher, library, scanner

st.set_page_config(page_title="Bookshelf Scanner - LoreQ AI", page_icon="📸")
st.title("📸 AI Bookshelf Scanner")
st.caption(
    "Upload a photo of your bookshelf. OCR text from spines is often messy, so an AI "
    "step reads it the way a human would — correcting mistakes and recognizing famous "
    "authors/titles — before we search Google Books for real matches."
)

if not scanner.is_available():
    st.error(
        "Tesseract OCR engine wasn't found on this machine. Reinstall it, or add books "
        "manually from the Library page instead."
    )

ai_ready = book_identifier.is_configured()
if not ai_ready:
    st.warning(
        "No Groq API key found — falling back to basic OCR text search, which handles "
        "misspellings much worse. Add `GROQ_API_KEY` to your `.env` file to enable "
        "AI-powered book identification."
    )

uploaded = st.file_uploader("Upload a bookshelf photo", type=["png", "jpg", "jpeg"])

if uploaded:
    image = Image.open(uploaded)
    st.image(image, caption="Uploaded photo", width=400)

    if st.button("Scan for books"):
        with st.spinner("Reading spines..."):
            raw_text = scanner.extract_raw_text(image)
        st.session_state["scan_raw_text"] = raw_text

        if not raw_text.strip():
            st.warning(
                "Couldn't read any text from this photo. Try a clearer, closer, "
                "well-lit photo, or add books manually from the Library page."
            )
            st.session_state.pop("scan_results", None)
        else:
            if ai_ready:
                with st.spinner("Identifying books with AI..."):
                    candidates = book_identifier.identify_books(raw_text)
            else:
                candidates = [
                    {"title": line, "author": "", "confidence": 0.5}
                    for line in scanner.extract_text_guesses(image)
                ]

            if not candidates:
                st.warning(
                    "Couldn't confidently identify any real books from this photo's "
                    "text. Try a clearer photo, or add books manually."
                )
                st.session_state.pop("scan_results", None)
            else:
                results = []
                with st.spinner("Searching Google Books..."):
                    for cand in candidates:
                        matches = book_matcher.find_matches(
                            cand["title"], cand["author"], limit=5
                        )
                        results.append({"candidate": cand, "matches": matches})
                st.session_state["scan_results"] = results

if "scan_raw_text" in st.session_state:
    with st.expander("Show raw OCR text"):
        st.text(st.session_state["scan_raw_text"])

if st.session_state.get("scan_results"):
    st.subheader("Detected Books")
    st.caption("Confirm the right match before it's added — always double-check.")

    for i, item in enumerate(st.session_state["scan_results"]):
        cand, matches = item["candidate"], item["matches"]
        title, author, confidence = cand["title"], cand["author"], cand["confidence"]
        header = title + (f" — {author}" if author else "")

        if confidence < 0.7:
            st.markdown(f"**Did you mean:** _{header}_?")
        else:
            st.markdown(f"**Detected:** {header}")
        st.caption(f"AI confidence: {confidence:.0%}")

        if not matches:
            error = book_api.get_last_error()
            if error:
                st.error(error)
            else:
                st.caption(
                    "No confident matches found for this one — it may not be a real, "
                    "findable book, or the photo was too unclear. Add it manually if "
                    "you're sure it's right."
                )
            st.divider()
            continue

        for m, similarity in matches:
            cols = st.columns([1, 4, 2])
            with cols[0]:
                if m["cover_url"]:
                    st.image(m["cover_url"], width=70)
            with cols[1]:
                st.write(f"**{m['title']}**")
                st.caption(m["author"])
                st.caption(f"Similarity: {similarity:.0%}")
            with cols[2]:
                if st.button("Confirm & Add", key=f"scan_add_{i}_{m['google_id']}"):
                    _, created = library.add_book(m, status="want_to_read")
                    if created:
                        st.success(f"Added '{m['title']}'")
                    else:
                        st.info(f"'{m['title']}' already in library")
        st.divider()
