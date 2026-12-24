"""FastAPI backend exposing health, search, and film recommendation endpoints."""

from contextlib import asynccontextmanager
from difflib import SequenceMatcher
from functools import lru_cache
import os
from pathlib import Path
import re
import time
import unicodedata

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
import pandas as pd
from pydantic import BaseModel

try:
    from src.data_bootstrap import ensure_runtime_data
    from src.feedback_store import (
        SupabaseFeedbackStore,
        VALID_FEEDBACK_STATUSES,
        verify_supabase_token,
    )
    from src.recommend import (
        DEFAULT_EMBEDDINGS_PATH,
        RATING_PRIOR_M,
        get_ranking_settings_key,
        is_family_friendly_film,
        load_catalog,
        recommend,
    )
except ImportError:
    from data_bootstrap import ensure_runtime_data
    from feedback_store import (
        SupabaseFeedbackStore,
        VALID_FEEDBACK_STATUSES,
        verify_supabase_token,
    )
    from recommend import (
        DEFAULT_EMBEDDINGS_PATH,
        RATING_PRIOR_M,
        get_ranking_settings_key,
        is_family_friendly_film,
        load_catalog,
        recommend,
    )

feedback_store = SupabaseFeedbackStore()


class FeedbackPayload(BaseModel):
    status: str


class OnboardingPayload(BaseModel):
    tmdb_ids: list[int]


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    """Verify Authorization: Bearer <supabase_jwt> and reject missing/invalid tokens with 401."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing sign-in token.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Missing sign-in token.")
    try:
        user = verify_supabase_token(token)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired sign-in token.")
    return {"user_id": user["user_id"], "email": user["email"], "token": token}

VALID_AUDIENCES = {"family", "general", "mature", "explicit"}
FUZZY_MATCH_MIN_RATIO = 0.82
_default_cors = "http://localhost:5173,http://localhost:3000"
CORS_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", _default_cors).split(",")
    if origin.strip() and origin.strip() != "*"
]
IMAGES_DATASET_PATH = Path("data") / "films_with_images_v2.csv"
POSTER_THUMB_BASE_URL = "https://image.tmdb.org/t/p/w342"
POSTER_BASE_URL = "https://image.tmdb.org/t/p/w500"
BACKDROP_BASE_URL = "https://image.tmdb.org/t/p/w1280"

# Populated once at startup via lifespan
_state: dict = {
    "films_loaded": 0,
    "rec_by_id": {},
    "film_details_by_id": {},
    "search_index": [],
    "filter_meta": {"languages": [], "genres": []},
}


def strip_accents(text: str) -> str:
    """Lowercase text and strip combining accent marks for accent-insensitive matching."""
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def normalize_search_text(text: str) -> str:
    """Strip accents, remove punctuation, and collapse whitespace."""
    cleaned = strip_accents(text)
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _init_catalog() -> None:
    """Download missing runtime data from Supabase (in prod) and load catalog once."""
    ensure_runtime_data()
    df, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    if IMAGES_DATASET_PATH.exists():
        img_df = pd.read_csv(IMAGES_DATASET_PATH)
        images_by_id = {
            int(row["tmdb_id"]): (
                "" if pd.isna(row.get("poster_path")) else str(row.get("poster_path")).strip(),
                "" if pd.isna(row.get("backdrop_path")) else str(row.get("backdrop_path")).strip(),
            )
            for row in img_df[["tmdb_id", "poster_path", "backdrop_path"]].to_dict(orient="records")
        }
    else:
        images_by_id = {}

    meta_by_id = {
        int(row["tmdb_id"]): (
            int(row["vote_count"]),
            str(row["original_title"] or ""),
            float(row["vote_average"]) if pd.notna(row["vote_average"]) else 0.0,
        )
        for row in df[["tmdb_id", "vote_count", "original_title", "vote_average"]].to_dict(orient="records")
    }
    valid_votes_ratings = [r for v, _, r in meta_by_id.values() if v >= 50]
    global_mean_rating = (
        sum(valid_votes_ratings) / len(valid_votes_ratings)
        if valid_votes_ratings
        else 6.5
    )

    film_details_by_id: dict[int, dict] = {}
    for row in df.to_dict(orient="records"):
        tid = int(row["tmdb_id"])
        poster_path, backdrop_path = images_by_id.get(tid, ("", ""))
        genres_raw = row.get("genres")
        genres_list = (
            [g.strip() for g in str(genres_raw).split(",") if g.strip()]
            if pd.notna(genres_raw) and str(genres_raw).strip()
            else []
        )
        cast_raw = row.get("top_5_cast")
        top_cast = (
            [c.strip() for c in str(cast_raw).split(",") if c.strip()]
            if pd.notna(cast_raw) and str(cast_raw).strip()
            else []
        )
        year_val = pd.to_numeric(row.get("release_year"), errors="coerce")
        runtime_val = pd.to_numeric(row.get("runtime"), errors="coerce")
        rating_val = pd.to_numeric(row.get("vote_average"), errors="coerce")
        overview_raw = row.get("overview")
        director_raw = row.get("director")

        film_details_by_id[tid] = {
            "tmdb_id": tid,
            "title": "" if pd.isna(row.get("title")) else str(row.get("title")),
            "year": int(year_val) if pd.notna(year_val) else None,
            "language": "" if pd.isna(row.get("original_language")) else str(row.get("original_language")),
            "genres": genres_list,
            "overview": "" if pd.isna(overview_raw) else str(overview_raw),
            "runtime": int(runtime_val) if pd.notna(runtime_val) else None,
            "rating": round(float(rating_val), 1) if pd.notna(rating_val) else None,
            "poster_url": f"{POSTER_BASE_URL}{poster_path}" if poster_path else None,
            "backdrop_url": f"{BACKDROP_BASE_URL}{backdrop_path}" if backdrop_path else None,
            "director": "" if pd.isna(director_raw) else str(director_raw),
            "top_cast": top_cast,
            "_poster_path": poster_path,
        }

    rec_by_id: dict[int, dict] = {}
    search_index: list[dict] = []
    lang_counts: dict[str, int] = {}
    genre_counts: dict[str, int] = {}
    for rec in records:
        tid = rec["tmdb_id"]
        votes, orig_title, rating_val = meta_by_id.get(tid, (0, "", 0.0))
        shrunk_rating = (
            (votes / (votes + RATING_PRIOR_M)) * rating_val
            + (RATING_PRIOR_M / (votes + RATING_PRIOR_M)) * global_mean_rating
        )
        rec_by_id[tid] = rec
        norm_title = normalize_search_text(rec["title"])
        norm_orig = normalize_search_text(orig_title)
        details = film_details_by_id.get(tid, {})
        poster_path = details.get("_poster_path", "")
        genres_list = details.get("genres", [])
        lang = rec["lang"]
        lang_counts[lang] = lang_counts.get(lang, 0) + 1
        for g in genres_list:
            genre_counts[g] = genre_counts.get(g, 0) + 1
        search_index.append(
            {
                "tmdb_id": tid,
                "title": rec["title"],
                "year": rec["year"],
                "language": lang,
                "audience": rec["audience"],
                "genres": genres_list,
                "poster_url": f"{POSTER_THUMB_BASE_URL}{poster_path}" if poster_path else None,
                "limited_data": bool(rec["missing_keywords"] or rec["low_votes"]),
                "_family_friendly": is_family_friendly_film(rec),
                "_genres_lower": {g.lower() for g in genres_list},
                "_franchise_key": rec["franchise_key"],
                "_search_key": norm_title,
                "_orig_key": norm_orig,
                "_votes": votes,
                "_shrunk_rating": shrunk_rating,
                "_year_num": rec["year"] if rec["year"] is not None else -1,
            }
        )

    search_index.sort(key=lambda item: item["_votes"], reverse=True)
    _state["films_loaded"] = len(records)
    _state["rec_by_id"] = rec_by_id
    _state["film_details_by_id"] = film_details_by_id
    _state["search_index"] = search_index
    _state["filter_meta"] = {
        "languages": [
            {"code": code, "count": count}
            for code, count in sorted(lang_counts.items(), key=lambda x: (-x[1], x[0]))
        ],
        "genres": [
            {"name": name, "count": count}
            for name, count in sorted(genre_counts.items(), key=lambda x: (-x[1], x[0]))
        ],
    }
    _get_cached_recommendations.cache_clear()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Load catalog and embeddings once when the server starts."""
    t0 = time.perf_counter()
    _init_catalog()
    elapsed = time.perf_counter() - t0
    print(f"API startup complete in {elapsed:.2f}s ({_state['films_loaded']} films loaded).")
    yield


