# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/cli.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Cung cấp giao diện dòng lệnh (CLI) để huấn luyện, đánh giá và lưu trữ mô hình Bias-Aware Funk-SVD cùng chỉ số đánh giá.
# ==============================================================================

"""Command-line entry point for P07 training and evaluation."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Optional, Sequence

from .config import SVDConfig
from .data import open_rating_source
from .model import SVDMovieRecommender
from .paths import project_relative_path


# Xây dựng bộ phân tích tham số dòng lệnh cho quá trình huấn luyện, chia tập dữ liệu và đánh giá mô hình P07.
def build_parser() -> argparse.ArgumentParser:
    project_root = Path(__file__).resolve().parents[2]
    default_artifacts = project_root / "src" / "07_collaborative_svd" / "artifacts"
    parser = argparse.ArgumentParser(
        description="Train and evaluate P07 bias-aware Funk-SVD on MovieLens ratings."
    )
    parser.add_argument(
        "--source",
        default=None,
        help="Optional .duckdb or ratings .parquet path. Default: discover data/movie_lakehouse.duckdb, Gold, Silver, then Bronze.",
    )
    parser.add_argument("--factors", type=int, default=64, help="Number of latent factors (default: 64).")
    parser.add_argument("--epochs", type=int, default=5, help="Full passes over train split (default: 5).")
    parser.add_argument("--learning-rate", type=float, default=0.005)
    parser.add_argument("--regularization", type=float, default=0.02)
    parser.add_argument("--test-percent", type=int, default=10, help="Approximate holdout percentage (default: 10).")
    parser.add_argument("--split-strategy", choices=("temporal_timestamp", "hash"), default="temporal_timestamp", help="Chronological rating-event split (default) or reproducible hash split.")
    parser.add_argument("--batch-size", type=int, default=250_000, help="Rows per DuckDB chunk (default: 250000).")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-user-hash-mod", type=int, default=20, help="Evaluate ranking for about 1/M users (default: 20).")
    parser.add_argument("--memory-limit", default="2GB", help="DuckDB query memory limit (default: 2GB).")
    parser.add_argument("--threads", type=int, default=2, help="DuckDB thread count (default: 2).")
    parser.add_argument(
        "--output",
        type=Path,
        default=default_artifacts / "svd_model.npz",
        help="Output model file (NPZ; default under module artifacts).",
    )
    parser.add_argument(
        "--metrics-out",
        type=Path,
        default=default_artifacts / "metrics.json",
        help="Output metrics JSON (default under module artifacts).",
    )
    return parser


# Điều phối luồng CLI: đọc nguồn đánh giá, huấn luyện SVDMovieRecommender, đánh giá tập kiểm thử và ghi tệp mô hình/chỉ số.
def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    project_root = Path(__file__).resolve().parents[2]
    config = SVDConfig(
        factors=args.factors,
        epochs=args.epochs,
        learning_rate=args.learning_rate,
        regularization=args.regularization,
        test_percent=args.test_percent,
        split_strategy=args.split_strategy,
        seed=args.seed,
        batch_size=args.batch_size,
        top_k=args.top_k,
        rank_user_hash_mod=args.rank_user_hash_mod,
        duckdb_memory_limit=args.memory_limit,
        duckdb_threads=args.threads,
    )

    try:
        with open_rating_source(
            source_path=args.source,
            project_root=project_root,
            memory_limit=config.duckdb_memory_limit,
            threads=config.duckdb_threads,
        ) as source:
            print(f"[P07] Source: {source.source_description}")
            fit_started = time.perf_counter()
            model = SVDMovieRecommender(config).fit(source)
            fit_seconds = time.perf_counter() - fit_started
            print(f"[P07] Training complete in {fit_seconds:.1f}s. Evaluating held-out data...")
            evaluation_started = time.perf_counter()
            metrics = model.evaluate(source)
            evaluation_seconds = time.perf_counter() - evaluation_started
            model_path = model.save(args.output)
            metrics_path = args.metrics_out.expanduser().resolve()
            metrics_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "module": "P07 Collaborative Filtering SVD",
                "config": config.to_dict(),
                "training_summary": model.training_summary,
                "runtime_seconds": {"fit": fit_seconds, "evaluation": evaluation_seconds},
                "evaluation": metrics,
                "model_path": project_relative_path(model_path, project_root),
            }
            metrics_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

        print(f"[P07] Model saved: {model_path}")
        print(f"[P07] Metrics saved: {metrics_path}")
        print(json.dumps(payload["evaluation"], indent=2, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(f"[P07] ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
