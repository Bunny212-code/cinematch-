"""Build a 100-film blind review sheet (system vs same-language baseline) in docs/review/."""

from collections import Counter
import csv
from pathlib import Path
import random
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.baseline import popular_baseline
from src.recommend import CLEAN_PATH, load_catalog, recommend

OUT_DIR = Path("docs") / "review"
SHEET_PATH = OUT_DIR / "review_sheet.csv"
KEY_PATH = OUT_DIR / "answer_key.csv"
OLD_KEY_PATH = OUT_DIR / "old2" / "answer_key.csv"
EXCLUDED_PATH = OUT_DIR / "excluded_films.csv"

SAMPLE_SEED = 42
XY_SEED = 43
PER_GROUP = 20
MAX_MATURE_EXPLICIT = 6

GROUPS: list[tuple[str, set[str] | None]] = [
    ("English", {"en"}),
    ("Hindi", {"hi"}),
    ("South_Indian", {"te", "ta", "ml", "kn"}),
    ("East_SE_Asian", {"ko", "ja", "zh", "th"}),
    ("Other", None),
]


def assign_group(lang: str) -> str:
    """Map an ISO language code to one of the 5 balanced review groups."""
    for name, langs in GROUPS:
        if langs is not None and lang in langs:
            return name
    return "Other"


def fmt_film(item: dict) -> str:
    """Format a film as 'Title (YYYY, lang)' without scores or reasons."""
    lang = item.get("language") or item.get("lang")
    return f"{item['title']} ({item['year']}, {lang})"


def get_tercile_map(group_df: pd.DataFrame) -> dict[int, int]:
    """Map each tmdb_id in a group to its popularity tercile (0, 1, or 2)."""
    df_sorted = group_df.sort_values("vote_count").reset_index(drop=True)
    n = len(df_sorted)
    t_map: dict[int, int] = {}
    for pos, row in df_sorted.iterrows():
        if pos < n // 3:
            t_map[int(row["tmdb_id"])] = 0
        elif pos < (2 * n) // 3:
            t_map[int(row["tmdb_id"])] = 1
        else:
            t_map[int(row["tmdb_id"])] = 2
    return t_map


