"""Content-based film recommender with franchise, remake, audience, and quality rules."""

from functools import lru_cache
from pathlib import Path
import re
import string

import numpy as np
import pandas as pd

CLEAN_PATH = Path("data") / "films_clean_v2.csv"
EMBEDDINGS_V1_PATH = Path("data") / "features" / "embeddings_v1.npy"
EMBEDDINGS_V2_PATH = Path("data") / "features" / "embeddings_v2.npy"
IDS_PATH = Path("data") / "features" / "film_ids_v1.csv"

# Scoring weights and thresholds
SIMILARITY_WEIGHT = 0.85
QUALITY_WEIGHT = 0.15
ERA_PENALTY = 0.05
ERA_PENALTY_MAX_YEAR_DIFF = 40

# Variant V3 / V4 feature bonuses
GENRE_JACCARD_WEIGHT = 0.10
DIRECTOR_MATCH_BONUS = 0.05
ACTOR_MATCH_BONUS = 0.02
MAX_ACTOR_BONUS = 0.06

# Remake / other-version detection thresholds
OTHER_VERSION_MIN_SIM = 0.75

# Minimum similarity threshold (below this, return fewer results rather than weak matches)
MIN_SIMILARITY = 0.45
CONFIDENCE_HIGH_SIM = 0.70
CONFIDENCE_MEDIUM_SIM = 0.55

# Franchise caps
MAX_SAME_FRANCHISE = 4
MAX_PER_FRANCHISE_IN_RECS = 2

# Audience guardrails for family queries
FAMILY_BLOCKED_CERTS = {"R", "NC-17", "TV-MA", "X"}
FAMILY_BLOCKED_GENRE = "Horror"

# Default variant (V3: all-mpnet-base-v2 + 0.10*genre_jaccard + shared_genre_gate)
DEFAULT_EMBEDDINGS_PATH = EMBEDDINGS_V2_PATH
DEFAULT_GENRE_WEIGHT = GENRE_JACCARD_WEIGHT
DEFAULT_REQUIRE_SHARED_GENRE = True
DEFAULT_DIRECTOR_BONUS = 0.0
DEFAULT_ACTOR_BONUS = 0.0
DEFAULT_MAX_ACTOR_BONUS = 0.0


def normalize_title(title: object) -> str:
    """Lowercase title, remove punctuation, and collapse whitespace."""
    if pd.isna(title):
        return ""
    text = str(title).lower()
    text = text.translate(str.maketrans("", "", string.punctuation))
    return re.sub(r"\s+", " ", text).strip()


def get_title_stem(title: object) -> str:
    """Return text before the first colon, with trailing numbers and years removed."""
    if pd.isna(title):
        return ""
    text = str(title).split(":", 1)[0].strip()
    while True:
        updated = re.sub(r"(?:\s*\(\d{4}\)|\s+\d+)\s*$", "", text).strip()
        if updated == text:
            break
        text = updated
    return normalize_title(text)


def normalize_collection_id(val: object) -> str:
    """Return clean string collection_id, or '' if missing."""
    if pd.isna(val) or str(val).strip() == "":
        return ""
    try:
        return str(int(float(val)))
    except (ValueError, TypeError):
        return str(val).strip()


def split_csv_field(val: object) -> set[str]:
    """Split a comma-separated metadata field into a stripped set."""
    if pd.isna(val):
        return set()
    return {item.strip() for item in str(val).split(",") if item.strip()}


@lru_cache(maxsize=4)
def load_catalog(embeddings_path_str: str = str(DEFAULT_EMBEDDINGS_PATH)) -> tuple[pd.DataFrame, np.ndarray]:
    """Load clean metadata aligned to the given embeddings .npy file."""
    clean_df = pd.read_csv(CLEAN_PATH)
    ids_df = pd.read_csv(IDS_PATH)
    embeddings = np.load(embeddings_path_str)

    df = ids_df.merge(clean_df, on="tmdb_id", how="left")
    df["_norm_title"] = df["title"].map(normalize_title)
    df["_norm_orig_title"] = df["original_title"].map(normalize_title)
    df["_title_stem"] = df["title"].map(get_title_stem)
    df["_coll_id"] = df["collection_id"].map(normalize_collection_id)
    df["_year_num"] = pd.to_numeric(df["release_year"], errors="coerce")
    df["_vote_num"] = pd.to_numeric(df["vote_count"], errors="coerce").fillna(0)
    df["_quality"] = df.groupby("original_language")["_vote_num"].rank(pct=True)
    df["_genres_set"] = df["genres"].map(split_csv_field)
    df["_directors_set"] = df["director"].map(split_csv_field)
    df["_cast_set"] = df["top_5_cast"].map(split_csv_field)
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


def get_confidence_label(sim: float) -> str:
    """Map cosine similarity to a simple confidence label."""
    if sim >= CONFIDENCE_HIGH_SIM:
        return "high"
    if sim >= CONFIDENCE_MEDIUM_SIM:
        return "medium"
    return "low"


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
        "confidence": get_confidence_label(sim),
        "low_votes": bool(row["low_votes"]),
        "_franchise_key": (
            f"coll:{row['_coll_id']}" if row["_coll_id"] else f"stem:{row['_title_stem']}"
        ),
    }


