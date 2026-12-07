# ==============================================================================
# Phân hệ  : P07 — Collaborative Filtering (Bias-Aware Funk-SVD)
# Tệp      : src/07_collaborative_svd/model.py
# Phụ trách: Nguyễn Hoàng Anh (202416121)
# Mô tả    : Cài đặt mô hình lọc cộng tác Bias-Aware Funk-SVD huấn luyện theo lô thưa (SciPy COO + Numba SGD), dự đoán, gợi ý Top-K, lưu/tải NPZ và đánh giá.
# ==============================================================================

"""Bias-aware Funk-SVD recommender with chunked DuckDB I/O."""

from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, Optional, Sequence

import numpy as np

try:
    from scipy.sparse import coo_matrix
    SCIPY_SPARSE_AVAILABLE = True
except Exception:  # pragma: no cover - exercised when dependency is absent
    coo_matrix = None  # type: ignore[assignment]
    SCIPY_SPARSE_AVAILABLE = False

from .config import SVDConfig
from .data import RatingSource

try:  # Numba keeps the 32M-rating SGD loop in compiled code.
    from numba import njit
    NUMBA_AVAILABLE = True
except Exception:  # pragma: no cover - exercised on installations without Numba
    NUMBA_AVAILABLE = False

    # Decorator dự phòng giữ nguyên hàm gốc khi môi trường chưa cài đặt thư viện Numba.
    def njit(*args, **kwargs):  # type: ignore[misc]
        # Hàm bao nội bộ trả về nguyên vẹn hàm được trang trí mà không biên dịch JIT.
        def decorate(func):
            return func
        return decorate


# [P07-FUNKSVD-NUMBA] Nhân SGD biên dịch JIT bằng Numba cập nhật r_hat = mu + b_u + b_i + p_u^T q_i kèm điều chuẩn L2
@njit(cache=True)
def _sgd_update(
    user_indices: np.ndarray,
    movie_indices: np.ndarray,
    ratings: np.ndarray,
    user_factors: np.ndarray,
    movie_factors: np.ndarray,
    user_bias: np.ndarray,
    movie_bias: np.ndarray,
    global_mean: float,
    learning_rate: float,
    regularization: float,
) -> float:
    """Update parameters in-place for one chunk; return summed squared error."""
    squared_error = 0.0
    for row in range(ratings.shape[0]):
        u = user_indices[row]
        i = movie_indices[row]
        prediction = global_mean + user_bias[u] + movie_bias[i]
        for factor in range(user_factors.shape[1]):
            prediction += user_factors[u, factor] * movie_factors[i, factor]
        error = ratings[row] - prediction
        squared_error += error * error

        user_bias[u] += learning_rate * (error - regularization * user_bias[u])
        movie_bias[i] += learning_rate * (error - regularization * movie_bias[i])
        for factor in range(user_factors.shape[1]):
            old_user = user_factors[u, factor]
            old_movie = movie_factors[i, factor]
            user_factors[u, factor] = old_user + learning_rate * (
                error * old_movie - regularization * old_user
            )
            movie_factors[i, factor] = old_movie + learning_rate * (
                error * old_user - regularization * old_movie
            )
    return squared_error


# Đóng gói một lô đánh giá thành ma trận tương tác thưa scipy.sparse.coo_matrix giữ nguyên các cặp tọa độ quan sát được.
def _as_sparse_interaction_batch(
    user_indices: np.ndarray,
    movie_indices: np.ndarray,
    ratings: np.ndarray,
    n_users: int,
    n_movies: int,
):
    """Represent one batch as a SciPy COO user-item interaction matrix.

    COO is used deliberately because it stores only observed interactions and
    preserves duplicate coordinates as separate rating events. It avoids
    materializing the full dense user-item matrix and lets the existing SGD
    update consume the sparse matrix's coordinate arrays directly.
    """
    if not SCIPY_SPARSE_AVAILABLE or coo_matrix is None:
        raise RuntimeError(
            "P07 cần scipy.sparse để biểu diễn ma trận tương tác thưa. "
            "Hãy chạy `python -m pip install scipy` và thêm scipy vào requirements.txt."
        )

    sparse_batch = coo_matrix(
        (
            np.asarray(ratings, dtype=np.float32),
            (
                np.asarray(user_indices, dtype=np.int32),
                np.asarray(movie_indices, dtype=np.int32),
            ),
        ),
        shape=(int(n_users), int(n_movies)),
        dtype=np.float32,
    )
    if sparse_batch.nnz != len(ratings):
        raise RuntimeError(
            f"SciPy Sparse làm thay đổi số rating trong batch: "
            f"nnz={sparse_batch.nnz}, ratings={len(ratings)}."
        )
    return sparse_batch


