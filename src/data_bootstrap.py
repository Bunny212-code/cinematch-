"""Download required runtime data files from a private Supabase Storage bucket if missing.

Secrets are read strictly from environment variables and are never printed:
  - SUPABASE_URL
  - SUPABASE_SERVICE_ROLE_KEY
  - SUPABASE_DATA_BUCKET (optional, default: 'cinematch-data')
"""

import os
from pathlib import Path
import requests

# Required files that are gitignored in this repository
REQUIRED_RUNTIME_FILES: list[tuple[str, str]] = [
    ("films_clean_v2.csv", "data/films_clean_v2.csv"),
    ("films_with_images_v2.csv", "data/films_with_images_v2.csv"),
    ("embeddings_v2.npy", "data/features/embeddings_v2.npy"),
    ("film_ids_v1.csv", "data/features/film_ids_v1.csv"),
]

# Optional rule files (already tracked in Git, downloaded only if somehow missing)
OPTIONAL_RULE_FILES: list[tuple[str, str]] = [
    ("blocklist.csv", "data/blocklist.csv"),
    ("audience_overrides.csv", "data/audience_overrides.csv"),
    ("remakes.csv", "data/remakes.csv"),
]


def _download_from_supabase(
    base_url: str,
    service_key: str,
    bucket: str,
    object_name: str,
    dest: Path,
) -> None:
    """Download one object from a private Supabase Storage bucket."""
    url = f"{base_url.rstrip('/')}/storage/v1/object/authenticated/{bucket}/{object_name}"
    headers = {"apikey": service_key}
    # Legacy service_role keys are JWTs (eyJ...); new sb_secret_ keys must not be sent as Bearer JWT
    if service_key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {service_key}"
    resp = requests.get(url, headers=headers, stream=True, timeout=60)
    if resp.status_code != 200:
        detail = resp.text[:200].replace("\n", " ").strip()
        raise RuntimeError(
            f"Failed to download '{object_name}' from Supabase bucket '{bucket}' "
            f"(HTTP {resp.status_code}: {detail}). Check bucket name, file name, and Render env vars."
        )
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".tmp")
    with open(tmp_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=1024 * 1024):
            if chunk:
                f.write(chunk)
    tmp_path.replace(dest)


def ensure_runtime_data() -> None:
    """Ensure all runtime data files exist locally; download missing ones from Supabase."""
    missing_required = [
        (obj, Path(local))
        for obj, local in REQUIRED_RUNTIME_FILES
        if not Path(local).exists()
    ]
    missing_optional = [
        (obj, Path(local))
        for obj, local in OPTIONAL_RULE_FILES
        if not Path(local).exists()
    ]

    if not missing_required and not missing_optional:
        return

    base_url = os.getenv("SUPABASE_URL", "").strip()
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    bucket = os.getenv("SUPABASE_DATA_BUCKET", "cinematch-data").strip() or "cinematch-data"

    if missing_required and (not base_url or not service_key):
        names = ", ".join(str(p) for _, p in missing_required)
        raise RuntimeError(
            f"Missing required runtime data files: {names}. "
            "Set SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, and SUPABASE_DATA_BUCKET "
            "in your environment variables so the API can download them on startup."
        )

    for obj_name, local_path in missing_required:
        print(f"Downloading required data file: {obj_name} -> {local_path}")
        _download_from_supabase(base_url, service_key, bucket, obj_name, local_path)

    for obj_name, local_path in missing_optional:
        try:
            print(f"Downloading optional rule file: {obj_name} -> {local_path}")
            _download_from_supabase(base_url, service_key, bucket, obj_name, local_path)
        except Exception as exc:
            print(f"Warning: could not download optional file '{obj_name}': {exc}")
