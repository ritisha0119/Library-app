import os

import streamlit as st

try:
    for _key, _value in st.secrets.items():
        os.environ.setdefault(_key, str(_value))
except Exception:
    pass

from logic import auth, auth_ui, dashboard, library, onboarding, storage, theme

library.migrate_wishlist_once()  # one-time; no-op after the first boot post-upgrade

user = auth.get_current_user()
if user is None:
    st.set_page_config(
        page_title="LoreQ AI",
        page_icon="📚",
        layout="centered",
        initial_sidebar_state="collapsed",
    )
    auth_ui.render()
    st.stop()

profile = storage.load_profile()

if st.query_params.get("reset_quiz"):
    dashboard.reset_quiz()
    profile = storage.load_profile()
    st.query_params.clear()

# reveal_pending: True from the moment the quiz is answered until the
# onboarding Reading DNA reveal screen's own CTA is clicked -- keeps the
# user inside the onboarding shell for that one extra screen even though
# quiz_complete already flipped True. See logic/onboarding.py's docstring.
onboarding_active = not profile.get("quiz_complete") or profile.get("reveal_pending", False)

st.set_page_config(
    page_title="LoreQ AI",
    page_icon="📚",
    layout="centered" if onboarding_active else "wide",
    initial_sidebar_state="collapsed" if onboarding_active else "expanded",
)

if onboarding_active:
    st.navigation([st.Page(onboarding.run_onboarding, title="Onboarding")], position="hidden").run()
else:
    st.markdown(theme.sidebar_css(), unsafe_allow_html=True)
    theme.sidebar_logo()
    theme.render_sidebar_account(user["email"])
    theme.render_sidebar_extras()
    st.navigation([
        st.Page("pages/1_Home.py", title="Home", icon="🏠", default=True),
        st.Page("pages/0_Recommendations.py", title="Recommendations", icon="✨"),
        st.Page("pages/2_Wishlist.py", title="Wishlist", icon="💜"),
        st.Page("pages/3_Scanner.py", title="Scanner", icon="📸"),
        st.Page("pages/4_Companion.py", title="Companion", icon="💬"),
        st.Page("pages/5_Dashboard.py", title="Reading Journal", icon="📔"),
        st.Page("pages/6_LQMusic.py", title="LQMusic", icon="🎧"),
        st.Page("pages/7_Reading_Journal.py", title="Reading Journal", icon="📔", visibility="hidden"),
        st.Page("pages/8_Settings.py", title="Settings", icon="⚙️"),
    ]).run()
