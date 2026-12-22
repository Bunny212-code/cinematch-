# CineMatch

A dark, serif-styled, global film recommendation site built with **FastAPI**, **scikit-learn / precomputed embeddings**, and **React + Vite + Tailwind CSS**.

> This product uses the TMDB API but is not endorsed or certified by TMDB.

## Run locally

**Backend (Terminal 1):**
```powershell
cd C:\fds-pro-t2
.\.venv\Scripts\python.exe -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --reload
```

**Frontend (Terminal 2):**
```powershell
cd C:\fds-pro-t2\web
npm run dev -- --host 127.0.0.1 --port 5173
```

## How to deploy

### 1. Supabase (Private Storage bucket for runtime data)
1. Create a free Supabase project.
2. Go to **Storage → New bucket**, name it `cinematch-data`, and keep **Public bucket OFF (private)**.
3. Upload these 4 required files (all gitignored):
   - `data/films_clean_v2.csv`
   - `data/films_with_images_v2.csv`
   - `data/features/embeddings_v2.npy`
   - `data/features/film_ids_v1.csv`
4. Copy your **Project URL** (`SUPABASE_URL`) and **service_role key** (`SUPABASE_SERVICE_ROLE_KEY`). Never paste the service key into frontend code or Git.

### 2. Render (Backend API — free tier)
1. Connect your GitHub repo on Render and create a **Web Service** (uses `render.yaml`).
   - Build command: `pip install -r requirements-prod.txt`
   - Start command: `uvicorn src.api:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/health`
2. Add these environment variables on Render:
   - `SUPABASE_URL`
   - `SUPABASE_SERVICE_ROLE_KEY`
   - `SUPABASE_DATA_BUCKET=cinematch-data`
   - `CORS_ORIGINS=https://your-vercel-app.vercel.app` (exact domain, no trailing slash, no `*`)
3. Wait for `/health` to return `{"status":"ok","films_loaded":5251}`.

### 3. Vercel (Frontend — free tier)
1. Import the same GitHub repo on Vercel.
2. Set **Root Directory** to `web`.
3. Add environment variable:
   - `VITE_API_BASE_URL=https://your-render-service.onrender.com`
4. Deploy. `web/vercel.json` handles client-side routes so refreshing `/film/157336`, `/search`, or `/browse` never 404s.

### Waking up the free backend
Render's free tier sleeps after ~15 minutes of inactivity, so the first request after a break takes **30–60 seconds**. The frontend shows a friendly *"Waking up the server…"* banner during slow requests. You can also open `https://your-render-service.onrender.com/health` once before sharing a demo link.
