"""SQLite setup, CSV loaders, and CRUD operations."""
from __future__ import annotations

import os
import sqlite3
from typing import Optional

import pandas as pd

from data_pipeline import normalize_infor, normalize_stats

DEFAULT_DB_PATH = "data/epl_pro.db"
DEFAULT_INFOR_CSV = "data/playersinfo.csv"
DEFAULT_STATS_CSV = "data/playerstats.csv"

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS players (
    id_player               INTEGER PRIMARY KEY,
    current_club_name       TEXT,
    first_name              TEXT,
    last_name               TEXT,
    name                    TEXT NOT NULL,
    player_code             TEXT,
    country_of_citizenship  TEXT,
    date_of_birth           TEXT,
    sub_position            TEXT,
    position                TEXT,
    foot                    TEXT,
    height_in_cm            INTEGER,
    contract_expiration_date TEXT,
    image_url               TEXT,
    url                     TEXT,
    market_value_in_eur     INTEGER
);

CREATE TABLE IF NOT EXISTS player_stats (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    id_player       INTEGER NOT NULL,
    gw              INTEGER NOT NULL,
    minutes         INTEGER,
    goals_scored    INTEGER,
    assists         INTEGER,
    saves           INTEGER,
    clean_sheets    INTEGER,
    goals_conceded  INTEGER,
    expected_goals  REAL,
    expected_assists REAL,
    expected_goal_involvements REAL,
    expected_goals_conceded REAL,
    threat          REAL,
    creativity      REAL,
    influence       REAL,
    ict_index       REAL,
    own_goals       INTEGER,
    penalties_saved INTEGER,
    penalties_missed INTEGER,
    yellow_cards    INTEGER,
    red_cards       INTEGER,
    starts          INTEGER,
    defensive_contribution INTEGER,
    tackles         INTEGER,
    clearances_blocks_interceptions INTEGER,
    recoveries      INTEGER,
    expected_goals_per_90  REAL,
    expected_assists_per_90 REAL,
    expected_goal_involvements_per_90 REAL,
    expected_goals_conceded_per_90 REAL,
    saves_per_90    REAL,
    clean_sheets_per_90 REAL,
    goals_conceded_per_90 REAL,
    starts_per_90   REAL,
    defensive_contribution_per_90 REAL,
    news            TEXT,
    FOREIGN KEY (id_player) REFERENCES players(id_player),
    UNIQUE(id_player, gw)
);

CREATE TABLE IF NOT EXISTS watchlist (
    id_player   INTEGER PRIMARY KEY,
    added_at    TEXT DEFAULT (datetime('now')),
    notes       TEXT,
    FOREIGN KEY (id_player) REFERENCES players(id_player)
);

CREATE TABLE IF NOT EXISTS player_edits (
    id_player               INTEGER PRIMARY KEY,
    market_value_in_eur     INTEGER,
    position                TEXT,
    sub_position            TEXT,
    foot                    TEXT,
    contract_expiration_date TEXT,
    user_notes              TEXT,
    updated_at              TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (id_player) REFERENCES players(id_player)
);
"""


def create_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)
    conn.commit()


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

# Columns we keep for the players table (in order matching the schema)
PLAYER_COLS = [
    "id_player", "current_club_name", "first_name", "last_name", "name",
    "player_code", "country_of_citizenship", "date_of_birth",
    "sub_position", "position", "foot", "height_in_cm",
    "contract_expiration_date", "image_url", "url", "market_value_in_eur",
]

STATS_COLS = [
    "id_player", "gw", "minutes", "goals_scored", "assists", "saves",
    "clean_sheets", "goals_conceded", "expected_goals", "expected_assists",
    "expected_goal_involvements", "expected_goals_conceded",
    "threat", "creativity", "influence", "ict_index", "own_goals",
    "penalties_saved", "penalties_missed", "yellow_cards", "red_cards",
    "starts", "defensive_contribution", "tackles",
    "clearances_blocks_interceptions", "recoveries",
    "expected_goals_per_90", "expected_assists_per_90",
    "expected_goal_involvements_per_90", "expected_goals_conceded_per_90",
    "saves_per_90", "clean_sheets_per_90", "goals_conceded_per_90",
    "starts_per_90", "defensive_contribution_per_90", "news",
]


def _read_csv_strip_bom(path: str) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8-sig")


def _sqlite_safe(df: pd.DataFrame) -> pd.DataFrame:
    """Convert pandas nullable dtypes (Int64, Float64) to object with None
    for NaN/NA, since sqlite3 driver can't bind pd.NA."""
    out = df.copy()
    for col in out.columns:
        dtype = str(out[col].dtype)
        if dtype in {"Int64", "Float64", "boolean"} or dtype.startswith("Int"):
            out[col] = out[col].astype("object").where(out[col].notna(), None)
    return out.where(pd.notnull(out), None)