app = FastAPI(
    title="Film Recommendation API",
    description="This product uses the TMDB API but is not endorsed or certified by TMDB.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _format_api_item(item: dict, rec_by_id: dict[int, dict]) -> dict:
    """Strip internal scoring fields (similarity, score) and attach genres, poster_url, and limited_data."""
    meta = rec_by_id.get(item["tmdb_id"], {})
    details = _state["film_details_by_id"].get(item["tmdb_id"], {})
    genres = sorted(meta.get("genres_set", set()))
    poster_path = details.get("_poster_path", "")
    return {
        "tmdb_id": item["tmdb_id"],
        "title": item["title"],
        "year": item["year"],
        "language": item["language"],
        "genres": genres,
        "audience": item["audience"],
        "confidence": item["confidence"],
        "reason": item["reason"],
        "fallback": bool(item["fallback"]),
        "low_votes": bool(item["low_votes"]),
        "limited_data": bool(item.get("limited_data", False)),
        "poster_url": f"{POSTER_THUMB_BASE_URL}{poster_path}" if poster_path else None,
    }


def _parse_languages(languages: str | None) -> set[str] | None:
    if not languages:
        return None
    parsed = {part.strip().lower() for part in languages.split(",") if part.strip()}
    return parsed or None


def _parse_exclude_ids(exclude_ids: str | None) -> set[int] | None:
    if not exclude_ids:
        return None
    result: set[int] = set()
    for part in exclude_ids.split(","):
        token = part.strip()
        if not token:
            continue
        if not token.isdigit():
            raise HTTPException(
                status_code=422,
                detail=f"Invalid tmdb_id in exclude_ids: '{token}'. Expected comma-separated integers.",
            )
        result.add(int(token))
    return result or None


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """Redirect root URL to interactive API docs."""
    return RedirectResponse(url="/docs")


@app.get("/health")
def health() -> dict:
    """Return service health and the number of loaded films."""
    return {
        "status": "ok",
        "films_loaded": _state["films_loaded"],
    }


@app.get("/film/{tmdb_id}")
def get_film_detail(tmdb_id: int) -> dict:
    """Return metadata and TMDB image URLs for a single film."""
    details = _state["film_details_by_id"].get(tmdb_id)
    if details is None:
        raise HTTPException(
            status_code=404,
            detail=f"Film with tmdb_id {tmdb_id} was not found in the catalog.",
        )
    return {k: v for k, v in details.items() if not k.startswith("_")}


def _match_rank(needle: str, key: str, orig_key: str) -> tuple[int, float]:
    """Return (match_tier, fuzzy_ratio); tier 0 means no match.

    Tiers:
      5 = exact title/original_title match
      4 = title/original_title starts with query
      3 = any word in title/original_title starts with query
      2 = mid-word substring match (hidden in dropdown mode)
      1 = fuzzy typo match
    """
    if not key and not orig_key:
        return 0, 0.0
    if needle == key or (orig_key and needle == orig_key):
        return 5, 1.0
    if key.startswith(needle) or (orig_key and orig_key.startswith(needle)):
        return 4, 1.0
    if any(w.startswith(needle) for w in key.split()) or (
        orig_key and any(w.startswith(needle) for w in orig_key.split())
    ):
        return 3, 1.0
    if needle in key or (orig_key and needle in orig_key):
        return 2, 1.0

    # Fuzzy fallback for typos when query is at least 3 characters
    if len(needle) < 3:
        return 0, 0.0

    best_ratio = SequenceMatcher(None, needle, key).ratio() if key else 0.0
    if orig_key:
        best_ratio = max(best_ratio, SequenceMatcher(None, needle, orig_key).ratio())
    # Also check prefix / single-word matches for multi-word titles
    if key:
        first_part = key.split(" ", len(needle.split()))
        if len(first_part) > 1:
            prefix = " ".join(first_part[:-1])
            best_ratio = max(best_ratio, SequenceMatcher(None, needle, prefix).ratio())
        if " " not in needle and len(needle) >= 4:
            for word in key.split():
                if abs(len(word) - len(needle)) <= 2:
                    best_ratio = max(best_ratio, SequenceMatcher(None, needle, word).ratio())

    if best_ratio >= FUZZY_MATCH_MIN_RATIO:
        return 1, best_ratio
    return 0, 0.0


VALID_BROWSE_SORTS = {"popular", "rating", "newest"}


@app.get("/meta/filters")
def get_meta_filters(
    language: str | None = Query(default=None, description="Optional language filter(s), comma-separated"),
    genre: str | None = Query(default=None, description="Optional genre filter(s), comma-separated"),
    family_friendly: bool = Query(default=False, description="Hide mature and explicit films"),
) -> dict:
    """Return available languages and genres with real catalog counts (optionally filtered)."""
    if not language and not genre and not family_friendly:
        return _state["filter_meta"]

    lang_filter = _parse_languages(language)
    genre_filter = (
        {g.strip().lower() for g in genre.split(",") if g.strip()}
        if genre
        else None
    )
    lang_counts: dict[str, int] = {}
    genre_counts: dict[str, int] = {}
    for entry in _state["search_index"]:
        if family_friendly and not entry["_family_friendly"]:
            continue
        ok_lang = not lang_filter or entry["language"].lower() in lang_filter
        ok_genre = not genre_filter or bool(genre_filter & entry["_genres_lower"])
        if ok_genre:
            lang_counts[entry["language"]] = lang_counts.get(entry["language"], 0) + 1
        if ok_lang:
            for g in entry["genres"]:
                genre_counts[g] = genre_counts.get(g, 0) + 1

    return {
        "languages": [
            {"code": code, "count": count}
            for code, count in sorted(lang_counts.items(), key=lambda x: (-x[1], x[0]))
        ],
        "genres": [
            {"name": name, "count": count}
            for name, count in sorted(genre_counts.items(), key=lambda x: (-x[1], x[0]))
        ],
    }


@app.get("/films")
def browse_films(
    language: str | None = Query(default=None, description="Comma-separated language codes (e.g. te,hi)"),
    genre: str | None = Query(default=None, description="Comma-separated genre names (e.g. Action)"),
    family_friendly: bool = Query(default=False, description="Hide mature and explicit films"),
    sort: str = Query(default="popular", description="Sort order: popular, rating, or newest"),
    offset: int = Query(default=0, ge=0, description="Number of items to skip"),
    limit: int = Query(default=24, ge=1, le=48, description="Page size (1-48)"),
) -> dict:
    """Filtered, deterministically sorted, and paged film catalog for Browse."""
    sort_key = sort.strip().lower()
    if sort_key not in VALID_BROWSE_SORTS:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid sort '{sort}'. Must be one of: popular, rating, newest.",
        )

    lang_filter = _parse_languages(language)
    genre_filter = (
        {g.strip().lower() for g in genre.split(",") if g.strip()}
        if genre
        else None
    )

    filtered = [
        entry
        for entry in _state["search_index"]
        if (not family_friendly or entry["_family_friendly"])
        and (not lang_filter or entry["language"].lower() in lang_filter)
        and (not genre_filter or bool(genre_filter & entry["_genres_lower"]))
    ]

    if sort_key == "popular":
        filtered.sort(key=lambda e: (e["_votes"], e["_shrunk_rating"], e["tmdb_id"]), reverse=True)
    elif sort_key == "rating":
        filtered.sort(key=lambda e: (e["_shrunk_rating"], e["_votes"], e["tmdb_id"]), reverse=True)
    else:  # newest
        filtered.sort(key=lambda e: (e["_year_num"], e["_votes"], e["tmdb_id"]), reverse=True)

    total = len(filtered)
    page = filtered[offset : offset + limit]
    items = [
        {
            "id": entry["tmdb_id"],
            "tmdb_id": entry["tmdb_id"],
            "title": entry["title"],
            "year": entry["year"],
            "language": entry["language"],
            "audience": entry["audience"],
            "genres": entry["genres"],
            "poster_url": entry["poster_url"],
            "limited_data": entry["limited_data"],
        }
        for entry in page
    ]
    return {
        "items": items,
        "total": total,
        "offset": offset,
        "limit": limit,
        "has_more": (offset + len(items)) < total,
    }


