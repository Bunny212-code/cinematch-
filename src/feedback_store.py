"""Supabase Auth token verification and RLS-enforced user_film_feedback storage."""

import os
import requests

VALID_FEEDBACK_STATUSES = {"like", "dislike", "not_interested"}


def _get_supabase_config() -> tuple[str, str]:
    """Read Supabase URL and public/service API key from env without logging secrets."""
    url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    # Anon/publishable key is preferred for user-scoped calls; falls back to service key on server
    api_key = (
        os.getenv("SUPABASE_ANON_KEY", "").strip()
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    )
    if not url or not api_key:
        raise RuntimeError(
            "Supabase auth is not configured on this server. "
            "Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (or SUPABASE_ANON_KEY)."
        )
    return url, api_key


def verify_supabase_token(access_token: str) -> dict | None:
    """Verify a Supabase JWT via /auth/v1/user. Returns {'user_id', 'email'} or None."""
    if not access_token:
        return None
    base_url, api_key = _get_supabase_config()
    try:
        resp = requests.get(
            f"{base_url}/auth/v1/user",
            headers={
                "apikey": api_key,
                "Authorization": f"Bearer {access_token}",
            },
            timeout=10,
        )
    except requests.RequestException:
        return None
    if resp.status_code != 200:
        return None
    data = resp.json()
    user_id = data.get("id")
    if not user_id:
        return None
    return {"user_id": str(user_id), "email": str(data.get("email") or "")}


class SupabaseFeedbackStore:
    """Stores per-user feedback in Postgres using the user's own JWT so RLS is always enforced."""

    def _headers(self, api_key: str, access_token: str, prefer: str | None = None) -> dict:
        headers = {
            "apikey": api_key,
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def list_feedback(self, user_id: str, access_token: str) -> list[dict]:
        base_url, api_key = _get_supabase_config()
        resp = requests.get(
            f"{base_url}/rest/v1/user_film_feedback",
            headers=self._headers(api_key, access_token),
            params={
                "select": "tmdb_id,status,created_at",
                "user_id": f"eq.{user_id}",
                "order": "created_at.desc",
            },
            timeout=15,
        )
        if resp.status_code != 200:
            detail = resp.text[:200].replace("\n", " ").strip()
            raise RuntimeError(f"Failed to load feedback (HTTP {resp.status_code}: {detail}).")
        return resp.json()

    def set_feedback(
        self, user_id: str, access_token: str, tmdb_id: int, status: str
    ) -> dict:
        base_url, api_key = _get_supabase_config()
        resp = requests.post(
            f"{base_url}/rest/v1/user_film_feedback",
            headers=self._headers(
                api_key,
                access_token,
                prefer="resolution=merge-duplicates,return=representation",
            ),
            params={"on_conflict": "user_id,tmdb_id"},
            json={
                "user_id": user_id,
                "tmdb_id": int(tmdb_id),
                "status": status,
            },
            timeout=15,
        )
        if resp.status_code not in (200, 201):
            detail = resp.text[:200].replace("\n", " ").strip()
            raise RuntimeError(f"Failed to save feedback (HTTP {resp.status_code}: {detail}).")
        rows = resp.json()
        return rows[0] if rows else {"tmdb_id": int(tmdb_id), "status": status}

    def delete_feedback(self, user_id: str, access_token: str, tmdb_id: int) -> None:
        base_url, api_key = _get_supabase_config()
        resp = requests.delete(
            f"{base_url}/rest/v1/user_film_feedback",
            headers=self._headers(api_key, access_token),
            params={
                "user_id": f"eq.{user_id}",
                "tmdb_id": f"eq.{int(tmdb_id)}",
            },
            timeout=15,
        )
        if resp.status_code not in (200, 204):
            detail = resp.text[:200].replace("\n", " ").strip()
            raise RuntimeError(f"Failed to delete feedback (HTTP {resp.status_code}: {detail}).")

    def delete_all_feedback(self, user_id: str, access_token: str) -> None:
        """Delete all feedback rows belonging to the user using their JWT (RLS enforced)."""
        base_url, api_key = _get_supabase_config()
        resp = requests.delete(
            f"{base_url}/rest/v1/user_film_feedback",
            headers=self._headers(api_key, access_token),
            params={"user_id": f"eq.{user_id}"},
            timeout=15,
        )
        if resp.status_code not in (200, 204):
            detail = resp.text[:200].replace("\n", " ").strip()
            raise RuntimeError(
                f"Failed to delete user feedback (HTTP {resp.status_code}: {detail})."
            )

    def delete_auth_user(self, user_id: str) -> None:
        """Delete the user account via Supabase Admin Auth API (requires SUPABASE_SERVICE_ROLE_KEY)."""
        base_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
        service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        if not base_url or not service_key:
            raise RuntimeError(
                "Account deletion requires SUPABASE_SERVICE_ROLE_KEY on the server."
            )
        headers = {"apikey": service_key}
        # Legacy service_role keys are JWTs (eyJ...); new sb_secret_ keys must not be sent as Bearer JWT
        if service_key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {service_key}"
        resp = requests.delete(
            f"{base_url}/auth/v1/admin/users/{user_id}",
            headers=headers,
            timeout=15,
        )
        if resp.status_code not in (200, 204):
            detail = resp.text[:200].replace("\n", " ").strip()
            raise RuntimeError(
                f"Failed to delete account (HTTP {resp.status_code}: {detail})."
            )
