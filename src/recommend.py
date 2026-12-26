"""Content-based film recommender with franchise, remake, audience, keyword, and quality rules."""

from collections import Counter
from functools import lru_cache
from pathlib import Path
import re
import string

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

CLEAN_PATH = Path("data") / "films_clean_v2.csv"
BLOCKLIST_PATH = Path("data") / "blocklist.csv"
REMAKES_PATH = Path("data") / "remakes.csv"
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
ANIMATION_MISMATCH_PENALTY = 0.08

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
MIN_SIMILARITY = 0.35
FALLBACK_MIN_SIMILARITY = 0.35
MIN_RESULTS_BEFORE_FALLBACK = 5
RELATIVE_CUTOFF = 0.0
RELATIVE_CONFIDENCE_HIGH = 0.90
RELATIVE_CONFIDENCE_MEDIUM = 0.80

# Genre gate modes: "hard", "related", or "off"
GENRE_GATE_MODE = "related"
GENRE_GROUPS = (
    {"Thriller", "Mystery", "Crime", "Horror"},
    {"Science Fiction", "Fantasy", "Adventure", "Action", "Western"},
    {"Drama", "Romance", "History", "War", "Music"},
    {"Animation", "Family", "Comedy"},
)

# Franchise caps & same-language list cap
MAX_SAME_FRANCHISE = 4
MAX_PER_FRANCHISE_IN_RECS = 2
MAX_SAME_LANGUAGE = 5

# Language bias bonuses (non-English queries only, gated by similarity)
SAME_LANGUAGE_BONUS = 0.03
SAME_LANG_MIN_SIM = 0.50
INDIAN_LANGUAGES = {"hi", "ta", "te", "ml", "kn", "bn", "mr"}

# Reason limits and keyword noise filtering
MAX_REASON_KEYWORDS = 2
REASON_MAX_KW_DOC_PCT = 0.03
REASON_KW_STOPLIST = {
    "south korea",
    "seoul",
    "india",
    "usa",
    "london",
    "new york city",
    "paris",
    "based on novel or book",
    "sequel",
    "woman director",
    "aftercreditsstinger",
    "duringcreditsstinger",
}

# Audience guardrails for family queries
FAMILY_BLOCKED_CERTS_V1 = {"R", "NC-17", "TV-MA", "X"}
FAMILY_BLOCKED_CERTS = {"R", "NC-17", "TV-MA", "X", "PG-13", "TV-14"}
FAMILY_BLOCKED_GENRE = "Horror"
FAMILY_BLOCKED_GENRES = {"Horror", "Thriller", "Crime", "War"}


def is_family_friendly_film(
    rec: dict,
    family_pg13_animation_ok: bool = True,
    blocked_certs: set[str] | None = None,
) -> bool:
    """Shared strict family-friendly rule used by recommend(), Browse, Search, and max_audience=family.

    Respects data/audience_overrides.csv hand decisions first.
    Otherwise blocks mature/explicit/unknown audiences, blocked genres
    (Horror, Thriller, Crime, War), and blocked certifications
    (except PG-13/TV-14 Animation when enabled).
    """
    aud = str(rec.get("audience", "")).strip().lower()
    src = str(rec.get("audience_source", "")).strip().lower()
    if src == "override":
        return aud == "family"
    if aud not in ("family", "general"):
        return False

    c_genres = rec.get("genres_set", set())
    if c_genres & FAMILY_BLOCKED_GENRES:
        return False

    cert_set = FAMILY_BLOCKED_CERTS if blocked_certs is None else blocked_certs
    cert = str(rec.get("cert", "")).strip().upper()
    if cert in cert_set:
        if not (family_pg13_animation_ok and cert in ("PG-13", "TV-14") and "Animation" in c_genres):
            return False
    return True

# Top-100 reranking (disabled by default after 5-setting comparison)
RERANK_ENABLED = False
RERANK_TOP_K = 100
RERANK_SIM_WEIGHT = 0.60
RERANK_GENRE_WEIGHT = 0.20
RERANK_KEYWORD_WEIGHT = 0.20

# Rule-based fix flags
REMAKES_MAP_ENABLED = True
ANIMATION_PENALTY_ENABLED = True
INDIAN_SAME_LANGUAGE_FIRST = False
INDIAN_SAME_LANG_FIRST_MIN_SIM = 0.30
HUBNESS_FIX = False
HUBNESS_NEIGHBORS = 10
HUBNESS_PENALTY = 0.0
SHRUNK_LANG_PERCENTILE = False
SHRUNK_LANG_MIN_POOL = 100
SHRUNK_LANG_PRIOR_M = 100.0

# Refinement feature flags (Step 1) — V3 (A+B+C) selected as default
FAMILY_PG13_ANIMATION_OK = True
RATING_IN_QUALITY = True
RATING_PRIOR_M = 300.0
FRANCHISE_BY_TITLE_STEM = True
MIN_FRANCHISE_PREFIX_LEN = 4

