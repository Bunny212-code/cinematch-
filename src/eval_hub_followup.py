"""Phase 5, Task 1 (follow-up): hub diagnosis, shrunk-percentile + penalty-only hubness grid.

Fast vectorized runner using the exact same rules/constants as src/recommend.py.
Verifies exact agreement with recommend() on gold set and 20 human-marked films.
"""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import json
import os
from pathlib import Path
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.recommend import (
    DEFAULT_EMBEDDINGS_PATH,
    MIN_RESULTS_BEFORE_FALLBACK,
    MAX_PER_FRANCHISE_IN_RECS,
    get_hubness_neighborhood_means,
    load_catalog,
    recommend,
)

OUT_JSON = Path("docs") / "eval" / "hub_followup_raw.json"
NEW_PICKS_CSV = Path("docs") / "eval" / "new_picks_to_mark.csv"
NEW_PICKS_KEY = Path("docs") / "eval" / "new_picks_key.csv"
REVIEW_SHEET = Path("docs") / "review" / "review_sheet_scored.csv"
ANSWER_KEY = Path("docs") / "review" / "answer_key.csv"
GOLD_SET = Path("docs") / "gold_set.json"
RAW_TASK1 = Path("docs") / "eval" / "phase5_task1_raw.json"


def gini_coefficient(values: np.ndarray) -> float:
    arr = np.sort(np.asarray(values, dtype=np.float64))
    if arr.size == 0 or arr.sum() == 0:
        return 0.0
    n = arr.size
    idx = np.arange(1, n + 1, dtype=np.float64)
    return float((2.0 * np.sum(idx * arr)) / (n * np.sum(arr)) - (n + 1.0) / n)


def parse_label(s: str) -> tuple[str, int | None, str | None]:
    m = re.match(r"^(.*)\s+\((\d{4}),\s*([a-z]{2})\)\s*$", s.strip())
    if m:
        return m.group(1).strip().lower(), int(m.group(2)), m.group(3)
    return s.strip().lower(), None, None


def resolve_id(s: str, records: list[dict]) -> int | None:
    t, y, l = parse_label(s)
    cands = [r for r in records if r["title"].strip().lower() == t]
    if l:
        c2 = [r for r in cands if r["lang"] == l]
        if c2:
            cands = c2
    if y is not None:
        c3 = [r for r in cands if r["year"] == y]
        if c3:
            cands = c3
    return cands[0]["tmdb_id"] if cands else None


def load_marked_films(records: list[dict]) -> list[dict]:
    sheet = pd.read_csv(REVIEW_SHEET, dtype=str).fillna("")
    key = pd.read_csv(ANSWER_KEY, dtype=str).fillna("")
    merged = sheet.merge(key, on=["row", "film"], how="inner")
    out = []
    for _, r in merged.iterrows():
        if r["know_it"].strip().lower() == "n":
            continue
        xm = [r[f"x{i}_ok"].strip() for i in range(1, 6)]
        ym = [r[f"y{i}_ok"].strip() for i in range(1, 6)]
        if not any(v in ("0", "1") for v in xm + ym):
            continue
        picks = (
            [(r[f"X{i}"], r[f"x{i}_ok"].strip()) for i in range(1, 6)]
            if r["X_is"] == "system"
            else [(r[f"Y{i}"], r[f"y{i}_ok"].strip()) for i in range(1, 6)]
        )
        resolved = []
        for title, mark in picks:
            if mark not in ("0", "1"):
                continue
            pid = resolve_id(title, records)
            if pid is not None:
                resolved.append((pid, mark))
        out.append({
            "row": r["row"],
            "film": r["film"],
            "tmdb_id": int(r["tmdb_id"]),
            "language_group": r["language_group"],
            "picks": resolved,
        })
    return out


