"""Role Search — stepwise position → metric sliders → ranked results."""

from __future__ import annotations



import pandas as pd

import streamlit as st



from algorithms import run_topsis

from utils import (

    COST_COLS,

    POSITION_COLS,

    display_name,

    fmt_market_value,

)





POSITION_GROUPS = [

    ("Forward", "Attack"),

    ("Midfielder", "Midfielder"),

    ("Defender", "Defender"),

    ("Goalkeeper", "Goalkeeper"),

]





# Recommended starting metrics per position (5 sliders → tweak from 50)

DEFAULT_METRICS = {

    "Attack": [

        "expected_goals_per_90", "expected_assists_per_90",

        "expected_goal_involvements_per_90", "threat", "creativity",

    ],

    "Midfielder": [

        "expected_goal_involvements_per_90", "creativity", "influence",

        "defensive_contribution_per_90", "expected_assists_per_90",

    ],

    "Defender": [

        "clean_sheets_per_90", "defensive_contribution_per_90",

        "tackles", "clearances_blocks_interceptions", "recoveries",

    ],

    "Goalkeeper": [

        "saves_per_90", "clean_sheets_per_90", "expected_goals_conceded_per_90",

        "goals_conceded_per_90", "influence",

    ],

}





def _go_to_player(pid: int):

    st.session_state["selected_player_id"] = int(pid)

    st.session_state["view"] = "player"

    st.session_state["_dashboard_back_to"] = "scouting"

    st.rerun()





def _ensure_default_metrics(position: str):

    state = st.session_state["scouting_metrics"]

    if not state.get(position):

        state[position] = [

            {"col": col, "weight": 50.0, "is_cost": col in COST_COLS}

            for col in DEFAULT_METRICS.get(position, [])

        ]





def _add_metric_row(position: str):

    state = st.session_state["scouting_metrics"][position]

    chosen = {m["col"] for m in state}

    available = [

        c for c in POSITION_COLS.get(position, {}).get("cumulative", [])

        + POSITION_COLS.get(position, {}).get("running_avg", [])

        if c not in chosen and c != "goals_plus_assists"

    ]

    with st.popover("➕ Add Metric", use_container_width=True):

        if not available:

            st.info("All metrics already added.")

            return

        new_col = st.selectbox(

            "Metric",

            options=available,

            format_func=display_name,

            key=f"add_metric_select_{position}",

        )

        if st.button("Add", key=f"add_metric_confirm_{position}"):

            state.append({

                "col": new_col, "weight": 50.0,

                "is_cost": new_col in COST_COLS,

            })

            st.rerun()





def _metric_sliders(position: str):

    state = st.session_state["scouting_metrics"][position]

    if not state:

        st.info("Add at least 2 metrics, then click Search.")

        return

    remove_idx = None

    for i, m in enumerate(state):

        cols = st.columns([3, 5, 1.4, 0.6])

        with cols[0]:

            st.markdown(

                f"<div style='padding-top:18px;'><b>{display_name(m['col'])}</b>"

                f"<div style='font-size:0.72rem;color:var(--text-dim);'>"

                f"{'Lower is better' if m['is_cost'] else 'Higher is better'}</div></div>",

                unsafe_allow_html=True,

            )

        with cols[1]:

            m["weight"] = st.slider(

                " ", 0.0, 100.0, float(m["weight"]), step=5.0,

                key=f"sl_{position}_{m['col']}",

                label_visibility="collapsed",

            )

            st.markdown(

                "<div class='ep-slider-row'><span>Avoid</span><span>Good</span></div>",

                unsafe_allow_html=True,

            )

        with cols[2]:

            label = "💰 Cost" if m["is_cost"] else "📈 Benefit"

            if st.button(label, key=f"flip_{position}_{m['col']}",

                         use_container_width=True):

                m["is_cost"] = not m["is_cost"]

                st.rerun()

        with cols[3]:

            if st.button("✕", key=f"rm_{position}_{m['col']}",

                         use_container_width=True):

                remove_idx = i

    if remove_idx is not None:

        state.pop(remove_idx)

        st.rerun()