# Default variant (updated after refinement Step 4 choice)
DEFAULT_EMBEDDINGS_PATH = EMBEDDINGS_V2_PATH
DEFAULT_GENRE_WEIGHT = GENRE_JACCARD_WEIGHT
DEFAULT_KEYWORD_WEIGHT = 0.0
DEFAULT_GENRE_GATE_MODE = GENRE_GATE_MODE
DEFAULT_QUALITY_WEIGHT = QUALITY_WEIGHT
DEFAULT_USE_PART_B = True
DEFAULT_RELATIVE_CUTOFF = RELATIVE_CUTOFF
DEFAULT_SAME_LANGUAGE_BONUS = SAME_LANGUAGE_BONUS
DEFAULT_DIRECTOR_BONUS = 0.0
DEFAULT_ACTOR_BONUS = 0.0
DEFAULT_MAX_ACTOR_BONUS = 0.0
DEFAULT_FAMILY_PG13_ANIMATION_OK = FAMILY_PG13_ANIMATION_OK
DEFAULT_RATING_IN_QUALITY = RATING_IN_QUALITY
DEFAULT_FRANCHISE_BY_TITLE_STEM = FRANCHISE_BY_TITLE_STEM
DEFAULT_REMAKES_MAP_ENABLED = REMAKES_MAP_ENABLED
DEFAULT_ANIMATION_PENALTY_ENABLED = ANIMATION_PENALTY_ENABLED
DEFAULT_RERANK_ENABLED = RERANK_ENABLED
DEFAULT_INDIAN_SAME_LANGUAGE_FIRST = INDIAN_SAME_LANGUAGE_FIRST
DEFAULT_HUBNESS_FIX = HUBNESS_FIX
DEFAULT_HUBNESS_PENALTY = HUBNESS_PENALTY
DEFAULT_SHRUNK_LANG_PERCENTILE = SHRUNK_LANG_PERCENTILE