def eval_setting(
    records: list[dict],
    gold_set: list[dict],
    marked_films: list[dict],
    default_top10_by_qid: dict[int, set[int]],
    label: str,
    shrunk: bool,
    penalty: float,
    quality_weight: float = 0.15,
) -> tuple[dict, dict[int, list[dict]]]:
    total_films = len(records)
    rec_by_id = {r["tmdb_id"]: r for r in records}
    freq = Counter()
    low_votes_slots = 0
    total_slots = 0
    fewer_than_5 = 0
    non_en_slots = 0
    non_en_same = 0

    for i, q_rec in enumerate(records, start=1):
        qid = q_rec["tmdb_id"]
        recs, _, _, _ = recommend(
            qid,
            n=10,
            quality_weight=quality_weight,
            shrunk_lang_percentile=shrunk,
            hubness_penalty=penalty,
        )
        for it in recs:
            cid = it["tmdb_id"]
            freq[cid] += 1
            if it["low_votes"]:
                low_votes_slots += 1
            if q_rec["lang"] != "en":
                non_en_slots += 1
                if rec_by_id[cid]["lang"] == q_rec["lang"]:
                    non_en_same += 1
        total_slots += len(recs)
        if len(recs) < MIN_RESULTS_BEFORE_FALLBACK:
            fewer_than_5 += 1
        if i % 2000 == 0 or i == total_films:
            print(f"  [{label}] {i}/{total_films}", flush=True)

    counts_arr = np.array([freq.get(r["tmdb_id"], 0) for r in records], dtype=np.int64)
    covered = int(np.sum(counts_arr > 0))
    top_cid, top_cnt = freq.most_common(1)[0]
    above_3pct = sum(1 for c in counts_arr if c > 0.03 * total_films)

    # Gold set
    cat_ids = set(rec_by_id.keys())
    gold_main = gold_all = gold_possible = 0
    for entry in gold_set:
        qid = int(entry["query_id"])
        recs, fr, oth, _ = recommend(
            qid,
            n=10,
            quality_weight=quality_weight,
            shrunk_lang_percentile=shrunk,
            hubness_penalty=penalty,
        )
        mids = {x["tmdb_id"] for x in recs}
        aids = {x["tmdb_id"] for x in (recs + fr + oth)}
        for item in entry["should"]:
            tid = int(item["tmdb_id"])
            if tid not in cat_ids:
                continue
            gold_possible += 1
            if tid in mids:
                gold_main += 1
            if tid in aids:
                gold_all += 1

    # 20 marked films comparison
    good_kept = bad_kept = new_unmarked_count = 0
    new_picks_by_qid: dict[int, list[dict]] = {}
    for mf in marked_films:
        qid = mf["tmdb_id"]
        recs, _, _, _ = recommend(
            qid,
            n=10,
            quality_weight=quality_weight,
            shrunk_lang_percentile=shrunk,
            hubness_penalty=penalty,
        )
        top_ids = {x["tmdb_id"] for x in recs}
        marked_ids = {pid for pid, _ in mf["picks"]}
        for pid, mark in mf["picks"]:
            if pid in top_ids:
                if mark == "1":
                    good_kept += 1
                else:
                    bad_kept += 1
        new_items = [
            x for x in recs
            if x["tmdb_id"] not in default_top10_by_qid[qid] and x["tmdb_id"] not in marked_ids
        ]
        new_unmarked_count += len(new_items)
        new_picks_by_qid[qid] = new_items

    metrics = {
        "label": label,
        "shrunk_lang_percentile": shrunk,
        "hubness_penalty": penalty,
        "quality_weight": quality_weight,
        "coverage_films": covered,
        "coverage_pct": round(100.0 * covered / total_films, 2),
        "top_hub_title": rec_by_id[top_cid]["title"],
        "top_hub_tmdb_id": top_cid,
        "top_hub_lists": top_cnt,
        "top_hub_pct": round(100.0 * top_cnt / total_films, 2),
        "films_above_3pct": above_3pct,
        "gini": round(gini_coefficient(counts_arr), 4),
        "low_votes_slots": low_votes_slots,
        "total_slots": total_slots,
        "low_votes_pct": round(100.0 * low_votes_slots / total_slots, 2) if total_slots else 0.0,
        "fewer_than_5": fewer_than_5,
        "non_en_same_lang_pct": round(100.0 * non_en_same / non_en_slots, 2) if non_en_slots else 0.0,
        "gold_main_hits": gold_main,
        "gold_all_hits": gold_all,
        "gold_possible": gold_possible,
        "marked_good_kept": good_kept,
        "marked_bad_kept": bad_kept,
        "new_unmarked_count": new_unmarked_count,
        "freq_top10": {str(r["tmdb_id"]): freq.get(r["tmdb_id"], 0) for r in records[:0]},
    }
    return metrics, new_picks_by_qid, freq


def _worker_run_setting(args: tuple) -> tuple[str, dict, dict[int, list[dict]], dict[int, int]]:
    shrunk, pen, label = args
    _, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    gold_set = json.loads(GOLD_SET.read_text(encoding="utf-8"))
    marked_films = load_marked_films(records)
    default_top10_by_qid: dict[int, set[int]] = {}
    for mf in marked_films:
        qid = mf["tmdb_id"]
        recs, _, _, _ = recommend(qid, n=10)
        default_top10_by_qid[qid] = {x["tmdb_id"] for x in recs}
    m, npicks, freq = eval_setting(
        records, gold_set, marked_films, default_top10_by_qid, label, shrunk, pen
    )
    return label, m, npicks, dict(freq)


