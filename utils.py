"""Shared utilities: formatters, news classification, position-column maps."""
from __future__ import annotations

import io
from datetime import date
from typing import Optional

import pandas as pd
import requests
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Normalization maps (also imported by data_pipeline.py)
# ---------------------------------------------------------------------------

POSITION_NORM = {
    "Midfielder": "Midfielder",
    "Midfield": "Midfielder",
    "Attack": "Attack",
    "Attacking": "Attack",
    "Defender": "Defender",
    "Goalkeeper": "Goalkeeper",
}

SUBPOSITION_NORM = {
    "Right Back": "Right-Back",
    "Centre Midfield": "Central Midfield",
}

CANONICAL_POSITIONS = ["Attack", "Midfielder", "Defender", "Goalkeeper"]

# ---------------------------------------------------------------------------
# Stat column groups
# ---------------------------------------------------------------------------

CUMULATIVE_COLS = [
    "minutes", "goals_scored", "assists", "saves", "clean_sheets",
    "goals_conceded", "expected_goals", "expected_assists",
    "expected_goal_involvements", "expected_goals_conceded",
    "threat", "creativity", "influence", "ict_index", "own_goals",
    "penalties_saved", "penalties_missed", "yellow_cards", "red_cards",
    "starts", "defensive_contribution", "tackles",
    "clearances_blocks_interceptions", "recoveries",
]

RUNNING_AVG_COLS = [
    "expected_goals_per_90", "expected_assists_per_90",
    "expected_goal_involvements_per_90", "expected_goals_conceded_per_90",
    "saves_per_90", "clean_sheets_per_90", "goals_conceded_per_90",
    "starts_per_90", "defensive_contribution_per_90",
]

# Default "cost" criteria (lower-is-better) for TOPSIS
COST_COLS = {
    "goals_conceded", "goals_conceded_per_90",
    "expected_goals_conceded", "expected_goals_conceded_per_90",
    "yellow_cards", "red_cards", "own_goals", "penalties_missed",
}

# ---------------------------------------------------------------------------
# Position → relevant columns (Section 8)
# ---------------------------------------------------------------------------

POSITION_COLS: dict[str, dict[str, list[str]]] = {
    "Attack": {
        "primary": ["goals_scored", "assists", "expected_goals", "threat"],
        "cumulative": [
            "goals_scored", "assists", "expected_goals", "expected_assists",
            "expected_goal_involvements", "threat", "creativity", "influence",
            "ict_index", "minutes", "starts", "yellow_cards", "red_cards",
            "own_goals", "penalties_missed",
        ],
        "running_avg": [
            "expected_goals_per_90", "expected_assists_per_90",
            "expected_goal_involvements_per_90", "starts_per_90",
        ],
    },
    "Midfielder": {
        "primary": [
            "goals_plus_assists", "expected_goal_involvements",
            "creativity", "defensive_contribution",
        ],
        "cumulative": [
            "goals_scored", "assists", "expected_goals", "expected_assists",
            "expected_goal_involvements", "threat", "creativity", "influence",
            "ict_index", "defensive_contribution", "tackles",
            "clearances_blocks_interceptions", "recoveries", "minutes",
            "starts", "yellow_cards", "red_cards",
        ],
        "running_avg": [
            "expected_goals_per_90", "expected_assists_per_90",
            "expected_goal_involvements_per_90",
            "defensive_contribution_per_90", "starts_per_90",
        ],
    },
    "Defender": {
        "primary": ["clean_sheets", "goals_conceded", "defensive_contribution", "tackles"],
        "cumulative": [
            "clean_sheets", "goals_conceded", "expected_goals_conceded",
            "defensive_contribution", "tackles",
            "clearances_blocks_interceptions", "recoveries", "influence",
            "goals_scored", "assists", "minutes", "starts",
            "yellow_cards", "red_cards", "own_goals",
        ],
        "running_avg": [
            "goals_conceded_per_90", "clean_sheets_per_90",
            "defensive_contribution_per_90",
            "expected_goals_conceded_per_90", "starts_per_90",
        ],
    },
    "Goalkeeper": {
        "primary": ["saves", "clean_sheets", "goals_conceded", "penalties_saved"],
        "cumulative": [
            "saves", "clean_sheets", "goals_conceded",
            "expected_goals_conceded", "penalties_saved", "influence",
            "minutes", "starts", "yellow_cards", "red_cards", "recoveries",
        ],
        "running_avg": [
            "saves_per_90", "clean_sheets_per_90", "goals_conceded_per_90",
            "expected_goals_conceded_per_90", "starts_per_90",
        ],
    },
}

