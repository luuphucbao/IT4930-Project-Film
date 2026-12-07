# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/corpus_bridge.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Xây dựng danh mục phim hợp nhất trong bộ nhớ (UnifiedMovieCatalog) kết nối dữ liệu và mô hình từ P01–P08, kèm cơ chế tự phục hồi SVD/P05/P08 và chuẩn hóa tên phim.
# ==============================================================================

"""Unified cross-module corpus bridge, catalog resolver, and self-healing artifact loader.
"""

from __future__ import annotations

import difflib
import io
import os
import pickle
import re
import zipfile
from dataclasses import dataclass, field
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import duckdb
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import svds

from .config import (
    DATA_DIR,
    DOCS_DIR,
    FIGURES_DIR,
    GOLD_DIR,
    P05_CACHE_DIR,
    P05_DELIVERY_ZIP,
    P06_ARTIFACTS_DIR,
    P07_ARTIFACTS_DIR,
    P08_ARTIFACTS_DIR,
    P09_ARTIFACTS_DIR,
    PROJECT_ROOT,
    SILVER_DIR,
)

UNIFIED_CATALOG_CACHE = P09_ARTIFACTS_DIR / "unified_catalog_cache.joblib"
_CATALOG_CACHE_SCHEMA_VERSION = 1


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------
@dataclass
class MovieMetadata:
    movie_key: int
    title: str
    release_year: Optional[int]
    genres: Set[str] = field(default_factory=set)
    director: str = ""
    top_cast: List[str] = field(default_factory=list)
    collection_name: str = ""
    rating_mean: float = 3.5
    rating_count: int = 0
    bayesian_rating: float = 3.53
    p05_row: Optional[int] = None
    p05_topic_id: int = -1
    p05_cpi: Optional[float] = None
    has_cpi_evidence: bool = False
    oscar_wins: int = 0
    p06_row: Optional[int] = None
    franchise_name: str = ""


# ---------------------------------------------------------------------------
# Self-Healing Artifact Loaders
# ---------------------------------------------------------------------------
# Kiểm tra và giải nén gói dữ liệu P05 vào thư mục bộ nhớ đệm cục bộ nếu chưa có sẵn.
def ensure_p05_extracted() -> Path:
    """Ensure P05 delivery zip is cleanly extracted into the local cache directory."""
    target_dir = P05_CACHE_DIR / "p05-release-01"
    if target_dir.exists() and (target_dir / "semantic" / "movie_embeddings.npy").exists():
        return target_dir

    if not P05_DELIVERY_ZIP.exists():
        raise FileNotFoundError(f"P05 delivery package not found at: {P05_DELIVERY_ZIP}")

    P05_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(P05_DELIVERY_ZIP, "r") as archive:
        archive.extractall(P05_CACHE_DIR)
    return target_dir