@app.get("/popular")
def get_popular(
    limit: int = Query(default=12, ge=1, le=50, description="Number of popular films to return"),
) -> dict:
    """Return the most-voted films for empty Search and fallback states."""
    items = [
        {
            "tmdb_id": entry["tmdb_id"],
            "title": entry["title"],
            "year": entry["year"],
            "language": entry["language"],
            "audience": entry["audience"],
            "genres": entry["genres"],
            "poster_url": entry["poster_url"],
            "limited_data": entry["limited_data"],
        }
        for entry in _state["search_index"][:limit]
    ]
    return {"results": items}


@app.get("/search")
def search(
    q: str = Query(..., min_length=1, description="Title search query"),
    limit: int = Query(default=10, ge=1, le=50, description="Maximum results to return"),
    language: str | None = Query(default=None, description="Filter by language code(s), comma-separated"),
    genre: str | None = Query(default=None, description="Filter by genre name(s), comma-separated"),
    exact: bool = Query(default=False, description="Disable fuzzy typo matching"),
    dropdown: bool = Query(default=False, description="Strict mode for live suggestions (drops mid-word & weak fuzzy matches)"),
    family_friendly: bool = Query(default=False, description="Apply strict family-friendly filter"),
) -> dict:
    """Search films by title/original_title with accent, typo tolerance, and optional filters."""
    needle = normalize_search_text(q)
    if not needle:
        return {
            "query": q,
            "matched_query": None,
            "did_you_mean": None,
            "total": 0,
            "facets": {"languages": [], "genres": []},
            "results": [],
        }

    lang_filter = _parse_languages(language)
    genre_filter = (
        {g.strip().lower() for g in genre.split(",") if g.strip()}
        if genre
        else None
    )

    matches: list[tuple[int, float, int, dict]] = []
    facet_lang_counts: dict[str, int] = {}
    facet_genre_counts: dict[str, int] = {}

    for entry in _state["search_index"]:
        if family_friendly and not entry["_family_friendly"]:
            continue
        tier, ratio = _match_rank(needle, entry["_search_key"], entry["_orig_key"])
        if exact and tier == 1:
            continue
        if dropdown:
            if tier == 2:
                continue
            if tier == 1 and (len(needle) < 5 or ratio < 0.85):
                continue
        if tier == 0:
            continue

        matches_lang = not lang_filter or entry["language"].lower() in lang_filter
        matches_genre = not genre_filter or bool(genre_filter & entry["_genres_lower"])

        # Facet counts reflect only current search results (cross-filtered by the other facet)
        if matches_genre:
            code = entry["language"]
            facet_lang_counts[code] = facet_lang_counts.get(code, 0) + 1
        if matches_lang:
            for g in entry["genres"]:
                facet_genre_counts[g] = facet_genre_counts.get(g, 0) + 1

        if matches_lang and matches_genre:
            matches.append((tier, round(ratio, 2), entry["_votes"], entry))

    matches.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    used_fuzzy = bool(matches) and matches[0][0] == 1
    matched_title = matches[0][3]["title"] if used_fuzzy else None

    results = [
        {
            "tmdb_id": entry["tmdb_id"],
            "title": entry["title"],
            "year": entry["year"],
            "language": entry["language"],
            "audience": entry["audience"],
            "genres": entry["genres"],
            "poster_url": entry["poster_url"],
            "limited_data": entry["limited_data"],
        }
        for _, _, _, entry in matches[:limit]
    ]

    facets = {
        "languages": [
            {"code": code, "count": count}
            for code, count in sorted(facet_lang_counts.items(), key=lambda x: (-x[1], x[0]))
        ],
        "genres": [
            {"name": name, "count": count}
            for name, count in sorted(facet_genre_counts.items(), key=lambda x: (-x[1], x[0]))
        ],
    }

    return {
        "query": q,
        "matched_query": matched_title,
        "did_you_mean": matched_title,
        "total": len(matches),
        "facets": facets,
        "results": results,
    }