def _insert_rows(conn: sqlite3.Connection, table: str,
                 df: pd.DataFrame) -> int:
    if df.empty:
        return 0
    cols = list(df.columns)
    placeholders = ",".join("?" for _ in cols)
    col_list = ",".join(cols)
    sql = f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})"
    rows = []
    for rec in df.itertuples(index=False, name=None):
        rows.append(tuple(
            None if (v is None or (isinstance(v, float) and pd.isna(v)))
            else v
            for v in rec
        ))
    conn.executemany(sql, rows)
    conn.commit()
    return len(rows)


def load_infor_csv(conn: sqlite3.Connection, csv_path: str) -> int:
    df = _read_csv_strip_bom(csv_path)
    df = normalize_infor(df)
    keep = [c for c in PLAYER_COLS if c in df.columns]
    df = _sqlite_safe(df[keep])
    return _insert_rows(conn, "players", df)


def load_stats_csv(conn: sqlite3.Connection, csv_path: str) -> int:
    df = _read_csv_strip_bom(csv_path)
    df = normalize_stats(df)
    # Drop rows whose id_player isn't in the players table (orphan stats)
    valid_ids = set(
        pd.read_sql_query("SELECT id_player FROM players", conn)["id_player"]
        .tolist()
    )
    df = df[df["id_player"].isin(valid_ids)]
    # Drop rows with missing gw (required key)
    df = df.dropna(subset=["id_player", "gw"])
    df["id_player"] = df["id_player"].astype(int)
    df["gw"] = df["gw"].astype(int)
    keep = [c for c in STATS_COLS if c in df.columns]
    df = _sqlite_safe(df[keep])
    return _insert_rows(conn, "player_stats", df)


def init_db(db_path: str = DEFAULT_DB_PATH,
            infor_csv: str = DEFAULT_INFOR_CSV,
            stats_csv: str = DEFAULT_STATS_CSV) -> sqlite3.Connection:
    """Idempotent DB init: creates tables, loads CSVs only if tables empty."""
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    create_tables(conn)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM players")
    if cur.fetchone()[0] == 0:
        load_infor_csv(conn, infor_csv)
    cur.execute("SELECT COUNT(*) FROM player_stats")
    if cur.fetchone()[0] == 0:
        load_stats_csv(conn, stats_csv)
    conn.commit()
    return conn


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------

def get_all_players(conn: sqlite3.Connection) -> pd.DataFrame:
    """Players with edits applied as coalesced overrides."""
    sql = """
        SELECT
            p.id_player,
            p.current_club_name,
            p.first_name,
            p.last_name,
            p.name,
            p.player_code,
            p.country_of_citizenship,
            p.date_of_birth,
            COALESCE(e.sub_position, p.sub_position) AS sub_position,
            COALESCE(e.position,     p.position)     AS position,
            COALESCE(e.foot,         p.foot)         AS foot,
            p.height_in_cm,
            COALESCE(e.contract_expiration_date, p.contract_expiration_date)
                AS contract_expiration_date,
            p.image_url,
            p.url,
            COALESCE(e.market_value_in_eur, p.market_value_in_eur)
                AS market_value_in_eur,
            e.user_notes,
            CASE WHEN e.id_player IS NULL THEN 0 ELSE 1 END AS has_edit
        FROM players p
        LEFT JOIN player_edits e ON e.id_player = p.id_player
    """
    return pd.read_sql_query(sql, conn)


