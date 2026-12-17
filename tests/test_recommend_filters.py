"""Simple checks for Phase 2 Task 4 similarity threshold and filters."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.recommend import recommend


def main() -> None:
    """Verify threshold, exclude_ids, language, and max_audience filters."""
    # 1. High similarity threshold should return fewer results instead of weak ones
    recs_strict, _, _, _ = recommend("Inception", n=10, min_similarity=0.70)
    assert len(recs_strict) < 10, f"Expected < 10 strict results, got {len(recs_strict)}"
    assert all(r["similarity"] >= 0.70 for r in recs_strict)

    # 2. Already-seen exclude_ids filter
    recs_base, _, _, _ = recommend("Toy Story", n=5)
    first_id = recs_base[0]["tmdb_id"]
    recs_filtered, _, _, _ = recommend("Toy Story", n=5, exclude_ids={first_id})
    assert all(r["tmdb_id"] != first_id for r in recs_filtered)

    # 3. Language filter
    recs_ko, _, _, _ = recommend("Parasite", n=5, languages={"ko"})
    assert len(recs_ko) > 0
    assert all(r["language"] == "ko" for r in recs_ko)

    # 4. max_audience filter
    recs_fam, _, _, _ = recommend("The Dark Knight", n=5, max_audience="family")
    assert all(r["audience"] == "family" for r in recs_fam)

    # 5. Confidence labels present
    assert all(r["confidence"] in ("high", "medium", "low") for r in recs_base)

    print("All Phase 2 Task 4 filter checks passed!")


if __name__ == "__main__":
    main()