@lru_cache(maxsize=1024)
def _get_cached_recommendations(
    tmdb_id: int,
    n: int,
    languages_key: tuple[str, ...] | None,
    max_audience: str | None,
    exclude_ids_key: tuple[int, ...] | None,
    ranking_settings_key: tuple,
) -> dict:
    """Compute and cache formatted recommendations for a normalized API query."""
    rec_by_id = _state["rec_by_id"]
    lang_set = set(languages_key) if languages_key else None
    excl_set = set(exclude_ids_key) if exclude_ids_key else None

    recs, same_franchise, other_versions, same_language = recommend(
        tmdb_id,
        n=n,
        languages=lang_set,
        max_audience=max_audience,
        exclude_ids=excl_set,
    )

    q_rec = rec_by_id[tmdb_id]
    query_info = {
        "tmdb_id": q_rec["tmdb_id"],
        "title": q_rec["title"],
        "year": q_rec["year"],
        "language": q_rec["lang"],
        "audience": q_rec["audience"],
        "limited_data": q_rec["missing_keywords"] or q_rec["low_votes"],
    }

    return {
        "query": query_info,
        "recommendations": [_format_api_item(x, rec_by_id) for x in recs],
        "same_language": [_format_api_item(x, rec_by_id) for x in same_language],
        "same_franchise": [_format_api_item(x, rec_by_id) for x in same_franchise],
        "other_versions": [_format_api_item(x, rec_by_id) for x in other_versions],
    }


