"""PDF player report generation using fpdf2."""
from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd
from fpdf import FPDF

from data_pipeline import per_gw_records
from utils import (
    POSITION_COLS,
    calc_age,
    classify_news,
    display_name,
    fmt_market_value,
    fmt_stat,
    fmt_text,
)


def _latin(text) -> str:
    """fpdf2 core Helvetica is Latin-1 only; map common chars + drop the rest."""
    if text is None:
        return ""
    s = str(text)
    replacements = {
        "€": "EUR ",
        "—": "-", "–": "-", "•": "*", "·": "-",
        "🟨": "[Y]", "🟥": "[R]", "🏥": "[INJ]", "🟠": "[O]", "🟡": "[Y]",
        "⚽": "", "✅": "[OK]", "⚠️": "[!]", "⚖️": "vs",
        "✏️": "edit", "✓": "v", "↩": "<-", "🔄": "/", "🔭": "",
        "🛡": "", "🧤": "", "⚡": "", "📊": "", "📋": "",
        "📈": "", "📥": "", "📄": "", "🗑": "", "🔗": "",
        "🚀": "", "🏆": "", "🤖": "", "👁": "", "📝": "",
        "💰": "EUR", "💾": "", "🔍": "",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    try:
        return s.encode("latin-1", errors="replace").decode("latin-1")
    except UnicodeError:
        return s.encode("ascii", errors="replace").decode("ascii")


class PlayerReportPDF(FPDF):
    def __init__(self, player_name: str = "Player"):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.player_name = player_name
        self.set_auto_page_break(auto=True, margin=15)
        self.set_margins(12, 14, 12)

    def header(self):
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(40, 50, 80)
        self.cell(0, 8, _latin("EPL PRO - Player Report"), border=0, ln=1, align="L")
        self.set_font("Helvetica", "", 9)
        self.set_text_color(110, 110, 120)
        self.cell(0, 5, _latin(datetime.now().strftime("%Y-%m-%d %H:%M")),
                  border=0, ln=1, align="L")
        self.set_draw_color(180, 180, 200)
        y = self.get_y() + 1
        self.line(12, y, 198, y)
        self.ln(4)
        self.set_text_color(0, 0, 0)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120, 120, 120)
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        self.cell(0, 5,
                  _latin(f"EPL Pro | 2025/26 Season | Generated: {stamp}  -  Page {self.page_no()}"),
                  align="C")


# ---------------------------------------------------------------------------
# Page builders
# ---------------------------------------------------------------------------

def _table(pdf: FPDF, rows: list[tuple[str, str]], col_w=(55, 120)) -> None:
    pdf.set_font("Helvetica", "", 10)
    for label, value in rows:
        pdf.set_fill_color(245, 247, 252)
        pdf.set_text_color(70, 80, 110)
        pdf.cell(col_w[0], 7, _latin(label), border=1, fill=True)
        pdf.set_text_color(20, 20, 30)
        pdf.cell(col_w[1], 7, _latin(value), border=1, ln=1)


def _page_profile(pdf: PlayerReportPDF, info: dict) -> None:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 10, _latin(info.get("name", "?")), ln=1)
    pdf.set_font("Helvetica", "", 11)
    pdf.set_text_color(80, 80, 100)
    pdf.cell(0, 6, _latin(
        f"{fmt_text(info.get('current_club_name'))} | "
        f"{fmt_text(info.get('position'))} | "
        f"{fmt_text(info.get('sub_position'))}"
    ), ln=1)
    pdf.ln(2)
    pdf.set_text_color(0, 0, 0)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 7, _latin("Profile"), ln=1)
    age = calc_age(info.get("date_of_birth"))
    rows = [
        ("Date of Birth", fmt_text(info.get("date_of_birth"))),
        ("Age", "N/A" if age is None else str(age)),
        ("Nationality", fmt_text(info.get("country_of_citizenship"))),
        ("Height (cm)", fmt_text(info.get("height_in_cm"))),
        ("Preferred Foot", fmt_text(info.get("foot")).title()),
        ("Contract Expires", fmt_text(info.get("contract_expiration_date"))),
        ("Market Value", fmt_market_value(info.get("market_value_in_eur"))),
    ]
    _table(pdf, rows)
    pdf.ln(3)
    news_class = classify_news(info.get("latest_news"))
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, _latin("Availability"), ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.multi_cell(0, 6, _latin(news_class["label"]))


