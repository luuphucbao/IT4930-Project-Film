# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/hybrid_ranker.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Trích xuất 14 đặc trưng lai ghép chéo phân hệ và cài đặt bộ xếp hạng Giai đoạn 2 bằng GBDT kết hợp tái xếp hạng đa dạng hóa MMR.
# ==============================================================================

"""Stage 2: Hybrid Feature Engineering & GBDT Meta-Ranker with Diversity Reranking.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

from .config import (
    GBDT_PARAMS,
    HYBRID_FEATURE_COLUMNS,
    MMR_LAMBDA,
    P09_ARTIFACTS_DIR,
)
from .corpus_bridge import MovieMetadata, UnifiedMovieCatalog


# ---------------------------------------------------------------------------
# Feature Extraction
# ---------------------------------------------------------------------------
# Trích xuất đầy đủ 14 đặc trưng lai ghép (P06 SBERT, P05 nhãn/BERTopic/CPI, P07 SVD, P08 xem cùng/thương hiệu và siêu dữ liệu) cho một cặp phim mồi và ứng viên.
def extract_single_pair_features(
    catalog: UnifiedMovieCatalog,
    seed_movie_key: Optional[int],
    cand_movie_key: int,
    user_id: Optional[int] = None,
) -> Dict[str, float]:
    """Extract the exact 14 explanatory hybrid features for a (seed, candidate) pair."""
    cand_meta = catalog.movies.get(int(cand_movie_key))
    if cand_meta is None:
        return {col: 0.0 for col in HYBRID_FEATURE_COLUMNS}

    seed_meta = catalog.movies.get(int(seed_movie_key)) if seed_movie_key else None

    # 1. P06 Semantic Cosine
    p06_sim = 0.0
    if seed_meta and catalog.p06_embeddings is not None:
        s_row = catalog.p06_key_to_row.get(seed_meta.movie_key)
        c_row = catalog.p06_key_to_row.get(cand_meta.movie_key)
        if s_row is not None and c_row is not None:
            p06_sim = float(np.dot(catalog.p06_embeddings[s_row], catalog.p06_embeddings[c_row]))
            p06_sim = max(-1.0, min(1.0, p06_sim))

    # 2. P05 Tag Cosine
    p05_sim = 0.0
    if seed_meta and catalog.p05_embeddings is not None:
        s_row = catalog.p05_key_to_row.get(seed_meta.movie_key)
        c_row = catalog.p05_key_to_row.get(cand_meta.movie_key)
        if s_row is not None and c_row is not None:
            p05_sim = float(np.dot(catalog.p05_embeddings[s_row], catalog.p05_embeddings[c_row]))
            p05_sim = max(0.0, min(1.0, p05_sim))

    # 3. P05 Same BERTopic
    same_topic = 0.0
    if seed_meta and seed_meta.p05_topic_id >= 0 and cand_meta.p05_topic_id >= 0:
        if seed_meta.p05_topic_id == cand_meta.p05_topic_id:
            same_topic = 1.0

    # 4. P07 SVD Predicted Rating
    svd_pred = 3.5
    if catalog.svd_model is not None:
        if user_id is not None:
            svd_pred = float(catalog.svd_model.predict(user_id=user_id, movie_id=cand_meta.movie_key))
        else:
            svd_pred = float(cand_meta.bayesian_rating)
    svd_pred_norm = float(np.clip((svd_pred - 0.5) / 4.5, 0.0, 1.0))

    # 5. P07 User/Item Latent Affinity
    latent_affinity = 0.5
    if seed_meta and catalog.svd_model is not None:
        svd = catalog.svd_model
        s_fac = None
        c_fac = None
        if hasattr(svd, "get_movie_factor"):
            s_fac = svd.get_movie_factor(seed_meta.movie_key)
            c_fac = svd.get_movie_factor(cand_meta.movie_key)
        elif hasattr(svd, "movie_ids") and hasattr(svd, "movie_factors") and len(svd.movie_ids) > 0:
            s_pos = int(np.searchsorted(svd.movie_ids, int(seed_meta.movie_key)))
            if s_pos < len(svd.movie_ids) and int(svd.movie_ids[s_pos]) == int(seed_meta.movie_key):
                s_fac = svd.movie_factors[s_pos]
            c_pos = int(np.searchsorted(svd.movie_ids, int(cand_meta.movie_key)))
            if c_pos < len(svd.movie_ids) and int(svd.movie_ids[c_pos]) == int(cand_meta.movie_key):
                c_fac = svd.movie_factors[c_pos]
        if s_fac is not None and c_fac is not None:
            norm_s = float(np.linalg.norm(s_fac))
            norm_c = float(np.linalg.norm(c_fac))
            if norm_s > 1e-6 and norm_c > 1e-6:
                cos_sim = float(np.dot(s_fac, c_fac) / (norm_s * norm_c))
                latent_affinity = float(np.clip(0.5 * (cos_sim + 1.0), 0.0, 1.0))

    # 6 & 7. P08 Co-Watching Score & Lift
    cowatch_score, cowatch_lift = 0.0, 1.0
    if seed_meta and catalog.cowatch_bridge is not None:
        cowatch_score, cowatch_lift = catalog.cowatch_bridge.get_cowatch_metrics(
            seed_meta.movie_key, cand_meta.movie_key
        )
    cowatch_lift_clipped = float(np.clip(cowatch_lift, 0.0, 15.0))

    # 8. P08 Same Franchise
    same_franchise = 0.0
    if seed_meta and catalog.cowatch_bridge is not None:
        if catalog.cowatch_bridge.is_same_franchise(seed_meta.movie_key, cand_meta.movie_key):
            same_franchise = 1.0
        elif seed_meta.collection_name and cand_meta.collection_name:
            if seed_meta.collection_name.lower() == cand_meta.collection_name.lower():
                same_franchise = 1.0

    # 9. Genre Jaccard
    genre_jaccard = 0.0
    if seed_meta and seed_meta.genres and cand_meta.genres:
        intersection = len(seed_meta.genres & cand_meta.genres)
        union = len(seed_meta.genres | cand_meta.genres)
        if union > 0:
            genre_jaccard = float(intersection / union)

    # 10. Same Director
    same_director = 0.0
    if seed_meta and seed_meta.director and cand_meta.director:
        if seed_meta.director.lower() == cand_meta.director.lower():
            same_director = 1.0

    # 11. Cast Overlap
    cast_overlap = 0.0
    if seed_meta and seed_meta.top_cast and cand_meta.top_cast:
        s_cast = {c.lower() for c in seed_meta.top_cast}
        c_cast = {c.lower() for c in cand_meta.top_cast}
        overlap = len(s_cast & c_cast)
        cast_overlap = float(min(overlap / max(min(len(s_cast), 3), 1), 1.0))

    # 12. Release Year Proximity
    year_proximity = 0.5
    if seed_meta and seed_meta.release_year and cand_meta.release_year:
        diff = abs(seed_meta.release_year - cand_meta.release_year)
        year_proximity = float(math.exp(-diff / 15.0))

    # 13. Bayesian Rating Norm
    bayesian_norm = float(np.clip((cand_meta.bayesian_rating - 0.5) / 4.5, 0.0, 1.0))

    # 14. P05 CPI & Prestige Norm
    cpi_norm = 0.5
    if cand_meta.has_cpi_evidence and cand_meta.p05_cpi is not None:
        cpi_norm = float(np.clip(cand_meta.p05_cpi / 100.0, 0.0, 1.0))
    elif cand_meta.oscar_wins > 0:
        cpi_norm = float(np.clip(cand_meta.oscar_wins / 5.0, 0.0, 1.0))

    return {
        "p06_semantic_cosine": p06_sim,
        "p05_tag_cosine": p05_sim,
        "p05_same_bertopic": same_topic,
        "p07_svd_pred_norm": svd_pred_norm,
        "p07_user_item_affinity": latent_affinity,
        "p08_cowatch_score": cowatch_score,
        "p08_cowatch_lift": cowatch_lift_clipped,
        "p08_same_franchise": same_franchise,
        "genre_jaccard": genre_jaccard,
        "same_director": same_director,
        "cast_overlap_score": cast_overlap,
        "release_year_proximity": year_proximity,
        "bayesian_rating_norm": bayesian_norm,
        "p05_cpi_prestige_norm": cpi_norm,
    }


# Tổng hợp ma trận DataFrame kiểu float32 gồm 14 đặc trưng cho toàn bộ danh sách phim ứng viên.
def extract_candidate_features_df(
    catalog: UnifiedMovieCatalog,
    seed_movie_key: Optional[int],
    candidate_keys: List[int],
    user_id: Optional[int] = None,
) -> pd.DataFrame:
    """Build a DataFrame containing the 14 features for all candidates."""
    rows = [
        extract_single_pair_features(catalog, seed_movie_key, cand_key, user_id)
        for cand_key in candidate_keys
    ]
    df = pd.DataFrame(rows, columns=HYBRID_FEATURE_COLUMNS, index=candidate_keys)
    # Ensure float32 and no NaNs
    return df.fillna(0.0).astype(np.float32)


# ---------------------------------------------------------------------------
# Stage 2 GBDT Meta-Ranker
# ---------------------------------------------------------------------------
# [P09-GBDT-MMR-RANKER] Xếp hạng Giai đoạn 2 bằng GradientBoostingRegressor (14 đặc trưng chéo) + đa dạng hóa tham lam MMR
class Stage2GBDTRanker:
    """GBDT Meta-Ranker predicting user relevance and engagement score."""

    # Khởi tạo bộ xếp hạng GBDT Giai đoạn 2 với mô hình hồi quy và danh sách 14 cột đặc trưng lai ghép.
    def __init__(self, model: Optional[Any] = None):
        self.model = model
        self.feature_columns = HYBRID_FEATURE_COLUMNS

    # Nạp mô hình GBDT đã lưu sẵn hoặc huấn luyện mới trên tập cặp phim chuẩn hóa rồi lưu ra tệp joblib.
    @classmethod
    def train_or_load(cls, catalog: UnifiedMovieCatalog, force_retrain: bool = False) -> Stage2GBDTRanker:
        model_path = P09_ARTIFACTS_DIR / "gbdt_meta_ranker.joblib"
        if model_path.exists() and not force_retrain:
            try:
                model = joblib.load(model_path)
                return cls(model=model)
            except Exception:
                pass

        ranker = cls()
        ranker._fit_on_curated_dataset(catalog)
        model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(ranker.model, model_path)
        return ranker

    # Tạo tập huấn luyện tổng hợp gồm các cặp dương, bán dương từ P06 và mẫu âm ngẫu nhiên xung quanh các phim mỏ neo để huấn luyện GradientBoostingRegressor.
    def _fit_on_curated_dataset(self, catalog: UnifiedMovieCatalog) -> None:
        """Synthesize training pairs reflecting domain truth across P01-P08."""
        records: List[Dict[str, float]] = []
        targets: List[float] = []

        # Representative anchor seed movies across major film genres
        anchors = [
            27205,   # Inception (Sci-Fi, Nolan)
            157336,  # Interstellar (Sci-Fi, Nolan)
            155,     # The Dark Knight (Action, Nolan)
            238,     # The Godfather (Crime, Coppola)
            862,     # Toy Story (Animation, Pixar)
            603,     # The Matrix (Sci-Fi, Wachowski)
            11,      # Star Wars (Sci-Fi, Lucas)
            68718,   # Django Unchained (Western, Tarantino)
            11324,   # Shutter Island (Mystery, Scorsese)
            77,      # Memento (Thriller, Nolan)
            120,     # The Lord of the Rings: The Fellowship of the Ring (Fantasy, Jackson)
            424,     # Schindler's List (Historical Drama, Spielberg)
            13,      # Forrest Gump (Drama, Zemeckis)
            19995,   # Avatar (Sci-Fi, Cameron)
            24428,   # The Avengers (Action, MCU)
        ]

        valid_anchors = [a for a in anchors if a in catalog.movies]
        all_pool = list(catalog.movies.keys())
        rng = np.random.default_rng(42)

        for anchor_key in valid_anchors:
            anchor_meta = catalog.movies[anchor_key]

            # 1. High Relevance Positive Pairs (same franchise, same director, high co-watch)
            for cand_key in valid_anchors:
                if cand_key == anchor_key:
                    continue
                cand_meta = catalog.movies[cand_key]
                feats = extract_single_pair_features(catalog, anchor_key, cand_key)
                records.append(feats)

                # Heuristic ground truth score
                score = 0.25 * feats["p06_semantic_cosine"] + 0.25 * feats["p08_cowatch_score"] + \
                        0.20 * feats["genre_jaccard"] + 0.15 * feats["same_director"] + \
                        0.15 * feats["bayesian_rating_norm"]
                targets.append(float(np.clip(score, 0.1, 1.0)))

            # 2. Moderate relevance candidates (genre overlap from P06 corpus)
            if catalog.p06_embeddings is not None and anchor_key in catalog.p06_key_to_row:
                s_row = catalog.p06_key_to_row[anchor_key]
                s_vec = catalog.p06_embeddings[s_row]
                sims = np.dot(catalog.p06_embeddings, s_vec)
                top_15 = np.argpartition(sims, -15)[-15:]
                for idx in top_15:
                    c_key = catalog.p06_row_to_key.get(int(idx))
                    if c_key and c_key != anchor_key:
                        feats = extract_single_pair_features(catalog, anchor_key, c_key)
                        records.append(feats)
                        t_score = 0.50 * feats["p06_semantic_cosine"] + 0.25 * feats["genre_jaccard"] + 0.25 * feats["bayesian_rating_norm"]
                        targets.append(float(np.clip(t_score, 0.1, 0.95)))

            # 3. True Negatives: random sample across the catalog
            neg_samples = rng.choice(all_pool, size=15, replace=False)
            for c_key in neg_samples:
                c_key_int = int(c_key)
                if c_key_int != anchor_key:
                    feats = extract_single_pair_features(catalog, anchor_key, c_key_int)
                    records.append(feats)
                    targets.append(0.15 * feats["bayesian_rating_norm"])

        X_train = pd.DataFrame(records, columns=HYBRID_FEATURE_COLUMNS).fillna(0.0)
        y_train = np.array(targets, dtype=np.float32)

        # Train Gradient Boosting Regressor (LightGBM compatible tree structure for TreeSHAP)
        model = GradientBoostingRegressor(
            n_estimators=GBDT_PARAMS["n_estimators"],
            max_depth=GBDT_PARAMS["max_depth"],
            learning_rate=GBDT_PARAMS["learning_rate"],
            subsample=GBDT_PARAMS["subsample"],
            random_state=GBDT_PARAMS["random_state"],
        )
        model.fit(X_train, y_train)
        self.model = model

    # Trích xuất đặc trưng, chấm điểm các phim ứng viên bằng mô hình GBDT và trả về DataFrame đã sắp xếp giảm dần theo điểm dự báo.
    def score_candidates(
        self,
        catalog: UnifiedMovieCatalog,
        seed_movie_key: Optional[int],
        candidate_keys: List[int],
        user_id: Optional[int] = None,
    ) -> pd.DataFrame:
        """Score candidates using GBDT and return ranked DataFrame."""
        if not candidate_keys:
            return pd.DataFrame(columns=["movie_key", "score"] + HYBRID_FEATURE_COLUMNS)

        X_df = extract_candidate_features_df(catalog, seed_movie_key, candidate_keys, user_id)
        raw_scores = self.model.predict(X_df)

        result_df = X_df.copy()
        result_df["movie_key"] = candidate_keys
        result_df["gbdt_score"] = raw_scores
        result_df = result_df.sort_values(by="gbdt_score", ascending=False)
        return result_df

    # Áp dụng thuật toán tham lam Maximal Marginal Relevance (MMR) dựa trên độ tương đồng cosine P06 để cân bằng độ liên quan và tính đa dạng trong Top-K.
    def rerank_mmr(
        self,
        catalog: UnifiedMovieCatalog,
        ranked_df: pd.DataFrame,
        top_k: int = 10,
        lambda_param: float = MMR_LAMBDA,
    ) -> pd.DataFrame:
        """Maximal Marginal Relevance (MMR) Reranking for catalog diversity."""
        if len(ranked_df) <= top_k:
            return ranked_df

        candidate_keys = ranked_df["movie_key"].tolist()
        scores = ranked_df["gbdt_score"].values

        # Build pairwise similarity matrix between candidates from P06 embeddings
        n = len(candidate_keys)
        sim_matrix = np.zeros((n, n), dtype=np.float32)

        for i in range(n):
            sim_matrix[i, i] = 1.0
            row_i = catalog.p06_key_to_row.get(candidate_keys[i])
            if row_i is None or catalog.p06_embeddings is None:
                continue
            vec_i = catalog.p06_embeddings[row_i]
            for j in range(i + 1, n):
                row_j = catalog.p06_key_to_row.get(candidate_keys[j])
                if row_j is not None:
                    sim = float(np.dot(vec_i, catalog.p06_embeddings[row_j]))
                    sim_matrix[i, j] = sim
                    sim_matrix[j, i] = sim

        # MMR greedy selection
        selected_indices: List[int] = []
        remaining_indices = list(range(n))

        # First item is the top ranked item
        best_first = int(np.argmax(scores))
        selected_indices.append(best_first)
        remaining_indices.remove(best_first)

        while len(selected_indices) < top_k and remaining_indices:
            best_idx = None
            best_mmr_score = -float("inf")

            for cand_idx in remaining_indices:
                relevance = scores[cand_idx]
                max_sim = max(sim_matrix[cand_idx, sel_idx] for sel_idx in selected_indices)
                mmr_val = lambda_param * relevance - (1.0 - lambda_param) * max_sim

                if mmr_val > best_mmr_score:
                    best_mmr_score = mmr_val
                    best_idx = cand_idx

            if best_idx is not None:
                selected_indices.append(best_idx)
                remaining_indices.remove(best_idx)
            else:
                break

        selected_keys = [candidate_keys[idx] for idx in selected_indices]
        return ranked_df.loc[selected_keys]
