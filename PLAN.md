# PLAN.md: Film Recommendation System

Read this file at the start of every session. Follow it strictly.

## Project goal

A professional, Netflix-style film recommendation website with a global catalog. The user either lists films they like or searches for a film, and the system recommends related films.

Top priority: **precision over quantity**. If the system is not confident, it shows fewer recommendations instead of bad ones. A recommendation must never be unrelated to the input film.

## About the developer (important)

The developer is a beginner in coding, data science, and math, and works solo. Therefore:

- Work on **one small task at a time**. Never build several phases at once.
- After every task, **explain in simple words** what the code does and why, as if to a beginner. Avoid jargon, or define it right away.
- Prefer well-known libraries over custom algorithms.
- Keep code simple, readable, and commented.
- If a task is big, split it and ask before proceeding.

## Rules for the AI agent

1. Do only the current task. Do not jump ahead to later phases.
2. Never put API keys or secrets in code. Use a `.env` file that is listed in `.gitignore`.
3. Before installing many packages, rewriting many files, or changing the architecture, stop and ask for confirmation, with a reason.
4. Every feature gets a simple test or a check script.
5. Never invent film data. All film data comes from the real sources in the data plan.
6. Keep the project folder organized (`data/`, `src/`, `notebooks/`, `tests/`, `docs/`).
7. Suggest a Git commit message after every working step.
8. Record decisions and explanations in `NOTES.md`.

## Tech stack

- Python for data and the recommender (pandas, scikit-learn, sentence-transformers)
- PostgreSQL later, with pgvector for similarity search (start with CSV or SQLite)
- FastAPI for the backend API
- React or Next.js for the website
- Google Colab for heavy one-time computing, such as embedding thousands of plots

## Data sources

- Film metadata: TMDB API (check commercial-use terms and attribution before the client launch)
- Ratings for development and benchmarking: MovieLens (non-commercial license, so for development only)
- Own ratings: collected through onboarding and rating widgets on the site

## Quality gate for recommendable films

A film can be recommended only if it has all of these:
- a real plot overview (not empty or tiny)
- genres and a language
- a minimum number of votes
- a clean, deduplicated ID

Films that fail remain searchable but are never recommended.

## Strict relevance guardrails

- Minimum similarity threshold. Below it, show fewer results.
- Language, age-rating, and already-seen filters.
- Franchise and remake rules defined explicitly.
- Popularity-bias control so world cinema is not drowned out.
- A confidence score and a short explanation for every recommendation.
- A blocklist and manual override file for fixing bad matches without retraining.

## Roadmap

### Phase 1: Data foundation (Complete — `2026-12-14`)

Tasks, one at a time:
1. [x] Project setup: folder structure, virtual environment, `.gitignore`, `.env` with a placeholder key.
2. [x] Fetch 500 popular films from TMDB and save them to a CSV (title, original title, year, languages, genres, overview, cast, director, vote count, TMDB ID).
3. [x] Look at the data: how many rows, how many missing plots, any duplicates.
4. [x] Cleaning script: apply the quality gate, remove duplicates, normalize languages and genres.
5. [x] Scale the fetch up gradually (5k, then 10k to 20k quality films) — fetched 5,254 films across 22 languages in `data/films_raw_v2.csv`.
6. [x] Save a versioned snapshot of the cleaned data — final dataset: `data/snapshots/films_clean_v2_2026-12-14_r6.csv` (5,251 clean films, identical to `data/films_clean_v2.csv`).

Exit check: Passed — clean dataset with documented counts and rules in `NOTES.md`. Phase 2 should read from `data/snapshots/films_clean_v2_2026-12-14_r6.csv` (or `data/films_clean_v2.csv`).

### Phase 2: Content-based engine

Tasks:
1. [x] Turn each film (plot, genres, keywords) into a vector using a multilingual sentence-transformer model (run in Colab).
2. [x] Save the vectors.
3. [x] Write a function: given a film, find the most similar films using cosine similarity.
4. [x] Add the similarity threshold and filters.
5. [x] Add a short "reason" to each result (shared director, genres, themes).
6. [ ] partly done: human check of 20 English and Telugu films done, South Indian and the rest of the blind sheet pending.

Exit check: spot checks look right, and results beat a "most popular films" baseline.

### Phase 3: API and search

Tasks:
1. [x] FastAPI endpoint: given a film ID, return recommendations with reasons and confidence.
2. [x] Search endpoint with typo tolerance.
3. [x] Cache precomputed "more like this" lists.
4. [x] Tests for the endpoints.

Exit check: Passed — fast, cached, tested endpoints (25/25 pytest tests), TMDB image paths fetched (`data/films_with_images_v2.csv`), `GET /film/{tmdb_id}` and attribution ready for Phase 4.

### Phase 4: Website MVP

Tasks:
1. [x] Pages: home (For you), search results, film detail with "More like this", browse, my list, not interested, about & credits.
2. [x] Onboarding: pick 5 to 10 liked films.
3. [x] Accounts (email/password + magic link login), likes, dislikes, "not interested", and account deletion (`DELETE /me`).
4. [x] Deploy on free tiers (Vercel frontend + Render backend + Supabase Auth/Postgres/Storage).

Exit check: deployed site that works end to end (all 9 pages complete; place official TMDB logo SVG at `web/public/tmdb-logo.svg`).

### Phase 5: Evaluation report

1. [x] Offline metrics: label-free metrics, coverage, Gini, diversity, hub-film analysis, `HUBNESS_FIX` and penalty-only `HUBNESS_PENALTY` flags (kept off by default), and bootstrap CIs (`docs/eval/phase5_task1.md`, `docs/eval/hub_followup.md`). Recall@K/NDCG deferred until ≥30 labelled queries exist.
2. [ ] Human review of a sample of recommendations.
3. [ ] Write the report with results against agreed targets.

### Later releases

- Release 2: item-based collaborative filtering and a hybrid blend, once real ratings exist.
- Release 3: matrix factorization for personalization, catalog expansion in gated batches, admin dashboard, monitoring, A/B testing support.

## Learning path (concepts to understand before each phase)

- Before Phase 1: what an API is, what a CSV is, what a dataframe is.
- Before Phase 2: what a vector is, what an embedding is, what cosine similarity means.
- Before Phase 3: what an API endpoint is, what caching is.
- Before Release 2: what a rating matrix is, what "people who liked X also liked Y" means mathematically.
- Evaluation: what precision and recall mean, in plain words.

## Definition of done for each task

- It runs without errors.
- A check or test exists.
- It is explained in `NOTES.md` in simple words.
- It is committed to Git.