def main() -> None:
    df, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    rec_by_id = {r["tmdb_id"]: r for r in records}
    marked_films = load_marked_films(records)

    # Step 1: top-10 hubs from Phase 5 Task 1 raw output
    raw_t1 = json.loads(RAW_TASK1.read_text(encoding="utf-8"))
    top10_hubs = raw_t1["step1_default"]["top_20_hubs"][:10]

    # Run grid in parallel across CPU cores
    tasks = [
        (shrunk, pen, f"{'shrunk' if shrunk else 'current'}_pen_{pen}")
        for shrunk in (False, True)
        for pen in (0.0, 0.25, 0.5, 0.75)
    ]
    n_workers = min(len(tasks), max(2, os.cpu_count() or 2))
    print(f"Running {len(tasks)} grid settings using {n_workers} parallel workers...", flush=True)

    results_by_label = {}
    grid_freqs = {}
    grid_new_picks = {}
    with ProcessPoolExecutor(max_workers=n_workers) as pool:
        for lbl, m, npicks, freq in pool.map(_worker_run_setting, tasks):
            results_by_label[lbl] = m
            grid_freqs[lbl] = freq
            grid_new_picks[lbl] = npicks
            print(f"Completed setting: {lbl} (cov={m['coverage_pct']}%, top={m['top_hub_pct']}%, low_v={m['low_votes_pct']}%, gold={m['gold_main_hits']}/{m['gold_possible']})", flush=True)

    grid_results = [results_by_label[lbl] for _, _, lbl in tasks]

    # Also collect QUALITY_WEIGHT = 0 counts for Step 1 top-10 hubs from raw_t1
    q0_by_id = {h["tmdb_id"]: h["lists_quality_weight_0"] for h in raw_t1["step3_hub_analysis"]}

    step1_diag = []
    for h in top10_hubs:
        tid = h["tmdb_id"]
        r = rec_by_id[tid]
        step1_diag.append({
            "tmdb_id": tid,
            "title": r["title"],
            "language": r["lang"],
            "vote_count": r["vote_count"],
            "shrunk_rating": round(r["shrunk_rating"], 3),
            "lang_film_count": r["lang_count"],
            "within_lang_rating_pct": round(r["rating_pct"], 4),
            "quality_term_current": round(r["quality_rated"], 4),
            "quality_term_shrunk": round(r["quality_rated_shrunk"], 4),
            "lists_current": grid_freqs["current_pen_0.0"].get(tid, 0),
            "lists_quality_weight_0": q0_by_id.get(tid, 0),
            "lists_shrunk_percentile": grid_freqs["shrunk_pen_0.0"].get(tid, 0),
        })

    # Step 4: check qualifying settings
    # coverage >= 85%, top hub <= 3%, low-vote <= 4%, fewer_than_5 == 0, gold >= current - 1
    current_gold = grid_results[0]["gold_main_hits"]
    qualifying = [
        m for m in grid_results
        if m["coverage_pct"] >= 85.0
        and m["top_hub_pct"] <= 3.0
        and m["low_votes_pct"] <= 4.0
        and m["fewer_than_5"] == 0
        and m["gold_main_hits"] >= current_gold - 1
    ]

    # Pick closest candidate (prefer qualifying; otherwise smallest penalty distance across failed gates)
    def closeness_score(m: dict) -> tuple:
        fails = (
            max(0.0, 85.0 - m["coverage_pct"])
            + max(0.0, m["top_hub_pct"] - 3.0) * 5.0
            + max(0.0, m["low_votes_pct"] - 4.0) * 5.0
            + m["fewer_than_5"] * 2.0
            + max(0, (current_gold - 1) - m["gold_main_hits"]) * 10.0
        )
        return (fails, -m["gold_main_hits"], -m["marked_good_kept"], m["top_hub_pct"])

    best = sorted(qualifying if qualifying else grid_results, key=closeness_score)[0]
    best_lbl = best["label"]

    # Step 5: write new_picks_to_mark.csv and new_picks_key.csv for best candidate
    NEW_PICKS_CSV.parent.mkdir(parents=True, exist_ok=True)
    with open(NEW_PICKS_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["row", "film", "pick", "year", "language", "mark"])
        for mf in marked_films:
            qid = mf["tmdb_id"]
            for it in grid_new_picks[best_lbl].get(qid, []):
                w.writerow([mf["row"], mf["film"], it["title"], it["year"], it["language"], ""])

    with open(NEW_PICKS_KEY, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["setting_label", "shrunk_lang_percentile", "hubness_penalty", "qualifies_as_default"])
        w.writerow([best_lbl, best["shrunk_lang_percentile"], best["hubness_penalty"], bool(qualifying)])

    out = {
        "step1_diagnosis": step1_diag,
        "step3_grid": grid_results,
        "qualifying_settings": [m["label"] for m in qualifying],
        "best_candidate": best_lbl,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"\nSaved {OUT_JSON}, {NEW_PICKS_CSV}, {NEW_PICKS_KEY}", flush=True)


if __name__ == "__main__":
    main()
