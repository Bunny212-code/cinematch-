# CineMatch Phase 5, Task 1 (Follow-up) — Hub Reduction

Raw output saved to `docs/eval/hub_followup_raw.json`. Unmarked picks for human review saved to `docs/eval/new_picks_to_mark.csv` (key in `docs/eval/new_picks_key.csv`). No recommender defaults, data files, snapshots, or human marks were changed.

## Step 1 — Diagnosis of the 10 Most-Recommended Films (Label-Free)

- **1. The Man from Nowhere (`ko`, `51608`):** `vote_count` `1,608`; shrunk rating `7.582`; language pool `n=179`; within-language rating percentile `0.8436`; quality term `0.8457` (shrunk: `0.8457`). Lists: current `472`, `QUALITY_WEIGHT=0`: `173`, shrunk percentile: `474`.
- **2. Sairat (`mr`, `383367`):** `vote_count` `78`; shrunk rating `7.082`; language pool `n=8`; within-language rating percentile `0.8750`; quality term `0.8061` (shrunk: `0.4978`). Lists: current `232`, `QUALITY_WEIGHT=0`: `126`, shrunk percentile: `94`.
- **3. Pulp Fiction (`en`, `680`):** `vote_count` `31,552`; shrunk rating `8.466`; language pool `n=2,000`; within-language rating percentile `0.9950`; quality term `0.9964` (shrunk: `0.9964`). Lists: current `222`, `QUALITY_WEIGHT=0`: `42`, shrunk percentile: `222`.
- **4. Memories of Murder (`ko`, `11423`):** `vote_count` `5,026`; shrunk rating `8.004`; language pool `n=179`; within-language rating percentile `0.9777`; quality term `0.9646` (shrunk: `0.9646`). Lists: current `193`, `QUALITY_WEIGHT=0`: `61`, shrunk percentile: `193`.
- **5. Hi Nanna (`te`, `1068452`):** `vote_count` `86`; shrunk rating `7.164`; language pool `n=180`; within-language rating percentile `0.9722`; quality term `0.8282` (shrunk: `0.8282`). Lists: current `172`, `QUALITY_WEIGHT=0`: `49`, shrunk percentile: `174`.
- **6. Drishyam (`hi`, `352173`):** `vote_count` `543`; shrunk rating `7.340`; language pool `n=180`; within-language rating percentile `0.9333`; quality term `0.8696` (shrunk: `0.8696`). Lists: current `165`, `QUALITY_WEIGHT=0`: `41`, shrunk percentile: `165`.
- **7. Death Whisperer (`th`, `1134433`):** `vote_count` `251`; shrunk rating `7.139`; language pool `n=179`; within-language rating percentile `0.9441`; quality term `0.8484` (shrunk: `0.8484`). Lists: current `162`, `QUALITY_WEIGHT=0`: `58`, shrunk percentile: `162`.
- **8. Dilwale Dulhania Le Jayenge (`hi`, `19404`):** `vote_count` `4,659`; shrunk rating `8.405`; language pool `n=180`; within-language rating percentile `1.0000`; quality term `0.9793` (shrunk: `0.9793`). Lists: current `160`, `QUALITY_WEIGHT=0`: `45`, shrunk percentile: `164`.
- **9. Jab We Met (`hi`, `11807`):** `vote_count` `360`; shrunk rating `7.144`; language pool `n=180`; within-language rating percentile `0.7944`; quality term `0.7550` (shrunk: `0.7550`). Lists: current `158`, `QUALITY_WEIGHT=0`: `75`, shrunk percentile: `162`.
- **10. The Night Comes For Us (`id`, `449992`):** `vote_count` `911`; shrunk rating `6.974`; language pool `n=104`; within-language rating percentile `0.7788`; quality term `0.8196` (shrunk: `0.8196`). Lists: current `156`, `QUALITY_WEIGHT=0`: `50`, shrunk percentile: `156`.