def _page_season_stats(pdf: PlayerReportPDF, info: dict, summary: dict) -> None:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, _latin("Season Statistics"), ln=1)
    pdf.ln(2)

    position = info.get("position") or "Attack"
    cols_map = POSITION_COLS.get(position, POSITION_COLS["Attack"])

    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, _latin("Season Totals"), ln=1)
    rows = []
    for col in cols_map["cumulative"]:
        val = summary.get(col)
        decimals = 0 if col in {
            "minutes", "goals_scored", "assists", "saves", "clean_sheets",
            "goals_conceded", "own_goals", "penalties_saved", "penalties_missed",
            "yellow_cards", "red_cards", "starts", "defensive_contribution",
            "tackles", "clearances_blocks_interceptions", "recoveries",
        } else 1
        rows.append((display_name(col), fmt_stat(val, decimals=decimals)))
    _table(pdf, rows)

    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, _latin("Per-90 Averages"), ln=1)
    rows = []
    for col in cols_map["running_avg"]:
        rows.append((display_name(col), fmt_stat(summary.get(col), decimals=2)))
    if rows:
        _table(pdf, rows)


def _page_gw_records(pdf: PlayerReportPDF, info: dict,
                     stats_df: pd.DataFrame) -> None:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, _latin("Gameweek Records"), ln=1)
    pdf.ln(2)

    if stats_df.empty:
        pdf.set_font("Helvetica", "I", 10)
        pdf.cell(0, 6, _latin("No stats available for this player yet."), ln=1)
        return

    position = info.get("position") or "Attack"
    cols_map = POSITION_COLS.get(position, POSITION_COLS["Attack"])

    # Build per-GW table
    gw_df = per_gw_records(stats_df)
    # Pick a compact column set (gw, minutes_gw, top 4-6 cumulative cols)
    chosen = ["gw", "minutes_gw"] + [
        c for c in cols_map["cumulative"]
        if c in gw_df.columns and c != "minutes"
    ][:5]
    chosen = [c for c in chosen if c in gw_df.columns]
    col_w = max(20, int(186 / len(chosen)))

    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(60, 80, 120)
    pdf.set_text_color(255, 255, 255)
    for c in chosen:
        pdf.cell(col_w, 7, _latin(display_name(c)[:11]),
                 border=1, fill=True, align="C")
    pdf.ln()

    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "", 9)
    row_fill = False
    for _, row in gw_df.iterrows():
        if row_fill:
            pdf.set_fill_color(248, 250, 254)
        else:
            pdf.set_fill_color(255, 255, 255)
        for c in chosen:
            v = row.get(c)
            if c == "gw":
                txt = str(int(v)) if v is not None and not pd.isna(v) else "-"
            else:
                txt = fmt_stat(v, decimals=0 if c in {"minutes_gw"} else 1)
            pdf.cell(col_w, 6, _latin(txt), border=1, fill=True, align="C")
        pdf.ln()
        row_fill = not row_fill


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def export_player_pdf(player_info: dict[str, Any],
                      summary_row: dict[str, Any],
                      player_stats: pd.DataFrame) -> bytes:
    """Return PDF as bytes (caller hands off to st.download_button)."""
    pdf = PlayerReportPDF(player_info.get("name", "Player"))
    _page_profile(pdf, {**player_info, "latest_news": summary_row.get("latest_news")})
    _page_season_stats(pdf, player_info, summary_row)
    _page_gw_records(pdf, player_info, player_stats)
    out = pdf.output(dest="S")
    # fpdf2 returns bytearray; normalize to bytes
    return bytes(out) if isinstance(out, (bytes, bytearray)) else out.encode("latin1")
