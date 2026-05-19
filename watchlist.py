"""Watchlist — table with inline notes, multi-select delete, empty state."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
from utils import CANONICAL_POSITIONS


def _go_to_player(pid: int):
    st.session_state["selected_player_id"] = int(pid)
    st.session_state["view"] = "player"
    st.session_state["_dashboard_back_to"] = "watchlist"
    st.rerun()


def _empty_state():
    st.markdown(
        "<div class='ep-empty'>"
        "<div style='font-size:3rem;margin-bottom:0.6rem;'>☆</div>"
        "<div style='font-size:1.1rem;color:#cdd5e1;margin-bottom:0.4rem;'>"
        "Your watchlist is empty.</div>"
        "<div style='color:var(--text-dim);margin-bottom:1.2rem;'>"
        "Add players from the Players Hub.</div>"
        "</div>",
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns([2, 1.4, 2])
    with c2:
        if st.button("Go to Players Hub →", key="wl_go_hub",
                     use_container_width=True, type="primary"):
            st.session_state["view"] = "players"
            st.rerun()


def _filter_bar(wl: pd.DataFrame, summary: pd.DataFrame) -> dict:
    #st.markdown("<div class='ep-panel'>", unsafe_allow_html=True)
    cols = st.columns([2.5, 1.4, 1.6, 1])
    with cols[0]:
        search = st.text_input("Search", placeholder="Search in watchlist…",
                               key="wl_search")
    with cols[1]:
        position = st.selectbox(
            "Position", ["All Positions"] + CANONICAL_POSITIONS,
            key="wl_position",
        )
    with cols[2]:
        clubs = sorted(c for c in wl["current_club_name"].dropna().unique())
        club = st.selectbox("Club", ["All"] + clubs, key="wl_club")
    with cols[3]:
        st.markdown(
            "<div style='height:1.7rem;'></div>", unsafe_allow_html=True,
        )
        with st.popover("🗑 Delete All", use_container_width=True):
            st.warning("Remove every player from your watchlist?")
            if st.button("Yes, delete all", type="primary",
                         key="wl_clear_confirm"):
                db.clear_watchlist(st.session_state.get("_conn_ref"))
                st.session_state["watchlist_ids"] = set()
                st.rerun()
    #st.markdown("</div>", unsafe_allow_html=True)
    return {"search": search, "position": position, "club": club}


def _apply_filters(wl: pd.DataFrame, f: dict) -> pd.DataFrame:
    out = wl.copy()
    if f["search"]:
        out = out[out["name"].str.contains(f["search"], case=False, na=False)]
    if f["position"] != "All Positions":
        out = out[out["position"] == f["position"]]
    if f["club"] != "All":
        out = out[out["current_club_name"] == f["club"]]
    return out


def render_watchlist(conn, summary: pd.DataFrame):
    st.session_state["_conn_ref"] = conn
    st.markdown(
        "<div style='font-size:1.8rem;font-weight:800;color:var(--accent);"
        "letter-spacing:0.04em;margin-bottom:1rem;'>MY WATCHLIST</div>",
        unsafe_allow_html=True,
    )

    wl = db.get_watchlist(conn)
    if wl.empty:
        _empty_state()
        return

    wl = wl.merge(
        summary[["id_player", "position", "sub_position",
                 "current_club_name"]],
        on="id_player", how="left", suffixes=("", "_s"),
    )
    for c in ["position", "sub_position", "current_club_name"]:
        sc = f"{c}_s"
        if sc in wl.columns:
            wl[c] = wl[sc].combine_first(wl[c])
            wl = wl.drop(columns=sc)

    f = _filter_bar(wl, summary)
    filtered = _apply_filters(wl, f)
    if filtered.empty:
        st.info("No watchlist entries match the current filters.")
        return

    # Table header
    st.markdown(
       #"<div class='ep-panel' style='padding:0;margin-top:1rem;'>"
        "<div class='ep-table-header'>"
        "<div style='flex:3;'>Name</div>"
        "<div style='flex:2;'>Club</div>"
        "<div style='flex:2;'>Position</div>"
        "<div style='flex:3;'>Notes</div>"
        "<div style='flex:0.7;text-align:center;'>Delete</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    for _, row in filtered.iterrows():
        pid = int(row["id_player"])
        cols = st.columns([3, 2, 2, 3, 0.7])
        with cols[0]:
            if st.button(row["name"], key=f"wl_view_{pid}",
                         use_container_width=True, type="tertiary"):
                _go_to_player(pid)
        with cols[1]:
            st.markdown(
                f"<div style='padding-top:8px;color:#cdd5e1;'>"
                f"{row.get('current_club_name') or '—'}</div>",
                unsafe_allow_html=True,
            )
        with cols[2]:
            st.markdown(
                f"<div style='padding-top:8px;color:#cdd5e1;'>"
                f"{row.get('sub_position') or '—'}</div>",
                unsafe_allow_html=True,
            )
        with cols[3]:
            existing = row.get("notes") or ""
            existing = "" if pd.isna(existing) else str(existing)
            note_val = st.text_input(
                "notes",
                value=existing,
                key=f"wl_note_{pid}",
                placeholder="Add note…",
                label_visibility="collapsed",
            )
            if note_val != existing:
                db.update_watchlist_notes(conn, pid, note_val)
        with cols[4]:
            if st.button("🗑", key=f"wl_del_{pid}",
                         use_container_width=True):
                db.remove_from_watchlist(conn, pid)
                st.session_state["watchlist_ids"] = db.get_watchlist_ids(conn)
                st.rerun()

    #st.markdown("</div>", unsafe_allow_html=True)

    # Export
    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    csv = summary.merge(filtered[["id_player", "notes"]],
                        on="id_player", how="inner").to_csv(index=False)
    st.download_button(
        "📥 Export Watchlist (CSV)",
        data=csv.encode("utf-8"),
        file_name="watchlist.csv",
        mime="text/csv",
    )
