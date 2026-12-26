# CineMatch Phase 5, Task 1 — Offline Metrics & Hub-Film Analysis

Raw data saved to `docs/eval/phase5_task1_raw.json`. Pre-committed targets are in `docs/eval/targets.md` (commit `4541825`). No recommender defaults, data files, snapshots, or human marks were modified. `HUBNESS_FIX` remains `False` by default.

## Summary Against Targets

- **(a) Safety (label-free):** **PASS.** `0` violations across all `5,251` films in `check_all` (self-recommendations `0`, audience mismatches `0`, duplicate IDs `0`, franchise-cap violations `0`, weak-metadata leaks `0`).
- **(b) Catalog coverage (label-free):** **FAIL.** `4,407 / 5,251` films (`83.93%`) appear in at least one top-10 list; target is at least `85%` (short by `1.07` percentage points).
- **(c) Hub concentration (label-free):** **FAIL.** The top hub (*The Man from Nowhere*) appears in `472 / 5,251` lists (`8.99%`), above the `3%` (`157` lists) cap. `9` films exceed `3%` of all lists.
- **(d) Low-vote share (label-free):** **PASS.** `1,363 / 52,506` top-10 slots (`2.60%`) are low-vote films; target is at most `4%`.
- **(e) Human-marked precision (human-marked):** **PASS on point estimates, statistically inconclusive.** App Precision@5 is `76.77%` (`76/99`, `n=20` films, 95% CI `65.66%–87.00%`), beating the baseline's `64.65%` (`64/99`, 95% CI `52.00%–76.53%`) by `+12.12` percentage points (paired 95% CI `-3.00` to `+28.28` points, which crosses `0`).
- **(f) Sample sizes & 95% bootstrap intervals:** **PASS.** Every group metric below includes its sample size (`n`) and a 95% bootstrap CI (`10,000` resamples, seed `42`).

## Step 1 — Label-Free Metrics at Current Defaults (All 5,251 Films)

- **Coverage (label-free):** `4,407 / 5,251` (`83.93%`) films appear in at least one top-10 list; `844` films (`16.07%`) are never recommended.
- **Gini coefficient (label-free):** `0.6617` across all `5,251` films (0 = perfectly even, 1 = all recommendations go to one film).
- **Average genre diversity per list (label-free):** `5.72` distinct genres per top-10 list.
- **Average language diversity per list (label-free):** `3.98` distinct languages per top-10 list.
- **Low-vote share (label-free):** `1,363 / 52,506` slots (`2.60%`).
- **Same-language share for non-English queries (label-free):** `12,486 / 32,506` slots (`38.41%`).
- **List lengths & `check_all` counts (label-free):**
  - Average list length: `10.00`
  - Films with fewer than `5` recommendations: `0`
  - Self-recommendations: `0`
  - Audience mismatches (`family` ↔ `mature`/`explicit`): `0`
  - Duplicate `tmdb_id`s in a list: `0`
  - Franchise cap (`> 2`) violations: `0`
  - Weak-metadata (`missing_keywords` + `short_overview`) leaks: `0`
- **Share never recommended, by language (label-free):**
  - `kn` (Kannada): `11 / 29` (`37.93%`)
  - `ml` (Malayalam): `61 / 180` (`33.89%`)
  - `bn` (Bengali): `17 / 53` (`32.08%`)
  - `id` (Indonesian): `30 / 104` (`28.85%`)
  - `mr` (Marathi): `2 / 8` (`25.00%`)
  - `te` (Telugu): `41 / 180` (`22.78%`)
  - `pl` (Polish): `38 / 180` (`21.11%`)
  - `th` (Thai): `35 / 179` (`19.55%`)
  - `pt` (Portuguese): `34 / 180` (`18.89%`)
  - `hi` (Hindi): `32 / 180` (`17.78%`)
  - `ru` (Russian): `32 / 180` (`17.78%`)
  - `sv` (Swedish): `32 / 180` (`17.78%`)
  - `tr` (Turkish): `30 / 179` (`16.76%`)
  - `de` (German): `30 / 180` (`16.67%`)
  - `ta` (Tamil): `29 / 180` (`16.11%`)
  - `fr` (French): `24 / 180` (`13.33%`)
  - `en` (English): `264 / 2,000` (`13.20%`)
  - `it` (Italian): `23 / 180` (`12.78%`)
  - `ja` (Japanese): `23 / 180` (`12.78%`)
  - `es` (Spanish): `20 / 180` (`11.11%`)
  - `zh` (Chinese): `19 / 180` (`10.56%`)
  - `ko` (Korean): `17 / 179` (`9.50%`)
