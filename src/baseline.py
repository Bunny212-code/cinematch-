"""Same-language genre-ranked popularity baseline recommender."""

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
    """Return top-n same-language films ranked by (shared_genres, vote_count).

    Falls back to most-voted same-language films regardless of genre if fewer than n match,
    marking those items with fill_in=True.
    """
    df, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    q_idx = find_query_index(df, film_id)
    if q_idx is None:
        raise ValueError(f"Film not found: {film_id}")

    q_rec = records[q_idx]
    q_id = q_rec["tmdb_id"]
    q_lang = q_rec["lang"]
    q_genres = q_rec["genres_set"]
    q_aud = q_rec["audience"]
    q_coll = q_rec["coll_id"]
    q_fkey = q_rec["franchise_key"]

    votes_by_id = {int(r["tmdb_id"]): int(r["vote_count"]) for r in df.to_dict(orient="records")}

    with_genre: list[tuple[int, int, dict]] = []
    no_genre_fill: list[tuple[int, dict]] = []

    for c_rec in records:
        cid = c_rec["tmdb_id"]
        if cid == q_id:
            continue
        if c_rec["lang"] != q_lang:
            continue
        if q_coll and c_rec["coll_id"] == q_coll:
            continue
        if c_rec["franchise_key"] == q_fkey:
            continue

        c_aud = c_rec["audience"]
        if q_aud == "family" and (
            c_aud in ("mature", "explicit")
            or c_rec["cert"] in FAMILY_BLOCKED_CERTS
            or FAMILY_BLOCKED_GENRE in c_rec["genres_set"]
        ):
            continue
        if q_aud in ("mature", "explicit") and c_aud == "family":
            continue

        if c_rec["missing_keywords"] and c_rec["short_overview"]:
            continue

        shared_count = len(q_genres & c_rec["genres_set"])
        votes = votes_by_id[cid]
        if shared_count > 0:
            with_genre.append((shared_count, votes, c_rec))
        else:
            no_genre_fill.append((votes, c_rec))

    with_genre.sort(key=lambda x: (x[0], x[1]), reverse=True)
    selected: list[tuple[dict, bool]] = [(c_rec, False) for _, _, c_rec in with_genre[:n]]

    if len(selected) < n:
        no_genre_fill.sort(key=lambda x: x[0], reverse=True)
        for _, c_rec in no_genre_fill[: n - len(selected)]:
            selected.append((c_rec, True))

    results: list[dict] = []
    for c_rec, is_fill in selected:
        results.append(
            {
                "tmdb_id": c_rec["tmdb_id"],
                "title": c_rec["title"],
                "year": c_rec["year"],
                "language": c_rec["lang"],
                "audience": c_rec["audience"],
                "vote_count": votes_by_id[c_rec["tmdb_id"]],
                "fill_in": is_fill,
            }
        )
    return results
