"""Fetch 500 popular films from the TMDB API and save them to data/films_raw.csv."""

import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

TMDB_BASE_URL = "https://api.themoviedb.org/3"
TARGET_FILM_COUNT = 500
REQUEST_DELAY_SECONDS = 0.05  # Polite pause between API calls
OUTPUT_PATH = Path("data") / "films_raw.csv"


def get_api_key() -> str:
    """Load and validate TMDB_API_KEY from the .env file."""
    load_dotenv()
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    if not api_key or api_key == "paste_your_key_here":
        print("Error: TMDB_API_KEY is missing or still set to the placeholder in .env.")
        print("Please add your real TMDB API key to .env and try again.")
        sys.exit(1)
    return api_key


def build_auth(api_key: str) -> tuple[dict, dict]:
    """Return headers and query params for either a v3 API key or v4 Bearer token."""
    if api_key.startswith("eyJ"):
        return {"Authorization": f"Bearer {api_key}"}, {}
    return {}, {"api_key": api_key}


def fetch_json(
    session: requests.Session,
    url: str,
    params: dict | None = None,
    max_retries: int = 3,
) -> dict | None:
    """Send a GET request with retries for rate limits (429) and temporary errors."""
    for attempt in range(max_retries):
        try:
            response = session.get(url, params=params, timeout=15)

            if response.status_code == 200:
                return response.json()

            if response.status_code == 401:
                print("Error: TMDB rejected your API key (401 Unauthorized).")
                print("Check that TMDB_API_KEY in .env is valid.")
                sys.exit(1)

            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", 5))
                print(f"Rate limit reached. Waiting {retry_after} seconds...")
                time.sleep(retry_after)
                continue

            if response.status_code >= 500:
                wait_seconds = 2 ** attempt
                print(f"TMDB server error ({response.status_code}). Retrying in {wait_seconds}s...")
                time.sleep(wait_seconds)
                continue

            print(f"Warning: Skipping {url} (HTTP {response.status_code}).")
            return None

        except requests.RequestException as exc:
            wait_seconds = 2 ** attempt
            print(f"Network error ({exc}). Retrying in {wait_seconds}s...")
            time.sleep(wait_seconds)

    print(f"Warning: Failed after {max_retries} attempts for {url}.")
    return None


def fetch_popular_ids(
    session: requests.Session,
    auth_params: dict,
    target_count: int,
) -> list[int]:
    """Collect up to target_count unique TMDB film IDs from /movie/popular."""
    film_ids: list[int] = []
    seen_ids: set[int] = set()
    page = 1

    print(f"Fetching list of {target_count} popular films from TMDB...")
    while len(film_ids) < target_count:
        params = {**auth_params, "language": "en-US", "page": page}
        data = fetch_json(session, f"{TMDB_BASE_URL}/movie/popular", params=params)
        if not data or not data.get("results"):
            break

        for item in data["results"]:
            movie_id = item.get("id")
            if movie_id and movie_id not in seen_ids:
                seen_ids.add(movie_id)
                film_ids.append(movie_id)
                if len(film_ids) >= target_count:
                    break

        if page % 5 == 0 or len(film_ids) >= target_count:
            print(f"  Collected {len(film_ids)}/{target_count} film IDs (page {page})...")

        total_pages = data.get("total_pages", page)
        if page >= total_pages:
            break

        page += 1
        time.sleep(REQUEST_DELAY_SECONDS)

    return film_ids


def parse_film_details(detail: dict) -> dict:
    """Extract the required fields from a TMDB movie detail + credits response."""
    release_date = detail.get("release_date") or ""
    release_year = release_date[:4] if len(release_date) >= 4 else ""

    genres = ", ".join(g["name"] for g in detail.get("genres", []) if g.get("name"))

    credits = detail.get("credits", {})
    crew = credits.get("crew", [])
    directors = ", ".join(
        person["name"]
        for person in crew
        if person.get("job") == "Director" and person.get("name")
    )

    cast_list = sorted(credits.get("cast", []), key=lambda c: c.get("order", 999))
    top_cast = ", ".join(
        person["name"] for person in cast_list[:5] if person.get("name")
    )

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
    }


def main() -> None:
    """Fetch popular films with details and save them to data/films_raw.csv."""
    api_key = get_api_key()
    headers, auth_params = build_auth(api_key)

    session = requests.Session()
    session.headers.update(headers)

    film_ids = fetch_popular_ids(session, auth_params, TARGET_FILM_COUNT)
    if not film_ids:
        print("No film IDs were retrieved. Exiting.")
        sys.exit(1)

    print(f"\nFetching full details and credits for {len(film_ids)} films...")
    records: list[dict] = []
    total = len(film_ids)

    for index, movie_id in enumerate(film_ids, start=1):
        params = {**auth_params, "append_to_response": "credits"}
        detail = fetch_json(session, f"{TMDB_BASE_URL}/movie/{movie_id}", params=params)
        if detail:
            records.append(parse_film_details(detail))

        if index % 25 == 0 or index == total:
            print(f"  Processed {index}/{total} films ({len(records)} saved)...")

        time.sleep(REQUEST_DELAY_SECONDS)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(records)
    df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")

    print(f"\nDone! Saved {len(df)} films to {OUTPUT_PATH}.")


if __name__ == "__main__":
    main()
