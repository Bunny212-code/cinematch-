"""Clean data/films_raw_v2.csv and write data/films_clean_v2.csv and data/films_rejected_v2.csv.

Never modifies data/films_raw_v2.csv.
Reuses clean_text() from src/clean_films.py.
"""

from datetime import date
from pathlib import Path
import re
import sys

import pandas as pd

try:
    from src.clean_films import clean_text
except ImportError:
    from clean_films import clean_text

INPUT_PATH = Path("data") / "films_raw_v2.csv"
CLEAN_PATH = Path("data") / "films_clean_v2.csv"
REJECTED_PATH = Path("data") / "films_rejected_v2.csv"
OVERRIDES_PATH = Path("data") / "audience_overrides.csv"
KEYWORD_AUDIT_PATH = Path("docs") / "keyword_audit.txt"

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

AUDIT_SUBSTRINGS = ("erotic", "nud", "softcore", "sexploitation", "sex scene")
TRIGGER_WORDS = ("softcore", "sexploitation", "nudity", "erotic")
TRIGGER_PATTERNS = {
    word: re.compile(rf"\b{re.escape(word)}\b", re.IGNORECASE)
    for word in TRIGGER_WORDS
}
EXPLICIT_WORDS = {"softcore", "sexploitation", "nudity"}
FAMILY_CERTIFICATIONS = {"G", "TV-Y", "TV-Y7", "TV-G"}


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


def load_audience_overrides() -> dict[int, str]:
    """Load manual audience overrides, creating an empty template if missing."""
    if not OVERRIDES_PATH.exists():
        OVERRIDES_PATH.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(columns=["tmdb_id", "audience", "note"]).to_csv(
            OVERRIDES_PATH, index=False, encoding="utf-8"
        )
        return {}

    overrides_df = pd.read_csv(OVERRIDES_PATH)
    overrides: dict[int, str] = {}
    for _, row in overrides_df.iterrows():
        tid = pd.to_numeric(row.get("tmdb_id"), errors="coerce")
        aud = str(row.get("audience", "")).strip().lower()
        if pd.notna(tid) and aud:
            overrides[int(tid)] = aud
    return overrides


def run_keyword_audit(df: pd.DataFrame) -> None:
    """Audit distinct keywords matching adult-related substrings and save to docs/keyword_audit.txt."""
    kw_film_counts: dict[str, int] = {}
    for kw_str in df["keywords"]:
        distinct_in_film = {
            k.strip().lower() for k in str(kw_str).split(",") if k.strip()
        }
        for kw in distinct_in_film:
            if any(sub in kw for sub in AUDIT_SUBSTRINGS):
                kw_film_counts[kw] = kw_film_counts.get(kw, 0) + 1

    lines = ["=== KEYWORD AUDIT ==="]
    for kw, count in sorted(kw_film_counts.items(), key=lambda x: (-x[1], x[0])):
        lines.append(f"  {kw}: {count}")

    report = "\n".join(lines) + "\n"
    KEYWORD_AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
    KEYWORD_AUDIT_PATH.write_text(report, encoding="utf-8")
    print(report)


def get_matched_triggers(row: pd.Series) -> list[str]:
    """Return whole-word trigger matches from keywords (plus cert NC-17 if present)."""
    kw_list = [k.strip().lower() for k in str(row["keywords"]).split(",") if k.strip()]
    matched: list[str] = []
    for word, pattern in TRIGGER_PATTERNS.items():
        if any(pattern.search(kw) for kw in kw_list):
            matched.append(word)
    cert = str(row["certification"]).strip().upper()
    if cert == "NC-17":
        matched.append("cert:NC-17")
    return matched


def classify_audience(row: pd.Series, overrides: dict[int, str]) -> tuple[str, str, str]:
    """Classify a film into explicit, mature, family, or general, with source and triggers."""
    matched_triggers = get_matched_triggers(row)
    triggers_str = ", ".join(matched_triggers) if matched_triggers else "(none)"

    tid = pd.to_numeric(row["tmdb_id"], errors="coerce")
    if pd.notna(tid) and int(tid) in overrides:
        return overrides[int(tid)], "override", triggers_str

    matched_words = {t for t in matched_triggers if not t.startswith("cert:")}
    genre_set = {g.strip() for g in str(row["genres"]).split(",") if g.strip()}
    cert = str(row["certification"]).strip().upper()

    if (matched_words & EXPLICIT_WORDS) or ("erotic" in matched_words and cert == "NC-17"):
        return "explicit", "rule", triggers_str
    if "erotic" in matched_words or cert == "NC-17":
        return "mature", "rule", triggers_str
    if (
        "Family" in genre_set
        or cert in FAMILY_CERTIFICATIONS
        or (cert == "PG" and "Animation" in genre_set)
    ):
        return "family", "rule", triggers_str
    return "general", "rule", triggers_str


def format_tier_line(row: pd.Series, triggers_str: str) -> str:
    """Format a film row with its matched trigger words."""
    year = "" if pd.isna(row["release_year"]) else str(int(row["release_year"]))
    cert = row["certification"] if row["certification"] else "(none)"
    return (
        f"  - [{int(row['tmdb_id'])}] {row['title']} "
        f"({year}, {row['original_language']}, cert={cert}, "
        f"source={row['audience_source']}, triggers={triggers_str})"
    )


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

    # Keyword audit on cleaned text
    run_keyword_audit(df)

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

    overrides = load_audience_overrides()
    audience_results = clean_df.apply(
        lambda r: classify_audience(r, overrides), axis=1
    )
    clean_df["audience"] = [res[0] for res in audience_results]
    clean_df["audience_source"] = [res[1] for res in audience_results]
    triggers_list = [res[2] for res in audience_results]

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

    print("=== AUDIENCE COUNTS ===")
    for tier, count in clean_df["audience"].value_counts().items():
        print(f"  {tier}: {count}")
    print()

    trigger_series = pd.Series(triggers_list, index=clean_df.index)

    explicit_df = clean_df[clean_df["audience"] == "explicit"]
    print(f"=== EXPLICIT TIER ({len(explicit_df)} FILMS) ===")
    if explicit_df.empty:
        print("  (none)")
    else:
        for idx, row in explicit_df.iterrows():
            print(format_tier_line(row, trigger_series.loc[idx]))
    print()

    mature_df = clean_df[clean_df["audience"] == "mature"]
    print(f"=== MATURE TIER ({len(mature_df)} FILMS) ===")
    if mature_df.empty:
        print("  (none)")
    else:
        for idx, row in mature_df.iterrows():
            print(format_tier_line(row, trigger_series.loc[idx]))
    print()

    family_df = clean_df[clean_df["audience"] == "family"]
    print(f"=== FAMILY TIER (FIRST 40 OF {len(family_df)} FILMS) ===")
    if family_df.empty:
        print("  (none)")
    else:
        for _, row in family_df.head(40).iterrows():
            year = "" if pd.isna(row["release_year"]) else str(int(row["release_year"]))
            print(f"  - [{int(row['tmdb_id'])}] {row['title']} ({year}, {row['original_language']})")
    print()


if __name__ == "__main__":
    main()
