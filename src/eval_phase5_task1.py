"""Phase 5, Task 1: offline label-free, human-marked, hub-film, and HUBNESS_FIX evaluation.

Saves raw JSON output to docs/eval/phase5_task1_raw.json.
Does not modify recommender defaults, data files, snapshots, or human marks.
"""

from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.evaluate import evaluate_recommender
from src.recommend import (
    DEFAULT_EMBEDDINGS_PATH,
    MAX_PER_FRANCHISE_IN_RECS,
    load_catalog,
    recommend,
)

OUT_JSON = Path("docs") / "eval" / "phase5_task1_raw.json"
REVIEW_SHEET = Path("docs") / "review" / "review_sheet_scored.csv"
ANSWER_KEY = Path("docs") / "review" / "answer_key.csv"
GOLD_SET = Path("docs") / "gold_set.json"
BOOT_ITERS = 10000
BOOT_SEED = 42


def gini_coefficient(values: np.ndarray) -> float:
    """Compute Gini coefficient for a non-negative 1D array."""
    arr = np.sort(np.asarray(values, dtype=np.float64))
    if arr.size == 0 or arr.sum() == 0:
        return 0.0
    n = arr.size
    idx = np.arange(1, n + 1, dtype=np.float64)
    return float((2.0 * np.sum(idx * arr)) / (n * np.sum(arr)) - (n + 1.0) / n)


def bootstrap_ratio_ci(
    pairs: list[tuple[int, int]], iters: int = BOOT_ITERS, seed: int = BOOT_SEED
) -> tuple[float, float, float]:
    """Bootstrap 95% CI over query clusters of (hits, total)."""
    if not pairs:
        return 0.0, 0.0, 0.0
    tot_h = sum(h for h, _ in pairs)
    tot_n = sum(n for _, n in pairs)
    point = tot_h / tot_n if tot_n else 0.0
    rng = random.Random(seed)
    m = len(pairs)
    samples = []
    for _ in range(iters):
        sh = sn = 0
        for _ in range(m):
            h, n = pairs[rng.randrange(m)]
            sh += h
            sn += n
        samples.append(sh / sn if sn else 0.0)
    samples.sort()
    lo = samples[int(0.025 * iters)]
    hi = samples[int(0.975 * iters)]
    return point, lo, hi


def bootstrap_diff_ci(
    paired: list[tuple[tuple[int, int], tuple[int, int]]],
    iters: int = BOOT_ITERS,
    seed: int = BOOT_SEED,
) -> tuple[float, float, float]:
    """Bootstrap 95% CI of (sys_P@5 - base_P@5) paired by film."""
    if not paired:
        return 0.0, 0.0, 0.0
    sys_h = sum(a[0] for a, _ in paired)
    sys_n = sum(a[1] for a, _ in paired)
    base_h = sum(b[0] for _, b in paired)
    base_n = sum(b[1] for _, b in paired)
    point = (sys_h / sys_n if sys_n else 0.0) - (base_h / base_n if base_n else 0.0)
    rng = random.Random(seed)
    m = len(paired)
    samples = []
    for _ in range(iters):
        sh = sn = bh = bn = 0
        for _ in range(m):
            (ah, an), (ch, cn) = paired[rng.randrange(m)]
            sh += ah
            sn += an
            bh += ch
            bn += cn
        sp = sh / sn if sn else 0.0
        bp = bh / bn if bn else 0.0
        samples.append(sp - bp)
    samples.sort()
    return point, samples[int(0.025 * iters)], samples[int(0.975 * iters)]


