import streamlit as st

from logic import book_api, library, storage

st.set_page_config(page_title="Library - LoreQ AI", page_icon="📚", layout="wide")
st.title("📚 Your Library")

tab_search, tab_manual, tab_browse = st.tabs(
    ["🔍 Search & Add", "✍️ Add Manually", "📖 My Books"]
)

with tab_search:
    query = st.text_input("Search for a book by title or author")
    if query:
        results = book_api.search_books(query)
        if not results:
            error = book_api.get_last_error()
            if error:
                st.error(error)
            else:
                st.warning("No results found. Try a different search, or add the book manually.")
        for r in results:
            cols = st.columns([1, 4, 2])
            with cols[0]:
                if r["cover_url"]:
                    st.image(r["cover_url"], width=80)
            with cols[1]:
                st.write(f"**{r['title']}**")
                st.caption(r["author"])
                if r["genre"]:
                    st.caption(", ".join(r["genre"]))
            with cols[2]:
                status = st.selectbox(
                    "Add as", library.STATUSES, key=f"status_{r['google_id']}",
                    format_func=lambda s: s.replace("_", " ").title(),
                )
                if st.button("Add to Library", key=f"add_{r['google_id']}"):
                    _, created = library.add_book(r, status=status)
                    if created:
                        st.success(f"Added '{r['title']}' to your library!")
                    else:
                        st.info(f"'{r['title']}' is already in your library.")

with tab_manual:
    with st.form("manual_add"):
        title = st.text_input("Title")
        author = st.text_input("Author")
        genre = st.text_input("Genre (comma-separated)")
        total_pages = st.number_input("Total pages", min_value=0, step=1)
        status = st.selectbox(
            "Status", library.STATUSES, format_func=lambda s: s.replace("_", " ").title()
        )
        manual_submitted = st.form_submit_button("Add Book")

    if manual_submitted:
        if not title:
            st.error("Title is required.")
        else:
            book_data = {
                "title": title,
                "author": author or "Unknown",
                "genre": [g.strip() for g in genre.split(",") if g.strip()],
                "page_count": int(total_pages),
            }
            _, created = library.add_book(book_data, status=status)
            if created:
                st.success(f"Added '{title}' to your library!")
            else:
                st.info(f"'{title}' is already in your library.")

with tab_browse:
    books = storage.load_books()
    if not books:
        st.info("Your library is empty. Search for books or add one manually above.")

    status_filter = st.selectbox(
        "Filter by status", ["all"] + library.STATUSES,
        format_func=lambda s: s.replace("_", " ").title(),
    )

    for b in books:
        if status_filter != "all" and b["status"] != status_filter:
            continue
        with st.expander(f"{b['title']} — {b['author']}"):
            cols = st.columns([1, 3])
            with cols[0]:
                if b.get("cover_url"):
                    st.image(b["cover_url"], width=100)
            with cols[1]:
                new_status = st.selectbox(
                    "Status", library.STATUSES, index=library.STATUSES.index(b["status"]),
                    key=f"lib_status_{b['id']}",
                    format_func=lambda s: s.replace("_", " ").title(),
                )
                rating = st.slider("Rating", 0, 5, b.get("rating") or 0, key=f"rating_{b['id']}")
                max_pages = b.get("total_pages") or 10000
                pages = st.number_input(
                    "Pages read", 0, max_pages, min(b.get("progress_pages", 0), max_pages),
                    key=f"pages_{b['id']}",
                )
                col_a, col_b = st.columns(2)
                if col_a.button("Save changes", key=f"save_{b['id']}"):
                    library.update_book(
                        b["id"], status=new_status, rating=rating or None, progress_pages=pages
                    )
                    st.success("Saved.")
                    st.rerun()
                if col_b.button("Remove from library", key=f"del_{b['id']}"):
                    library.delete_book(b["id"])
                    st.rerun()