### The *Sairat* Case
- Marathi (`mr`) has only **`8` films** in the catalog.
- Because the current quality term uses an unshrunk within-language percentile, *Sairat* gets a `0.8750` rating percentile and `0.8061` quality term despite having only `78` votes and a modest `7.082` shrunk rating.
- Shrinking small language pools (`n < 100`) toward the global percentile (`8 / 108 × lang_pct + 100 / 108 × global_pct`) drops *Sairat*'s quality term from `0.8061` to **`0.4978`** and cuts its list appearances from **`232` to `94` (`-59%`)**.
- All other 9 top-10 hubs belong to language pools with `n >= 104`, so they are unaffected by the `< 100` shrinkage rule.

### Why the Gold Set Denominator Changed from `36` to `35`
- `Seoul Station` (`389868`) was removed from `Train to Busan`'s `should` list in `docs/gold_set.json` when `REMAKES_MAP_ENABLED = True` was enabled as default, because `data/remakes.csv` intentionally routes `Seoul Station` to `other_versions` rather than the main recommendation list. No other gold-set label was changed.

## Step 2 — Penalty-Only Hubness Implementation

- Added `SHRUNK_LANG_PERCENTILE = False` and `HUBNESS_PENALTY = 0.0` (both off by default) to `src/recommend.py`.
- Formula: `final score -= HUBNESS_PENALTY × max(0, r_c − median_r)`, where `r_c` is film `c`'s mean cosine similarity to its `10` nearest neighbours.
- Never raises any film's score.
- Similarity floor (`MIN_SIMILARITY`), relative cutoff, and fallback thresholds are all applied to **raw similarity**, not adjusted values.
- Existing `low_votes` quality cap (`0.30`) is unchanged.

## Step 3 — 8-Setting Grid Results

Gold set denominator is **`35`** (`10` queries). Human-marked baseline in `current_pen_0.0`: `70` of `76` marked-good picks and `18` of `23` marked-bad picks remain in the top 10 (some earlier marks came from lists generated before `FRANCHISE_BY_TITLE_STEM`, `REMAKES_MAP_ENABLED`, and `ANIMATION_PENALTY_ENABLED` were turned on).

- **`current_pen_0.0` (Current Default):**
  - Coverage (label-free): `83.93%` (`4,407 / 5,251`)
  - Top hub (label-free): *The Man from Nowhere* `8.99%` (`472` lists); `9` films above `3%`
  - Gini (label-free): `0.6617`; low-vote share: `2.60%` (`1,363 / 52,506`); lists `< 5`: `0`; non-English same-language share: `38.41%`
  - Gold main hits (human-marked): `17 / 35`
  - Marked-good kept / marked-bad kept (human-marked): `70 / 76` good, `18 / 23` bad; new unmarked picks: `0`
- **`current_pen_0.25`:**
  - Coverage (label-free): `86.59%` (`4,547 / 5,251`)
  - Top hub (label-free): *The Man from Nowhere* `5.94%` (`312` lists); `2` films above `3%`
  - Gini (label-free): `0.6286`; low-vote share: `2.31%` (`1,213 / 52,506`); lists `< 5`: `0`; non-English same-language share: `38.93%`
  - Gold main hits (human-marked): `17 / 35`
  - Marked-good kept / marked-bad kept (human-marked): `68 / 76` good, `18 / 23` bad; new unmarked picks: `17`
- **`current_pen_0.5` (Closest Candidate):**
  - Coverage (label-free): `88.65%` (`4,655 / 5,251`)
  - Top hub (label-free): *The Man from Nowhere* `3.43%` (`180` lists); `1` film above `3%`
  - Gini (label-free): `0.6065`; low-vote share: `2.14%` (`1,124 / 52,506`); lists `< 5`: `0`; non-English same-language share: `39.29%`
  - Gold main hits (human-marked): `16 / 35`
  - Marked-good kept / marked-bad kept (human-marked): `63 / 76` good, `16 / 23` bad; new unmarked picks: `39`
- **`current_pen_0.75`:**
  - Coverage (label-free): `89.28%` (`4,688 / 5,251`)
  - Top hub (label-free): *Get Out* `2.97%` (`156` lists); `0` films above `3%`
  - Gini (label-free): `0.5988`; low-vote share: `2.01%` (`1,055 / 52,506`); lists `< 5`: `0`; non-English same-language share: `39.25%`
  - Gold main hits (human-marked): `15 / 35`
  - Marked-good kept / marked-bad kept (human-marked): `60 / 76` good, `13 / 23` bad; new unmarked picks: `50`
