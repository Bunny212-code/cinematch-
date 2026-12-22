"""Fetch poster_path and backdrop_path from TMDB for all 5,251 clean films.

Saves progress every 200 films to data/film_images_checkpoint.csv so the run
can be stopped and resumed safely. Never modifies data/films_clean_v2.csv or
any existing snapshot. Writes the merged result to data/films_with_images_v2.csv.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import sys
import time

import pandas as pd

try:
    from src.fetch_films_v2 import TMDB_BASE_URL, build_auth, fetch_json, get_api_key
except ImportError:
    from fetch_films_v2 import TMDB_BASE_URL, build_auth, fetch_json, get_api_key

CLEAN_PATH = Path("data") / "films_clean_v2.csv"
CHECKPOINT_PATH = Path("data") / "film_images_checkpoint.csv"
OUTPUT_PATH = Path("data") / "films_with_images_v2.csv"
IMAGES_ONLY_PATH = Path("data") / "film_images.csv"

CHECKPOINT_INTERVAL = 200
MAX_WORKERS = 8


def fetch_one_image_pair(
    tmdb_id: int,
    headers: dict,
    auth_params: dict,
) -> dict:
    """Fetch poster_path and backdrop_path for one film ID."""
    url = f"{TMDB_BASE_URL}/movie/{tmdb_id}"
    data = fetch_json(headers, url, params=auth_params or None)
    if not data:
        return {
            "tmdb_id": tmdb_id,
            "poster_path": "",
            "backdrop_path": "",
            "fetch_ok": False,
        }
    return {
        "tmdb_id": tmdb_id,
        "poster_path": data.get("poster_path") or "",
        "backdrop_path": data.get("backdrop_path") or "",
        "fetch_ok": True,
    }


def save_rows(rows: list[dict], path: Path) -> None:
    """Persist fetched rows to CSV cleanly."""
    df = pd.DataFrame(rows, columns=["tmdb_id", "poster_path", "backdrop_path"])
    df.to_csv(path, index=False)


def main() -> None:
    api_key = get_api_key()
    headers, auth_params = build_auth(api_key)

    clean_df = pd.read_csv(CLEAN_PATH)
    all_ids = [int(x) for x in clean_df["tmdb_id"].tolist()]

    fetched: dict[int, dict] = {}
    if CHECKPOINT_PATH.exists():
        cp_df = pd.read_csv(CHECKPOINT_PATH)
        for row in cp_df.to_dict(orient="records"):
            tid = int(row["tmdb_id"])
            fetched[tid] = {
                "tmdb_id": tid,
                "poster_path": "" if pd.isna(row.get("poster_path")) else str(row["poster_path"]),
                "backdrop_path": "" if pd.isna(row.get("backdrop_path")) else str(row["backdrop_path"]),
            }
        print(f"Resumed from checkpoint: {len(fetched)} / {len(all_ids)} films already fetched.")

    todo_ids = [tid for tid in all_ids if tid not in fetched]
    print(f"Fetching poster_path & backdrop_path for {len(todo_ids)} films (workers={MAX_WORKERS})...")
    sys.stdout.flush()

    t0 = time.perf_counter()
    failed = 0
    done_now = 0

    if todo_ids:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {
                executor.submit(fetch_one_image_pair, tid, headers, auth_params): tid
                for tid in todo_ids
            }
            for future in as_completed(futures):
                result = future.result()
                tid = result["tmdb_id"]
                if not result["fetch_ok"]:
                    failed += 1
                fetched[tid] = {
                    "tmdb_id": tid,
                    "poster_path": result["poster_path"],
                    "backdrop_path": result["backdrop_path"],
                }
                done_now += 1
                if done_now % CHECKPOINT_INTERVAL == 0 or done_now == len(todo_ids):
                    save_rows(list(fetched.values()), CHECKPOINT_PATH)
                    elapsed = time.perf_counter() - t0
                    print(
                        f"  Saved checkpoint: {len(fetched)}/{len(all_ids)} films "
                        f"(failed={failed}, elapsed={elapsed:.1f}s)"
                    )
                    sys.stdout.flush()

    # Write images-only CSV in clean_df order
    ordered_rows = [
        fetched.get(tid, {"tmdb_id": tid, "poster_path": "", "backdrop_path": ""})
        for tid in all_ids
    ]
    images_df = pd.DataFrame(ordered_rows, columns=["tmdb_id", "poster_path", "backdrop_path"])
    images_df.to_csv(IMAGES_ONLY_PATH, index=False)

    # Merge into new file without changing any existing columns in films_clean_v2.csv
    merged_df = clean_df.merge(images_df, on="tmdb_id", how="left")
    merged_df["poster_path"] = merged_df["poster_path"].fillna("")
    merged_df["backdrop_path"] = merged_df["backdrop_path"].fillna("")
    merged_df.to_csv(OUTPUT_PATH, index=False)

    missing_poster = int((merged_df["poster_path"].astype(str).str.strip() == "").sum())
    missing_backdrop = int((merged_df["backdrop_path"].astype(str).str.strip() == "").sum())
    missing_both = int(
        (
            (merged_df["poster_path"].astype(str).str.strip() == "")
            & (merged_df["backdrop_path"].astype(str).str.strip() == "")
        ).sum()
    )

    total_time = time.perf_counter() - t0
    print("\n=== DONE ===")
    print(f"Total films:       {len(merged_df)}")
    print(f"Failed requests:   {failed}")
    print(f"Missing poster:    {missing_poster}")
    print(f"Missing backdrop:  {missing_backdrop}")
    print(f"Missing both:      {missing_both}")
    print(f"Saved merged file: {OUTPUT_PATH}")
    print(f"Saved images file: {IMAGES_ONLY_PATH}")
    print(f"Total time:        {total_time:.1f}s")


if __name__ == "__main__":
    main()
