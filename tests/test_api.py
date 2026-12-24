"""Tests for the FastAPI backend (src/api.py)."""

from pathlib import Path
import random
import sys

from fastapi.testclient import TestClient
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.api import _get_cached_recommendations, app
from src.recommend import DEFAULT_EMBEDDINGS_PATH, load_catalog, recommend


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
    assert len(data["recommendations"]) > 0
    for key in ("recommendations", "same_language", "same_franchise", "other_versions"):
        assert all(item["tmdb_id"] != 862 for item in data[key])
    _assert_no_raw_scores(data)


def test_recommend_family_blocks_mature_and_explicit(client):
    resp = client.get("/recommend/862")
    assert resp.status_code == 200
    data = resp.json()
    assert data["query"]["audience"] == "family"
    assert len(data["recommendations"]) > 0
    for item in data["recommendations"]:
        assert item["audience"] not in ("mature", "explicit")


def test_recommend_language_filter_hindi(client):
    # Use a Hindi query film (Drishyam hi = 352173) and assert non-empty Hindi-only list
    resp = client.get("/recommend/352173", params={"languages": "hi", "n": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recommendations"]) > 0
    assert all(item["language"] == "hi" for item in data["recommendations"])
    _assert_no_raw_scores(data)


def test_recommend_n_limit(client):
    resp = client.get("/recommend/862", params={"n": 3})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recommendations"]) > 0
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
    assert len(data["recommendations"]) > 0
    for key in ("recommendations", "same_language", "same_franchise", "other_versions"):
        ids = {item["tmdb_id"] for item in data[key]}
        assert 353533 not in ids  # Srimanthudu
        assert 1136423 not in ids  # Meiyazhagan


def test_recommend_max_audience_family_filter(client):
    resp = client.get("/recommend/27205", params={"max_audience": "family", "n": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recommendations"]) > 0
    assert all(item["audience"] == "family" for item in data["recommendations"])


def test_recommend_multi_language_filter(client):
    resp = client.get("/recommend/256040", params={"languages": "hi,te", "n": 6})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recommendations"]) > 0
    assert all(item["language"] in ("hi", "te") for item in data["recommendations"])


def test_recommend_exclude_ids_filter(client):
    first = client.get("/recommend/862", params={"n": 5}).json()
    assert len(first["recommendations"]) >= 1
    excluded = first["recommendations"][0]["tmdb_id"]
    second = client.get("/recommend/862", params={"n": 5, "exclude_ids": str(excluded)}).json()
    assert len(second["recommendations"]) > 0
    for key in ("recommendations", "same_language", "same_franchise", "other_versions"):
        ids = {item["tmdb_id"] for item in second[key]}
        assert excluded not in ids


def test_recommend_invalid_exclude_ids_returns_422(client):
    resp = client.get("/recommend/862", params={"exclude_ids": "123,abc"})
    assert resp.status_code == 422


def test_recommend_n_bounds(client):
    assert client.get("/recommend/862", params={"n": 1}).status_code == 200
    assert client.get("/recommend/862", params={"n": 20}).status_code == 200
    assert client.get("/recommend/862", params={"n": 0}).status_code == 422
    assert client.get("/recommend/862", params={"n": 21}).status_code == 422


def test_recommend_caching_hits_and_normalizes_keys(client):
    _get_cached_recommendations.cache_clear()
    r1 = client.get("/recommend/256040", params={"languages": "te,hi", "n": 5})
    assert r1.status_code == 200
    assert len(r1.json()["recommendations"]) > 0
    info1 = _get_cached_recommendations.cache_info()
    assert info1.misses == 1
    assert info1.hits == 0

    r2 = client.get("/recommend/256040", params={"languages": "hi,te", "n": 5})
    assert r2.status_code == 200
    assert r2.json() == r1.json()
    info2 = _get_cached_recommendations.cache_info()
    assert info2.hits == 1
    assert info2.misses == 1


def test_recommend_cache_key_includes_ranking_settings(client, monkeypatch):
    import src.api as api_mod

    _get_cached_recommendations.cache_clear()
    monkeypatch.setattr(api_mod, "get_ranking_settings_key", lambda: ("cfg_a",))
    r1 = client.get("/recommend/862", params={"n": 5})
    assert r1.status_code == 200
    assert len(r1.json()["recommendations"]) > 0
    assert _get_cached_recommendations.cache_info().misses == 1

    # Same settings -> cache hit
    r2 = client.get("/recommend/862", params={"n": 5})
    assert r2.status_code == 200
    assert _get_cached_recommendations.cache_info().hits == 1

    # Different ranking settings -> separate cache entry (miss)
    monkeypatch.setattr(api_mod, "get_ranking_settings_key", lambda: ("cfg_b",))
    r3 = client.get("/recommend/862", params={"n": 5})
    assert r3.status_code == 200
    info = _get_cached_recommendations.cache_info()
    assert info.misses == 2
    assert info.hits == 1


def test_root_redirects_to_docs(client):
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code in (302, 307)
    assert resp.headers["location"] == "/docs"


def test_recommend_matches_direct_call_for_20_multilang_films(client):
    _, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    by_lang: dict[str, list[int]] = {}
    for rec in records:
        by_lang.setdefault(rec["lang"], []).append(rec["tmdb_id"])

    rng = random.Random(42)
    langs = sorted(by_lang.keys())
    sample_ids: list[int] = []
    for lang in langs:
        if len(sample_ids) >= 20:
            break
        sample_ids.append(rng.choice(by_lang[lang]))
    assert len(sample_ids) == 20

    for tid in sample_ids:
        resp = client.get(f"/recommend/{tid}", params={"n": 10})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["recommendations"]) > 0
        recs, sf, ov, sl = recommend(tid, n=10)
        assert [x["tmdb_id"] for x in data["recommendations"]] == [x["tmdb_id"] for x in recs]
        assert [x["tmdb_id"] for x in data["same_franchise"]] == [x["tmdb_id"] for x in sf]
        assert [x["tmdb_id"] for x in data["other_versions"]] == [x["tmdb_id"] for x in ov]
        assert [x["tmdb_id"] for x in data["same_language"]] == [x["tmdb_id"] for x in sl]


def test_recommend_limited_data_query_is_flagged(client):
    _, _, _, records, _ = load_catalog(str(DEFAULT_EMBEDDINGS_PATH))
    limited = next((r["tmdb_id"] for r in records if r["missing_keywords"] or r["low_votes"]), None)
    assert limited is not None
    resp = client.get(f"/recommend/{limited}", params={"n": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert data["query"]["limited_data"] is True
    assert len(data["recommendations"]) > 0


def test_reason_drops_same_language_and_stoplist_keywords(client):
    from src.recommend import REASON_KW_STOPLIST

    resp = client.get("/recommend/256040", params={"n": 10})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recommendations"]) > 0
    for item in data["recommendations"]:
        reason = item["reason"]
        if item["language"] == data["query"]["language"]:
            assert "Language:" not in reason
        lower_reason = reason.lower()
        for bad_kw in REASON_KW_STOPLIST:
            if "keywords:" in lower_reason:
                kw_part = lower_reason.split("keywords:", 1)[1].split("|", 1)[0]
                kws = [k.strip() for k in kw_part.split(",")]
                assert bad_kw not in kws


def test_film_detail_returns_metadata_and_image_urls(client):
    resp = client.get("/film/862")
    assert resp.status_code == 200
    data = resp.json()
    assert data["tmdb_id"] == 862
    assert data["title"] == "Toy Story"
    assert data["year"] == 1995
    assert data["language"] == "en"
    assert len(data["genres"]) > 0
    assert data["overview"]
    assert data["runtime"] is not None
    assert data["rating"] is not None
    assert data["director"]
    assert len(data["top_cast"]) > 0
    assert data["poster_url"] and data["poster_url"].startswith("https://image.tmdb.org/t/p/w500/")
    assert data["backdrop_url"] and data["backdrop_url"].startswith("https://image.tmdb.org/t/p/w1280/")
    _assert_no_raw_scores(data)


def test_film_detail_unknown_id_returns_404(client):
    resp = client.get("/film/999999999")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


def test_recommend_items_include_w342_poster_url_and_limited_data(client):
    resp = client.get("/recommend/862", params={"n": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recommendations"]) > 0
    for item in data["recommendations"]:
        assert "poster_url" in item
        assert "limited_data" in item
        assert isinstance(item["limited_data"], bool)
        if item["poster_url"] is not None:
            assert item["poster_url"].startswith("https://image.tmdb.org/t/p/w342/")
    _assert_no_raw_scores(data)


def test_meta_filters_returns_counted_languages_and_genres(client):
    resp = client.get("/meta/filters")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["languages"]) > 0
    assert len(data["genres"]) > 0
    assert sum(item["count"] for item in data["languages"]) == 5251
    assert any(item["code"] == "te" and item["count"] > 0 for item in data["languages"])
    assert any(item["name"] == "Action" and item["count"] > 0 for item in data["genres"])


def test_search_includes_poster_url_and_filters(client):
    resp = client.get("/search", params={"q": "love", "language": "te", "limit": 10})
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= len(data["results"])
    assert len(data["results"]) > 0
    for item in data["results"]:
        assert item["language"] == "te"
        assert "poster_url" in item
        if item["poster_url"] is not None:
            assert item["poster_url"].startswith("https://image.tmdb.org/t/p/w342/")

    resp_genre = client.get("/search", params={"q": "a", "genre": "Animation", "limit": 5})
    assert resp_genre.status_code == 200
    gdata = resp_genre.json()
    assert len(gdata["results"]) > 0
    assert all("Animation" in item["genres"] for item in gdata["results"])


def test_search_typo_sets_did_you_mean_and_exact_skips_fuzzy(client):
    resp = client.get("/search", params={"q": "incepton", "limit": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["results"]) > 0
    assert data["matched_query"] == "Inception"
    assert data["did_you_mean"] == "Inception"

    exact_resp = client.get("/search", params={"q": "incepton", "limit": 5, "exact": "true"})
    assert exact_resp.status_code == 200
    assert exact_resp.json()["did_you_mean"] is None
    assert len(exact_resp.json()["results"]) == 0


def test_search_no_results_and_single_letter_query(client):
    empty = client.get("/search", params={"q": "zzzzqqqqxxxx999"})
    assert empty.status_code == 200
    assert empty.json()["results"] == []
    assert empty.json()["total"] == 0

    one_letter = client.get("/search", params={"q": "x", "limit": 5})
    assert one_letter.status_code == 200
    assert len(one_letter.json()["results"]) > 0


def test_popular_endpoint_returns_items_with_posters(client):
    resp = client.get("/popular", params={"limit": 6})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["results"]) == 6
    assert all("poster_url" in item for item in data["results"])


def test_search_tight_fuzzy_drops_weak_matches_and_keeps_real_typos(client):
    premam = client.get("/search", params={"q": "premam", "limit": 20}).json()
    titles = [r["title"] for r in premam["results"]]
    assert "Premam" in titles
    assert "Requiem for a Dream" not in titles
    # Facet counts must match current results only, not catalog-wide (5251)
    assert sum(x["count"] for x in premam["facets"]["languages"]) == premam["total"]
    assert premam["total"] < 50

    assert client.get("/search", params={"q": "incepton", "limit": 5}).json()["results"][0]["title"] == "Inception"
    assert client.get("/search", params={"q": "intersteller", "limit": 5}).json()["results"][0]["title"] == "Interstellar"
    bahubali = [r["title"] for r in client.get("/search", params={"q": "bahubali", "limit": 5}).json()["results"]]
    assert any("hubali" in t.lower() for t in bahubali)


def test_search_dropdown_ranks_prefix_then_word_start_and_drops_weak_matches(client):
    resp = client.get("/search", params={"q": "inte", "limit": 6, "dropdown": "true"})
    assert resp.status_code == 200
    titles = [r["title"] for r in resp.json()["results"]]
    assert len(titles) > 0
    assert titles[0] == "Interstellar"
    assert "Captain America: The Winter Soldier" not in titles
    # Every returned title must start with 'inte' or have a word starting with 'inte'
    for t in titles:
        words = t.lower().replace(":", " ").replace("-", " ").split()
        assert t.lower().startswith("inte") or any(w.startswith("inte") for w in words), (
            f"Unexpected weak match in dropdown for 'inte': {t}"
        )
    # Real typos still work in dropdown mode
    assert client.get("/search", params={"q": "incepton", "limit": 6, "dropdown": "true"}).json()["results"][0]["title"] == "Inception"
    assert client.get("/search", params={"q": "intersteller", "limit": 6, "dropdown": "true"}).json()["results"][0]["title"] == "Interstellar"


def test_browse_films_filters_sorting_and_paging(client):
    # Telugu + Action sorted by rating
    r1 = client.get("/films", params={"language": "te", "genre": "Action", "sort": "rating", "limit": 24, "offset": 0})
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["total"] > 0
    assert len(d1["items"]) > 0
    for item in d1["items"]:
        assert item["language"] == "te"
        assert "Action" in item["genres"]
        assert "id" in item and "poster_url" in item and "limited_data" in item

    # Deterministic paging: no duplicates or gaps across two consecutive pages
    p1 = client.get("/films", params={"sort": "popular", "offset": 0, "limit": 24}).json()
    p2 = client.get("/films", params={"sort": "popular", "offset": 24, "limit": 24}).json()
    p_all = client.get("/films", params={"sort": "popular", "offset": 0, "limit": 48}).json()
    ids_1 = [x["id"] for x in p1["items"]]
    ids_2 = [x["id"] for x in p2["items"]]
    assert len(set(ids_1) & set(ids_2)) == 0
    assert ids_1 + ids_2 == [x["id"] for x in p_all["items"]]
    assert p1["has_more"] is True

    # Marathi (small language) ends cleanly with has_more == False
    mr = client.get("/films", params={"language": "mr", "limit": 24}).json()
    assert mr["total"] > 0
    assert mr["has_more"] is False
    assert len(mr["items"]) == mr["total"]

    # Newest sort orders years non-increasing
    nw = client.get("/films", params={"sort": "newest", "limit": 20}).json()
    years = [x["year"] for x in nw["items"] if x["year"] is not None]
    assert years == sorted(years, reverse=True)


def test_browse_films_family_friendly_and_zero_results_and_invalid_params(client):
    fam = client.get("/films", params={"family_friendly": "true", "limit": 48}).json()
    assert fam["total"] > 0
    assert all(item["audience"] not in ("mature", "explicit") for item in fam["items"])

    # Zero-result combination
    empty = client.get("/films", params={"language": "mr", "genre": "Western", "limit": 24}).json()
    assert empty["total"] == 0
    assert empty["items"] == []
    assert empty["has_more"] is False

    # Invalid sort / limit / offset return 422
    assert client.get("/films", params={"sort": "random"}).status_code == 422
    assert client.get("/films", params={"limit": 49}).status_code == 422
    assert client.get("/films", params={"offset": -1}).status_code == 422

    # Filtered /meta/filters still works
    mf = client.get("/meta/filters", params={"family_friendly": "true"}).json()
    assert sum(x["count"] for x in mf["languages"]) == fam["total"]


def test_family_friendly_strict_blocks_horror_thriller_crime_war_across_100_films(client):
    blocked = {"Horror", "Thriller", "Crime", "War"}
    # Sample across Telugu, Hindi, Japanese, English, and Korean (20 each = 100 total)
    sampled = []
    for lang in ("te", "hi", "ja", "en", "ko"):
        resp = client.get("/films", params={"language": lang, "family_friendly": "true", "limit": 20, "sort": "popular"})
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) > 0
        sampled.extend(items)
    assert len(sampled) >= 80
    for item in sampled:
        assert not (set(item["genres"]) & blocked), f"Blocked genre leaked: {item['title']} {item['genres']}"
        assert item["audience"] not in ("mature", "explicit")

    # Arundhati (31629, Horror/Thriller with no cert) must NOT appear in family_friendly browse
    te_all = client.get("/films", params={"language": "te", "family_friendly": "true", "limit": 48}).json()
    te_ids = {x["id"] for x in te_all["items"]}
    assert 31629 not in te_ids

    # max_audience=family on /recommend also enforces the strict rule
    rec = client.get("/recommend/27205", params={"max_audience": "family", "n": 10}).json()
    assert len(rec["recommendations"]) > 0
    for item in rec["recommendations"]:
        assert not (set(item["genres"]) & blocked), f"Blocked genre leaked in recommend: {item['title']} {item['genres']}"

    # /search?family_friendly=true enforces the same rule
    s_resp = client.get("/search", params={"q": "arundhati", "family_friendly": "true"}).json()
    assert all(x["tmdb_id"] != 31629 for x in s_resp["results"])


class _InMemoryFeedbackStore:
    def __init__(self):
        self.rows: dict[tuple[str, int], dict] = {}

    def list_feedback(self, user_id: str, _token: str) -> list[dict]:
        return [r for (uid, _), r in self.rows.items() if uid == user_id]

    def set_feedback(self, user_id: str, _token: str, tmdb_id: int, status: str) -> dict:
        rec = {"tmdb_id": int(tmdb_id), "status": status, "created_at": "2026-12-23T00:00:00Z"}
        self.rows[(user_id, int(tmdb_id))] = rec
        return rec

    def delete_feedback(self, user_id: str, _token: str, tmdb_id: int) -> None:
        self.rows.pop((user_id, int(tmdb_id)), None)

    def delete_all_feedback(self, user_id: str, access_token: str) -> None:
        to_remove = [k for k in self.rows if k[0] == user_id]
        for k in to_remove:
            self.rows.pop(k, None)

    def delete_auth_user(self, user_id: str) -> None:
        self.deleted_users = getattr(self, "deleted_users", set())
        self.deleted_users.add(user_id)


def test_me_feedback_auth_crud_errors_and_user_isolation(client, monkeypatch):
    import src.api as api_mod

    store = _InMemoryFeedbackStore()
    monkeypatch.setattr(api_mod, "feedback_store", store)

    tokens = {
        "valid-token-a": {"user_id": "user-a", "email": "a@example.com"},
        "valid-token-b": {"user_id": "user-b", "email": "b@example.com"},
    }
    monkeypatch.setattr(api_mod, "verify_supabase_token", lambda tok: tokens.get(tok))

    # 1. Missing token -> 401
    assert client.get("/me/feedback").status_code == 401
    assert client.put("/me/feedback/862", json={"status": "like"}).status_code == 401
    assert client.delete("/me/feedback/862").status_code == 401

    # 2. Bad / forged / expired token -> 401
    bad_hdr = {"Authorization": "Bearer forged-or-expired-token"}
    assert client.get("/me/feedback", headers=bad_hdr).status_code == 401
    assert client.put("/me/feedback/862", headers=bad_hdr, json={"status": "like"}).status_code == 401
    assert client.delete("/me/feedback/862", headers=bad_hdr).status_code == 401

    hdr_a = {"Authorization": "Bearer valid-token-a"}
    hdr_b = {"Authorization": "Bearer valid-token-b"}

    # 3. Unknown film ID -> 404, invalid status -> 422
    assert client.put("/me/feedback/999999999", headers=hdr_a, json={"status": "like"}).status_code == 404
    assert client.delete("/me/feedback/999999999", headers=hdr_a).status_code == 404
    assert client.put("/me/feedback/862", headers=hdr_a, json={"status": "love"}).status_code == 422

    # 4. Save like for user A, confirm enriched fields
    put_res = client.put("/me/feedback/862", headers=hdr_a, json={"status": "like"})
    assert put_res.status_code == 200
    saved = put_res.json()
    assert saved["tmdb_id"] == 862
    assert saved["title"] == "Toy Story"
    assert saved["status"] == "like"
    assert saved["poster_url"] and saved["poster_url"].startswith("https://image.tmdb.org/t/p/w342/")

    # 5. User B cannot see user A's feedback
    fb_b = client.get("/me/feedback", headers=hdr_b).json()
    assert fb_b["liked"] == [] and fb_b["disliked"] == [] and fb_b["not_interested"] == []
    assert fb_b["counts"] == {"liked": 0, "disliked": 0, "not_interested": 0}

    # 6. User B deleting film 862 does not touch user A's row
    assert client.delete("/me/feedback/862", headers=hdr_b).status_code == 200
    fb_a = client.get("/me/feedback", headers=hdr_a).json()
    assert [x["tmdb_id"] for x in fb_a["liked"]] == [862]

    # 7. Changing status replaces old status (no duplicate)
    assert client.put("/me/feedback/862", headers=hdr_a, json={"status": "dislike"}).status_code == 200
    fb_a2 = client.get("/me/feedback", headers=hdr_a).json()
    assert fb_a2["liked"] == []
    assert [x["tmdb_id"] for x in fb_a2["disliked"]] == [862]

    assert client.put("/me/feedback/862", headers=hdr_a, json={"status": "not_interested"}).status_code == 200
    fb_a3 = client.get("/me/feedback", headers=hdr_a).json()
    assert fb_a3["disliked"] == []
    assert [x["tmdb_id"] for x in fb_a3["not_interested"]] == [862]

    # 8. Delete removes entry
    assert client.delete("/me/feedback/862", headers=hdr_a).status_code == 200
    fb_final = client.get("/me/feedback", headers=hdr_a).json()
    assert fb_final["liked"] == [] and fb_final["disliked"] == [] and fb_final["not_interested"] == []
    assert fb_final["counts"] == {"liked": 0, "disliked": 0, "not_interested": 0}


def test_onboarding_films_mix_filters_and_no_franchise_duplicates(client):
    resp = client.get("/onboarding/films")
    assert resp.status_code == 200
    data = resp.json()
    items = data["items"]
    assert 30 <= len(items) <= 36
    langs = {x["language"] for x in items}
    for required_lang in ("en", "te", "hi", "ta", "ko", "ja"):
        assert required_lang in langs
    assert len({x["tmdb_id"] for x in items}) == len(items)

    # Language filter
    te = client.get("/onboarding/films", params={"language": "te"}).json()["items"]
    assert len(te) > 0
    assert all(x["language"] == "te" for x in te)

    # Search filter
    s = client.get("/onboarding/films", params={"q": "interstellar"}).json()["items"]
    assert len(s) > 0
    assert s[0]["title"] == "Interstellar"

    # Family filter (strict)
    fam = client.get("/onboarding/films", params={"family_friendly": "true"}).json()["items"]
    assert len(fam) > 0
    blocked = {"Horror", "Thriller", "Crime", "War"}
    assert all(not (set(x["genres"]) & blocked) for x in fam)


def test_post_me_onboarding_validation_duplicates_and_preserves_existing(client, monkeypatch):
    import src.api as api_mod

    store = _InMemoryFeedbackStore()
    monkeypatch.setattr(api_mod, "feedback_store", store)
    monkeypatch.setattr(
        api_mod,
        "verify_supabase_token",
        lambda tok: {"user_id": "u1", "email": "u1@example.com"} if tok == "tok-u1" else None,
    )
    hdr = {"Authorization": "Bearer tok-u1"}

    # No token / bad token -> 401
    assert client.post("/me/onboarding", json={"tmdb_ids": [862, 157336, 27205, 155, 129]}).status_code == 401
    assert client.post("/me/onboarding", headers={"Authorization": "Bearer bad"}, json={"tmdb_ids": [862, 157336, 27205, 155, 129]}).status_code == 401

    # Too few (4) -> 422, duplicates reducing below 5 -> 422
    assert client.post("/me/onboarding", headers=hdr, json={"tmdb_ids": [862, 157336, 27205, 155]}).status_code == 422
    assert client.post("/me/onboarding", headers=hdr, json={"tmdb_ids": [862, 862, 157336, 27205, 155]}).status_code == 422

    # Too many (11) -> 422
    eleven = [862, 157336, 27205, 155, 129, 496243, 238, 256040, 579974, 148265, 23790]
    assert client.post("/me/onboarding", headers=hdr, json={"tmdb_ids": eleven}).status_code == 422

    # Unknown film ID -> 404
    assert client.post("/me/onboarding", headers=hdr, json={"tmdb_ids": [862, 157336, 27205, 155, 999999999]}).status_code == 404

    # Pre-existing dislike (155) and not_interested (129) must NEVER be overwritten
    assert client.put("/me/feedback/155", headers=hdr, json={"status": "dislike"}).status_code == 200
    assert client.put("/me/feedback/129", headers=hdr, json={"status": "not_interested"}).status_code == 200

    # Save 6 (including duplicate 862, existing dislike 155, existing not_interested 129)
    res = client.post(
        "/me/onboarding",
        headers=hdr,
        json={"tmdb_ids": [862, 862, 157336, 27205, 155, 129]},
    )
    assert res.status_code == 200
    body = res.json()
    assert sorted(body["saved"]) == sorted([862, 157336, 27205])
    skipped_map = {x["tmdb_id"]: x["existing_status"] for x in body["skipped_existing"]}
    assert skipped_map[155] == "dislike"
    assert skipped_map[129] == "not_interested"

    # Confirm DB state preserved dislike & not_interested
    fb = client.get("/me/feedback", headers=hdr).json()
    assert sorted(x["tmdb_id"] for x in fb["liked"]) == sorted([862, 157336, 27205])
    assert [x["tmdb_id"] for x in fb["disliked"]] == [155]
    assert [x["tmdb_id"] for x in fb["not_interested"]] == [129]

    # Sending exact same request twice is safe (idempotent)
    res2 = client.post(
        "/me/onboarding",
        headers=hdr,
        json={"tmdb_ids": [862, 157336, 27205, 155, 129]},
    )
    assert res2.status_code == 200
    assert res2.json()["saved"] == []


def test_for_you_popular_signed_out_and_no_duplicates(client):
    res = client.get("/for-you/popular")
    assert res.status_code == 200
    data = res.json()
    assert data["top_pick"] is None
    assert data["needs_onboarding"] is True
    assert "personalise" in data["message"].lower()
    row_titles = [r["title"] for r in data["rows"]]
    assert "Popular worldwide" in row_titles
    assert "Popular in Telugu" in row_titles
    assert "Popular in Hindi" in row_titles
    assert "Top Animated" in row_titles
    seen = set()
    for row in data["rows"]:
        assert len(row["items"]) > 0
        for item in row["items"]:
            assert item["id"] not in seen
            seen.add(item["id"])
            assert "poster_url" in item and "limited_data" in item


def test_me_for_you_auth_likes_dedup_and_hidden_items(client, monkeypatch):
    import src.api as api_mod

    store = _InMemoryFeedbackStore()
    monkeypatch.setattr(api_mod, "feedback_store", store)
    monkeypatch.setattr(
        api_mod,
        "verify_supabase_token",
        lambda tok: {"user_id": "fy-user", "email": "fy@example.com"} if tok == "tok-fy" else None,
    )
    hdr = {"Authorization": "Bearer tok-fy"}

    # Signed-out / bad token -> 401
    assert client.get("/me/for-you").status_code == 401
    assert client.get("/me/for-you", headers={"Authorization": "Bearer bad"}).status_code == 401

    # No likes -> popular fallback + message
    empty = client.get("/me/for-you", headers=hdr).json()
    assert empty["top_pick"] is None
    assert empty["needs_onboarding"] is True
    assert len(empty["rows"]) >= 3

    # 1 like (Interstellar = 157336)
    store.set_feedback("fy-user", "tok-fy", 157336, "like")
    one = client.get("/me/for-you", headers=hdr).json()
    assert one["top_pick"] is not None
    assert one["needs_onboarding"] is False
    seen = {one["top_pick"]["id"]}
    for r in one["rows"]:
        for it in r["items"]:
            assert it["id"] not in seen, f"Duplicate item on For you page: {it['title']}"
            seen.add(it["id"])
    assert 157336 not in seen

    # Hide top_pick -> it must vanish immediately on next fetch
    hidden_id = one["top_pick"]["id"]
    store.set_feedback("fy-user", "tok-fy", hidden_id, "not_interested")
    after_hide = client.get("/me/for-you", headers=hdr).json()
    all_after = {after_hide["top_pick"]["id"]} if after_hide["top_pick"] else set()
    for r in after_hide["rows"]:
        all_after.update(it["id"] for it in r["items"])
    assert hidden_id not in all_after

    # 6 likes across languages (4 Telugu + 2 English) -> Popular in Telugu row & no duplicates
    for idx, tid in enumerate([579974, 256040, 350312, 148265, 27205, 862]):
        store.rows[("fy-user", tid)] = {
            "tmdb_id": tid,
            "status": "like",
            "created_at": f"2026-12-24T10:0{idx}:00Z",
        }
    six = client.get("/me/for-you", headers=hdr).json()
    assert any(r["title"] == "Popular in Telugu" for r in six["rows"])
    seen_six = {six["top_pick"]["id"]} if six["top_pick"] else set()
    for r in six["rows"]:
        for it in r["items"]:
            assert it["id"] not in seen_six
            seen_six.add(it["id"])
    # None of the user's liked or hidden films may appear
    for blocked in (157336, hidden_id, 579974, 256040, 350312, 148265, 27205, 862):
        assert blocked not in seen_six

    # Every "Because you liked..." row allows at most 1 limited_data film, always at the end
    for r in six["rows"]:
        if r["title"].startswith("Because you liked "):
            flags = [bool(it["limited_data"]) for it in r["items"]]
            assert sum(flags) <= 1, f"Too many limited_data items in {r['title']}: {flags}"
            if True in flags:
                assert flags[-1] is True, f"limited_data item not placed last in {r['title']}: {flags}"


def test_me_feedback_sorting_counts_and_paging(client, monkeypatch):
    import src.api as api_mod

    store = _InMemoryFeedbackStore()
    monkeypatch.setattr(api_mod, "feedback_store", store)
    monkeypatch.setattr(
        api_mod,
        "verify_supabase_token",
        lambda tok: {"user_id": "sort-u", "email": "s@e.com"} if tok == "tok-s" else None,
    )
    hdr = {"Authorization": "Bearer tok-s"}

    # Insert 3 likes with explicit timestamps
    store.rows[("sort-u", 862)] = {"tmdb_id": 862, "status": "like", "created_at": "2026-12-24T01:00:00Z"}  # Toy Story
    store.rows[("sort-u", 157336)] = {"tmdb_id": 157336, "status": "like", "created_at": "2026-12-24T03:00:00Z"}  # Interstellar
    store.rows[("sort-u", 148265)] = {"tmdb_id": 148265, "status": "like", "created_at": "2026-12-24T02:00:00Z"}  # Eega

    # Recent sort (newest first)
    rec = client.get("/me/feedback", headers=hdr, params={"sort": "recent"}).json()
    assert rec["counts"] == {"liked": 3, "disliked": 0, "not_interested": 0}
    assert [x["id"] for x in rec["liked"]] == [157336, 148265, 862]

    # Title sort (alphabetical)
    tit = client.get("/me/feedback", headers=hdr, params={"sort": "title"}).json()
    assert [x["title"] for x in tit["liked"]] == ["Eega", "Interstellar", "Toy Story"]

    # Paging
    p1 = client.get("/me/feedback", headers=hdr, params={"sort": "title", "offset": 0, "limit": 2}).json()
    assert len(p1["liked"]) == 2
    assert p1["has_more"]["liked"] is True
    p2 = client.get("/me/feedback", headers=hdr, params={"sort": "title", "offset": 2, "limit": 2}).json()
    assert [x["title"] for x in p2["liked"]] == ["Toy Story"]
    assert p2["has_more"]["liked"] is False

    # Invalid sort -> 422
    assert client.get("/me/feedback", headers=hdr, params={"sort": "votes"}).status_code == 422


def test_delete_me_removes_feedback_and_account_isolated(client, monkeypatch):
    import src.api as api_mod

    store = _InMemoryFeedbackStore()
    deleted_accounts = set()
    accounts = {
        "tok-del-a": {"user_id": "del-a", "email": "a@example.com"},
        "tok-del-b": {"user_id": "del-b", "email": "b@example.com"},
    }

    def fake_delete_auth_user(uid: str) -> None:
        deleted_accounts.add(uid)
        for tok in [t for t, u in accounts.items() if u["user_id"] == uid]:
            accounts.pop(tok, None)

    store.delete_auth_user = fake_delete_auth_user
    monkeypatch.setattr(api_mod, "feedback_store", store)
    monkeypatch.setattr(api_mod, "verify_supabase_token", lambda tok: accounts.get(tok))

    # Signed-out / bad token -> 401
    assert client.delete("/me").status_code == 401
    assert client.delete("/me", headers={"Authorization": "Bearer bad"}).status_code == 401

    hdr_a = {"Authorization": "Bearer tok-del-a"}
    hdr_b = {"Authorization": "Bearer tok-del-b"}

    # Seed feedback for both users
    assert client.put("/me/feedback/862", headers=hdr_a, json={"status": "like"}).status_code == 200
    assert client.put("/me/feedback/157336", headers=hdr_a, json={"status": "not_interested"}).status_code == 200
    assert client.put("/me/feedback/862", headers=hdr_b, json={"status": "like"}).status_code == 200

    # Delete user A -> 204
    res = client.delete("/me", headers=hdr_a)
    assert res.status_code == 204
    assert "del-a" in deleted_accounts
    assert not any(k[0] == "del-a" for k in store.rows)

    # Deleted user A cannot sign in / access endpoints anymore -> 401
    assert client.get("/me/feedback", headers=hdr_a).status_code == 401
    assert client.delete("/me", headers=hdr_a).status_code == 401

    # User B's feedback and account are untouched
    fb_b = client.get("/me/feedback", headers=hdr_b)
    assert fb_b.status_code == 200
    assert [x["id"] for x in fb_b.json()["liked"]] == [862]
    assert "del-b" not in deleted_accounts