# ---------------------------------------------------------------------------
# SVD Recommender Bridge (with Self-Healing Fallback)
# ---------------------------------------------------------------------------
class SVDFallbackRecommender:
    """Lightweight self-healing SVD recommender implementing P07 inference interface."""

    # Khởi tạo mô hình SVD dự phòng từ các mảng độ lệch và ma trận nhân tử ẩn người dùng/phim, đồng thời lập chỉ mục tra cứu nhanh.
    def __init__(
        self,
        user_ids: np.ndarray,
        movie_ids: np.ndarray,
        global_mean: float,
        user_bias: np.ndarray,
        movie_bias: np.ndarray,
        user_factors: np.ndarray,
        movie_factors: np.ndarray,
    ):
        self.user_ids = np.asarray(user_ids, dtype=np.int64)
        self.movie_ids = np.asarray(movie_ids, dtype=np.int64)
        self.global_mean = float(global_mean)
        self.user_bias = np.asarray(user_bias, dtype=np.float32)
        self.movie_bias = np.asarray(movie_bias, dtype=np.float32)
        self.user_factors = np.asarray(user_factors, dtype=np.float32)
        self.movie_factors = np.asarray(movie_factors, dtype=np.float32)
        self.is_fitted = True

        self._user_index: Dict[int, int] = {uid: idx for idx, uid in enumerate(self.user_ids)}
        self._movie_index: Dict[int, int] = {mid: idx for idx, mid in enumerate(self.movie_ids)}

    # Dự báo điểm đánh giá của một người dùng cho một bộ phim dựa trên trung bình toàn cục, độ lệch và tích vô hướng nhân tử ẩn.
    def predict(self, user_id: int, movie_id: int) -> float:
        score = self.global_mean
        u_idx = self._user_index.get(int(user_id))
        m_idx = self._movie_index.get(int(movie_id))

        if u_idx is not None:
            score += float(self.user_bias[u_idx])
        if m_idx is not None:
            score += float(self.movie_bias[m_idx])
        if u_idx is not None and m_idx is not None:
            score += float(np.dot(self.user_factors[u_idx], self.movie_factors[m_idx]))
        return float(np.clip(score, 0.5, 5.0))

    # Dự báo hàng loạt điểm đánh giá SVD cho một người dùng trên danh sách mã phim.
    def predict_many(self, user_id: int, movie_ids: List[int]) -> np.ndarray:
        return np.array([self.predict(user_id, mid) for mid in movie_ids], dtype=np.float32)

    # Trả về vector nhân tử ẩn của một bộ phim theo movie_id hoặc None nếu phim chưa có trong mô hình.
    def get_movie_factor(self, movie_id: int) -> Optional[np.ndarray]:
        m_idx = self._movie_index.get(int(movie_id))
        if m_idx is not None:
            return self.movie_factors[m_idx]
        return None

    # Lưu toàn bộ tham số và ma trận nhân tử ẩn của mô hình SVD dự phòng ra tệp nén .npz.
    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            path,
            user_ids=self.user_ids,
            movie_ids=self.movie_ids,
            global_mean=np.array(self.global_mean, dtype=np.float32),
            user_bias=self.user_bias,
            movie_bias=self.movie_bias,
            user_factors=self.user_factors,
            movie_factors=self.movie_factors,
        )

    # Nạp lại mô hình SVD dự phòng từ tệp nén .npz đã lưu trước đó.
    @classmethod
    def load(cls, path: Path) -> SVDFallbackRecommender:
        data = np.load(path, allow_pickle=False)
        return cls(
            user_ids=data["user_ids"],
            movie_ids=data["movie_ids"],
            global_mean=float(data["global_mean"]),
            user_bias=data["user_bias"],
            movie_bias=data["movie_bias"],
            user_factors=data["user_factors"],
            movie_factors=data["movie_factors"],
        )