# Radar axes by position
RADAR_AXES: dict[str, list[str]] = {
    "Attack": ["threat", "creativity", "influence", "expected_goals", "expected_assists"],
    "Midfielder": ["creativity", "influence", "defensive_contribution",
                   "expected_goal_involvements", "threat"],
    "Defender": ["defensive_contribution", "tackles",
                 "clearances_blocks_interceptions", "recoveries", "influence"],
    "Goalkeeper": ["saves", "clean_sheets", "influence", "defensive_contribution"],
}

# Timeline chart lines per position (per-GW diffed)
TIMELINE_LINES: dict[str, list[tuple[str, str]]] = {
    "Attack": [("goals_scored", "Goals"), ("expected_goals", "xG"), ("assists", "Assists")],
    "Midfielder": [("goals_plus_assists", "G+A"),
                   ("expected_goals", "xG"), ("creativity", "Creativity")],
    "Defender": [("defensive_contribution", "Def. Contribution"), ("tackles", "Tackles")],
    "Goalkeeper": [("saves", "Saves"), ("expected_goals_conceded", "xGC")],
}

# ---------------------------------------------------------------------------
# Pitch coordinates (sub-position → x%, y%; origin top-left, attack at top)
# ---------------------------------------------------------------------------

PITCH_COORDS: dict[str, tuple[int, int]] = {
    "Goalkeeper":         (50, 88),
    "Centre-Back":        (50, 73),
    "Left-Back":          (22, 70),
    "Right-Back":         (78, 70),
    "Defensive Midfield": (50, 56),
    "Central Midfield":   (50, 47),
    "Left Midfield":      (22, 47),
    "Attacking Midfield": (50, 36),
    "Left Winger":        (15, 25),
    "Right Winger":       (85, 25),
    "Centre-Forward":     (50, 14),
}

# ---------------------------------------------------------------------------
# Display names
# ---------------------------------------------------------------------------

DISPLAY_NAMES: dict[str, str] = {
    "goals_scored": "Goals",
    "assists": "Assists",
    "goals_plus_assists": "G + A",
    "minutes": "Minutes",
    "expected_goals": "xG",
    "expected_assists": "xA",
    "expected_goal_involvements": "xGI",
    "expected_goals_conceded": "xGC",
    "clean_sheets": "Clean Sheets",
    "saves": "Saves",
    "goals_conceded": "Goals Conceded",
    "defensive_contribution": "Def. Contribution",
    "tackles": "Tackles",
    "clearances_blocks_interceptions": "CBI",
    "recoveries": "Recoveries",
    "threat": "Threat",
    "creativity": "Creativity",
    "influence": "Influence",
    "ict_index": "ICT Index",
    "own_goals": "Own Goals",
    "penalties_saved": "Pens Saved",
    "penalties_missed": "Pens Missed",
    "yellow_cards": "🟨",
    "red_cards": "🟥",
    "starts": "Starts",
    "expected_goals_per_90": "xG / 90",
    "expected_assists_per_90": "xA / 90",
    "expected_goal_involvements_per_90": "xGI / 90",
    "expected_goals_conceded_per_90": "xGC / 90",
    "saves_per_90": "Saves / 90",
    "clean_sheets_per_90": "CS / 90",
    "goals_conceded_per_90": "GC / 90",
    "starts_per_90": "Starts / 90",
    "defensive_contribution_per_90": "Def.Contrib / 90",
    "minutes_gw": "Minutes",
}


def display_name(col: str) -> str:
    return DISPLAY_NAMES.get(col, col.replace("_", " ").title())


# ---------------------------------------------------------------------------
# Formatters
# ---------------------------------------------------------------------------

def fmt_market_value(val) -> str:
    if val is None or pd.isna(val):
        return "N/A"
    val = float(val)
    if val >= 1_000_000:
        return f"€{val/1_000_000:.1f}m"
    return f"€{val/1_000:.0f}k"


def fmt_stat(val, decimals: int = 1) -> str:
    if val is None or pd.isna(val):
        return "N/A"
    try:
        if decimals > 0:
            return f"{float(val):.{decimals}f}"
        return str(int(float(val)))
    except (TypeError, ValueError):
        return "N/A"