- **Language mix of recommendations vs catalog (label-free):**
  - `en`: catalog `38.09%`, recommendations `40.03%` (`21,018` slots)
  - `ko`: catalog `3.41%`, recommendations `5.03%` (`2,640` slots)
  - `hi`: catalog `3.43%`, recommendations `4.53%` (`2,381` slots)
  - `zh`: catalog `3.43%`, recommendations `4.00%` (`2,102` slots)
  - `ta`: catalog `3.43%`, recommendations `3.81%` (`1,999` slots)
  - `tr`: catalog `3.41%`, recommendations `3.71%` (`1,949` slots)
  - `es`: catalog `3.43%`, recommendations `3.64%` (`1,911` slots)
  - `it`: catalog `3.43%`, recommendations `3.58%` (`1,878` slots)
  - `te`: catalog `3.43%`, recommendations `3.56%` (`1,869` slots)
  - `ja`: catalog `3.43%`, recommendations `3.40%` (`1,784` slots)
  - `fr`: catalog `3.43%`, recommendations `3.17%` (`1,666` slots)
  - `pt`: catalog `3.43%`, recommendations `2.96%` (`1,554` slots)
  - `th`: catalog `3.41%`, recommendations `2.91%` (`1,529` slots)
  - `sv`: catalog `3.43%`, recommendations `2.83%` (`1,487` slots)
  - `de`: catalog `3.43%`, recommendations `2.71%` (`1,421` slots)
  - `ml`: catalog `3.43%`, recommendations `2.39%` (`1,256` slots)
  - `id`: catalog `1.98%`, recommendations `2.29%` (`1,200` slots)
  - `ru`: catalog `3.43%`, recommendations `2.24%` (`1,176` slots)
  - `pl`: catalog `3.43%`, recommendations `1.93%` (`1,013` slots)
  - `mr`: catalog `0.15%`, recommendations `0.51%` (`267` slots)
  - `bn`: catalog `1.01%`, recommendations `0.41%` (`213` slots)
  - `kn`: catalog `0.55%`, recommendations `0.37%` (`193` slots)

## Step 2 — Human-Marked Metrics

Source: `docs/review/review_sheet_scored.csv` merged with `docs/review/answer_key.csv` (`20` labelled queries).

- **Labelled queries (human-marked):** `20` films total (`17` English, `3` South Indian).
- **Overall (`ALL`, `n=20` films, human-marked):**
  - App Precision@5: `76.77%` (`76/99`), 95% CI `65.66%–87.00%`
  - Baseline Precision@5: `64.65%` (`64/99`), 95% CI `52.00%–76.53%`
  - Lead (app − baseline): `+12.12` pts, paired 95% CI `-3.00` to `+28.28` pts
- **English (`n=17` films, human-marked):**
  - App Precision@5: `78.82%` (`67/85`), 95% CI `65.88%–89.41%`
  - Baseline Precision@5: `60.71%` (`51/84`), 95% CI `46.99%–73.81%`
  - Lead (app − baseline): `+18.11` pts, paired 95% CI `+1.58` to `+35.25` pts