@app.get("/recommend/{tmdb_id}")
def get_recommendations(
    tmdb_id: int,
    n: int = Query(default=10, ge=1, le=20, description="Number of recommendations (1-20)"),
    languages: str | None = Query(default=None, description="Comma-separated language codes (e.g. hi,te)"),
    max_audience: str | None = Query(default=None, description="Maximum audience tier: family, general, mature, explicit"),
    exclude_ids: str | None = Query(default=None, description="Comma-separated tmdb_ids to exclude"),
) -> dict:
    """Return recommendations, same_language, same_franchise, and other_versions for a film."""
    rec_by_id = _state["rec_by_id"]
    if tmdb_id not in rec_by_id:
        raise HTTPException(
            status_code=404,
            detail=f"Film with tmdb_id {tmdb_id} was not found in the catalog.",
        )

    if max_audience is not None:
        normalized_aud = max_audience.strip().lower()
        if normalized_aud not in VALID_AUDIENCES:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid max_audience '{max_audience}'. Must be one of: family, general, mature, explicit.",
            )
    else:
        normalized_aud = None

    lang_set = _parse_languages(languages)
    excl_set = _parse_exclude_ids(exclude_ids)
    lang_key = tuple(sorted(lang_set)) if lang_set else None
    excl_key = tuple(sorted(excl_set)) if excl_set else None

    return _get_cached_recommendations(
        tmdb_id,
        n,
        lang_key,
        normalized_aud,
        excl_key,
        get_ranking_settings_key(),
    )


def _enrich_feedback_row(row: dict) -> dict:
    """Attach film id, title, year, language, and w342 poster_url to a feedback row."""
    tid = int(row["tmdb_id"])
    details = _state["film_details_by_id"].get(tid, {})
    poster_path = details.get("_poster_path", "")
    return {
        "id": tid,
        "tmdb_id": tid,
        "title": details.get("title", ""),
        "year": details.get("year"),
        "language": details.get("language", ""),
        "poster_url": f"{POSTER_THUMB_BASE_URL}{poster_path}" if poster_path else None,
        "status": row["status"],
        "created_at": row.get("created_at"),
    }