def run_catalog_eval(records: list[dict], rec_by_id: dict[int, dict], label: str, **kwargs) -> tuple[dict, Counter, dict]:
    """Run recommend() across all 5,251 films and compute all Step 1 metrics + hub tracking."""
    total_films = len(records)
    freq = Counter()
    hub_q_langs: dict[int, Counter] = defaultdict(Counter)
    hub_q_genres: dict[int, Counter] = defaultdict(Counter)

    self_rec = 0
    aud_mismatch = 0
    dup_ids = 0
    franchise_viol = 0
    weak_meta = 0
    low_votes_slots = 0
    total_rec_slots = 0
    fewer_than_5 = 0

    genre_div_sum = 0.0
    lang_div_sum = 0.0
    non_en_slots = 0
    non_en_same_lang = 0
    rec_lang_counts = Counter()
    cat_lang_counts = Counter(r["lang"] for r in records)

    print(f"[{label}] Evaluating {total_films} films...")
    for i, q_rec in enumerate(records, start=1):
        q_id = q_rec["tmdb_id"]
        q_aud = q_rec["audience"]
        q_lang = q_rec["lang"]
        q_genres = q_rec["genres_set"]

        recs, franchise, other, _ = recommend(q_id, n=10, **kwargs)
        all_items = recs + franchise + other

        if any(it["tmdb_id"] == q_id for it in all_items):
            self_rec += 1
        for lst in (recs, franchise, other):
            ids = [it["tmdb_id"] for it in lst]
            if len(ids) != len(set(ids)):
                dup_ids += 1
        f_counts = Counter(rec_by_id[it["tmdb_id"]]["franchise_key"] for it in recs)
        if any(cnt > MAX_PER_FRANCHISE_IN_RECS for cnt in f_counts.values()):
            franchise_viol += 1

        list_genres = set()
        list_langs = set()
        for it in recs:
            cid = it["tmdb_id"]
            c_rec = rec_by_id[cid]
            freq[cid] += 1
            hub_q_langs[cid][q_lang] += 1
            for g in q_genres:
                hub_q_genres[cid][g] += 1

            c_aud = it["audience"]
            if q_aud == "family" and c_aud in ("mature", "explicit"):
                aud_mismatch += 1
            elif q_aud in ("mature", "explicit") and c_aud == "family":
                aud_mismatch += 1
            if c_rec["missing_keywords"] and c_rec["short_overview"]:
                weak_meta += 1

            list_genres.update(c_rec["genres_set"])
            list_langs.add(c_rec["lang"])
            rec_lang_counts[c_rec["lang"]] += 1
            if q_lang != "en":
                non_en_slots += 1
                if c_rec["lang"] == q_lang:
                    non_en_same_lang += 1

        total_rec_slots += len(recs)
        low_votes_slots += sum(1 for it in recs if it["low_votes"])
        if len(recs) < 5:
            fewer_than_5 += 1
        genre_div_sum += len(list_genres)
        lang_div_sum += len(list_langs)

        if i % 1000 == 0 or i == total_films:
            print(f"  [{label}] {i}/{total_films}")

    counts_arr = np.array([freq.get(r["tmdb_id"], 0) for r in records], dtype=np.int64)
    covered = int(np.sum(counts_arr > 0))
    coverage_pct = 100.0 * covered / total_films

    never_by_lang = {}
    for lang, total_l in sorted(cat_lang_counts.items()):
        never_l = sum(1 for r in records if r["lang"] == lang and freq.get(r["tmdb_id"], 0) == 0)
        never_by_lang[lang] = {
            "never_recommended": never_l,
            "catalog_count": total_l,
            "never_pct": round(100.0 * never_l / total_l, 2),
        }

    lang_mix = {}
    for lang in sorted(cat_lang_counts.keys(), key=lambda x: (-cat_lang_counts[x], x)):
        lang_mix[lang] = {
            "catalog_pct": round(100.0 * cat_lang_counts[lang] / total_films, 2),
            "rec_pct": round(100.0 * rec_lang_counts.get(lang, 0) / total_rec_slots, 2) if total_rec_slots else 0.0,
            "rec_slots": rec_lang_counts.get(lang, 0),
        }

    top_20 = []
    for cid, cnt in freq.most_common(20):
        rec = rec_by_id[cid]
        top_20.append({
            "tmdb_id": cid,
            "title": rec["title"],
            "language": rec["lang"],
            "genres": sorted(rec["genres_set"]),
            "lists": cnt,
            "lists_pct": round(100.0 * cnt / total_films, 2),
        })

    metrics = {
        "label": label,
        "metric_type": "label-free",
        "total_films": total_films,
        "covered_films": covered,
        "coverage_pct": round(coverage_pct, 2),
        "gini": round(gini_coefficient(counts_arr), 4),
        "avg_distinct_genres_per_list": round(genre_div_sum / total_films, 2),
        "avg_distinct_languages_per_list": round(lang_div_sum / total_films, 2),
        "low_votes_slots": low_votes_slots,
        "total_rec_slots": total_rec_slots,
        "low_votes_pct": round(100.0 * low_votes_slots / total_rec_slots, 2) if total_rec_slots else 0.0,
        "non_en_same_lang_pct": round(100.0 * non_en_same_lang / non_en_slots, 2) if non_en_slots else 0.0,
        "non_en_slots": non_en_slots,
        "non_en_same_lang_slots": non_en_same_lang,
        "avg_list_length": round(total_rec_slots / total_films, 2),
        "fewer_than_5": fewer_than_5,
        "check_all": {
            "self_recommendations": self_rec,
            "audience_mismatches": aud_mismatch,
            "duplicate_ids": dup_ids,
            "franchise_cap_violations": franchise_viol,
            "weak_metadata_violations": weak_meta,
            "total_violations": self_rec + aud_mismatch + dup_ids + franchise_viol + weak_meta,
        },
        "never_by_language": never_by_lang,
        "language_mix": lang_mix,
        "top_20_hubs": top_20,
    }
    return metrics, freq, {"q_langs": hub_q_langs, "q_genres": hub_q_genres}


