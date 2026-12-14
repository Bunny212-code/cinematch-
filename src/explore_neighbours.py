"""Explore raw cosine-similarity nearest neighbours using embeddings_v1.npy."""

from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

CLEAN_PATH = Path("data") / "films_clean_v2.csv"
EMBEDDINGS_PATH = Path("data") / "features" / "embeddings_v1.npy"
IDS_PATH = Path("data") / "features" / "film_ids_v1.csv"
OUTPUT_PATH = Path("docs") / "neighbours_v1.txt"

QUERY_TITLES = [
    "Toy Story",
    "The Dark Knight",
    "Inception",
    "Parasite",
    "Spirited Away",
    "Interstellar",
    "Harry Potter and the Philosopher's Stone",
    "Train to Busan",
    "Dune (2021)",
    "Drishyam",
]
TOP_K = 8


def find_film_index(df: pd.DataFrame, query: str) -> int | None:
    """Find row index for 'Title' or 'Title (YYYY)', preferring highest vote_count."""
    match = re.match(r"^(.*?)\s*\((\d{4})\)$", query.strip())
    if match:
        title_part = match.group(1).strip().lower()
        year_part = int(match.group(2))
        subset = df[
            df["title"].fillna("").str.strip().str.lower().eq(title_part)
            & pd.to_numeric(df["release_year"], errors="coerce").eq(year_part)
        ]
    else:
        title_part = query.strip().lower()
        subset = df[df["title"].fillna("").str.strip().str.lower().eq(title_part)]

    if subset.empty:
        return None
    best_idx = pd.to_numeric(subset["vote_count"], errors="coerce").idxmax()
    return int(best_idx)


def main() -> None:
    """Load embeddings and print the top 8 nearest neighbours for each query title."""
    for path in (CLEAN_PATH, EMBEDDINGS_PATH, IDS_PATH):
        if not path.exists():
            print(f"Error: {path} not found.")
            sys.exit(1)

    clean_df = pd.read_csv(CLEAN_PATH)
    ids_df = pd.read_csv(IDS_PATH)
    embeddings = np.load(EMBEDDINGS_PATH)

    # Align metadata rows to the exact order of film_ids_v1.csv
    df = ids_df.merge(clean_df, on="tmdb_id", how="left")

    lines: list[str] = []
    for query in QUERY_TITLES:
        idx = find_film_index(df, query)
        if idx is None:
            lines.append(f"=== {query} ===\n  Not found in dataset.\n")
            continue

        row = df.iloc[idx]
        year = "" if pd.isna(row["release_year"]) else str(int(row["release_year"]))
        lines.append(
            f"=== {row['title']} ({year}, {row['original_language']}, "
            f"audience={row['audience']}) ==="
        )

        # Vectors are L2-normalized, so dot product equals cosine similarity
        sims = embeddings @ embeddings[idx]
        sims[idx] = -1.0  # Exclude the query film itself
        top_indices = np.argsort(sims)[::-1][:TOP_K]

        for rank, n_idx in enumerate(top_indices, start=1):
            n_row = df.iloc[int(n_idx)]
            n_year = "" if pd.isna(n_row["release_year"]) else str(int(n_row["release_year"]))
            lines.append(
                f"  {rank}. {n_row['title']} ({n_year}, {n_row['original_language']}, "
                f"audience={n_row['audience']}, sim={sims[n_idx]:.4f})"
            )
        lines.append("")

    report = "\n".join(lines)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