@app.get("/me/feedback")
def get_my_feedback(
    sort: str = Query(default="recent", description="Sort order: recent or title"),
    offset: int = Query(default=0, ge=0, description="Number of items to skip per status"),
    limit: int = Query(default=48, ge=1, le=100, description="Page size per status"),
    user: dict = Depends(get_current_user),
) -> dict:
    """Return the signed-in user's liked, disliked, and not_interested films with counts, sorting, and paging."""
    sort_key = sort.strip().lower()
    if sort_key not in ("recent", "title"):
        raise HTTPException(
            status_code=422,
            detail=f"Invalid sort '{sort}'. Must be one of: recent, title.",
        )
    try:
        rows = feedback_store.list_feedback(user["user_id"], user["token"])
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    grouped: dict[str, list[dict]] = {
        "liked": [],
        "disliked": [],
        "not_interested": [],
    }
    for row in rows:
        item = _enrich_feedback_row(row)
        if row["status"] == "like":
            grouped["liked"].append(item)
        elif row["status"] == "dislike":
            grouped["disliked"].append(item)
        elif row["status"] == "not_interested":
            grouped["not_interested"].append(item)

    for bucket in grouped.values():
        if sort_key == "title":
            bucket.sort(key=lambda x: (x["title"].lower(), x["tmdb_id"]))
        else:
            bucket.sort(key=lambda x: (str(x.get("created_at") or ""), x["tmdb_id"]), reverse=True)

    counts = {k: len(v) for k, v in grouped.items()}
    paged = {k: v[offset : offset + limit] for k, v in grouped.items()}
    has_more = {k: (offset + len(paged[k])) < counts[k] for k in grouped}

    return {
        "liked": paged["liked"],
        "disliked": paged["disliked"],
        "not_interested": paged["not_interested"],
        "counts": counts,
        "has_more": has_more,
        "offset": offset,
        "limit": limit,
        "sort": sort_key,
    }


@app.put("/me/feedback/{tmdb_id}")
def put_my_feedback(
    tmdb_id: int,
    payload: FeedbackPayload,
    user: dict = Depends(get_current_user),
) -> dict:
    """Save or replace feedback status ('like', 'dislike', or 'not_interested') for a film."""
    status = payload.status.strip().lower()
    if status not in VALID_FEEDBACK_STATUSES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid status '{payload.status}'. Must be one of: like, dislike, not_interested.",
        )
    if tmdb_id not in _state["film_details_by_id"]:
        raise HTTPException(
            status_code=404,
            detail=f"Film with tmdb_id {tmdb_id} was not found in the catalog.",
        )
    try:
        saved = feedback_store.set_feedback(user["user_id"], user["token"], tmdb_id, status)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return _enrich_feedback_row(saved)


@app.delete("/me/feedback/{tmdb_id}")
def delete_my_feedback(
    tmdb_id: int,
    user: dict = Depends(get_current_user),
) -> dict:
    """Remove saved feedback (or undo 'not_interested') for a film."""
    if tmdb_id not in _state["film_details_by_id"]:
        raise HTTPException(
            status_code=404,
            detail=f"Film with tmdb_id {tmdb_id} was not found in the catalog.",
        )
    try:
        feedback_store.delete_feedback(user["user_id"], user["token"], tmdb_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"deleted": True, "tmdb_id": tmdb_id}


@app.delete("/me", status_code=204)
def delete_my_account(user: dict = Depends(get_current_user)) -> Response:
    """Delete the signed-in user's feedback rows and Supabase Auth account, returning 204."""
    try:
        feedback_store.delete_all_feedback(user["user_id"], user["token"])
        feedback_store.delete_auth_user(user["user_id"])
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return Response(status_code=204)


def _onboarding_item(entry: dict) -> dict:
    return {
        "tmdb_id": entry["tmdb_id"],
        "title": entry["title"],
        "year": entry["year"],
        "language": entry["language"],
        "genres": entry["genres"],
        "poster_url": entry["poster_url"],
        "limited_data": entry["limited_data"],
    }


@app.get("/onboarding/films")
def get_onboarding_films(
    language: str | None = Query(default=None, description="Optional language code filter"),
    q: str | None = Query(default=None, description="Optional title search filter"),
    family_friendly: bool = Query(default=False, description="Apply strict family-friendly rule"),
) -> dict:
    """Return ~36 well-known, franchise-deduped films across languages for Onboarding."""
    lang_filter = _parse_languages(language)
    needle = normalize_search_text(q) if q and q.strip() else ""

    pool = []
    for entry in _state["search_index"]:
        if family_friendly and not entry["_family_friendly"]:
            continue
        if lang_filter and entry["language"].lower() not in lang_filter:
            continue
        if needle:
            tier, _ = _match_rank(needle, entry["_search_key"], entry["_orig_key"])
            if tier == 0:
                continue
        pool.append(entry)

    # Filtered mode: return up to 36 highest-voted franchise-unique matches
    if lang_filter or needle:
        selected = []
        seen_franchises: set[str] = set()
        for entry in pool:
            fk = entry.get("_franchise_key") or f"id:{entry['tmdb_id']}"
            if fk in seen_franchises:
                continue
            seen_franchises.add(fk)
            selected.append(_onboarding_item(entry))
            if len(selected) >= 36:
                break
        return {"items": selected, "total": len(selected)}

    # Default curated mix: 36 well-known films round-robin interleaved across languages
    quotas = [
        ("en", 10),
        ("te", 5),
        ("hi", 5),
        ("ta", 4),
        ("ko", 4),
        ("ja", 4),
        ("fr", 1),
        ("es", 1),
        ("it", 1),
        ("de", 1),
    ]
    by_lang: dict[str, list[dict]] = {}
    for entry in pool:
        by_lang.setdefault(entry["language"], []).append(entry)

    buckets: list[list[dict]] = []
    seen_ids: set[int] = set()
    seen_franchises: set[str] = set()
    for code, quota in quotas:
        bucket: list[dict] = []
        for entry in by_lang.get(code, []):
            tid = entry["tmdb_id"]
            fk = entry.get("_franchise_key") or f"id:{tid}"
            if tid in seen_ids or fk in seen_franchises:
                continue
            seen_ids.add(tid)
            seen_franchises.add(fk)
            bucket.append(_onboarding_item(entry))
            if len(bucket) >= quota:
                break
        if bucket:
            buckets.append(bucket)

    # Interleave so the very first screen shows a global mix of languages
    selected = []
    max_len = max((len(b) for b in buckets), default=0)
    for i in range(max_len):
        for b in buckets:
            if i < len(b):
                selected.append(b[i])

    return {"items": selected, "total": len(selected)}


