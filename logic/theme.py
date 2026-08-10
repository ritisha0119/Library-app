"""Central appearance system: Dark/Light mode + 3 accent colors, shared by
every page. Each page still defines its own named color constants (BG, CARD,
ACCENT, TEXT, ...) at the top of the file -- that convention is unchanged --
but now sources their *values* from `get_palette()` here instead of
hardcoding hex, so every page follows the same persisted theme/accent choice
without duplicating the light/dark logic itself.

Persistence goes through logic/storage.py's load_settings/save_settings
(same _load/_save + DEFAULT-dict pattern every other data/*.json file in
this app already uses), not st.session_state, so the choice survives a
real page refresh or app restart -- not just a rerun.
"""

import base64

from logic import storage

ACCENTS = {
    # "accent_deep" is a darker cousin of "accent" -- the gradient end-stop
    # every primary CTA button fades into across every page (was hardcoded
    # as a fixed #4C1D95 purple everywhere, which made Blue/Pink buttons
    # visibly fade back into purple; each accent now carries its own).
    "purple": {"accent": "#8B5CF6", "accent2": "#A855F7", "accent_deep": "#4C1D95", "label": "LoreQ Purple", "emoji": "💜"},
    "blue": {"accent": "#3B82F6", "accent2": "#60A5FA", "accent_deep": "#1E3A8A", "label": "Ocean Blue", "emoji": "💙"},
    "pink": {"accent": "#EC4899", "accent2": "#F472B6", "accent_deep": "#9D174D", "label": "Rose Pink", "emoji": "🌸"},
}

# Non-accent tokens -- the union of every color constant any page already
# defines. DARK_BASE matches today's existing hex exactly (dark mode stays
# pixel-near-identical to before this system existed); pages/1_Home.py's
# slightly divergent former values (#0B0915/#141122/rgba(255,255,255,0.7)
# BG/CARD/TEXT_SOFT, and an rgba BORDER instead of a flat hex) are
# normalized onto these shared values as part of this change -- a small,
# deliberate, near-invisible-in-dark-mode delta, since it's the only way
# Home gets a maintained light counterpart without bespoke per-page code.
DARK_BASE = {
    "BG": "#08080A",
    "CARD": "#111114",
    "CARD2": "#17171C",
    "BORDER": "#232329",
    "GLASS_BORDER": "rgba(255,255,255,0.06)",
    "TEXT": "#FFFFFF",
    "TEXT_SOFT": "#A1A1AA",
    "SUCCESS": "#22C55E",
    "AMBER": "#F59E0B",
    "READING_BLUE": "#3B82F6",
    "SHADOW_TINT_RGB": "0,0,0",
    # Deep radial-gradient stops behind hero sections (Dashboard/LQMusic) and
    # the Dashboard capsule card -- these bake in fixed dark colors regardless
    # of accent, so they need their own light-mode counterpart or TEXT (which
    # DOES follow the mode) goes dark-on-dark once BG flips light.
    "HERO_STOP_1": "#2B1250",
    "HERO_STOP_2": "#0E0818",
    "CAPSULE_STOP": "#1B1030",
    "SKELETON_SHIMMER": "#1c1c22",
}

# A genuine light theme -- not an inversion of DARK_BASE. Soft lavender-white
# background, white cards, dark charcoal text, subtle light borders, and a
# cool soft-purple shadow tint instead of flat black (which would read as a
# muddy smudge under a white card).
LIGHT_BASE = {
    "BG": "#FFFFFF",
    "CARD": "#FFFFFF",
    "CARD2": "#F7F6FB",
    "BORDER": "#E4E1ED",
    "GLASS_BORDER": "rgba(20,10,50,0.08)",
    "TEXT": "#18181F",
    "TEXT_SOFT": "#6B6B78",
    "SUCCESS": "#16A34A",
    "AMBER": "#B45309",
    "READING_BLUE": "#2563EB",
    "SHADOW_TINT_RGB": "30,20,70",
    # Soft light-lavender counterparts to DARK_BASE's hero/capsule stops --
    # keeps the same glow-behind-content composition without going dark.
    "HERO_STOP_1": "#E7DEF7",
    "HERO_STOP_2": "#F8F6FC",
    "CAPSULE_STOP": "#EDE6F9",
    "SKELETON_SHIMMER": "#ECEAF4",
}


