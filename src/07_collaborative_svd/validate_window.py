# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/validate_window.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Đánh giá mô hình tinh chỉnh siêu tham số trên cửa sổ kiểm định thời gian từ phân vị 80% đến 90%, bảo toàn 10% cuối cho tập test độc lập.
# ==============================================================================

"""Score a tuning model on the chronological validation window (80th-90th percentile)."""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
import numpy as np
from .data import open_rating_source
from .model import SVDMovieRecommender
from .paths import project_relative_path


# [P07-VAL-WINDOW-8090] Chấm điểm tinh chỉnh siêu tham số trên cửa sổ thời gian 80-90%, giữ nguyên 10% tập test độc lập
def main() -> int:
    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="data/01_bronze/bronze_raw_movielens_ratings.parquet")
    ap.add_argument("--model", required=True)
    ap.add_argument("--output", required=True)
    a = ap.parse_args()
    model = SVDMovieRecommender.load(root / a.model)
    if model.config.split_strategy != "temporal_timestamp" or model.config.test_percent != 20:
        raise ValueError("Model tuning phải được huấn luyện với --split-strategy temporal_timestamp --test-percent 20.")
    low = model.training_summary.get("temporal_cutoff_timestamp")
    if low is None:
        raise ValueError("Không thấy temporal cutoff trong model.")
    cfg = model.config
    with open_rating_source(root / a.source, project_root=root,
                            memory_limit=cfg.duckdb_memory_limit,
                            threads=cfg.duckdb_threads) as source:
        high = source.temporal_cutoff(10)
        if high <= low:
            raise ValueError("Cutoff validation/test không hợp lệ.")
        valid_filter = f"rating_timestamp > {int(low)} AND rating_timestamp <= {int(high)}"
        query = f"SELECT user_id, movie_id, rating FROM ({source.base_query}) ratings WHERE {valid_filter}"
        n = 0; abs_err = sq_err = base_abs = base_sq = 0.0
        for rows in source.iter_batches(query, cfg.batch_size):
            users = np.asarray([x[0] for x in rows], dtype=np.int64)
            movies = np.asarray([x[1] for x in rows], dtype=np.int64)
            actual = np.asarray([x[2] for x in rows], dtype=np.float64)
            pred = model.predict_pairs(users, movies).astype(np.float64)
            base = np.full(actual.shape, np.clip(model.global_mean, 0.5, 5.0), dtype=np.float64)
            ep = pred - actual; eb = base - actual
            abs_err += float(np.abs(ep).sum()); sq_err += float(np.square(ep).sum())
            base_abs += float(np.abs(eb).sum()); base_sq += float(np.square(eb).sum())
            n += len(rows)
        if not n:
            raise ValueError("Validation window rỗng.")
        result = {
            "model_path": project_relative_path(root / a.model, root),
            "source": source.source_description,
            "training_cutoff_timestamp_80pct": int(low),
            "validation_cutoff_timestamp_90pct": int(high),
            "validation_rows": n,
            "validation_metrics": {"rmse": math.sqrt(sq_err/n), "mae": abs_err/n},
            "global_mean_baseline": {"rmse": math.sqrt(base_sq/n), "mae": base_abs/n},
            "config": cfg.to_dict(),
            "protocol": "Tune on ratings after the 80th percentile and at/before the 90th percentile; later ratings remain reserved for final test.",
        }
    out=(root/a.output).resolve(); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False)); print(f"\nDa luu: {out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