- **South Indian (`n=3` films, human-marked):**
  - App Precision@5: `64.29%` (`9/14`), 95% CI `50.00%–80.00%`
  - Baseline Precision@5: `86.67%` (`13/15`), 95% CI `80.00%–100.00%`
  - Lead (app − baseline): `-22.38` pts, paired 95% CI `-40.00` to `0.00` pts (warning only — sample is too small at `n=3`)
- **Gold set (`n=10` queries, human-marked):**
  - Main-list hits: `17 / 35` (`48.57%`), 95% CI `32.50%–65.38%`
  - All-list hits: `17 / 35` (`48.57%`), 95% CI `32.50%–65.38%`
- **Recall@K:** not computed (fewer than `30` labelled queries with at least `5` labelled items each; only `20` labelled queries exist).
- **NDCG:** not computed (fewer than `30` labelled queries with at least `5` labelled items each; only `20` labelled queries exist).

## Step 3 — Hub-Film Analysis (Top 20 Most-Recommended Films, Label-Free)

Main finding: **popularity weighting (`QUALITY_WEIGHT = 0.15`), not `SAME_LANGUAGE_BONUS`, is the dominant driver of hub films.** Dropping `QUALITY_WEIGHT` to `0` cuts every single top-20 hub dramatically (typically by `50%–87%`), while dropping `SAME_LANGUAGE_BONUS` to `0` leaves hubs largely unchanged or slightly *increases* them as cross-language hubs win more slots.

