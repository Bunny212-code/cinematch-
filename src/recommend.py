"""Content-based film recommender with franchise, remake, audience, keyword, and quality rules."""

from functools import lru_cache
import math
from pathlib import Path
import re
import string

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

CLEAN_PATH = Path("data") / "films_clean_v2.csv"
EMBEDDINGS_V1_PATH = Path("data") / "features" / "embeddings_v1.npy"
EMBEDDINGS_V2_PATH = Path("data") / "features" / "embeddings_v2.npy"
IDS_PATH = Path("data") / "features" / "film_ids_v1.csv"

# Scoring weights and thresholds
SIMILARITY_WEIGHT = 0.85
QUALITY_WEIGHT = 0.15
QUALITY_PCT_WEIGHT = 0.5
QUALITY_LOG_WEIGHT = 0.5
QUALITY_LOG_DIVISOR = 4.0
LOW_VOTES_QUALITY_CAP = 0.30
ERA_PENALTY = 0.05
ERA_PENALTY_MAX_YEAR_DIFF = 40

# Feature bonuses
GENRE_JACCARD_WEIGHT = 0.10
KEYWORD_WEIGHT_V5 = 0.10
KEYWORD_WEIGHT_V6 = 0.20
DIRECTOR_MATCH_BONUS = 0.05
ACTOR_MATCH_BONUS = 0.02
MAX_ACTOR_BONUS = 0.06

# Remake / other-version detection thresholds
OTHER_VERSION_MIN_SIM = 0.75

# Minimum similarity thresholds and relative confidence cutoffs
MIN_SIMILARITY = 0.45
RELATIVE_CUTOFF = 0.0
RELATIVE_CONFIDENCE_HIGH = 0.90
RELATIVE_CONFIDENCE_MEDIUM = 0.80

# Franchise caps
MAX_SAME_FRANCHISE = 4
MAX_PER_FRANCHISE_IN_RECS = 2

# Audience guardrails for family queries
FAMILY_BLOCKED_CERTS_V1 = {"R", "NC-17", "TV-MA", "X"}
FAMILY_BLOCKED_CERTS = {"R", "NC-17", "TV-MA", "X", "PG-13", "TV-14"}
FAMILY_BLOCKED_GENRE = "Horror"

# Default variant (updated after Part E evaluation)
DEFAULT_EMBEDDINGS_PATH = EMBEDDINGS_V2_PATH
DEFAULT_GENRE_WEIGHT = GENRE_JACCARD_WEIGHT
DEFAULT_KEYWORD_WEIGHT = 0.0
DEFAULT_REQUIRE_SHARED_GENRE = True
DEFAULT_USE_PART_B = True
DEFAULT_RELATIVE_CUTOFF = RELATIVE_CUTOFF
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


def split_keyword_phrases(text: str) -> list[str]:
    """Tokenizer that treats each comma-separated keyword phrase as one token."""
    return [k.strip().lower() for k in text.split(",") if k.strip()]


@lru_cache(maxsize=4)
def load_catalog(
    embeddings_path_str: str = str(DEFAULT_EMBEDDINGS_PATH),
) -> tuple[pd.DataFrame, np.ndarray, object]:
    """Load clean metadata, embeddings, and TF-IDF keyword matrix."""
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

    # Precompute both V3 (percentile-only) and Part B (blended + capped) quality scores
    pct_rank = df.groupby("original_language")["_vote_num"].rank(pct=True)
    log_quality = np.minimum(
        1.0, np.log10(np.maximum(0.0, df["_vote_num"]) + 1.0) / QUALITY_LOG_DIVISOR
    )
    blended = QUALITY_PCT_WEIGHT * pct_rank + QUALITY_LOG_WEIGHT * log_quality
    blended = np.where(df["low_votes"], np.minimum(blended, LOW_VOTES_QUALITY_CAP), blended)

    df["_quality_v3"] = pct_rank
    df["_quality_part_b"] = blended

    df["_genres_set"] = df["genres"].map(split_csv_field)
    df["_directors_set"] = df["director"].map(split_csv_field)
    df["_cast_set"] = df["top_5_cast"].map(split_csv_field)

    kw_texts = df["keywords"].fillna("").astype(str).tolist()
    vectorizer = TfidfVectorizer(
        tokenizer=split_keyword_phrases,
        lowercase=False,
        token_pattern=None,
    )
    tfidf_matrix = vectorizer.fit_transform(kw_texts)

    return df, embeddings, tfidf_matrix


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


def get_relative_confidence(sim: float, best_sim: float) -> str:
    """Map similarity relative to the query's best candidate similarity."""
    if best_sim <= 0.0:
        return "low"
    ratio = sim / best_sim
    if ratio >= RELATIVE_CONFIDENCE_HIGH:
        return "high"
    if ratio >= RELATIVE_CONFIDENCE_MEDIUM:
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
        "confidence": "low",
        "low_votes": bool(row["low_votes"]),
        "limited_data": bool(row["missing_keywords"]) or bool(row["low_votes"]),
        "_franchise_key": (
            f"coll:{row['_coll_id']}" if row["_coll_id"] else f"stem:{row['_title_stem']}"
        ),
    }


def apply_relative_confidence(items: list[dict], best_sim: float) -> None:
    """Assign relative confidence labels in-place and strip internal keys."""
    for item in items:
        item["confidence"] = get_relative_confidence(item["similarity"], best_sim)
        item.pop("_franchise_key", None)


