"""TOPSIS multi-criteria ranking + Cosine Similarity for similar players."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import MinMaxScaler, StandardScaler


# ---------------------------------------------------------------------------
# TOPSIS
# ---------------------------------------------------------------------------

def run_topsis(df: pd.DataFrame, metrics: list[dict]) -> pd.DataFrame:
    """
    metrics: [{"col": str, "weight": float in [0,1], "is_cost": bool}, ...]
    Returns df with "topsis_score" (0–100, 1 decimal) and "rank" added.
    Handles edge cases: empty/1-row df, NaN fill with mean, constant cols.
    """
    if df.empty or not metrics:
        out = df.copy()
        out["topsis_score"] = pd.Series(dtype=float)
        out["rank"] = pd.Series(dtype="Int64")
        return out

    # Single-player special case
    if len(df) == 1:
        out = df.copy()
        out["topsis_score"] = 100.0
        out["rank"] = 1
        return out

    cols = [m["col"] for m in metrics]
    weights = np.array([float(m["weight"]) for m in metrics], dtype=float)
    is_cost = np.array([bool(m.get("is_cost", False)) for m in metrics], dtype=bool)

    # Normalize weights so they sum to 1 (UI shows %, but we re-normalize defensively)
    if weights.sum() <= 0:
        weights = np.ones_like(weights) / len(weights)
    else:
        weights = weights / weights.sum()

    # Build decision matrix, fill NaN with column mean
    X = df[cols].astype(float).copy()
    for c in cols:
        col_mean = X[c].mean()
        if pd.isna(col_mean):
            col_mean = 0.0
        X[c] = X[c].fillna(col_mean)
    X = X.to_numpy()

    # Min-max normalize each column
    X_min = X.min(axis=0)
    X_max = X.max(axis=0)
    rng = X_max - X_min
    X_norm = np.empty_like(X, dtype=float)
    for j in range(X.shape[1]):
        if rng[j] == 0:
            X_norm[:, j] = 0.5
        else:
            X_norm[:, j] = (X[:, j] - X_min[j]) / rng[j]

    # Weighted matrix
    V = X_norm * weights

    # Ideal best / worst per criterion type
    A_plus = np.where(is_cost, V.min(axis=0), V.max(axis=0))
    A_minus = np.where(is_cost, V.max(axis=0), V.min(axis=0))

    # Euclidean distances
    D_plus = np.sqrt(((V - A_plus) ** 2).sum(axis=1))
    D_minus = np.sqrt(((V - A_minus) ** 2).sum(axis=1))

    # Closeness coefficient
    denom = D_plus + D_minus
    CC = np.where(denom == 0, 0.0, D_minus / denom)
    score = np.round(CC * 100, 1)

    out = df.copy()
    out["topsis_score"] = score
    out = out.sort_values("topsis_score", ascending=False).reset_index(drop=True)
    out["rank"] = np.arange(1, len(out) + 1, dtype=int)
    return out


# ---------------------------------------------------------------------------
# Cosine similarity
# ---------------------------------------------------------------------------

# Per-position feature sets — different roles emphasize different attributes.
# Using ~8 features (rather than 4) makes the similarity discriminative.
POSITION_SIM_FEATURES: dict[str, list[str]] = {
    "Attack": [
        "goals_scored", "assists", "expected_goals", "expected_assists",
        "expected_goal_involvements", "threat", "creativity", "influence",
        "minutes",
    ],
    "Midfielder": [
        "goals_scored", "assists", "expected_goal_involvements",
        "creativity", "influence", "threat",
        "defensive_contribution", "tackles", "recoveries", "minutes",
    ],
    "Defender": [
        "clean_sheets", "goals_conceded", "defensive_contribution",
        "tackles", "clearances_blocks_interceptions", "recoveries",
        "influence", "minutes", "expected_goals_conceded",
    ],
    "Goalkeeper": [
        "saves", "clean_sheets", "goals_conceded",
        "expected_goals_conceded", "penalties_saved",
        "influence", "minutes", "starts",
    ],
}

# Backwards-compat alias kept in case anything else imports it
SIMILARITY_FEATURES = POSITION_SIM_FEATURES["Attack"]


def find_similar_players(player_id: int, player_summary: pd.DataFrame,
                         n: int = 5) -> pd.DataFrame:
    """KNN + Cosine composite similarity over standardized features.

    Steps:
        1. Restrict to same canonical position as target.
        2. Z-score (StandardScaler) every feature so each contributes equally.
        3. KNN (Euclidean, k = max(15, 3n+5)) for a coarse candidate pool —
           kicks out players whose absolute profile is on the other side of
           the league.
        4. Within that pool, compute cosine similarity in z-space (now
           discriminative because vectors are mean-centred — values can be
           negative).
        5. Composite match = 0.65 * (cosine remapped to [0,1])
                              + 0.35 * (1 - distance / max_distance)
        6. Sort by composite, return top n with raw components attached for
           debugging / display.
    """
    if player_summary.empty:
        return pd.DataFrame()
    target_rows = player_summary[player_summary["id_player"] == player_id]
    if target_rows.empty:
        return pd.DataFrame()
    target = target_rows.iloc[0]
    position = target.get("position")
    if position is None or pd.isna(position):
        return pd.DataFrame()

    pool = player_summary[player_summary["position"] == position].copy()
    pool = pool.reset_index(drop=True)
    if len(pool) < 2:
        return pd.DataFrame()

    feats = [f for f in POSITION_SIM_FEATURES.get(position, SIMILARITY_FEATURES)
             if f in pool.columns]
    if len(feats) < 3:
        return pd.DataFrame()

    X = pool[feats].fillna(0).to_numpy(dtype=float)
    try:
        Z = StandardScaler().fit_transform(X)
    except ValueError:
        Z = X

    # Locate target in the standardized matrix
    target_pos = pool.index[pool["id_player"] == player_id]
    if len(target_pos) == 0:
        return pd.DataFrame()
    t_idx = int(target_pos[0])
    target_vec = Z[t_idx].reshape(1, -1)

    # ---- 1. KNN to fetch candidate pool ----
    k = min(max(n * 3 + 5, 15), len(Z))
    nn = NearestNeighbors(n_neighbors=k, metric="euclidean")
    nn.fit(Z)
    distances, indices = nn.kneighbors(target_vec)
    indices, distances = indices[0], distances[0]
    # Drop the target itself
    keep = indices != t_idx
    cand_idx = indices[keep]
    cand_dist = distances[keep]
    if cand_idx.size == 0:
        return pd.DataFrame()

    # ---- 2. Cosine similarity in z-space ----
    cand_vecs = Z[cand_idx]
    cos = cosine_similarity(target_vec, cand_vecs)[0]    # [-1, 1]

    # ---- 3. Composite score ----
    max_d = cand_dist.max() if cand_dist.max() > 0 else 1.0
    dist_norm = 1.0 - (cand_dist / max_d)                # [0, 1]
    cos_norm = (cos + 1.0) / 2.0                          # [0, 1]
    composite = 0.65 * cos_norm + 0.35 * dist_norm        # [0, 1]

    result = pool.iloc[cand_idx].copy()
    result["similarity_score"] = composite
    result["cosine_raw"] = cos
    result["euclidean_distance"] = cand_dist
    result = result.sort_values("similarity_score", ascending=False)
    return result.head(n).reset_index(drop=True)