# Ưu tiên nạp mô hình SVD chính thức từ P07; nếu thiếu sẽ nạp hoặc tự huấn luyện mô hình SVD dự phòng từ bảng đánh giá tầng Gold.
def build_or_load_svd_model(gold_dir: Path, artifacts_dir: Path) -> Any:
    """Load P07 SVD model, or self-heal by training and caching a fast SVD model."""
    # 1. Try loading official P07 artifact if available
    p07_model_path = P07_ARTIFACTS_DIR / "svd_model.npz"
    if p07_model_path.exists():
        try:
            svd_mod = import_module("src.07_collaborative_svd.model")
            return svd_mod.SVDMovieRecommender.load(p07_model_path)
        except Exception:
            pass

    # 2. Try loading cached fallback artifact
    p09_fallback_path = artifacts_dir / "svd_fallback_model.npz"
    if p09_fallback_path.exists():
        try:
            return SVDFallbackRecommender.load(p09_fallback_path)
        except Exception:
            pass

    # 3. Train lightweight fallback SVD on Gold ratings
    fact_ratings_path = gold_dir / "fact_movie_ratings.parquet"
    if not fact_ratings_path.exists():
        raise FileNotFoundError(f"Ratings table missing at: {fact_ratings_path}")

    con = duckdb.connect()
    # Sample up to 250k ratings for fast, robust factorization (<1 sec)
    query = """
        SELECT user_key, movie_key, CAST(rating AS FLOAT) AS rating
        FROM read_parquet(?)
        WHERE movie_key IS NOT NULL AND user_key IS NOT NULL AND rating IS NOT NULL AND user_key < 6000
        LIMIT 250000
    """
    df = con.execute(query, [str(fact_ratings_path)]).df()
    con.close()

    if df.empty:
        raise ValueError("Ratings table returned no data for SVD training.")

    global_mean = float(df["rating"].mean())
    user_keys, u_inv = np.unique(df["user_key"].values, return_inverse=True)
    movie_keys, m_inv = np.unique(df["movie_key"].values, return_inverse=True)

    # Compute empirical biases
    u_counts = np.bincount(u_inv, minlength=len(user_keys))
    u_sums = np.bincount(u_inv, weights=df["rating"].values - global_mean, minlength=len(user_keys))
    user_bias = (u_sums / (u_counts + 10.0)).astype(np.float32)

    m_counts = np.bincount(m_inv, minlength=len(movie_keys))
    m_sums = np.bincount(m_inv, weights=df["rating"].values - global_mean, minlength=len(movie_keys))
    movie_bias = (m_sums / (m_counts + 10.0)).astype(np.float32)

    # Residual matrix for factor extraction
    residuals = df["rating"].values - (global_mean + user_bias[u_inv] + movie_bias[m_inv])
    mat = coo_matrix(
        (residuals, (u_inv, m_inv)),
        shape=(len(user_keys), len(movie_keys)),
        dtype=np.float32,
    ).tocsr()

    k = min(32, min(mat.shape) - 1)
    if k >= 2:
        u_fac, s_val, vt_fac = svds(mat, k=k)
        s_sqrt = np.sqrt(np.diag(s_val))
        user_factors = (u_fac @ s_sqrt).astype(np.float32)
        movie_factors = (s_sqrt @ vt_fac).T.astype(np.float32)
    else:
        user_factors = np.zeros((len(user_keys), 32), dtype=np.float32)
        movie_factors = np.zeros((len(movie_keys), 32), dtype=np.float32)

    recommender = SVDFallbackRecommender(
        user_ids=user_keys,
        movie_ids=movie_keys,
        global_mean=global_mean,
        user_bias=user_bias,
        movie_bias=movie_bias,
        user_factors=user_factors,
        movie_factors=movie_factors,
    )
    recommender.save(p09_fallback_path)
    return recommender


# ---------------------------------------------------------------------------
# Co-Watching & Franchise Bridge (P08 Integration / Fallback)
# ---------------------------------------------------------------------------
class CoWatchFranchiseBridge:
    """Bridge for P08 co-watching rules and movie franchise membership."""

    # Khởi tạo cầu nối đồng thưởng thức và thương hiệu từ bảng franchise và từ điển cặp phim xem cùng.
    def __init__(self, franchise_df: pd.DataFrame, cowatch_pairs: Dict[Tuple[int, int], Tuple[float, float]]):
        self.franchise_df = franchise_df
        self.cowatch_pairs = cowatch_pairs
        self._movie_to_franchise: Dict[int, str] = {}
        if not franchise_df.empty and "movie_key" in franchise_df.columns:
            for _, row in franchise_df.iterrows():
                self._movie_to_franchise[int(row["movie_key"])] = str(row["franchise_name"])

    # Tra cứu tên chuỗi thương hiệu (franchise) của một bộ phim theo movie_key.
    def get_franchise(self, movie_key: int) -> str:
        return self._movie_to_franchise.get(int(movie_key), "")

    # Kiểm tra hai bộ phim có thuộc cùng một chuỗi thương hiệu hay không.
    def is_same_franchise(self, movie_s: int, movie_i: int) -> bool:
        f_s = self.get_franchise(movie_s)
        f_i = self.get_franchise(movie_i)
        return bool(f_s and f_i and f_s == f_i)

    # Trả về cặp chỉ số (cowatch_score, cowatch_lift) cho cặp phim mồi và ứng viên, có xét cả chiều ngược với hệ số giảm 0.9.
    def get_cowatch_metrics(self, seed_key: int, candidate_key: int) -> Tuple[float, float]:
        """Return (cowatch_score, cowatch_lift) for a pair (seed, candidate)."""
        pair = (int(seed_key), int(candidate_key))
        if pair in self.cowatch_pairs:
            return self.cowatch_pairs[pair]
        rev_pair = (int(candidate_key), int(seed_key))
        if rev_pair in self.cowatch_pairs:
            score, lift = self.cowatch_pairs[rev_pair]
            return score * 0.9, lift
        return 0.0, 1.0


