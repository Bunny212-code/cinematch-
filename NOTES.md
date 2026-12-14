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
