"""Run P06 from the repository root.

    python -m src.06_semantic_search.run              # build if needed, then demo
    python -m src.06_semantic_search.run --rebuild    # force re-embed the corpus
    python -m src.06_semantic_search.run --query "a heist gone wrong in Tokyo"
    python -m src.06_semantic_search.run --like "Some 2026 Movie"
"""

from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from .config import DEFAULT_TOP_K
from .index import SemanticIndex
from .search import SemanticSearchEngine

DEMO_QUERIES = [
    "a psychological thriller where memory and identity start to unravel",
    "an animated family adventure about talking animals on a long journey",
    "a documentary exposing corporate corruption and environmental damage",
    "two strangers fall in love against the backdrop of a war",
]


def configure_stdout() -> None:
    """Windows consoles default to cp1258/cp437, which mangles movie titles."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):  # pragma: no cover - non-reconfigurable stream
            pass


def print_results(heading: str, frame: pd.DataFrame) -> None:
    print(f"\n{heading}")
    print("-" * len(heading))
    view = frame[["rank", "score", "title", "release_year", "genres"]].copy()
    view["genres"] = view["genres"].str.slice(0, 28)
    print(view.to_string(index=False, max_colwidth=42))


def run_demo(engine: SemanticSearchEngine, top_k: int) -> None:
    stats = engine.index.stats
    print("\n" + "=" * 78)
    print("P06 — CONTENT-BASED SEMANTIC MOVIE RETRIEVAL")
    print("=" * 78)
    print(f"Model      : {engine.index.model_name} ({engine.index.dimension} dims)")
    print(f"Corpus     : {len(engine):,} movies  ({stats.get('catalog_source', 'n/a')})")
    print(f"Text chars : mean {stats.get('mean_text_chars', 'n/a')} | with genres {stats.get('with_genres', 'n/a')}")

    for query in DEMO_QUERIES:
        print_results(f'QUERY: "{query}"', engine.search_text(query, top_k=top_k))

    seed = engine.index.corpus.iloc[0]
    similar = engine.search_similar_to_movie(movie_key=int(seed["movie_key"]), top_k=top_k)
    print_results(f'MORE LIKE: "{seed["title"]}" ({seed["release_year"]})', similar)

    print("\nColumns per result: rank, movie_key, title, release_year, genres, score, overview")


def main(argv: list[str] | None = None) -> int:
    configure_stdout()
    parser = argparse.ArgumentParser(description="P06 semantic movie retrieval")
    parser.add_argument("--rebuild", action="store_true", help="re-embed the corpus from Parquet")
    parser.add_argument("--query", help="ad-hoc free-text query instead of the demo set")
    parser.add_argument("--like", help="find movies similar to this title")
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K, help="candidates to retrieve")
    args = parser.parse_args(argv)

    pd.set_option("display.width", 200)

    if args.rebuild or not SemanticIndex.exists():
        print("Encoding corpus with Sentence-BERT (first run downloads the model)...", flush=True)
        engine = SemanticSearchEngine.build()
        print(f"Index saved: {len(engine):,} movies -> src/06_semantic_search/artifacts/", flush=True)
    else:
        engine = SemanticSearchEngine.load()
        print(f"Loaded cached index: {len(engine):,} movies", flush=True)

    if args.query:
        print_results(f'QUERY: "{args.query}"', engine.search_text(args.query, top_k=args.top_k))
        return 0
    if args.like:
        seed = engine.resolve_title(args.like)
        frame = engine.search_similar_to_movie(movie_key=int(seed["movie_key"]), top_k=args.top_k)
        print_results(f'MORE LIKE: "{seed["title"]}" ({seed["release_year"]})', frame)
        return 0

    run_demo(engine, args.top_k)
    print("\n" + json.dumps(engine.index.stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