# Vòng lặp cập nhật SGD viết bằng Python thuần làm phương án dự phòng trên tập dữ liệu nhỏ khi không có Numba.
def _sgd_update_python(
    user_indices: np.ndarray,
    movie_indices: np.ndarray,
    ratings: np.ndarray,
    user_factors: np.ndarray,
    movie_factors: np.ndarray,
    user_bias: np.ndarray,
    movie_bias: np.ndarray,
    global_mean: float,
    learning_rate: float,
    regularization: float,
) -> float:
    """Small-data fallback. Install Numba before training the full dataset."""
    squared_error = 0.0
    for row, (u_value, i_value, rating) in enumerate(zip(user_indices, movie_indices, ratings)):
        u, i = int(u_value), int(i_value)
        prediction = float(global_mean + user_bias[u] + movie_bias[i] + np.dot(user_factors[u], movie_factors[i]))
        error = float(rating - prediction)
        squared_error += error * error
        user_bias[u] += learning_rate * (error - regularization * user_bias[u])
        movie_bias[i] += learning_rate * (error - regularization * movie_bias[i])
        old_user = user_factors[u].copy()
        old_movie = movie_factors[i].copy()
        user_factors[u] += learning_rate * (error * old_movie - regularization * old_user)
        movie_factors[i] += learning_rate * (error * old_user - regularization * old_movie)
    return squared_error