def get_settings() -> dict:
    """Current {"theme_mode": "dark"|"light", "accent": "purple"|"blue"|"pink"}.
    Always reads from disk (cheap, tiny file) so a change made elsewhere and
    followed by st.rerun() is picked up immediately, matching how the rest
    of this app re-reads profile/books on every rerun rather than caching."""
    return storage.load_settings()


def set_mode(mode: str) -> None:
    assert mode in ("dark", "light"), f"unknown theme mode: {mode!r}"
    settings = storage.load_settings()
    settings["theme_mode"] = mode
    storage.save_settings(settings)


def set_accent(accent: str) -> None:
    assert accent in ACCENTS, f"unknown accent: {accent!r}"
    settings = storage.load_settings()
    settings["accent"] = accent
    storage.save_settings(settings)


def get_palette() -> dict:
    """Full color-token dict for the current mode + accent. Every page pulls
    only the keys it already uses by name; extra keys are harmless."""
    settings = get_settings()
    base = DARK_BASE if settings["theme_mode"] == "dark" else LIGHT_BASE
    accent = ACCENTS.get(settings["accent"], ACCENTS["purple"])
    palette = dict(base)
    palette["ACCENT"] = accent["accent"]
    palette["ACCENT2"] = accent["accent2"]
    palette["ACCENT_DEEP"] = accent["accent_deep"]
    return palette


def _hex_to_rgb(hex_str: str) -> str:
    h = hex_str.lstrip("#")
    return f"{int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)}"


def accent_rgba(alpha: float, palette: dict | None = None) -> str:
    """rgba() string built from the current accent -- replaces every page's
    hardcoded rgba(139,92,246,X) purple-glow literal so hover/selected-state
    glows actually follow the chosen accent instead of always being purple."""
    p = palette or get_palette()
    return f"rgba({_hex_to_rgb(p['ACCENT'])},{alpha})"


def accent2_rgba(alpha: float, palette: dict | None = None) -> str:
    p = palette or get_palette()
    return f"rgba({_hex_to_rgb(p['ACCENT2'])},{alpha})"


def shadow_rgba(alpha: float, palette: dict | None = None) -> str:
    """rgba() string for card/button drop-shadows -- black in dark mode
    (matches every page's existing rgba(0,0,0,X) shadows exactly), a soft
    cool-purple tint in light mode instead of a muddy black smudge."""
    p = palette or get_palette()
    return f"rgba({p['SHADOW_TINT_RGB']},{alpha})"


def card_rgba(alpha: float, palette: dict | None = None) -> str:
    """rgba() string built from the current CARD color -- for translucent
    glassmorphism overlays (e.g. a floating mini-player bar) that should
    still read as "the card color, translucent" in either mode."""
    p = palette or get_palette()
    return f"rgba({_hex_to_rgb(p['CARD'])},{alpha})"


def success_rgba(alpha: float, palette: dict | None = None) -> str:
    """rgba() string for the fixed (non-accent) success/green color."""
    p = palette or get_palette()
    return f"rgba({_hex_to_rgb(p['SUCCESS'])},{alpha})"


def amber_rgba(alpha: float, palette: dict | None = None) -> str:
    """rgba() string for the fixed (non-accent) amber warning color."""
    p = palette or get_palette()
    return f"rgba({_hex_to_rgb(p['AMBER'])},{alpha})"


def reading_blue_rgba(alpha: float, palette: dict | None = None) -> str:
    """rgba() string for the fixed (non-accent) "currently reading" blue."""
    p = palette or get_palette()
    return f"rgba({_hex_to_rgb(p['READING_BLUE'])},{alpha})"


def text_rgba(alpha: float, palette: dict | None = None) -> str:
    """rgba() string tied to the foreground text color -- replaces stray
    rgba(255,255,255,X) hairline/highlight literals so they correctly
    become dark-tinted instead of invisible-white once TEXT flips to a
    dark charcoal in light mode."""
    p = palette or get_palette()
    return f"rgba({_hex_to_rgb(p['TEXT'])},{alpha})"


