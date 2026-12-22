"""Generate a blind A/B Telugu check sheet comparing INDIAN_SAME_LANGUAGE_FIRST off (A) vs on (B)."""

import csv
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.recommend import DEFAULT_EMBEDDINGS_PATH, load_catalog, recommend

ROOT = Path("c:/fds-pro-t2")
ANSWER_KEY_PATH = ROOT / "docs" / "review" / "answer_key.csv"
SCORED_PATH = ROOT / "docs" / "review" / "review_sheet_scored.csv"
OUT_CHECK = ROOT / "docs" / "review" / "telugu_check.csv"
OUT_KEY = ROOT / "docs" / "review" / "telugu_key.csv"

SEED = 11
SAMPLE_SIZE = 8
MIN_VOTES = 150  # Only 3 eligible Telugu films have vote_count >= 300; 150 yields 9 eligible


def fmt_film(title: str, year: object, lang: str) -> str:
    y = "" if year is None else str(year)
    return f"{title} ({y}, {lang})"


def get_excluded_ids() -> set[int]:
    """Return tmdb_ids appearing in docs/review/review_sheet_scored.csv (via answer_key.csv)."""
    if not ANSWER_KEY_PATH.exists() or not SCORED_PATH.exists():
        return set()
    key_by_row = {}
    with open(ANSWER_KEY_PATH, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key_by_row[int(r["row"])] = int(r["tmdb_id"])
    excluded: set[int] = set()
    with open(SCORED_PATH, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rn = int(r["row"])
            if rn in key_by_row:
                excluded.add(key_by_row[rn])
    return excluded


def main() -> None:
    df, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    rec_by_id = {r["tmdb_id"]: r for r in records}
    excluded_ids = get_excluded_ids()

    eligible = []
    for row in df.to_dict(orient="records"):
        tid = int(row["tmdb_id"])
        rec = rec_by_id[tid]
        votes = float(row["_vote_num"])
        limited = bool(rec["missing_keywords"] or rec["low_votes"])
        if (
            rec["lang"] == "te"
            and votes >= MIN_VOTES
            and not limited
            and tid not in excluded_ids
        ):
            eligible.append(rec)

    eligible.sort(key=lambda r: r["tmdb_id"])
    rng = random.Random(SEED)
    print(f"Eligible Telugu films (votes>={MIN_VOTES}, not limited_data, not in scored sheet): {len(eligible)}")
    if len(eligible) < SAMPLE_SIZE:
        raise RuntimeError(f"Only {len(eligible)} eligible Telugu films found, need {SAMPLE_SIZE}.")

    selected = rng.sample(eligible, SAMPLE_SIZE)

    check_cols = (
        ["row", "film"]
        + [f"X{i}" for i in range(1, 6)]
        + [f"x{i}_ok" for i in range(1, 6)]
        + [f"Y{i}" for i in range(1, 6)]
        + [f"y{i}_ok" for i in range(1, 6)]
    )

    OUT_CHECK.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_CHECK, "w", newline="", encoding="utf-8") as fc, open(
        OUT_KEY, "w", newline="", encoding="utf-8"
    ) as fk:
        wc = csv.writer(fc)
        wk = csv.writer(fk)
        wc.writerow(check_cols)
        wk.writerow(["row", "X_is", "Y_is"])

        for idx, q in enumerate(selected, start=1):
            qid = q["tmdb_id"]
            recs_a, _, _, _ = recommend(qid, n=5, indian_same_language_first=False)
            recs_b, _, _, _ = recommend(qid, n=5, indian_same_language_first=True)

            list_a = [fmt_film(x["title"], x["year"], x["language"]) for x in recs_a]
            list_b = [fmt_film(x["title"], x["year"], x["language"]) for x in recs_b]
            list_a += [""] * (5 - len(list_a))
            list_b += [""] * (5 - len(list_b))

            if rng.random() < 0.5:
                x_list, y_list = list_a, list_b
                x_is, y_is = "A", "B"
            else:
                x_list, y_list = list_b, list_a
                x_is, y_is = "B", "A"

            film_label = fmt_film(q["title"], q["year"], q["lang"])
            wc.writerow([idx, film_label] + x_list + [""] * 5 + y_list + [""] * 5)
            wk.writerow([idx, x_is, y_is])
            print(f"  Row {idx}: {film_label} [tmdb_id={qid}]")

    print(f"\nWrote {OUT_CHECK} and {OUT_KEY} ({SAMPLE_SIZE} rows).")


if __name__ == "__main__":
    main()