def get_ranking_settings_key() -> tuple:
    """Return a hashable tuple of current default ranking settings for API cache keys."""
    return (
        DEFAULT_GENRE_GATE_MODE,
        DEFAULT_GENRE_WEIGHT,
        DEFAULT_KEYWORD_WEIGHT,
        DEFAULT_QUALITY_WEIGHT,
        DEFAULT_SAME_LANGUAGE_BONUS,
        SAME_LANG_MIN_SIM,
        MIN_SIMILARITY,
        FALLBACK_MIN_SIMILARITY,
        DEFAULT_FAMILY_PG13_ANIMATION_OK,
        DEFAULT_RATING_IN_QUALITY,
        DEFAULT_FRANCHISE_BY_TITLE_STEM,
        DEFAULT_REMAKES_MAP_ENABLED,
        DEFAULT_ANIMATION_PENALTY_ENABLED,
        ANIMATION_MISMATCH_PENALTY,
        DEFAULT_RERANK_ENABLED,
        RERANK_TOP_K,
        RERANK_SIM_WEIGHT,
        RERANK_GENRE_WEIGHT,
        RERANK_KEYWORD_WEIGHT,
        DEFAULT_INDIAN_SAME_LANGUAGE_FIRST,
        INDIAN_SAME_LANG_FIRST_MIN_SIM,
        DEFAULT_HUBNESS_FIX,
        HUBNESS_NEIGHBORS,
        DEFAULT_HUBNESS_PENALTY,
        DEFAULT_SHRUNK_LANG_PERCENTILE,
    )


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
) -> tuple[pd.DataFrame, np.ndarray, object, list[dict], Counter]:
    """Load metadata, embeddings, TF-IDF matrix, pre-extracted rows, and keyword counts."""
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

    pct_rank = df.groupby("original_language")["_vote_num"].rank(pct=True)
    log_quality = np.minimum(
        1.0, np.log10(np.maximum(0.0, df["_vote_num"]) + 1.0) / QUALITY_LOG_DIVISOR
    )
    blended = QUALITY_PCT_WEIGHT * pct_rank + QUALITY_LOG_WEIGHT * log_quality
    blended = np.where(df["low_votes"], np.minimum(blended, LOW_VOTES_QUALITY_CAP), blended)

    df["_quality_v3"] = pct_rank
    df["_quality_part_b"] = blended

    # Refinement C: shrunk Bayesian rating percentile blended 50/50 with popularity quality
    df["_vote_avg_num"] = pd.to_numeric(df["vote_average"], errors="coerce").fillna(0.0)
    eligible_mask = df["_vote_num"] >= 50
    c_mean = float(df.loc[eligible_mask, "_vote_avg_num"].mean()) if eligible_mask.any() else 0.0
    v_col = df["_vote_num"]
    r_col = df["_vote_avg_num"]
    df["_shrunk_rating"] = (v_col / (v_col + RATING_PRIOR_M)) * r_col + (
        RATING_PRIOR_M / (v_col + RATING_PRIOR_M)
    ) * c_mean
    rating_pct = df.groupby("original_language")["_shrunk_rating"].rank(pct=True)
    pop_blended_raw = QUALITY_PCT_WEIGHT * pct_rank + QUALITY_LOG_WEIGHT * log_quality
    rated_blended = 0.5 * rating_pct + 0.5 * pop_blended_raw
    df["_quality_rated"] = np.where(
        df["low_votes"], np.minimum(rated_blended, LOW_VOTES_QUALITY_CAP), rated_blended
    )

    # Shrunk within-language percentile toward global percentile for small language pools (< 100 films)
    lang_counts = df.groupby("original_language")["tmdb_id"].transform("count")
    global_vote_pct = df["_vote_num"].rank(pct=True)
    global_rating_pct = df["_shrunk_rating"].rank(pct=True)
    w_lang = lang_counts / (lang_counts + SHRUNK_LANG_PRIOR_M)
    small_pool = lang_counts < SHRUNK_LANG_MIN_POOL
    shrunk_vote_pct = np.where(
        small_pool, w_lang * pct_rank + (1.0 - w_lang) * global_vote_pct, pct_rank
    )
    shrunk_rating_pct = np.where(
        small_pool, w_lang * rating_pct + (1.0 - w_lang) * global_rating_pct, rating_pct
    )
    pop_shrunk = QUALITY_PCT_WEIGHT * shrunk_vote_pct + QUALITY_LOG_WEIGHT * log_quality
    rated_shrunk = 0.5 * shrunk_rating_pct + 0.5 * pop_shrunk
    df["_quality_rated_shrunk"] = np.where(
        df["low_votes"], np.minimum(rated_shrunk, LOW_VOTES_QUALITY_CAP), rated_shrunk
    )
    df["_rating_pct"] = rating_pct
    df["_lang_count"] = lang_counts

    df["_colon_prefix"] = df["title"].fillna("").astype(str).map(
        lambda t: t.split(":", 1)[0].strip().lower()
    )

    df["_genres_set"] = df["genres"].map(split_csv_field)
    df["_directors_set"] = df["director"].map(split_csv_field)
    df["_cast_set"] = df["top_5_cast"].map(split_csv_field)
    df["_kw_set"] = df["keywords"].fillna("").astype(str).map(lambda s: set(split_keyword_phrases(s)))

    kw_doc_freq: Counter = Counter()
    for kw_set in df["_kw_set"]:
        kw_doc_freq.update(kw_set)

    kw_texts = df["keywords"].fillna("").astype(str).tolist()
    vectorizer = TfidfVectorizer(
        tokenizer=split_keyword_phrases,
        lowercase=False,
        token_pattern=None,
    )
    tfidf_matrix = vectorizer.fit_transform(kw_texts)

    # Pre-extract fast Python dicts so recommend() avoids df.iloc overhead
    records: list[dict] = []
    for row in df.to_dict(orient="records"):
        year_val = None if pd.isna(row["_year_num"]) else int(row["_year_num"])
        records.append(
            {
                "tmdb_id": int(row["tmdb_id"]),
                "title": str(row["title"]),
                "year": year_val,
                "lang": str(row["original_language"]),
                "audience": str(row["audience"]),
                "audience_source": "" if pd.isna(row.get("audience_source")) else str(row["audience_source"]).strip().lower(),
                "cert": "" if pd.isna(row["certification"]) else str(row["certification"]).strip().upper(),
                "low_votes": bool(row["low_votes"]),
                "missing_keywords": bool(row["missing_keywords"]),
                "short_overview": bool(row["short_overview"]),
                "norm_titles": {t for t in (row["_norm_title"], row["_norm_orig_title"]) if t},
                "title_stem": row["_title_stem"],
                "coll_id": row["_coll_id"],
                "quality_v3": float(row["_quality_v3"]),
                "quality_part_b": float(row["_quality_part_b"]),
                "quality_rated": float(row["_quality_rated"]),
                "quality_rated_shrunk": float(row["_quality_rated_shrunk"]),
                "vote_count": int(row["_vote_num"]),
                "shrunk_rating": float(row["_shrunk_rating"]),
                "rating_pct": float(row["_rating_pct"]),
                "lang_count": int(row["_lang_count"]),
                "colon_prefix": str(row["_colon_prefix"]),
                "genres_set": row["_genres_set"],
                "directors_set": row["_directors_set"],
                "cast_set": row["_cast_set"],
                "kw_set": row["_kw_set"],
                "franchise_key": f"coll:{row['_coll_id']}" if row["_coll_id"] else f"stem:{row['_title_stem']}",
            }
        )

    return df, embeddings, tfidf_matrix, records, kw_doc_freq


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


@lru_cache(maxsize=4)
def get_hubness_neighborhood_means(embeddings_path: str, k: int = HUBNESS_NEIGHBORS) -> np.ndarray:
    """Compute r_c: each film's mean cosine similarity to its k nearest neighbours (excluding self)."""
    _, embeddings, _, _, _ = load_catalog(embeddings_path)
    sim_matrix = embeddings @ embeddings.T
    np.fill_diagonal(sim_matrix, -np.inf)
    # Partition top-k values per row efficiently
    top_k = np.partition(sim_matrix, -k, axis=1)[:, -k:]
    return top_k.mean(axis=1).astype(np.float32)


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


