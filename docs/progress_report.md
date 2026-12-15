# Project Progress Report (`2026-12-15`)

## 1. Phase and Task Status

### Phase 1: Data foundation
- **Task 1 (Project setup):** **Done** (`ca685a3`) — `.gitignore`, `requirements.txt`, `NOTES.md` (`.env` and `.venv/` exist locally, gitignored).
- **Task 2 (Fetch 500 popular films):** **Done** (`ca685a3`) — `src/fetch_films.py` (`data/films_raw.csv` gitignored).
- **Task 3 (Inspect data):** **Done** (`920e086`, `a7506ec`) — `src/inspect_films.py`, `data/snapshots/films_raw_2026-12-14.csv`, `NOTES.md`.
- **Task 4 (Cleaning script):** **Done** (`181094c`) — `src/clean_films.py` (`data/films_clean.csv`, `data/films_rejected.csv` gitignored).
- **Task 5 (Scale fetch: 5k, then 10k–20k):** **Partly done** (`9bb3ea5`) — `src/fetch_films_v2.py`, `data/snapshots/films_raw_v2_2026-12-14.csv` (5,254 films fetched; 10k–20k expansion not yet done).
- **Task 6 (Versioned clean snapshot):** **Done** (`c1eac37`, `b0ab7a2`, `5cdda13`, `2bc60bc`, `8352083`, `56b2a94`, `40467e3`) — `src/clean_films_v2.py`, `data/snapshots/films_clean_v2_2026-12-14_r6.csv`.

### Phase 2: Content-based engine
- **Task 1 (Encode films to vectors):** **Done** (`5d8e67a`, `94693e3`) — `src/build_embeddings.py`, `src/explore_neighbours.py`, `docs/neighbours_v1.txt`.
- **Task 2 (Save vectors):** **Done** (`5d8e67a`, `94693e3`) — `data/features/embeddings_v1.npy`, `embeddings_v2.npy`, `film_ids_v1.csv` (present locally, untracked).
- **Task 3 (Cosine similarity function):** **Done** (`250435b`) — `src/recommend.py`, `src/test_recommend.py`, `docs/recommendations_v1.txt`.
- **Task 4 (Similarity threshold & filters):** **Done** (`94693e3`, `d0e142c`, `cee3e1d`) — `src/recommend.py`, `tests/test_recommend_filters.py`.
- **Task 5 (Factual `"reason"` per result):** **Done** (`0e9044b`) — `src/recommend.py`.
- **Task 6 (~100-film spot-check script & popularity baseline):** **Not started** (no ~100-film script or popularity baseline exists yet).

### Phases 3, 4, 5
- **Phase 3 (API & search), Phase 4 (Website MVP), Phase 5 (Evaluation report):** **Not started**.

## 2. Where `PLAN.md` and Reality Differ
- **Out-of-date in `PLAN.md`:** Phase 1 Task 6 still cites `r5` (`films_clean_v2_2026-12-14_r5.csv`), whereas the latest committed snapshot is `r6` (`40467e3`); Phase 2 Tasks 1–5 are unchecked in `PLAN.md` despite being done.
- **Scope/tooling differences:** Embeddings were built locally on CPU with `all-MiniLM-L6-v2` and `all-mpnet-base-v2` instead of a multilingual model in Colab.
- **Unlisted work done:** Audience tiering (`family`/`general`/`mature`/`explicit`) + `data/audience_overrides.csv`, audits (`docs/mature_review.txt`, `docs/keyword_audit.txt`), `tmdb_id` gold-set evals (`docs/gold_set.json`, `src/evaluate.py`, `src/eval_variants.py`), TF-IDF keyword similarity, and all-catalog invariant checks (`src/check_all.py`).

## 3. Current Numbers (Verified from Disk)
- **Catalog (`data/films_clean_v2.csv`):** **5,251** rows; SHA-256 `14e465dc5b95...` matches `data/snapshots/films_clean_v2_2026-12-14_r6.csv` (`True`).
  - **Audience:** `general`: 4,666 | `family`: 524 | `mature`: 51 | `explicit`: 10.
  - **Languages (`total` / `low_votes`):** `en`: 2000/0, `de`: 180/0, `fr`: 180/0, `es`: 180/0, `hi`: 180/0, `it`: 180/0, `te`: 180/115, `ja`: 180/0, `pl`: 180/0, `ml`: 180/124, `ta`: 180/40, `sv`: 180/0, `ru`: 180/0, `pt`: 180/0, `zh`: 180/0, `tr`: 179/0, `th`: 179/102, `ko`: 179/0, `id`: 104/68, `bn`: 53/37, `kn`: 29/19, `mr`: 8/5.
- **Gold set (`docs/gold_set.json` + `docs/eval_quality.txt`):** **10** queries; default variant **V3b** (`all-mpnet-base-v2` + genre Jaccard + shared-genre gate + Part B quality/certs); **20/36** hits (all lists & main list), **0** violations.
- **All-catalog check (`docs/check_all.txt`):** `0` self-recommendations, `0` audience mismatches, `0` duplicate IDs, `0` franchise-cap (`>2`) violations, `0` weak-metadata leaks; average list length **9.95**; **23** films with `< 5` recommendations; low-votes slots `1,041 / 52,229` (`1.99%`).

## 4. Open Problems
- **16/36 gold-set misses (`docs/diagnostics_misses.txt`):** 13 survived all filters and ranked too low (e.g., *Monsters, Inc.*, *Oldboy*, *Arrival*), 2 were blocked by `shared-genre gate` (*Shutter Island*, *Memento* for *Inception*), and 1 by `franchise cap` (*The Matrix* for *Inception*).
- **23 films with `< 5` recommendations (`docs/check_all.txt`):** 3 films (*I Am Greta*, *Rose Island*, *The Founder*) return `0` recommendations under current gates/thresholds.
- **Sparse regional/keyword coverage (`NOTES.md`):** 559 clean films have empty `keywords` and 510 have `low_votes` (concentrated in `ml`, `te`, `th`, `id`, `bn`, `kn`, `mr`).

## 5. Next 3 Steps
1. **Phase 2, Task 6 + Exit Check:** Write the ~100-film spot-check script and compare V3b against a "most popular films" baseline (`PLAN.md`).
2. **Investigate miss & zero-result edge cases:** Review why `shared-genre gate` / `MIN_SIMILARITY` drop *Shutter Island*, *Memento*, and the 3 zero-result films (`docs/diagnostics_misses.txt`, `docs/check_all.txt`).
3. **Phase 3, Task 1:** Build the FastAPI `/recommend` endpoint returning recommendations with reasons and confidence (`PLAN.md`), and update `PLAN.md` status checkboxes.