def get_player_by_id(conn: sqlite3.Connection, id_player: int) -> Optional[dict]:
    df = pd.read_sql_query(
        """
        SELECT p.*, e.user_notes,
               CASE WHEN e.id_player IS NULL THEN 0 ELSE 1 END AS has_edit,
               COALESCE(e.market_value_in_eur, p.market_value_in_eur) AS mv,
               COALESCE(e.position,            p.position)            AS pos,
               COALESCE(e.sub_position,        p.sub_position)        AS subpos,
               COALESCE(e.foot,                p.foot)                AS f,
               COALESCE(e.contract_expiration_date,
                        p.contract_expiration_date)                   AS contract
        FROM players p
        LEFT JOIN player_edits e ON e.id_player = p.id_player
        WHERE p.id_player = ?
        """,
        conn, params=(id_player,)
    )
    if df.empty:
        return None
    row = df.iloc[0].to_dict()
    # Apply overrides
    row["market_value_in_eur"] = row.pop("mv")
    row["position"] = row.pop("pos")
    row["sub_position"] = row.pop("subpos")
    row["foot"] = row.pop("f")
    row["contract_expiration_date"] = row.pop("contract")
    return row


def get_player_stats(conn: sqlite3.Connection, id_player: int) -> pd.DataFrame:
    return pd.read_sql_query(
        "SELECT * FROM player_stats WHERE id_player = ? ORDER BY gw ASC",
        conn, params=(id_player,)
    )


def get_watchlist(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql_query(
        """
        SELECT w.id_player, w.notes, w.added_at,
               p.name, p.current_club_name, p.position, p.sub_position,
               p.image_url, p.country_of_citizenship, p.market_value_in_eur
        FROM watchlist w
        JOIN players p ON p.id_player = w.id_player
        ORDER BY w.added_at DESC
        """,
        conn,
    )


def get_watchlist_ids(conn: sqlite3.Connection) -> set[int]:
    df = pd.read_sql_query("SELECT id_player FROM watchlist", conn)
    return set(df["id_player"].tolist())


# CREATE / UPDATE -----------------------------------------------------------

EDIT_FIELDS = (
    "market_value_in_eur", "position", "sub_position", "foot",
    "contract_expiration_date", "user_notes",
)


def upsert_player_edit(conn: sqlite3.Connection, id_player: int, **kwargs) -> None:
    """INSERT OR REPLACE merge: keeps existing fields not in kwargs."""
    existing = pd.read_sql_query(
        "SELECT * FROM player_edits WHERE id_player = ?",
        conn, params=(id_player,)
    )
    merged = {f: None for f in EDIT_FIELDS}
    if not existing.empty:
        for f in EDIT_FIELDS:
            if f in existing.columns:
                v = existing[f].iloc[0]
                merged[f] = None if pd.isna(v) else v
    for k, v in kwargs.items():
        if k in EDIT_FIELDS:
            merged[k] = v if v not in ("", None) else None
    conn.execute(
        """
        INSERT OR REPLACE INTO player_edits
            (id_player, market_value_in_eur, position, sub_position, foot,
             contract_expiration_date, user_notes, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """,
        (id_player, merged["market_value_in_eur"], merged["position"],
         merged["sub_position"], merged["foot"],
         merged["contract_expiration_date"], merged["user_notes"]),
    )
    conn.commit()


def reset_player_edit(conn: sqlite3.Connection, id_player: int) -> None:
    conn.execute("DELETE FROM player_edits WHERE id_player = ?", (id_player,))
    conn.commit()


def add_to_watchlist(conn: sqlite3.Connection, id_player: int, notes: str = "") -> None:
    conn.execute(
        "INSERT OR IGNORE INTO watchlist (id_player, notes) VALUES (?, ?)",
        (id_player, notes),
    )
    conn.commit()


def update_watchlist_notes(conn: sqlite3.Connection, id_player: int, notes: str) -> None:
    conn.execute(
        "UPDATE watchlist SET notes = ? WHERE id_player = ?",
        (notes, id_player),
    )
    conn.commit()


def remove_from_watchlist(conn: sqlite3.Connection, id_player: int) -> None:
    conn.execute("DELETE FROM watchlist WHERE id_player = ?", (id_player,))
    conn.commit()


def clear_watchlist(conn: sqlite3.Connection) -> None:
    conn.execute("DELETE FROM watchlist")
    conn.commit()
