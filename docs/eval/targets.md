# CineMatch Phase 5, Task 1 — Evaluation Targets

Targets agreed before running the Phase 5, Task 1 evaluation:

- **(a) Safety (label-free):** `0` violations in `check_all` (self-recommendations, audience mismatches, duplicate IDs, franchise-cap violations, weak-metadata leaks).
- **(b) Catalog coverage (label-free):** At least `85%` of the 5,251 catalog films appear in at least one top-10 recommendation list.
- **(c) Hub concentration (label-free):** No single film appears in more than `3%` of all recommendation lists (at most `157` of `5,251` lists).
- **(d) Low-vote share (label-free):** Low-vote films account for at most `4%` of all top-10 recommendation slots.
- **(e) Human-marked precision (human-marked):** Precision@5 of the app's own picks is at least `70%`, with a lead over the popularity baseline of at least `10` percentage points.
- **(f) Uncertainty & sample reporting:** Every group result is reported with its sample size (`n`) and a `95%` bootstrap confidence interval.
