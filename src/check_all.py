"""Run automatic invariant checks across all 5,251 films in data/films_clean_v2.csv."""

from collections import Counter
from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.recommend import CLEAN_PATH, MAX_PER_FRANCHISE_IN_RECS, load_catalog, recommend

OUTPUT_PATH = Path("docs") / "check_all.txt"


def main() -> None:
    """Run recommend() for every film and verify all safety/quality invariants."""
    df, _, _, records, _ = load_catalog()
    rec_by_id = {r["tmdb_id"]: r for r in records}

    self_rec_count = 0
    audience_mismatch_count = 0
    duplicate_id_count = 0
    franchise_cap_violations = 0
    weak_meta_violations = 0
    low_votes_slots = 0
    total_rec_slots = 0
    fewer_than_5: list[tuple[int, str, str, int]] = []

    total_films = len(df)
    print(f"Running checks across all {total_films} films...")

    for i, q_rec in enumerate(records, start=1):
        q_id = q_rec["tmdb_id"]
        q_aud = q_rec["audience"]

        recs, franchise, other, _ = recommend(q_id, n=10)
        all_items = recs + franchise + other

        # 1. Film recommending itself
        if any(item["tmdb_id"] == q_id for item in all_items):
            self_rec_count += 1

        # 2. Audience pairing violations in recommendations
        for item in recs:
            c_aud = item["audience"]
            if q_aud == "family" and c_aud in ("mature", "explicit"):
                audience_mismatch_count += 1
            elif q_aud in ("mature", "explicit") and c_aud == "family":
                audience_mismatch_count += 1

        # 3. Duplicate tmdb_ids within any returned list
        for lst in (recs, franchise, other):
            ids = [item["tmdb_id"] for item in lst]
            if len(ids) != len(set(ids)):
                duplicate_id_count += 1

        # 4. More than 2 films from one franchise in recommendations
        f_counts = Counter(rec_by_id[item["tmdb_id"]]["franchise_key"] for item in recs)
        if any(cnt > MAX_PER_FRANCHISE_IN_RECS for cnt in f_counts.values()):
            franchise_cap_violations += 1

        # 5. Weak-metadata candidate in recommendations
        for item in recs:
            c_rec = rec_by_id[item["tmdb_id"]]
            if c_rec["missing_keywords"] and c_rec["short_overview"]:
                weak_meta_violations += 1

        # 6. Top-10 slots & list lengths
        total_rec_slots += len(recs)
        low_votes_slots += sum(1 for item in recs if item["low_votes"])
        if len(recs) < 5:
            fewer_than_5.append((q_id, q_rec["title"], q_rec["lang"], len(recs)))

        if i % 1000 == 0 or i == total_films:
            print(f"  Checked {i}/{total_films} films...")

    avg_len = total_rec_slots / total_films if total_films else 0.0
    low_votes_pct = (100.0 * low_votes_slots / total_rec_slots) if total_rec_slots else 0.0

    fewer_than_5.sort(key=lambda x: (x[3], x[1]))

    lines = [
        "=== AUTOMATIC INVARIANT CHECKS (ALL FILMS) ===",
        f"Total films checked:                       {total_films}",
        f"Self-recommendations:                      {self_rec_count}",
        f"Audience pairing mismatches (family<->M/E):{audience_mismatch_count}",
        f"Duplicate tmdb_ids in a list:              {duplicate_id_count}",
        f"Franchise cap (>2) violations:             {franchise_cap_violations}",
        f"Weak-metadata (missing_kw + short_ov):     {weak_meta_violations}",
        f"Low-votes top-10 slots:                    {low_votes_slots} / {total_rec_slots} ({low_votes_pct:.2f}%)",
        f"Average recommendations list length:       {avg_len:.2f}",
        f"Films with fewer than 5 recommendations:   {len(fewer_than_5)}",
        "",
        "=== 30 SHORTEST LISTS (AMONG < 5 RECOMMENDATIONS) ===",
    ]
    if fewer_than_5:
        for tid, title, lang, length in fewer_than_5[:30]:
            lines.append(f"  - [{tid}] {title} ({lang}) -> {length} recommendations")
    else:
        lines.append("  (none)")

    report = "\n".join(lines) + "\n"
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(report, encoding="utf-8")
    print("\n" + report)


if __name__ == "__main__":
    main()