- **1. The Man from Nowhere (`ko`, `51608`):** `472` lists (`8.99%`); top query languages `en 30.9%, ko 9.3%, ta 8.5%, hi 5.7%`; top query genres `Thriller 77.3%, Action 69.5%, Crime 62.5%, Drama 27.1%`; `QUALITY_WEIGHT=0`: `173`; `SAME_LANGUAGE_BONUS=0`: `514`.
- **2. Sairat (`mr`, `383367`):** `232` lists (`4.42%`); top query languages `te 23.7%, ml 20.3%, hi 17.7%, ta 10.3%`; top query genres `Drama 83.6%, Romance 72.0%, Comedy 34.5%, Action 18.1%`; `QUALITY_WEIGHT=0`: `126`; `SAME_LANGUAGE_BONUS=0`: `244`.
- **3. Pulp Fiction (`en`, `680`):** `222` lists (`4.23%`); top query languages `en 58.1%, ta 4.5%, it 4.1%, es 3.6%`; top query genres `Crime 73.0%, Comedy 57.7%, Thriller 45.0%, Action 37.8%`; `QUALITY_WEIGHT=0`: `42`; `SAME_LANGUAGE_BONUS=0`: `242`.
- **4. Memories of Murder (`ko`, `11423`):** `193` lists (`3.68%`); top query languages `ko 36.3%, en 11.9%, ml 5.7%, sv 5.2%`; top query genres `Thriller 78.8%, Crime 65.3%, Drama 58.5%, Action 31.1%`; `QUALITY_WEIGHT=0`: `61`; `SAME_LANGUAGE_BONUS=0`: `212`.
- **5. Hi Nanna (`te`, `1068452`):** `172` lists (`3.28%`); top query languages `te 12.8%, en 8.7%, ml 8.7%, tr 8.7%`; top query genres `Drama 77.3%, Romance 58.7%, Comedy 45.9%, Family 25.0%`; `QUALITY_WEIGHT=0`: `49`; `SAME_LANGUAGE_BONUS=0`: `170`.
- **6. Drishyam (`hi`, `352173`):** `165` lists (`3.14%`); top query languages `en 23.6%, ml 13.3%, ta 10.9%, hi 9.7%`; top query genres `Thriller 90.9%, Crime 70.9%, Drama 30.9%, Mystery 26.1%`; `QUALITY_WEIGHT=0`: `41`; `SAME_LANGUAGE_BONUS=0`: `163`.
- **7. Death Whisperer (`th`, `1134433`):** `162` lists (`3.09%`); top query languages `en 29.0%, th 21.6%, id 14.8%, ko 6.2%`; top query genres `Horror 96.3%, Thriller 69.1%, Mystery 13.0%, Drama 12.3%`; `QUALITY_WEIGHT=0`: `58`; `SAME_LANGUAGE_BONUS=0`: `159`.
- **8. Dilwale Dulhania Le Jayenge (`hi`, `19404`):** `160` lists (`3.05%`); top query languages `hi 25.0%, ml 25.0%, te 22.5%, ta 8.1%`; top query genres `Drama 71.2%, Comedy 56.9%, Romance 56.2%, Action 18.1%`; `QUALITY_WEIGHT=0`: `45`; `SAME_LANGUAGE_BONUS=0`: `159`.
- **9. Jab We Met (`hi`, `11807`):** `158` lists (`3.01%`); top query languages `hi 19.0%, en 12.0%, te 8.2%, ta 7.6%`; top query genres `Romance 88.6%, Comedy 78.5%, Drama 67.1%, Action 4.4%`; `QUALITY_WEIGHT=0`: `75`; `SAME_LANGUAGE_BONUS=0`: `150`.
- **10. The Night Comes For Us (`id`, `449992`):** `156` lists (`2.97%`); top query languages `en 32.1%, ko 10.3%, id 8.3%, ta 7.1%`; top query genres `Action 89.7%, Thriller 85.9%, Crime 64.7%, Drama 17.3%`; `QUALITY_WEIGHT=0`: `50`; `SAME_LANGUAGE_BONUS=0`: `184`.
- **11. Eega (`te`, `148265`):** `150` lists (`2.86%`); top query languages `te 32.7%, ml 18.7%, ta 11.3%, hi 8.0%`; top query genres `Comedy 66.0%, Romance 50.0%, Action 45.3%, Drama 37.3%`; `QUALITY_WEIGHT=0`: `32`; `SAME_LANGUAGE_BONUS=0`: `142`.
- **12. A Man Called Ove (`sv`, `348678`):** `149` lists (`2.84%`); top query languages `en 20.1%, tr 13.4%, sv 9.4%, de 8.1%`; top query genres `Comedy 93.3%, Drama 74.5%, Romance 16.1%, Fantasy 4.0%`; `QUALITY_WEIGHT=0`: `29`; `SAME_LANGUAGE_BONUS=0`: `165`.
- **13. The Raid 2 (`id`, `180299`):** `142` lists (`2.70%`); top query languages `en 17.6%, ta 17.6%, hi 11.3%, te 11.3%`; top query genres `Action 91.5%, Crime 68.3%, Thriller 67.6%, Comedy 19.7%`; `QUALITY_WEIGHT=0`: `18`; `SAME_LANGUAGE_BONUS=0`: `181`.
- **14. The Shadow Strays (`id`, `1151949`):** `140` lists (`2.67%`); top query languages `en 40.0%, id 7.9%, ko 7.1%, th 7.1%`; top query genres `Action 90.7%, Thriller 80.7%, Crime 59.3%, Drama 20.0%`; `QUALITY_WEIGHT=0`: `34`; `SAME_LANGUAGE_BONUS=0`: `155`.
- **15. Hereditary (`en`, `493922`):** `134` lists (`2.55%`); top query languages `en 44.0%, id 15.7%, ko 6.0%, th 6.0%`; top query genres `Horror 94.0%, Thriller 61.2%, Mystery 52.2%, Drama 13.4%`; `QUALITY_WEIGHT=0`: `48`; `SAME_LANGUAGE_BONUS=0`: `146`.
- **16. The Usual Suspects (`en`, `629`):** `131` lists (`2.49%`); top query languages `en 77.1%, es 3.1%, sv 3.1%, pl 2.3%`; top query genres `Crime 80.9%, Thriller 80.2%, Drama 60.3%, Action 19.8%`; `QUALITY_WEIGHT=0`: `56`; `SAME_LANGUAGE_BONUS=0`: `140`.
- **17. Paper Lives (`tr`, `785534`):** `129` lists (`2.46%`); top query languages `tr 51.9%, pl 6.2%, pt 5.4%, ml 3.9%`; top query genres `Drama 96.1%, Comedy 23.3%, Romance 15.5%, Action 8.5%`; `QUALITY_WEIGHT=0`: `51`; `SAME_LANGUAGE_BONUS=0`: `133`.
- **18. Heat (`en`, `949`):** `127` lists (`2.42%`); top query languages `en 61.4%, sv 5.5%, pl 5.5%, ta 4.7%`; top query genres `Crime 84.3%, Action 62.2%, Drama 40.2%, Comedy 39.4%`; `QUALITY_WEIGHT=0`: `38`; `SAME_LANGUAGE_BONUS=0`: `139`.
- **19. Reservoir Dogs (`en`, `500`):** `120` lists (`2.29%`); top query languages `en 50.8%, sv 8.3%, hi 5.8%, es 5.0%`; top query genres `Crime 88.3%, Thriller 66.7%, Action 30.0%, Comedy 28.3%`; `QUALITY_WEIGHT=0`: `35`; `SAME_LANGUAGE_BONUS=0`: `124`.
- **20. Insidious (`en`, `49018`):** `117` lists (`2.23%`); top query languages `en 38.5%, id 17.1%, th 11.1%, es 5.1%`; top query genres `Horror 96.6%, Thriller 66.7%, Mystery 20.5%, Drama 14.5%`; `QUALITY_WEIGHT=0`: `65`; `SAME_LANGUAGE_BONUS=0`: `130`.