- **`shrunk_pen_0.0`:**
  - Coverage (label-free): `83.96%` (`4,409 / 5,251`)
  - Top hub (label-free): *The Man from Nowhere* `9.03%` (`474` lists); `8` films above `3%`
  - Gini (label-free): `0.6611`; low-vote share: `2.67%` (`1,403 / 52,506`); lists `< 5`: `0`; non-English same-language share: `38.56%`
  - Gold main hits (human-marked): `17 / 35`
  - Marked-good kept / marked-bad kept (human-marked): `70 / 76` good, `18 / 23` bad; new unmarked picks: `1`
- **`shrunk_pen_0.25`:**
  - Coverage (label-free): `86.75%` (`4,555 / 5,251`)
  - Top hub (label-free): *The Man from Nowhere* `5.98%` (`314` lists); `2` films above `3%`
  - Gini (label-free): `0.6279`; low-vote share: `2.37%` (`1,245 / 52,506`); lists `< 5`: `0`; non-English same-language share: `39.13%`
  - Gold main hits (human-marked): `17 / 35`
  - Marked-good kept / marked-bad kept (human-marked): `68 / 76` good, `18 / 23` bad; new unmarked picks: `17`
- **`shrunk_pen_0.5`:**
  - Coverage (label-free): `88.82%` (`4,664 / 5,251`)
  - Top hub (label-free): *The Man from Nowhere* `3.43%` (`180` lists); `1` film above `3%`
  - Gini (label-free): `0.6061`; low-vote share: `2.21%` (`1,159 / 52,506`); lists `< 5`: `0`; non-English same-language share: `39.48%`
  - Gold main hits (human-marked): `16 / 35`
  - Marked-good kept / marked-bad kept (human-marked): `63 / 76` good, `16 / 23` bad; new unmarked picks: `39`
- **`shrunk_pen_0.75`:**
  - Coverage (label-free): `89.43%` (`4,696 / 5,251`)
  - Top hub (label-free): *Get Out* `2.97%` (`156` lists); `0` films above `3%`
  - Gini (label-free): `0.5986`; low-vote share: `2.06%` (`1,084 / 52,506`); lists `< 5`: `0`; non-English same-language share: `39.42%`
  - Gold main hits (human-marked): `15 / 35`
  - Marked-good kept / marked-bad kept (human-marked): `60 / 76` good, `13 / 23` bad; new unmarked picks: `50`

## Step 4 — Choice

- **Qualifying settings:** **None (`0 / 8`).** Keep the current default (`SHRUNK_LANG_PERCENTILE = False`, `HUBNESS_PENALTY = 0.0`).
- **Why no setting qualified:**
  - `current_pen_0.5` (and `shrunk_pen_0.5`) passed coverage (`88.65%` ≥ `85%`), low-vote share (`2.14%` ≤ `4%`), lists under 5 (`0`), and gold hits (`16 / 35` ≥ `16`), and cut films above `3%` from `9` down to `1` — missing the `≤ 3%` top-hub cap by just `0.43` percentage points (`180` vs `157` lists).
  - `current_pen_0.75` (and `shrunk_pen_0.75`) passed coverage (`89.28%`), top hub (`2.97%`, `0` films above `3%`), low-vote share (`2.01%`), and lists under 5 (`0`), but dropped `2` gold hits (`15 / 35` < `16`).
- Unlike CSLS (`HUBNESS_FIX=True`), penalty-only hubness **lowers** low-vote share (`2.60% → 2.01%–2.14%`) and keeps `0` short lists.

## Step 5 — Unmarked Picks to Mark

- Closest candidate: **`current_pen_0.5`** (`SHRUNK_LANG_PERCENTILE = False`, `HUBNESS_PENALTY = 0.5`).
- Wrote `39` new unmarked picks across the `17` English and `3` Telugu human-marked films to `docs/eval/new_picks_to_mark.csv` (blank `mark` column) and recorded the generating setting in `docs/eval/new_picks_key.csv`.
