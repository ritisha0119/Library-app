"""Per-browser-session authentication against Supabase Auth.

Every piece of session state here lives in st.session_state, never in
st.cache_resource. That distinction matters: st.cache_resource caches at
*process* scope, and Streamlit Cloud can serve multiple concurrent browser
sessions from one process. A Supabase Client's login state is mutable on
the object itself (sign_in_with_password/set_session mutate the client's
internal auth headers) -- sharing one such client across users via
cache_resource would let one session's login overwrite another's mid-flight,
a real cross-user data leak. st.session_state has no such risk: each
session's script runs serially on its own thread, and no other session ever
touches that dict.

Streamlit reruns the whole script top-to-bottom on every interaction, so a
freshly-constructed client starts each rerun logged out unless the saved
tokens are re-applied via set_session() every time -- get_current_user()
does this on every call, which also transparently refreshes a near-expired
access token.

A hard browser refresh or a new tab starts a brand-new (empty)
st.session_state, so the user is prompted to log in again -- this is
deliberate, not a bug: their data is untouched in Postgres and reappears on
the next successful login. A "remember me" cookie across a fresh browser
session is out of scope.
"""

import streamlit as st
from supabase import Client, create_client
from supabase_auth.errors import AuthApiError

_CLIENT_KEY = "sb_client"
_ACCESS_TOKEN_KEY = "sb_access_token"
_REFRESH_TOKEN_KEY = "sb_refresh_token"


def _session_client() -> Client:
    """One Client per browser session, lazily built and cached in
    st.session_state (NOT st.cache_resource -- see module docstring)."""
    if _CLIENT_KEY not in st.session_state:
        st.session_state[_CLIENT_KEY] = create_client(
            st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON_KEY"]
        )
    return st.session_state[_CLIENT_KEY]


def get_client() -> Client:
    """Public accessor used by logic/storage.py -- this session's client,
    ready to use (get_current_user() must be called first in the same
    rerun to (re)apply the session, which app.py's auth gate guarantees)."""
    return _session_client()


def get_current_user() -> dict | None:
    """Returns {"id": ..., "email": ...} for the currently authenticated
    user in this browser session, or None. Re-applies the saved tokens to
    this rerun's client every time it's called -- see module docstring."""
    if _ACCESS_TOKEN_KEY not in st.session_state:
        return None
    client = _session_client()
    try:
        result = client.auth.set_session(
            st.session_state[_ACCESS_TOKEN_KEY], st.session_state[_REFRESH_TOKEN_KEY]
        )
    except Exception:
        _clear_session()
        return None
    session = result.session
    if session is None or session.user is None:
        _clear_session()
        return None
    st.session_state[_ACCESS_TOKEN_KEY] = session.access_token
    st.session_state[_REFRESH_TOKEN_KEY] = session.refresh_token
    return {"id": session.user.id, "email": session.user.email}


def sign_up(email: str, password: str) -> tuple[bool, str]:
    """Returns (success, error_message). On success, the user is logged in
    immediately -- requires "Confirm email" disabled in the Supabase
    project's Authentication > Providers > Email settings, otherwise
    sign_up() returns no active session until an email link is clicked."""
    client = _session_client()
    try:
        res = client.auth.sign_up({"email": email, "password": password})
    except AuthApiError as exc:
        return False, exc.message
    except Exception as exc:
        return False, f"Couldn't reach the sign-up service: {exc}"
    if res.session is None:
        return False, "Account created, but sign-in wasn't automatic. Try logging in."
    _store_session(res.session)
    return True, ""


def log_in(email: str, password: str) -> tuple[bool, str]:
    """Returns (success, error_message)."""
    client = _session_client()
    try:
        res = client.auth.sign_in_with_password({"email": email, "password": password})
    except AuthApiError:
        return False, "Incorrect email or password."
    except Exception as exc:
        return False, f"Couldn't reach the login service: {exc}"
    if res.session is None:
        return False, "Incorrect email or password."
    _store_session(res.session)
    return True, ""


def log_out() -> None:
    try:
        _session_client().auth.sign_out()
    except Exception:
        pass
    _clear_session()


def _store_session(session) -> None:
    st.session_state[_ACCESS_TOKEN_KEY] = session.access_token
    st.session_state[_REFRESH_TOKEN_KEY] = session.refresh_token


def _clear_session() -> None:
    # Every other page in this app caches per-user data in st.session_state
    # too (Recommendations' recs_batch/recs_profile, onboarding's onb_step
    # and answers, etc.), each guarded by an `if "key" not in
    # st.session_state` fast path that assumes a fresh browser tab. Within
    # one browser tab, switching accounts (an explicit logout, or a token
    # silently expiring mid-session) does NOT get a fresh tab -- so a
    # partial clear (just the auth tokens) would leave the next rerun
    # reading the previous user's still-cached recommendations/answers
    # straight out of session_state before any of this app's real,
    # per-user-scoped storage is ever consulted. Wiping the entire dict is
    # the only way to guarantee whatever comes next (same user re-logging
    # in, or a different user) starts from a truly clean slate, matching
    # what a real fresh tab would have looked like.
    st.session_state.clear()
