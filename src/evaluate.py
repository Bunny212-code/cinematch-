"""Evaluate a recommender against tmdb_id-based docs/gold_set.json."""

import json
from pathlib import Path
from typing import Callable

import pandas as pd

try:
    from src.recommend import CLEAN_PATH, recommend
except ImportError:
    from recommend import CLEAN_PATH, recommend

GOLD_SET_PATH = Path("docs") / "gold_set.json"
DEFAULT_OUTPUT_PATH = Path("docs") / "eval_baseline.txt"


def evaluate_recommender(
    recommend_fn: Callable = recommend,
    label: str = "Recommender",
    **recommend_kwargs,
) -> tuple[str, dict]:
    """Run gold-set evaluation and return (report_text, metrics_dict)."""
    gold_set = json.loads(GOLD_SET_PATH.read_text(encoding="utf-8"))
    catalog_ids = set(pd.read_csv(CLEAN_PATH)["tmdb_id"].astype(int))

    lines: list[str] = [f"=== EVALUATION: {label} ==="]
    total_hits_all = 0
    total_hits_main = 0
    total_possible = 0
    total_violations = 0
    total_low_votes = 0

    for entry in gold_set:
        query_id = int(entry["query_id"])
        query_title = entry["query_title"]
        recs, franchise, other, _ = recommend_fn(query_id, n=10, **recommend_kwargs)

        main_ids = {item["tmdb_id"] for item in recs}
        all_ids = {item["tmdb_id"] for item in (recs + franchise + other)}
        total_low_votes += sum(1 for item in recs if item.get("low_votes"))

        found_all: list[str] = []
        found_main: list[str] = []
        missing: list[str] = []
        excluded_should: list[str] = []

        for item in entry["should"]:
            tid = int(item["tmdb_id"])
            title = item["title"]
            if tid not in catalog_ids:
                excluded_should.append(f"{title} (not in catalog)")
                continue
            total_possible += 1
            if tid in all_ids:
                found_all.append(title)
                total_hits_all += 1
                if tid in main_ids:
                    found_main.append(title)
                    total_hits_main += 1
            else:
                missing.append(title)

        violations: list[str] = []
        excluded_never: list[str] = []
        for item in entry["must_never"]:
            tid = int(item["tmdb_id"])
            title = item["title"]
            if tid not in catalog_ids:
                excluded_never.append(f"{title} (not in catalog)")
            elif tid in all_ids:
                violations.append(title)
                total_violations += 1

        lines.append(f"\nQuery: {query_title} [tmdb_id={query_id}]")
        lines.append(f"  Found (all lists, {len(found_all)}): {', '.join(found_all) if found_all else '(none)'}")
        lines.append(f"  Found (main list, {len(found_main)}): {', '.join(found_main) if found_main else '(none)'}")
        lines.append(f"  Missing ({len(missing)}): {', '.join(missing) if missing else '(none)'}")
        if excluded_should:
            lines.append(f"  Should [excluded]: {', '.join(excluded_should)}")
        lines.append(
            f"  Violations ({len(violations)}): "
            f"{', '.join(violations) if violations else '(none)'}"
        )
        if excluded_never:
            lines.append(f"  Must-never [excluded]: {', '.join(excluded_never)}")

    lines.append("\n=== TOTALS ===")
    lines.append(f"Total hits (all lists): {total_hits_all} / {total_possible}")
    lines.append(f"Total hits (main list): {total_hits_main} / {total_possible}")
    lines.append(f"Total violations:       {total_violations}")
    lines.append(f"Low-votes in top-10s:   {total_low_votes}")

    metrics = {
        "hits_all": total_hits_all,
        "hits_main": total_hits_main,
        "possible": total_possible,
        "violations": total_violations,
        "low_votes": total_low_votes,
    }
    return "\n".join(lines) + "\n", metrics


def main() -> None:
    """Run evaluation with current defaults."""
    report, _ = evaluate_recommender(recommend, label="Current Default")
    print(report)


if __name__ == "__main__":
    main()