## Step 4 — `HUBNESS_FIX = True` (Kept `False` by Default)

Formula: `adjusted similarity = 2 × sim(q, c) − r_c`, where `r_c` is film `c`'s mean cosine similarity to its `10` nearest neighbours (computed once per catalog).

- **Label-free comparison (`HUBNESS_FIX=True` vs Default):**
  - Coverage: `97.35%` (`5,112 / 5,251`) vs `83.93%` (`4,407 / 5,251`) — **now passes ≥ 85%**
  - Top hub (*The Man from Nowhere*): `147` lists (`2.80%`) vs `472` lists (`8.99%`) — **now passes ≤ 3%**, zero films exceed `3%`
  - Gini coefficient: `0.4319` vs `0.6617`
  - Average distinct genres per list: `6.33` vs `5.72`
  - Average distinct languages per list: `4.03` vs `3.98`
  - Same-language share (non-English): `36.05%` vs `38.41%`
  - Low-vote share: `4.82%` (`2,487 / 51,625`) vs `2.60%` (`1,363 / 52,506`) — **now fails ≤ 4% target**
  - Average list length: `9.83` vs `10.00`
  - Films with `< 5` recommendations: `72` vs `0`
  - `check_all` violations: `0` vs `0`
- **Gold set (`n=10` queries, human-marked):**
  - Main-list hits: `15 / 35` (`42.86%`, 95% CI `25.64%–62.86%`) vs `17 / 35` (`48.57%`, 95% CI `32.50%–65.38%`)
  - Violations: `0`
- **20 human-marked films — effect on app's existing marked picks (human-marked):**
  - Marked-good picks kept in top 10: `59 / 76` (`17` dropped)
  - Marked-bad picks removed from top 10: `9 / 23` (`14` remain)