def eval_human_marked(records: list[dict]) -> tuple[dict, dict]:
    """Step 2: human-marked P@5 with 95% bootstrap CIs + gold-set hits with CI."""
    sheet = pd.read_csv(REVIEW_SHEET, dtype=str).fillna("")
    key = pd.read_csv(ANSWER_KEY, dtype=str).fillna("")
    merged = sheet.merge(key, on=["row", "film"], how="inner")

    by_title_id = {}
    for r in records:
        by_title_id.setdefault(r["title"].strip().lower(), []).append(r["tmdb_id"])

    by_group_sys: dict[str, list[tuple[int, int]]] = defaultdict(list)
    by_group_base: dict[str, list[tuple[int, int]]] = defaultdict(list)
    by_group_paired: dict[str, list[tuple[tuple[int, int], tuple[int, int]]]] = defaultdict(list)
    marked_system_picks: list[dict] = []
    labelled_queries = 0

    for _, r in merged.iterrows():
        if r["know_it"].strip().lower() == "n":
            continue
        x_marks = [r[f"x{i}_ok"].strip() for i in range(1, 6)]
        y_marks = [r[f"y{i}_ok"].strip() for i in range(1, 6)]
        x_valid = [int(v) for v in x_marks if v in ("0", "1")]
        y_valid = [int(v) for v in y_marks if v in ("0", "1")]
        if not x_valid and not y_valid:
            continue

        labelled_queries += 1
        g = r["language_group"]
        x_is = r["X_is"]
        if x_is == "system":
            sys_m, base_m = x_valid, y_valid
            sys_titles = [(r[f"X{i}"], r[f"x{i}_ok"].strip()) for i in range(1, 6)]
        else:
            sys_m, base_m = y_valid, x_valid
            sys_titles = [(r[f"Y{i}"], r[f"y{i}_ok"].strip()) for i in range(1, 6)]

        sp = (sum(sys_m), len(sys_m))
        bp = (sum(base_m), len(base_m))
        for grp in ("ALL", g):
            by_group_sys[grp].append(sp)
            by_group_base[grp].append(bp)
            by_group_paired[grp].append((sp, bp))

        marked_system_picks.append({
            "row": r["row"],
            "film": r["film"],
            "language_group": g,
            "picks": [{"title": t, "mark": m} for t, m in sys_titles if m in ("0", "1")],
        })

    groups_out = {}
    for grp in ["ALL"] + sorted(k for k in by_group_sys if k != "ALL"):
        sp, slo, shi = bootstrap_ratio_ci(by_group_sys[grp])
        bp, blo, bhi = bootstrap_ratio_ci(by_group_base[grp])
        dp, dlo, dhi = bootstrap_diff_ci(by_group_paired[grp])
        groups_out[grp] = {
            "n_films": len(by_group_sys[grp]),
            "sys_ok": sum(h for h, _ in by_group_sys[grp]),
            "sys_n": sum(n for _, n in by_group_sys[grp]),
            "sys_p5": round(sp, 4),
            "sys_ci95": [round(slo, 4), round(shi, 4)],
            "base_ok": sum(h for h, _ in by_group_base[grp]),
            "base_n": sum(n for _, n in by_group_base[grp]),
            "base_p5": round(bp, 4),
            "base_ci95": [round(blo, 4), round(bhi, 4)],
            "diff_p5": round(dp, 4),
            "diff_ci95": [round(dlo, 4), round(dhi, 4)],
        }

    # Gold-set hits with 95% bootstrap CI (by query)
    gold_set = json.loads(GOLD_SET.read_text(encoding="utf-8"))
    cat_ids = {r["tmdb_id"] for r in records}
    gold_main_pairs = []
    gold_all_pairs = []
    for entry in gold_set:
        qid = int(entry["query_id"])
        recs, fr, oth, _ = recommend(qid, n=10)
        main_ids = {x["tmdb_id"] for x in recs}
        all_ids = {x["tmdb_id"] for x in (recs + fr + oth)}
        valid_should = [int(x["tmdb_id"]) for x in entry["should"] if int(x["tmdb_id"]) in cat_ids]
        gold_main_pairs.append((sum(1 for t in valid_should if t in main_ids), len(valid_should)))
        gold_all_pairs.append((sum(1 for t in valid_should if t in all_ids), len(valid_should)))

    gm_p, gm_lo, gm_hi = bootstrap_ratio_ci(gold_main_pairs)
    ga_p, ga_lo, ga_hi = bootstrap_ratio_ci(gold_all_pairs)

    return {
        "metric_type": "human-marked",
        "labelled_queries": labelled_queries,
        "recall_at_k": "not computed (fewer than 30 labelled queries with at least 5 labelled items each)",
        "ndcg": "not computed (fewer than 30 labelled queries with at least 5 labelled items each)",
        "groups": groups_out,
        "gold_set_default": {
            "n_queries": len(gold_set),
            "main_hits": sum(h for h, _ in gold_main_pairs),
            "possible": sum(n for _, n in gold_main_pairs),
            "main_rate": round(gm_p, 4),
            "main_ci95": [round(gm_lo, 4), round(gm_hi, 4)],
            "all_hits": sum(h for h, _ in gold_all_pairs),
            "all_rate": round(ga_p, 4),
            "all_ci95": [round(ga_lo, 4), round(ga_hi, 4)],
        },
    }, {"marked_system_picks": marked_system_picks}