def recommend(
    title_or_id: str | int,
    n: int = 10,
    embeddings_path: Path | str = DEFAULT_EMBEDDINGS_PATH,
    genre_weight: float = DEFAULT_GENRE_WEIGHT,
    require_shared_genre: bool = DEFAULT_REQUIRE_SHARED_GENRE,
    director_bonus: float = DEFAULT_DIRECTOR_BONUS,
    actor_bonus: float = DEFAULT_ACTOR_BONUS,
    max_actor_bonus: float = DEFAULT_MAX_ACTOR_BONUS,
    min_similarity: float = MIN_SIMILARITY,
    exclude_ids: set[int] | None = None,
    languages: set[str] | None = None,
    max_audience: str | None = None,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Return (recommendations, same_franchise, other_versions) for a film."""
    df, embeddings = load_catalog(str(embeddings_path))
    q_idx = find_query_index(df, title_or_id)
    if q_idx is None:
        raise ValueError(f"Film not found: {title_or_id}")

    q_row = df.iloc[q_idx]
    q_titles = {t for t in (q_row["_norm_title"], q_row["_norm_orig_title"]) if t}
    q_lang = str(q_row["original_language"])
    q_year = q_row["_year_num"]
    q_coll = q_row["_coll_id"]
    q_audience = str(q_row["audience"])
    q_genres = q_row["_genres_set"]
    q_directors = q_row["_directors_set"]
    q_cast = q_row["_cast_set"]

    sims = embeddings @ embeddings[q_idx]

    other_versions: list[dict] = []
    same_franchise: list[dict] = []
    candidates: list[dict] = []

    seen_exclude = set(exclude_ids) if exclude_ids else set()
    allowed_langs = {l.strip().lower() for l in languages} if languages else None
    audience_rank = {"family": 0, "general": 1, "mature": 2, "explicit": 3}
    max_aud_rank = audience_rank.get(max_audience.strip().lower()) if max_audience else None

    for idx in range(len(df)):
        if idx == q_idx:
            continue

        row = df.iloc[idx]
        if int(row["tmdb_id"]) in seen_exclude:
            continue

        sim = float(sims[idx])
        quality = float(row["_quality"])
        score = SIMILARITY_WEIGHT * sim + QUALITY_WEIGHT * quality

        # Era penalty when release years differ by more than 40 years
        if (
            pd.notna(q_year)
            and pd.notna(row["_year_num"])
            and abs(float(row["_year_num"]) - float(q_year)) > ERA_PENALTY_MAX_YEAR_DIFF
        ):
            score -= ERA_PENALTY

        # Genre overlap (V3 / V4)
        c_genres = row["_genres_set"]
        shared_genres = q_genres & c_genres
        if genre_weight > 0.0 and q_genres and c_genres:
            union_genres = q_genres | c_genres
            score += genre_weight * (len(shared_genres) / len(union_genres))

        # Director and cast bonuses (V4)
        if director_bonus > 0.0 and q_directors and (q_directors & row["_directors_set"]):
            score += director_bonus
        if actor_bonus > 0.0 and q_cast and row["_cast_set"]:
            shared_actors = len(q_cast & row["_cast_set"])
            score += min(max_actor_bonus, actor_bonus * shared_actors)

        # 1. Other versions: same normalised title/original_title, or same director + diff language + sim >= 0.75
        c_titles = {t for t in (row["_norm_title"], row["_norm_orig_title"]) if t}
        same_title = bool(q_titles & c_titles)
        same_director = bool(q_directors & row["_directors_set"])
        diff_lang = str(row["original_language"]) != q_lang
        if same_title or (same_director and diff_lang and sim >= OTHER_VERSION_MIN_SIM):
            other_versions.append(format_result(row, sim, score))
            continue

        # 2. Same franchise (non-empty collection_id match)
        if q_coll and row["_coll_id"] == q_coll:
            same_franchise.append(format_result(row, sim, score))
            continue

        # 3. Audience compatibility guard
        cand_audience = str(row["audience"])
        cand_cert = str(row["certification"]).strip().upper()
        if q_audience == "family":
            if (
                cand_audience in ("mature", "explicit")
                or cand_cert in FAMILY_BLOCKED_CERTS
                or FAMILY_BLOCKED_GENRE in c_genres
            ):
                continue
        if q_audience in ("mature", "explicit") and cand_audience == "family":
            continue

        # 4. Weak-metadata gate (skip if BOTH missing_keywords and short_overview)
        if bool(row["missing_keywords"]) and bool(row["short_overview"]):
            continue

        # 5. Shared-genre gate (V3 / V4)
        if require_shared_genre and not shared_genres:
            continue

        # 6. Minimum similarity threshold & optional user filters
        if sim < min_similarity:
            continue
        if allowed_langs and str(row["original_language"]).lower() not in allowed_langs:
            continue
        if max_aud_rank is not None and audience_rank.get(cand_audience, 1) > max_aud_rank:
            continue

        candidates.append(format_result(row, sim, score))

    other_versions.sort(key=lambda r: r["similarity"], reverse=True)
    same_franchise.sort(key=lambda r: r["similarity"], reverse=True)
    same_franchise = same_franchise[:MAX_SAME_FRANCHISE]

    # Sort recommendations by score and cap at MAX_PER_FRANCHISE_IN_RECS per franchise
    candidates.sort(key=lambda r: r["score"], reverse=True)
    recommendations: list[dict] = []
    franchise_counts: dict[str, int] = {}
    for item in candidates:
        fkey = item.pop("_franchise_key")
        if franchise_counts.get(fkey, 0) >= MAX_PER_FRANCHISE_IN_RECS:
            continue
        franchise_counts[fkey] = franchise_counts.get(fkey, 0) + 1
        recommendations.append(item)
        if len(recommendations) >= n:
            break

    for item in other_versions:
        item.pop("_franchise_key", None)
    for item in same_franchise:
        item.pop("_franchise_key", None)

    return recommendations, same_franchise, other_versions
