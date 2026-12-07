# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/run_all.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Điều phối chạy toàn bộ quy trình P07 từ kiểm toán dữ liệu, huấn luyện Funk-SVD, đối chiếu baseline, đánh giá xếp hạng đến sinh biểu đồ chẩn đoán.
# ==============================================================================

"""Run the complete P07 collaborative filtering pipeline."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = "src.07_collaborative_svd"

ARTIFACTS = ROOT / "src" / "07_collaborative_svd" / "artifacts"
FIGURES = ROOT / "outputs" / "figures"


# Thực thi một bước con trong pipeline dưới dạng module Python và dừng ngay nếu tiến trình trả về lỗi.
def run_step(name: str, module: str, args: list[str] | None = None) -> None:
    """Run one pipeline step; stop if it fails."""
    command = [sys.executable, "-m", module]
    if args:
        command.extend(args)

    print(f"\n{'=' * 60}", flush=True)
    print(f"STEP: {name}", flush=True)
    print("=" * 60, flush=True)

    subprocess.run(command, cwd=ROOT, check=True)


# Kiểm tra tệp đầu vào hoặc đầu ra bắt buộc đã tồn tại trên đĩa và có dung lượng khác 0.
def require_file(path: Path) -> None:
    """Check that an input or output file exists and is non-empty."""
    if not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError(f"File missing or empty: {path}")


# Phân tích tham số CLI, kiểm tra dữ liệu nguồn và chạy tuần tự 5 bước của pipeline P07 kèm xác minh các tệp đầu ra.
def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the complete P07 Funk-SVD pipeline."
    )
    parser.add_argument(
        "--source",
        default="data/01_bronze/bronze_raw_movielens_ratings.parquet",
        help="Ratings source Parquet or DuckDB file.",
    )
    parser.add_argument("--factors", type=int, default=64)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--learning-rate", type=float, default=0.005)
    parser.add_argument("--regularization", type=float, default=0.01)
    parser.add_argument("--test-percent", type=int, default=10)
    parser.add_argument(
        "--split-strategy",
        choices=["temporal_timestamp", "hash"],
        default="temporal_timestamp",
    )
    parser.add_argument("--batch-size", type=int, default=250000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--rank-user-hash-mod", type=int, default=20)
    parser.add_argument("--memory-limit", default="2GB")
    parser.add_argument("--threads", type=int, default=2)

    args = parser.parse_args()

    if args.factors <= 0 or args.epochs <= 0:
        parser.error("--factors and --epochs must be positive.")
    if not 0 < args.test_percent < 100:
        parser.error("--test-percent must be between 1 and 99.")
    if args.batch_size <= 0 or args.top_k <= 0:
        parser.error("--batch-size and --top-k must be positive.")
    if args.rank_user_hash_mod <= 0 or args.threads <= 0:
        parser.error("--rank-user-hash-mod and --threads must be positive.")
    if args.learning_rate <= 0 or args.regularization < 0:
        parser.error("Learning rate must be positive; regularization non-negative.")

    source = Path(args.source).expanduser()
    if not source.is_absolute():
        source = ROOT / source
    source = source.resolve()

    # Check required local data before running expensive steps.
    require_file(source)
    require_file(ROOT / "data" / "03_gold" / "dim_movie.parquet")
    require_file(ROOT / "data" / "03_gold" / "fact_movie_ratings.parquet")

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    model = ARTIFACTS / "svd_model.npz"
    metrics = ARTIFACTS / "metrics.json"
    audit = ARTIFACTS / "source_audit.json"
    baseline = ARTIFACTS / "baseline_comparison.json"
    ranking = ARTIFACTS / "ranking_sampled_negatives.json"

    try:
        # 1. Audit the input and Gold movie-ID mapping.
        run_step("Source audit", f"{PACKAGE}.audit_source")

        # 2. Train Funk-SVD and save metrics.
        run_step(
            "Train and evaluate Funk-SVD",
            f"{PACKAGE}.cli",
            [
                "--source", str(source),
                "--factors", str(args.factors),
                "--epochs", str(args.epochs),
                "--learning-rate", str(args.learning_rate),
                "--regularization", str(args.regularization),
                "--test-percent", str(args.test_percent),
                "--split-strategy", args.split_strategy,
                "--batch-size", str(args.batch_size),
                "--seed", str(args.seed),
                "--top-k", str(args.top_k),
                "--rank-user-hash-mod", str(args.rank_user_hash_mod),
                "--memory-limit", args.memory_limit,
                "--threads", str(args.threads),
                "--output", str(model),
                "--metrics-out", str(metrics),
            ],
        )
        require_file(model)
        require_file(metrics)

        # 3. Compare against a global-mean baseline.
        run_step(
            "Baseline evaluation",
            f"{PACKAGE}.evaluate_baseline",
            [
                "--source", str(source),
                "--model", str(model),
                "--output", str(baseline),
            ],
        )

        # 4. Evaluate ranking using sampled negatives.
        run_step(
            "Sampled ranking evaluation",
            f"{PACKAGE}.evaluate_sampled_ranking",
            [
                "--source", str(source),
                "--model", str(model),
                "--output", str(ranking),
                "--negatives", "100",
                "--user-hash-mod", str(args.rank_user_hash_mod),
                "--seed", str(args.seed),
            ],
        )

        # 5. Regenerate diagnostic plots.
        run_step(
            "Diagnostic plots",
            f"{PACKAGE}.plot_diagnostics",
            [
                "--model", str(model),
                "--metrics", str(metrics),
                "--out-dir", str(FIGURES),
            ],
        )

        # Verify that key outputs really exist.
        for path in [audit, model, metrics, baseline, ranking]:
            require_file(path)

        figures = [
            p for p in FIGURES.glob("*.png")
            if p.is_file() and p.stat().st_size > 0
        ]
        if not figures:
            raise RuntimeError(f"No PNG figures generated in {FIGURES}")

        print("\nP07 PIPELINE COMPLETED SUCCESSFULLY.", flush=True)
        print("\nVerified outputs:")
        for path in [audit, model, metrics, baseline, ranking]:
            print(f"  [OK] {path.relative_to(ROOT)}")
        for path in sorted(figures):
            print(f"  [OK] {path.relative_to(ROOT)}")

        return 0

    except (subprocess.CalledProcessError, FileNotFoundError, RuntimeError) as exc:
        print(f"\nP07 PIPELINE FAILED: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
