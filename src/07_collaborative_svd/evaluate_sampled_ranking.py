# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/evaluate_sampled_ranking.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Đánh giá chất lượng xếp hạng Top-K (Hit Rate@K, NDCG@K, Precision@K) theo giao thức lấy mẫu âm chưa xem cho tập người dùng holdout.
# ==============================================================================

"""Evaluate Top-K ranking with held-out positives plus sampled unseen negatives."""
from __future__ import annotations
import argparse, json, math
from collections import defaultdict
from pathlib import Path
import numpy as np
from .data import open_rating_source
from .model import SVDMovieRecommender
from .paths import project_relative_path


# [P07-SAMPLED-RANKING] Đánh giá xếp hạng Top-10 (HR@10, NDCG@10) với 1 phim dương cuối cùng + 100 phim âm chưa xem
def main() -> int:
    root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="data/01_bronze/bronze_raw_movielens_ratings.parquet")
    ap.add_argument("--model", default="src/07_collaborative_svd/artifacts/svd_model.npz")
    ap.add_argument("--output", default="src/07_collaborative_svd/artifacts/ranking_sampled_negatives.json")
    ap.add_argument("--negatives", type=int, default=100)
    ap.add_argument("--user-hash-mod", type=int, default=20, help="Take users with hash(user_id) %% this == 0")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    if a.negatives < 1 or a.user_hash_mod < 1:
        raise ValueError("negatives và user-hash-mod phải >= 1")
    model = SVDMovieRecommender.load(root / a.model); cfg = model.config
    catalog = model.movie_ids.astype(np.int64, copy=False)
    catalog_set = set(map(int, catalog.tolist()))
    with open_rating_source(root / a.source, project_root=root,
                            memory_limit=cfg.duckdb_memory_limit,
                            threads=cfg.duckdb_threads) as source:
        cutoff = model.training_summary.get("temporal_cutoff_timestamp")
        train_filter = source.train_filter(cfg.test_percent, cfg.split_strategy, cutoff)
        test_filter = source.test_filter(cfg.test_percent, cfg.split_strategy, cutoff)
        sampled = f"hash(user_id) % {a.user_hash_mod} = 0"
        test_query = f"""
            SELECT user_id, movie_id, rating, rating_timestamp FROM ({source.base_query}) ratings
            WHERE ({test_filter}) AND ({sampled}) ORDER BY user_id, rating_timestamp
        """
        test_by_user: dict[int, list[tuple[int, float, int]]] = defaultdict(list)
        for rows in source.iter_batches(test_query, cfg.batch_size):
            for uid, mid, rating, timestamp in rows:
                test_by_user[int(uid)].append((int(mid), float(rating), int(timestamp)))

        train_query = f"""
            SELECT user_id, movie_id FROM ({source.base_query}) ratings
            WHERE ({train_filter}) AND ({sampled}) ORDER BY user_id
        """
        seen_by_user: dict[int, set[int]] = defaultdict(set)
        for rows in source.iter_batches(train_query, cfg.batch_size):
            for uid, mid in rows:
                seen_by_user[int(uid)].add(int(mid))

        known_users = set(map(int, model.user_ids.tolist()))
        k = cfg.top_k; threshold = cfg.relevant_threshold
        users_scored = users_with_positive = hits = 0
        ndcg_sum = precision_sum = 0.0
        positives_total = candidates_total = 0
        for uid, heldout in test_by_user.items():
            if uid not in known_users:
                continue  # user cold-start is handled by P09's fallback
            heldout_ids = {mid for mid, _, _ in heldout}
            seen = seen_by_user.get(uid, set())
            # Use one relevant held-out item per user (latest eligible event), a
            # common Top-K benchmark protocol; keep every other held-out item out
            # of the sampled-negative pool to avoid mislabeling it as unknown.
            eligible_positives = [
                (mid, timestamp) for mid, rating, timestamp in heldout
                if rating >= threshold and mid in catalog_set and mid not in seen
            ]
            if not eligible_positives:
                continue
            positive_id = max(eligible_positives, key=lambda pair: pair[1])[0]
            positives = {positive_id}
            excluded = seen | heldout_ids
            available = np.fromiter((mid for mid in catalog if int(mid) not in excluded), dtype=np.int64)
            if available.size == 0:
                continue
            rng = np.random.default_rng(a.seed + (uid % 2_147_483_647))
            take = min(a.negatives, int(available.size))
            negatives = rng.choice(available, size=take, replace=False)
            candidates = np.concatenate((np.asarray([positive_id], dtype=np.int64), negatives))
            labels = candidates == positive_id
            scores = model.predict_many(uid, candidates)
            order = np.argsort(scores)[::-1][:k]
            top_labels = labels[order]
            hit = bool(np.any(top_labels))
            discounts = 1.0 / np.log2(np.arange(2, len(top_labels) + 2))
            dcg = float(np.sum(top_labels.astype(np.float64) * discounts))
            ideal_n = min(len(positives), k)
            idcg = float(np.sum(1.0 / np.log2(np.arange(2, ideal_n + 2))))
            ndcg_sum += dcg / idcg if idcg else 0.0
            precision_sum += float(top_labels.sum()) / max(1, len(top_labels))
            hits += int(hit); users_scored += 1
            users_with_positive += 1; positives_total += len(positives); candidates_total += len(candidates)

        result = {
            "source": source.source_description,
            "model_path": project_relative_path(root / a.model, root),
            "users_scored": users_scored,
            "users_with_at_least_one_heldout_relevant_item": users_with_positive,
            "heldout_positive_users": positives_total,
            "negative_samples_per_user_requested": a.negatives,
            "average_candidates_per_user": candidates_total / users_scored if users_scored else 0.0,
            f"hit_rate@{k}": hits / users_scored if users_scored else 0.0,
            f"ndcg@{k}": ndcg_sum / users_scored if users_scored else 0.0,
            f"precision@{k}": precision_sum / users_scored if users_scored else 0.0,
            "protocol": {
                "split": cfg.split_strategy,
                "relevance_threshold": threshold,
                "users": f"hash(user_id) % {a.user_hash_mod} = 0, users known in training only",
                "candidates": "one positive per user (latest held-out rating >= threshold and not seen in train) plus randomly sampled unseen items from the model's training catalog; all train-seen items and all held-out items excluded from negative sampling",
                "negative_sampling_seed": a.seed,
                "warning": "Sampled-negative ranking metrics depend on negative count and protocol; compare only with results using the same protocol.",
            },
        }
    out=(root/a.output).resolve(); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False)); print(f"\nDa luu: {out}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
