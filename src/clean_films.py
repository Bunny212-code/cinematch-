"""Clean data/films_raw.csv and write data/films_clean.csv and data/films_rejected.csv.

Never modifies data/films_raw.csv.
"""

import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

INPUT_PATH = Path("data") / "films_raw.csv"
CLEAN_PATH = Path("data") / "films_clean.csv"
REJECTED_PATH = Path("data") / "films_rejected.csv"

TEXT_COLUMNS = [
    "title",
    "original_title",
    "original_language",
    "genres",
    "overview",
    "director",
    "top_5_cast",
]


def clean_text(value: object) -> str:
    """Remove invisible/zero-width characters, collapse spaces, and trim."""
    if pd.isna(value):
        return ""
    text = str(value)
    # Remove Unicode format characters (e.g. zero-width spaces, BOM) and
    # non-whitespace control characters.
    cleaned_chars = [
        ch
        for ch in text
        if unicodedata.category(ch) != "Cf"
        and (unicodedata.category(ch) != "Cc" or ch in ("\t", "\n", "\r"))
    ]
    text = "".join(cleaned_chars)
    return re.sub(r"\s+", " ", text).strip()


def get_reject_reasons(row: pd.Series, is_duplicate_id: bool) -> list[str]:
    """Return a list of rejection reasons for a film row (empty if valid)."""
    reasons: list[str] = []

    if is_duplicate_id:
        reasons.append("duplicate_tmdb_id")

    release_year = pd.to_numeric(row["release_year"], errors="coerce")
    if pd.notna(release_year) and release_year >= 2027:
        reasons.append("release_year_2027_or_later")

    vote_count = pd.to_numeric(row["vote_count"], errors="coerce")
    if pd.notna(vote_count) and vote_count == 0:
        reasons.append("vote_count_0")

    if not row["overview"]:
        reasons.append("empty_overview")

    if not row["director"]:
        reasons.append("empty_director")

    return reasons


def main() -> None:
    """Clean raw film data, separate rejected rows, add flags, and print summary."""
    if not INPUT_PATH.exists():
        print(f"Error: {INPUT_PATH} not found.")
        sys.exit(1)

    df = pd.read_csv(INPUT_PATH)
    original_columns = list(df.columns)
    rows_before = len(df)

    # 1. Clean all text columns first
    for col in TEXT_COLUMNS:
        df[col] = df[col].map(clean_text)

    # 2. Normalise original_language (cn -> zh)
    df["original_language"] = df["original_language"].replace({"cn": "zh"})

    # 3. Evaluate rejection rules (keep first occurrence of any duplicate tmdb_id)
    duplicate_mask = df["tmdb_id"].duplicated(keep="first")

    clean_rows: list[dict] = []
    rejected_rows: list[dict] = []
    reason_counts: dict[str, int] = {}

    for idx, row in df.iterrows():
        reasons = get_reject_reasons(row, bool(duplicate_mask.loc[idx]))
        if reasons:
            for reason in reasons:
                reason_counts[reason] = reason_counts.get(reason, 0) + 1
            rejected_record = row.to_dict()
            rejected_record["reject_reason"] = "; ".join(reasons)
            rejected_rows.append(rejected_record)
        else:
            clean_rows.append(row.to_dict())

    clean_df = pd.DataFrame(clean_rows, columns=original_columns)
    rejected_df = pd.DataFrame(rejected_rows, columns=original_columns + ["reject_reason"])

    # 4. Add boolean flag columns to the clean dataset
    vote_counts = pd.to_numeric(clean_df["vote_count"], errors="coerce").fillna(0)
    word_counts = clean_df["overview"].str.split().str.len()

    clean_df["low_votes"] = vote_counts < 50
    clean_df["short_overview"] = word_counts < 15
    clean_df["missing_cast"] = clean_df["top_5_cast"] == ""

    # 5. Save outputs
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(CLEAN_PATH, index=False, encoding="utf-8")
    rejected_df.to_csv(REJECTED_PATH, index=False, encoding="utf-8")

    # 6. Print summary report
    print("=== CLEANING SUMMARY ===")
    print(f"Rows before:   {rows_before}")
    print(f"Rows kept:     {len(clean_df)}")
    print(f"Rows rejected: {len(rejected_df)}")
    print()

    print("=== REJECT REASONS (COUNT PER REASON) ===")
    if reason_counts:
        for reason, count in sorted(reason_counts.items(), key=lambda x: -x[1]):
            print(f"  {reason}: {count}")
    else:
        print("  (none)")
    print()

    print("=== CLEAN DATA FLAGS ===")
    print(f"  low_votes (< 50):         {int(clean_df['low_votes'].sum())}")
    print(f"  short_overview (< 15w):   {int(clean_df['short_overview'].sum())}")
    print(f"  missing_cast (empty):     {int(clean_df['missing_cast'].sum())}")
    print()

    print("=== LANGUAGE COUNTS (CLEAN FILE) ===")
    for lang, count in clean_df["original_language"].value_counts().items():
        print(f"  {lang}: {count}")


if __name__ == "__main__":
    main()
