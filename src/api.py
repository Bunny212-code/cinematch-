"""FastAPI backend exposing health, search, and film recommendation endpoints."""

from contextlib import asynccontextmanager
import unicodedata

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

try:
    from src.recommend import DEFAULT_EMBEDDINGS_PATH, load_catalog, recommend
except ImportError:
    from recommend import DEFAULT_EMBEDDINGS_PATH, load_catalog, recommend

VALID_AUDIENCES = {"family", "general", "mature", "explicit"}
CORS_ORIGINS = [
    "http://localhost:5173",
    "http://localhost:3000",
]

# Populated once at startup via lifespan
_state: dict = {
    "films_loaded": 0,
    "rec_by_id": {},
    "search_index": [],
}


def strip_accents(text: str) -> str:
    """Lowercase text and strip combining accent marks for accent-insensitive matching."""
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def _init_catalog() -> None:
    """Load clean metadata, embeddings, and search index into memory once."""
    df, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    votes_by_id = {
        int(row["tmdb_id"]): int(row["vote_count"])
        for row in df[["tmdb_id", "vote_count"]].to_dict(orient="records")
    }

    rec_by_id: dict[int, dict] = {}
    search_index: list[dict] = []
    for rec in records:
        tid = rec["tmdb_id"]
        rec_by_id[tid] = rec
        search_index.append(
            {
                "tmdb_id": tid,
                "title": rec["title"],
                "year": rec["year"],
                "language": rec["lang"],
                "audience": rec["audience"],
                "_search_key": strip_accents(rec["title"]),
                "_votes": votes_by_id.get(tid, 0),
            }
        )

    search_index.sort(key=lambda item: item["_votes"], reverse=True)
    _state["films_loaded"] = len(records)
    _state["rec_by_id"] = rec_by_id
    _state["search_index"] = search_index


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Load catalog and embeddings once when the server starts."""
    _init_catalog()
    yield


app = FastAPI(
    title="Film Recommendation API",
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
    """Strip internal scoring fields (similarity, score) and attach genres."""
    meta = rec_by_id.get(item["tmdb_id"], {})
    genres = sorted(meta.get("genres_set", set()))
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


@app.get("/health")
def health() -> dict:
    """Return service health and the number of loaded films."""
    return {
        "status": "ok",
        "films_loaded": _state["films_loaded"],
    }


@app.get("/search")
def search(
    q: str = Query(..., min_length=1, description="Title search query"),
    limit: int = Query(default=10, ge=1, le=50, description="Maximum results to return"),
) -> dict:
    """Search films by title (case-insensitive, accent-insensitive), ordered by vote_count."""
    needle = strip_accents(q.strip())
    if not needle:
        return {"query": q, "results": []}

    results: list[dict] = []
    for entry in _state["search_index"]:
        if needle in entry["_search_key"]:
            results.append(
                {
                    "tmdb_id": entry["tmdb_id"],
                    "title": entry["title"],
                    "year": entry["year"],
                    "language": entry["language"],
                    "audience": entry["audience"],
                }
            )
            if len(results) >= limit:
                break

    return {"query": q, "results": results}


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

    recs, same_franchise, other_versions, same_language = recommend(
        tmdb_id,
        n=n,
        languages=lang_set,
        max_audience=normalized_aud,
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