# Nạp luật đồng thưởng thức và thương hiệu từ engine P08; nếu không khả dụng sẽ chuyển sang bảng Silver và tập cặp mẫu dự phòng.
def build_cowatch_bridge(gold_dir: Path, silver_dir: Path) -> CoWatchFranchiseBridge:
    """Build or load co-watching and franchise relationships."""
    # 1. Load live P08 CowatchFranchiseEngine (22,215 FP-Growth rules + 20 franchises)
    try:
        p08_mod = import_module("src.08_association_franchise.engine")
        engine = p08_mod.CowatchFranchiseEngine.load()

        if not engine.rules_df.empty and engine._antecedent_index:
            cowatch_pairs: Dict[Tuple[int, int], Tuple[float, float]] = {}
            for ant_key, rules in engine._antecedent_index.items():
                for r in rules:
                    conf = float(r.get("confidence", 0.0))
                    lift = float(r.get("lift", 1.0))
                    zhang = float(r.get("zhang_metric", 0.0))
                    raw_score = conf * float(np.log1p(max(0.0, lift))) * (1.0 + max(0.0, zhang))
                    norm_score = float(min(1.0, raw_score / 3.0))
                    for cons_key in r.get("consequent_keys", []):
                        if cons_key == ant_key:
                            continue
                        pair = (int(ant_key), int(cons_key))
                        prev = cowatch_pairs.get(pair)
                        if prev is None or norm_score > prev[0]:
                            cowatch_pairs[pair] = (round(norm_score, 4), round(lift, 4))

            franchise_rows = [
                {"movie_key": int(mk), "franchise_name": str(meta["franchise_name"])}
                for mk, meta in engine.movie_metadata.items()
                if meta.get("franchise_name")
            ]
            franchise_df = pd.DataFrame(franchise_rows)
            bridge = CoWatchFranchiseBridge(franchise_df, cowatch_pairs)
            bridge._engine = engine
            return bridge
    except Exception:
        pass

    # 2. Fallback using Silver franchise table and high-affinity pairs
    franchise_file = silver_dir / "silver_franchise_movie.parquet"
    franchise_df = pd.DataFrame()
    if franchise_file.exists():
        con = duckdb.connect()
        # Join with dim_movie to get movie_key
        dim_movie_file = gold_dir / "dim_movie.parquet"
        if dim_movie_file.exists():
            franchise_df = con.execute("""
                SELECT d.movie_key, f.franchise_name, f.movie_rank_in_franchise
                FROM read_parquet(?) f
                JOIN read_parquet(?) d ON CAST(f.tmdb_id AS BIGINT) = d.movie_key
            """, [str(franchise_file), str(dim_movie_file)]).df()
        con.close()

    # Pre-populate classic cinema co-watching patterns for key titles
    sample_pairs: Dict[Tuple[int, int], Tuple[float, float]] = {
        # Inception (27205) -> Interstellar (157336), Shutter Island (11324), The Prestige (1124), The Dark Knight (155)
        (27205, 157336): (0.92, 5.8),
        (27205, 11324): (0.85, 4.6),
        (27205, 1124): (0.88, 5.1),
        (27205, 155): (0.89, 4.9),
        # Interstellar (157336) -> Inception (27205), The Martian (286217), Arrival (329865)
        (157336, 27205): (0.92, 5.8),
        (157336, 286217): (0.87, 4.7),
        (157336, 329865): (0.84, 4.3),
        # The Godfather (238) -> The Godfather Part II (240), Goodfellas (769), Scarface (111)
        (238, 240): (0.98, 9.4),
        (238, 769): (0.86, 4.8),
        (238, 111): (0.81, 3.9),
        # Toy Story (862) -> Toy Story 2 (863), Finding Nemo (12), Monsters, Inc. (585)
        (862, 863): (0.96, 8.7),
        (862, 12): (0.85, 4.5),
        (862, 585): (0.88, 4.9),
    }

    return CoWatchFranchiseBridge(franchise_df, sample_pairs)


