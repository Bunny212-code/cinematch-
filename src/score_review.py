"""Score a completed blind review sheet against docs/review/answer_key.csv."""

import argparse
from collections import defaultdict
from pathlib import Path
import pandas as pd

DEFAULT_SHEET = Path("docs") / "review" / "review_sheet.csv"
DEFAULT_KEY = Path("docs") / "review" / "answer_key.csv"


def score_sheet(sheet_path: Path, key_path: Path) -> str:
    """Compute Precision@5 and win/tie/loss counts overall and per language group."""
    sheet = pd.read_csv(sheet_path, dtype=str).fillna("")
    key = pd.read_csv(key_path, dtype=str).fillna("")
    merged = sheet.merge(key, on=["row", "film"], how="inner")

    stats = defaultdict(lambda: {"rows": 0, "sys_ok": 0, "sys_n": 0, "base_ok": 0, "base_n": 0})
    wins = ties = losses = 0

    for _, r in merged.iterrows():
        know = r["know_it"].strip().lower()
        if know == "n":
            continue

        x_marks = [r[f"x{i}_ok"].strip() for i in range(1, 6)]
        y_marks = [r[f"y{i}_ok"].strip() for i in range(1, 6)]
        x_valid = [v for v in x_marks if v in ("0", "1")]
        y_valid = [v for v in y_marks if v in ("0", "1")]
        if not x_valid and not y_valid:
            continue

        g = r["language_group"]
        x_is = r["X_is"]

        x_ones = sum(1 for v in x_valid if v == "1")
        y_ones = sum(1 for v in y_valid if v == "1")
        x_cnt = len(x_valid)
        y_cnt = len(y_valid)

        for grp in ("ALL", g):
            stats[grp]["rows"] += 1
            if x_is == "system":
                stats[grp]["sys_ok"] += x_ones
                stats[grp]["sys_n"] += x_cnt
                stats[grp]["base_ok"] += y_ones
                stats[grp]["base_n"] += y_cnt
            else:
                stats[grp]["sys_ok"] += y_ones
                stats[grp]["sys_n"] += y_cnt
                stats[grp]["base_ok"] += x_ones
                stats[grp]["base_n"] += x_cnt

        better = r["better"].strip().upper()
        if better in ("X", "Y"):
            winner = x_is if better == "X" else r["Y_is"]
            if winner == "system":
                wins += 1
            else:
                losses += 1
        elif better in ("TIE", "SAME", "="):
            ties += 1

    lines = ["=== BLIND REVIEW SCORING ==="]
    for grp in ["ALL"] + sorted(k for k in stats if k != "ALL"):
        s = stats[grp]
        sys_p5 = s["sys_ok"] / s["sys_n"] if s["sys_n"] else 0.0
        base_p5 = s["base_ok"] / s["base_n"] if s["base_n"] else 0.0
        lines.append(
            f"  {grp:<14} | rows={s['rows']:3d} | "
            f"system P@5={sys_p5:.3f} ({s['sys_ok']}/{s['sys_n']}) | "
            f"baseline P@5={base_p5:.3f} ({s['base_ok']}/{s['base_n']})"
        )
    lines.append(f"\nHead-to-head (system vs baseline): wins={wins}, ties={ties}, losses={losses}")
    return "\n".join(lines)


def main() -> None:
    """CLI entry point for scoring a review sheet."""
    parser = argparse.ArgumentParser(description="Score a completed blind review sheet.")
    parser.add_argument("--sheet", default=str(DEFAULT_SHEET), help="Path to review_sheet.csv")
    parser.add_argument("--key", default=str(DEFAULT_KEY), help="Path to answer_key.csv")
    args = parser.parse_args()
    print(score_sheet(Path(args.sheet), Path(args.key)))


if __name__ == "__main__":
    main()
