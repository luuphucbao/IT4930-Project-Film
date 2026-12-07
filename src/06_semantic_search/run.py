# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/run.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Điểm vào CLI điều phối toàn bộ pipeline P06: dựng/nạp chỉ mục,
#            chạy đánh giá định lượng, xuất biểu đồ và minh họa truy vấn mẫu.
# ==============================================================================

"""Run P06 semantic movie retrieval pipeline from the repository root.

Reproducible Pipeline:
    python -m src.06_semantic_search.run              # loads cached index (or builds), evaluates, plots & demos
    python -m src.06_semantic_search.run --rebuild    # re-embeds corpus, runs evaluation & regenerates figures
    python -m src.06_semantic_search.run --query "a heist gone wrong in Tokyo"
    python -m src.06_semantic_search.run --like "Inception (2010)"
"""

from __future__ import annotations

import argparse
import json
import sys

import pandas as pd

from .config import DEFAULT_TOP_K, EVAL_METRICS_FILE
from .evaluation import run_full_evaluation
from .index import SemanticIndex
from .search import SemanticMovieRetriever, SemanticSearchEngine
from .visualize import generate_all_figures

DEMO_QUERIES = [
    "a psychological thriller where memory and identity start to unravel",
    "an animated family adventure about talking animals on a long journey",
    "a documentary exposing corporate corruption and environmental damage",
    "two strangers fall in love against the backdrop of a war",
]

BENCHMARK_DEMO_MOVIES = [
    ("Inception", 2010),
    ("Interstellar", 2014),
]


# Cấu hình lại luồng xuất chuẩn stdout/stderr sang UTF-8 để hiển thị đúng tên phim tiếng Việt và ký tự đặc biệt trên Windows.
def configure_stdout() -> None:
    """Windows consoles default to cp1258/cp437, which mangles movie titles."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):  # pragma: no cover - non-reconfigurable stream
            pass


# In bảng kết quả tìm kiếm Top-K gọn gàng kèm tiêu đề, thứ hạng, điểm cosine, năm và thể loại.
def print_results(heading: str, frame: pd.DataFrame) -> None:
    print(f"\n{heading}")
    print("-" * len(heading))
    view = frame[["rank", "score", "title", "release_year", "genres"]].copy()
    view["genres"] = view["genres"].str.slice(0, 32)
    print(view.to_string(index=False, max_colwidth=42))


# Chạy phần minh họa trực quan trên các truy vấn ngôn ngữ tự nhiên và các phim chuẩn mẫu (Inception, Interstellar).
def run_demo(engine: SemanticSearchEngine, top_k: int) -> None:
    stats = engine.index.stats
    print("\n" + "=" * 80)
    print("P06 — CONTENT-BASED SEMANTIC MOVIE RETRIEVAL (SENTENCE-BERT all-MiniLM-L6-v2)")
    print("=" * 80)
    print(f"Model      : {engine.index.model_name} ({engine.index.dimension} dimensions)")
    print(f"Corpus     : {len(engine):,} movies  ({stats.get('catalog_source', 'n/a')})")
    print(f"Years      : {stats.get('release_year_min', 'n/a')} -> {stats.get('release_year_max', 'n/a')} ({stats.get('distinct_years', 'n/a')} distinct years)")
    print(f"Enrichment : genres={stats.get('with_genres', 'n/a')} | directors={stats.get('with_directors', 'n/a')} | cast={stats.get('with_top_cast', 'n/a')} | omdb_plot={stats.get('with_omdb_plot', 'n/a')} | tags={stats.get('with_user_tags', 'n/a')}")

    print("\n[--- 1. NATURAL LANGUAGE FREE-TEXT QUERIES ---]")
    for query in DEMO_QUERIES:
        print_results(f'QUERY: "{query}"', engine.search_text(query, top_k=top_k))

    print("\n[--- 2. CANONICAL MOVIE-TO-MOVIE BENCHMARK SCENARIOS ---]")
    for title, yr in BENCHMARK_DEMO_MOVIES:
        try:
            seed = engine.resolve_title(title, release_year=yr)
            similar = engine.search_similar_to_movie(movie_key=int(seed["movie_key"]), top_k=top_k)
            print_results(f'MORE LIKE: "{seed["title"]}" ({seed["release_year"]})', similar)
        except KeyError as err:
            print(f"Notice: Movie {title} ({yr}) could not be resolved: {err}")

    print("\nColumns per result: rank, movie_key, title, release_year, genres, score, overview")


# Phân tích tham số dòng lệnh và thực thi pipeline P06 (xây dựng/nạp chỉ mục, truy vấn nhanh, đánh giá, vẽ biểu đồ, demo).
def main(argv: list[str] | None = None) -> int:
    configure_stdout()
    parser = argparse.ArgumentParser(description="P06 semantic movie retrieval pipeline")
    parser.add_argument("--rebuild", action="store_true", help="re-embed the corpus from Parquet")
    parser.add_argument("--query", help="ad-hoc free-text query instead of the demo set")
    parser.add_argument("--like", help="find movies similar to this title e.g. 'Inception' or 'Arrival (2016)'")
    parser.add_argument("--year", type=int, help="optional release year for --like disambiguation")
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K, help="candidates to retrieve")
    parser.add_argument("--skip-eval", action="store_true", help="skip running evaluation benchmarks")
    parser.add_argument("--skip-plots", action="store_true", help="skip generating publication figures")
    args = parser.parse_args(argv)

    pd.set_option("display.width", 200)

    if args.rebuild or not SemanticIndex.exists():
        print("Encoding corpus with Sentence-BERT (first run downloads model weights)...", flush=True)
        engine = SemanticMovieRetriever.build()
        print(f"Index saved: {len(engine):,} movies -> src/06_semantic_search/artifacts/", flush=True)
    else:
        engine = SemanticMovieRetriever.load()
        print(f"Loaded cached index: {len(engine):,} movies", flush=True)

    if args.query:
        print_results(f'QUERY: "{args.query}"', engine.search_text(args.query, top_k=args.top_k))
        return 0
    if args.like:
        seed = engine.resolve_title(args.like, release_year=args.year)
        frame = engine.search_similar_to_movie(movie_key=int(seed["movie_key"]), top_k=args.top_k)
        print_results(f'MORE LIKE: "{seed["title"]}" ({seed["release_year"]})', frame)
        return 0

    # Pipeline automation (evaluation + figures)
    metrics_report = {}
    if not args.skip_eval:
        metrics_report = run_full_evaluation(engine)

    if not args.skip_plots:
        if not metrics_report and EVAL_METRICS_FILE.exists():
            metrics_report = json.loads(EVAL_METRICS_FILE.read_text(encoding="utf-8"))
        generate_all_figures(engine, metrics_report)

    run_demo(engine, min(args.top_k, 10))
    print("\nCorpus stats summary:")
    print(json.dumps(engine.index.stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