def recommend(
    title_or_id: str | int,
    n: int = 10,
    embeddings_path: Path | str = DEFAULT_EMBEDDINGS_PATH,
    genre_weight: float = DEFAULT_GENRE_WEIGHT,
    keyword_weight: float = DEFAULT_KEYWORD_WEIGHT,
    require_shared_genre: bool = DEFAULT_REQUIRE_SHARED_GENRE,
    use_part_b: bool = DEFAULT_USE_PART_B,
    relative_cutoff: float = DEFAULT_RELATIVE_CUTOFF,
    director_bonus: float = DEFAULT_DIRECTOR_BONUS,
    actor_bonus: float = DEFAULT_ACTOR_BONUS,
    max_actor_bonus: float = DEFAULT_MAX_ACTOR_BONUS,
    min_similarity: float = MIN_SIMILARITY,
    exclude_ids: set[int] | None = None,
    languages: set[str] | None = None,
    max_audience: str | None = None,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Return (recommendations, same_franchise, other_versions) for a film."""
    df, embeddings, tfidf_matrix = load_catalog(str(embeddings_path))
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
    kw_sims = (
        (tfidf_matrix @ tfidf_matrix[q_idx].T).toarray().ravel()
        if keyword_weight > 0.0
        else None
    )

    other_versions: list[dict] = []
    same_franchise: list[dict] = []
    candidates: list[dict] = []

    seen_exclude = set(exclude_ids) if exclude_ids else set()
    allowed_langs = {l.strip().lower() for l in languages} if languages else None
    audience_rank = {"family": 0, "general": 1, "mature": 2, "explicit": 3}
    max_aud_rank = audience_rank.get(max_audience.strip().lower()) if max_audience else None
    blocked_certs = FAMILY_BLOCKED_CERTS if use_part_b else FAMILY_BLOCKED_CERTS_V1

    for idx in range(len(df)):
        if idx == q_idx:
            continue

        row = df.iloc[idx]
        if int(row["tmdb_id"]) in seen_exclude:
            continue

        sim = float(sims[idx])
        quality = float(row["_quality_part_b"] if use_part_b else row["_quality_v3"])
        score = SIMILARITY_WEIGHT * sim + QUALITY_WEIGHT * quality

        if (
            pd.notna(q_year)
            and pd.notna(row["_year_num"])
            and abs(float(row["_year_num"]) - float(q_year)) > ERA_PENALTY_MAX_YEAR_DIFF
        ):
            score -= ERA_PENALTY

        c_genres = row["_genres_set"]
        shared_genres = q_genres & c_genres
        if genre_weight > 0.0 and q_genres and c_genres:
            union_genres = q_genres | c_genres
            score += genre_weight * (len(shared_genres) / len(union_genres))

        if kw_sims is not None:
            score += keyword_weight * float(kw_sims[idx])

        if director_bonus > 0.0 and q_directors and (q_directors & row["_directors_set"]):
            score += director_bonus
        if actor_bonus > 0.0 and q_cast and row["_cast_set"]:
            shared_actors = len(q_cast & row["_cast_set"])
            score += min(max_actor_bonus, actor_bonus * shared_actors)

        # 1. Other versions
        c_titles = {t for t in (row["_norm_title"], row["_norm_orig_title"]) if t}
        same_title = bool(q_titles & c_titles)
        same_director = bool(q_directors & row["_directors_set"])
        diff_lang = str(row["original_language"]) != q_lang
        if same_title or (same_director and diff_lang and sim >= OTHER_VERSION_MIN_SIM):
            other_versions.append(format_result(row, sim, score))
            continue

        # 2. Same franchise
        if q_coll and row["_coll_id"] == q_coll:
            same_franchise.append(format_result(row, sim, score))
            continue

        # 3. Audience compatibility guard
        cand_audience = str(row["audience"])
        cand_cert = str(row["certification"]).strip().upper()
        if q_audience == "family":
            if (
                cand_audience in ("mature", "explicit")
                or cand_cert in blocked_certs
                or FAMILY_BLOCKED_GENRE in c_genres
            ):
                continue
        if q_audience in ("mature", "explicit") and cand_audience == "family":
            continue

        # 4. Weak-metadata gate
        if bool(row["missing_keywords"]) and bool(row["short_overview"]):
            continue

        # 5. Shared-genre gate
        if require_shared_genre and not shared_genres:
            continue

        # 6. Absolute minimum similarity & optional user filters
        if sim < min_similarity:
            continue
        if allowed_langs and str(row["original_language"]).lower() not in allowed_langs:
            continue
        if max_aud_rank is not None and audience_rank.get(cand_audience, 1) > max_aud_rank:
            continue

        candidates.append(format_result(row, sim, score))

    best_sim = max((c["similarity"] for c in candidates), default=0.0)
    if relative_cutoff > 0.0 and best_sim > 0.0:
        min_rel_sim = relative_cutoff * best_sim
        candidates = [c for c in candidates if c["similarity"] >= min_rel_sim]

    other_versions.sort(key=lambda r: r["similarity"], reverse=True)
    same_franchise.sort(key=lambda r: r["similarity"], reverse=True)
    same_franchise = same_franchise[:MAX_SAME_FRANCHISE]

    candidates.sort(key=lambda r: r["score"], reverse=True)
    recommendations: list[dict] = []
    franchise_counts: dict[str, int] = {}
    for item in candidates:
        fkey = item["_franchise_key"]
        if franchise_counts.get(fkey, 0) >= MAX_PER_FRANCHISE_IN_RECS:
            continue
        franchise_counts[fkey] = franchise_counts.get(fkey, 0) + 1
        recommendations.append(item)
        if len(recommendations) >= n:
            break

    ref_sim = best_sim if best_sim > 0.0 else 1.0
    apply_relative_confidence(recommendations, ref_sim)
    apply_relative_confidence(same_franchise, ref_sim)
    apply_relative_confidence(other_versions, ref_sim)

    return recommendations, same_franchise, other_versions