@app.post("/me/onboarding")
def save_onboarding_picks(
    payload: OnboardingPayload,
    user: dict = Depends(get_current_user),
) -> dict:
    """Save 5 to 10 picked films as likes in one request without overwriting dislike/not_interested."""
    unique_ids: list[int] = []
    seen: set[int] = set()
    for raw_id in payload.tmdb_ids:
        tid = int(raw_id)
        if tid not in seen:
            seen.add(tid)
            unique_ids.append(tid)

    if len(unique_ids) < 5:
        raise HTTPException(
            status_code=422,
            detail=f"Please pick at least 5 unique films (received {len(unique_ids)}).",
        )
    if len(unique_ids) > 10:
        raise HTTPException(
            status_code=422,
            detail=f"You can pick at most 10 films (received {len(unique_ids)}).",
        )

    missing = [tid for tid in unique_ids if tid not in _state["film_details_by_id"]]
    if missing:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown film ID(s): {missing}",
        )

    try:
        existing_rows = feedback_store.list_feedback(user["user_id"], user["token"])
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    existing_status_by_id = {int(r["tmdb_id"]): r["status"] for r in existing_rows}

    saved: list[int] = []
    skipped_existing: list[dict] = []
    for tid in unique_ids:
        if tid in existing_status_by_id:
            # Never overwrite an existing dislike, not_interested, or like
            skipped_existing.append({"tmdb_id": tid, "existing_status": existing_status_by_id[tid]})
            continue
        try:
            feedback_store.set_feedback(user["user_id"], user["token"], tid, "like")
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        saved.append(tid)

    return {
        "saved": saved,
        "skipped_existing": skipped_existing,
        "total_requested": len(unique_ids),
    }


LANG_DISPLAY_NAMES = {
    "en": "English",
    "hi": "Hindi",
    "te": "Telugu",
    "ta": "Tamil",
    "ml": "Malayalam",
    "kn": "Kannada",
    "bn": "Bengali",
    "mr": "Marathi",
    "ko": "Korean",
    "ja": "Japanese",
    "zh": "Chinese",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "de": "German",
    "pt": "Portuguese",
    "ru": "Russian",
    "tr": "Turkish",
    "th": "Thai",
    "id": "Indonesian",
    "sv": "Swedish",
    "pl": "Polish",
}

CONFIDENCE_RANK = {"high": 3, "medium": 2, "low": 1}


def _for_you_item_from_entry(entry: dict) -> dict:
    return {
        "id": entry["tmdb_id"],
        "tmdb_id": entry["tmdb_id"],
        "title": entry["title"],
        "year": entry["year"],
        "language": entry["language"],
        "poster_url": entry["poster_url"],
        "limited_data": entry["limited_data"],
    }


def _for_you_item_from_rec(rec: dict) -> dict:
    tid = int(rec["tmdb_id"])
    details = _state["film_details_by_id"].get(tid, {})
    poster_path = details.get("_poster_path", "")
    return {
        "id": tid,
        "tmdb_id": tid,
        "title": rec["title"],
        "year": rec["year"],
        "language": rec["language"],
        "poster_url": f"{POSTER_THUMB_BASE_URL}{poster_path}" if poster_path else None,
        "limited_data": bool(rec.get("limited_data", False)),
    }


def _build_popular_for_you_rows(exclude_ids: set[int]) -> list[dict]:
    """Build signed-out / no-likes popular rows with zero duplicates across the page."""
    placed = set(exclude_ids)

    def take(title: str, predicate, limit: int = 12) -> dict | None:
        items = []
        for entry in _state["search_index"]:
            tid = entry["tmdb_id"]
            if tid in placed or not predicate(entry):
                continue
            placed.add(tid)
            items.append(_for_you_item_from_entry(entry))
            if len(items) >= limit:
                break
        if not items:
            return None
        return {"title": title, "items": items}

    rows = [
        take("Popular worldwide", lambda _e: True, 12),
        take("Popular in Telugu", lambda e: e["language"] == "te", 12),
        take("Popular in Hindi", lambda e: e["language"] == "hi", 12),
        take("Top Animated", lambda e: "animation" in e["_genres_lower"], 12),
    ]
    return [r for r in rows if r is not None]


@app.get("/for-you/popular")
def get_for_you_popular() -> dict:
    """Signed-out version of For you with popular diverse rows and zero duplicates."""
    return {
        "top_pick": None,
        "rows": _build_popular_for_you_rows(set()),
        "message": "Pick a few films you love to personalise this page",
        "needs_onboarding": True,
    }


