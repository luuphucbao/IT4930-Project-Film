# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/evaluate_baseline.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : So sánh sai số dự đoán (RMSE, MAE) của mô hình Funk-SVD đã huấn luyện với mô hình cơ sở dự đoán bằng trung bình toàn cục.
# ==============================================================================

"""Compare a trained P07 model with a global-mean baseline on the same holdout."""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
import numpy as np
from .data import open_rating_source
from .model import SVDMovieRecommender
from .paths import project_relative_path


# Tải mô hình SVD và tính toán đối chiếu RMSE/MAE giữa Funk-SVD với baseline trung bình toàn cục trên cùng tập kiểm thử holdout.
def main() -> int:
    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="data/01_bronze/bronze_raw_movielens_ratings.parquet")
    ap.add_argument("--model", default="src/07_collaborative_svd/artifacts/svd_model.npz")
    ap.add_argument("--output", default="src/07_collaborative_svd/artifacts/baseline_comparison.json")
    a = ap.parse_args()
    model = SVDMovieRecommender.load(root / a.model)
    cfg = model.config
    with open_rating_source(root / a.source, project_root=root,
                            memory_limit=cfg.duckdb_memory_limit,
                            threads=cfg.duckdb_threads) as source:
        cutoff = model.training_summary.get("temporal_cutoff_timestamp")
        train_filter = source.train_filter(cfg.test_percent, cfg.split_strategy, cutoff)
        test_filter = source.test_filter(cfg.test_percent, cfg.split_strategy, cutoff)
        mean = source.mean_rating(train_filter)
        query = f"SELECT user_id, movie_id, rating FROM ({source.base_query}) ratings WHERE {test_filter}"
        n = 0
        base_abs = base_sq = model_abs = model_sq = 0.0
        for rows in source.iter_batches(query, cfg.batch_size):
            users = np.asarray([x[0] for x in rows], dtype=np.int64)
            movies = np.asarray([x[1] for x in rows], dtype=np.int64)
            actual = np.asarray([x[2] for x in rows], dtype=np.float64)
            baseline = np.full(actual.shape, np.clip(mean, 0.5, 5.0), dtype=np.float64)
            pred = model.predict_pairs(users, movies).astype(np.float64)
            eb = baseline - actual
            em = pred - actual
            base_abs += float(np.abs(eb).sum()); base_sq += float(np.square(eb).sum())
            model_abs += float(np.abs(em).sum()); model_sq += float(np.square(em).sum())
            n += len(rows)
        if not n:
            raise ValueError("Tập test rỗng.")
        result = {
            "source": source.source_description,
            "model_path": project_relative_path(root / a.model, root),
            "test_rows": n,
            "baseline_global_mean": round(mean, 6),
            "global_mean_baseline": {"rmse": math.sqrt(base_sq/n), "mae": base_abs/n},
            "funk_svd": {"rmse": math.sqrt(model_sq/n), "mae": model_abs/n},
            "rmse_improvement_absolute": math.sqrt(base_sq/n) - math.sqrt(model_sq/n),
            "rmse_improvement_percent": 100.0 * (math.sqrt(base_sq/n)-math.sqrt(model_sq/n)) / math.sqrt(base_sq/n),
            "protocol": "Same held-out rows and model training split; baseline predicts the training-set mean only.",
        }
    out = (root / a.output).resolve(); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False)); print(f"\nDa luu: {out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
