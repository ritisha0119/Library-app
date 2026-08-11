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
does this, which also transparently refreshes a near-expired access token.

set_session() is not free: confirmed by reading supabase_auth's client
source, it makes a real network call every single time it's invoked --
either client.auth.get_user() (token still valid) or a refresh call
(token expired), never a purely-local check. get_current_user() is called
by every single logic/storage.py load_X()/save_X() call (~50 call sites
across the app), so without caching, one page render that reads/writes a
handful of tables -- or one onboarding-quiz button click, which reruns the
whole script and reloads the profile -- turned into that many redundant
round trips to Supabase's auth server for a token that hadn't changed
since the last call a moment earlier. Under concurrent multi-user load
this compounded into the reported login/quiz hangs. Fixed by caching the
verified user in st.session_state for _VERIFY_CACHE_TTL: still re-verifies
often enough to catch a revoked session or refresh a token well before
its ~1 hour expiry, but collapses many identical calls within that window
into one real network call instead of one-per-call.

st.session_state alone can't survive a hard browser refresh or reopening the
app in a new tab -- it's wiped and rebuilt empty every time. To keep a user
signed in across those (only logging them out after real inactivity), the
refresh/access tokens plus a last-activity timestamp are also written to a
browser cookie (logic/auth.py owns this, not st.session_state) via
streamlit-cookies-controller. On a fresh reload with no session_state
tokens, get_current_user() falls back to that cookie: if it's there and
last_activity is within _INACTIVITY_LIMIT, the tokens are restored into
session_state and verified with Supabase exactly like any other session; if
it's missing, unparseable, or stale, the user is treated as logged out and
the cookie is removed. Every successful get_current_user() call refreshes
the cookie's last_activity, so the window slides forward on actual use
instead of expiring a fixed N days after the original login.

