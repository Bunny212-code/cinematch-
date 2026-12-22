# Film Recommendation API (`src/api.py`)

FastAPI backend serving film search, film details, and content-based recommendations from `data/films_clean_v2.csv`, `data/films_with_images_v2.csv`, and `data/features/embeddings_v2.npy`. Data and embeddings are loaded once at startup. Raw similarity and score values are never returned.

> **Attribution:** This product uses the TMDB API but is not endorsed or certified by TMDB.

CORS is enabled for `http://localhost:5173` and `http://localhost:3000`.

## Start the server

Activate `.venv` and run:

```powershell
uvicorn src.api:app --reload
```

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

---

## Endpoints

### 1. `GET /health`

Returns server status and the number of loaded films.

**Example request:**
```text
GET http://127.0.0.1:8000/health
```

**Example response (`200 OK`):**
```json
{
  "status": "ok",
  "films_loaded": 5251
}
```

---

### 2. `GET /search?q=...&limit=10`

Searches films by `title` and `original_title` with case-insensitive, accent-insensitive, punctuation-insensitive, and typo-tolerant matching (`difflib.SequenceMatcher`, threshold `0.72`). Results are ranked by match tier (exact → prefix → substring → fuzzy) and then by `vote_count` descending.

- `q` (required, string): search query.
- `limit` (optional, int `1`–`50`, default `10`): maximum number of results.

**Example request:**
```text
GET http://127.0.0.1:8000/search?q=toy%20story&limit=2
```

**Example response (`200 OK`):**
```json
{
  "query": "toy story",
  "results": [
    {
      "tmdb_id": 862,
      "title": "Toy Story",
      "year": 1995,
      "language": "en",
      "audience": "family"
    },
    {
      "tmdb_id": 10193,
      "title": "Toy Story 3",
      "year": 2010,
      "language": "en",
      "audience": "family"
    }
  ]
}
```

---

### 3. `GET /recommend/{tmdb_id}`

Returns recommendations and related lists using `recommend()` unchanged.

- `tmdb_id` (path, int): TMDB film ID (`404` if unknown).
- `n` (optional, int `1`–`20`, default `10`): max items in `recommendations`.
- `languages` (optional, string): comma-separated ISO codes (e.g., `hi,te`).
- `max_audience` (optional, string): one of `family`, `general`, `mature`, `explicit` (`422` if invalid).
- `exclude_ids` (optional, string): comma-separated TMDB IDs to exclude (e.g., `1,2`).

**Example request:**
```text
GET http://127.0.0.1:8000/recommend/862?n=3
```

**Example response (`200 OK`):**
```json
{
  "query": {
    "tmdb_id": 862,
    "title": "Toy Story",
    "year": 1995,
    "language": "en",
    "audience": "family",
    "limited_data": false
  },
  "recommendations": [
    {
      "tmdb_id": 137106,
      "title": "The Lego Movie",
      "year": 2014,
      "language": "en",
      "genres": ["Adventure", "Animation", "Comedy", "Family", "Fantasy"],
      "audience": "family",
      "confidence": "high",
      "reason": "Shares: Adventure, Animation, Comedy, Family | Keywords: villain, 3d animation | Language: en",
      "fallback": false,
      "low_votes": false
    }
  ],
  "same_language": [],
  "same_franchise": [
    {
      "tmdb_id": 863,
      "title": "Toy Story 2",
      "year": 1999,
      "language": "en",
      "genres": ["Animation", "Comedy", "Family"],
      "audience": "family",
      "confidence": "high",
      "reason": "Shares: Animation, Comedy, Family | Keywords: toy comes to life, buddy | Director: John Lasseter | Cast: Don Rickles, Tim Allen, Tom Hanks | Language: en",
      "fallback": false,
      "low_votes": false
    }
  ],
  "other_versions": []
}
```


---

### 4. `GET /film/{tmdb_id}`

Returns metadata and full TMDB image URLs (`w500` poster, `w1280` backdrop) for a single film. Returns `404` if `tmdb_id` is not in the catalog.

**Example request:**
```text
GET http://127.0.0.1:8000/film/862
```

**Example response (`200 OK`):**
```json
{
  "tmdb_id": 862,
  "title": "Toy Story",
  "year": 1995,
  "language": "en",
  "genres": ["Animation", "Adventure", "Family", "Comedy"],
  "overview": "Led by Woody, Andy's toys live happily in his room...",
  "runtime": 81,
  "rating": 8.0,
  "poster_url": "https://image.tmdb.org/t/p/w500/uXDfjJbdP4ijW5hWSBrPrlKpxab.jpg",
  "backdrop_url": "https://image.tmdb.org/t/p/w1280/lxD5ak7BOoinRNehOCA85CQ8ubr.jpg",
  "director": "John Lasseter",
  "top_cast": ["Tom Hanks", "Tim Allen", "Don Rickles", "Jim Varney", "Wallace Shawn"]
}
```
