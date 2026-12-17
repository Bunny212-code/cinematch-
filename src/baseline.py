"""Popularity-only baseline recommender with the same safety/metadata gates as recommend()."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.recommend import (
    DEFAULT_EMBEDDINGS_PATH,
    FAMILY_BLOCKED_CERTS,
    FAMILY_BLOCKED_GENRE,
    find_query_index,
    load_catalog,
)


def popular_baseline(film_id: int | str, n: int = 5) -> list[dict]:
    """Return top-n highest vote_count films passing genre, audience, cert, weak-meta, and franchise rules."""
    df, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    q_idx = find_query_index(df, film_id)
    if q_idx is None:
        raise ValueError(f"Film not found: {film_id}")

    q_rec = records[q_idx]
    q_id = q_rec["tmdb_id"]
    q_genres = q_rec["genres_set"]
    q_aud = q_rec["audience"]
    q_coll = q_rec["coll_id"]
    q_fkey = q_rec["franchise_key"]

    votes_by_id = {int(r["tmdb_id"]): int(r["vote_count"]) for r in df.to_dict(orient="records")}

    eligible: list[tuple[int, dict]] = []
    for c_rec in records:
        cid = c_rec["tmdb_id"]
        if cid == q_id:
            continue
        # Exclude same franchise (by collection_id or franchise_key)
        if q_coll and c_rec["coll_id"] == q_coll:
            continue
        if c_rec["franchise_key"] == q_fkey:
            continue
        # Must share at least one genre
        if not (q_genres & c_rec["genres_set"]):
            continue
        # Audience rule
        c_aud = c_rec["audience"]
        if q_aud == "family" and (
            c_aud in ("mature", "explicit")
            or c_rec["cert"] in FAMILY_BLOCKED_CERTS
            or FAMILY_BLOCKED_GENRE in c_rec["genres_set"]
        ):
            continue
        if q_aud in ("mature", "explicit") and c_aud == "family":
            continue
        # Weak-metadata rule
        if c_rec["missing_keywords"] and c_rec["short_overview"]:
            continue

        eligible.append((votes_by_id[cid], c_rec))

    eligible.sort(key=lambda x: x[0], reverse=True)
    results: list[dict] = []
    for votes, c_rec in eligible[:n]:
        results.append(
            {
                "tmdb_id": c_rec["tmdb_id"],
                "title": c_rec["title"],
                "year": c_rec["year"],
                "language": c_rec["lang"],
                "audience": c_rec["audience"],
                "vote_count": votes,
            }
        )
    return results