def build_reason(
    q_rec: dict,
    c_rec: dict,
    kw_doc_freq: Counter,
    total_films: int = 0,
) -> str:
    """Build a purely factual reason string from shared metadata."""
    parts: list[str] = []

    shared_genres = sorted(q_rec["genres_set"] & c_rec["genres_set"])
    if shared_genres:
        parts.append(f"Shares: {', '.join(shared_genres)}")

    max_doc_freq = (REASON_MAX_KW_DOC_PCT * total_films) if total_films > 0 else None
    eligible_kws = [
        kw
        for kw in (q_rec["kw_set"] & c_rec["kw_set"])
        if kw.lower() not in REASON_KW_STOPLIST
        and (max_doc_freq is None or kw_doc_freq[kw] <= max_doc_freq)
    ]
    shared_kws = sorted(
        eligible_kws,
        key=lambda kw: (kw_doc_freq[kw], kw),
    )[:MAX_REASON_KEYWORDS]
    if shared_kws:
        parts.append(f"Keywords: {', '.join(shared_kws)}")

    shared_dirs = sorted(q_rec["directors_set"] & c_rec["directors_set"])
    if shared_dirs:
        parts.append(f"Director: {', '.join(shared_dirs)}")

    shared_cast = sorted(q_rec["cast_set"] & c_rec["cast_set"])
    if shared_cast:
        parts.append(f"Cast: {', '.join(shared_cast)}")

    return " | ".join(parts)


@lru_cache(maxsize=1)
def load_remakes() -> dict[int, set[str]]:
    """Load remake/alternate-version groups from data/remakes.csv as tmdb_id -> group_ids."""
    if not REMAKES_PATH.exists():
        return {}
    df = pd.read_csv(REMAKES_PATH)
    groups: dict[int, set[str]] = {}
    for row in df.to_dict(orient="records"):
        gid = str(row.get("group_id", "")).strip()
        tid = pd.to_numeric(row.get("tmdb_id"), errors="coerce")
        if gid and pd.notna(tid):
            groups.setdefault(int(tid), set()).add(gid)
    return groups


@lru_cache(maxsize=1)
def load_blocklist() -> set[tuple[int, int]]:
    """Load manual (query_tmdb_id, blocked_tmdb_id) pairs from data/blocklist.csv."""
    if not BLOCKLIST_PATH.exists():
        return set()
    df = pd.read_csv(BLOCKLIST_PATH)
    pairs: set[tuple[int, int]] = set()
    for row in df.to_dict(orient="records"):
        qid = pd.to_numeric(row.get("query_tmdb_id"), errors="coerce")
        bid = pd.to_numeric(row.get("blocked_tmdb_id"), errors="coerce")
        if pd.notna(qid) and pd.notna(bid):
            pairs.add((int(qid), int(bid)))
    return pairs


def is_tone_mismatch(q_genres: set[str], c_genres: set[str]) -> bool:
    """Prevent non-Family Action films from matching quiet Family dramas that lack Action."""
    if "Action" in q_genres and "Family" not in q_genres:
        if "Family" in c_genres and "Action" not in c_genres:
            return True
    return False


def get_language_group(lang: str) -> str:
    """Return 'Indian' for Indian languages, otherwise the language code itself."""
    return "Indian" if lang in INDIAN_LANGUAGES else lang


def passes_genre_gate(q_genres: set[str], c_genres: set[str], mode: str) -> bool:
    """Check whether candidate genres pass the configured genre gate mode."""
    if mode == "off":
        return True
    if q_genres & c_genres:
        return True
    if mode == "related":
        return any((q_genres & grp) and (c_genres & grp) for grp in GENRE_GROUPS)
    return False


def format_result(
    rec: dict,
    sim: float,
    score: float,
    q_rec: dict,
    kw_doc_freq: Counter,
    fallback: bool = False,
    total_films: int = 0,
) -> dict:
    """Build a standardized result dictionary for a candidate film."""
    return {
        "tmdb_id": rec["tmdb_id"],
        "title": rec["title"],
        "year": rec["year"],
        "language": rec["lang"],
        "audience": rec["audience"],
        "similarity": round(float(sim), 4),
        "score": round(float(score), 4),
        "confidence": "low",
        "low_votes": rec["low_votes"],
        "limited_data": rec["missing_keywords"] or rec["low_votes"],
        "fallback": fallback,
        "no_good_matches": False,
        "reason": build_reason(q_rec, rec, kw_doc_freq, total_films=total_films),
        "_franchise_key": rec["franchise_key"],
    }


def finalize_list(
    items: list[dict],
    best_sim: float,
    no_good_matches: bool = False,
) -> None:
    """Assign relative confidence labels (keeping fallback='low') and strip internal keys."""
    for item in items:
        if item.get("fallback"):
            item["confidence"] = "low"
        else:
            item["confidence"] = get_relative_confidence(item["similarity"], best_sim)
        item["no_good_matches"] = no_good_matches
        item.pop("_franchise_key", None)


def _is_same_franchise_by_rule(
    q_rec: dict,
    c_rec: dict,
    franchise_by_title_stem: bool,
) -> bool:
    """Return True if candidate belongs to the query's franchise."""
    if q_rec["coll_id"] and c_rec["coll_id"] == q_rec["coll_id"]:
        return True
    if franchise_by_title_stem:
        qp = q_rec["colon_prefix"]
        if len(qp) >= MIN_FRANCHISE_PREFIX_LEN and c_rec["colon_prefix"] == qp:
            return True
    return False


