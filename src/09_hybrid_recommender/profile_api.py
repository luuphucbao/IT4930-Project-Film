# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/profile_api.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Công cụ dòng lệnh đo đạc độ trễ p50/p95 cục bộ cho từng chặng của HybridMovieRecommenderAPI trên tập phim mồi cố định.
# ==============================================================================

"""Measure the local P09 API on a fixed set of movie queries."""

from __future__ import annotations

import argparse
from collections import Counter
from statistics import median
from time import perf_counter

import numpy as np

from .api import HybridMovieRecommenderAPI


SEED_TITLES = ("Inception (2010)", "The Matrix (1999)", "Toy Story (1995)", "The Godfather (1972)")
TIMINGS = {
    "stage1_ms": "Candidate retrieval",
    "stage2_ms": "Ranking and MMR",
    "recommendation_ms": "Retrieval and ranking subtotal",
    "shap_ms": "Explanation and result assembly",
    "total_ms": "Total API call",
}


# Phân tích tham số dòng lệnh, chạy khởi động nóng và thống kê độ trễ p50/p95 theo từng chặng của API gợi ý.
def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=10, help="Measured calls per seed (default: 10).")
    parser.add_argument("--top-k", type=int, default=5, help="Requested recommendations per call (default: 5).")
    parser.add_argument("--warmup", type=int, default=2, help="Warm-up calls per seed (default: 2).")
    parser.add_argument("--no-shap", action="store_true", help="Disable TreeSHAP for the comparison run.")
    args = parser.parse_args()
    if args.repeat < 1 or args.top_k < 1 or args.warmup < 0:
        parser.error("--repeat and --top-k must be positive and --warmup must be nonnegative.")

    started = perf_counter()
    api = HybridMovieRecommenderAPI.get_instance()
    print(f"API initialization: {(perf_counter() - started) * 1000:.2f} ms")
    print(f"Top-K: {args.top_k}; TreeSHAP: {'off' if args.no_shap else 'on'}; warm-up: {args.warmup} per seed")
    print(f"Seeds: {', '.join(SEED_TITLES)}")

    options = {"top_k": args.top_k, "include_shap": not args.no_shap}
    for _ in range(args.warmup):
        for title in SEED_TITLES:
            api.recommend(seed_title_or_key=title, **options)

    samples = {name: [] for name in TIMINGS}
    sources = Counter()
    empty_queries = Counter()
    for _ in range(args.repeat):
        for title in SEED_TITLES:
            result = api.recommend(seed_title_or_key=title, **options)
            if result["status"] != "success" or not result["recommendations"]:
                empty_queries[title] += 1
                continue
            sources[result["engine_source"], result["svd_source"]] += 1
            for name in TIMINGS:
                samples[name].append(result["latency_ms"][name])

    count = len(samples["total_ms"])
    print(f"Successful calls: {count}/{args.repeat * len(SEED_TITLES)}")
    for (engine, svd), source_count in sources.items():
        print(f"engine_source={engine}, svd_source={svd}, calls={source_count}")
    for title, empty_count in empty_queries.items():
        print(f"No recommendations for {title}: {empty_count} calls")
    if count == 0:
        return 1

    print(f"{'Stage':<36} {'p50 (ms)':>10} {'p95 (ms)':>10}")
    for name, label in TIMINGS.items():
        values = samples[name]
        print(f"{label:<36} {median(values):>10.2f} {np.percentile(values, 95):>10.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
