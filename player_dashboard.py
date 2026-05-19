"""Player Dashboard — full-page view with sidebar bio + tabbed main area."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import database as db
from algorithms import find_similar_players
from data_pipeline import per_gw_records
from pdf_export import export_player_pdf
from utils import (
    POSITION_COLS,
    RADAR_AXES,
    calc_age,
    classify_news,
    display_name,
    fmt_market_value,
    fmt_text,
    load_avatar,
    player_initials,
)


# ---------------------------------------------------------------------------
# Sidebar (left column): bio
# ---------------------------------------------------------------------------

def _bio_row(label: str, value: str) -> str:
    return (
        f"<div class='ep-bio-row'>"
        f"<span class='ep-bio-label'>{label}</span>"
        f"<span class='ep-bio-val'>{value}</span>"
        f"</div>"
    )


def _sidebar(conn, info: dict, summary_row: pd.Series,
             watchlist_ids: set[int]):
    pid = int(info["id_player"])
    in_wl = pid in watchlist_ids
    # Avatar
    img = load_avatar(info.get("image_url"),
                      initials=player_initials(info.get("name")),
                      size=(260, 260), try_remote=True)
    st.image(img, use_container_width=True)
    # Bio block
    age = calc_age(info.get("date_of_birth"))
    height = info.get("height_in_cm")
    height_str = (f"{int(height)} cm"
                  if height not in (None, "") and not pd.isna(height) else "N/A")
    rows_html = "".join([
        _bio_row("Nationality", fmt_text(info.get("country_of_citizenship"))),
        _bio_row("Age", str(age) if age is not None else "N/A"),
        _bio_row("Height", height_str),
        _bio_row("Club", fmt_text(info.get("current_club_name"))),
        _bio_row("Position", fmt_text(info.get("position"))),
        _bio_row("Role", fmt_text(info.get("sub_position"))),
        _bio_row("Foot", fmt_text(info.get("foot")).title()),
        _bio_row("Contract Until", fmt_text(info.get("contract_expiration_date"))),
        _bio_row("Market Value",
                 f"<span style='color:var(--accent);'>"
                 f"{fmt_market_value(info.get('market_value_in_eur'))}</span>"),
    ])
    st.markdown(f"<div class='ep-bio' style='margin-top:0.6rem;'>{rows_html}"
                f"</div>", unsafe_allow_html=True)

    # News badge if any
    news_class = classify_news(summary_row.get("latest_news"))
    if news_class["status"] != "available":
        st.markdown(
            f"<div style='margin-top:0.6rem;background:rgba(255,180,80,0.1);"
            f"border:1px solid rgba(255,180,80,0.3);border-radius:10px;"
            f"padding:8px 10px;color:#FFB85A;font-weight:600;'>"
            f"{news_class['icon']} {news_class['label']}</div>",
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height:0.6rem;'></div>", unsafe_allow_html=True)
    # Watchlist toggle
    if in_wl:
        if st.button("✓  In Watchlist", key="dash_wl_remove",
                     use_container_width=True):
            db.remove_from_watchlist(conn, pid)
            st.session_state["watchlist_ids"] = db.get_watchlist_ids(conn)
            st.rerun()
    else:
        if st.button("☆  Add to Watchlist", key="dash_wl_add",
                     use_container_width=True, type="primary"):
            db.add_to_watchlist(conn, pid)
            st.session_state["watchlist_ids"] = db.get_watchlist_ids(conn)
            st.rerun()

    # External link
    url = info.get("url")
    if url and not pd.isna(url):
        st.link_button("🔗 Transfermarkt", url, use_container_width=True)

    # PDF
    if st.button("📄 Generate PDF Report", key="dash_pdf",
                 use_container_width=True):
        stats_df = db.get_player_stats(conn, pid)
        pdf_bytes = export_player_pdf(info, summary_row.to_dict(), stats_df)
        st.session_state["_pdf_bytes"] = pdf_bytes
        st.session_state["_pdf_name"] = (
            f"{info.get('name', 'player').replace(' ', '_')}_report.pdf"
        )
    if st.session_state.get("_pdf_bytes"):
        st.download_button(
            "⬇ Download PDF",
            data=st.session_state["_pdf_bytes"],
            file_name=st.session_state.get("_pdf_name", "player_report.pdf"),
            mime="application/pdf",
            key="dash_pdf_dl",
            use_container_width=True,
        )


# ---------------------------------------------------------------------------
# Right column — header + tabs
# ---------------------------------------------------------------------------

def _header(info: dict):
    st.markdown(
        f"<div style='font-size:2rem;font-weight:800;color:#fff;'>"
        f"{info.get('name', '?')}</div>"
        f"<div style='color:var(--text-dim);font-size:0.95rem;margin-bottom:0.6rem;'>"
        f"{fmt_text(info.get('current_club_name'))}  ·  "
        f"{fmt_text(info.get('position'))}</div>",
        unsafe_allow_html=True,
    )


def _tab_selector():
    tabs = [("overview", "Overview"),
            ("records", "GW Records"),
            ("performance", "Performance")]
    cols = st.columns([1, 1, 1, 3])
    for i, (key, label) in enumerate(tabs):
        with cols[i]:
            active = st.session_state.get("_dashboard_tab", "overview") == key
            label_show = f"●  {label}" if active else label
            btn_type = "primary" if active else "secondary"
            if st.button(label_show, key=f"tab_{key}",
                         use_container_width=True, type=btn_type):
                st.session_state["_dashboard_tab"] = key
                st.rerun()


# ---------------------------------------------------------------------------
# Overview tab
# ---------------------------------------------------------------------------

def _percentile(series: pd.Series, value) -> float:
    """Return rank-percentile of value within series, 0-100. NaN-safe."""
    if value is None or pd.isna(value):
        return 0.0
    clean = pd.to_numeric(series, errors="coerce").dropna()
    if clean.empty:
        return 0.0
    # Position of value among ranked values
    rank = (clean < value).sum() + 0.5 * (clean == value).sum()
    pct = (rank / len(clean)) * 100
    return float(max(0.0, min(100.0, pct)))


def _radar_chart(position: str, summary: pd.DataFrame,
                 summary_row: pd.Series) -> go.Figure:
    axes = RADAR_AXES.get(position, [])
    if not axes:
        return go.Figure()
    same_pool = summary[summary["position"] == position]
    labels, player_pct, raw_vals = [], [], []
    for col in axes:
        labels.append(display_name(col))
        pool = same_pool[col] if col in same_pool.columns else pd.Series(dtype=float)
        pv = summary_row.get(col)
        pct = _percentile(pool, pv)
        player_pct.append(pct)
        raw_vals.append("N/A" if (pv is None or pd.isna(pv))
                        else (f"{float(pv):.1f}" if isinstance(pv, (int, float))
                              else str(pv)))

    # Hover labels include both raw value and percentile
    hover = [
        f"<b>{lbl}</b><br>Value: {rv}<br>Rank: top {100-p:.0f}%"
        for lbl, rv, p in zip(labels, raw_vals, player_pct)
    ]
    hover.append(hover[0])  # close the loop

    avg = [50.0] * len(axes)  # "average player" reference (50th percentile)

    fig = go.Figure()
    # Average baseline (light grey ring)
    fig.add_trace(go.Scatterpolar(
        r=avg + [avg[0]],
        theta=labels + [labels[0]],
        fill="toself",
        fillcolor="rgba(255,255,255,0.05)",
        line=dict(color="rgba(255,255,255,0.25)", width=1, dash="dot"),
        name="League Average",
        hoverinfo="skip",
    ))
    # Player polygon
    fig.add_trace(go.Scatterpolar(
        r=player_pct + [player_pct[0]],
        theta=labels + [labels[0]],
        fill="toself",
        fillcolor="rgba(255,217,61,0.45)",
        line=dict(color="#FFD93D", width=3),
        marker=dict(size=8, color="#FFD93D",
                    line=dict(color="#1a1f2e", width=1.5)),
        name="Player",
        text=hover,
        hovertemplate="%{text}<extra></extra>",
    ))
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(8,17,27,0.55)",
            radialaxis=dict(
                visible=True, range=[0, 100],
                showticklabels=False,
                gridcolor="rgba(255,255,255,0.12)",
                tickvals=[20, 40, 60, 80, 100],
            ),
            angularaxis=dict(
                gridcolor="rgba(255,255,255,0.14)",
                tickfont=dict(color="#e6edf3", size=12),
                rotation=90, direction="clockwise",
            ),
        ),
        showlegend=True,
        legend=dict(
            orientation="h", y=-0.08, x=0.5, xanchor="center",
            font=dict(color="#9aa3b2", size=11),
            bgcolor="rgba(0,0,0,0)",
        ),
        height=380,
        margin=dict(l=40, r=40, t=20, b=40),
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def _stat_card(label: str, value: str) -> str:
    return (
        f"<div style='background:rgba(15,22,34,0.6);"
        f"border:1px solid rgba(255,255,255,0.06);"
        f"border-radius:10px;padding:14px 12px;text-align:center;'>"
        f"<div style='font-size:0.7rem;text-transform:uppercase;"
        f"letter-spacing:0.08em;color:var(--text-dim);margin-bottom:6px;'>"
        f"{label}</div>"
        f"<div style='font-size:1.5rem;font-weight:800;color:var(--accent);'>"
        f"{value}</div>"
        f"</div>"
    )


def _overview(info: dict, summary: pd.DataFrame, summary_row: pd.Series):
    position = info.get("position") or "Attack"
    cols = st.columns([1.1, 1.4])
    with cols[0]:
        st.markdown(
            "<div style='font-size:1rem;font-weight:700;color:#e6edf3;'>"
            "Performance Radar</div>"
            "<div style='font-size:0.78rem;color:var(--text-dim);"
            "margin-bottom:0.4rem;'>"
            f"Percentile rank vs all {position}s · 100 = league best, 50 = average</div>",
            unsafe_allow_html=True,
        )
        st.plotly_chart(_radar_chart(position, summary, summary_row),
                        use_container_width=True, key="dash_radar")
        if st.button("🔍 Find Similar", key="open_similar",
                     use_container_width=True, type="primary"):
            st.session_state["show_similar_modal"] = True
            st.rerun()

    with cols[1]:
        st.markdown(
            "<div style='font-size:1rem;font-weight:700;color:#e6edf3;"
            "margin-bottom:0.6rem;'>Season Statistics</div>",
            unsafe_allow_html=True,
        )
        cols_map = POSITION_COLS.get(position, POSITION_COLS["Attack"])
        # Build a 4×N grid of stat cards
        items = []
        for col in cols_map["cumulative"][:12]:
            v = summary_row.get(col)
            decimals = 0 if col in {
                "minutes", "goals_scored", "assists", "saves",
                "clean_sheets", "goals_conceded", "own_goals",
                "penalties_saved", "penalties_missed", "yellow_cards",
                "red_cards", "starts", "defensive_contribution",
                "tackles", "clearances_blocks_interceptions", "recoveries",
            } else 1
            text = ("N/A" if v is None or pd.isna(v)
                    else (f"{int(v)}" if decimals == 0 else f"{float(v):.1f}"))
            items.append(_stat_card(display_name(col), text))
        for i in range(0, len(items), 4):
            row = items[i:i + 4]
            row_html = (
                "<div style='display:grid;grid-template-columns:repeat(4,1fr);"
                "gap:8px;margin-bottom:8px;'>"
                + "".join(row) +
                "</div>"
            )
            st.markdown(row_html, unsafe_allow_html=True)

    # Find Similar modal
    if st.session_state.get("show_similar_modal"):
        _similar_dialog(info, summary)


@st.dialog("Similar Players")
def _similar_dialog(info: dict, summary: pd.DataFrame):
    st.markdown(
        f"<div style='color:#cdd5e1;margin-bottom:0.6rem;font-size:0.92rem;'>"
        f"Players most similar to <b style='color:var(--accent);'>"
        f"{info.get('name')}</b><br>"
        f"<span style='color:var(--text-dim);font-size:0.82rem;'>"
        f"KNN candidate pool · ranked by cosine + Euclidean composite</span></div>",
        unsafe_allow_html=True,
    )
    similar = find_similar_players(int(info["id_player"]), summary, n=5)
    if similar.empty:
        st.info("Not enough players at the same position to compute similarity.")
    else:
        for _, row in similar.iterrows():
            pid = int(row["id_player"])
            pct = float(row["similarity_score"]) * 100
            if pct >= 80:
                pill_color = "#5BD0A8"
            elif pct >= 60:
                pill_color = "#FFD93D"
            elif pct >= 40:
                pill_color = "#FFB85A"
            else:
                pill_color = "#FF7676"
            st.markdown(
                f"<div style='background:rgba(255,255,255,0.04);"
                f"border:1px solid rgba(255,255,255,0.08);border-radius:10px;"
                f"padding:10px 14px;margin-bottom:8px;display:flex;"
                f"align-items:center;justify-content:space-between;gap:10px;'>"
                f"<div style='flex:3;'>"
                f"<div style='font-weight:700;color:#E6EDF3;'>{row['name']}</div>"
                f"<div style='font-size:0.78rem;color:var(--text-dim);'>"
                f"{row.get('current_club_name') or '—'} · "
                f"{row.get('sub_position') or '—'}</div>"
                f"</div>"
                f"<div style='flex:1.1;text-align:right;'>"
                f"<span style='background:rgba(255,217,61,0.12);"
                f"border:1px solid {pill_color};color:{pill_color};"
                f"padding:4px 12px;border-radius:14px;font-weight:700;"
                f"font-size:0.88rem;white-space:nowrap;'>"
                f"{pct:.0f}% match</span></div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if st.button(f"→ View {row['name']}", key=f"sim_{pid}",
                         use_container_width=True):
                st.session_state["selected_player_id"] = pid
                st.session_state["show_similar_modal"] = False
                st.rerun()
    st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
    if st.button("Close", key="close_similar", use_container_width=True):
        st.session_state["show_similar_modal"] = False
        st.rerun()


# ---------------------------------------------------------------------------
# GW Records tab
# ---------------------------------------------------------------------------

def _gw_records(info: dict, stats: pd.DataFrame, summary_row: pd.Series):
    if stats.empty:
        st.info("No stats available for this player yet.")
        return
    position = info.get("position") or "Attack"
    per_gw = per_gw_records(stats)
    cols_map = POSITION_COLS.get(position, POSITION_COLS["Attack"])
    chosen = ["gw", "minutes_gw"] + [
        c for c in cols_map["cumulative"]
        if c != "minutes" and c in per_gw.columns
    ]
    if "news" in per_gw.columns:
        chosen.append("news")
    df = per_gw[chosen].copy()
    df["news"] = df.get("news", pd.Series([""] * len(df))).apply(
        lambda v: classify_news(v)["label"] if (v is not None
                                                and not pd.isna(v)
                                                and str(v).strip()
                                                and str(v).lower() != "nan")
        else "✅ Available"
    )
    rename = {c: display_name(c) for c in df.columns if c != "news"}
    rename["news"] = "Availability"
    df = df.rename(columns=rename)

    def _hl(row):
        a = row.get("Availability", "")
        if "Suspended" in a or "Unknown" in a:
            return ["background-color: rgba(255,68,68,0.25); color: #fff"] * len(row)
        if "Doubt (25%)" in a or "Out -" in a:
            return ["background-color: rgba(255,153,0,0.2); color: #fff"] * len(row)
        if "Slight Doubt" in a:
            return ["background-color: rgba(255,221,0,0.18); color: #fff"] * len(row)
        return [""] * len(row)

    styled = df.style.apply(_hl, axis=1).format(precision=1, na_rep="–")
    st.dataframe(styled, use_container_width=True, hide_index=True,
                 height=440)

    # Legend
    st.markdown(
        "<div style='display:flex;gap:14px;margin-top:0.6rem;font-size:0.78rem;"
        "color:var(--text-dim);align-items:center;'>"
        "<span><span style='display:inline-block;width:10px;height:10px;"
        "background:#5BD0A8;border-radius:2px;'></span> Available</span>"
        "<span><span style='display:inline-block;width:10px;height:10px;"
        "background:#FFDD00;border-radius:2px;'></span> Slight Doubt</span>"
        "<span><span style='display:inline-block;width:10px;height:10px;"
        "background:#FF9900;border-radius:2px;'></span> Doubt / Returning</span>"
        "<span><span style='display:inline-block;width:10px;height:10px;"
        "background:#FF4444;border-radius:2px;'></span> Out / Suspended</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    # Footer metrics
    games = int((per_gw["minutes_gw"].fillna(0) > 0).sum())
    total_minutes = int(per_gw["minutes_gw"].fillna(0).sum())
    if position == "Goalkeeper":
        a1 = ("Total Saves", int(summary_row.get("saves") or 0))
        a2 = ("Total Clean Sheets", int(summary_row.get("clean_sheets") or 0))
    else:
        a1 = ("Total Goals", int(summary_row.get("goals_scored") or 0))
        a2 = ("Total Assists", int(summary_row.get("assists") or 0))
    m = st.columns(4)
    m[0].markdown(_stat_card("Games Played", str(games)),
                  unsafe_allow_html=True)
    m[1].markdown(_stat_card(a1[0], str(a1[1])), unsafe_allow_html=True)
    m[2].markdown(_stat_card(a2[0], str(a2[1])), unsafe_allow_html=True)
    m[3].markdown(_stat_card("Total Minutes", f"{total_minutes:,}"),
                  unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Performance tab
# ---------------------------------------------------------------------------

def _line_chart(per_gw: pd.DataFrame, ys: list[tuple[str, str, str]],
                title: str) -> go.Figure:
    """ys = [(col, label, color), ...]"""
    fig = go.Figure()
    for col, label, color in ys:
        if col in per_gw.columns:
            fig.add_trace(go.Scatter(
                x=per_gw["gw"], y=per_gw[col].fillna(0),
                mode="lines+markers", name=label,
                line=dict(color=color, width=2),
                marker=dict(size=6),
            ))
    fig.update_layout(
        title=dict(text=title, font=dict(color="#e6edf3", size=14)),
        height=260, margin=dict(l=24, r=24, t=44, b=24),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(title="GW", color="#9aa3b2",
                   gridcolor="rgba(255,255,255,0.06)"),
        yaxis=dict(color="#9aa3b2", gridcolor="rgba(255,255,255,0.06)"),
        legend=dict(orientation="h", y=-0.3, font=dict(color="#cdd5e1")),
    )
    return fig


def _bar_chart_minutes(per_gw: pd.DataFrame) -> go.Figure:
    colors = []
    for _, row in per_gw.iterrows():
        m = row.get("minutes_gw") or 0
        news = classify_news(row.get("news"))["status"]
        if news in {"suspended", "injured_out"}:
            colors.append("#FF4444")
        elif news in {"doubt", "injured_return"}:
            colors.append("#FF9900")
        elif m == 0:
            colors.append("#444C5C")
        else:
            colors.append("#FFD93D")
    fig = go.Figure(go.Bar(
        x=per_gw["gw"], y=per_gw["minutes_gw"].fillna(0),
        marker=dict(color=colors),
        hovertemplate="GW %{x}: %{y:.0f} min<extra></extra>",
    ))
    fig.update_layout(
        title=dict(text="Minutes Played per Gameweek",
                   font=dict(color="#e6edf3", size=14)),
        height=260, margin=dict(l=24, r=24, t=44, b=24),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(title="GW", color="#9aa3b2",
                   gridcolor="rgba(255,255,255,0.06)"),
        yaxis=dict(title="Minutes", color="#9aa3b2",
                   gridcolor="rgba(255,255,255,0.06)"),
    )
    return fig


def _performance(info: dict, stats: pd.DataFrame):
    if stats.empty:
        st.info("No stats available for this player yet.")
        return
    per_gw = per_gw_records(stats)
    if "goals_scored" in per_gw.columns and "assists" in per_gw.columns:
        per_gw["goals_plus_assists"] = (per_gw["goals_scored"].fillna(0)
                                        + per_gw["assists"].fillna(0))
    position = info.get("position") or "Attack"

    st.plotly_chart(_bar_chart_minutes(per_gw),
                    use_container_width=True, key="perf_minutes")

    if position == "Goalkeeper":
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(
                _line_chart(per_gw, [
                    ("saves", "Saves", "#FFD93D"),
                    ("clean_sheets", "Clean Sheets", "#5BD0A8"),
                ], "Saves & Clean Sheets per GW"),
                use_container_width=True, key="perf_gk1",
            )
        with c2:
            st.plotly_chart(
                _line_chart(per_gw, [
                    ("expected_goals_conceded", "xGC", "#FFB85A"),
                    ("goals_conceded", "Goals Conceded", "#FF7676"),
                ], "Goals vs Expected Goals Conceded"),
                use_container_width=True, key="perf_gk2",
            )
    else:
        c1, c2 = st.columns(2)
        with c1:
            st.plotly_chart(
                _line_chart(per_gw, [
                    ("goals_scored", "Goals", "#FFD93D"),
                    ("expected_goals", "Expected Goals", "#FFB85A"),
                ], "Goals vs Expected Goals"),
                use_container_width=True, key="perf_l1",
            )
        with c2:
            st.plotly_chart(
                _line_chart(per_gw, [
                    ("assists", "Assists", "#5BD0A8"),
                    ("expected_assists", "Expected Assists", "#6FA9F0"),
                ], "Assists vs Expected Assists"),
                use_container_width=True, key="perf_l2",
            )
        c3, c4 = st.columns(2)
        with c3:
            st.plotly_chart(
                _line_chart(per_gw, [
                    ("influence", "Influence", "#B57AFF"),
                    ("creativity", "Creativity", "#5BD0A8"),
                    ("threat", "Threat", "#FF7676"),
                ], "ICT Index Components per GW"),
                use_container_width=True, key="perf_l3",
            )
        with c4:
            st.plotly_chart(
                _line_chart(per_gw, [
                    ("defensive_contribution", "Def. Contribution", "#FFD93D"),
                    ("tackles", "Tackles", "#6FA9F0"),
                    ("recoveries", "Recoveries", "#5BD0A8"),
                ], "Defensive Output per GW"),
                use_container_width=True, key="perf_l4",
            )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def render_player_dashboard(conn, id_player: int, summary: pd.DataFrame,
                            watchlist_ids: set[int]):
    info = db.get_player_by_id(conn, id_player)
    if not info:
        st.error("Player not found.")
        return
    summary_rows = summary[summary["id_player"] == id_player]
    summary_row = (summary_rows.iloc[0] if not summary_rows.empty
                   else pd.Series(dtype=object))
    stats = db.get_player_stats(conn, id_player)

    sidebar, main = st.columns([1, 3], gap="medium")
    with sidebar:
        _sidebar(conn, info, summary_row, watchlist_ids)
    with main:
        _header(info)
        _tab_selector()
        tab = st.session_state.get("_dashboard_tab", "overview")
        st.markdown("<div style='height:0.6rem;'></div>",
                    unsafe_allow_html=True)
        if tab == "overview":
            _overview(info, summary, summary_row)
        elif tab == "records":
            _gw_records(info, stats, summary_row)
        elif tab == "performance":
            _performance(info, stats)