def _results_table(ranked: pd.DataFrame):

    st.markdown(

        "<div style='font-size:1.2rem;font-weight:700;color:var(--accent);"

        "margin:1.4rem 0 0.6rem 0;letter-spacing:0.04em;'>SEARCH RESULTS</div>",

        unsafe_allow_html=True,

    )

    st.markdown(

        "<div class='ep-panel' style='padding:0;'>"

        "<div class='ep-table-header'>"

        "<div style='flex:0.7;'>Rank</div>"

        "<div style='flex:3;'>Player</div>"

        "<div style='flex:2.5;'>Club</div>"

        "<div style='flex:1.5;text-align:right;'>Market Value</div>"

        "<div style='flex:1.3;text-align:right;'>Match Score</div>"

        "</div>",

        unsafe_allow_html=True,

    )

    for _, row in ranked.head(15).iterrows():

        pid = int(row["id_player"])

        score = float(row["topsis_score"])

        rank = int(row["rank"])

        cols = st.columns([0.7, 3, 2.5, 1.5, 1.3])

        with cols[0]:

            st.markdown(

                f"<div style='padding-top:8px;color:var(--text-dim);"

                f"font-weight:700;'>#{rank}</div>",

                unsafe_allow_html=True,

            )

        with cols[1]:

            if st.button(row["name"], key=f"sc_view_{pid}",

                         use_container_width=True, type="tertiary"):

                _go_to_player(pid)

            st.caption(row.get("sub_position") or "")

        with cols[2]:

            st.markdown(

                f"<div style='padding-top:8px;color:#cdd5e1;'>"

                f"{row.get('current_club_name') or '—'}</div>",

                unsafe_allow_html=True,

            )

        with cols[3]:

            st.markdown(

                f"<div style='padding-top:8px;text-align:right;'>"

                f"{fmt_market_value(row.get('market_value_in_eur'))}</div>",

                unsafe_allow_html=True,

            )

        with cols[4]:

            st.markdown(

                f"<div style='padding-top:6px;text-align:right;'>"

                f"<span class='ep-match'>{score:.0f}%</span></div>",

                unsafe_allow_html=True,

            )

    st.markdown("</div>", unsafe_allow_html=True)





def render_scouting(conn, summary: pd.DataFrame):

    st.markdown(

        "<div style='font-size:1.8rem;font-weight:800;color:var(--accent);"

        "letter-spacing:0.04em;margin-bottom:1rem;'>FIND YOUR IDEAL PLAYER</div>",

        unsafe_allow_html=True,

    )



    with st.container():

        #st.markdown("<div class='ep-panel'>", unsafe_allow_html=True)
        # Step 1 — position group

        labels = [g[0] for g in POSITION_GROUPS]

        idx_for = {g[1]: i for i, g in enumerate(POSITION_GROUPS)}

        pos_label = st.selectbox(

            "Select Position Group",

            options=labels,

            index=idx_for.get(st.session_state["scouting_position"], 0),

            key="scouting_pos_label",

        )

        position = dict(POSITION_GROUPS)[pos_label]

        if position != st.session_state["scouting_position"]:

            st.session_state["scouting_position"] = position

            st.session_state["scouting_results"] = None

            st.rerun()

        _ensure_default_metrics(position)



        st.markdown(

            "<div style='font-size:1.1rem;font-weight:700;margin:1rem 0 0.6rem 0;'>"

            "Define Your Ideal Profile</div>",

            unsafe_allow_html=True,

        )

        _metric_sliders(position)

        st.markdown(

            "<div style='height:8px;'></div>", unsafe_allow_html=True,

        )

        ctrls = st.columns([2, 2, 1])

        with ctrls[0]:

            _add_metric_row(position)

        with ctrls[1]:

            if st.button("↺ Reset metrics",

                         key=f"reset_metrics_{position}",

                         use_container_width=True):

                st.session_state["scouting_metrics"][position] = []

                st.session_state["scouting_results"] = None

                st.rerun()

        with ctrls[2]:

            n = len(st.session_state["scouting_metrics"][position])

            st.markdown(

                f"<div style='text-align:right;color:var(--text-dim);"

                f"padding-top:8px;'>{n} metric{'s' if n != 1 else ''}</div>",

                unsafe_allow_html=True,

            )

        st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)

        state = st.session_state["scouting_metrics"][position]

        valid = len(state) >= 2

        if st.button("🔍  SEARCH", key="scouting_search",

                     disabled=not valid, type="primary",

                     use_container_width=True):

            eligible = summary[summary["position"] == position].copy()

            if "minutes_last_gw" in eligible.columns:

                eligible = eligible[

                    pd.to_numeric(eligible["minutes_last_gw"],

                                  errors="coerce").fillna(0) >= 45

                ]

            total = sum(m["weight"] for m in state) or 1.0

            metrics_norm = [

                {"col": m["col"], "weight": m["weight"] / total,

                 "is_cost": m["is_cost"]} for m in state

            ]

            st.session_state["scouting_results"] = run_topsis(

                eligible, metrics_norm,

            )

            st.rerun()

        #st.markdown("</div>", unsafe_allow_html=True)



    ranked = st.session_state.get("scouting_results")

    if ranked is not None:

        if ranked.empty:

            st.warning("No eligible players for this position group.")

        else:

            _results_table(ranked)

    else:

        st.markdown(

            "<div style='text-align:center;color:var(--text-dim);"

            "margin:1.4rem 0;font-size:0.95rem;'>"

            "Set your desired attributes and press <b>Search</b>.</div>",

            unsafe_allow_html=True,

        ) 

