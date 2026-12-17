"""Build a 100-film blind review sheet (system vs popularity baseline) in docs/review/."""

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
EXCLUDED_PATH = OUT_DIR / "excluded_films.csv"

SEED = 42
PER_GROUP = 20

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


def pick_stratified_20(group_df: pd.DataFrame, rng: random.Random) -> list[int]:
    """Pick 20 tmdb_ids spread across vote_count terciles and audience tiers."""
    if len(group_df) <= PER_GROUP:
        ids = group_df["tmdb_id"].astype(int).tolist()
        rng.shuffle(ids)
        return ids

    df_sorted = group_df.sort_values("vote_count").reset_index(drop=True)
    n = len(df_sorted)
    terciles = [
        df_sorted.iloc[: n // 3],
        df_sorted.iloc[n // 3 : (2 * n) // 3],
        df_sorted.iloc[(2 * n) // 3 :],
    ]
    quotas = [7, 7, 6]
    chosen: list[int] = []

    for sub, quota in zip(terciles, quotas):
        # Spread across audience values inside each tercile
        aud_buckets: dict[str, list[int]] = {}
        for _, row in sub.iterrows():
            aud_buckets.setdefault(str(row["audience"]), []).append(int(row["tmdb_id"]))
        for lst in aud_buckets.values():
            rng.shuffle(lst)

        picked_here: list[int] = []
        aud_keys = list(aud_buckets.keys())
        rng.shuffle(aud_keys)
        while len(picked_here) < quota and any(aud_buckets.values()):
            for k in aud_keys:
                if aud_buckets[k] and len(picked_here) < quota:
                    picked_here.append(aud_buckets[k].pop())
        chosen.extend(picked_here)

    rng.shuffle(chosen)
    return chosen


def main() -> None:
    """Sample 100 films round-robin and write blind review_sheet.csv and answer_key.csv."""
    rng = random.Random(SEED)
    df = pd.read_csv(CLEAN_PATH)
    _, _, _, records, _ = load_catalog()
    rec_by_id = {r["tmdb_id"]: r for r in records}

    # Check which films are limited_data or trigger fallback
    excluded_rows: list[dict] = []
    eligible_ids: set[int] = set()

    print("Checking eligibility (excluding limited_data or fallback queries)...")
    for _, row in df.iterrows():
        tid = int(row["tmdb_id"])
        r_meta = rec_by_id[tid]
        is_limited = r_meta["missing_keywords"] or r_meta["low_votes"]
        if is_limited:
            excluded_rows.append(
                {
                    "tmdb_id": tid,
                    "title": row["title"],
                    "original_language": row["original_language"],
                    "reason": "limited_data",
                }
            )
            continue
        sys_recs, _, _ = recommend(tid, n=5)
        if any(x.get("fallback") for x in sys_recs) or len(sys_recs) < 5:
            excluded_rows.append(
                {
                    "tmdb_id": tid,
                    "title": row["title"],
                    "original_language": row["original_language"],
                    "reason": "fallback_or_short",
                }
            )
            continue
        eligible_ids.add(tid)

    eligible_df = df[df["tmdb_id"].isin(eligible_ids)].copy()
    eligible_df["group"] = eligible_df["original_language"].map(assign_group)

    group_picks: dict[str, list[int]] = {}
    for group_name, _ in GROUPS:
        sub = eligible_df[eligible_df["group"] == group_name]
        group_picks[group_name] = pick_stratified_20(sub, rng)
        print(f"  {group_name}: eligible={len(sub)}, picked={len(group_picks[group_name])}")

    # Round-robin order across the 5 groups
    ordered_ids: list[tuple[int, str]] = []
    for idx in range(PER_GROUP):
        for group_name, _ in GROUPS:
            if idx < len(group_picks[group_name]):
                ordered_ids.append((group_picks[group_name][idx], group_name))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(excluded_rows).to_csv(EXCLUDED_PATH, index=False, encoding="utf-8")

    sheet_cols = [
        "row", "film", "know_it",
        "X1", "X2", "X3", "X4", "X5", "x1_ok", "x2_ok", "x3_ok", "x4_ok", "x5_ok",
        "Y1", "Y2", "Y3", "Y4", "Y5", "y1_ok", "y2_ok", "y3_ok", "y4_ok", "y5_ok",
        "better", "notes",
    ]
    key_cols = ["row", "tmdb_id", "film", "language_group", "X_is", "Y_is"]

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
            base_top5 = [fmt_film(x) for x in popular_baseline(tid, n=5)]

            if rng.random() < 0.5:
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

    print(f"Saved {len(ordered_ids)} rows to {SHEET_PATH} and {KEY_PATH}")
    print(f"Saved {len(excluded_rows)} excluded films to {EXCLUDED_PATH}")


if __name__ == "__main__":
    main()
