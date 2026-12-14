"""Evaluate a recommender against docs/gold_set.json."""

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
    label: str = "Baseline",
    **recommend_kwargs,
) -> tuple[str, int, int, int]:
    """Run gold-set evaluation and return (report_text, hits, possible, violations)."""
    gold_set = json.loads(GOLD_SET_PATH.read_text(encoding="utf-8"))
    catalog_titles = set(
        pd.read_csv(CLEAN_PATH)["title"].fillna("").str.strip().str.lower()
    )

    lines: list[str] = [f"=== EVALUATION: {label} ==="]
    total_hits = 0
    total_possible = 0
    total_violations = 0

    for query, spec in gold_set.items():
        recs, franchise, other = recommend_fn(query, n=10, **recommend_kwargs)
        combined = recs + franchise + other
        returned_titles = {item["title"].strip().lower() for item in combined}

        found: list[str] = []
        missing: list[str] = []
        not_in_cat_should: list[str] = []
        for t in spec["should"]:
            tl = t.strip().lower()
            if tl not in catalog_titles:
                not_in_cat_should.append(f"{t} (not in catalog)")
            elif tl in returned_titles:
                found.append(t)
                total_hits += 1
                total_possible += 1
            else:
                missing.append(t)
                total_possible += 1

        violations: list[str] = []
        not_in_cat_never: list[str] = []
        for t in spec["must_never"]:
            tl = t.strip().lower()
            if tl not in catalog_titles:
                not_in_cat_never.append(f"{t} (not in catalog)")
            elif tl in returned_titles:
                violations.append(t)
                total_violations += 1

        lines.append(f"\nQuery: {query}")
        lines.append(f"  Found ({len(found)}): {', '.join(found) if found else '(none)'}")
        lines.append(f"  Missing ({len(missing)}): {', '.join(missing) if missing else '(none)'}")
        if not_in_cat_should:
            lines.append(f"  Should [excluded]: {', '.join(not_in_cat_should)}")
        lines.append(
            f"  Violations ({len(violations)}): "
            f"{', '.join(violations) if violations else '(none)'}"
        )
        if not_in_cat_never:
            lines.append(f"  Must-never [excluded]: {', '.join(not_in_cat_never)}")

    lines.append("\n=== TOTALS ===")
    lines.append(f"Total hits: {total_hits} / {total_possible}")
    lines.append(f"Total violations: {total_violations}")
    return "\n".join(lines) + "\n", total_hits, total_possible, total_violations


def main() -> None:
    """Run baseline evaluation and save to docs/eval_baseline.txt."""
    report, _, _, _ = evaluate_recommender(recommend, label="Baseline (v1 rules + MiniLM)")
    DEFAULT_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_OUTPUT_PATH.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
