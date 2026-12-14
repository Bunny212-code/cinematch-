"""Content-based film recommender with franchise, remake, audience, and quality rules."""

from functools import lru_cache
import math
from pathlib import Path
import re
import string

import numpy as np
import pandas as pd

CLEAN_PATH = Path("data") / "films_clean_v2.csv"
EMBEDDINGS_PATH = Path("data") / "features" / "embeddings_v1.npy"
IDS_PATH = Path("data") / "features" / "film_ids_v1.csv"

# Scoring weights and thresholds
SIMILARITY_WEIGHT = 0.85
QUALITY_WEIGHT = 0.15
QUALITY_LOG_DIVISOR = 4.0

# Remake / other-version detection thresholds
OTHER_VERSION_MIN_SIM = 0.75
OTHER_VERSION_MAX_YEAR_DIFF = 3

# Franchise cap
MAX_SAME_FRANCHISE = 4


def normalize_title(title: object) -> str:
    """Lowercase title, remove punctuation, and collapse whitespace."""
    if pd.isna(title):
        return ""
    text = str(title).lower()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", text).strip()


def normalize_collection_id(val: object) -> str:
    """Return clean string collection_id, or '' if missing."""
    if pd.isna(val) or str(val).strip() == "":
        return ""
    try:
        return str(int(float(val)))
    except (ValueError, TypeError):
        return str(val).strip()


@lru_cache(maxsize=1)
def load_catalog() -> tuple[pd.DataFrame, np.ndarray]:
    """Load clean metadata aligned to embeddings_v1.npy order."""
    clean_df = pd.read_csv(CLEAN_PATH)
    ids_df = pd.read_csv(IDS_PATH)
    embeddings = np.load(EMBEDDINGS_PATH)

    df = ids_df.merge(clean_df, on="tmdb_id", how="left")
    df["_norm_title"] = df["title"].map(normalize_title)
    df["_coll_id"] = df["collection_id"].map(normalize_collection_id)
    df["_year_num"] = pd.to_numeric(df["release_year"], errors="coerce")
    df["_vote_num"] = pd.to_numeric(df["vote_count"], errors="coerce").fillna(0)
    return df, embeddings


def find_query_index(df: pd.DataFrame, title_or_id: str | int) -> int | None:
    """Locate the row index by tmdb_id, 'Title (YYYY)', or 'Title'."""
    if isinstance(title_or_id, (int, np.integer)):
        matches = df[df["tmdb_id"] == int(title_or_id)]
        return None if matches.empty else int(matches.index[0])

    query = str(title_or_id).strip()
    if query.isdigit():
        matches = df[df["tmdb_id"] == int(query)]
        if not matches.empty:
            return int(matches.index[0])

    year_match = re.match(r"^(.*?)\s*\((\d{4})\)$", query)
    if year_match:
        title_part = year_match.group(1).strip().lower()
        year_part = int(year_match.group(2))
        subset = df[
            df["title"].fillna("").str.strip().str.lower().eq(title_part)
            & df["_year_num"].eq(year_part)
        ]
    else:
        title_part = query.lower()
        subset = df[df["title"].fillna("").str.strip().str.lower().eq(title_part)]

    if subset.empty:
        return None
    return int(subset["_vote_num"].idxmax())


def compute_quality(vote_count: float) -> float:
    """Compute bounded quality score in [0, 1] from vote_count."""
    return min(1.0, math.log10(max(0.0, vote_count) + 1.0) / QUALITY_LOG_DIVISOR)


def format_result(row: pd.Series, sim: float, score: float) -> dict:
    """Build a standardized result dictionary for a candidate film."""
    year = int(row["_year_num"]) if pd.notna(row["_year_num"]) else None
    return {
        "tmdb_id": int(row["tmdb_id"]),
        "title": str(row["title"]),
        "year": year,
        "language": str(row["original_language"]),
        "audience": str(row["audience"]),
        "similarity": round(float(sim), 4),
        "score": round(float(score), 4),
        "low_votes": bool(row["low_votes"]),
    }


def recommend(
    title_or_id: str | int,
    n: int = 10,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Return (recommendations, same_franchise, other_versions) for a film."""
    df, embeddings = load_catalog()
    q_idx = find_query_index(df, title_or_id)
    if q_idx is None:
        raise ValueError(f"Film not found: {title_or_id}")

    q_row = df.iloc[q_idx]
    q_norm_title = q_row["_norm_title"]
    q_lang = str(q_row["original_language"])
    q_year = q_row["_year_num"]
    q_coll = q_row["_coll_id"]
    q_audience = str(q_row["audience"])

    sims = embeddings @ embeddings[q_idx]

    other_versions: list[dict] = []
    same_franchise: list[dict] = []
    recommendations: list[dict] = []

    for idx in range(len(df)):
        if idx == q_idx:
            continue

        row = df.iloc[idx]
        sim = float(sims[idx])
        quality = compute_quality(float(row["_vote_num"]))
        score = SIMILARITY_WEIGHT * sim + QUALITY_WEIGHT * quality

        # 1. Other versions (same normalized title, or near-identical cross-language remake)
        same_norm_title = bool(q_norm_title) and (row["_norm_title"] == q_norm_title)
        diff_lang = str(row["original_language"]) != q_lang
        close_year = (
            pd.notna(q_year)
            and pd.notna(row["_year_num"])
            and abs(float(row["_year_num"]) - float(q_year)) <= OTHER_VERSION_MAX_YEAR_DIFF
        )
        if same_norm_title or (sim >= OTHER_VERSION_MIN_SIM and diff_lang and close_year):
            other_versions.append(format_result(row, sim, score))
            continue

        # 2. Same franchise (non-empty collection_id match)
        if q_coll and row["_coll_id"] == q_coll:
            same_franchise.append(format_result(row, sim, score))
            continue

        # 3. Audience compatibility guard
        cand_audience = str(row["audience"])
        if q_audience == "family" and cand_audience in ("mature", "explicit"):
            continue
        if q_audience in ("mature", "explicit") and cand_audience == "family":
            continue

        # 4. Weak-metadata gate (skip if BOTH missing_keywords and short_overview)
        if bool(row["missing_keywords"]) and bool(row["short_overview"]):
            continue

        recommendations.append(format_result(row, sim, score))

    other_versions.sort(key=lambda r: r["similarity"], reverse=True)
    same_franchise.sort(key=lambda r: r["similarity"], reverse=True)
    same_franchise = same_franchise[:MAX_SAME_FRANCHISE]
    recommendations.sort(key=lambda r: r["score"], reverse=True)

    return recommendations[:n], same_franchise, other_versions