def _rerank_top_k(
    candidates: list[dict],
    q_rec: dict,
    records: list[dict],
    id_to_idx: dict[int, int],
    kw_sims: np.ndarray | None,
    quality_weight: float,
    use_part_b: bool,
    rating_in_quality: bool,
    same_language_bonus: float,
    director_bonus: float,
    actor_bonus: float,
    max_actor_bonus: float,
    animation_penalty_enabled: bool,
    rerank_weights: tuple[float, float, float] | None = None,
) -> list[dict]:
    """Take top RERANK_TOP_K candidates by similarity and rerank with plot/genre/keyword weights."""
    candidates.sort(key=lambda r: r["similarity"], reverse=True)
    pool = candidates[:RERANK_TOP_K]

    if rerank_weights is not None:
        sim_w, genre_w, kw_w = rerank_weights
    else:
        sim_w, genre_w, kw_w = RERANK_SIM_WEIGHT, RERANK_GENRE_WEIGHT, RERANK_KEYWORD_WEIGHT
    no_kw_sim_w = sim_w + kw_w
    no_kw_genre_w = genre_w

    q_lang = q_rec["lang"]
    q_year = q_rec["year"]
    q_genres = q_rec["genres_set"]
    q_directors = q_rec["directors_set"]
    q_cast = q_rec["cast_set"]
    q_has_kw = not q_rec["missing_keywords"]

    for item in pool:
        c_idx = id_to_idx[item["tmdb_id"]]
        c_rec = records[c_idx]
        sim = float(item["similarity"])
        c_genres = c_rec["genres_set"]
        genre_jaccard = (
            len(q_genres & c_genres) / len(q_genres | c_genres)
            if (q_genres and c_genres)
            else 0.0
        )

        both_have_kw = q_has_kw and (not c_rec["missing_keywords"]) and (kw_sims is not None)
        if both_have_kw:
            score = sim_w * sim + genre_w * genre_jaccard + kw_w * float(kw_sims[c_idx])
        else:
            score = no_kw_sim_w * sim + no_kw_genre_w * genre_jaccard

        if rating_in_quality:
            quality = c_rec["quality_rated"]
        else:
            quality = c_rec["quality_part_b"] if use_part_b else c_rec["quality_v3"]
        score += quality_weight * quality

        c_year = c_rec["year"]
        if q_year is not None and c_year is not None and abs(c_year - q_year) > ERA_PENALTY_MAX_YEAR_DIFF:
            score -= ERA_PENALTY
        if animation_penalty_enabled and ("Animation" in q_genres) != ("Animation" in c_genres):
            score -= ANIMATION_MISMATCH_PENALTY
        if q_lang != "en" and same_language_bonus > 0.0 and sim >= SAME_LANG_MIN_SIM:
            if c_rec["lang"] == q_lang:
                score += same_language_bonus
            elif get_language_group(c_rec["lang"]) == get_language_group(q_lang):
                score += 0.5 * same_language_bonus
        if director_bonus > 0.0 and q_directors and (q_directors & c_rec["directors_set"]):
            score += director_bonus
        if actor_bonus > 0.0 and q_cast and c_rec["cast_set"]:
            score += min(max_actor_bonus, actor_bonus * len(q_cast & c_rec["cast_set"]))

        item["score"] = round(float(score), 4)

    return pool