- **New unmarked picks entering the top 10 under `HUBNESS_FIX=True` (unmarked — NOT counted as good or bad):**
  - *Toy Story 2 (1999, en)*: My Life as a Zucchini (2016), A Bug's Life (1998)
  - *Southpaw (2015, en)*: Rocky Balboa (2006), Alappuzha Gymkhana (2025)
  - *Monsters University (2013, en)*: Look Back (2024), Soul (2020), Inside Out 2 (2024)
  - *Anchorman 2: The Legend Continues (2013, en)*: Scary Movie 3 (2003), Groundhog Day (1993), This Is the End (2013), Internet - The Movie (2017), The Other Guys (2010)
  - *Edward Scissorhands (1990, en)*: Happy as Lazzaro (2018), The Shape of Water (2017), The Village (2004)
  - *Glass Onion: A Knives Out Mystery (2022, en)*: Caché (2005), The Invisible Guest (2017), Deep Red (1975), Breathless (1960), Maharaja (2024)
  - *Enchanted (2007, en)*: Mirror Mirror (2012), The Princess Diaries (2001), Tangled (2010)
  - *Lord of War (2005, en)*: The Grand Budapest Hotel (2014), Bridge of Spies (2015), Eastern Promises (2007), Nobody (2021), Blood Diamond (2006)
  - *Hotel Transylvania 2 (2015, en)*: Hui Buh: The Castle Ghost (2006), ParaNorman (2012)
  - *Lightyear (2022, en)*: Space Pirate Captain Harlock (2013), The Super Mario Galaxy Movie (2026), Stand by Me Doraemon (2014), Return (2008)
  - *Manam (2014, te)*: ...Re (2016), Out of the Clear Blue Sky (2019), Spring, Summer, Fall, Winter... and Spring (2003), Uncle Boonmee Who Can Recall His Past Lives (2010), Dasavatharam (2008)
  - *The Hunger Games: Mockingjay - Part 2 (2015, en)*: The Huntsman: Winter's War (2016), Ender's Game (2013), Maze Runner: The Scorch Trials (2015)
  - *Daddy's Home 2 (2017, en)*: Jingle All the Way (1996), The Holiday (2006)
  - *Oopiri (2016, te)*: Life Feels Good (2013), Oh My Kadavule (2020), Big World (2024), Josee, the Tiger and the Fish (2020)
  - *Oz the Great and Powerful (2013, en)*: Wicked (2024), Into the Woods (2014), Mary and The Witch's Flower (2017)
  - *Get Hard (2015, en)*: The Longest Yard (2005), Good Time (2017), Sleepers (1996), Catch Me If You Can (2002)
  - *The Gift (2015, en)*: Panic Room (2002), Blue Jasmine (2013), A Man Called Otto (2022), A Simple Favor (2018)
  - *Dark Shadows (2012, en)*: Vampyr (1932), Death Becomes Her (1992)
  - *Ala Vaikunthapurramuloo (2020, te)*: Vishwanath & Sons (2026), Only You (2014), Like Father, Like Son (2013), Brink of Life (1958), Cemara's Family (2019)
- **Decision:** Keep `HUBNESS_FIX = False` by default. It fixes coverage and hub concentration dramatically, but violates the `4%` low-vote limit (`4.82%`), increases short lists (`0 → 72`), loses `2` gold-set hits, and swaps out `17` marked-good picks.

## What These Samples Can and Can't Show

- **What they can show:**
  - Exact, deterministic catalog-wide safety (`0` violations), coverage, diversity, Gini concentration, and hub frequency across all `5,251` films.
  - Strong evidence that `QUALITY_WEIGHT = 0.15` causes most hub concentration (every top-20 hub drops sharply when set to `0`).
  - Clear evidence that raw CSLS hubness adjustment (`2 × sim − r_c`) trades hub concentration for more low-vote films (`4.82%`) and fewer matches passing the minimum similarity cutoff (`72` lists under 5).
  - For English films (`n=17`), the app meaningfully outperforms the popularity baseline (`+18.11` pts, 95% CI `+1.58` to `+35.25` pts).
- **What they can't show:**
  - Overall statistical significance against the baseline (`+12.12` pts, 95% CI `-3.00` to `+28.28` pts crosses zero with `n=20`).
  - Reliable quality for South Indian cinema (`n=3` films only) or non-English languages outside English.
  - Whether the new unmarked picks under `HUBNESS_FIX=True` are better or worse than the ones they replaced (human review is required).
  - Recall@K or NDCG (requires at least `30` labelled queries with `5+` labelled items each).
