import streamlit as st

from logic import dashboard, storage

st.set_page_config(page_title="Dashboard - LoreQ AI", page_icon="📊")
st.title("📊 Reading Dashboard")

stats = dashboard.get_stats()

col1, col2, col3, col4 = st.columns(4)
col1.metric("Books Read", stats["books_read"])
col2.metric("Currently Reading", stats["books_in_progress"])
col3.metric("Total Pages Read", stats["total_pages_read"])
col4.metric("Reading Streak", f"{stats['reading_streak_days']} days")

st.divider()
st.subheader("Today's Reading Goal")
goal = st.number_input("Daily page goal", min_value=1, value=stats["daily_goal_pages"])
pages_today = st.number_input("Pages read today", min_value=0, value=stats["pages_read_today"])

if st.button("Save today's progress"):
    profile = storage.load_profile()
    profile["daily_goal_pages"] = int(goal)
    storage.save_profile(profile)
    dashboard.log_pages_read(int(pages_today))
    st.success("Progress saved!")
    st.rerun()

progress = min(pages_today / goal, 1.0) if goal else 0.0
st.progress(progress, text=f"{pages_today}/{goal} pages today")
