"""Test harness for src/recommend.py and read-only metadata spot check."""

from pathlib import Path

import pandas as pd

try:
    from src.recommend import CLEAN_PATH, recommend
except ImportError:
    from recommend import CLEAN_PATH, recommend

OUTPUT_PATH = Path("docs") / "recommendations_v1.txt"

SPOT_CHECK_TITLES = [
    "Papanasam",
    "Only Yesterday",
    "Harry Potter and the Philosopher's Stone",
    "Harry Potter and the Chamber of Secrets",
    "Modern Times",
]

TEST_TITLES = [
    "Toy Story",
    "The Dark Knight",
    "Inception",
    "Parasite",
    "Spirited Away",
    "Interstellar",
    "Harry Potter and the Philosopher's Stone",
    "Train to Busan",
    "Dune (2021)",
    "Drishyam",
    "Frozen",
    "Fifty Shades of Grey",
    "The Godfather",
]


def format_item(rank: int, item: dict) -> str:
    """Format one recommendation entry as a readable line."""
    return (
        f"    {rank}. {item['title']} ({item['year']}, {item['language']}, "
        f"audience={item['audience']}, sim={item['similarity']:.4f}, "
        f"score={item['score']:.4f}, low_votes={item['low_votes']})"
    )


def main() -> None:
    """Run the 5-film metadata check and test recommend() on 13 titles."""
    df = pd.read_csv(CLEAN_PATH)
    lines: list[str] = []

    # Read-only metadata check for 5 specific films
    lines.append("=== READ-ONLY METADATA CHECK ===")
    for title in SPOT_CHECK_TITLES:
        matches = df[df["title"].fillna("").str.strip().eq(title)]
        if matches.empty:
            lines.append(f"  {title}: NOT FOUND")
            continue
        for _, row in matches.iterrows():
            cert = "(none)" if pd.isna(row["certification"]) or not str(row["certification"]).strip() else row["certification"]
            coll = "(none)" if pd.isna(row["collection_id"]) or str(row["collection_id"]).strip() == "" else int(float(row["collection_id"]))
            lines.append(
                f"  - tmdb_id={int(row['tmdb_id'])} | {row['title']} | "
                f"cert={cert} | genres={row['genres']} | "
                f"audience={row['audience']} | collection_id={coll}"
            )
    lines.append("")

    # Recommendations test across 13 titles
    for title in TEST_TITLES:
        lines.append(f"=== QUERY: {title} ===")
        try:
            recs, franchise, other, _ = recommend(title, n=10)
        except ValueError as exc:
            lines.append(f"  Error: {exc}\n")
            continue

        lines.append(f"  Recommendations ({len(recs)}):")
        if recs:
            for i, item in enumerate(recs, start=1):
                lines.append(format_item(i, item))
        else:
            lines.append("    (none)")

        lines.append(f"  Same Franchise ({len(franchise)}):")
        if franchise:
            for i, item in enumerate(franchise, start=1):
                lines.append(format_item(i, item))
        else:
            lines.append("    (none)")

        lines.append(f"  Other Versions ({len(other)}):")
        if other:
            for i, item in enumerate(other, start=1):
                lines.append(format_item(i, item))
        else:
            lines.append("    (none)")

        lines.append("")

    report = "\n".join(lines)
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
