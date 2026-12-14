"""Fetch ~5,000 multilingual films from TMDB Discover API to data/films_raw_v2.csv.

Supports checkpointing every 100 films so the script can be safely stopped and resumed.
Never modifies data/films_raw.csv or any other existing files.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
import os
import sys
import threading
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

TMDB_BASE_URL = "https://api.themoviedb.org/3"
OUTPUT_PATH = Path("data") / "films_raw_v2.csv"
CHECKPOINT_PATH = Path("data") / "films_raw_v2_checkpoint.csv"

# Language quotas: English capped at 2,000; ~3,000 split across 21 other languages
LANGUAGE_QUOTAS: dict[str, int] = {
    "en": 2000,
    "hi": 180,
    "ta": 180,
    "te": 180,
    "ml": 180,
    "kn": 180,
    "bn": 180,
    "mr": 180,
    "ko": 180,
    "ja": 180,
    "zh": 180,
    "fr": 180,
    "es": 180,
    "it": 180,
    "de": 180,
    "pt": 180,
    "ru": 180,
    "tr": 180,
    "th": 180,
    "id": 180,
    "sv": 180,
    "pl": 180,
}

PRIMARY_MIN_VOTES = 50
FALLBACK_MIN_VOTES = 20
CHECKPOINT_INTERVAL = 100
MAX_WORKERS = 5

# Thread-local storage so each worker reuses its own requests.Session safely
_thread_local = threading.local()


def get_api_key() -> str:
    """Load and validate TMDB_API_KEY from .env."""
    load_dotenv()
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    if not api_key or api_key == "paste_your_key_here":
        print("Error: TMDB_API_KEY is missing or still set to the placeholder in .env.")
        sys.exit(1)
    return api_key


def build_auth(api_key: str) -> tuple[dict, dict]:
    """Return headers and query params for either a v3 API key or v4 Bearer token."""
    if api_key.startswith("eyJ"):
        return {"Authorization": f"Bearer {api_key}"}, {}
    return {}, {"api_key": api_key}


def get_session(headers: dict) -> requests.Session:
    """Return a thread-local requests.Session with auth headers."""
    if not hasattr(_thread_local, "session"):
        session = requests.Session()
        session.headers.update(headers)
        _thread_local.session = session
    return _thread_local.session


def fetch_json(
    headers: dict,
    url: str,
    params: dict | None = None,
    max_retries: int = 4,
) -> dict | None:
    """GET JSON with polite retries on 429 rate limits and temporary errors."""
    session = get_session(headers)
    for attempt in range(max_retries):
        try:
            response = session.get(url, params=params, timeout=15)

            if response.status_code == 200:
                return response.json()

            if response.status_code == 401:
                print("Error: TMDB rejected your API key (401 Unauthorized).")
                sys.exit(1)

            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", 3))
                print(f"Rate limit hit (429). Waiting {retry_after}s...")
                time.sleep(retry_after)
                continue

            if response.status_code >= 500:
                wait_seconds = 2 ** attempt
                time.sleep(wait_seconds)
                continue

            print(f"Warning: Skipping {url} (HTTP {response.status_code}).")
            return None

        except requests.RequestException as exc:
            wait_seconds = 2 ** attempt
            print(f"Network error for {url}: {exc}. Retrying in {wait_seconds}s...")
            time.sleep(wait_seconds)

    print(f"Warning: Failed after {max_retries} attempts for {url}.")
    return None


def discover_ids_for_language(
    headers: dict,
    auth_params: dict,
    lang: str,
    quota: int,
    min_votes: int,
    already_seen: set[int],
) -> list[int]:
    """Discover up to `quota` movie IDs for one language with a minimum vote count."""
    ids: list[int] = []
    local_seen = set(already_seen)
    page = 1

    while len(ids) < quota:
        params = {
            **auth_params,
            "with_original_language": lang,
            "sort_by": "vote_count.desc",
            "include_adult": "false",
            "vote_count.gte": min_votes,
            "page": page,
        }
        data = fetch_json(headers, f"{TMDB_BASE_URL}/discover/movie", params=params)
        if not data or not data.get("results"):
            break

        for item in data["results"]:
            movie_id = item.get("id")
            if movie_id and movie_id not in local_seen:
                local_seen.add(movie_id)
                ids.append(movie_id)
                if len(ids) >= quota:
                    break

        total_pages = min(data.get("total_pages", page), 500)  # TMDB caps discover at 500 pages
        if page >= total_pages:
            break

        page += 1
        time.sleep(0.03)

    return ids


def extract_us_certification(detail: dict) -> str:
    """Extract the US MPAA certification from append_to_response=release_dates."""
    results = detail.get("release_dates", {}).get("results", [])
    for country_entry in results:
        if country_entry.get("iso_3166_1") == "US":
            releases = country_entry.get("release_dates", [])
            # Prefer theatrical release (type 3) if it has a certification
            for rel in releases:
                cert = (rel.get("certification") or "").strip()
                if cert and rel.get("type") == 3:
                    return cert
            for rel in releases:
                cert = (rel.get("certification") or "").strip()
                if cert:
                    return cert
    return ""


def parse_film_details(detail: dict) -> dict:
    """Extract all 20 required columns from a TMDB detail response."""
    release_date = detail.get("release_date") or ""
    release_year = release_date[:4] if len(release_date) >= 4 else ""

    genres = ", ".join(g["name"] for g in detail.get("genres", []) if g.get("name"))

    credits_data = detail.get("credits", {})
    crew = credits_data.get("crew", [])
    directors = ", ".join(
        p["name"] for p in crew if p.get("job") == "Director" and p.get("name")
    )

    cast_list = sorted(credits_data.get("cast", []), key=lambda c: c.get("order", 999))
    top_cast = ", ".join(p["name"] for p in cast_list[:5] if p.get("name"))

    keywords_list = detail.get("keywords", {}).get("keywords", [])
    keywords = ", ".join(k["name"] for k in keywords_list if k.get("name"))

    countries = detail.get("production_countries", [])
    production_countries = ", ".join(c["name"] for c in countries if c.get("name"))

    collection = detail.get("belongs_to_collection")
    collection_id = collection.get("id", "") if isinstance(collection, dict) else ""

    return {
        "tmdb_id": detail.get("id"),
        "title": detail.get("title", ""),
        "original_title": detail.get("original_title", ""),
        "release_year": release_year,
        "original_language": detail.get("original_language", ""),
        "genres": genres,
        "overview": detail.get("overview", ""),
        "director": directors,
        "top_5_cast": top_cast,
        "vote_average": detail.get("vote_average"),
        "vote_count": detail.get("vote_count"),
        "release_date": release_date,
        "status": detail.get("status", ""),
        "runtime": detail.get("runtime"),
        "adult": detail.get("adult"),
        "keywords": keywords,
        "production_countries": production_countries,
        "collection_id": collection_id,
        "certification": extract_us_certification(detail),
        "popularity": detail.get("popularity"),
    }


def fetch_single_film(headers: dict, auth_params: dict, movie_id: int) -> dict | None:
    """Fetch full details, credits, keywords, and release_dates for one film."""
    try:
        params = {
            **auth_params,
            "append_to_response": "credits,keywords,release_dates",
        }
        detail = fetch_json(headers, f"{TMDB_BASE_URL}/movie/{movie_id}", params=params)
        if not detail:
            return None
        return parse_film_details(detail)
    except Exception as exc:
        print(f"Warning: Unexpected error for movie {movie_id}: {exc}")
        return None


def load_checkpoint() -> tuple[list[dict], set[int], dict[str, int]]:
    """Load existing checkpoint if present, returning records, seen IDs, and per-lang counts."""
    if not CHECKPOINT_PATH.exists():
        return [], set(), {}

    df = pd.read_csv(CHECKPOINT_PATH)
    records = df.to_dict(orient="records")
    seen_ids = set(pd.to_numeric(df["tmdb_id"], errors="coerce").dropna().astype(int))
    lang_counts = df["original_language"].value_counts().to_dict()
    print(f"Resuming from checkpoint: {len(records)} films already fetched.")
    return records, seen_ids, lang_counts


def save_checkpoint(records: list[dict]) -> None:
    """Write current records to the checkpoint CSV."""
    CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(records).to_csv(CHECKPOINT_PATH, index=False, encoding="utf-8")


def main() -> None:
    """Discover multilingual films, fetch full metadata with checkpoints, and summarize."""
    api_key = get_api_key()
    headers, auth_params = build_auth(api_key)

    records, seen_ids, existing_lang_counts = load_checkpoint()

    # Step 1: Discover target IDs per language
    target_ids: list[int] = []
    lowered_threshold_langs: list[str] = []

    print("Discovering film IDs by language...")
    for lang, quota in LANGUAGE_QUOTAS.items():
        already_have = existing_lang_counts.get(lang, 0)
        needed = max(0, quota - already_have)
        if needed == 0:
            print(f"  {lang}: quota ({quota}) already met in checkpoint.")
            continue

        ids = discover_ids_for_language(
            headers, auth_params, lang, needed, PRIMARY_MIN_VOTES, seen_ids
        )

        if len(ids) < needed:
            lowered_threshold_langs.append(lang)
            ids = discover_ids_for_language(
                headers, auth_params, lang, needed, FALLBACK_MIN_VOTES, seen_ids
            )

        for mid in ids:
            seen_ids.add(mid)
            target_ids.append(mid)

        note = " (lowered to >=20 votes)" if lang in lowered_threshold_langs else ""
        print(f"  {lang}: queued {len(ids)} new IDs (target {quota}, had {already_have}){note}")

    total_new = len(target_ids)
    print(f"\nFetching details for {total_new} new films (checkpoint every {CHECKPOINT_INTERVAL})...")

    # Step 2: Fetch details in batches of 100 and save checkpoint after each batch
    fetched_new = 0
    for start in range(0, total_new, CHECKPOINT_INTERVAL):
        batch = target_ids[start : start + CHECKPOINT_INTERVAL]
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {
                executor.submit(fetch_single_film, headers, auth_params, mid): mid
                for mid in batch
            }
            for future in as_completed(futures):
                result = future.result()
                if result is not None:
                    records.append(result)
                fetched_new += 1

        save_checkpoint(records)
        print(f"  Progress: {fetched_new}/{total_new} new films processed ({len(records)} total saved)...")

    # Step 3: Save final dataset
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    final_df = pd.DataFrame(records)
    final_df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")

    # Step 4: Print summary
    empty_keywords = int(final_df["keywords"].fillna("").astype(str).str.strip().eq("").sum())
    empty_overview = int(final_df["overview"].fillna("").astype(str).str.strip().eq("").sum())

    print("\n=== FETCH V2 SUMMARY ===")
    print(f"Total films saved to {OUTPUT_PATH}: {len(final_df)}")
    print(f"Languages that hit the lowered vote threshold (>=20): {len(lowered_threshold_langs)}")
    if lowered_threshold_langs:
        print(f"  {', '.join(lowered_threshold_langs)}")
    print(f"Films with empty keywords: {empty_keywords}")
    print(f"Films with empty overview: {empty_overview}")
    print("\nCount per language:")
    for lang, count in final_df["original_language"].value_counts().items():
        print(f"  {lang}: {count}")


if __name__ == "__main__":
    main()