def main() -> None:
    """Regenerate the 100-row blind sheet keeping <=6 mature/explicit and seed 43 for X/Y."""
    sample_rng = random.Random(SAMPLE_SEED)
    xy_rng = random.Random(XY_SEED)

    df = pd.read_csv(CLEAN_PATH)
    _, _, _, records, _ = load_catalog()
    rec_by_id = {r["tmdb_id"]: r for r in records}

    # Load excluded_films.csv if present, otherwise recompute eligibility
    if EXCLUDED_PATH.exists():
        excluded_ids = set(pd.read_csv(EXCLUDED_PATH)["tmdb_id"].astype(int))
        eligible_df = df[~df["tmdb_id"].isin(excluded_ids)].copy()
    else:
        eligible_ids: set[int] = set()
        for _, row in df.iterrows():
            tid = int(row["tmdb_id"])
            r_meta = rec_by_id[tid]
            if r_meta["missing_keywords"] or r_meta["low_votes"]:
                continue
            sys_recs, _, _ = recommend(tid, n=5)
            if any(x.get("fallback") for x in sys_recs) or len(sys_recs) < 5:
                continue
            eligible_ids.add(tid)
        eligible_df = df[df["tmdb_id"].isin(eligible_ids)].copy()

    eligible_df["group"] = eligible_df["original_language"].map(assign_group)

    # Start from the previous 100 films in docs/review/old/answer_key.csv
    old_key = pd.read_csv(OLD_KEY_PATH)
    ordered_ids: list[tuple[int, str]] = [
        (int(r["tmdb_id"]), str(r["language_group"])) for _, r in old_key.iterrows()
    ]
    used_ids = {tid for tid, _ in ordered_ids}

    # Check how many are mature or explicit
    me_positions = [
        idx
        for idx, (tid, _) in enumerate(ordered_ids)
        if rec_by_id[tid]["audience"] in ("mature", "explicit")
    ]
    print(f"Previous sample mature/explicit count: {len(me_positions)}")

    if len(me_positions) > MAX_MATURE_EXPLICIT:
        keep_me = set(sample_rng.sample(me_positions, MAX_MATURE_EXPLICIT))
        to_replace = [idx for idx in me_positions if idx not in keep_me]

        tercile_by_group = {
            g: get_tercile_map(eligible_df[eligible_df["group"] == g])
            for g, _ in GROUPS
        }

        for idx in to_replace:
            old_tid, gname = ordered_ids[idx]
            target_tercile = tercile_by_group[gname][old_tid]
            pool_df = eligible_df[
                (eligible_df["group"] == gname)
                & (~eligible_df["tmdb_id"].isin(used_ids))
                & (eligible_df["audience"].isin(["general", "family"]))
            ]
            same_tercile_ids = [
                int(tid)
                for tid in pool_df["tmdb_id"].astype(int)
                if tercile_by_group[gname].get(tid) == target_tercile
            ]
            candidates = same_tercile_ids if same_tercile_ids else pool_df["tmdb_id"].astype(int).tolist()
            new_tid = sample_rng.choice(candidates)
            used_ids.add(new_tid)
            ordered_ids[idx] = (new_tid, gname)
            print(
                f"  Replaced row {idx + 1} ({gname}, tercile={target_tercile}): "
                f"[{old_tid}] {rec_by_id[old_tid]['title']} -> "
                f"[{new_tid}] {rec_by_id[new_tid]['title']} ({rec_by_id[new_tid]['audience']})"
            )

    sheet_cols = [
        "row", "film", "know_it",
        "X1", "X2", "X3", "X4", "X5", "x1_ok", "x2_ok", "x3_ok", "x4_ok", "x5_ok",
        "Y1", "Y2", "Y3", "Y4", "Y5", "y1_ok", "y2_ok", "y3_ok", "y4_ok", "y5_ok",
        "better", "notes",
    ]
    key_cols = ["row", "tmdb_id", "film", "language_group", "X_is", "Y_is"]

    baseline_list_counts: Counter = Counter()
    fill_in_rows = 0

    with SHEET_PATH.open("w", newline="", encoding="utf-8") as sf, KEY_PATH.open(
        "w", newline="", encoding="utf-8"
    ) as kf:
        sw = csv.DictWriter(sf, fieldnames=sheet_cols)
        kw = csv.DictWriter(kf, fieldnames=key_cols)
        sw.writeheader()
        kw.writeheader()

        for row_num, (tid, gname) in enumerate(ordered_ids, start=1):
            q_rec = rec_by_id[tid]
            film_str = fmt_film(q_rec)
            sys_top5 = [fmt_film(x) for x in recommend(tid, n=5)[0]]
            base_raw = popular_baseline(tid, n=5)
            base_top5 = [fmt_film(x) for x in base_raw]

            baseline_list_counts[tuple(base_top5)] += 1
            if any(x.get("fill_in") for x in base_raw):
                fill_in_rows += 1

            if xy_rng.random() < 0.5:
                x_list, y_list = sys_top5, base_top5
                x_is, y_is = "system", "baseline"
            else:
                x_list, y_list = base_top5, sys_top5
                x_is, y_is = "baseline", "system"

            sw.writerow(
                {
                    "row": row_num,
                    "film": film_str,
                    "know_it": "",
                    "X1": x_list[0], "X2": x_list[1], "X3": x_list[2], "X4": x_list[3], "X5": x_list[4],
                    "x1_ok": "", "x2_ok": "", "x3_ok": "", "x4_ok": "", "x5_ok": "",
                    "Y1": y_list[0], "Y2": y_list[1], "Y3": y_list[2], "Y4": y_list[3], "Y5": y_list[4],
                    "y1_ok": "", "y2_ok": "", "y3_ok": "", "y4_ok": "", "y5_ok": "",
                    "better": "",
                    "notes": "",
                }
            )
            kw.writerow(
                {
                    "row": row_num,
                    "tmdb_id": tid,
                    "film": film_str,
                    "language_group": gname,
                    "X_is": x_is,
                    "Y_is": y_is,
                }
            )

    print(f"\nSaved {len(ordered_ids)} rows to {SHEET_PATH} and {KEY_PATH}")
    print("\n=== STEP 3: BLINDNESS CHECK ===")
    print(f"Distinct baseline lists (out of 100): {len(baseline_list_counts)}")
    repeated = [(lst, cnt) for lst, cnt in baseline_list_counts.most_common() if cnt > 3]
    print(f"Baseline lists appearing > 3 times:   {len(repeated)}")
    for lst, cnt in repeated:
        print(f"  count={cnt}: {' | '.join(lst)}")
    print(f"Rows where baseline used fill-in rule: {fill_in_rows}")


if __name__ == "__main__":
    main()
