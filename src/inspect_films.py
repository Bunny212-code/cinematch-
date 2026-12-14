"""Inspect data/films_raw.csv and print a plain-text data quality report.

This script is read-only: it never modifies, cleans, or overwrites any files.
"""

from pathlib import Path
import sys

import pandas as pd

INPUT_PATH = Path("data") / "films_raw.csv"


def is_missing(series: pd.Series) -> pd.Series:
    """Return True for NaN or whitespace-only values in a Series."""
    return series.isna() | series.fillna("").astype(str).str.strip().eq("")


def print_title_list(titles: pd.Series) -> None:
    """Print each title on its own indented line, or '(none)' if empty."""
    if titles.empty:
        print("  (none)")
        return
    for title in titles:
        print(f"  - {title}")


def main() -> None:
    """Load the raw films CSV and print inspection checks."""
    if not INPUT_PATH.exists():
        print(f"Error: {INPUT_PATH} not found.")
        sys.exit(1)

    df = pd.read_csv(INPUT_PATH)

    # 1. Total rows and column names
    print("=== 1. DATASET OVERVIEW ===")
    print(f"Total rows: {len(df)}")
    print(f"Columns ({len(df.columns)}): {', '.join(df.columns)}\n")

    # 2. Missing or empty values per column
    print("=== 2. MISSING OR EMPTY VALUES PER COLUMN ===")
    for col in df.columns:
        missing_count = int(is_missing(df[col]).sum())
        print(f"  {col}: {missing_count}")
    print()

    # 3. Duplicate tmdb_id and duplicate (title, release_year) pairs
    print("=== 3. DUPLICATES ===")
    dup_id_rows = df[df["tmdb_id"].duplicated(keep=False)]
    dup_id_count = int(df["tmdb_id"].duplicated().sum())
    print(f"Duplicate tmdb_id count (extra rows): {dup_id_count}")
    if not dup_id_rows.empty:
        for _, row in dup_id_rows.sort_values("tmdb_id").iterrows():
            print(f"  - tmdb_id={row['tmdb_id']} | {row['title']} ({row['release_year']})")
    else:
        print("  (none)")

    dup_pair_rows = df[df.duplicated(subset=["title", "release_year"], keep=False)]
    dup_pair_count = int(df.duplicated(subset=["title", "release_year"]).sum())
    print(f"Duplicate (title, release_year) pairs (extra rows): {dup_pair_count}")
    if not dup_pair_rows.empty:
        for _, row in dup_pair_rows.sort_values(["title", "release_year"]).iterrows():
            print(f"  - {row['title']} ({row['release_year']}) [tmdb_id={row['tmdb_id']}]")
    else:
        print("  (none)")
    print()

    # 4. Films per original_language (most to least)
    print("=== 4. FILMS PER ORIGINAL LANGUAGE ===")
    lang_counts = df["original_language"].fillna("(missing)").value_counts()
    for lang, count in lang_counts.items():
        print(f"  {lang}: {count}")
    print()

    # 5. Films with vote_count below 50
    print("=== 5. VOTE COUNT BELOW 50 ===")
    vote_counts = pd.to_numeric(df["vote_count"], errors="coerce")
    low_votes = df[vote_counts < 50]
    print(f"Count: {len(low_votes)}")
    print_title_list(low_votes["title"])
    print()

    # 6. Films with release_year 2027 or later
    print("=== 6. RELEASE YEAR 2027 OR LATER ===")
    years = pd.to_numeric(df["release_year"], errors="coerce")
    future_films = df[years >= 2027]
    print(f"Count: {len(future_films)}")
    print_title_list(future_films["title"])
    print()

    # 7. Films with overview shorter than 15 words
    print("=== 7. OVERVIEW SHORTER THAN 15 WORDS ===")
    word_counts = df["overview"].fillna("").astype(str).str.split().str.len()
    short_overviews = df[word_counts < 15]
    print(f"Count: {len(short_overviews)}")
    print_title_list(short_overviews["title"])
    print()

    # 8. Films with empty director or empty top_5_cast
    print("=== 8. EMPTY DIRECTOR OR EMPTY TOP 5 CAST ===")
    missing_credits = df[is_missing(df["director"]) | is_missing(df["top_5_cast"])]
    print(f"Count: {len(missing_credits)}")
    print_title_list(missing_credits["title"])
    print()

    # 9. Films with vote_average of 0
    print("=== 9. VOTE AVERAGE OF 0 ===")
    vote_avg = pd.to_numeric(df["vote_average"], errors="coerce")
    zero_avg = df[vote_avg == 0]
    print(f"Count: {len(zero_avg)}")


if __name__ == "__main__":
    main()
