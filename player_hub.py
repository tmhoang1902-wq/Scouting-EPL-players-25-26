"""Players Hub — filter bar + table + pagination (Football-Manager style)."""
from __future__ import annotations

import math

import pandas as pd
import streamlit as st

import database as db
from utils import CANONICAL_POSITIONS, fmt_market_value


PAGE_SIZE = 12


def _go_to_player(pid: int):
    st.session_state["selected_player_id"] = int(pid)
    st.session_state["view"] = "player"
    st.session_state["_dashboard_back_to"] = "players"
    st.rerun()


def _filter_bar(summary: pd.DataFrame) -> dict:
    #st.markdown("<div class='ep-panel'>", unsafe_allow_html=True)
    cols = st.columns([1.2, 1.4, 1.6, 2])
    with cols[0]:
        pos = st.selectbox(
            "Position",
            options=["All"] + CANONICAL_POSITIONS,
            key="ph_position",
        )
    with cols[1]:
        clubs = sorted(c for c in summary["current_club_name"].dropna().unique())
        club = st.selectbox(
            "Club", options=["All"] + clubs, key="ph_club",
        )
    with cols[2]:
        mv = pd.to_numeric(summary["market_value_in_eur"], errors="coerce").dropna()
        if not mv.empty:
            mv_min, mv_max = int(mv.min()), int(mv.max())
            step = max(500_000, (mv_max - mv_min) // 100 or 500_000)
            mv_range = st.slider(
                f"Market Value (€{mv_min/1_000_000:.0f}M – €{mv_max/1_000_000:.0f}M)",
                min_value=mv_min, max_value=mv_max,
                value=(mv_min, mv_max), step=step,
                key="ph_mv",
                format="€%d",
            )
        else:
            mv_range = None
    with cols[3]:
        search = st.text_input(
            "Search", placeholder="Search by name…", key="ph_search",
        )
    #st.markdown("</div>", unsafe_allow_html=True)
    return {"position": pos, "club": club, "mv": mv_range, "search": search}


def _apply_filters(df: pd.DataFrame, f: dict) -> pd.DataFrame:
    out = df.copy()
    if f["position"] != "All":
        out = out[out["position"] == f["position"]]
    if f["club"] != "All":
        out = out[out["current_club_name"] == f["club"]]
    if f["mv"]:
        lo, hi = f["mv"]
        mvs = pd.to_numeric(out["market_value_in_eur"], errors="coerce")
        out = out[((mvs >= lo) & (mvs <= hi)) | mvs.isna()]
    if f["search"]:
        out = out[out["name"].str.contains(f["search"], case=False, na=False)]
    return out


def _table(conn, df: pd.DataFrame, watchlist_ids: set[int], page: int):
    total = len(df)
    page_count = max(1, math.ceil(total / PAGE_SIZE))
    page = max(1, min(page, page_count))
    start = (page - 1) * PAGE_SIZE
    page_df = df.iloc[start:start + PAGE_SIZE]

    # Header
    st.markdown(
        #"<div class='ep-panel' style='padding:0;'>"
        "<div class='ep-table-header'>"
        "<div style='flex:3;'>Name</div>"
        "<div style='flex:2;'>Position</div>"
        "<div style='flex:2;'>Club</div>"
        "<div style='flex:1.4;text-align:right;'>Market Value</div>"
        "<div style='flex:0.6;text-align:center;'>Watchlist</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    # Rows
    for _, row in page_df.iterrows():
        pid = int(row["id_player"])
        in_wl = pid in watchlist_ids
        cols = st.columns([3, 2, 2, 1.4, 0.6])
        with cols[0]:
            if st.button(
                row["name"], key=f"ph_name_{pid}", type="tertiary",
                use_container_width=True,
            ):
                _go_to_player(pid)
        with cols[1]:
            sub = row.get("sub_position") or "—"
            st.markdown(
                f"<div style='padding-top:8px;color:#cdd5e1;'>{sub}</div>",
                unsafe_allow_html=True,
            )
        with cols[2]:
            club = row.get("current_club_name") or "—"
            st.markdown(
                f"<div style='padding-top:8px;color:#cdd5e1;'>{club}</div>",
                unsafe_allow_html=True,
            )
        with cols[3]:
            st.markdown(
                f"<div style='padding-top:8px;text-align:right;color:var(--accent);"
                f"font-weight:600;'>{fmt_market_value(row.get('market_value_in_eur'))}"
                f"</div>",
                unsafe_allow_html=True,
            )
        with cols[4]:
            label = "★" if in_wl else "☆"
            if st.button(label, key=f"ph_star_{pid}",
                         use_container_width=True):
                if in_wl:
                    db.remove_from_watchlist(conn, pid)
                else:
                    db.add_to_watchlist(conn, pid)
                st.session_state["watchlist_ids"] = db.get_watchlist_ids(conn)
                st.rerun()

    #st.markdown("</div>", unsafe_allow_html=True)

    # Footer / pagination
    f1, f2 = st.columns([3, 2])
    with f1:
        st.markdown(
            f"<div style='color:var(--text-dim);padding-top:8px;'>"
            f"Showing <b>{start+1}–{min(start+PAGE_SIZE,total)}</b> of "
            f"<b>{total}</b> players</div>",
            unsafe_allow_html=True,
        )
    with f2:
        nav = st.columns([1, 2, 1])
        with nav[0]:
            if st.button("← Prev", key="ph_prev",
                         disabled=(page <= 1), use_container_width=True):
                st.session_state["hub_page"] = page - 1
                st.rerun()
        with nav[1]:
            st.markdown(
                f"<div style='text-align:center;padding-top:8px;color:var(--accent);"
                f"font-weight:600;'>Page {page} / {page_count}</div>",
                unsafe_allow_html=True,
            )
        with nav[2]:
            if st.button("Next →", key="ph_next",
                         disabled=(page >= page_count), use_container_width=True):
                st.session_state["hub_page"] = page + 1
                st.rerun()


def render_player_hub(conn, summary: pd.DataFrame, watchlist_ids: set[int]):
    st.markdown(
        "<div style='font-size:1.8rem;font-weight:800;color:var(--accent);"
        "letter-spacing:0.04em;margin-bottom:1rem;'>PLAYERS HUB</div>",
        unsafe_allow_html=True,
    )
    f = _filter_bar(summary)
    filtered = _apply_filters(summary, f).sort_values(
        "market_value_in_eur", ascending=False, na_position="last",
    )
    if filtered.empty:
        st.info("No players match the current filters.")
        return
    _table(conn, filtered, watchlist_ids, st.session_state.get("hub_page", 1))