def fmt_text(val) -> str:
    if val is None or pd.isna(val):
        return "N/A"
    s = str(val).strip()
    return s if s and s.lower() != "nan" else "N/A"


def calc_age(dob_str: str) -> Optional[int]:
    if not dob_str or pd.isna(dob_str):
        return None
    try:
        day, month, year = map(int, str(dob_str).split("/"))
        today = date.today()
        born = date(year, month, day)
        return today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    except (ValueError, TypeError):
        return None


def fmt_date(date_str: str) -> str:
    if not date_str or pd.isna(date_str):
        return "N/A"
    return str(date_str)


def display_name_or_lastname(first: str, last: str, full: str) -> str:
    if pd.isna(full) or not str(full).strip():
        if pd.isna(first) or not str(first).strip():
            return str(last) if not pd.isna(last) else ""
        return f"{first} {last}"
    return str(full)


# ---------------------------------------------------------------------------
# News / availability classification (Section 5)
# ---------------------------------------------------------------------------

def _is_blank_news(news_text) -> bool:
    if news_text is None:
        return True
    if isinstance(news_text, float) and pd.isna(news_text):
        return True
    s = str(news_text).strip()
    return s == "" or s.lower() == "nan"


def classify_news(news_text) -> dict:
    """Return {"icon", "color", "label", "status"} for a raw news string."""
    if _is_blank_news(news_text):
        return {"icon": "✅", "color": "green", "label": "Available", "status": "available"}

    text = str(news_text)
    text_lower = text.lower()

    if "suspended" in text_lower:
        return {"icon": "🟥", "color": "red", "label": "Suspended", "status": "suspended"}
    if "unknown return" in text_lower:
        return {"icon": "🏥", "color": "red", "label": "Injury - Unknown", "status": "injured_out"}
    if "25%" in text:
        return {"icon": "🟠", "color": "orange", "label": "Doubt (25%)", "status": "doubt"}
    if ("75%" in text or "international duty" in text_lower
            or "knock" in text_lower or "lack of match" in text_lower):
        return {"icon": "🟡", "color": "yellow",
                "label": "Slight Doubt (75%)", "status": "slight_doubt"}
    if "expected back" in text_lower:
        return {"icon": "🏥", "color": "orange",
                "label": f"Out - {text}", "status": "injured_return"}
    return {"icon": "⚠️", "color": "grey", "label": text, "status": "unknown"}


# ---------------------------------------------------------------------------
# Avatar loader with placeholder
# ---------------------------------------------------------------------------

_AVATAR_CACHE: dict[tuple[str, int, int], Image.Image] = {}


def _placeholder_avatar(initials: str, size: tuple[int, int]) -> Image.Image:
    w, h = size
    img = Image.new("RGB", size, color=(60, 70, 90))
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", int(min(w, h) * 0.45))
    except (OSError, IOError):
        font = ImageFont.load_default()
    text = (initials or "?")[:2].upper()
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((w - tw) / 2 - bbox[0], (h - th) / 2 - bbox[1]),
              text, fill=(220, 230, 245), font=font)
    return img


def load_avatar(image_url: Optional[str], initials: str = "?",
                size: tuple[int, int] = (48, 48),
                try_remote: bool = False) -> Image.Image:
    """Initials placeholder by default; pass try_remote=True to fetch (modal only).

    Remote fetch is opt-in because the EPL data has 250+ players and HTTP
    fetching every avatar on every rerun makes the app unusable.
    """
    key = (image_url or "", size[0], size[1], bool(try_remote))
    if key in _AVATAR_CACHE:
        return _AVATAR_CACHE[key]
    if not try_remote or not image_url or pd.isna(image_url):
        img = _placeholder_avatar(initials, size)
        _AVATAR_CACHE[key] = img
        return img
    try:
        resp = requests.get(image_url, timeout=3)
        resp.raise_for_status()
        img = Image.open(io.BytesIO(resp.content)).convert("RGB")
        img.thumbnail(size)
        _AVATAR_CACHE[key] = img
        return img
    except Exception:
        img = _placeholder_avatar(initials, size)
        _AVATAR_CACHE[key] = img
        return img


def player_initials(name: str) -> str:
    if not name or pd.isna(name):
        return "?"
    parts = [p for p in str(name).strip().split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()
