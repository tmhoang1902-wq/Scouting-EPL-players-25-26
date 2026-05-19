"""CSV → normalized DataFrame logic and player_summary builder."""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from utils import (
    CUMULATIVE_COLS,
    POSITION_NORM,
    RUNNING_AVG_COLS,
    SUBPOSITION_NORM,
)

INFOR_DROP_COLS = [
    "last_season",
    "current_club_id",
    "current_club_domestic_competition_id",
    "current_club_name.1",
]

STATS_DROP_COLS = ["first_name", "last_name", "name", "news_added"]


def _strip_str_cols(df: pd.DataFrame) -> pd.DataFrame:
    for c in df.select_dtypes(include="object").columns:
        df[c] = df[c].astype("object").map(
            lambda v: v.strip() if isinstance(v, str) else v
        )
    return df


def normalize_infor(df: pd.DataFrame) -> pd.DataFrame:
    """Clean & normalize the infor CSV before DB insert."""
    df = df.copy()
    # Drop columns (only those present; pandas auto-suffixes duplicate names)
    for col in INFOR_DROP_COLS:
        if col in df.columns:
            df = df.drop(columns=col)
    # Position normalization
    if "position" in df.columns:
        df["position"] = df["position"].replace(POSITION_NORM)
    if "sub_position" in df.columns:
        df["sub_position"] = df["sub_position"].replace(SUBPOSITION_NORM)
    df = _strip_str_cols(df)
    # Make sure market_value NaNs survive as None for SQLite
    if "market_value_in_eur" in df.columns:
        df["market_value_in_eur"] = df["market_value_in_eur"].astype("Int64")
    if "height_in_cm" in df.columns:
        df["height_in_cm"] = df["height_in_cm"].astype("Int64")
    # Source data has duplicate id_player rows (data-quality quirk).
    # Keep the first occurrence so PRIMARY KEY holds.
    if "id_player" in df.columns:
        df = df.drop_duplicates(subset=["id_player"], keep="first")
    return df


def normalize_stats(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in STATS_DROP_COLS:
        if col in df.columns:
            df = df.drop(columns=col)
    if "news" in df.columns:
        df["news"] = df["news"].map(
            lambda v: v.strip() if isinstance(v, str) else v
        )
    df = df.sort_values(["id_player", "gw"]).reset_index(drop=True)
    # Source data has duplicate (id_player, gw) rows for at least one player.
    # Keep first occurrence so the UNIQUE constraint holds.
    df = df.drop_duplicates(subset=["id_player", "gw"], keep="first")
    return df


# ---------------------------------------------------------------------------
# Player summary builder
# ---------------------------------------------------------------------------

def _last_non_null(series: pd.Series):
    s = series.dropna()
    if s.empty:
        return None
    return s.iloc[-1]


def _summarize_one_player(group: pd.DataFrame) -> pd.Series:
    g = group.sort_values("gw")
    out: dict = {}
    for col in CUMULATIVE_COLS:
        if col in g.columns:
            out[col] = g[col].iloc[-1] if len(g) else None
    for col in RUNNING_AVG_COLS:
        if col in g.columns:
            out[col] = _last_non_null(g[col])
    # Last GW played
    out["latest_gw"] = int(g["gw"].iloc[-1]) if "gw" in g.columns else None
    # Latest news (highest gw)
    out["latest_news"] = g["news"].iloc[-1] if "news" in g.columns else None
    # Minutes last GW = diff between last two GWs (or full minutes if only 1 GW)
    if "minutes" in g.columns and len(g) > 0:
        if len(g) == 1:
            out["minutes_last_gw"] = g["minutes"].iloc[0]
        else:
            diffs = g["minutes"].diff()
            last_diff = diffs.iloc[-1]
            out["minutes_last_gw"] = (
                g["minutes"].iloc[-1] if pd.isna(last_diff) else last_diff
            )
    else:
        out["minutes_last_gw"] = None
    # Convenience: goals + assists for midfielder cards
    g_ga = (out.get("goals_scored") or 0) + (out.get("assists") or 0)
    out["goals_plus_assists"] = g_ga
    return pd.Series(out)


def build_player_summary(conn: sqlite3.Connection) -> pd.DataFrame:
    """One row per player: infor (with edits applied) + season stat aggregates."""
    players = pd.read_sql_query("SELECT * FROM players", conn)
    edits = pd.read_sql_query("SELECT * FROM player_edits", conn)
    stats = pd.read_sql_query("SELECT * FROM player_stats", conn)

    # Apply edits as overrides (coalesce: edit value wins if not null)
    if not edits.empty:
        merged = players.merge(
            edits, on="id_player", how="left", suffixes=("", "_edit")
        )
        for col in [
            "market_value_in_eur", "position", "sub_position",
            "foot", "contract_expiration_date",
        ]:
            edit_col = f"{col}_edit"
            if edit_col in merged.columns:
                merged[col] = merged[edit_col].combine_first(merged[col])
                merged = merged.drop(columns=edit_col)
        # user_notes is edit-only
        if "user_notes" not in merged.columns and "user_notes" in edits.columns:
            merged["user_notes"] = edits.set_index("id_player").reindex(
                merged["id_player"]
            )["user_notes"].values
        # drop updated_at if present
        if "updated_at" in merged.columns:
            merged = merged.drop(columns="updated_at")
        players = merged

    # Mark which players have edits (for pencil-icon indicator)
    edited_ids = set(edits["id_player"].tolist()) if not edits.empty else set()
    players["has_edit"] = players["id_player"].isin(edited_ids)

    # Aggregate stats per player
    if stats.empty:
        agg = pd.DataFrame()
    else:
        agg = (
            stats.groupby("id_player", group_keys=False)
            .apply(_summarize_one_player, include_groups=False)
            .reset_index()
        )

    summary = players.merge(agg, on="id_player", how="left")
    # Numeric coercion (some Int64 / object columns become object after merge)
    for col in CUMULATIVE_COLS + RUNNING_AVG_COLS + ["minutes_last_gw", "goals_plus_assists"]:
        if col in summary.columns:
            summary[col] = pd.to_numeric(summary[col], errors="coerce")
    if "market_value_in_eur" in summary.columns:
        summary["market_value_in_eur"] = pd.to_numeric(
            summary["market_value_in_eur"], errors="coerce"
        )
    return summary


# ---------------------------------------------------------------------------
# Helpers used by modal / charts
# ---------------------------------------------------------------------------

def per_gw_records(stats_df: pd.DataFrame) -> pd.DataFrame:
    """Convert cumulative columns into per-GW contributions via .diff()."""
    if stats_df.empty:
        return stats_df
    df = stats_df.sort_values("gw").copy()
    # Minutes diffed
    if "minutes" in df.columns:
        diffs = df["minutes"].diff()
        # First row: use raw value (entire season-to-date so far)
        diffs.iloc[0] = df["minutes"].iloc[0]
        df["minutes_gw"] = diffs.astype("Float64")
    for col in CUMULATIVE_COLS:
        if col in df.columns and col != "minutes":
            d = df[col].diff()
            if len(d) > 0:
                d.iloc[0] = df[col].iloc[0]
            df[col] = d
    # Floor small negatives caused by data cleanup (e.g. corrected stats)
    for col in CUMULATIVE_COLS + ["minutes_gw"]:
        if col in df.columns:
            df[col] = df[col].apply(
                lambda v: 0 if (v is not None and not pd.isna(v) and v < 0) else v
            )
    return df
