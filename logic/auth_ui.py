"""LoreQ-styled Sign Up / Log In screen -- shown by app.py before any user
is authenticated, so before storage.py can resolve any per-user data
(theme.get_palette() below safely falls back to the default dark-purple
palette pre-login, same self-healing path every other unauthenticated
storage read already takes).

Not registered in st.navigation -- it must render before any navigation
exists. Reuses the same glassmorphism card recipe, typography, and button
gradient already established across the app (logic/theme.py's sidebar
tagline/quote CSS, logic/onboarding.py's primary-button gradient) rather
than inventing new visual language.
"""

import streamlit as st

from logic import auth, theme


def _css() -> str:
    p = theme.get_palette()
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700;800&display=swap');

.stApp {{ background: {p['BG']} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
.block-container {{ padding-top: 3rem; max-width: 460px; }}
* {{ font-family: 'Inter', sans-serif; }}

.loreq-auth-header {{ text-align: center; margin-bottom: 28px; }}
.loreq-auth-wordmark {{
    font-family: 'Playfair Display', serif; font-weight: 800; font-size: 2.4rem;
    background: linear-gradient(135deg, {p['TEXT']} 0%, {p['ACCENT2']} 55%, {p['ACCENT']} 100%);
    -webkit-background-clip: text; background-clip: text; color: transparent;
    margin-bottom: 6px;
}}
.loreq-auth-tagline {{
    font-family: 'Playfair Display', serif; font-style: italic;
    color: {p['ACCENT2']}; opacity: 0.9; font-size: 0.95rem;
}}

.loreq-auth-card {{
    background: linear-gradient(160deg, {theme.accent_rgba(0.08, p)} 0%, {p['CARD']} 55%);
    border: 1px solid {theme.accent_rgba(0.22, p)};
    border-radius: 20px; padding: 28px 26px;
    box-shadow: 0 12px 32px {theme.shadow_rgba(0.32, p)};
}}

div[data-testid="stTextInput"] input {{
    background: {p['CARD2']} !important; border: 1px solid {p['BORDER']} !important;
    border-radius: 12px !important; color: {p['TEXT']} !important;
}}
div[data-testid="stTextInput"] input:focus {{ border-color: {p['ACCENT']} !important; }}
div[data-testid="stTextInput"] label p {{ color: {p['TEXT_SOFT']} !important; font-size: 0.85rem !important; }}

div[data-testid="stFormSubmitButton"] > button {{
    background: linear-gradient(135deg, {p['ACCENT']} 0%, {p['ACCENT_DEEP']} 100%) !important;
    border: none !important; color: #fff !important; border-radius: 14px !important;
    font-weight: 700 !important; padding: 0.65rem 0 !important;
    box-shadow: 0 8px 22px {theme.accent_rgba(0.35, p)} !important;
    transition: transform 200ms ease-out !important;
}}
div[data-testid="stFormSubmitButton"] > button:hover {{ transform: translateY(-2px); }}

[data-testid="stTab"] p {{ color: {p['TEXT_SOFT']} !important; font-weight: 600 !important; }}
[data-testid="stTab"][aria-selected="true"] p {{ color: {p['ACCENT']} !important; }}
[data-testid="stTab"] .react-aria-SelectionIndicator {{ background-color: {p['ACCENT']} !important; }}
</style>
"""


def render() -> None:
    st.markdown(_css(), unsafe_allow_html=True)
    st.markdown(
        '<div class="loreq-auth-header">'
        '<div class="loreq-auth-wordmark">LoreQ</div>'
        '<div class="loreq-auth-tagline">Where Every Book Finds Its Reader</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    with st.container():
        st.markdown('<div class="loreq-auth-card">', unsafe_allow_html=True)
        log_in_tab, sign_up_tab = st.tabs(["Log In", "Sign Up"])

        with log_in_tab:
            with st.form("loreq_login_form"):
                email = st.text_input("Email", key="login_email")
                password = st.text_input("Password", type="password", key="login_password")
                submitted = st.form_submit_button("Log In", width="stretch")
                if submitted:
                    if not email or not password:
                        st.error("Enter your email and password.")
                    else:
                        ok, error = auth.log_in(email.strip(), password)
                        if ok:
                            st.rerun()
                        else:
                            st.error(error)

        with sign_up_tab:
            with st.form("loreq_signup_form"):
                email = st.text_input("Email", key="signup_email")
                password = st.text_input("Password", type="password", key="signup_password", help="At least 6 characters.")
                confirm = st.text_input("Confirm password", type="password", key="signup_confirm")
                submitted = st.form_submit_button("Create Account", width="stretch")
                if submitted:
                    if not email or not password:
                        st.error("Enter an email and password.")
                    elif password != confirm:
                        st.error("Passwords don't match.")
                    elif len(password) < 6:
                        st.error("Password must be at least 6 characters.")
                    else:
                        ok, error = auth.sign_up(email.strip(), password)
                        if ok:
                            st.rerun()
                        else:
                            st.error(error)

        st.markdown("</div>", unsafe_allow_html=True)
