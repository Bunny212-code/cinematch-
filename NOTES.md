# Project Notes

## Phase 1, Task 1 — Project Setup
- Created the project folder structure (`data/`, `src/`, `notebooks/`, `tests/`, `docs/`).
- Set up a Python 3.13 virtual environment (`.venv`) and installed the Phase 1 packages from `requirements.txt` (`python-dotenv`, `requests`, `pandas`).
- Added `.gitignore` to keep `.env`, `.venv/`, and data files out of Git, and created `.env` for the TMDB API key.

## Phase 1, Task 2 — Fetch 500 Popular Films (`2026-12-14`)
- **What we did:** Wrote `src/fetch_films.py` and fetched **500 popular films** from the TMDB API (`/movie/popular` plus each film's details and credits).
- **Output file:** `data/films_raw.csv` (500 rows + 1 header row).
- **Columns (11 total):**
  1. `tmdb_id` — Unique TMDB ID for each film
  2. `title` — English/localized film title
  3. `original_title` — Title in the film's original language
  4. `release_year` — 4-digit release year
  5. `original_language` — Language code (e.g., `en`, `tr`)
  6. `genres` — Comma-separated genre names
  7. `overview` — Plot summary
  8. `director` — Director name(s) from crew credits
  9. `top_5_cast` — Top 5 billed cast members
  10. `vote_average` — Average TMDB user rating
  11. `vote_count` — Number of TMDB user votes

## Phase 1, Task 3 — Inspect Raw Data (`2026-12-14`)
- **What we did:** Wrote `src/inspect_films.py` (read-only) to check `data/films_raw.csv` before cleaning.
- **Snapshot saved:** `data/snapshots/films_raw_2026-12-14.csv`.
- **Key findings:**
  - **Rows & columns:** 500 rows, 11 columns.
  - **Missing values:** Only 1 missing cell across all columns (`top_5_cast` is empty for *Flow*).
  - **Duplicates:** 0 duplicate `tmdb_id` values and 0 duplicate `(title, release_year)` pairs.
  - **Languages:** 439 English (`en`), 13 Japanese (`ja`), 9 Korean (`ko`), 7 French (`fr`), 5 Spanish (`es`), 3 Thai (`th`), and 16 other languages with 1–2 films each.
  - **Quality issues to clean in Task 4:**
    - 34 films with `vote_count < 50`
    - 3 films with `release_year >= 2027`
    - 6 films with `overview < 15` words
    - 1 film with empty `top_5_cast` (*Flow*)
    - 6 films with `vote_average == 0`

## Phase 1, Task 4 — Clean Raw Data (`2026-12-14`)
- **What we did:** Wrote `src/clean_films.py` to clean `data/films_raw.csv` without modifying it.
- **Outputs:**
  - `data/films_clean.csv` — 494 kept rows with 3 quality flags (`low_votes`: 28, `short_overview`: 4, `missing_cast`: 1).
  - `data/films_rejected.csv` — 6 rejected rows (`vote_count_0`: 6, `release_year_2027_or_later`: 3) with `reject_reason`.
- **Rules applied:** Removed invisible/zero-width characters, collapsed spaces, normalized `cn` → `zh`, and enforced the quality gate.

## Phase 1, Task 5 — Scale Up Fetch (`2026-12-14`)
- **What we did:** Wrote `src/fetch_films_v2.py` using TMDB's `/discover/movie` endpoint (one language at a time, sorted by `vote_count.desc`, `include_adult=false`) with `append_to_response=credits,keywords,release_dates` and 100-film checkpointing.
- **Output & snapshot:** `data/films_raw_v2.csv` and `data/snapshots/films_raw_v2_2026-12-14.csv` (**5,254 films**, **20 columns**, **22 languages**).
- **Language balance:** English capped at 2,000; 17 languages hit their 180 cap; 8 languages (`bn`, `id`, `kn`, `ml`, `mr`, `ta`, `te`, `th`) used the lowered 20-vote minimum.
- **Empty field check:** `keywords`: 561 empty, `overview`: 1 empty, `director`: 2 empty, `certification`: 2,100 empty.

## Phase 1, Task 6 — Clean v2 Dataset & Save Snapshot (`2026-12-14`)
- **What we did:** Wrote `src/clean_films_v2.py` (commit `c1eac37`), reusing `clean_text()` from `src/clean_films.py`.
- **Outputs:**
  - `data/films_clean_v2.csv` — **5,251 rows** kept across 22 languages (with 6 boolean flags: `low_votes`: 510, `short_overview`: 65, `missing_cast`: 8, `missing_keywords`: 559, `missing_certification`: 2,098, `possible_adult`: 66).
  - `data/films_rejected_v2.csv` — **3 rows** rejected (`empty_director`: 2, `empty_overview`: 1).
- **Versioned snapshot:** `data/snapshots/films_clean_v2_2026-12-14.csv` (5,251 rows).

### Phase 1, Task 6 (r2) — Audience Tiers & Overrides (`2026-12-14`)
- **What changed in `src/clean_films_v2.py`:** Replaced `possible_adult` with `audience` (`explicit`, `mature`, `family`, `general`) using whole-keyword matching and added `audience_source` (`rule` or `override`) backed by `data/audience_overrides.csv`.
- **Audience counts (5,251 kept films):** `general`: 4,527, `family`: 696, `mature`: 23, `explicit`: 5.
- **Versioned snapshot:** `data/snapshots/films_clean_v2_2026-12-14_r2.csv` (5,251 rows).

### Phase 1, Task 6 (r3) — Keyword Audit & Word-Boundary Audience Rules (`2026-12-14`)
- **Keyword audit:** Saved to `docs/keyword_audit.txt` (15 distinct matching keywords, e.g. `eroticism`: 23, `erotic movie`: 8, `erotic thriller`: 7, `homoeroticism`: 6).
- **Updated rules in `src/clean_films_v2.py`:**
  - Word-boundary matching (`\bword\b`) for `softcore`, `sexploitation`, `nudity`, and `erotic` (so `homoeroticism` no longer matches `erotic`).
  - `family` now requires `Family` genre, `G`/`TV-Y`/`TV-Y7`/`TV-G`, or (`PG` + `Animation`).
  - Added override in `data/audience_overrides.csv` for `tmdb_id=270303` (*It Follows* → `mature`).
- **Audience counts (5,251 kept films):** `general`: 4,667, `family`: 541, `mature`: 38, `explicit`: 5.
- **Versioned snapshot:** `data/snapshots/films_clean_v2_2026-12-14_r3.csv` (5,251 rows).

### Phase 1, Task 6 (r4) — Refined Erotic/Nudity Signals & `2001` Override (`2026-12-14`)
- **Updated trigger matching in `src/clean_films_v2.py`:**
  - `erotic_signal`: word-start match (`\berotic`), catching `erotic`, `eroticism`, `erotica`, `erotic thriller`, etc., while ignoring `homoerotic` / `homoeroticism`.
  - `nudity_signal`: whole word `nudity` or exact `"nude dancing"` (ignoring `nudism`, `nudist`, `nude swimming`).
  - `explicit`: `softcore` or `sexploitation`, or `erotic_signal` + (`NC-17` or `nudity_signal`).
  - `mature`: `erotic_signal`, `nudity_signal`, or `NC-17`.
  - Added override in `data/audience_overrides.csv` for `tmdb_id=62` (*2001: A Space Odyssey* → `general`).
- **Audience counts (5,251 kept films):** `general`: 4,650, `family`: 540, `mature`: 56, `explicit`: 5.
- **Versioned snapshot:** `data/snapshots/films_clean_v2_2026-12-14_r4.csv` (5,251 rows).

### Phase 1, Task 6 (r5) — Tightened Family Rule & Additional Overrides (`2026-12-14`)
- **Updated `family` rule in `src/clean_films_v2.py`:** `genres` include `Family`, or (`genres` include `Animation` and `certification` is one of `G`, `PG`, `TV-Y`, `TV-Y7`, `TV-G`). Certification alone no longer classifies a film as `family`.
- **Added 11 overrides in `data/audience_overrides.csv`:** 5 `explicit` (*Caligula*, *In the Realm of the Senses*, *365 Days*, *Confessions of a Brazilian Call Girl*, *Diary of a Nymphomaniac*) and 6 `family` (*A Trip to the Moon*, *Singin' in the Rain*, *Modern Times*, *The Magic Flute*, *Born in China*, *Not One Less*).
- **Audience counts (5,251 kept films):** `general`: 4,664, `family`: 526, `mature`: 51, `explicit`: 10 (14 former `r4` family films moved to `general`).
- **Versioned snapshot:** `data/snapshots/films_clean_v2_2026-12-14_r5.csv` (5,251 rows).

## Phase 2, Task 1 — Build Film Embeddings (`2026-12-14`)
- **Environment:** Added `sentence-transformers` to `requirements.txt` and installed it in `.venv` (Python 3.13 on Windows).
- **What we built:**
  - `src/build_embeddings.py`: Encodes `"Genres: ... Keywords: ... Overview: ..."` (omitting empty parts) for all 5,251 clean films using `all-MiniLM-L6-v2` with L2 normalization.
  - Saved `(5251, 384)` float32 vectors to `data/features/embeddings_v1.npy` and matching `tmdb_id` order to `data/features/film_ids_v1.csv`.
  - `src/explore_neighbours.py`: Prints the top 8 raw cosine-similarity neighbours for 10 test titles (no filtering/rules yet) and saves them to `docs/neighbours_v1.txt`.
- **Observations:** Sequels/franchises (*Toy Story*, *Harry Potter*, *Dune*) and remakes (*Drishyam* → *Papanasam* / *Drishyam 2013*) rank at the top, confirming we'll need the sequel/remake, audience, and weak-metadata rules in the next tasks.

## Phase 2, Task 2 — Content-Based Recommender with Rules (`2026-12-14`)
- **What we built:**
  - `src/recommend.py`: `recommend(title_or_id, n=10)` returning `(recommendations, same_franchise, other_versions)`.
  - Rules implemented:
    - Excludes query film; separates `other_versions` (normalized title match or `sim >= 0.75` + different language + within 3 years) and `same_franchise` (same `collection_id`, up to 4).
    - Audience guard (`family` ↔ `mature`/`explicit` blocked; `general` mixes with everything).
    - Weak-metadata gate (drops candidates with both `missing_keywords` and `short_overview`).
    - Scoring: `0.85 * similarity + 0.15 * min(1, log10(vote_count + 1) / 4)`.
  - `src/test_recommend.py`: Ran the 5-film metadata spot check and all 13 test titles, saving the full report to `docs/recommendations_v1.txt`.

## Phase 2, Task 3 — Rule Fixes, Gold Set Evaluation & Model Variants (`2026-12-14`)
- **Part A (Data fix):** Added overrides for `330421` (*Papanasam* → `general`) and `15080` (*Only Yesterday* → `general`); saved snapshot `data/snapshots/films_clean_v2_2026-12-14_r6.csv` (`general`: 4,666, `family`: 524, `mature`: 51, `explicit`: 10).
- **Part B (Gold set & baseline):** Created `docs/gold_set.json` (10 queries, 36 `should` titles, 17 `must_never` titles) and `src/evaluate.py`. Baseline (`embeddings_v1` + v1 rules) scored **16/36 hits, 12 violations** (`docs/eval_baseline.txt`).
- **Part C (Rule fixes in `src/recommend.py`):**
  - Blocked `R`/`NC-17`/`TV-MA`/`X` certs and `Horror` genre for `family` queries.
  - Added franchise cap (`<= 2` per `collection_id` or title stem in `recommendations`).
  - Switched quality score to per-language `vote_count` percentile rank (`0.85 * sim + 0.15 * quality`).
  - Updated `other_versions` to normalized `title`/`original_title` match or same director + different language + `sim >= 0.75`.
  - Added `-0.05` era penalty when release years differ by `> 40` years.
- **Part D (Variants V1–V4 in `docs/eval_variants.txt`):**
  - V1 (`all-MiniLM-L6-v2` + new rules): **20/36 hits, 4 violations**
  - V2 (`all-mpnet-base-v2`, `data/features/embeddings_v2.npy` `(5251, 768)` + new rules): **17/36 hits, 2 violations**
  - **V3 (V2 + `0.10 * genre_jaccard` + shared-genre gate): 20/36 hits, 1 violation** *(selected as default)*
  - V4 (V3 + director `0.05` + cast `0.02` max `0.06`): **19/36 hits, 1 violation**
- **Saved default output:** `docs/recommendations_v2.txt` for the 10 benchmark titles.

## Phase 2, Task 4 — Similarity Threshold, Confidence & User Filters (`2026-12-14`)
- **What we added to `src/recommend.py`:**
  - `MIN_SIMILARITY = 0.45` threshold so weak matches are dropped instead of filling all `n` slots.
  - `confidence` label (`high` ≥ `0.70`, `medium` ≥ `0.55`, `low` otherwise).
  - Optional user filters: `exclude_ids` (already-seen), `languages`, and `max_audience`.
- **Tests:** Added `tests/test_recommend_filters.py` — all filter assertions passed, and gold-set evaluation stays at **20/36 hits, 1 violation**.

## Quality Fixes & Diagnostics (`2026-12-14`)
- **Part A (Diagnostics & exact `gold_set.json`):**
  - Saved diagnostics to `docs/diagnostics_quality.txt` (*Papanasam* similarity to *Drishyam* (hi): MiniLM `0.7589`, mpnet `0.8388`; *Drishyam* hi vs ml: `0.7235`/`0.7518`; *Frozen* vs *The Snow Queen*: `0.7563`/`0.8117`; *Dune* 2021 vs 1984: `0.5841`/`0.7217`).
  - Converted `docs/gold_set.json` to exact `tmdb_id`s (resolved *Drishyam* → `352173` [hi, 2015] and *Beauty and the Beast* → `10020` [1991]).
- **Parts B, C, D (`src/recommend.py`):**
  - Blended quality: `0.5 * per_lang_percentile + 0.5 * min(1, log10(vote_count + 1) / 4)`, capped at `0.30` for `low_votes`.
  - Blocked `PG-13` and `TV-14` for `family` queries (eliminating *Snow White and the Huntsman*).
  - Added TF-IDF keyword cosine similarity (`scikit-learn`), relative confidence labels (`high` ≥ `0.90 * best`, `medium` ≥ `0.80 * best`), `RELATIVE_CUTOFF` support, and `limited_data` flag.
- **Part E (Evaluation in `docs/eval_quality.txt`):**
  - **V3:** `20/36` main hits, `1` violation, `3` low-votes in top-10s
  - **V3b (new default):** **`20/36` main hits, `0` violations, `1` low-votes in top-10s**
  - **V5 (V3b + `0.10 * kw`):** `19/36` main hits, `1` violation
  - **V6 (V3b + `0.20 * kw`):** `19/36` main hits, `1` violation
  - `RELATIVE_CUTOFF` sweep on V3b: `0.0` → `20/36` (`0` violations), `0.75` → `20/36` (`1` violation), `0.80` → `15/36` (`1` violation).
- **Saved default output:** `docs/recommendations_v3.txt` for 7 benchmark titles.

## Phase 2, Task 5 & Invariant Checks (`2026-12-14`)
- **Part A (Miss diagnosis):** Saved to `docs/diagnostics_misses.txt`. Of the 16 missed gold-set titles under V3b: 3 were removed by filters (`shared-genre gate`: *Shutter Island*, *Memento* for *Inception*; `franchise cap`: *The Matrix* for *Inception*), and 13 survived all filters and ranked too low.
- **Part B (Factual `reason` field in `src/recommend.py`):** Added `reason` built strictly from checkable shared facts (`Shares: ...`, up to 2 rarest shared `Keywords: ...`, `Director: ...`, `Cast: ...`, `Language: ...`).
- **Part C (All-catalog invariant checks in `src/check_all.py` → `docs/check_all.txt`):**
  - Checked all **5,251** films: **0** self-recommendations, **0** audience mismatches, **0** duplicate IDs, **0** franchise-cap violations, **0** weak-metadata leaks.
  - Low-votes top-10 slots: **1,041 / 52,229 (1.99%)**; average list length: **9.95**; films with `< 5` recommendations: **23**.
- **Evaluation re-check:** `src/evaluate.py` confirmed **20/36 hits, 0 violations** unchanged.

## Phase 2, Task 4 (Finishing) — Genre Gate Modes, Quality Weight & Fallback (`2026-12-16`)
- **Step 1 (Diagnostics → `docs/diagnostics_task4.txt`):**
  - *Inception* (`27205`): Franchise cap (`> 2`) removed 43 candidates; *The Matrix* (`603`, pre-cap rank 127, score `0.6143`) was dropped because `coll:2344` slots were taken by *The Matrix Resurrections* (rank 7, `0.7008`) and *The Matrix Reloaded* (rank 18, `0.6665`).
  - Of the 23 short-list films (`< 5` recs), lists were emptied either by `sim >= 0.45` leaving 0–4 films or by `hard` genre gate on `Documentary` films (e.g., *I Am Greta*: `5 → 0`, *Triumph of the Will*: `100 → 2`, *Man with a Movie Camera*: `132 → 4`).
- **Steps 2–4 (`src/recommend.py`):**
  - Added `GENRE_GATE_MODE` (`"hard"`, `"related"`, `"off"`) with 4 genre groups, keeping `GENRE_JACCARD_WEIGHT = 0.10`.
  - Exposed `QUALITY_WEIGHT` (`0.15`) as a named constant and parameter.
  - Added fallback when `< 5` results: re-runs with genre gate `"off"` and `FALLBACK_MIN_SIMILARITY = 0.35` (never relaxing audience, family cert, or weak-metadata rules), marking fallback items `confidence="low"`, `fallback=True`, and setting `no_good_matches=True` if still `< 5`.
- **Step 5 (9-combination grid → `docs/eval_task4.txt`):**
  - All 9 combinations achieved `20/36` main-list hits and `0` violations (`QUALITY_WEIGHT=0.35` reached `24/36` in top-20).
  - Selected **`GENRE_GATE_MODE="related"`** + **`QUALITY_WEIGHT=0.15`** per tie-breaker (lower quality weight, then `related` over `off`) as default.
- **Re-run `src/check_all.py` (`docs/check_all.txt`):** **0** invariant violations across all 5,251 films, **0** films with `< 5` recommendations (down from 23), avg length **9.98**, low-votes **1.97%**.
- **Saved default output:** `docs/recommendations_v4.txt` for 6 benchmark titles.

## Phase 2, Task 6 — Spot-Check Set & Popularity Baseline (`2026-12-17`)
- **Step 1 (`src/baseline.py`):** Added `popular_baseline(film_id, n=5)` returning highest-`vote_count` films passing the same genre, audience, family cert, weak-metadata, and franchise rules (no similarity).
- **Steps 2–3 (`src/make_review_sheet.py`):** Built a 100-film blind review sheet (`docs/review/review_sheet.csv`) and answer key (`docs/review/answer_key.csv`) with `seed=42`, round-robin across 5 balanced groups (`English`, `Hindi`, `South_Indian`, `East_SE_Asian`, `Other` — 20 each), stratified by `vote_count` terciles and audience. Excluded 908 `limited_data`/fallback films (`docs/review/excluded_films.csv`).
- **Step 4 (`src/score_review.py`):** Built blind scorer computing Precision@5 overall and per group plus win/tie/loss counts (skipping `know_it == 'n'`). Verified on a temporary random copy, then deleted the copy.
- **Step 5 (`docs/review/quality_sweep.txt`):**
  - `QUALITY_WEIGHT=0.0`: avg votes `3,102.3`, median `774.0`, EN `36.91%`, non-EN same-lang `29.86%`, coverage `91.96%`, gold hits `14/36` (`0` violations).
  - `QUALITY_WEIGHT=0.05`: avg votes `3,794.8`, median `1,354.0`, EN `39.99%`, non-EN same-lang `29.05%`, coverage `91.14%`, gold hits `17/36` (`1` violation).
  - `QUALITY_WEIGHT=0.10`: avg votes `4,534.9`, median `2,014.0`, EN `42.72%`, non-EN same-lang `28.08%`, coverage `88.44%`, gold hits `19/36` (`1` violation).
  - At default `0.15`, recorded zero-appearance counts per language (`en`: 201/2000, `hi`: 26/180, `ta`: 25/180, `te`: 43/180, `ml`: 59/180, `ko`: 20/179, etc.).
- **Step 6 (`PLAN.md`):** Ticked Phase 2 Tasks 1–5 and updated Phase 1 Task 6 snapshot reference to `r6`.
- **Human review:** Marked 20 English and Telugu films (`docs/review/review_sheet_scored.csv`). The app's own picks scored **76 good and 23 bad** (23% rejected, **P@5 0.768**) against the baseline's **64 good and 35 bad** (35% rejected, **P@5 0.646**). English: app **0.788** vs baseline **0.607**. South Indian covers only 3 films, where the baseline did better (app **0.643**, baseline **0.867**), so it is a warning and not a measurement.
- **Unrated rows:** Rows 41 to 100 of the blind sheet are unrated, and no tuning has used them.

### Phase 2, Task 6 (Revision) — Same-Language Baseline & Tighter Blind Sheet (`2026-12-17`)
- **Moved old files:** Archived prior `review_sheet.csv` and `answer_key.csv` into `docs/review/old/`.
- **Step 1 (`src/baseline.py`):** Updated `popular_baseline(film_id, n=5)` to require same `original_language` and rank by `(shared_genres, vote_count)` descending, filling from most-voted same-language films if `< 5` remain.
- **Steps 2–3 (`src/make_review_sheet.py`):** Kept the 100-film sample while capping `mature`/`explicit` at `6` (replaced 18 extras from same language group & popularity tercile with `seed=42`) and regenerated `docs/review/review_sheet.csv` and `docs/review/answer_key.csv` with `seed=43` for `X`/`Y`.
  - **Blindness check:** **96 distinct baseline lists** out of 100; **1** list appeared `> 3` times (count=4, Hindi romance-dramas); **0** rows needed the fill-in rule.
- **Step 4 (`docs/review/language_check.txt`):** Across 80 non-English sample films, system top-5 averaged **1.57/5** same-language recommendations and **36/80** rows had `>= 3` third-language recommendations (`East_SE_Asian`: 2.00/5, 4; `Other`: 1.90/5, 4; `Hindi`: 1.60/5, 10; `South_Indian`: 0.80/5, 18).
- **Step 5:** Verified `src/score_review.py` on a temporary random copy (columns unchanged), then deleted the copy.

### Phase 2, Task 6 (Follow-up) — Language Bias Bonus & `same_language` List (`2026-12-17`)
- **Steps 1–2 (`src/recommend.py`):**
  - Added `SAME_LANGUAGE_BONUS` and `SAME_GROUP_BONUS` (`0.5 * SAME_LANGUAGE_BONUS`) for non-English queries only (`INDIAN_LANGUAGES = {"hi", "ta", "te", "ml", "kn", "bn", "mr"}`; every other language is its own group).
  - Added `same_language` (4th returned list): top 5 same-language candidates passing all main-list rules for non-English queries (empty `[]` for English).
- **Steps 3–4 (`docs/review/language_fix.txt`):** Tested `0.0`, `0.03`, `0.06`, `0.10` across all 3,171 non-English non-review films, gold set, and catalog coverage:
  - `0.0`: `same=1.46/5`, `same_or_grp=1.92/5`, `>=3_3rd=30.6%`, gold `20/36` (`0` viol), coverage `84.31%`
  - **`0.03` (selected default):** `same=2.10/5`, **`same_or_grp=2.58/5`**, `>=3_3rd=21.5%`, **gold `19/36`** (`top-20: 22/36`, **`0` viol**), **coverage `85.26%`**
  - `0.06`: `same=2.78/5`, `same_or_grp=3.24/5`, gold `18/36` (`0` viol), coverage `86.40%`
  - `0.10`: `same=3.59/5`, `same_or_grp=3.99/5`, gold `18/36` (`0` viol), coverage `87.75%`
- **Steps 5–6:** Set `SAME_LANGUAGE_BONUS = 0.03` as default; re-ran `src/check_all.py` (**0** invariant violations across all 5,251 films, **0** short lists); archived prior review sheet to `docs/review/old2/` and regenerated `docs/review/review_sheet.csv` and `docs/review/answer_key.csv` with the same 100 films and `seed=43`.

### Phase 2, Task 6 (Follow-up 2) — Set `SAME_LANGUAGE_BONUS = 0.06` & Blindness Report (`2026-12-18`)
- **Step 1 (`src/recommend.py`):** Updated default `SAME_LANGUAGE_BONUS = 0.06` (`SAME_GROUP_BONUS = 0.03`).
  - `src/evaluate.py`: **18/36** main & all-list hits, **0** violations.
  - Non-English gold queries (`0.03` → `0.06`): *Parasite* (`2/4` main, `4 → 3` top-20, lost *Shoplifters* from top-20); *Spirited Away* (`3/3` → `3/3`); *Train to Busan* (`3 → 2` main, `3 → 3` top-20, lost *28 Days Later* from main); *Drishyam* (`1/1` → `1/1`).
  - `low_votes` top-10 share: `0.0` (`1.97%`), `0.03` (`2.33%`), `0.06` (`2.81%`, `1,472/52,417`), `0.10` (`3.58%`, `1,875/52,417`).
  - `src/check_all.py`: **0** invariant violations across all 5,251 films, **0** films with `< 5` recommendations, avg length **9.98**.
- **Steps 2–3:** Archived prior sheet to `docs/review/old3/`, regenerated `docs/review/review_sheet.csv` and `docs/review/answer_key.csv` (`seed=43`), and saved `docs/review/blindness_report.txt` (`96` distinct baseline lists, `1` list appearing `>3` times [count=4], `0` fill-ins, `6` mature/explicit queries, `20` per group, all leak checks `False`).

## Phase 3, Task 1 — FastAPI Backend (`2026-12-20`)
- **Packages:** Added `fastapi`, `uvicorn`, `httpx`, and `pytest` to `requirements.txt` and installed them in `.venv`.
- **What we built:**
  - `src/api.py`: Loads catalog and embeddings once at startup (`lifespan`), enables CORS for `http://localhost:5173` and `http://localhost:3000`, and exposes `GET /health`, `GET /search`, and `GET /recommend/{tmdb_id}` (using `recommend()` unchanged, hiding raw `similarity`/`score`).
  - Input validation: `n` in `1..20`, unknown `tmdb_id` returns `404`, invalid `max_audience` or `exclude_ids` returns `422`.
  - `tests/test_api.py`: 8 FastAPI `TestClient` tests — **all 8 passed**.
  - `docs/api.md`: Endpoint documentation with example requests, responses, and startup command (`uvicorn src.api:app --reload`).
- **Live check:** Started `uvicorn`, queried `GET /recommend/862?n=3` (`200 OK`), and stopped the server cleanly.

## Phase 2, Task 4 (Refinement from Manual Testing) — `V3 (A+B+C)` (`2026-12-20`)
- **Feature flags added to `src/recommend.py`:**
  - `FAMILY_PG13_ANIMATION_OK` (A): allow `PG-13`/`TV-14` animated films for `family` queries.
  - `MIN_SIMILARITY` (B): lowered `0.45` → `0.35`.
  - `RATING_IN_QUALITY` (C): blend `0.5 * per_lang_pct(Bayesian_shrunk_rating, m=300)` + `0.5 * popularity_quality`, keeping `0.30` cap for `low_votes`.
  - `FRANCHISE_BY_TITLE_STEM` (D): colon-prefix (`>= 4` chars) franchise grouping.
- **6-variant evaluation (`docs/refinement_results.txt`):**
  - `V0`: gold `18/36` (`0` viol), manual-17 `0/17` (`top-20: 5/17`), cov `86.40%`, EN `39.40%`, low-votes `2.81%`
  - `V1 (A)`: gold `18/36`, manual-17 `0/17`, cov `86.48%`
  - `V2 (A+B)`: gold `18/36`, manual-17 `0/17`, cov `85.87%`
  - **`V3 (A+B+C)` [selected default]:** gold `18/36` (`top-20: 21/36`, `0` viol), manual-17 **`1/17`** (`top-20: 6/17`), cov **`85.01%`**, EN **`37.27%`**, non-EN same-lang **`52.09%`**, low-votes **`3.01%`**, avg votes `4,641.6`
  - `V4 (A+B+C+D)`: gold `18/36`, manual-17 `1/17`, cov `84.90%`
  - `V3_QW25`: gold `19/36`, manual-17 `4/17`, disqualified by coverage `70.50%` (`< 82%`).
- **Default updated:** `FAMILY_PG13_ANIMATION_OK = True`, `MIN_SIMILARITY = 0.35`, `RATING_IN_QUALITY = True`, `FRANCHISE_BY_TITLE_STEM = False`.

## Phase 3, Task 2 — Typo-Tolerant Search Endpoint (`2026-12-21`)
- **What we updated in `src/api.py`:** Upgraded `GET /search` to normalize accents/punctuation and match both `title` and `original_title` using tiered ranking (exact → prefix → substring → fuzzy `difflib.SequenceMatcher >= 0.72`), breaking ties by `vote_count` descending. Zero extra packages added.
- **Tests (`tests/test_api.py`):** Added `test_search_typo_tolerance` (`"incepton"`), `test_search_accent_insensitive` (`"bahubali"`), and `test_search_typo_interstellar` (`"interstelar"`). All **11/11** tests passed.
- **Docs:** Updated `docs/api.md` and ticked Phase 3, Task 2 in `PLAN.md`.

## Bad-Match Guardrails — `blocklist.csv` & Tone-Mismatch Rule (`2026-12-21`)
- **Problem found in manual API testing:** *Bāhubali: The Beginning* (`256040`) returned *Srimanthudu* (`353533`, modern social drama) and *Meiyazhagan* (`1136423`, quiet `Drama, Family` slice-of-life film).
- **Fixes added to `src/recommend.py`:**
  1. `load_blocklist()` reads `data/blocklist.csv` (`query_tmdb_id,blocked_tmdb_id,note`) to drop confirmed bad matches without retraining (seeded with `(256040, 353533)` and `(256040, 1136423)`).
  2. `is_tone_mismatch(q_genres, c_genres)` blocks non-`Family` `Action` queries from matching `Family` dramas that lack `Action` (catches *Meiyazhagan* and similar mismatches globally).
- **Verified:** *Bāhubali* now includes *Eega* (`#7`) and *RRR* (`#10`); gold set unchanged (**18/36 hits, 0 violations**); `pytest tests/test_api.py` passed **12/12**.


## Phase 2, Task 4 (Refinement) — Rerank Decision & Rule Flags (`2026-12-22`)
- **`RERANK_ENABLED` stays `False`:** In the 5-setting top-100 rerank comparison (plot / genre / keyword, with missing-keyword weight added to plot similarity), every rerank setting monotonically increased full-catalog `low_votes` top-10 slots (`2.59%` no rerank → `3.67%` at `0.90/0.05/0.05` → `4.38%` at `0.85/0.075/0.075` → `5.40%` at `0.80/0.10/0.10` → `10.71%` at `0.60/0.20/0.20`). The only setting that improved gold hits (`0.90/0.05/0.05`, `+1` hit) also dropped 4 marked-good picks (`55/76` vs `59/76`), tied on marked-bad picks (`14/23`), and added `+569` low-vote slots. The rerank code remains available behind `RERANK_ENABLED`.
- **Rule flags enabled by default:** `FRANCHISE_BY_TITLE_STEM = True`, `REMAKES_MAP_ENABLED = True`, and `ANIMATION_PENALTY_ENABLED = True` (`ANIMATION_MISMATCH_PENALTY = 0.08`). Small single-item differences in the ablation were within noise.
- **Gold set update:** Removed `Seoul Station` (`389868`) from `Train to Busan`'s `should` list in `docs/gold_set.json`, since `data/remakes.csv` intentionally routes it to `other_versions` rather than the main recommendation list. No other gold-set labels were changed.
- **API caching (`src/api.py`):** Added `@lru_cache(maxsize=1024)` keyed by normalized request filters plus `get_ranking_settings_key()`. Expanded `tests/test_api.py` to 19 tests (all passing).
- **Phase 5 follow-up — Hub-film issue:** Across all 5,251 queries, a few films appear far too often in top-10 lists — led by *The Man from Nowhere* (`472`), *Sairat* (`230`), and *Pulp Fiction* (`222`). Track and address this hubness/popularity-concentration issue in Phase 5.

## Phase 3, Task 1 (Hardening & Records) — `2026-12-22`
- **Latest `check_all.py` result (current defaults, not re-run):** `0` violations, `1,358 / 52,506` low-votes slots (`2.59%`), `0` films under 5 recommendations, average list length `10.00`.
- **Reason text cleanup (`src/recommend.py`):** Dropped `"Language: xx"` for same-language candidates, dropped shared keywords appearing in `> 3%` of catalog films, and dropped noisy stoplist keywords (`south korea`, `seoul`, `india`, `usa`, `london`, `new york city`, `paris`, `based on novel or book`, `sequel`, `woman director`, `aftercreditsstinger`, `duringcreditsstinger`). Empty string if nothing meaningful remains.
- **Root redirect & startup timing (`src/api.py`):** Added `GET /` redirecting to `/docs` and printed startup load time on lifespan boot.
- **Hardened API tests (`tests/test_api.py`):** Added non-empty assertions before list checks, parity test for 20 multi-language films vs direct `recommend()`, Hindi query + `languages=hi` non-empty check, `exclude_ids` checked across all 4 lists, `limited_data` query flag test, and `GET /` redirect test. **23/23 passed** in `8.80s`.
- **Timing benchmark (50 requests):** Startup `0.73s` (`0.77s` with `TestClient`), cold `/recommend` median **`45.49 ms`**, cached `/recommend` median **`5.17 ms`**.

## Phase 4 Prep — TMDB Images, Film Detail Endpoint & Attribution (`2026-12-22`)
- **Fetched image paths (`src/fetch_images.py`):** Fetched `poster_path` and `backdrop_path` for all **5,251** films with checkpointing every 200 films (`0` failed requests, `244.6s`).
  - Missing `poster_path`: **`1`**
  - Missing `backdrop_path`: **`10`**
  - Missing both: **`1`**
  - Outputs: `data/films_with_images_v2.csv` (all existing columns unchanged + `poster_path`, `backdrop_path`) and `data/film_images.csv`. `data/films_clean_v2.csv`, snapshots, and human marks were left untouched.
- **Added `GET /film/{tmdb_id}` (`src/api.py`):** Returns `tmdb_id`, `title`, `year`, `language`, `genres`, `overview`, `runtime`, `rating`, `poster_url` (`w500`), `backdrop_url` (`w1280`), `director`, and `top_cast` (`404` for unknown IDs).
- **TMDB attribution:** Added *"This product uses the TMDB API but is not endorsed or certified by TMDB."* to both `docs/api.md` and the FastAPI app `description` shown on `/docs`.
- **Tests (`tests/test_api.py`):** Added `test_film_detail_returns_metadata_and_image_urls` and `test_film_detail_unknown_id_returns_404`. **25/25 passed** in `9.40s`.

## Phase 4, Page 1 — CineMatch Film Page (`2026-12-22`)
- **API update (`src/api.py`):** Added `poster_url` (`w342`, or `None`) and `limited_data` (bool) to every item returned by `_format_api_item()`. Verified with new test `test_recommend_items_include_w342_poster_url_and_limited_data`. **`26/26` pytest tests passed** (`9.04s`).
- **Peak memory check:** Measured live API process memory on Windows: startup `RSS=217.4 MB`, **`Peak=225.6 MB`** (`< 350 MB` → **Render free tier** selected).
- **Frontend (`web/`):** Built React + Vite + Tailwind CSS v4 app matching `CineMatch` dark/amber/serif design (`docs/design/01-film.png`):
  - `src/components/MenuPill.jsx` — top-left pill menu with cursor-swelling serif dropdown links.
  - `src/components/FilmCard.jsx` — `aspect-[2/3]` `w342` lazy-loaded poster card with subtle hover tilt, gradient fallback when missing/broken, reason line, and `"Limited info"` badge/note for `limited_data` films.
  - `src/pages/FilmPage.jsx` — backdrop hero (gradient fallback when missing), poster, metadata pill, serif title, genre pills, overview, director/cast, `Like` / `Dislike` / `Not interested` placeholders, `"More like this"` grid, `"Same franchise"` and `"Other versions"` (completely hidden when empty).
  - `src/components/Footer.jsx` — required TMDB attribution.
- **Build:** `npm run build` passed in `1.47s` (`0` vulnerabilities).

## Phase 4 — First Live Deployment (`2026-12-22`)
- **Frontend (Vercel):** `https://web-tan-ten-99.vercel.app` (root dir `web`, `VITE_API_BASE_URL` only — no secrets in frontend).
- **Backend (Render free tier):** `https://cinematch-api-jnj3.onrender.com` (`/health` → `{"status":"ok","films_loaded":5251}`, slim `requirements-prod.txt`, `CORS_ORIGINS` locked to exact Vercel URL + `http://localhost:5173`).
- **Runtime data:** Private Supabase Storage bucket `cinematch-data` (`films_clean_v2.csv`, `films_with_images_v2.csv`, `embeddings_v2.npy`, `film_ids_v1.csv`), downloaded at startup via `src/data_bootstrap.py`.
- **Verified live:** `/health`, `/film/157336`, `/search?q=incepton&dropdown=true`, and `/films?language=te&genre=Action&sort=rating` all return `200 OK`; mobile layout fixed (`796e749`); TMDB attribution visible in footer.

## Phase 4, Pages 4–9 — Accounts, Onboarding, For You, Lists & About (`2026-12-24`)
- **Auth & feedback (`src/feedback_store.py`, `src/api.py`):** Supabase Auth (email/password + magic link + password reset) and RLS-enforced Postgres table `public.user_film_feedback(user_id, tmdb_id, status, created_at)` where `status` is `like`, `dislike`, or `not_interested`.
- **Pages completed:**
  - Page 4: `/signin` and `/reset-password` (Supabase Auth, `GET/PUT/DELETE /me/feedback`).
  - Page 5: `/onboarding` (`GET /onboarding/films`, `POST /me/onboarding`, 5–10 picks, never overwrites existing choices).
  - Page 6: `/` **For you** (`GET /me/for-you`, `GET /for-you/popular`, top pick + up to 4 `"Because you liked…"` rows + `"Popular in <language>"`, badge-only `Limited info`, max 1 `limited_data` film per `"Because you liked…"` row placed last, single-line horizontal rows).
  - Page 7 & 8: `/my-list` (tabs `Liked · N` / `Disliked · N`, `sort=recent|title`, paging, undo toast) and `/not-interested` (row list, `Undo`, `Clear all` with confirmation).
  - Page 9: `/about` (plain-English overview, recommendation explanation matching actual code, `Mature` and `Family & animation` labels, privacy details, `DELETE /me` account deletion with Cancel-first confirmation, TMDB attribution + `PROJECT_STATUS_NOTE`). Linked from Menu and Footer on every page.
- **Account deletion (`DELETE /me`):** Deletes all `user_film_feedback` rows via the user's JWT and deletes the Supabase Auth user via `/auth/v1/admin/users/{user_id}` using `SUPABASE_SERVICE_ROLE_KEY`, returning `204`.
- **TMDB logo placeholder:** Automatic download from `themoviedb.org` returned HTTP 403; `AboutPage.jsx` tries `/tmdb-logo.svg` and shows a clearly marked placeholder asking to place the official file at `web/public/tmdb-logo.svg`.

## Phase 5, Task 1 — Offline Metrics & Hub-Film Analysis (`2026-12-26`)
- **Targets locked first:** Committed `docs/eval/targets.md` (`4541825`) before computing any metrics.
- **Full report:** Saved to `docs/eval/phase5_task1.md` (raw JSON in `docs/eval/phase5_task1_raw.json`, script `src/eval_phase5_task1.py`).
- **Default results (label-free, 5,251 films):**
  - Safety: `0` violations (**PASS**)
  - Coverage: `4,407 / 5,251` (`83.93%`) vs `85%` target (**FAIL**)
  - Hub concentration: *The Man from Nowhere* `472 / 5,251` (`8.99%`), `9` films > `3%` (**FAIL**)
  - Low-vote share: `1,363 / 52,506` (`2.60%`) vs `4%` cap (**PASS**)
  - Gini: `0.6617`; avg distinct genres/list: `5.72`; avg distinct languages/list: `3.98`; non-English same-language share: `38.41%`
- **Human-marked (`n=20` films):** App P@5 `76.77%` (`76/99`, 95% CI `65.66%–87.00%`) vs baseline `64.65%` (`64/99`, 95% CI `52.00%–76.53%`), lead `+12.12` pts (95% CI `-3.00` to `+28.28` pts). Gold set (`n=10`): `17/35` (`48.57%`, 95% CI `32.50%–65.38%`). Recall@K and NDCG: **not computed** (`< 30` labelled queries).
- **Hub cause:** `QUALITY_WEIGHT = 0.15` is the dominant driver (*The Man from Nowhere* `472 → 173`, *Pulp Fiction* `222 → 42`, *Drishyam* `165 → 41` at `QUALITY_WEIGHT = 0`). `SAME_LANGUAGE_BONUS = 0` slightly increases many cross-language hubs.
- **`HUBNESS_FIX = False` kept by default:** With `HUBNESS_FIX = True` (`2 × sim − r_c`), coverage jumps to `97.35%`, top hub drops to `2.80%`, and Gini drops to `0.4319`, **but** low-vote share rises to `4.82%` (**fails** `4%` cap), `< 5` rec lists jump `0 → 72`, gold hits drop `17 → 15`, and `59/76` marked-good stay (`9/23` marked-bad removed).

## Phase 5, Task 1 (Follow-up) — Hub Reduction (`2026-12-26`)
- **Report:** Saved to `docs/eval/hub_followup.md` (raw JSON: `docs/eval/hub_followup_raw.json`, script: `src/eval_hub_followup.py`).
- **Diagnosis (*Sairat* case):** Marathi has only `8` films in the catalog, so *Sairat* (`78` votes, shrunk rating `7.082`) got an `0.8750` rating percentile and `0.8061` quality term. Shrinking language pools `< 100` toward the global percentile drops its quality term to `0.4978` and its list appearances from `232 → 94`.
- **Gold denominator `36 → 35`:** `Seoul Station` (`389868`) was removed from `Train to Busan`'s `should` list in `docs/gold_set.json` because `data/remakes.csv` routes it to `other_versions`.
- **Penalty-only hubness (`HUBNESS_PENALTY = 0.0`, `SHRUNK_LANG_PERCENTILE = False` by default):** Unlike CSLS, subtracting `HUBNESS_PENALTY × max(0, r_c − median_r)` keeps raw similarity for thresholds, drops low-vote share (`2.60% → 2.01%–2.14%`), and keeps `0` short lists.
- **No setting qualified all 5 gates simultaneously** (current default kept): `current_pen_0.5` came closest (`88.65%` coverage, `2.14%` low-vote, `0` lists `< 5`, `16/35` gold, `3.43%` top hub / `1` film `> 3%`). `current_pen_0.75` hit `2.97%` top hub (`0` films `> 3%`) and `89.28%` coverage, but dropped to `15/35` gold hits.
- **New picks to mark:** Saved `39` unmarked picks for `current_pen_0.5` to `docs/eval/new_picks_to_mark.csv` (key in `docs/eval/new_picks_key.csv`).