def _svg_data_uri(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _star_field_data_uri(palette: dict) -> str:
    """A small tiled dot-field (fixed positions, not per-rerun random) used
    as a very subtle background layer on the sidebar shell -- the cosmic
    "tiny stars" texture from the reference design, kept intentionally
    faint per spec ("must remain VERY subtle")."""
    dots = [
        (18, 24, 1.1, 0.5), (62, 12, 0.8, 0.35), (110, 40, 1.3, 0.45),
        (140, 90, 0.9, 0.3), (30, 100, 1.0, 0.4), (90, 130, 0.8, 0.3),
        (150, 20, 0.7, 0.25), (10, 150, 1.1, 0.35), (125, 145, 0.9, 0.3),
    ]
    circles = "".join(
        f'<circle cx="{x}" cy="{y}" r="{r}" fill="{palette["TEXT"]}" opacity="{o}"/>'
        for x, y, r, o in dots
    )
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="160" height="160">{circles}</svg>'
    return _svg_data_uri(svg)


def sidebar_logo() -> None:
    """LoreQ wordmark, placed via st.logo() -- the one Streamlit-supported
    way to render something above st.navigation()'s own page list. That nav
    list always claims the top of the sidebar itself regardless of Python
    call order (confirmed live: content from st.sidebar calls made *before*
    st.navigation(...).run() still renders below the nav, never above it),
    so st.logo()'s dedicated logo slot is the only real estate available
    above it. The tradeoff: st.logo() caps displayed height at 32px, so this
    is a compact wordmark only -- the tagline lives in the below-nav content
    block instead (see render_sidebar_extras), not stacked under the logo
    the way a free-standing design mockup could place it."""
    import streamlit as st

    p = get_palette()
    svg = f"""<svg width="168" height="34" viewBox="0 0 168 34" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <linearGradient id="lqWordmark" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="{p['TEXT']}"/>
          <stop offset="55%" stop-color="{p['ACCENT2']}"/>
          <stop offset="100%" stop-color="{p['ACCENT']}"/>
        </linearGradient>
      </defs>
      <text x="2" y="26" font-family="Georgia, 'Times New Roman', serif" font-size="27" font-weight="700"
            fill="url(#lqWordmark)">LoreQ</text>
      <circle cx="150" cy="8" r="1.6" fill="{p['ACCENT2']}"/>
      <path d="M157 4 L158.6 7.4 L162 9 L158.6 10.6 L157 14 L155.4 10.6 L152 9 L155.4 7.4 Z" fill="{p['ACCENT']}"/>
    </svg>"""
    st.logo(_svg_data_uri(svg), size="large")


def sidebar_css() -> str:
    """The one genuinely new piece of global CSS, injected once from app.py
    (loads before every page's own PAGE_CSS, so any more specific per-page
    rule -- which all load after and also use !important -- still wins;
    this only supplies a base default for elements no page explicitly
    styles). Two things live here:

    1. Sidebar shell + active nav link -- today nothing styles these
       (Streamlit's stock light-gray default renders regardless of the
       current page's own dark styling). Confirmed live via DOM inspection:
       the active nav link carries aria-current="page" (a stable semantic
       attribute), the sidebar shell is [data-testid="stSidebar"].

    2. Native-widget neutralization -- confirmed live (by simulating a
       dark-OS-preference browser) that Streamlit ships its OWN
       prefers-color-scheme-driven dark defaults for certain native
       wrapper elements (e.g. stTextInputRootElement) and plain buttons,
       completely independent of this app's Light/Dark toggle. A visitor
       whose OS/browser prefers dark would see these render dark even with
       LoreQ set to Light Mode, since our per-page CSS mostly targets the
       *inner* input/button, not Streamlit's own outer wrapper. Every
       *RootElement-suffixed wrapper and stBaseButton-prefixed button gets
       an explicit theme-driven default here to close that gap."""
    p = get_palette()
    star_field = _star_field_data_uri(p)
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');

/* ---- Sidebar shell: near-black base + soft atmospheric purple glows +
   a faint tiled starfield. Layered background-images, lightest on top;
   kept deliberately restrained per spec ("elegant... do NOT overdo the
   glow"). Positioned/overflow-hidden so the glows/stars stay within the
   sidebar's own bounds rather than bleeding into the page. ---- */
[data-testid="stSidebar"] {{
    position: relative;
    background:
        radial-gradient(ellipse 320px 220px at 92% -4%, {accent_rgba(0.16, p)} 0%, {accent_rgba(0, p)} 70%),
        radial-gradient(ellipse 280px 260px at -6% 96%, {accent_rgba(0.13, p)} 0%, {accent_rgba(0, p)} 70%),
        url("{star_field}") repeat,
        {p['BG']} !important;
    border-right: 1px solid {p['BORDER']};
    overflow: hidden;
}}

/* Phone-width screens: Streamlit's own default sidebar width (a fixed
   300px, set via inline style) eats ~83% of a ~360px-wide phone viewport,
   leaving almost nothing for the page behind/beside it and truncating every
   nav label to a few letters + "...". Overriding it (needs !important to
   beat that inline style) to a viewport-relative width fixes both: nav
   labels get roughly the same absolute room to render fully, and there's a
   visible sliver of the page showing past the sidebar's edge as a hint
   there's more to see once it's collapsed. */
@media (max-width: 640px) {{
    [data-testid="stSidebar"] {{
        width: min(72vw, 280px) !important;
        min-width: min(72vw, 280px) !important;
        max-width: min(72vw, 280px) !important;
    }}
}}
[data-testid="stSidebarHeader"] {{ padding-top: 6px; }}
[data-testid="stSidebarCollapseButton"] button {{
    background: {p['CARD2']} !important; border: 1px solid {accent_rgba(0.3, p)} !important;
    border-radius: 10px !important; color: {p['TEXT']} !important;
    transition: border-color 200ms ease, color 200ms ease, box-shadow 200ms ease !important;
}}
[data-testid="stSidebarCollapseButton"] button:hover {{
    border-color: {p['ACCENT']} !important; color: {p['TEXT']} !important;
    box-shadow: 0 0 12px {accent_rgba(0.25, p)} !important;
}}
[data-testid$="RootElement"] {{
    background: {p['CARD']} !important;
    border-color: {p['BORDER']} !important;
}}
/* Narrowly scoped to tooltip-wrapped buttons only (a button with help=
   set gets wrapped in extra stTooltipHoverTarget markup by Streamlit,
   which breaks the "div[data-testid='stButton'] > button" pattern every
   page's own CSS already uses for its plain buttons -- confirmed the
   native dark default only leaks through for exactly this wrapped case).
   Deliberately NOT a blanket [data-testid^="stBaseButton"] rule: every
   page's own per-button color rules don't carry !important (never needed
   it before), so a broad !important rule here would silently override
   them everywhere instead of just filling this one specific gap. */
[data-testid="stTooltipHoverTarget"] [data-testid^="stBaseButton"] {{
    background: {p['CARD']} !important;
    color: {p['TEXT']} !important;
    border-color: {p['BORDER']} !important;
}}
/* The fixed bottom bar st.chat_input renders in (e.g. Companion) has an
   unnamed wrapper div between [data-testid="stBottom"] and
   stBottomBlockContainer with the same native dark default -- no stable
   testid on it, so targeted via the one stable thing around it. */
html body [data-testid="stBottom"] > div {{
    background: {p['BG']} !important;
}}
/* Same native-dark-default pattern, one level deeper: stChatInput's own
   immediate child (the actual input-box wrapper around the textarea) has
   no stable testid of its own either. Its own dark background comes from
   a dynamically-mounted (baseweb) stylesheet that loads into the DOM
   *after* this page's own markdown-injected <style> block regardless of
   Python-side ordering, so a plain equal-specificity rule loses on source
   order -- html/body prefixing bumps specificity enough to win outright. */
html body [data-testid="stChatInput"] > div {{
    background: {p['CARD']} !important;
    border-color: {p['BORDER']} !important;
}}
html body [data-testid="stChatInputTextArea"] {{
    color: {p['TEXT']} !important;
}}
html body [data-testid="stChatInputTextArea"]::placeholder {{
    color: {p['TEXT_SOFT']} !important;
}}
/* ---- Navigation items ----
   Streamlit's DOM (confirmed live) is:
     <a> > span (icon wrapper, always 1st child) + span (label wrapper, 2nd)
   with no stable class names on either (emotion-cache hashes), so the icon
   chip and label are targeted by structural position, not class -- and
   every state sets color on both the <a> AND its descendants, since a
   descendant's own explicit color always beats an ancestor's regardless
   of !important. */
[data-testid="stSidebarNav"] {{ padding-top: 4px; position: relative; z-index: 1; }}
[data-testid="stSidebarNav"] a {{
    display: flex !important; align-items: center; gap: 12px;
    margin: 3px 10px !important; padding: 8px 12px !important;
    border-radius: 12px; border: 1px solid transparent;
    color: {p['TEXT_SOFT']} !important;
    transition: background 220ms ease, border-color 220ms ease, transform 220ms ease, box-shadow 220ms ease;
}}
[data-testid="stSidebarNav"] a * {{ color: inherit !important; transition: color 220ms ease; }}
/* Icon chip -- the first child span, restyled into a compact rounded-square
   glass container (per spec: "compact rounded-square icon container, subtle
   glass background, thin translucent purple border, soft glow"). The emoji
   glyph itself keeps its native multi-color rendering (no icon library is
   installed, and CSS can't recolor emoji without fragile filter hacks) --
   only its container is themed. */
[data-testid="stSidebarNav"] a > span:first-child {{
    display: flex !important; align-items: center; justify-content: center;
    flex: 0 0 34px; width: 34px; height: 34px; font-size: 1.05rem;
    border-radius: 10px;
    background: {accent_rgba(0.08, p)} !important;
    border: 1px solid {accent_rgba(0.22, p)};
    transition: background 220ms ease, border-color 220ms ease, box-shadow 220ms ease;
}}
[data-testid="stSidebarNav"] a > span:nth-child(2) {{ font-size: 0.92rem; font-weight: 500; }}
[data-testid="stSidebarNav"] a:hover {{
    background: {accent_rgba(0.08, p)} !important;
    border-color: {accent_rgba(0.18, p)};
    transform: translateX(2px);
}}
[data-testid="stSidebarNav"] a:hover > span:first-child {{
    background: {accent_rgba(0.16, p)} !important;
    border-color: {accent_rgba(0.4, p)};
    box-shadow: 0 0 10px {accent_rgba(0.25, p)};
}}
[data-testid="stSidebarNav"] a:hover, [data-testid="stSidebarNav"] a:hover * {{ color: {p['TEXT']} !important; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{
    background: linear-gradient(135deg, {accent_rgba(0.18, p)} 0%, {accent2_rgba(0.10, p)} 100%) !important;
    border-color: {accent_rgba(0.45, p)};
    box-shadow: 0 0 0 1px {accent_rgba(0.2, p)}, 0 4px 18px {accent_rgba(0.22, p)};
    position: relative;
}}
[data-testid="stSidebarNav"] a[aria-current="page"], [data-testid="stSidebarNav"] a[aria-current="page"] * {{
    color: {p['TEXT']} !important;
    font-weight: 700;
}}
[data-testid="stSidebarNav"] a[aria-current="page"] > span:first-child {{
    background: {accent_rgba(0.28, p)} !important;
    border-color: {accent_rgba(0.55, p)};
    box-shadow: 0 0 12px {accent_rgba(0.35, p)};
}}
[data-testid="stSidebarNav"] a[aria-current="page"]::after {{
    content: "\\2726"; position: absolute; right: 14px; top: 50%; transform: translateY(-50%);
    color: {p['ACCENT2']}; font-size: 0.85rem; opacity: 0.85;
}}

/* ---- Brand block: tagline + divider, directly below the nav (the only
   available slot -- see sidebar_logo()'s docstring for why this can't sit
   under the logo itself). ---- */
.loreq-sidebar-tagline {{
    margin: 10px 18px 2px 18px; text-align: left;
    font-family: 'Playfair Display', serif; font-style: italic;
    font-size: 0.8rem; line-height: 1.35; color: {p['ACCENT2']}; opacity: 0.85;
}}
.loreq-sidebar-divider {{
    display: flex; align-items: center; gap: 8px;
    margin: 12px 18px 6px 18px;
}}
.loreq-sidebar-divider::before, .loreq-sidebar-divider::after {{
    content: ""; flex: 1; height: 1px;
    background: linear-gradient(90deg, {accent_rgba(0, p)}, {accent_rgba(0.4, p)}, {accent_rgba(0, p)});
}}
.loreq-sidebar-divider-mark {{ color: {p['ACCENT2']}; font-size: 0.7rem; opacity: 0.8; }}

/* ---- Quote card ---- */
.loreq-sidebar-quote {{
    position: relative; overflow: hidden;
    margin: 14px 14px 10px 14px;
    padding: 16px 18px;
    border-radius: 16px;
    background: linear-gradient(160deg, {accent_rgba(0.10, p)} 0%, {p['CARD']} 65%);
    border: 1px solid {accent_rgba(0.22, p)};
    box-shadow: 0 8px 22px {shadow_rgba(0.28, p)};
}}
.loreq-sidebar-quote-mark {{
    color: {p['ACCENT']}; opacity: 0.5; font-size: 1.8rem; font-family: 'Playfair Display', serif;
    line-height: 0.5; margin-bottom: 4px;
}}
.loreq-sidebar-quote-text {{
    font-family: 'Playfair Display', serif;
    color: {p['TEXT_SOFT']};
    font-size: 0.8rem;
    font-style: italic;
    line-height: 1.5;
}}
.loreq-sidebar-quote-author {{
    color: {p['ACCENT']};
    font-size: 0.72rem;
    font-weight: 600;
    margin-top: 8px;
}}

/* ---- Account chip + Log Out, directly below the nav (above the tagline)
   -- see render_sidebar_account()'s docstring. ---- */
.loreq-sidebar-account {{
    display: flex; align-items: center; gap: 8px;
    margin: 6px 18px 0 18px; padding: 8px 12px;
    border-radius: 12px;
    background: {p['CARD2']};
    border: 1px solid {p['BORDER']};
}}
.loreq-sidebar-account-avatar {{
    width: 26px; height: 26px; border-radius: 50%; flex-shrink: 0;
    background: linear-gradient(135deg, {p['ACCENT']} 0%, {p['ACCENT_DEEP']} 100%);
    display: flex; align-items: center; justify-content: center;
    color: #fff; font-weight: 700; font-size: 0.75rem;
}}
.loreq-sidebar-account-email {{
    color: {p['TEXT_SOFT']}; font-size: 0.75rem;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}}
div[data-testid="stSidebar"] .st-key-loreq_logout_btn button {{
    background: transparent !important;
    border: 1px solid {p['BORDER']} !important;
    color: {p['TEXT_SOFT']} !important;
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    padding: 0.2rem 0.6rem !important;
    border-radius: 8px !important;
    margin: 6px 18px 0 18px !important;
    width: calc(100% - 36px) !important;
}}
div[data-testid="stSidebar"] .st-key-loreq_logout_btn button:hover {{
    border-color: {p['ACCENT']} !important;
    color: {p['ACCENT']} !important;
}}
</style>
"""


def render_sidebar_account(email: str) -> None:
    """Small email chip + Log Out button, appended to st.sidebar directly
    below the nav and above the tagline/quote block (see app.py's call
    order). Purely additive, same append pattern as render_sidebar_extras()."""
    import html as html_lib

    import streamlit as st

    from logic import auth

    safe_email = html_lib.escape(email or "")
    initial = html_lib.escape((email or "?")[0].upper())
    with st.sidebar:
        st.markdown(
            '<div class="loreq-sidebar-account">'
            f'<div class="loreq-sidebar-account-avatar">{initial}</div>'
            f'<div class="loreq-sidebar-account-email">{safe_email}</div>'
            "</div>",
            unsafe_allow_html=True,
        )
        if st.button("Log Out", key="loreq_logout_btn"):
            auth.log_out()
            st.rerun()


def render_sidebar_extras() -> None:
    """Everything appended below the nav list: the tagline+divider brand
    strip (see sidebar_logo()'s docstring for why it can't sit under the
    logo itself) and the quote card. Nothing else currently writes to
    st.sidebar in this app, so this is purely additive and cannot collide
    with the auto-generated nav above it."""
    import streamlit as st

    with st.sidebar:
        st.markdown(
            '<div class="loreq-sidebar-tagline">Where Every Book<br>Finds Its Reader</div>'
            '<div class="loreq-sidebar-divider"><span class="loreq-sidebar-divider-mark">✦</span></div>'
            '<div class="loreq-sidebar-quote">'
            '<div class="loreq-sidebar-quote-mark">&#8220;</div>'
            '<div class="loreq-sidebar-quote-text">'
            "A reader lives a thousand lives before they die."
            "</div>"
            '<div class="loreq-sidebar-quote-author">— George R. R. Martin</div>'
            "</div>",
            unsafe_allow_html=True,
        )