def extract_title_year_lang(label: str) -> tuple[str, int | None, str | None]:
    """Parse 'Title (YYYY, ll)' strings from review sheet."""
    import re
    s = label.strip()
    m = re.match(r"^(.*)\s+\((\d{4}),\s*([a-z]{2})\)\s*$", s)
    if m:
        return m.group(1).strip().lower(), int(m.group(2)), m.group(3)
    if s.endswith(")") and " (" in s:
        base, yr = s.rsplit(" (", 1)
        try:
            return base.strip().lower(), int(yr[:-1]), None
        except ValueError:
            pass
    return s.lower(), None, None


def resolve_film_id(label: str, records: list[dict]) -> int | None:
    title_low, yr, lang = extract_title_year_lang(label)
    cands = [r for r in records if r["title"].strip().lower() == title_low]
    if not cands:
        return None
    if lang:
        l_match = [r for r in cands if r["lang"] == lang]
        if l_match:
            cands = l_match
    if yr is not None:
        yr_match = [r for r in cands if r["year"] == yr]
        if yr_match:
            cands = yr_match
    return cands[0]["tmdb_id"]


def compare_marked_picks_with_hubness(marked_system_picks: list[dict], records: list[dict]) -> dict:
    """For the 20 marked films, measure marked-good kept, marked-bad removed, and new unmarked picks."""
    good_total = 0
    good_kept = 0
    bad_total = 0
    bad_removed = 0
    new_unmarked_by_film = []

    for entry in marked_system_picks:
        qid = resolve_film_id(entry["film"], records)
        if qid is None:
            continue
        recs_hub, _, _, _ = recommend(qid, n=10, hubness_fix=True)
        hub_ids = {x["tmdb_id"] for x in recs_hub}
        hub_titles = [f"{x['title']} ({x['year']})" if x['year'] else x['title'] for x in recs_hub]

        recs_def, _, _, _ = recommend(qid, n=10, hubness_fix=False)
        def_ids = {x["tmdb_id"] for x in recs_def}

        known_marked_ids = set()
        for pk in entry["picks"]:
            pid = resolve_film_id(pk["title"], records)
            if pid is None:
                continue
            known_marked_ids.add(pid)
            if pk["mark"] == "1":
                good_total += 1
                if pid in hub_ids:
                    good_kept += 1
            elif pk["mark"] == "0":
                bad_total += 1
                if pid not in hub_ids:
                    bad_removed += 1

        new_items = [
            f"{x['title']} ({x['year']})" if x["year"] else x["title"]
            for x in recs_hub
            if x["tmdb_id"] not in def_ids and x["tmdb_id"] not in known_marked_ids
        ]
        if new_items:
            new_unmarked_by_film.append({"film": entry["film"], "new_unmarked": new_items})

    return {
        "marked_good_total": good_total,
        "marked_good_kept_in_top10": good_kept,
        "marked_bad_total": bad_total,
        "marked_bad_removed_from_top10": bad_removed,
        "new_unmarked_picks_by_film": new_unmarked_by_film,
    }