def _collect_candidates(
    q_idx: int,
    q_rec: dict,
    records: list[dict],
    sims: np.ndarray,
    kw_sims: np.ndarray | None,
    kw_doc_freq: Counter,
    genre_weight: float,
    keyword_weight: float,
    quality_weight: float,
    genre_gate_mode: str,
    use_part_b: bool,
    family_pg13_animation_ok: bool,
    rating_in_quality: bool,
    franchise_by_title_stem: bool,
    same_language_bonus: float,
    director_bonus: float,
    actor_bonus: float,
    max_actor_bonus: float,
    min_similarity: float,
    seen_exclude: set[int],
    allowed_langs: set[str] | None,
    max_aud_rank: int | None,
    fallback: bool = False,
    remake_groups: dict[int, set[str]] | None = None,
    animation_penalty_enabled: bool = DEFAULT_ANIMATION_PENALTY_ENABLED,
    shrunk_lang_percentile: bool = DEFAULT_SHRUNK_LANG_PERCENTILE,
    hubness_penalty: float = DEFAULT_HUBNESS_PENALTY,
    hub_r: np.ndarray | None = None,
    hub_median_r: float = 0.0,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Collect candidates, same_franchise, and other_versions for one pass."""
    q_titles = q_rec["norm_titles"]
    q_lang = q_rec["lang"]
    q_year = q_rec["year"]
    q_coll = q_rec["coll_id"]
    q_audience = q_rec["audience"]
    q_genres = q_rec["genres_set"]
    q_directors = q_rec["directors_set"]
    q_cast = q_rec["cast_set"]
    q_remake_gids = remake_groups.get(q_rec["tmdb_id"], set()) if remake_groups else set()

    audience_rank = {"family": 0, "general": 1, "mature": 2, "explicit": 3}
    blocked_certs = FAMILY_BLOCKED_CERTS if use_part_b else FAMILY_BLOCKED_CERTS_V1

    other_versions: list[dict] = []
    same_franchise: list[dict] = []
    candidates: list[dict] = []

    for idx, c_rec in enumerate(records):
        if idx == q_idx or c_rec["tmdb_id"] in seen_exclude:
            continue

        sim = float(sims[idx])
        if rating_in_quality:
            quality = c_rec["quality_rated_shrunk"] if shrunk_lang_percentile else c_rec["quality_rated"]
        else:
            quality = c_rec["quality_part_b"] if use_part_b else c_rec["quality_v3"]
        score = SIMILARITY_WEIGHT * sim + quality_weight * quality
        if hubness_penalty > 0.0 and hub_r is not None:
            score -= hubness_penalty * max(0.0, float(hub_r[idx]) - hub_median_r)

        c_year = c_rec["year"]
        if q_year is not None and c_year is not None and abs(c_year - q_year) > ERA_PENALTY_MAX_YEAR_DIFF:
            score -= ERA_PENALTY

        c_genres = c_rec["genres_set"]
        shared_genres = q_genres & c_genres
        if animation_penalty_enabled and ("Animation" in q_genres) != ("Animation" in c_genres):
            score -= ANIMATION_MISMATCH_PENALTY
        if genre_weight > 0.0 and q_genres and c_genres:
            score += genre_weight * (len(shared_genres) / len(q_genres | c_genres))

        if kw_sims is not None:
            score += keyword_weight * float(kw_sims[idx])

        # Language & group bonus for non-English queries only
        if q_lang != "en" and same_language_bonus > 0.0 and sim >= SAME_LANG_MIN_SIM:
            if c_rec["lang"] == q_lang:
                score += same_language_bonus
            elif get_language_group(c_rec["lang"]) == get_language_group(q_lang):
                score += 0.5 * same_language_bonus

        if director_bonus > 0.0 and q_directors and (q_directors & c_rec["directors_set"]):
            score += director_bonus
        if actor_bonus > 0.0 and q_cast and c_rec["cast_set"]:
            score += min(max_actor_bonus, actor_bonus * len(q_cast & c_rec["cast_set"]))

        # 1. Other versions (same title, remake map, or same director + diff language + high sim)
        same_title = bool(q_titles & c_rec["norm_titles"])
        same_director = bool(q_directors & c_rec["directors_set"])
        diff_lang = c_rec["lang"] != q_lang
        in_remake_group = bool(
            q_remake_gids and remake_groups and (q_remake_gids & remake_groups.get(c_rec["tmdb_id"], set()))
        )
        if same_title or in_remake_group or (same_director and diff_lang and sim >= OTHER_VERSION_MIN_SIM):
            other_versions.append(format_result(c_rec, sim, score, q_rec, kw_doc_freq, fallback, total_films=len(records)))
            continue

        # 2. Same franchise
        if _is_same_franchise_by_rule(q_rec, c_rec, franchise_by_title_stem):
            same_franchise.append(format_result(c_rec, sim, score, q_rec, kw_doc_freq, fallback, total_films=len(records)))
            continue

        # 3. Audience compatibility guard (never relaxed)
        cand_audience = c_rec["audience"]
        if q_audience == "family":
            if not is_family_friendly_film(
                c_rec,
                family_pg13_animation_ok=family_pg13_animation_ok,
                blocked_certs=blocked_certs,
            ):
                continue
        if q_audience in ("mature", "explicit") and cand_audience == "family":
            continue

        # 4. Weak-metadata gate (never relaxed)
        if c_rec["missing_keywords"] and c_rec["short_overview"]:
            continue

        # 4b. Tone-mismatch guard (Action non-Family query vs Family non-Action candidate)
        if is_tone_mismatch(q_genres, c_genres):
            continue

        # 5. Genre gate
        if not passes_genre_gate(q_genres, c_genres, genre_gate_mode):
            continue

        # 6. Absolute minimum similarity & optional user filters
        if sim < min_similarity:
            continue
        if allowed_langs and c_rec["lang"].lower() not in allowed_langs:
            continue
        if max_aud_rank is not None:
            if audience_rank.get(cand_audience, 1) > max_aud_rank:
                continue
            if max_aud_rank == 0 and not is_family_friendly_film(
                c_rec,
                family_pg13_animation_ok=family_pg13_animation_ok,
                blocked_certs=blocked_certs,
            ):
                continue

        candidates.append(format_result(c_rec, sim, score, q_rec, kw_doc_freq, fallback, total_films=len(records)))

    return candidates, same_franchise, other_versions


def recommend(
    title_or_id: str | int,
    n: int = 10,
    embeddings_path: Path | str = DEFAULT_EMBEDDINGS_PATH,
    genre_weight: float = DEFAULT_GENRE_WEIGHT,
    keyword_weight: float = DEFAULT_KEYWORD_WEIGHT,
    quality_weight: float = DEFAULT_QUALITY_WEIGHT,
    genre_gate_mode: str = DEFAULT_GENRE_GATE_MODE,
    require_shared_genre: bool | None = None,
    use_part_b: bool = DEFAULT_USE_PART_B,
    family_pg13_animation_ok: bool = DEFAULT_FAMILY_PG13_ANIMATION_OK,
    rating_in_quality: bool = DEFAULT_RATING_IN_QUALITY,
    franchise_by_title_stem: bool = DEFAULT_FRANCHISE_BY_TITLE_STEM,
    remakes_map_enabled: bool = DEFAULT_REMAKES_MAP_ENABLED,
    animation_penalty_enabled: bool = DEFAULT_ANIMATION_PENALTY_ENABLED,
    rerank_enabled: bool = DEFAULT_RERANK_ENABLED,
    rerank_weights: tuple[float, float, float] | None = None,
    indian_same_language_first: bool = DEFAULT_INDIAN_SAME_LANGUAGE_FIRST,
    hubness_fix: bool = DEFAULT_HUBNESS_FIX,
    hubness_penalty: float = DEFAULT_HUBNESS_PENALTY,
    shrunk_lang_percentile: bool = DEFAULT_SHRUNK_LANG_PERCENTILE,
    relative_cutoff: float = DEFAULT_RELATIVE_CUTOFF,
    same_language_bonus: float = DEFAULT_SAME_LANGUAGE_BONUS,
    director_bonus: float = DEFAULT_DIRECTOR_BONUS,
    actor_bonus: float = DEFAULT_ACTOR_BONUS,
    max_actor_bonus: float = DEFAULT_MAX_ACTOR_BONUS,
    min_similarity: float = MIN_SIMILARITY,
    enable_fallback: bool = True,
    exclude_ids: set[int] | None = None,
    languages: set[str] | None = None,
    max_audience: str | None = None,
) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """Return (recommendations, same_franchise, other_versions, same_language) for a film."""
    if require_shared_genre is not None:
        genre_gate_mode = "hard" if require_shared_genre else "off"

    df, embeddings, tfidf_matrix, records, kw_doc_freq = load_catalog(str(embeddings_path))
    q_idx = find_query_index(df, title_or_id)
    if q_idx is None:
        raise ValueError(f"Film not found: {title_or_id}")

    q_rec = records[q_idx]
    sims = embeddings @ embeddings[q_idx]
    hub_r: np.ndarray | None = None
    hub_median_r = 0.0
    if hubness_fix or hubness_penalty > 0.0:
        r_vec = get_hubness_neighborhood_means(str(embeddings_path), HUBNESS_NEIGHBORS)
        if hubness_fix:
            sims = 2.0 * sims - r_vec
        if hubness_penalty > 0.0:
            hub_r = r_vec
            hub_median_r = float(np.median(r_vec))
    kw_sims = (
        (tfidf_matrix @ tfidf_matrix[q_idx].T).toarray().ravel()
        if (rerank_enabled or keyword_weight > 0.0)
        else None
    )
    id_to_idx = {rec["tmdb_id"]: idx for idx, rec in enumerate(records)} if rerank_enabled else {}

    seen_exclude = set(exclude_ids) if exclude_ids else set()
    blocklist = load_blocklist()
    remake_groups = load_remakes() if remakes_map_enabled else {}
    q_id = q_rec["tmdb_id"]
    for bl_q, bl_c in blocklist:
        if bl_q == q_id:
            seen_exclude.add(bl_c)
    allowed_langs = {l.strip().lower() for l in languages} if languages else None
    audience_rank = {"family": 0, "general": 1, "mature": 2, "explicit": 3}
    max_aud_rank = audience_rank.get(max_audience.strip().lower()) if max_audience else None

    candidates, same_franchise, other_versions = _collect_candidates(
        q_idx,
        q_rec,
        records,
        sims,
        kw_sims,
        kw_doc_freq,
        genre_weight,
        keyword_weight,
        quality_weight,
        genre_gate_mode,
        use_part_b,
        family_pg13_animation_ok,
        rating_in_quality,
        franchise_by_title_stem,
        same_language_bonus,
        director_bonus,
        actor_bonus,
        max_actor_bonus,
        min_similarity,
        seen_exclude,
        allowed_langs,
        max_aud_rank,
        fallback=False,
        remake_groups=remake_groups,
        animation_penalty_enabled=animation_penalty_enabled,
        shrunk_lang_percentile=shrunk_lang_percentile,
        hubness_penalty=hubness_penalty,
        hub_r=hub_r,
        hub_median_r=hub_median_r,
    )

    best_sim = max((c["similarity"] for c in candidates), default=0.0)
    if relative_cutoff > 0.0 and best_sim > 0.0:
        min_rel_sim = relative_cutoff * best_sim
        candidates = [c for c in candidates if c["similarity"] >= min_rel_sim]

    other_versions.sort(key=lambda r: r["similarity"], reverse=True)
    same_franchise.sort(key=lambda r: r["similarity"], reverse=True)
    same_franchise = same_franchise[:MAX_SAME_FRANCHISE]

    if rerank_enabled and candidates:
        candidates = _rerank_top_k(
            candidates,
            q_rec,  
            records,
            id_to_idx,
            kw_sims,
            quality_weight,
            use_part_b,
            rating_in_quality,
            same_language_bonus,
            director_bonus,
            actor_bonus,
            max_actor_bonus,
            animation_penalty_enabled=animation_penalty_enabled,
            rerank_weights=rerank_weights,
        )

    candidates.sort(key=lambda r: r["score"], reverse=True)
    recommendations: list[dict] = []
    franchise_counts: dict[str, int] = {}
    selected_ids: set[int] = set()

    if indian_same_language_first and q_rec["lang"] in INDIAN_LANGUAGES:
        sl_lang_filter = {q_rec["lang"]}
        if allowed_langs is not None:
            sl_lang_filter &= allowed_langs
        if sl_lang_filter:
            sl_pool, _, _ = _collect_candidates(
                q_idx,
                q_rec,
                records,
                sims,
                kw_sims,
                kw_doc_freq,
                genre_weight,
                keyword_weight,
                quality_weight,
                genre_gate_mode,
                use_part_b,
                family_pg13_animation_ok,
                rating_in_quality,
                franchise_by_title_stem,
                same_language_bonus,
                director_bonus,
                actor_bonus,
                max_actor_bonus,
                INDIAN_SAME_LANG_FIRST_MIN_SIM,
                seen_exclude,
                sl_lang_filter,
                max_aud_rank,
                fallback=False,
                remake_groups=remake_groups,
                animation_penalty_enabled=animation_penalty_enabled,
            )
            sl_pool.sort(key=lambda r: r["score"], reverse=True)
            for item in sl_pool:
                fkey = item["_franchise_key"]
                if franchise_counts.get(fkey, 0) >= MAX_PER_FRANCHISE_IN_RECS:
                    continue
                franchise_counts[fkey] = franchise_counts.get(fkey, 0) + 1
                recommendations.append(item)
                selected_ids.add(item["tmdb_id"])
                if len(recommendations) >= n:
                    break

    if len(recommendations) < n:
        for item in candidates:
            if item["tmdb_id"] in selected_ids:
                continue
            fkey = item["_franchise_key"]
            if franchise_counts.get(fkey, 0) >= MAX_PER_FRANCHISE_IN_RECS:
                continue
            franchise_counts[fkey] = franchise_counts.get(fkey, 0) + 1
            recommendations.append(item)
            selected_ids.add(item["tmdb_id"])
            if len(recommendations) >= n:
                break

    # Build same_language list (non-English queries only, top 5 passing same rules + franchise cap)
    same_language: list[dict] = []
    if q_rec["lang"] != "en":
        sl_counts: dict[str, int] = {}
        for item in candidates:
            if item["language"] != q_rec["lang"]:
                continue
            fkey = item["_franchise_key"]
            if sl_counts.get(fkey, 0) >= MAX_PER_FRANCHISE_IN_RECS:
                continue
            sl_counts[fkey] = sl_counts.get(fkey, 0) + 1
            same_language.append(dict(item))
            if len(same_language) >= MAX_SAME_LANGUAGE:
                break

    # Step 4: Fallback if fewer than MIN_RESULTS_BEFORE_FALLBACK (5)
    if enable_fallback and len(recommendations) < min(n, MIN_RESULTS_BEFORE_FALLBACK):
        fb_candidates, _, _ = _collect_candidates(
            q_idx,
            q_rec,
            records,
            sims,
            kw_sims,
            kw_doc_freq,
            genre_weight,
            keyword_weight,
            quality_weight,
            "off",
            use_part_b,
            family_pg13_animation_ok,
            rating_in_quality,
            franchise_by_title_stem,
            same_language_bonus,
            director_bonus,
            actor_bonus,
            max_actor_bonus,
            min(min_similarity, FALLBACK_MIN_SIMILARITY),
            seen_exclude | selected_ids,
            allowed_langs,
            max_aud_rank,
            fallback=True,
            remake_groups=remake_groups,
            animation_penalty_enabled=animation_penalty_enabled,
            shrunk_lang_percentile=shrunk_lang_percentile,
            hubness_penalty=hubness_penalty,
            hub_r=hub_r,
            hub_median_r=hub_median_r,
        )
        if rerank_enabled and fb_candidates:
            fb_candidates = _rerank_top_k(
                fb_candidates,
                q_rec,
                records,
                id_to_idx,
                kw_sims,
                quality_weight,
                use_part_b,
                rating_in_quality,
                same_language_bonus,
                director_bonus,
                actor_bonus,
                max_actor_bonus,
                animation_penalty_enabled=animation_penalty_enabled,
                rerank_weights=rerank_weights,
            )
        fb_candidates.sort(key=lambda r: (r["similarity"], r["score"]), reverse=True)
        for item in fb_candidates:
            fkey = item["_franchise_key"]
            if franchise_counts.get(fkey, 0) >= MAX_PER_FRANCHISE_IN_RECS:
                continue
            franchise_counts[fkey] = franchise_counts.get(fkey, 0) + 1
            recommendations.append(item)
            if len(recommendations) >= n:
                break

    no_good = len(recommendations) < min(n, MIN_RESULTS_BEFORE_FALLBACK)
    ref_sim = best_sim if best_sim > 0.0 else 1.0
    finalize_list(recommendations, ref_sim, no_good_matches=no_good)
    finalize_list(same_franchise, ref_sim, no_good_matches=False)
    finalize_list(other_versions, ref_sim, no_good_matches=False)
    finalize_list(same_language, ref_sim, no_good_matches=False)

    return recommendations, same_franchise, other_versions, same_language
