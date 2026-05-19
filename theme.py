"""Theme module: injects the dark-stadium / yellow-accent CSS used app-wide."""
from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st


ACCENT = "#FFD93D"          # gold/yellow primary
ACCENT_HOVER = "#FFE36B"
BG_DEEP = "#08111B"
PANEL_BG = "rgba(15, 22, 34, 0.78)"
PANEL_BORDER = "rgba(255, 217, 61, 0.18)"
TEXT_DIM = "#9aa3b2"


def _data_uri(path: Path) -> str:
    if not path.exists():
        return ""
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    ext = path.suffix.lstrip(".").lower()
    if ext == "jpg":
        ext = "jpeg"
    return f"data:image/{ext};base64,{b64}"


def _bg_data_uri() -> str:
    return _data_uri(Path(__file__).parent / "assets" / "stadium_bg.jpg")


# Order shown in the home rotation
CLUB_BG_FILES = [
    "arsenal.jpg", "chelsea.jpg", "liverpool.jpg",
    "man_city.jpg", "man_united.jpg", "tottenham.jpg",
]
SLIDE_DURATION_S = 6   # seconds each image stays fully visible
FADE_S = 1.2           # crossfade duration


def inject_theme():
    bg_uri = _bg_data_uri()
    bg_css = (
        f"background-image: linear-gradient("
        f"rgba(8,17,27,0.55) 0%, "
        f"rgba(8,17,27,0.70) 60%, "
        f"rgba(8,17,27,0.82) 100%), "
        f"url('{bg_uri}');"
        if bg_uri
        else f"background: radial-gradient(circle at 50% 0%, #15233a 0%, {BG_DEEP} 70%);"
    )

    st.markdown(
        f"""
        <style>
        :root {{
            --accent: {ACCENT};
            --accent-hover: {ACCENT_HOVER};
            --panel-bg: {PANEL_BG};
            --panel-border: {PANEL_BORDER};
            --text-dim: {TEXT_DIM};
        }}

        /* Stadium background applied to whole app */
        html, body, [data-testid="stAppViewContainer"], .stApp {{
            background: transparent !important;
        }}
        [data-testid="stAppViewContainer"]::before {{
            content: "";
            position: fixed;
            inset: 0;
            z-index: -10;
            {bg_css}
            background-size: cover;
            background-position: center bottom;
            background-attachment: fixed;
        }}
        [data-testid="stHeader"] {{ background: transparent !important; }}
        [data-testid="stToolbar"] {{ display: none; }}

        section.main > div.block-container {{
            padding-top: 1.2rem;
            padding-bottom: 2rem;
            max-width: 1400px;
        }}

        /* Default text color */
        body, .stApp, p, span, div, label {{
            color: #e6edf3;
        }}

        /* App brand header */
        .ep-brand {{
            font-family: "Inter", system-ui, sans-serif;
            font-weight: 900;
            letter-spacing: 0.15em;
            font-size: 1.4rem;
            color: var(--accent);
            text-shadow: 0 0 18px rgba(255,217,61,0.25);
        }}
        .ep-brand-sub {{
            color: var(--text-dim);
            font-size: 0.85rem;
            font-weight: 500;
            letter-spacing: 0.04em;
        }}

        /* Glass panel */
        .ep-panel {{
            background: var(--panel-bg);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid var(--panel-border);
            border-radius: 14px;
            padding: 1.2rem 1.4rem;
        }}

        /* Home action cards — translucent so the rotating bg shows through */
        .ep-card {{
            background: linear-gradient(
                180deg,
                rgba(15,22,34,0.38) 0%,
                rgba(15,22,34,0.52) 100%
            );
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
            border: 1px solid var(--panel-border);
            border-radius: 18px;
            padding: 2rem 1.6rem;
            min-height: 340px;
            position: relative;
            overflow: hidden;
            transition: transform 0.18s ease, border-color 0.18s ease,
                        background 0.18s ease;
        }}
        .ep-card:hover {{
            transform: translateY(-3px);
            border-color: rgba(255,217,61,0.55);
            background: linear-gradient(
                180deg,
                rgba(15,22,34,0.48) 0%,
                rgba(15,22,34,0.62) 100%
            );
        }}
        .ep-card-gold {{
            border-top: 3px solid var(--accent);
            box-shadow: 0 12px 36px rgba(255,217,61,0.06);
        }}
        .ep-card-purple {{
            border-top: 3px solid #B57AFF;
            box-shadow: 0 12px 36px rgba(181,122,255,0.08);
        }}
        .ep-card-teal {{
            border-top: 3px solid #4FD1C5;
            box-shadow: 0 12px 36px rgba(79,209,197,0.08);
        }}
        .ep-card-icon {{
            display: inline-flex;
            width: 44px; height: 44px;
            align-items: center; justify-content: center;
            border-radius: 10px;
            font-size: 1.4rem;
            margin-bottom: 1rem;
        }}
        .ep-card-icon.gold {{
            background: rgba(255,217,61,0.12); color: var(--accent);
        }}
        .ep-card-icon.purple {{
            background: rgba(181,122,255,0.15); color: #C99BFF;
        }}
        .ep-card-icon.teal {{
            background: rgba(79,209,197,0.15); color: #6EE7DC;
        }}
        .ep-card-title {{
            font-size: 1.35rem; font-weight: 800; letter-spacing: 0.05em;
            text-transform: uppercase; margin-bottom: 0.4rem;
        }}
        .ep-card-title.gold {{ color: var(--accent); }}
        .ep-card-title.purple {{ color: #D6B6FF; }}
        .ep-card-title.teal {{ color: #7EEAE0; }}
        .ep-card-desc {{
            color: var(--text-dim); font-size: 0.92rem; line-height: 1.5;
            margin-bottom: 1.4rem;
        }}
        .ep-tag {{
            display: inline-block;
            background: rgba(255,255,255,0.06);
            border: 1px solid rgba(255,255,255,0.1);
            padding: 4px 10px;
            margin: 0 4px 6px 0;
            border-radius: 6px;
            font-size: 0.75rem;
            color: #d4dae3;
        }}
        .ep-stat-row {{
            display: flex; gap: 1.4rem; margin-top: auto;
        }}
        .ep-stat {{
            text-align: left;
        }}
        .ep-stat-val {{
            font-size: 1.5rem; font-weight: 800; color: var(--accent);
        }}
        .ep-stat-val.purple {{ color: #C99BFF; }}
        .ep-stat-val.teal {{ color: #6EE7DC; }}
        .ep-stat-lbl {{
            font-size: 0.7rem; text-transform: uppercase;
            letter-spacing: 0.08em; color: var(--text-dim);
        }}

        /* Streamlit buttons → primary = yellow */
        .stButton > button {{
            border-radius: 10px;
            font-weight: 600;
            border: 1px solid rgba(255,255,255,0.08);
            background: rgba(255,255,255,0.04);
            color: #e6edf3;
            transition: all 0.15s ease;
        }}
        .stButton > button:hover {{
            background: rgba(255,217,61,0.1);
            border-color: var(--accent);
            color: var(--accent);
        }}
        .stButton > button[kind="primary"] {{
            background: var(--accent);
            color: #1a1f2e;
            border: none;
            font-weight: 700;
        }}
        .stButton > button[kind="primary"]:hover {{
            background: var(--accent-hover);
            color: #1a1f2e;
        }}

        /* Inputs */
        .stSelectbox label, .stTextInput label, .stMultiSelect label,
        .stRadio label, .stSlider label, .stNumberInput label {{
            color: var(--text-dim) !important;
            font-size: 0.8rem !important;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            font-weight: 600;
        }}
        .stSelectbox > div > div, .stTextInput > div > div > input,
        .stNumberInput > div > div > input, .stMultiSelect > div > div {{
            background: rgba(15,22,34,0.78) !important;
            border-color: rgba(255,255,255,0.1) !important;
            border-radius: 8px;
            color: #e6edf3 !important;
        }}

        /* ----- Open dropdown / select listboxes ----- */
        div[data-baseweb="popover"] > div,
        div[data-baseweb="select"] [role="listbox"],
        ul[role="listbox"] {{
            background: #0F1828 !important;
            border: 1px solid rgba(255,217,61,0.25) !important;
            border-radius: 10px !important;
            box-shadow: 0 12px 32px rgba(0,0,0,0.55) !important;
            backdrop-filter: blur(14px);
        }}
        ul[role="listbox"] li,
        li[role="option"],
        div[role="option"] {{
            background: transparent !important;
            color: #E6EDF3 !important;
            padding: 8px 12px !important;
        }}
        ul[role="listbox"] li:hover,
        li[role="option"]:hover,
        div[role="option"]:hover,
        li[role="option"][aria-selected="true"],
        div[role="option"][aria-selected="true"] {{
            background: rgba(255,217,61,0.14) !important;
            color: var(--accent) !important;
        }}
        /* MultiSelect value chips */
        span[data-baseweb="tag"] {{
            background: rgba(255,217,61,0.18) !important;
            color: var(--accent) !important;
            border: 1px solid rgba(255,217,61,0.35) !important;
        }}

        /* ----- st.popover content body ----- */
        div[data-testid="stPopover"] > div,
        div[data-testid="stPopoverBody"],
        section[data-testid="stPopover"] {{
            background: #0F1828 !important;
            color: #E6EDF3 !important;
            border: 1px solid rgba(255,217,61,0.25) !important;
            border-radius: 12px !important;
        }}
        /* Streamlit's modern popover often uses this nested wrapper */
        div[data-baseweb="popover"] [data-testid="stVerticalBlock"] {{
            background: transparent !important;
        }}

        /* ----- st.dialog (modal) ----- */
        div[role="dialog"],
        div[data-testid="stModal"] > div > div,
        div[data-testid="stDialog"] > div > div {{
            background: #0F1828 !important;
            color: #E6EDF3 !important;
            border: 1px solid rgba(255,217,61,0.3) !important;
            border-radius: 14px !important;
            box-shadow: 0 24px 60px rgba(0,0,0,0.7) !important;
        }}
        div[role="dialog"] * {{
            color: inherit;
        }}
        /* Dialog backdrop darker */
        div[data-testid="stModalBackdrop"],
        div[data-baseweb="modal"] > div:first-child {{
            background: rgba(0,0,0,0.65) !important;
            backdrop-filter: blur(4px);
        }}

        /* ----- Slider track (extra belt-and-suspenders) ----- */
        .stSlider [data-baseweb="slider"] [role="slider"] {{
            background: var(--accent) !important;
            box-shadow: 0 0 0 4px rgba(255,217,61,0.22) !important;
            border: 2px solid #1a1f2e !important;
        }}
        /* The colored portion (track-fill) — multiple Streamlit versions */
        .stSlider div[data-baseweb="slider"] > div:nth-child(2),
        .stSlider div[data-baseweb="slider"] > div:nth-child(3) > div:first-child,
        .stSlider [data-testid="stSliderTrack"] > div:first-child {{
            background: var(--accent) !important;
        }}
        /* Slider tick value labels */
        .stSlider [data-baseweb="slider"] + div,
        [data-testid="stTickBarMin"], [data-testid="stTickBarMax"] {{
            color: var(--text-dim) !important;
        }}

        /* ----- Radio / Checkbox accent ----- */
        .stRadio [role="radiogroup"] label > div:first-child,
        .stCheckbox [data-baseweb="checkbox"] > div:first-child {{
            background-color: rgba(15,22,34,0.7) !important;
            border-color: rgba(255,255,255,0.2) !important;
        }}

        /* Data table */
        [data-testid="stDataFrame"] {{
            background: rgba(15,22,34,0.72);
            border: 1px solid var(--panel-border);
            border-radius: 12px;
        }}

        /* Tabs */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 4px;
            border-bottom: 1px solid rgba(255,255,255,0.06);
        }}
        .stTabs [data-baseweb="tab"] {{
            color: var(--text-dim);
            font-weight: 600;
            padding: 8px 14px;
            border-radius: 8px 8px 0 0;
        }}
        .stTabs [data-baseweb="tab"][aria-selected="true"] {{
            color: var(--accent) !important;
            background: rgba(255,217,61,0.06);
            border-bottom: 2px solid var(--accent);
        }}

        /* Player row in tables */
        .ep-player-row {{
            display: flex; align-items: center;
            padding: 12px 14px;
            border-bottom: 1px solid rgba(255,255,255,0.05);
        }}
        .ep-player-row:hover {{ background: rgba(255,217,61,0.04); }}
        .ep-table-header {{
            display: flex;
            padding: 10px 14px;
            border-bottom: 1px solid rgba(255,217,61,0.25);
            font-size: 0.72rem; text-transform: uppercase;
            letter-spacing: 0.08em; color: var(--text-dim);
            font-weight: 700;
        }}

        /* Match score pill (scouting / similar) */
        .ep-match {{
            display: inline-block;
            background: rgba(255,217,61,0.15);
            border: 1px solid rgba(255,217,61,0.35);
            color: var(--accent);
            padding: 3px 10px;
            font-weight: 700;
            border-radius: 12px;
            font-size: 0.85rem;
        }}

        /* Sidebar info card on player dashboard */
        .ep-bio {{
            background: rgba(15,22,34,0.78);
            border: 1px solid var(--panel-border);
            border-radius: 14px;
            padding: 1rem 1.2rem;
        }}
        .ep-bio-row {{
            display: flex; justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px dashed rgba(255,255,255,0.06);
        }}
        .ep-bio-row:last-child {{ border-bottom: none; }}
        .ep-bio-label {{
            color: var(--text-dim); font-size: 0.78rem;
            text-transform: uppercase; letter-spacing: 0.06em;
        }}
        .ep-bio-val {{ font-weight: 600; }}

        /* Empty state */
        .ep-empty {{
            text-align: center;
            padding: 4rem 2rem;
            background: rgba(15,22,34,0.62);
            border: 1px solid var(--panel-border);
            border-radius: 14px;
            margin: 2rem auto;
            max-width: 480px;
        }}

        /* Hide Streamlit chrome we don't want */
        #MainMenu, footer {{ visibility: hidden; }}

        /* Avoid → Good slider label */
        .ep-slider-row {{
            display: flex; justify-content: space-between;
            font-size: 0.72rem; text-transform: uppercase;
            color: var(--text-dim); letter-spacing: 0.05em;
            margin-top: -8px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def inject_home_slideshow():
    """Override the global background with a crossfading club-image rotation.

    Only call this from the home view. Builds N stacked layers (one per club),
    each cycling its opacity through a keyframe sequence offset by phase, so
    one image is always 'on' and the others are fading in/out smoothly.
    """
    clubs_dir = Path(__file__).parent / "assets" / "clubs"
    uris = [_data_uri(clubs_dir / f) for f in CLUB_BG_FILES]
    uris = [u for u in uris if u]
    if not uris:
        return

    n = len(uris)
    total = n * SLIDE_DURATION_S
    fade_pct = (FADE_S / total) * 100
    slot_pct = (SLIDE_DURATION_S / total) * 100  # =100/n

    # Build per-slot keyframes: each layer is visible from offset*slot to
    # (offset+1)*slot, with fade-in/out at the edges.
    layers_css = []
    keyframes_css = []
    for i, uri in enumerate(uris):
        start = i * slot_pct                               # fully visible
        end = start + slot_pct                             # start fading out
        # Wrap-around points
        in_start = (start - fade_pct) % 100                # begin fading in
        out_end = (end + fade_pct) % 100                   # finished fade-out
        # Build a sorted list of (percent, opacity) anchors. Handle wrap.
        anchors = []
        if in_start < start:
            anchors += [(in_start, 0.0), (start, 1.0)]
        else:
            anchors += [(0.0, 1.0 - (start) / fade_pct if start > 0 else 1.0),
                        (start, 1.0)]
        if end < out_end:
            anchors += [(end, 1.0), (out_end, 0.0)]
        else:
            anchors += [(end, 1.0), (100.0, 1.0 - (100.0 - end) / fade_pct)]
        # Default off everywhere else
        # Sort and dedupe
        anchors = sorted({round(p, 2): o for p, o in anchors}.items())
        kf = ", ".join(f"{p:.2f}% {{ opacity: {max(0.0, min(1.0, o)):.3f}; }}"
                       for p, o in anchors)
        # Insert 0% and 100% anchors at opacity 0 so off-times are dark
        kf_full = f"@keyframes ep-club-fade-{i} {{ "
        # Ensure 0% and 100% endpoints
        kf_dict = {0.0: 0.0, 100.0: 0.0}
        for p, o in anchors:
            kf_dict[p] = o
        kf_sorted = sorted(kf_dict.items())
        for p, o in kf_sorted:
            kf_full += f"{p:.2f}% {{ opacity: {max(0.0, min(1.0, o)):.3f}; }} "
        kf_full += "}"
        keyframes_css.append(kf_full)
        layers_css.append(
            f".ep-bg-layer-{i} {{ "
            f"background-image: url('{uri}'); "
            f"animation: ep-club-fade-{i} {total}s ease-in-out infinite; "
            f"animation-delay: 0s; "
            f"}}"
        )

    st.markdown(
        f"""
        <style>
        /* Hide the default stadium bg on home so the slideshow shows through */
        [data-testid="stAppViewContainer"]::before {{
            display: none !important;
        }}
        .ep-club-bg {{
            position: fixed; inset: 0; z-index: -10;
            overflow: hidden; background: #000;
        }}
        .ep-club-bg > div {{
            position: absolute; inset: 0;
            background-size: cover;
            background-position: center center;
            opacity: 0;
            will-change: opacity;
        }}
        /* Subtle Ken-Burns zoom across all layers */
        .ep-club-bg > div {{
            transform: scale(1.05);
            transition: transform {SLIDE_DURATION_S}s linear;
        }}
        /* Dark overlay so UI text stays readable */
        .ep-club-bg::after {{
            content: ""; position: absolute; inset: 0;
            background:
                linear-gradient(180deg,
                    rgba(8,17,27,0.55) 0%,
                    rgba(8,17,27,0.70) 50%,
                    rgba(8,17,27,0.88) 100%);
            pointer-events: none;
        }}
        {' '.join(layers_css)}
        {' '.join(keyframes_css)}
        </style>
        <div class="ep-club-bg">
            {''.join(f'<div class="ep-bg-layer-{i}"></div>' for i in range(n))}
        </div>
        """,
        unsafe_allow_html=True,
    )


def brand_header(back_to: str | None = None):
    """Top brand bar. Optional back button when on a subpage."""
    cols = st.columns([6, 1])
    with cols[0]:
        st.markdown(
            "<div class='ep-brand'>EPL SCOUT 25/26 "
            "<span class='ep-brand-sub'>Player Analysis &amp; Scouting</span></div>",
            unsafe_allow_html=True,
        )
    with cols[1]:
        if back_to is not None:
            if st.button("← Back", key=f"back_{back_to}",
                         use_container_width=True):
                st.session_state["view"] = back_to
                st.session_state["selected_player_id"] = None
                st.rerun()
    st.markdown(
        "<div style='height:1px;background:linear-gradient(90deg,"
        "rgba(255,217,61,0.4),transparent);margin:0.4rem 0 1.2rem 0;'></div>",
        unsafe_allow_html=True,
    )