@app.get("/me/for-you")
def get_my_for_you(user: dict = Depends(get_current_user)) -> dict:
    """Personalized For you page: top pick, 'Because you liked X' rows, and 'Popular in <lang>'."""
    try:
        rows_raw = feedback_store.list_feedback(user["user_id"], user["token"])
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    rows_raw.sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
    exclude_all = {int(r["tmdb_id"]) for r in rows_raw}
    like_ids = [
        int(r["tmdb_id"])
        for r in rows_raw
        if r.get("status") == "like" and int(r["tmdb_id"]) in _state["film_details_by_id"]
    ]

    if not like_ids:
        return {
            "top_pick": None,
            "rows": _build_popular_for_you_rows(exclude_all),
            "message": "Pick a few films you love to personalise this page",
            "needs_onboarding": True,
        }

    # Use up to 4 most recent likes for "Because you liked X" rows
    recent_likes = like_ids[:4]
    raw_rec_lists: list[tuple[int, str, list[dict]]] = []
    appearance_count: dict[int, int] = {}
    best_meta_by_id: dict[int, tuple[int, str, dict]] = {}

    for lid in recent_likes:
        like_title = _state["film_details_by_id"][lid]["title"]
        recs, _, _, _ = recommend(lid, n=12, exclude_ids=exclude_all)
        raw_rec_lists.append((lid, like_title, recs))
        for item in recs:
            tid = int(item["tmdb_id"])
            if tid in exclude_all:
                continue
            appearance_count[tid] = appearance_count.get(tid, 0) + 1
            conf_score = CONFIDENCE_RANK.get(item.get("confidence", "low"), 1)
            prev = best_meta_by_id.get(tid)
            if prev is None or conf_score > prev[0]:
                best_meta_by_id[tid] = (conf_score, like_title, item)

    # Choose single best top_pick: prefer appearing in >1 row, then higher confidence
    top_pick: dict | None = None
    placed_ids = set(exclude_all)
    if best_meta_by_id:
        ranked_ids = sorted(
            best_meta_by_id.keys(),
            key=lambda tid: (appearance_count.get(tid, 0), best_meta_by_id[tid][0]),
            reverse=True,
        )
        tp_id = ranked_ids[0]
        _, tp_like_title, tp_rec = best_meta_by_id[tp_id]
        details = _state["film_details_by_id"].get(tp_id, {})
        top_pick = {
            **_for_you_item_from_rec(tp_rec),
            "because_title": tp_like_title,
            "reason": tp_rec.get("reason", ""),
            "backdrop_url": details.get("backdrop_url"),
        }
        placed_ids.add(tp_id)

    # Build deduplicated "Because you liked X" rows:
    # - at most 1 limited_data film per row, always placed after well-supported films
    # - shorten the row rather than filling it with extra limited_data films
    out_rows: list[dict] = []
    for _lid, like_title, recs in raw_rec_lists:
        normal_items: list[dict] = []
        limited_items: list[dict] = []
        for item in recs:
            tid = int(item["tmdb_id"])
            if tid in placed_ids:
                continue
            formatted = _for_you_item_from_rec(item)
            if formatted["limited_data"]:
                if len(limited_items) < 1:
                    limited_items.append(formatted)
            else:
                normal_items.append(formatted)

        # Keep up to 12 total, prioritizing well-supported films first
        if len(normal_items) >= 12:
            row_items = normal_items[:12]
        else:
            row_items = normal_items + limited_items[: max(0, 12 - len(normal_items))]

        if row_items:
            for it in row_items:
                placed_ids.add(it["tmdb_id"])
            out_rows.append(
                {
                    "title": f"Because you liked {like_title}",
                    "items": row_items,
                }
            )

    # Add one "Popular in <language>" row for the most common language among the user's likes
    like_lang_counts: dict[str, int] = {}
    for lid in like_ids:
        lang = _state["film_details_by_id"][lid].get("language", "")
        if lang:
            like_lang_counts[lang] = like_lang_counts.get(lang, 0) + 1
    if like_lang_counts:
        top_lang = max(like_lang_counts.items(), key=lambda x: x[1])[0]
        lang_name = LANG_DISPLAY_NAMES.get(top_lang, top_lang.upper())
        pop_items: list[dict] = []
        for entry in _state["search_index"]:
            tid = entry["tmdb_id"]
            if tid in placed_ids or entry["language"] != top_lang:
                continue
            placed_ids.add(tid)
            pop_items.append(_for_you_item_from_entry(entry))
            if len(pop_items) >= 12:
                break
        if pop_items:
            out_rows.append(
                {
                    "title": f"Popular in {lang_name}",
                    "items": pop_items,
                }
            )

    if top_pick is None and not out_rows:
        return {
            "top_pick": None,
            "rows": [],
            "message": "You've rated everything we could suggest for now. Explore Browse to discover more.",
            "needs_onboarding": False,
        }

    return {
        "top_pick": top_pick,
        "rows": out_rows,
        "message": None,
        "needs_onboarding": False,
    }
