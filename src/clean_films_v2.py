"""Clean data/films_raw_v2.csv and write data/films_clean_v2.csv and data/films_rejected_v2.csv.

Never modifies data/films_raw_v2.csv.
Reuses clean_text() from src/clean_films.py.
"""

from datetime import date
from pathlib import Path
import sys

import pandas as pd

try:
    from src.clean_films import clean_text
except ImportError:
    from clean_films import clean_text

INPUT_PATH = Path("data") / "films_raw_v2.csv"
CLEAN_PATH = Path("data") / "films_clean_v2.csv"
REJECTED_PATH = Path("data") / "films_rejected_v2.csv"

TEXT_COLUMNS = [
    "title",
    "original_title",
    "original_language",
    "genres",
    "overview",
    "director",
    "top_5_cast",
    "release_date",
    "status",
    "keywords",
    "production_countries",
    "certification",
]

ADULT_KEYWORDS = ("erotic", "softcore", "sexploitation", "nudity", "sex scene")
ADULT_CERTIFICATIONS = {"NC-17", "X"}


def is_truthy(value: object) -> bool:
    """Return True for boolean True or case-insensitive 'true' string."""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() == "true"


def get_reject_reasons(
    row: pd.Series,
    is_duplicate_id: bool,
    today_iso: str,
) -> list[str]:
    """Return all rejection reasons that apply to a film row."""
    reasons: list[str] = []

    if is_duplicate_id:
        reasons.append("duplicate_tmdb_id")

    if is_truthy(row["adult"]):
        reasons.append("adult_true")

    if row["status"] != "Released":
        reasons.append("status_not_released")

    release_date = row["release_date"]
    if release_date and len(release_date) == 10 and release_date > today_iso:
        reasons.append("release_date_after_today")

    vote_count = pd.to_numeric(row["vote_count"], errors="coerce")
    if pd.notna(vote_count) and vote_count == 0:
        reasons.append("vote_count_0")

    if not row["overview"]:
        reasons.append("empty_overview")

    if not row["director"]:
        reasons.append("empty_director")

    return reasons


def is_possible_adult(row: pd.Series) -> bool:
    """Flag films with NC-17/X certification or adult-related keywords."""
    cert = str(row["certification"]).strip().upper()
    if cert in ADULT_CERTIFICATIONS:
        return True
    kw_lower = str(row["keywords"]).lower()
    return any(term in kw_lower for term in ADULT_KEYWORDS)


def main() -> None:
    """Clean v2 film data, separate rejected rows, add flags, and print summary."""
    if not INPUT_PATH.exists():
        print(f"Error: {INPUT_PATH} not found.")
        sys.exit(1)

    df = pd.read_csv(INPUT_PATH)
    original_columns = list(df.columns)
    rows_before = len(df)
    today_iso = date.today().isoformat()

    # 1. Text cleanup first
    for col in TEXT_COLUMNS:
        df[col] = df[col].map(clean_text)

    # 2. Normalise original_language (cn -> zh)
    df["original_language"] = df["original_language"].replace({"cn": "zh"})

    # 3. Apply rejection rules (keep first occurrence of duplicate tmdb_id)
    duplicate_mask = df["tmdb_id"].duplicated(keep="first")

    clean_rows: list[dict] = []
    rejected_rows: list[dict] = []
    reason_counts: dict[str, int] = {}

    for idx, row in df.iterrows():
        reasons = get_reject_reasons(row, bool(duplicate_mask.loc[idx]), today_iso)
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

    # 4. Add boolean flag columns to the clean file
    vote_counts = pd.to_numeric(clean_df["vote_count"], errors="coerce").fillna(0)
    word_counts = clean_df["overview"].str.split().str.len()

    clean_df["low_votes"] = vote_counts < 50
    clean_df["short_overview"] = word_counts < 15
    clean_df["missing_cast"] = clean_df["top_5_cast"] == ""
    clean_df["missing_keywords"] = clean_df["keywords"] == ""
    clean_df["missing_certification"] = clean_df["certification"] == ""
    clean_df["possible_adult"] = clean_df.apply(is_possible_adult, axis=1)

    # 5. Save outputs
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(CLEAN_PATH, index=False, encoding="utf-8")
    rejected_df.to_csv(REJECTED_PATH, index=False, encoding="utf-8")

    # 6. Print full report
    print("=== V2 CLEANING SUMMARY ===")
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

    flag_cols = [
        "low_votes",
        "short_overview",
        "missing_cast",
        "missing_keywords",
        "missing_certification",
        "possible_adult",
    ]
    print("=== CLEAN DATA FLAGS ===")
    for col in flag_cols:
        print(f"  {col}: {int(clean_df[col].sum())}")
    print()

    print("=== LANGUAGE COUNTS (CLEAN FILE) ===")
    for lang, count in clean_df["original_language"].value_counts().items():
        print(f"  {lang}: {count}")
    print()

    print("=== POSSIBLE ADULT TITLES ===")
    adult_titles = clean_df.loc[clean_df["possible_adult"], "title"]
    if adult_titles.empty:
        print("  (none)")
    else:
        for title in adult_titles:
            print(f"  - {title}")
    print()

    print("=== PER-LANGUAGE LOW_VOTES & MISSING_KEYWORDS (CLEAN FILE) ===")
    lang_summary = (
        clean_df.groupby("original_language")
        .agg(
            total=("tmdb_id", "count"),
            low_votes=("low_votes", "sum"),
            missing_keywords=("missing_keywords", "sum"),
        )
        .sort_values("total", ascending=False)
    )
    for lang, row in lang_summary.iterrows():
        print(
            f"  {lang}: total={int(row['total'])}, "
            f"low_votes={int(row['low_votes'])}, "
            f"missing_keywords={int(row['missing_keywords'])}"
        )


if __name__ == "__main__":
    main()
