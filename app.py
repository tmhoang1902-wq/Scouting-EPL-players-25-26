"""EPL Scout 25/26 — Streamlit entry + page router."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import database as db  # noqa: E402
from data_pipeline import build_player_summary  # noqa: E402
from theme import brand_header, inject_home_slideshow, inject_theme  # noqa: E402

from components.player_hub import render_player_hub  # noqa: E402
from components.scouting import render_scouting  # noqa: E402
from components.watchlist import render_watchlist  # noqa: E402
from components.player_dashboard import render_player_dashboard  # noqa: E402


st.set_page_config(
    page_title="EPL Scout 25/26",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="collapsed",
)
inject_theme()


# ---------------------------------------------------------------------------
# Session / DB
# ---------------------------------------------------------------------------

def _init_session():
    defaults = {
        "view": "home",                # home | players | scouting | watchlist | player
        "selected_player_id": None,
        "watchlist_ids": set(),
        "scouting_metrics": {p: [] for p in ["Attack", "Midfielder",
                                             "Defender", "Goalkeeper"]},
        "scouting_position": "Attack",
        "scouting_results": None,
        "hub_page": 1,
        "_summary_dirty": False,
        "_dashboard_tab": "overview",
        "show_similar_modal": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


@st.cache_resource
def get_conn():
    db_path = str(APP_DIR / "data" / "epl_pro.db")
    infor = str(APP_DIR / "data" / "playersinfo.csv")
    stats = str(APP_DIR / "data" / "playerstats.csv")
    return db.init_db(db_path=db_path, infor_csv=infor, stats_csv=stats)


def _summary(conn) -> pd.DataFrame:
    if (st.session_state.get("player_summary") is None
            or st.session_state.get("_summary_dirty")):
        st.session_state["player_summary"] = build_player_summary(conn)
        st.session_state["_summary_dirty"] = False
    return st.session_state["player_summary"]


# ---------------------------------------------------------------------------
# Home page
# ---------------------------------------------------------------------------

def _action_card(slot, *, icon: str, title: str, desc: str, color: str,
                 tags: list[str], stats: list[tuple[str, str]],
                 cta: str, view_target: str):
    with slot:
        st.markdown(
            f"""
            <div class="ep-card ep-card-{color}">
                <div class="ep-card-icon {color}">{icon}</div>
                <div class="ep-card-title {color}">{title}</div>
                <div class="ep-card-desc">{desc}</div>
                <div style="margin-bottom:1rem;">
                    {''.join(f"<span class='ep-tag'>{t}</span>" for t in tags)}
                </div>
                <div class="ep-stat-row">
                    {''.join(
                        f"<div class='ep-stat'>"
                        f"<div class='ep-stat-val {color}'>{v}</div>"
                        f"<div class='ep-stat-lbl'>{lbl}</div>"
                        f"</div>" for v, lbl in stats
                    )}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(cta, key=f"home_cta_{view_target}",
                     use_container_width=True, type="primary"):
            st.session_state["view"] = view_target
            st.rerun()


def render_home(conn, summary: pd.DataFrame):
    inject_home_slideshow()
    brand_header(back_to=None)

    st.markdown(
        "<div style='text-align:center;padding:2rem 0 2.5rem 0;'>"
        "<div style='font-size:2.6rem;font-weight:900;letter-spacing:-0.02em;"
        "color:#ffffff;text-shadow:0 4px 24px rgba(0,0,0,0.6);'>"
        "Premier League Scout</div>"
        "<div style='color:var(--text-dim);font-size:1.05rem;margin-top:0.4rem;'>"
        "Browse players, define ideal profiles, build your shortlist for the 2025/26 season."
        "</div></div>",
        unsafe_allow_html=True,
    )

    total = len(summary)
    n_attack = int((summary["position"] == "Attack").sum())
    n_clubs = summary["current_club_name"].nunique()
    n_watch = len(st.session_state["watchlist_ids"])

    c1, c2, c3 = st.columns(3, gap="medium")
    _action_card(
        c1, icon="01", title="PLAYERS HUB", color="gold",
        desc="Browse, filter and discover every Premier League player. "
             "Deep stats, squad depth, and scouting reports.",
        tags=[f"{total} players", f"{n_clubs} clubs", "Live stats"],
        stats=[(f"{total}", "Players"), (f"{n_clubs}", "Clubs"),
               (f"{n_attack}", "Attack")],
        cta="Explore Players →", view_target="players",
    )
    _action_card(
        c2, icon="◎", title="SCOUTING", color="purple",
        desc="Define your ideal profile and find the best match using advanced "
             "positional stats and weighted scoring.",
        tags=["Role Filters", "Weighted Score", "Position Fit"],
        stats=[("TOPSIS", "Engine"), ("4", "Positions"),
               ("20+", "Metrics")],
        cta="Start Scouting →", view_target="scouting",
    )
    _action_card(
        c3, icon="☆", title="MY WATCHLIST", color="teal",
        desc="Manage your shortlist, add notes, and track top prospects.",
        tags=[f"{n_watch} tracked", "Notes", "Pitch view"],
        stats=[(f"{n_watch}", "Tracked"), ("CSV", "Export")],
        cta="Open Watchlist →", view_target="watchlist",
    )


# ---------------------------------------------------------------------------
# Main router
# ---------------------------------------------------------------------------

def main():
    _init_session()
    conn = get_conn()
    if not st.session_state["watchlist_ids"]:
        st.session_state["watchlist_ids"] = db.get_watchlist_ids(conn)
    summary = _summary(conn)

    view = st.session_state.get("view", "home")
    if view == "home":
        render_home(conn, summary)
    elif view == "players":
        brand_header(back_to="home")
        render_player_hub(conn, summary, st.session_state["watchlist_ids"])
    elif view == "scouting":
        brand_header(back_to="home")
        render_scouting(conn, summary)
    elif view == "watchlist":
        brand_header(back_to="home")
        render_watchlist(conn, summary)
    elif view == "player":
        # Player dashboard: back goes to wherever we came from (default players)
        back = st.session_state.get("_dashboard_back_to", "players")
        brand_header(back_to=back)
        pid = st.session_state.get("selected_player_id")
        if pid is None:
            st.warning("No player selected.")
            st.session_state["view"] = "players"
            st.rerun()
        else:
            render_player_dashboard(conn, int(pid), summary,
                                    st.session_state["watchlist_ids"])
    else:
        st.session_state["view"] = "home"
        st.rerun()


if __name__ == "__main__":
    main()