# [P07-SVD-SPARSE-COO] Huấn luyện Bias-Aware Funk-SVD 64 nhân tố theo lô scipy.sparse.coo_matrix (không tạo ma trận đặc) & dự phòng cold-start
class SVDMovieRecommender:
    """Collaborative filtering model for the Movie Intelligence Platform.

    Public IDs are the source IDs used by P01: MovieLens ``user_key`` and
    canonical ``movie_key`` (TMDB ID). Internally, IDs are mapped to compact
    zero-based array positions; no giant dense user-item matrix is created.
    """

    FORMAT_VERSION = 1

    # Khởi tạo trạng thái rỗng cho mô hình Funk-SVD gồm cấu hình siêu tham số, mảng ID, ma trận nhân tố ẩn và vector bias.
    def __init__(self, config: Optional[SVDConfig] = None) -> None:
        self.config = config or SVDConfig()
        self.user_ids = np.empty(0, dtype=np.int64)
        self.movie_ids = np.empty(0, dtype=np.int64)
        self.user_factors = np.empty((0, self.config.factors), dtype=np.float32)
        self.movie_factors = np.empty((0, self.config.factors), dtype=np.float32)
        self.user_bias = np.empty(0, dtype=np.float32)
        self.movie_bias = np.empty(0, dtype=np.float32)
        self.global_mean = 0.0
        self.is_fitted = False
        self.training_summary: Dict[str, Any] = {}

    # Chuyển chuỗi mã định danh sang mảng NumPy kiểu int64 thống nhất.
    @staticmethod
    def _to_id_array(values: Sequence[int]) -> np.ndarray:
        return np.asarray(values, dtype=np.int64)

    # Ánh xạ mảng user_id ngoài sang chỉ số nội bộ (0-based int32) bằng tìm kiếm nhị phân trên self.user_ids.
    def _encode_users(self, values: np.ndarray) -> np.ndarray:
        return np.searchsorted(self.user_ids, values).astype(np.int32, copy=False)

    # Ánh xạ mảng movie_id ngoài sang chỉ số nội bộ (0-based int32) bằng tìm kiếm nhị phân trên self.movie_ids.
    def _encode_movies(self, values: np.ndarray) -> np.ndarray:
        return np.searchsorted(self.movie_ids, values).astype(np.int32, copy=False)

    # Chuyển một lô bản ghi thô từ DuckDB thành các mảng chỉ số user, chỉ số movie, điểm rating và timestamp.
    def _encode_batch(self, rows: Sequence[tuple]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        arr = np.asarray(rows, dtype=np.float64)
        users = arr[:, 0].astype(np.int64)
        movies = arr[:, 1].astype(np.int64)
        ratings = arr[:, 2].astype(np.float32)
        timestamps = arr[:, 3].astype(np.int64)
        return self._encode_users(users), self._encode_movies(movies), ratings, timestamps

    # Huấn luyện mô hình Bias-Aware Funk-SVD qua nhiều epoch theo từng lô thưa COO trên luồng dữ liệu DuckDB với suy giảm tốc độ học.
    def fit(self, source: RatingSource) -> "SVDMovieRecommender":
        """Fit using chunked ratings represented as SciPy sparse COO batches."""
        if not SCIPY_SPARSE_AVAILABLE:
            raise RuntimeError(
                "P07 cần scipy.sparse để biểu diễn ma trận tương tác thưa. "
                "Hãy cài dependency bằng `python -m pip install scipy`."
            )
        cfg = self.config
        temporal_cutoff = (
            source.temporal_cutoff(cfg.test_percent)
            if cfg.split_strategy == "temporal_timestamp"
            else None
        )
        split_train = source.train_filter(cfg.test_percent, cfg.split_strategy, temporal_cutoff)
        split_test = source.test_filter(cfg.test_percent, cfg.split_strategy, temporal_cutoff)
        train_count = source.count(split_train)
        test_count = source.count(split_test)
        if train_count < 2 or test_count < 1:
            raise ValueError(
                f"Không đủ dữ liệu cho train/test split: train={train_count}, test={test_count}. "
                "Hãy kiểm tra ratings và tăng số dòng dữ liệu."
            )
        if not NUMBA_AVAILABLE and train_count > 100_000:
            raise RuntimeError(
                f"Tập train có {train_count:,} dòng nhưng Numba chưa cài. "
                "Hãy chạy `python -m pip install numba` để tránh vòng SGD Python quá chậm."
            )

        # Only learn factors for entities represented in training; test-only IDs
        # remain true cold-start cases and use baseline predictions.
        user_values, movie_values = source.distinct_ids(split_train)
        self.user_ids = self._to_id_array(user_values)
        self.movie_ids = self._to_id_array(movie_values)
        if self.user_ids.size == 0 or self.movie_ids.size == 0:
            raise ValueError("Không tìm thấy user/movie ID hợp lệ trong dữ liệu ratings.")

        self.global_mean = source.mean_rating(split_train)
        rng = np.random.default_rng(cfg.seed)
        self.user_factors = rng.normal(
            0.0, 0.05, (len(self.user_ids), cfg.factors)
        ).astype(np.float32)
        self.movie_factors = rng.normal(
            0.0, 0.05, (len(self.movie_ids), cfg.factors)
        ).astype(np.float32)
        self.user_bias = np.zeros(len(self.user_ids), dtype=np.float32)
        self.movie_bias = np.zeros(len(self.movie_ids), dtype=np.float32)

        epoch_log = []
        trainer = _sgd_update if NUMBA_AVAILABLE else _sgd_update_python
        for epoch in range(cfg.epochs):
            # A different deterministic hash order each epoch reduces bias from
            # the source file's user/time ordering without pandas materialization.
            seed_salt = cfg.seed + epoch * 104729
            query = f"""
                SELECT user_id, movie_id, rating, rating_timestamp
                FROM ({source.base_query}) AS ratings
                WHERE {split_train}
                ORDER BY hash(struct_pack(user_id := user_id, movie_id := movie_id, rating_timestamp := rating_timestamp, seed := {seed_salt}))
            """
            seen = 0
            squared_error = 0.0
            # Conservative learning-rate decay between full passes.
            lr = cfg.learning_rate / math.sqrt(1.0 + 0.15 * epoch)
            for rows in source.iter_batches(query, cfg.batch_size):
                user_indices, movie_indices, ratings, _ = self._encode_batch(rows)
                # Defensive ID check catches schema/key inconsistencies.
                if np.any(user_indices >= len(self.user_ids)) or np.any(movie_indices >= len(self.movie_ids)):
                    raise RuntimeError("ID ngoài mapping khi encode ratings.")
                # Sparse COO stores only this batch's observed user-item entries.
                # Do not convert to CSR/sum_duplicates: separate rating events
                # must remain separate observations for the SGD objective.
                sparse_batch = _as_sparse_interaction_batch(
                    user_indices,
                    movie_indices,
                    ratings,
                    len(self.user_ids),
                    len(self.movie_ids),
                )
                squared_error += trainer(
                    sparse_batch.row,
                    sparse_batch.col,
                    sparse_batch.data,
                    self.user_factors,
                    self.movie_factors,
                    self.user_bias,
                    self.movie_bias,
                    self.global_mean,
                    lr,
                    cfg.regularization,
                )
                seen += len(rows)
            if seen != train_count:
                raise RuntimeError(f"Epoch {epoch + 1}: đọc {seen:,} dòng, kỳ vọng {train_count:,}.")
            epoch_log.append({
                "epoch": epoch + 1,
                "learning_rate": round(lr, 8),
                "train_rmse_online": round(math.sqrt(squared_error / max(seen, 1)), 6),
                "rows": seen,
            })

        self.is_fitted = True
        self.training_summary = {
            "source": source.source_description,
            "split_strategy": cfg.split_strategy,
            "temporal_cutoff_timestamp": temporal_cutoff,
            "train_rows": train_count,
            "test_rows": test_count,
            "n_users": int(len(self.user_ids)),
            "n_movies": int(len(self.movie_ids)),
            "numba_used": bool(NUMBA_AVAILABLE),
            "sparse_backend": "scipy.sparse.coo_matrix (batch-wise)",
            "dense_user_item_matrix_materialized": False,
            "sparse_batch_size": int(cfg.batch_size),
            "epochs": epoch_log,
        }
        return self

    # Kiểm tra mô hình đã được huấn luyện hoặc nạp từ tệp trước khi cho phép dự đoán, gợi ý hay lưu trữ.
    def _require_fitted(self) -> None:
        if not self.is_fitted:
            raise RuntimeError("Mô hình chưa được fit hoặc load từ file đã huấn luyện.")

    # Dự đoán điểm đánh giá hàng loạt cho một user_id với danh sách movie_id, tự động dự phòng bias/mean cho trường hợp cold-start.
    def predict_many(self, user_id: int, movie_ids: Sequence[int], clip: bool = True) -> np.ndarray:
        """Predict ratings for one user and a list of canonical movie keys."""
        self._require_fitted()
        movie_ids_arr = np.asarray(movie_ids, dtype=np.int64)
        scores = np.full(movie_ids_arr.shape, self.global_mean, dtype=np.float32)

        user_pos = int(np.searchsorted(self.user_ids, int(user_id)))
        user_known = user_pos < len(self.user_ids) and self.user_ids[user_pos] == int(user_id)
        if user_known:
            scores += self.user_bias[user_pos]

        if movie_ids_arr.size:
            movie_pos = np.searchsorted(self.movie_ids, movie_ids_arr)
            movie_known = movie_pos < len(self.movie_ids)
            valid_indices = np.flatnonzero(movie_known)
            if valid_indices.size:
                valid_indices = valid_indices[
                    self.movie_ids[movie_pos[valid_indices]] == movie_ids_arr[valid_indices]
                ]
            if valid_indices.size:
                known_positions = movie_pos[valid_indices]
                scores[valid_indices] += self.movie_bias[known_positions]
                if user_known:
                    scores[valid_indices] += self.movie_factors[known_positions] @ self.user_factors[user_pos]

        if clip:
            np.clip(scores, 0.5, 5.0, out=scores)
        return scores

    # Dự đoán điểm đánh giá đơn lẻ cho một cặp (user_id, movie_id) thông qua predict_many.
    def predict(self, user_id: int, movie_id: int, clip: bool = True) -> float:
        return float(self.predict_many(user_id, [movie_id], clip=clip)[0])

    # Sinh danh sách gợi ý Top-K phim có điểm dự đoán cao nhất cho một người dùng, hỗ trợ lọc tập ứng viên và loại trừ phim đã xem.
    def recommend_for_user(
        self,
        user_id: int,
        candidate_movie_ids: Optional[Sequence[int]] = None,
        top_k: Optional[int] = None,
        exclude_movie_ids: Optional[Iterable[int]] = None,
    ) -> list[dict[str, float | int]]:
        """Return ranked ``movie_id``/``predicted_rating`` dicts for P09.

        Pass the candidate keys from P06 for hybrid ranking, or omit them to
        rank movies represented in the P07 ratings. ``exclude_movie_ids`` lets
        the caller remove movies the user has already rated; P07 intentionally
        does not persist 32M interaction pairs in Python objects.
        """
        self._require_fitted()
        k = int(top_k or self.config.top_k)
        if k < 1:
            raise ValueError("top_k must be >= 1")
        candidates = self.movie_ids if candidate_movie_ids is None else np.asarray(candidate_movie_ids, dtype=np.int64)
        if candidates.size == 0:
            return []
        # Preserve the candidate domain while removing duplicate IDs.
        candidates = np.unique(candidates)
        if exclude_movie_ids is not None:
            excluded = np.asarray(list(exclude_movie_ids), dtype=np.int64)
            if excluded.size:
                candidates = candidates[~np.isin(candidates, excluded)]
        if candidates.size == 0:
            return []
        scores = self.predict_many(int(user_id), candidates)
        take = min(k, len(candidates))
        selected = np.argpartition(scores, -take)[-take:]
        selected = selected[np.argsort(scores[selected])[::-1]]
        return [
            {"movie_id": int(candidates[index]), "predicted_rating": float(scores[index])}
            for index in selected
        ]

    # Lưu nguyên tử (atomic write) toàn bộ tham số số học và metadata của mô hình xuống tệp nén NPZ.
    def save(self, path: str | Path) -> Path:
        """Save numeric arrays atomically as a compact NPZ artifact."""
        self._require_fitted()
        destination = Path(path).expanduser().resolve()
        destination.parent.mkdir(parents=True, exist_ok=True)
        metadata = {
            "format_version": self.FORMAT_VERSION,
            "config": self.config.to_dict(),
            "global_mean": self.global_mean,
            "training_summary": self.training_summary,
        }
        fd, temporary_name = tempfile.mkstemp(prefix=destination.name + ".", suffix=".tmp", dir=destination.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                np.savez_compressed(
                    handle,
                    metadata=np.asarray(json.dumps(metadata, ensure_ascii=False)),
                    user_ids=self.user_ids,
                    movie_ids=self.movie_ids,
                    user_factors=self.user_factors,
                    movie_factors=self.movie_factors,
                    user_bias=self.user_bias,
                    movie_bias=self.movie_bias,
                )
            os.replace(temporary_name, destination)
        except Exception:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
            raise
        return destination

    # Tải mô hình SVDMovieRecommender từ tệp NPZ (không dùng pickle) và kiểm tra tính toàn vẹn của các mảng tham số.
    @classmethod
    def load(cls, path: str | Path) -> "SVDMovieRecommender":
        """Load an NPZ model saved by :meth:`save` (no pickle required)."""
        model_path = Path(path).expanduser().resolve()
        with np.load(model_path, allow_pickle=False) as payload:
            metadata = json.loads(str(payload["metadata"].item()))
            if metadata.get("format_version") != cls.FORMAT_VERSION:
                raise ValueError(f"Unsupported P07 model format: {metadata.get('format_version')}")
            model = cls(SVDConfig.from_dict(metadata["config"]))
            model.global_mean = float(metadata["global_mean"])
            model.training_summary = metadata.get("training_summary", {})
            model.user_ids = payload["user_ids"].copy()
            model.movie_ids = payload["movie_ids"].copy()
            model.user_factors = payload["user_factors"].copy()
            model.movie_factors = payload["movie_factors"].copy()
            model.user_bias = payload["user_bias"].copy()
            model.movie_bias = payload["movie_bias"].copy()
        model.is_fitted = True
        model._validate_loaded_state()
        return model

    # Xác thực kích thước ma trận nhân tố ẩn, vector bias và thứ tự tăng dần duy nhất của user_ids/movie_ids sau khi tải mô hình.
    def _validate_loaded_state(self) -> None:
        expected = self.config.factors
        if self.user_factors.shape != (len(self.user_ids), expected):
            raise ValueError("Model file lỗi: shape user_factors không khớp metadata.")
        if self.movie_factors.shape != (len(self.movie_ids), expected):
            raise ValueError("Model file lỗi: shape movie_factors không khớp metadata.")
        if self.user_bias.shape != (len(self.user_ids),) or self.movie_bias.shape != (len(self.movie_ids),):
            raise ValueError("Model file lỗi: shape bias không hợp lệ.")
        if np.any(self.user_ids[1:] <= self.user_ids[:-1]) or np.any(self.movie_ids[1:] <= self.movie_ids[:-1]):
            raise ValueError("Model file lỗi: các ID phải duy nhất và được sắp xếp tăng dần.")

    # Dự đoán vectorized điểm đánh giá cho các cặp song song (user_ids[i], movie_ids[i]) phục vụ đánh giá theo lô trên tập test.
    def predict_pairs(
        self,
        user_ids: Sequence[int],
        movie_ids: Sequence[int],
        clip: bool = True,
    ) -> np.ndarray:
        """Vectorized pairwise ratings prediction for evaluation batches."""
        self._require_fitted()
        users = np.asarray(user_ids, dtype=np.int64)
        movies = np.asarray(movie_ids, dtype=np.int64)
        if users.shape != movies.shape:
            raise ValueError("user_ids and movie_ids must have the same shape")
        scores = np.full(users.shape, self.global_mean, dtype=np.float32)
        if users.size == 0:
            return scores

        user_pos = np.searchsorted(self.user_ids, users)
        movie_pos = np.searchsorted(self.movie_ids, movies)
        user_known = user_pos < len(self.user_ids)
        movie_known = movie_pos < len(self.movie_ids)
        valid_users = np.flatnonzero(user_known)
        valid_movies = np.flatnonzero(movie_known)
        if valid_users.size:
            valid_users = valid_users[
                self.user_ids[user_pos[valid_users]] == users[valid_users]
            ]
            scores[valid_users] += self.user_bias[user_pos[valid_users]]
        if valid_movies.size:
            valid_movies = valid_movies[
                self.movie_ids[movie_pos[valid_movies]] == movies[valid_movies]
            ]
            scores[valid_movies] += self.movie_bias[movie_pos[valid_movies]]
        both = np.intersect1d(valid_users, valid_movies, assume_unique=True)
        if both.size:
            scores[both] += np.einsum(
                "ij,ij->i",
                self.user_factors[user_pos[both]],
                self.movie_factors[movie_pos[both]],
            )
        if clip:
            np.clip(scores, 0.5, 5.0, out=scores)
        return scores

    # Đánh giá toàn diện mô hình trên tập holdout gồm sai số điểm (RMSE, MAE) và chỉ số xếp hạng trên tập người dùng lấy mẫu.
    def evaluate(self, source: RatingSource) -> Dict[str, Any]:
        """Evaluate rating error and sampled-user ranking on held-out data.

        Ranking metrics compare held-out items a user rated (ratings >= threshold
        are relevant) rather than every unrated catalog item. The report records
        this limitation explicitly; it avoids millions of user×catalog scores.
        """
        self._require_fitted()
        cfg = self.config
        temporal_cutoff = self.training_summary.get("temporal_cutoff_timestamp")
        test_filter = source.test_filter(cfg.test_percent, cfg.split_strategy, temporal_cutoff)
        query = f"""
            SELECT user_id, movie_id, rating
            FROM ({source.base_query}) AS ratings
            WHERE {test_filter}
        """
        count = 0
        absolute_error = 0.0
        squared_error = 0.0
        for rows in source.iter_batches(query, cfg.batch_size):
            users = np.asarray([row[0] for row in rows], dtype=np.int64)
            movies = np.asarray([row[1] for row in rows], dtype=np.int64)
            actual = np.asarray([row[2] for row in rows], dtype=np.float32)
            predictions = self.predict_pairs(users, movies)
            error = predictions.astype(np.float64) - actual.astype(np.float64)
            absolute_error += float(np.abs(error).sum())
            squared_error += float(np.square(error).sum())
            count += len(rows)

        if count == 0:
            raise ValueError("Tập test rỗng; không thể đánh giá mô hình.")

        mod = cfg.rank_user_hash_mod
        ranking_metrics = self._evaluate_ranking(source, test_filter, mod)
        return {
            "rating_metrics": {
                "test_rows": count,
                "rmse": math.sqrt(squared_error / count),
                "mae": absolute_error / count,
            },
            "ranking_metrics": ranking_metrics,
            "evaluation_protocol": {
                "split": (
                    f"chronological rating_timestamp split at {temporal_cutoff} "
                    f"(approx. {100 - cfg.test_percent}% train / {cfg.test_percent}% test)"
                    if cfg.split_strategy == "temporal_timestamp"
                    else f"deterministic hash split: {cfg.test_percent}% test / {100 - cfg.test_percent}% train"
                ),
                "relevance_threshold": cfg.relevant_threshold,
                "top_k": cfg.top_k,
                "ranking_candidates": "only items observed in each sampled user's held-out ratings; not the full unrated catalog",
                "ranking_user_sample": f"hash(user_id) % {mod} = 0",
            },
        }

    # Tính các chỉ số xếp hạng Hit Rate@K, NDCG@K và Precision@K trên nhóm người dùng lấy mẫu theo hash(user_id) % mod = 0.
    def _evaluate_ranking(self, source: RatingSource, test_filter: str, mod: int) -> Dict[str, Any]:
        cfg = self.config
        query = f"""
            SELECT user_id, movie_id, rating
            FROM ({source.base_query}) AS ratings
            WHERE {test_filter} AND hash(user_id) % {mod} = 0
            ORDER BY user_id, rating_timestamp
        """
        evaluated_users = users_with_relevant = hits = 0
        ndcg_total = precision_total = 0.0
        current_user: Optional[int] = None
        movie_ids: list[int] = []
        ratings: list[float] = []

        # Tính Hit@K, NDCG@K và Precision@K trên danh sách phim holdout của một người dùng cụ thể.
        def score_user(user_id: int, movies: list[int], scores_actual: list[float]) -> tuple[bool, bool, float, float]:
            truth = np.asarray(scores_actual, dtype=np.float32)
            relevance = truth >= cfg.relevant_threshold
            n_relevant = int(relevance.sum())
            if not n_relevant:
                return True, False, 0.0, 0.0
            prediction = self.predict_many(user_id, movies)
            top_positions = np.argsort(prediction)[::-1][: cfg.top_k]
            top_relevance = relevance[top_positions].astype(np.float64)
            hit = bool(top_relevance.sum() > 0)
            discounts = 1.0 / np.log2(np.arange(2, len(top_relevance) + 2))
            dcg = float(np.sum(top_relevance * discounts))
            ideal_n = min(n_relevant, cfg.top_k)
            idcg = float(np.sum(1.0 / np.log2(np.arange(2, ideal_n + 2))))
            ndcg = dcg / idcg if idcg else 0.0
            precision = float(top_relevance.sum() / cfg.top_k)
            return True, hit, ndcg, precision

        for rows in source.iter_batches(query, cfg.batch_size):
            for user_id, movie_id, rating in rows:
                uid = int(user_id)
                if current_user is not None and uid != current_user:
                    seen, hit, ndcg, precision = score_user(current_user, movie_ids, ratings)
                    evaluated_users += int(seen)
                    if ndcg > 0.0 or hit or any(v >= cfg.relevant_threshold for v in ratings):
                        users_with_relevant += 1
                        hits += int(hit)
                        ndcg_total += ndcg
                        precision_total += precision
                    movie_ids, ratings = [], []
                current_user = uid
                movie_ids.append(int(movie_id))
                ratings.append(float(rating))
        if current_user is not None:
            seen, hit, ndcg, precision = score_user(current_user, movie_ids, ratings)
            evaluated_users += int(seen)
            if ndcg > 0.0 or hit or any(v >= cfg.relevant_threshold for v in ratings):
                users_with_relevant += 1
                hits += int(hit)
                ndcg_total += ndcg
                precision_total += precision

        denom = max(users_with_relevant, 1)
        return {
            "sampled_users_with_test_items": evaluated_users,
            "users_with_at_least_one_relevant_item": users_with_relevant,
            f"hit_rate@{cfg.top_k}": hits / denom if users_with_relevant else 0.0,
            f"ndcg@{cfg.top_k}": ndcg_total / denom if users_with_relevant else 0.0,
            f"precision@{cfg.top_k}": precision_total / denom if users_with_relevant else 0.0,
        }
