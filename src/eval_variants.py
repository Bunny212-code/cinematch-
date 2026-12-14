"""Evaluate recommender variants V1-V4 on the gold set and save to docs/eval_variants.txt."""

from pathlib import Path

try:
    from src.evaluate import evaluate_recommender
    from src.recommend import (
        ACTOR_MATCH_BONUS,
        DIRECTOR_MATCH_BONUS,
        EMBEDDINGS_V1_PATH,
        EMBEDDINGS_V2_PATH,
        GENRE_JACCARD_WEIGHT,
        MAX_ACTOR_BONUS,
        recommend,
    )
except ImportError:
    from evaluate import evaluate_recommender
    from recommend import (
        ACTOR_MATCH_BONUS,
        DIRECTOR_MATCH_BONUS,
        EMBEDDINGS_V1_PATH,
        EMBEDDINGS_V2_PATH,
        GENRE_JACCARD_WEIGHT,
        MAX_ACTOR_BONUS,
        recommend,
    )

OUTPUT_PATH = Path("docs") / "eval_variants.txt"

VARIANTS = [
    (
        "V1: MiniLM + new rules",
        {"embeddings_path": EMBEDDINGS_V1_PATH},
    ),
    (
        "V2: all-mpnet-base-v2 + new rules",
        {"embeddings_path": EMBEDDINGS_V2_PATH},
    ),
    (
        "V3: V2 + 0.10*genre_jaccard + shared_genre_gate",
        {
            "embeddings_path": EMBEDDINGS_V2_PATH,
            "genre_weight": GENRE_JACCARD_WEIGHT,
            "require_shared_genre": True,
        },
    ),
    (
        "V4: V3 + director(0.05) + cast(0.02 each, max 0.06)",
        {
            "embeddings_path": EMBEDDINGS_V2_PATH,
            "genre_weight": GENRE_JACCARD_WEIGHT,
            "require_shared_genre": True,
            "director_bonus": DIRECTOR_MATCH_BONUS,
            "actor_bonus": ACTOR_MATCH_BONUS,
            "max_actor_bonus": MAX_ACTOR_BONUS,
        },
    ),
]


def main() -> None:
    """Run all 4 variants, save full report, and print summary comparison."""
    sections: list[str] = []
    summary_lines: list[str] = ["=== VARIANT COMPARISON SUMMARY ==="]

    for label, kwargs in VARIANTS:
        report, hits, possible, violations = evaluate_recommender(
            recommend, label=label, **kwargs
        )
        sections.append(report)
        summary_lines.append(
            f"  {label} -> hits: {hits}/{possible}, violations: {violations}"
        )

    full_text = "\n".join(sections) + "\n" + "\n".join(summary_lines) + "\n"
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(full_text, encoding="utf-8")
    print("\n".join(summary_lines))


if __name__ == "__main__":
    main()
