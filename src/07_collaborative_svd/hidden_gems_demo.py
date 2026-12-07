# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/hidden_gems_demo.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Minh họa khai phá phim ít phổ biến (nhóm 25% đuôi dài) có điểm dự đoán SVD cao và xuất bảng CSV đối chiếu với gợi ý theo độ phổ biến.
# ==============================================================================

"""Find low-popularity/high-score candidates and compare with a popularity baseline."""
from __future__ import annotations
import argparse, csv
from pathlib import Path
import numpy as np
from .data import open_rating_source
from .model import SVDMovieRecommender


# [P07-HIDDEN-GEMS] Khai phá phim đuôi dài (nhóm 25% ít phổ biến nhất) có điểm dự đoán SVD cá nhân hóa cao nhất
def main() -> int:
    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser()
    ap.add_argument("--user-id", type=int, default=100418)
    ap.add_argument("--source", default="data/01_bronze/bronze_raw_movielens_ratings.parquet")
    ap.add_argument("--model", default="src/07_collaborative_svd/artifacts/svd_model.npz")
    ap.add_argument("--top-k", type=int, default=10)
    a = ap.parse_args()
    model = SVDMovieRecommender.load(root / a.model); cfg = model.config
    known_users = set(map(int, model.user_ids.tolist()))
    if a.user_id not in known_users:
        raise SystemExit(f"User {a.user_id} khong co trong tap train cua model. Hay chon user_id khac.")
    if a.top_k < 1:
        raise SystemExit("top-k phai >= 1")

    with open_rating_source(root / a.source, project_root=root,
                            memory_limit=cfg.duckdb_memory_limit,
                            threads=cfg.duckdb_threads) as source:
        cutoff = model.training_summary.get("temporal_cutoff_timestamp")
        train_filter = source.train_filter(cfg.test_percent, cfg.split_strategy, cutoff)
        seen_query = f"""
            SELECT DISTINCT movie_id FROM ({source.base_query}) ratings
            WHERE user_id = {int(a.user_id)} AND ({train_filter})
        """
        seen = {int(r[0]) for r in source.connection.execute(seen_query).fetchall()}
        popularity_query = f"""
            SELECT movie_id, COUNT(*) AS n FROM ({source.base_query}) ratings
            WHERE ({train_filter}) GROUP BY movie_id
        """
        popularity = {int(mid): int(n) for mid, n in source.connection.execute(popularity_query).fetchall()}
        candidate_ids = np.asarray([int(mid) for mid in model.movie_ids if int(mid) not in seen], dtype=np.int64)
        if candidate_ids.size == 0:
            raise SystemExit("Khong con phim ung vien sau khi loai phim da danh gia.")
        scores = model.predict_many(a.user_id, candidate_ids)
        counts = np.asarray([popularity.get(int(mid), 0) for mid in candidate_ids], dtype=np.int64)
        threshold = int(np.quantile(counts, 0.25))
        rare_idx = np.flatnonzero(counts <= threshold)
        rare_order = rare_idx[np.argsort(scores[rare_idx])[::-1]][:a.top_k]
        popular_order = np.lexsort((-scores, -counts))[:a.top_k]
        selected = [("hidden_gem_candidate", rank, int(candidate_ids[i]), int(counts[i]), float(scores[i]))
                    for rank, i in enumerate(rare_order, 1)]
        selected += [("popularity_baseline", rank, int(candidate_ids[i]), int(counts[i]), float(scores[i]))
                     for rank, i in enumerate(popular_order, 1)]
        movie_ids = sorted({row[2] for row in selected})
        id_list = ",".join(map(str, movie_ids))
        dim_path = root / "data/03_gold/dim_movie.parquet"
        dim_literal = str(dim_path).replace("'", "''")
        title_rows = source.connection.execute(f"""
            SELECT movie_key, title, release_year
            FROM read_parquet('{dim_literal}')
            WHERE movie_key IN ({id_list})
        """).fetchall()
        titles = {int(mid): (title, year) for mid, title, year in title_rows}

    out_dir = root / "src/07_collaborative_svd/artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"hidden_gems_user_{a.user_id}.csv"
    with out.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["recommendation_type", "rank", "movie_key", "title", "release_year",
                         "train_rating_count", "predicted_rating", "popularity_threshold_bottom_25pct"])
        for kind, rank, mid, count, score in selected:
            title, year = titles.get(mid, (None, None))
            writer.writerow([kind, rank, mid, title, year, count, round(score, 6), threshold])
    print(f"User: {a.user_id}")
    print(f"Popularity threshold for bottom-quartile candidates: <= {threshold} train ratings")
    print(f"Saved comparison CSV: {out}")
    print("Open the CSV and compare rows marked hidden_gem_candidate with popularity_baseline.")
    print("This is an illustrative case study, not statistical proof of recommendation quality.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
