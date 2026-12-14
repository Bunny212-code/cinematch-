"""Build normalized sentence-transformer embeddings for all films in data/films_clean_v2.csv."""

from pathlib import Path
import sys

import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

INPUT_PATH = Path("data") / "films_clean_v2.csv"
EMBEDDINGS_PATH = Path("data") / "features" / "embeddings_v1.npy"
IDS_PATH = Path("data") / "features" / "film_ids_v1.csv"
MODEL_NAME = "all-MiniLM-L6-v2"


def build_film_text(row: pd.Series) -> str:
    """Build 'Genres: ... Keywords: ... Overview: ...' leaving out any empty part."""
    parts: list[str] = []
    for label, col in (
        ("Genres", "genres"),
        ("Keywords", "keywords"),
        ("Overview", "overview"),
    ):
        val = "" if pd.isna(row[col]) else str(row[col]).strip()
        if val:
            parts.append(f"{label}: {val}")
    return ". ".join(parts)


def main() -> None:
    """Encode film texts with all-MiniLM-L6-v2 and save vectors and matching tmdb_ids."""
    if not INPUT_PATH.exists():
        print(f"Error: {INPUT_PATH} not found.")
        sys.exit(1)

    df = pd.read_csv(INPUT_PATH)
    texts = df.apply(build_film_text, axis=1).tolist()

    print(f"Loaded {len(df)} films from {INPUT_PATH}.")
    print(f"Loading model '{MODEL_NAME}' and encoding texts...")
    model = SentenceTransformer(MODEL_NAME)
    embeddings = model.encode(
        texts,
        batch_size=64,
        show_progress_bar=True,
        normalize_embeddings=True,
        convert_to_numpy=True,
    ).astype(np.float32)

    EMBEDDINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    np.save(EMBEDDINGS_PATH, embeddings)
    df[["tmdb_id"]].to_csv(IDS_PATH, index=False, encoding="utf-8")

    print(f"Saved embeddings {embeddings.shape} to {EMBEDDINGS_PATH}")
    print(f"Saved matching IDs ({len(df)}) to {IDS_PATH}")


if __name__ == "__main__":
    main()