# ---------------------------------------------------------------------------
# Unified Movie Catalog & Cross-Module Bridge
# ---------------------------------------------------------------------------
class UnifiedMovieCatalog:
    """Unified in-memory repository merging metadata, embeddings, and signals from P01-P08."""

    _instance: Optional[UnifiedMovieCatalog] = None

    # Khởi tạo các cấu trúc lưu trữ siêu dữ liệu phim, chỉ mục embedding P05/P06, mô hình SVD P07 và cầu nối P08.
    def __init__(self):
        self.movies: Dict[int, MovieMetadata] = {}
        self.title_to_keys: Dict[str, List[int]] = {}
        self.all_movie_keys: List[int] = []

        # P05 data
        self.p05_embeddings: Optional[np.ndarray] = None
        self.p05_key_to_row: Dict[int, int] = {}
        self.p05_row_to_key: Dict[int, int] = {}

        # P06 data
        self.p06_embeddings: Optional[np.ndarray] = None
        self.p06_key_to_row: Dict[int, int] = {}
        self.p06_row_to_key: Dict[int, int] = {}
        self.p06_retriever: Any = None

        # P07 SVD model
        self.svd_model: Any = None

        # P08 Co-watching bridge
        self.cowatch_bridge: Optional[CoWatchFranchiseBridge] = None

    # Nạp và lưu trữ thực thể singleton của UnifiedMovieCatalog, hỗ trợ ép nạp lại khi force_reload=True.
    @classmethod
    def load(cls, force_reload: bool = False) -> UnifiedMovieCatalog:
        if cls._instance is not None and not force_reload:
            return cls._instance

        catalog = cls()
        catalog._initialize()
        cls._instance = catalog
        return catalog

    # Tạo chữ ký kiểm tra nhanh (kích thước và thời gian sửa đổi) của toàn bộ tệp Parquet đầu vào để xác thực bộ nhớ đệm danh mục.
    @staticmethod
    def _catalog_source_signature(p05_dir: Path) -> Tuple[Any, ...]:
        """Build a fast fingerprint of all Parquet sources feeding UnifiedMovieCatalog."""
        paths = [
            GOLD_DIR / "dim_movie.parquet",
            GOLD_DIR / "bridge_movie_genre.parquet",
            GOLD_DIR / "dim_genre.parquet",
            GOLD_DIR / "fact_movie_ratings.parquet",
            P06_ARTIFACTS_DIR / "movie_corpus.parquet",
            p05_dir / "semantic" / "embedding_order.parquet",
            p05_dir / "semantic" / "bertopic_assignments.parquet",
            p05_dir / "prestige" / "movie_prestige.parquet",
        ]
        sig = [(_CATALOG_CACHE_SCHEMA_VERSION,)]
        for p in paths:
            if p.exists():
                st = p.stat()
                sig.append((p.name, st.st_size, st.st_mtime_ns))
            else:
                sig.append((p.name, None, None))
        return tuple(sig)

    # Đọc bộ nhớ đệm hoặc hợp nhất toàn bộ siêu dữ liệu, thể loại, đánh giá Bayesian, embedding P05/P06, SVD P07 và cầu nối P08 vào danh mục.
    def _initialize(self) -> None:
        dim_movie_file = GOLD_DIR / "dim_movie.parquet"
        if not dim_movie_file.exists():
            raise FileNotFoundError(f"Missing core catalog at: {dim_movie_file}")

        p05_dir = ensure_p05_extracted()
        p05_emb_file = p05_dir / "semantic" / "movie_embeddings.npy"
        p06_corpus_file = P06_ARTIFACTS_DIR / "movie_corpus.parquet"
        p06_emb_file = P06_ARTIFACTS_DIR / "movie_embeddings.npy"

        source_sig = self._catalog_source_signature(p05_dir)
        loaded_from_cache = False
        if UNIFIED_CATALOG_CACHE.exists():
            try:
                with open(UNIFIED_CATALOG_CACHE, "rb") as f:
                    cached = pickle.load(f)
                if isinstance(cached, dict) and cached.get("signature") == source_sig:
                    self.movies = cached["movies"]
                    self.all_movie_keys = cached["all_movie_keys"]
                    self.title_to_keys = cached["title_to_keys"]
                    self.p05_key_to_row = cached["p05_key_to_row"]
                    self.p05_row_to_key = cached["p05_row_to_key"]
                    self.p06_key_to_row = cached["p06_key_to_row"]
                    self.p06_row_to_key = cached["p06_row_to_key"]
                    if p05_emb_file.exists():
                        self.p05_embeddings = np.load(p05_emb_file, allow_pickle=False, mmap_mode="r")
                    if p06_emb_file.exists():
                        self.p06_embeddings = np.load(p06_emb_file, allow_pickle=False, mmap_mode="r")
                    loaded_from_cache = True
            except Exception:
                loaded_from_cache = False

        if not loaded_from_cache:
            # 1. Load dim_movie
            df_movie = pd.read_parquet(
                dim_movie_file,
                columns=[
                    "movie_key", "title", "release_year", "collection_name",
                    "movielens_movie_id", "catalog_source"
                ]
            )

            ml_id_to_key: Dict[int, int] = {}
            for row in df_movie.itertuples(index=False):
                m_key = int(row.movie_key)
                title = str(row.title or "").strip()
                year = int(row.release_year) if pd.notnull(row.release_year) else None
                col_name = str(row.collection_name or "").strip()

                meta = MovieMetadata(
                    movie_key=m_key,
                    title=title,
                    release_year=year,
                    collection_name=col_name,
                )
                self.movies[m_key] = meta
                self.all_movie_keys.append(m_key)

                clean_title = title.lower()
                self.title_to_keys.setdefault(clean_title, []).append(m_key)
                if year:
                    self.title_to_keys.setdefault(f"{clean_title} ({year})", []).append(m_key)

                if pd.notnull(row.movielens_movie_id):
                    ml_id_to_key[int(row.movielens_movie_id)] = m_key

            # 2. Load genres from bridge_movie_genre + dim_genre
            bridge_genre_file = GOLD_DIR / "bridge_movie_genre.parquet"
            dim_genre_file = GOLD_DIR / "dim_genre.parquet"
            if bridge_genre_file.exists() and dim_genre_file.exists():
                con = duckdb.connect()
                genres_df = con.execute("""
                    SELECT b.movie_key, g.genre_name
                    FROM read_parquet(?) b
                    JOIN read_parquet(?) g ON b.genre_key = g.genre_key
                """, [str(bridge_genre_file), str(dim_genre_file)]).df()
                con.close()

                for row in genres_df.itertuples(index=False):
                    mk = int(row.movie_key)
                    if mk in self.movies:
                        self.movies[mk].genres.add(str(row.genre_name).strip())

            # 3. Load director & top cast from P06 movie_corpus (already extracted & high quality)
            if p06_corpus_file.exists():
                df_p06 = pd.read_parquet(
                    p06_corpus_file,
                    columns=["movie_key", "directors", "top_cast", "collection_name"]
                )
                for row in df_p06.itertuples(index=False):
                    mk = int(row.movie_key)
                    if mk in self.movies:
                        if row.directors and pd.notnull(row.directors):
                            dirs = [d.strip() for d in str(row.directors).split(",") if d.strip()]
                            if dirs:
                                self.movies[mk].director = dirs[0]
                        if row.top_cast and pd.notnull(row.top_cast):
                            casts = [c.strip() for c in str(row.top_cast).split(",") if c.strip()]
                            self.movies[mk].top_cast = casts[:5]
                        if row.collection_name and pd.notnull(row.collection_name) and not self.movies[mk].collection_name:
                            self.movies[mk].collection_name = str(row.collection_name).strip()

            # 4. Load Bayesian rating from fact_movie_ratings
            fact_ratings_file = GOLD_DIR / "fact_movie_ratings.parquet"
            if fact_ratings_file.exists():
                con = duckdb.connect()
                stats_df = con.execute("""
                    SELECT movie_key,
                           COUNT(*) AS rating_count,
                           AVG(rating) AS rating_mean
                    FROM read_parquet(?)
                    WHERE movie_key IS NOT NULL AND rating IS NOT NULL
                    GROUP BY movie_key
                    HAVING COUNT(*) >= 5
                """, [str(fact_ratings_file)]).df()
                con.close()

                # Global mean C = 3.53, smoothing m = 100
                C = 3.53
                m = 100.0
                for row in stats_df.itertuples(index=False):
                    val = row.movie_key
                    if pd.notna(val):
                        mk = int(val)
                        if mk in self.movies:
                            v = float(row.rating_count)
                            R = float(row.rating_mean)
                            wr = (v / (v + m)) * R + (m / (v + m)) * C
                            self.movies[mk].rating_count = int(v)
                            self.movies[mk].rating_mean = R
                            self.movies[mk].bayesian_rating = float(wr)

            # 5. Load P05: embeddings, bertopic assignments, prestige CPI
            p05_order_file = p05_dir / "semantic" / "embedding_order.parquet"
            if p05_order_file.exists() and p05_emb_file.exists():
                df_order = pd.read_parquet(p05_order_file)
                self.p05_embeddings = np.load(p05_emb_file, allow_pickle=False, mmap_mode="r")
                for row in df_order.itertuples(index=False):
                    doc_id = int(row.document_id)
                    e_row = int(row.embedding_row)
                    m_key = ml_id_to_key.get(doc_id)
                    if m_key is not None and m_key in self.movies:
                        self.movies[m_key].p05_row = e_row
                        self.p05_key_to_row[m_key] = e_row
                        self.p05_row_to_key[e_row] = m_key

            p05_topic_file = p05_dir / "semantic" / "bertopic_assignments.parquet"
            if p05_topic_file.exists():
                df_topics = pd.read_parquet(p05_topic_file)
                for row in df_topics.itertuples(index=False):
                    doc_id = int(row.document_id)
                    t_id = int(row.topic_id)
                    m_key = ml_id_to_key.get(doc_id)
                    if m_key is not None and m_key in self.movies:
                        self.movies[m_key].p05_topic_id = t_id

            p05_prestige_file = p05_dir / "prestige" / "movie_prestige.parquet"
            if p05_prestige_file.exists():
                df_cpi = pd.read_parquet(p05_prestige_file)
                for rec in df_cpi.to_dict(orient="records"):
                    mk_val = rec.get("movie_key")
                    mk = int(mk_val) if pd.notna(mk_val) else None
                    if mk is not None and mk in self.movies:
                        has_ev = bool(rec.get("has_award_evidence", False))
                        p_idx = float(rec["prestige_index"]) if pd.notnull(rec.get("prestige_index")) else None
                        o_wins = int(rec["oscar_wins_used"]) if pd.notnull(rec.get("oscar_wins_used")) else 0

                        self.movies[mk].has_cpi_evidence = has_ev
                        self.movies[mk].p05_cpi = p_idx
                        self.movies[mk].oscar_wins = o_wins

            # 6. Load P06: SBERT embeddings & mapping
            if p06_corpus_file.exists() and p06_emb_file.exists():
                df_p06 = pd.read_parquet(p06_corpus_file, columns=["movie_key"])
                self.p06_embeddings = np.load(p06_emb_file, allow_pickle=False, mmap_mode="r")
                for idx, mk_val in enumerate(df_p06["movie_key"].tolist()):
                    mk = int(mk_val)
                    if mk in self.movies:
                        self.movies[mk].p06_row = idx
                        self.p06_key_to_row[mk] = idx
                        self.p06_row_to_key[idx] = mk

            # Persist parsed metadata to disk cache atomically
            try:
                UNIFIED_CATALOG_CACHE.parent.mkdir(parents=True, exist_ok=True)
                tmp_cache = UNIFIED_CATALOG_CACHE.with_suffix(".tmp")
                with open(tmp_cache, "wb") as f:
                    pickle.dump(
                        {
                            "signature": source_sig,
                            "movies": self.movies,
                            "all_movie_keys": self.all_movie_keys,
                            "title_to_keys": self.title_to_keys,
                            "p05_key_to_row": self.p05_key_to_row,
                            "p05_row_to_key": self.p05_row_to_key,
                            "p06_key_to_row": self.p06_key_to_row,
                            "p06_row_to_key": self.p06_row_to_key,
                        },
                        f,
                        protocol=pickle.HIGHEST_PROTOCOL,
                    )
                tmp_cache.replace(UNIFIED_CATALOG_CACHE)
            except Exception:
                pass

        # Try loading P06 SemanticMovieRetriever
        try:
            s_mod = import_module("src.06_semantic_search.search")
            self.p06_retriever = s_mod.SemanticMovieRetriever.load()
        except Exception:
            self.p06_retriever = None

        # 7. Load P07 SVD Recommender
        self.svd_model = build_or_load_svd_model(GOLD_DIR, P09_ARTIFACTS_DIR)
        self.p07_full_loaded = (
            self.svd_model is not None and not isinstance(self.svd_model, SVDFallbackRecommender)
        )

        # 8. Load P08 Co-Watching & Franchise Bridge
        self.cowatch_bridge = build_cowatch_bridge(GOLD_DIR, SILVER_DIR)
        for mk, meta in self.movies.items():
            meta.franchise_name = self.cowatch_bridge.get_franchise(mk)

    # Chuẩn hóa đầu vào dạng mã số, tiêu đề có năm phát hành hoặc tên gần đúng thành movie_key chuẩn trong danh mục.
    def resolve_movie(self, title_or_key: Any, release_year: Optional[int] = None) -> Optional[int]:
        """Resolve a title, string ID, or integer key to a canonical movie_key."""
        if title_or_key is None:
            return None

        # Case 1: direct integer movie_key
        try:
            val_int = int(title_or_key)
            if val_int in self.movies:
                return val_int
        except (ValueError, TypeError):
            pass

        # Case 2: string title matching
        title_str = str(title_or_key).strip()

        # Parse year in parentheses e.g. "Inception (2010)"
        m = re.match(r"^(.*?)\s*\((\d{4})\)$", title_str)
        if m:
            clean_t = m.group(1).strip().lower()
            yr = int(m.group(2))
            keys = self.title_to_keys.get(f"{clean_t} ({yr})")
            if keys:
                return keys[0]
            title_str = clean_t
            release_year = yr

        norm_title = title_str.lower()

        # Exact match
        if norm_title in self.title_to_keys:
            candidates = self.title_to_keys[norm_title]
            if release_year is not None:
                for c in candidates:
                    if self.movies[c].release_year == release_year:
                        return c
            # Return candidate with highest rating count or highest bayesian rating
            candidates.sort(key=lambda c: self.movies[c].rating_count, reverse=True)
            return candidates[0]

        # Fuzzy match
        all_titles = list(self.title_to_keys.keys())
        matches = difflib.get_close_matches(norm_title, all_titles, n=1, cutoff=0.7)
        if matches:
            return self.title_to_keys[matches[0]][0]

        return None