def main() -> None:
    df, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    rec_by_id = {r["tmdb_id"]: r for r in records}

    # Step 1: label-free default
    step1_def, freq_def, hub_meta = run_catalog_eval(records, rec_by_id, "default")

    # Step 2: human-marked + gold set
    step2, aux = eval_human_marked(records)

    # Step 3: hub films with QUALITY_WEIGHT=0 and SAME_LANGUAGE_BONUS=0
    print("[Step 3] Counting hub appearances with quality_weight=0.0...")
    freq_q0 = Counter()
    print("[Step 3] Counting hub appearances with same_language_bonus=0.0...")
    freq_s0 = Counter()
    for i, q_rec in enumerate(records, start=1):
        qid = q_rec["tmdb_id"]
        recs_q0, _, _, _ = recommend(qid, n=10, quality_weight=0.0)
        for it in recs_q0:
            freq_q0[it["tmdb_id"]] += 1
        recs_s0, _, _, _ = recommend(qid, n=10, same_language_bonus=0.0)
        for it in recs_s0:
            freq_s0[it["tmdb_id"]] += 1
        if i % 1000 == 0 or i == len(records):
            print(f"  [Step 3] {i}/{len(records)}")

    hub_details = []
    for h in step1_def["top_20_hubs"]:
        cid = h["tmdb_id"]
        cnt = h["lists"]
        q_langs = hub_meta["q_langs"][cid]
        q_genres = hub_meta["q_genres"][cid]
        top_ql = {k: round(100.0 * v / cnt, 1) for k, v in q_langs.most_common(4)}
        top_qg = {k: round(100.0 * v / cnt, 1) for k, v in q_genres.most_common(4)}
        hub_details.append({
            **h,
            "query_language_share_pct": top_ql,
            "query_genre_share_pct": top_qg,
            "lists_quality_weight_0": freq_q0.get(cid, 0),
            "lists_same_lang_bonus_0": freq_s0.get(cid, 0),
        })

    # Step 4: HUBNESS_FIX=True
    step4_hub, freq_hub, _ = run_catalog_eval(records, rec_by_id, "hubness_fix", hubness_fix=True)
    _, gold_hub_metrics = evaluate_recommender(
        recommend, label="HUBNESS_FIX=True", hubness_fix=True
    )
    gold_set = json.loads(GOLD_SET.read_text(encoding="utf-8"))
    cat_ids = {r["tmdb_id"] for r in records}
    gm_hub_pairs = []
    for entry in gold_set:
        recs, _, _, _ = recommend(int(entry["query_id"]), n=10, hubness_fix=True)
        mids = {x["tmdb_id"] for x in recs}
        vs = [int(x["tmdb_id"]) for x in entry["should"] if int(x["tmdb_id"]) in cat_ids]
        gm_hub_pairs.append((sum(1 for t in vs if t in mids), len(vs)))
    ghm_p, ghm_lo, ghm_hi = bootstrap_ratio_ci(gm_hub_pairs)

    marked_hub_cmp = compare_marked_picks_with_hubness(aux["marked_system_picks"], records)

    output = {
        "step1_default": step1_def,
        "step2_human_marked": step2,
        "step3_hub_analysis": hub_details,
        "step4_hubness_fix": {
            "metrics": step4_hub,
            "gold_set": {
                **gold_hub_metrics,
                "n_queries": len(gold_set),
                "main_rate": round(ghm_p, 4),
                "main_ci95": [round(ghm_lo, 4), round(ghm_hi, 4)],
            },
            "marked_picks_comparison": marked_hub_cmp,
        },
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nSaved Phase 5 Task 1 raw results to {OUT_JSON}")


if __name__ == "__main__":
    main()