The cookie is plain (JS-readable) storage, the same tradeoff Supabase's own
browser SDKs make with localStorage for this exact purpose -- not a new
risk class introduced here.
"""

import time
from datetime import datetime, timedelta, timezone

import streamlit as st
from streamlit_cookies_controller import CookieController
from supabase import Client, create_client
from supabase_auth.errors import AuthApiError

_CLIENT_KEY = "sb_client"
_ACCESS_TOKEN_KEY = "sb_access_token"
_REFRESH_TOKEN_KEY = "sb_refresh_token"
_VERIFIED_USER_KEY = "sb_verified_user"
_VERIFIED_AT_KEY = "sb_verified_at"
_VERIFY_CACHE_TTL = timedelta(minutes=3)  # see module docstring

_COOKIE_KEY = "loreq_cookies"  # streamlit-cookies-controller's own session_state cache key
_SESSION_COOKIE_NAME = "loreq_session"
_INACTIVITY_LIMIT = timedelta(days=3)
_COOKIE_MAX_AGE_SECONDS = 60 * 60 * 24 * 30  # 30-day outer bound; _INACTIVITY_LIMIT is the real cutoff


def _cookies() -> CookieController:
    """CookieController does its own session_state-backed caching per `key`
    (see its source) -- cheap to construct repeatedly within a rerun."""
    return CookieController(key=_COOKIE_KEY)


def _forget_cookie() -> None:
    """Clears the remember-me cookie. Deliberately uses .set(..., max_age=0)
    rather than .remove() -- .remove() showed the same underlying problem
    this works around (see below), so .set() was kept since it's the same
    call CookieController already proves reliable for writing the cookie in
    the first place.

    The sleep is load-bearing, confirmed by direct testing: CookieController
    writes a cookie by re-rendering its custom component with new props: the
    Python call returns immediately (updating only its own in-process
    cache), but the browser only actually calls document.cookie once that
    component's frontend processes the new props, which happens on the next
    paint tick -- inherently asynchronous relative to the Python call.
    log_out() (this function's only caller today) is immediately followed by
    st.rerun(), which tears down the current render tree right away; without
    a pause here, that teardown consistently wins the race and the browser
    never applies the write, leaving the OLD cookie (with a still-valid
    session) sitting in the browser even though Python-side state was
    cleared. A page reload after that would silently log the user back in
    via the stale cookie -- the exact opposite of what logging out should
    do. Any caller relying on a cookie write actually reaching the browser
    before doing something disruptive (a rerun, a redirect) needs the same
    protection; this is not logout-specific."""
    _cookies().set(_SESSION_COOKIE_NAME, "", max_age=0)
    time.sleep(0.6)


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


def _restore_from_cookie() -> bool:
    """Only called when st.session_state has no tokens (fresh reload/new
    tab/reopened app). Populates st.session_state from the remember-me
    cookie and returns True if it exists and is within the inactivity
    window; otherwise removes any stale/malformed cookie and returns False.
    The tokens it restores still get verified with Supabase by the normal
    get_current_user() flow right after this returns -- this function only
    decides whether that's worth attempting.

    streamlit-cookies-controller auto-detects JSON-shaped cookie values and
    hands them back as an already-parsed dict (confirmed by direct testing,
    not documented) -- NOT a string, so this must not (and does not) run
    json.loads() on it. _remember_session() below stores a plain dict for
    the same reason: passing a pre-json.dumps()'d string would make .set()
    write a double-encoded value that .get() then hands back as a dict
    whose only key is the whole JSON string, breaking the round trip.

    The whole body is one try/except, not just the parsing below --
    confirmed via a live crash log that _cookies().get(...) itself can
    raise (TypeError: argument of type 'NoneType' is not a container or
    iterable, from inside streamlit_cookies_controller, when its internal
    cache holds None instead of a dict on some fresh sessions). That
    previously escaped uncaught, crashing the ENTIRE script run with a full
    error page instead of just falling back to "not logged in" -- exactly
    the kind of unhandled exception this function's own docstring already
    promised never happens."""
    try:
        data = _cookies().get(_SESSION_COOKIE_NAME)
        if not data:
            return False
        last_activity = datetime.fromisoformat(data["last_activity"])
        if datetime.now(timezone.utc) - last_activity > _INACTIVITY_LIMIT:
            _forget_cookie()
            return False
        st.session_state[_ACCESS_TOKEN_KEY] = data["access_token"]
        st.session_state[_REFRESH_TOKEN_KEY] = data["refresh_token"]
        return True
    except Exception:
        try:
            _forget_cookie()
        except Exception:
            pass
        return False


def _remember_session(session) -> None:
    """Writes/refreshes the remember-me cookie -- called on login/signup
    and on every successful get_current_user(), so the 3-day inactivity
    window slides forward on activity rather than expiring a fixed 3 days
    after the original login. Stores a plain dict, not a JSON string -- see
    _restore_from_cookie()'s docstring."""
    _cookies().set(
        _SESSION_COOKIE_NAME,
        {
            "access_token": session.access_token,
            "refresh_token": session.refresh_token,
            "last_activity": datetime.now(timezone.utc).isoformat(),
        },
        max_age=_COOKIE_MAX_AGE_SECONDS,
    )


def get_current_user() -> dict | None:
    """Returns {"id": ..., "email": ...} for the currently authenticated
    user in this browser session, or None. Falls back to the remember-me
    cookie when session_state is empty (fresh reload/new tab), so the user
    only has to log in again after _INACTIVITY_LIMIT of not opening the
    app at all.

    Re-verifies with Supabase (a real network call -- see module
    docstring) at most once every _VERIFY_CACHE_TTL; calls within that
    window return the cached result instead of re-hitting the network for
    a token that hasn't changed. This is what every logic/storage.py
    load_X()/save_X() call goes through, so this cache is what keeps a
    single page render (or quiz button click) at one auth round trip
    instead of one per storage call."""
    if _ACCESS_TOKEN_KEY not in st.session_state:
        if not _restore_from_cookie():
            return None

    cached_user = st.session_state.get(_VERIFIED_USER_KEY)
    verified_at = st.session_state.get(_VERIFIED_AT_KEY)
    if cached_user and verified_at and datetime.now(timezone.utc) - verified_at < _VERIFY_CACHE_TTL:
        return cached_user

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
    _remember_session(session)
    user = {"id": session.user.id, "email": session.user.email}
    st.session_state[_VERIFIED_USER_KEY] = user
    st.session_state[_VERIFIED_AT_KEY] = datetime.now(timezone.utc)
    return user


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
    _remember_session(session)
    # Pre-warms the get_current_user() verify cache with data already in
    # hand from this sign_up()/log_in() response, so the rerun that
    # immediately follows (auth_ui.py) doesn't pay yet another Supabase
    # round trip a moment after this one to re-verify the same session.
    st.session_state[_VERIFIED_USER_KEY] = {"id": session.user.id, "email": session.user.email}
    st.session_state[_VERIFIED_AT_KEY] = datetime.now(timezone.utc)
    # Same race as _forget_cookie() (see its docstring), same fix: sign_up()
    # and log_in() -- this function's only two callers -- are immediately
    # followed by st.rerun() in auth_ui.py, which can tear down the page
    # before the cookie write above actually reaches the browser, so a
    # refresh right after signing up/logging in would show the login screen
    # again despite Postgres/session_state being fully correct. Not added
    # inside _remember_session() itself -- get_current_user() also calls
    # that, on every single page render, where this pause would be a real
    # slowdown for no benefit (that path isn't followed by an immediate
    # rerun the way this one is).
    time.sleep(0.6)


def _clear_session() -> None:
    # Best-effort: clear the remember-me cookie first, while this rerun's
    # CookieController still has its real (already-fetched) cookie cache --
    # constructing a fresh one after session_state.clear() below would see
    # an empty cache. Never blocks logout/failure handling on this.
    try:
        _forget_cookie()
    except Exception:
        pass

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
