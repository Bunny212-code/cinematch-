"""Tests for the FastAPI backend (src/api.py)."""

from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.api import app


@pytest.fixture(scope="module")
def client():
    """Start TestClient once per module so lifespan loads catalog once."""
    with TestClient(app) as c:
        yield c


def _assert_no_raw_scores(obj) -> None:
    """Recursively verify no dict contains 'similarity' or 'score' keys."""
    if isinstance(obj, dict):
        assert "similarity" not in obj, f"Forbidden key 'similarity' found in {obj}"
        assert "score" not in obj, f"Forbidden key 'score' found in {obj}"
        for val in obj.values():
            _assert_no_raw_scores(val)
    elif isinstance(obj, list):
        for item in obj:
            _assert_no_raw_scores(item)


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["films_loaded"] == 5251


def test_search_toy_story(client):
    resp = client.get("/search", params={"q": "toy story", "limit": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["results"]) >= 1
    assert data["results"][0]["title"] == "Toy Story"
    _assert_no_raw_scores(data)


def test_recommend_excludes_self_and_no_raw_scores(client):
    resp = client.get("/recommend/862")
    assert resp.status_code == 200
    data = resp.json()
    assert data["query"]["tmdb_id"] == 862
    for key in ("recommendations", "same_language", "same_franchise", "other_versions"):
        assert all(item["tmdb_id"] != 862 for item in data[key])
    _assert_no_raw_scores(data)


def test_recommend_family_blocks_mature_and_explicit(client):
    resp = client.get("/recommend/862")
    assert resp.status_code == 200
    data = resp.json()
    assert data["query"]["audience"] == "family"
    for item in data["recommendations"]:
        assert item["audience"] not in ("mature", "explicit")


def test_recommend_language_filter_hindi(client):
    resp = client.get("/recommend/862", params={"languages": "hi", "n": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert all(item["language"] == "hi" for item in data["recommendations"])
    _assert_no_raw_scores(data)


def test_recommend_n_limit(client):
    resp = client.get("/recommend/862", params={"n": 3})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recommendations"]) <= 3


def test_recommend_unknown_id_returns_404(client):
    resp = client.get("/recommend/999999999")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_recommend_invalid_max_audience_returns_422(client):
    resp = client.get("/recommend/862", params={"max_audience": "pg13"})
    assert resp.status_code == 422


def test_search_typo_tolerance(client):
    resp = client.get("/search", params={"q": "incepton", "limit": 5})
    assert resp.status_code == 200
    titles = [r["title"] for r in resp.json()["results"]]
    assert "Inception" in titles


def test_search_accent_insensitive(client):
    resp = client.get("/search", params={"q": "bahubali", "limit": 5})
    assert resp.status_code == 200
    titles = [r["title"] for r in resp.json()["results"]]
    assert any("hubali" in t.lower() for t in titles)


def test_search_typo_interstellar(client):
    resp = client.get("/search", params={"q": "interstelar", "limit": 5})
    assert resp.status_code == 200
    assert resp.json()["results"][0]["title"] == "Interstellar"


def test_blocklist_removes_bad_matches_for_bahubali(client):
    resp = client.get("/recommend/256040", params={"n": 10})
    assert resp.status_code == 200
    data = resp.json()
    for key in ("recommendations", "same_language", "same_franchise", "other_versions"):
        ids = {item["tmdb_id"] for item in data[key]}
        assert 353533 not in ids  # Srimanthudu
        assert 1136423 not in ids  # Meiyazhagan
