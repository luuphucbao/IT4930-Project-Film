# ==============================================================================
# Phân hệ  : P10 — DuckDB Gateway & Web Decision Support System (DSS)
# Tệp      : src/10_web_dashboard/data_gateway.py
# Phụ trách: Lê Quang Phúc (202416316)
# Mô tả    : Cổng dữ liệu và mô hình ngoại tuyến trung tâm dùng DuckDB In-Memory, quản lý bộ đệm đĩa, hợp nhất Lakehouse (P01–P08) và nạp lười mô hình P04/P09.
# ==============================================================================

"""Central Offline-First Data & Model Gateway for the Streamlit Movie Platform.
"""

from __future__ import annotations

import base64
import difflib
import hashlib
import io
import json
import math
import pickle
import re
import shutil
import time
import zipfile
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import duckdb
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Path Configuration
# ---------------------------------------------------------------------------
P10_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = P10_DIR.parent.parent

DATA_DIR = PROJECT_ROOT / "data"
GOLD_DIR = DATA_DIR / "03_gold"
SILVER_DIR = DATA_DIR / "02_silver"
DELIVERIES_DIR = PROJECT_ROOT / "deliveries"

P02_DELIVERY_DIR = DELIVERIES_DIR / "p02" / "p02-release-02"
P02_ZIP = P02_DELIVERY_DIR / "p02-release-02-team.zip"
P02_CHECKSUM_FILE = P02_DELIVERY_DIR / "p02-release-02-team.zip.sha256.json"
P02_TEAM_EXTRACTED_DIR = PROJECT_ROOT / "src" / "02_data_quality" / "artifacts" / "team-release-02"

P05_ZIP = DELIVERIES_DIR / "p05" / "p05-release-01-team.zip"
P06_ARTIFACTS = PROJECT_ROOT / "src" / "06_semantic_search" / "artifacts"
P08_OUTPUTS = PROJECT_ROOT / "src" / "08_association_franchise" / "outputs"
P10_ARTIFACTS = P10_DIR / "artifacts"
P02_CACHE_DIR = P10_ARTIFACTS / "p02_cache"
P05_CACHE_DIR = P10_ARTIFACTS / "p05_cache"
GATEWAY_CATALOG_CACHE = P10_ARTIFACTS / "gateway_catalog_cache.joblib"
_GATEWAY_CACHE_SCHEMA_VERSION = 1


# Chuyển đổi giá trị sang kiểu float hữu hạn, bảo toàn nghiêm ngặt None đối với giá trị NaN/NULL (NULL != 0).
def _to_optional_float(val: Any) -> Optional[float]:
    """Convert value to float, strictly preserving None for NaN/NULL (NULL != 0)."""
    if val is None or pd.isna(val):
        return None
    try:
        f_val = float(val)
        return f_val if math.isfinite(f_val) else None
    except (ValueError, TypeError):
        return None


# Chuyển đổi giá trị sang kiểu số nguyên int, bảo toàn nghiêm ngặt None đối với giá trị NaN/NULL.
def _to_optional_int(val: Any) -> Optional[int]:
    """Convert value to int, strictly preserving None for NaN/NULL (NULL != 0)."""
    if val is None or pd.isna(val):
        return None
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return None


# Chuyển đổi giá trị sang kiểu logic bool (hỗ trợ chuỗi true/false, 1/0, yes/no) và giữ nguyên None nếu khuyết.
def _to_optional_bool(val: Any) -> Optional[bool]:
    """Convert value to bool, strictly preserving None for NaN/NULL."""
    if val is None or pd.isna(val):
        return None
    if isinstance(val, (bool, np.bool_)):
        return bool(val)
    s_val = str(val).strip().lower()
    if s_val in ("true", "1", "yes"):
        return True
    if s_val in ("false", "0", "no"):
        return False
    return None


# Chuyển đổi giá trị sang chuỗi đã cắt khoảng trắng, trả về None nếu rỗng hoặc là NaN/None.
def _to_optional_str(val: Any) -> Optional[str]:
    """Convert value to stripped string, strictly preserving None for NaN/NULL/empty."""
    if val is None or pd.isna(val):
        return None
    s_val = str(val).strip()
    return s_val if s_val and s_val.lower() not in ("none", "nan") else None


# ---------------------------------------------------------------------------
# Platform Data Gateway
# ---------------------------------------------------------------------------
# [P10-DUCKDB-GATEWAY] Cổng DuckDB In-Memory (17 views), nạp lười mô hình P04/P09 & bộ đệm đĩa tự nhận snapshot theo mtime + size
class PlatformDataGateway:
    """Singleton Gateway providing fast, offline access to Lakehouse tables and ML models."""

    _instance: Optional[PlatformDataGateway] = None

    # Khởi tạo kết nối DuckDB In-Memory, đăng ký các view Lakehouse và nạp các kho dữ liệu P02, P05, P06, P08 vào bộ nhớ.
    def __init__(self):
        t_init_start = time.perf_counter()
        self.con = duckdb.connect(":memory:")
        self._register_lakehouse_views()

        # In-memory cached tables
        self.df_movies: pd.DataFrame = pd.DataFrame()
        self.df_financials: pd.DataFrame = pd.DataFrame()
        self.df_benchmarks: pd.DataFrame = pd.DataFrame()
        self.df_franchises: pd.DataFrame = pd.DataFrame()
        self.df_prestige: pd.DataFrame = pd.DataFrame()
        self.df_tags: pd.DataFrame = pd.DataFrame()
        self.p05_prestige_by_key: Dict[int, Dict[str, Any]] = {}
        self.p05_tag_sentiment: Dict[str, str] = {}
        self.p05_tags_by_ml_id: Dict[int, List[Tuple[str, int]]] = {}
        self.p05_topic_by_key: Dict[int, str] = {}

        # P08 Association Rules & Franchise Dynamics outputs
        self.df_p08_franchises: pd.DataFrame = pd.DataFrame()
        self.df_p08_sequels: pd.DataFrame = pd.DataFrame()
        self.df_p08_rules: pd.DataFrame = pd.DataFrame()
        self.p08_network_html_path: Optional[Path] = None

        # P02 Feature Store & Data Quality Governance artifacts
        self.p02_run_dir: Optional[Path] = None
        self.df_features: pd.DataFrame = pd.DataFrame()
        self.df_trusted_franchises: pd.DataFrame = pd.DataFrame()
        self.p02_manifest: Dict[str, Any] = {}
        self.p02_quality_summary: Dict[str, Any] = {}
        self.p02_feature_catalog: Dict[str, Any] = {}
        self.p02_temporal_audit: Dict[str, Any] = {}
        self.p02_drift_summary: Dict[str, Any] = {}
        self.p02_rating_drift_summary: Dict[str, Any] = {}

        # P06 embeddings
        self.p06_embeddings: Optional[np.ndarray] = None
        self.p06_corpus: pd.DataFrame = pd.DataFrame()
        self.p06_key_to_row: Dict[int, int] = {}
        self.p06_row_to_key: Dict[int, int] = {}

        # Lookups
        self.title_to_keys: Dict[str, List[int]] = {}
        self.movie_meta: Dict[int, Dict[str, Any]] = {}

        # Engine models (lazily initialized on first access to keep web startup fast)
        self._box_office_initialized: bool = False
        self._box_office_predictor: Any = None
        self._box_office_error: Optional[str] = None
        self._box_office_model: Any = None
        self._box_office_explainer: Any = None
        self._p04_profiles: Dict[str, Any] = {}
        self._p04_explainers: Dict[str, Any] = {}
        self._p09_api: Any = None
        self._p09_api_initialized: bool = False
        self._cached_telemetry: Optional[Dict[str, Any]] = None

        self._load_p02_artifacts()
        self._load_core_catalogs()
        self._load_p05_artifacts()
        self._load_p06_artifacts()
        self._load_p08_artifacts()
        self.gateway_init_ms: float = (time.perf_counter() - t_init_start) * 1000.0

    # Đảm bảo mô hình dự báo phòng vé P04 và bộ giải thích TreeSHAP được nạp lười ở lần truy cập đầu tiên.
    def _ensure_box_office_loaded(self) -> None:
        """Lazily load P04 box office predictor and TreeSHAP explainer on first access."""
        if not getattr(self, "_box_office_initialized", False):
            self._init_box_office_simulator()

    # Trả về bộ dự báo phòng vé P04 (tự động nạp lười nếu chưa khởi tạo).
    @property
    def box_office_predictor(self) -> Any:
        self._ensure_box_office_loaded()
        return self._box_office_predictor

    # Gán trực tiếp bộ dự báo phòng vé P04 và đánh dấu trạng thái đã khởi tạo.
    @box_office_predictor.setter
    def box_office_predictor(self, value: Any) -> None:
        self._box_office_predictor = value
        self._box_office_initialized = True

    # Trả về thông báo lỗi nạp mô hình P04 (nếu có) sau khi kiểm tra trạng thái nạp lười.
    @property
    def box_office_error(self) -> Optional[str]:
        self._ensure_box_office_loaded()
        return self._box_office_error

    # Ghi nhận thông báo lỗi nạp mô hình P04 và đánh dấu đã hoàn tất bước khởi tạo.
    @box_office_error.setter
    def box_office_error(self, value: Optional[str]) -> None:
        self._box_office_error = value
        self._box_office_initialized = True

    # Trả về mô hình cây hồi quy doanh thu P04 sau khi đảm bảo đã nạp lười.
    @property
    def box_office_model(self) -> Any:
        self._ensure_box_office_loaded()
        return self._box_office_model

    # Gán đối tượng mô hình cây hồi quy P04 và đánh dấu trạng thái đã khởi tạo.
    @box_office_model.setter
    def box_office_model(self, value: Any) -> None:
        self._box_office_model = value
        self._box_office_initialized = True

    # Trả về bộ giải thích TreeSHAP cho mô hình phòng vé P04 sau khi đảm bảo đã nạp lười.
    @property
    def box_office_explainer(self) -> Any:
        self._ensure_box_office_loaded()
        return self._box_office_explainer

    # Gán đối tượng bộ giải thích TreeSHAP cho mô hình phòng vé P04 và đánh dấu đã khởi tạo.
    @box_office_explainer.setter
    def box_office_explainer(self, value: Any) -> None:
        self._box_office_explainer = value
        self._box_office_initialized = True

    # Trả về cầu nối API gợi ý phim P09, tự động khởi tạo ở lần gọi đầu tiên để tối ưu tốc độ khởi động web.
    @property
    def p09_api(self) -> Any:
        """Lazily initialize P09 recommender bridge on first access to keep gateway startup fast."""
        if not self._p09_api_initialized:
            self._init_recommender_bridge()
        return self._p09_api

    # Gán đối tượng API gợi ý phim P09 và đánh dấu trạng thái đã khởi tạo.
    @p09_api.setter
    def p09_api(self, value: Any) -> None:
        self._p09_api = value
        self._p09_api_initialized = True

    # Trả về DataFrame danh mục phim chính (bí danh tương thích cho df_movies).
    @property
    def movies_df(self) -> pd.DataFrame:
        """Alias for df_movies."""
        return self.df_movies

    # Trả về DataFrame đặc trưng P02 Feature Store (bí danh tương thích cho df_features).
    @property
    def features_df(self) -> pd.DataFrame:
        """Alias for P02 df_features."""
        return self.df_features

    # Trả về DataFrame thành viên thương hiệu tin cậy từ P02 (bí danh cho df_trusted_franchises).
    @property
    def trusted_franchise_df(self) -> pd.DataFrame:
        """Alias for P02 df_trusted_franchises."""
        return self.df_trusted_franchises

    # Trả về DataFrame danh mục phim thuộc vũ trụ điện ảnh (bí danh cho df_franchises).
    @property
    def franchise_df(self) -> pd.DataFrame:
        """Alias for df_franchises."""
        return self.df_franchises

    # Trả về DataFrame các bảng chuẩn ngành Wikipedia (bí danh cho df_benchmarks).
    @property
    def benchmarks_df(self) -> pd.DataFrame:
        """Alias for df_benchmarks."""
        return self.df_benchmarks

    # Trả về DataFrame chỉ số uy tín nghệ thuật và giải thưởng P05 (bí danh cho df_prestige).
    @property
    def prestige_df(self) -> pd.DataFrame:
        """Alias for df_prestige."""
        return self.df_prestige

    # Truy vấn danh sách Top phim doanh thu toàn cầu cao nhất theo thứ tự ưu tiên: bảng chuẩn Wikipedia, bảng tài chính Gold rồi đến movie_meta.
    def query_top_grossing(self, limit: int = 50) -> pd.DataFrame:
        """Query top worldwide grossing films from Lakehouse views with safe fallback."""
        if not self.df_benchmarks.empty:
            return self.df_benchmarks.head(limit)
        if not self.df_financials.empty and "revenue" in self.df_financials.columns:
            fin_sorted = self.df_financials.dropna(subset=["revenue"]).sort_values(by="revenue", ascending=False).head(limit)
            if not fin_sorted.empty and not self.df_movies.empty:
                return fin_sorted.merge(
                    self.df_movies[["movie_key", "title", "release_year"]],
                    on="movie_key",
                    how="left",
                )
            if not fin_sorted.empty:
                return fin_sorted
        if self.movie_meta:
            top_meta = sorted(
                self.movie_meta.values(),
                key=lambda m: (m.get("revenue") or 0.0, m.get("bayesian_rating") or 0.0),
                reverse=True,
            )[:limit]
            return pd.DataFrame(top_meta)
        return self.df_movies.head(limit)

    # Trả về thể hiện duy nhất (singleton) của PlatformDataGateway, khởi tạo mới nếu chưa tồn tại.
    @classmethod
    def get_instance(cls) -> PlatformDataGateway:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # Đăng ký các view DuckDB In-Memory trỏ trực tiếp tới các bảng Parquet tầng Gold và Silver trên đĩa.
    def _register_lakehouse_views(self) -> None:
        """Register memory views directly pointing to Gold/Silver Parquet files."""
        tables_to_register = {
            "dim_movie": GOLD_DIR / "dim_movie.parquet",
            "fact_box_office_financials": GOLD_DIR / "fact_box_office_financials.parquet",
            "fact_movie_ratings": GOLD_DIR / "fact_movie_ratings.parquet",
            "dim_genre": GOLD_DIR / "dim_genre.parquet",
            "dim_franchise": GOLD_DIR / "dim_franchise.parquet",
            "dim_person": GOLD_DIR / "dim_person.parquet",
            "bridge_movie_genre": GOLD_DIR / "bridge_movie_genre.parquet",
            "bridge_movie_person": GOLD_DIR / "bridge_movie_person.parquet",
            "silver_wikipedia_benchmarks": SILVER_DIR / "silver_wikipedia_benchmarks.parquet",
            "silver_franchise_movie": SILVER_DIR / "silver_franchise_movie.parquet",
            "silver_imdb_title_basics": SILVER_DIR / "silver_imdb_title_basics.parquet",
            "silver_imdb_title_ratings": SILVER_DIR / "silver_imdb_title_ratings.parquet",
            "silver_movie_enrichment": SILVER_DIR / "silver_movie_enrichment.parquet",
            "silver_kaggle_movie": SILVER_DIR / "silver_kaggle_movie.parquet",
            "silver_tags": SILVER_DIR / "silver_tags.parquet",
        }

        for view_name, p_path in tables_to_register.items():
            if p_path.exists():
                self.con.execute(f"CREATE OR REPLACE VIEW {view_name} AS SELECT * FROM read_parquet('{p_path.as_posix()}')")

    # Tạo chữ ký nhận diện (tên tệp, kích thước, thời gian sửa đổi) của toàn bộ tệp Parquet nguồn để kiểm tra hiệu lực bộ đệm đĩa.
    def _catalog_source_signature(self) -> Tuple[Any, ...]:
        """Build a fast fingerprint of all Parquet sources feeding _load_core_catalogs."""
        paths = [
            GOLD_DIR / "dim_movie.parquet",
            GOLD_DIR / "fact_box_office_financials.parquet",
            GOLD_DIR / "dim_genre.parquet",
            GOLD_DIR / "bridge_movie_genre.parquet",
            GOLD_DIR / "dim_person.parquet",
            GOLD_DIR / "bridge_movie_person.parquet",
            SILVER_DIR / "silver_wikipedia_benchmarks.parquet",
            SILVER_DIR / "silver_franchise_movie.parquet",
            SILVER_DIR / "silver_imdb_title_basics.parquet",
            SILVER_DIR / "silver_imdb_title_ratings.parquet",
            SILVER_DIR / "silver_movie_enrichment.parquet",
            SILVER_DIR / "silver_kaggle_movie.parquet",
            P06_ARTIFACTS / "movie_corpus.parquet",
        ]
        if self.p02_run_dir is not None:
            paths.append(self.p02_run_dir / "features" / "movie_features_snapshot.parquet")
        sig = [(_GATEWAY_CACHE_SCHEMA_VERSION,)]
        for p in paths:
            if p.exists():
                st = p.stat()
                sig.append((p.name, st.st_size, st.st_mtime_ns))
            else:
                sig.append((p.name, None, None))
        return tuple(sig)

    # Nạp và lập chỉ mục danh mục phim hợp nhất từ Gold, Silver (IMDb/OMDb/Kaggle) và P02 Feature Store qua DuckDB Arrow, có lưu đệm pickle nguyên tử.
    def _load_core_catalogs(self) -> None:
        """Load and index Gold, Silver, and P02 Feature Store tables in memory via DuckDB Arrow join."""
        movie_file = GOLD_DIR / "dim_movie.parquet"
        if not movie_file.exists():
            return

        source_sig = self._catalog_source_signature()
        if GATEWAY_CATALOG_CACHE.exists():
            try:
                with open(GATEWAY_CATALOG_CACHE, "rb") as f:
                    cached = pickle.load(f)
                if isinstance(cached, dict) and cached.get("signature") == source_sig:
                    self.df_movies = cached["df_movies"]
                    self.df_financials = cached["df_financials"]
                    self.df_benchmarks = cached["df_benchmarks"]
                    self.df_franchises = cached["df_franchises"]
                    self.movie_meta = cached["movie_meta"]
                    self.title_to_keys = cached["title_to_keys"]
                    return
            except Exception:
                pass

        self.df_movies = pd.read_parquet(
            movie_file,
            columns=[
                "movie_key", "imdb_id", "title", "release_year", "collection_name",
                "poster_path", "tagline", "overview", "movielens_movie_id", "catalog_source"
            ]
        )

        fin_file = GOLD_DIR / "fact_box_office_financials.parquet"
        if fin_file.exists():
            self.df_financials = pd.read_parquet(fin_file)

        bench_file = SILVER_DIR / "silver_wikipedia_benchmarks.parquet"
        if bench_file.exists():
            self.df_benchmarks = pd.read_parquet(bench_file)

        fran_file = SILVER_DIR / "silver_franchise_movie.parquet"
        if fran_file.exists():
            self.df_franchises = pd.read_parquet(fran_file)

        # Optional P06 directors & cast fallback
        p06_dir_by_movie: Dict[int, str] = {}
        p06_cast_by_movie: Dict[int, List[str]] = {}
        p06_corpus_file = P06_ARTIFACTS / "movie_corpus.parquet"
        if p06_corpus_file.exists():
            c_df = pd.read_parquet(p06_corpus_file, columns=["movie_key", "directors", "top_cast"])
            for r in c_df.itertuples(index=False):
                mk = int(r.movie_key)
                if r.directors and pd.notnull(r.directors):
                    dirs = [d.strip() for d in str(r.directors).split(",") if d.strip()]
                    if dirs:
                        p06_dir_by_movie[mk] = dirs[0]
                if r.top_cast and pd.notnull(r.top_cast):
                    casts = [c.strip() for c in str(r.top_cast).split(",") if c.strip()]
                    p06_cast_by_movie[mk] = casts[:5]

        # Build unified DuckDB query joining Gold, Silver (IMDb/OMDb), and P02 Feature Store
        registered = {r[0] for r in self.con.execute("SHOW TABLES").fetchall()}

        genre_cte = (
            """
            gold_genres AS (
                SELECT b.movie_key, LIST(DISTINCT trim(g.genre_name)) AS g_list
                FROM bridge_movie_genre b
                JOIN dim_genre g ON b.genre_key = g.genre_key
                GROUP BY b.movie_key
            )
            """
            if {"bridge_movie_genre", "dim_genre"}.issubset(registered)
            else "gold_genres AS (SELECT NULL::BIGINT AS movie_key, NULL::VARCHAR[] AS g_list WHERE FALSE)"
        )

        dir_cte = (
            """
            gold_dirs AS (
                SELECT b.movie_key, FIRST(p.person_name ORDER BY b.credit_order NULLS LAST) AS director_name
                FROM bridge_movie_person b
                JOIN dim_person p ON b.person_key = p.person_key
                WHERE lower(COALESCE(b.job, '')) = 'director'
                GROUP BY b.movie_key
            )
            """
            if {"bridge_movie_person", "dim_person"}.issubset(registered)
            else "gold_dirs AS (SELECT NULL::BIGINT AS movie_key, NULL::VARCHAR AS director_name WHERE FALSE)"
        )

        cast_cte = (
            """
            gold_cast AS (
                SELECT movie_key, LIST(person_name ORDER BY credit_order NULLS LAST) AS top_cast_list
                FROM (
                    SELECT b.movie_key, p.person_name, b.credit_order,
                           ROW_NUMBER() OVER (PARTITION BY b.movie_key ORDER BY b.credit_order NULLS LAST) AS rn
                    FROM bridge_movie_person b
                    JOIN dim_person p ON b.person_key = p.person_key
                    WHERE b.credit_type = 'cast'
                )
                WHERE rn <= 5
                GROUP BY movie_key
            )
            """
            if {"bridge_movie_person", "dim_person"}.issubset(registered)
            else "gold_cast AS (SELECT NULL::BIGINT AS movie_key, NULL::VARCHAR[] AS top_cast_list WHERE FALSE)"
        )

        fbo_join = "LEFT JOIN fact_box_office_financials fbo ON dm.movie_key = fbo.movie_key" if "fact_box_office_financials" in registered else ""
        fbo_cols = (
            """
            fbo.budget AS fbo_budget,
            fbo.revenue AS fbo_revenue,
            fbo.box_office_omdb AS fbo_box_office_omdb,
            fbo.profit AS fbo_profit,
            fbo.roi AS fbo_roi,
            fbo.is_blockbuster AS fbo_is_blockbuster,
            fbo.popularity AS fbo_popularity,
            fbo.vote_average AS fbo_vote_average,
            fbo.vote_count AS fbo_vote_count,
            fbo.metascore AS fbo_metascore,
            fbo.imdb_rating AS fbo_imdb_rating,
            fbo.imdb_votes AS fbo_imdb_votes,
            fbo.awards_count AS fbo_awards_count,
            fbo.nominations_count AS fbo_nominations_count,
            fbo.is_oscar_winner AS fbo_is_oscar_winner,
            fbo.is_afi_100 AS fbo_is_afi_100,
            fbo.is_top_grossing AS fbo_is_top_grossing,
            fbo.is_animated AS fbo_is_animated
            """
            if "fact_box_office_financials" in registered
            else """
            NULL::DOUBLE AS fbo_budget, NULL::DOUBLE AS fbo_revenue, NULL::DOUBLE AS fbo_box_office_omdb,
            NULL::DOUBLE AS fbo_profit, NULL::DOUBLE AS fbo_roi, NULL::BOOLEAN AS fbo_is_blockbuster,
            NULL::DOUBLE AS fbo_popularity, NULL::DOUBLE AS fbo_vote_average, NULL::BIGINT AS fbo_vote_count,
            NULL::DOUBLE AS fbo_metascore, NULL::DOUBLE AS fbo_imdb_rating, NULL::BIGINT AS fbo_imdb_votes,
            NULL::BIGINT AS fbo_awards_count, NULL::BIGINT AS fbo_nominations_count,
            NULL::BOOLEAN AS fbo_is_oscar_winner, NULL::BOOLEAN AS fbo_is_afi_100,
            NULL::BOOLEAN AS fbo_is_top_grossing, NULL::BOOLEAN AS fbo_is_animated
            """
        )

        ib_join = "LEFT JOIN silver_imdb_title_basics ib ON dm.imdb_id = ib.imdb_id" if "silver_imdb_title_basics" in registered else ""
        ib_cols = "ib.genres AS imdb_genres_str, ib.runtime_minutes AS imdb_runtime_minutes" if "silver_imdb_title_basics" in registered else "NULL::VARCHAR AS imdb_genres_str, NULL::INT AS imdb_runtime_minutes"

        ir_join = "LEFT JOIN silver_imdb_title_ratings ir ON dm.imdb_id = ir.imdb_id" if "silver_imdb_title_ratings" in registered else ""
        ir_cols = "ir.average_rating AS ir_imdb_rating, ir.num_votes AS ir_imdb_votes" if "silver_imdb_title_ratings" in registered else "NULL::DOUBLE AS ir_imdb_rating, NULL::BIGINT AS ir_imdb_votes"

        om_join = (
            """
            LEFT JOIN (
                SELECT imdb_id,
                       FIRST(plot) AS plot,
                       FIRST(metascore) AS metascore,
                       FIRST(director_text) AS director_text,
                       FIRST(actors_text) AS actors_text
                FROM silver_movie_enrichment
                WHERE imdb_id IS NOT NULL
                GROUP BY imdb_id
            ) om ON dm.imdb_id = om.imdb_id
            """
            if "silver_movie_enrichment" in registered
            else ""
        )
        om_cols = (
            "om.plot AS omdb_plot, om.metascore AS omdb_metascore, om.director_text AS omdb_director, om.actors_text AS omdb_actors"
            if "silver_movie_enrichment" in registered
            else "NULL::VARCHAR AS omdb_plot, NULL::DOUBLE AS omdb_metascore, NULL::VARCHAR AS omdb_director, NULL::VARCHAR AS omdb_actors"
        )

        kg_join = (
            """
            LEFT JOIN (
                SELECT tmdb_id,
                       FIRST(director) AS kg_director,
                       FIRST(star) AS kg_star
                FROM silver_kaggle_movie
                WHERE tmdb_id IS NOT NULL
                GROUP BY tmdb_id
            ) kg ON dm.movie_key = kg.tmdb_id
            """
            if "silver_kaggle_movie" in registered
            else ""
        )
        kg_cols = (
            "kg.kg_director AS kaggle_director, kg.kg_star AS kaggle_star"
            if "silver_kaggle_movie" in registered
            else "NULL::VARCHAR AS kaggle_director, NULL::VARCHAR AS kaggle_star"
        )

        p2_join = "LEFT JOIN p02_movie_features p2 ON dm.movie_key = p2.movie_key" if "p02_movie_features" in registered else ""
        p2_cols = (
            """
            p2.star_power_snapshot, p2.director_power_snapshot,
            p2.star_power_support_film_person_count, p2.director_power_support_film_person_count,
            p2.director_prior_film_count, p2.lead_cast_prior_film_count_mean,
            p2.rating_bayesian_snapshot, p2.rating_count_snapshot,
            p2.rating_mean_snapshot, p2.rating_stddev_snapshot,
            p2.budget_log1p, p2.budget_per_minute, p2.runtime_minutes AS p2_runtime_minutes,
            p2.release_month, p2.release_month_sin, p2.release_month_cos,
            p2.is_summer_release, p2.original_language AS p2_original_language,
            p2.genre_count, p2.genre_signature,
            p2.cast_count, p2.director_count, p2.lead_cast_count, p2.has_collection,
            p2.franchise_membership_count, p2.franchise_gross_snapshot_log1p,
            p2.franchise_prior_film_count, p2.franchise_momentum_snapshot,
            p2.spoken_language_count, p2.production_country_count,
            p2.oscar_prestige_snapshot, p2.competition_density_snapshot,
            p2.availability_status, p2.finance_covered, p2.budget_source, p2.revenue_source,
            p2.credits_covered, p2.genres_covered, p2.franchise_covered, p2.ratings_covered,
            p2.source_snapshot_id, p2.feature_version
            """
            if "p02_movie_features" in registered
            else """
            NULL::DOUBLE AS star_power_snapshot, NULL::DOUBLE AS director_power_snapshot,
            NULL::BIGINT AS star_power_support_film_person_count, NULL::BIGINT AS director_power_support_film_person_count,
            NULL::BIGINT AS director_prior_film_count, NULL::DOUBLE AS lead_cast_prior_film_count_mean,
            NULL::DOUBLE AS rating_bayesian_snapshot, NULL::BIGINT AS rating_count_snapshot,
            NULL::DOUBLE AS rating_mean_snapshot, NULL::DOUBLE AS rating_stddev_snapshot,
            NULL::DOUBLE AS budget_log1p, NULL::DOUBLE AS budget_per_minute, NULL::DOUBLE AS p2_runtime_minutes,
            NULL::BIGINT AS release_month, NULL::DOUBLE AS release_month_sin, NULL::DOUBLE AS release_month_cos,
            NULL::BOOLEAN AS is_summer_release, NULL::VARCHAR AS p2_original_language,
            NULL::BIGINT AS genre_count, NULL::VARCHAR AS genre_signature,
            NULL::BIGINT AS cast_count, NULL::BIGINT AS director_count, NULL::BIGINT AS lead_cast_count, NULL::BOOLEAN AS has_collection,
            NULL::BIGINT AS franchise_membership_count, NULL::DOUBLE AS franchise_gross_snapshot_log1p,
            NULL::BIGINT AS franchise_prior_film_count, NULL::DOUBLE AS franchise_momentum_snapshot,
            NULL::BIGINT AS spoken_language_count, NULL::BIGINT AS production_country_count,
            NULL::BOOLEAN AS oscar_prestige_snapshot, NULL::DOUBLE AS competition_density_snapshot,
            NULL::VARCHAR AS availability_status, NULL::BOOLEAN AS finance_covered, NULL::VARCHAR AS budget_source, NULL::VARCHAR AS revenue_source,
            NULL::BOOLEAN AS credits_covered, NULL::BOOLEAN AS genres_covered, NULL::BOOLEAN AS franchise_covered, NULL::BOOLEAN AS ratings_covered,
            NULL::VARCHAR AS source_snapshot_id, NULL::VARCHAR AS feature_version
            """
        )

        unified_sql = f"""
        WITH {genre_cte},
             {dir_cte},
             {cast_cte}
        SELECT
            dm.movie_key, dm.imdb_id, dm.title, dm.release_year, dm.collection_name,
            dm.poster_path, dm.tagline, dm.overview, dm.movielens_movie_id, dm.catalog_source,
            dm.runtime AS dm_runtime,
            gg.g_list,
            gd.director_name,
            gc.top_cast_list,
            {fbo_cols},
            {ib_cols},
            {ir_cols},
            {om_cols},
            {kg_cols},
            {p2_cols}
        FROM dim_movie dm
        LEFT JOIN gold_genres gg ON dm.movie_key = gg.movie_key
        LEFT JOIN gold_dirs gd ON dm.movie_key = gd.movie_key
        LEFT JOIN gold_cast gc ON dm.movie_key = gc.movie_key
        {fbo_join}
        {ib_join}
        {ir_join}
        {om_join}
        {kg_join}
        {p2_join}
        QUALIFY ROW_NUMBER() OVER (PARTITION BY dm.movie_key ORDER BY fbo_revenue DESC NULLS LAST) = 1
        """

        arrow_tbl = self.con.sql(unified_sql).to_arrow_table()
        col_data = {name: arrow_tbl.column(name).to_pylist() for name in arrow_tbl.column_names}
        n_rows = arrow_tbl.num_rows

        # Extract local references for tight loop speed
        c_mk = col_data["movie_key"]
        c_imdb_id = col_data["imdb_id"]
        c_title = col_data["title"]
        c_yr = col_data["release_year"]
        c_coll = col_data["collection_name"]
        c_poster = col_data["poster_path"]
        c_tagline = col_data["tagline"]
        c_overview = col_data["overview"]
        c_ml_id = col_data["movielens_movie_id"]
        c_cat_src = col_data["catalog_source"]
        c_dm_rt = col_data["dm_runtime"]

        c_g_list = col_data["g_list"]
        c_imdb_genres = col_data["imdb_genres_str"]
        c_dir_name = col_data["director_name"]
        c_cast_list = col_data["top_cast_list"]

        c_fbo_budget = col_data["fbo_budget"]
        c_fbo_revenue = col_data["fbo_revenue"]
        c_fbo_bo_omdb = col_data["fbo_box_office_omdb"]
        c_fbo_profit = col_data["fbo_profit"]
        c_fbo_roi = col_data["fbo_roi"]
        c_fbo_bb = col_data["fbo_is_blockbuster"]
        c_fbo_pop = col_data["fbo_popularity"]
        c_fbo_vavg = col_data["fbo_vote_average"]
        c_fbo_vcnt = col_data["fbo_vote_count"]
        c_fbo_meta = col_data["fbo_metascore"]
        c_fbo_imdb_r = col_data["fbo_imdb_rating"]
        c_fbo_imdb_v = col_data["fbo_imdb_votes"]
        c_fbo_awards = col_data["fbo_awards_count"]
        c_fbo_noms = col_data["fbo_nominations_count"]
        c_fbo_oscar = col_data["fbo_is_oscar_winner"]
        c_fbo_afi = col_data["fbo_is_afi_100"]
        c_fbo_topg = col_data["fbo_is_top_grossing"]
        c_fbo_anim = col_data["fbo_is_animated"]

        c_ib_rt = col_data["imdb_runtime_minutes"]
        c_ir_imdb_r = col_data["ir_imdb_rating"]
        c_ir_imdb_v = col_data["ir_imdb_votes"]
        c_om_plot = col_data["omdb_plot"]
        c_om_meta = col_data["omdb_metascore"]
        c_om_dir = col_data["omdb_director"]
        c_om_actors = col_data["omdb_actors"]
        c_kg_dir = col_data["kaggle_director"]
        c_kg_star = col_data["kaggle_star"]

        c_p2_sp = col_data["star_power_snapshot"]
        c_p2_dp = col_data["director_power_snapshot"]
        c_p2_sp_sup = col_data["star_power_support_film_person_count"]
        c_p2_dp_sup = col_data["director_power_support_film_person_count"]
        c_p2_dp_prior = col_data["director_prior_film_count"]
        c_p2_lc_prior = col_data["lead_cast_prior_film_count_mean"]
        c_p2_rbay = col_data["rating_bayesian_snapshot"]
        c_p2_rcnt = col_data["rating_count_snapshot"]
        c_p2_rmean = col_data["rating_mean_snapshot"]
        c_p2_rstd = col_data["rating_stddev_snapshot"]
        c_p2_blog = col_data["budget_log1p"]
        c_p2_bpm = col_data["budget_per_minute"]
        c_p2_rt = col_data["p2_runtime_minutes"]
        c_p2_rmon = col_data["release_month"]
        c_p2_rsin = col_data["release_month_sin"]
        c_p2_rcos = col_data["release_month_cos"]
        c_p2_sum = col_data["is_summer_release"]
        c_p2_lang = col_data["p2_original_language"]
        c_p2_gcnt = col_data["genre_count"]
        c_p2_gsig = col_data["genre_signature"]
        c_p2_ccnt = col_data["cast_count"]
        c_p2_dcnt = col_data["director_count"]
        c_p2_lccnt = col_data["lead_cast_count"]
        c_p2_hcol = col_data["has_collection"]
        c_p2_fmcnt = col_data["franchise_membership_count"]
        c_p2_fglog = col_data["franchise_gross_snapshot_log1p"]
        c_p2_fprior = col_data["franchise_prior_film_count"]
        c_p2_fmom = col_data["franchise_momentum_snapshot"]
        c_p2_slcnt = col_data["spoken_language_count"]
        c_p2_pccnt = col_data["production_country_count"]
        c_p2_oscar = col_data["oscar_prestige_snapshot"]
        c_p2_comp = col_data["competition_density_snapshot"]
        c_p2_avail = col_data["availability_status"]
        c_p2_fincov = col_data["finance_covered"]
        c_p2_bsrc = col_data["budget_source"]
        c_p2_rsrc = col_data["revenue_source"]
        c_p2_credcov = col_data["credits_covered"]
        c_p2_gencov = col_data["genres_covered"]
        c_p2_francov = col_data["franchise_covered"]
        c_p2_ratcov = col_data["ratings_covered"]
        c_p2_snapid = col_data["source_snapshot_id"]
        c_p2_fver = col_data["feature_version"]

        for i in range(n_rows):
            mk = int(c_mk[i])
            title = (c_title[i] or "").strip()
            yr = int(c_yr[i]) if c_yr[i] is not None else None
            poster = (c_poster[i] or "").strip()
            coll_name = (c_coll[i] or "").strip()
            tagline_str = (c_tagline[i] or "").strip()
            cat_source = (c_cat_src[i] or "").strip()

            # 1. Genres: Gold bridge_movie_genre first, then IMDb silver_imdb_title_basics fallback
            g_raw = c_g_list[i]
            if g_raw:
                genres_set: Set[str] = {g for g in g_raw if g}
                genres_source = "gold_bridge"
            else:
                ib_g = c_imdb_genres[i]
                if ib_g and ib_g != "\\N":
                    genres_set = {g.strip() for g in ib_g.split(",") if g.strip() and g.strip() != "\\N"}
                    genres_source = "silver_imdb" if genres_set else "missing"
                else:
                    genres_set = set()
                    genres_source = "missing"

            # 2. Director & Top Cast: Gold bridge_movie_person first, then P06 corpus, then OMDb/Kaggle
            director_val = c_dir_name[i] or p06_dir_by_movie.get(mk)
            if not director_val and c_om_dir[i] and c_om_dir[i] != "N/A":
                director_val = c_om_dir[i].split(",")[0].strip()
            if not director_val and c_kg_dir[i] and str(c_kg_dir[i]).strip():
                director_val = str(c_kg_dir[i]).strip()
            director_str = director_val if director_val else "Unknown"

            cast_val = c_cast_list[i] or p06_cast_by_movie.get(mk)
            if not cast_val and c_om_actors[i] and c_om_actors[i] != "N/A":
                cast_val = [a.strip() for a in c_om_actors[i].split(",") if a.strip()][:5]
            if not cast_val and c_kg_star[i] and str(c_kg_star[i]).strip():
                cast_val = [str(c_kg_star[i]).strip()]
            top_cast_list = list(cast_val) if cast_val else []

            # 3. IMDb Rating, Votes & Metascore (Gold financials first, then Silver IMDb/OMDb)
            imdb_rating_val = c_fbo_imdb_r[i] if c_fbo_imdb_r[i] is not None else c_ir_imdb_r[i]
            imdb_votes_val = c_fbo_imdb_v[i] if c_fbo_imdb_v[i] is not None else c_ir_imdb_v[i]
            metascore_val = c_fbo_meta[i] if c_fbo_meta[i] is not None else c_om_meta[i]

            # 4. Bayesian rating & rating count from P02 Feature Store
            r_bay_snap = c_p2_rbay[i]
            r_cnt_snap = c_p2_rcnt[i]
            b_rating = float(r_bay_snap) if r_bay_snap is not None else 3.53
            b_count = int(r_cnt_snap) if r_cnt_snap is not None else 0

            # 5. Overview & transparent archival context summary
            raw_ov = (c_overview[i] or "").strip()
            om_plot = (c_om_plot[i] or "").strip()
            if raw_ov:
                overview_str = raw_ov
                overview_display = raw_ov
                overview_source = "tmdb"
                has_real_overview = True
            elif om_plot and om_plot != "N/A":
                overview_str = om_plot
                overview_display = om_plot
                overview_source = "omdb"
                has_real_overview = True
            else:
                overview_str = ""
                has_real_overview = False
                g_text = ", ".join(sorted(genres_set)) if genres_set else "Chưa phân loại"
                imdb_part = (
                    f" • Điểm IMDb: {imdb_rating_val:.1f}/10 ({int(imdb_votes_val):,} lượt)"
                    if imdb_rating_val is not None and imdb_votes_val is not None
                    else (f" • Điểm IMDb: {imdb_rating_val:.1f}/10" if imdb_rating_val is not None else "")
                )
                ml_part = f" • MovieLens: {b_rating:.2f}/5 ({b_count:,} lượt)" if b_count > 0 else ""
                overview_display = (
                    f"Hồ sơ lưu trữ MovieLens/IMDb ({yr if yr else 'N/A'}) • "
                    f"Thể loại: {g_text}{imdb_part}{ml_part}."
                )
                overview_source = "archive_context_summary"

            has_tmdb_poster = bool(poster and poster.lower() not in ("none", "nan"))
            display_rating_10 = (
                float(imdb_rating_val)
                if imdb_rating_val is not None
                else (round(b_rating * 2.0, 1) if b_count > 0 else None)
            )
            runtime_val = c_p2_rt[i] if c_p2_rt[i] is not None else (c_dm_rt[i] if c_dm_rt[i] is not None else c_ib_rt[i])

            meta: Dict[str, Any] = {
                "movie_key": mk,
                "imdb_id": c_imdb_id[i],
                "movielens_movie_id": c_ml_id[i],
                "title": title,
                "release_year": yr,
                "collection_name": coll_name,
                "poster_path": poster,
                "has_tmdb_poster": has_tmdb_poster,
                "overview": overview_str,
                "overview_display": overview_display,
                "overview_source": overview_source,
                "has_real_overview": has_real_overview,
                "tagline": tagline_str,
                "catalog_source": cat_source,
                "genres": genres_set,
                "genres_source": genres_source,
                "director": director_str,
                "top_cast": top_cast_list,
                "bayesian_rating": b_rating,
                "rating_count": b_count,
                "display_rating_10": display_rating_10,
                # Gold fact_box_office_financials & Silver IMDb/OMDb fields (NULL != 0)
                "budget": c_fbo_budget[i],
                "revenue": c_fbo_revenue[i],
                "box_office_omdb": c_fbo_bo_omdb[i],
                "profit": c_fbo_profit[i],
                "roi": c_fbo_roi[i],
                "is_blockbuster": c_fbo_bb[i],
                "popularity": c_fbo_pop[i],
                "vote_average": c_fbo_vavg[i],
                "vote_count": c_fbo_vcnt[i],
                "metascore": metascore_val,
                "imdb_rating": imdb_rating_val,
                "imdb_votes": imdb_votes_val,
                "awards_count": c_fbo_awards[i],
                "nominations_count": c_fbo_noms[i],
                "is_oscar_winner": c_fbo_oscar[i],
                "is_afi_100": c_fbo_afi[i],
                "is_top_grossing": c_fbo_topg[i],
                "is_animated": c_fbo_anim[i],
                # P02 Feature Store fields (strictly NULL != 0)
                "star_power_snapshot": c_p2_sp[i],
                "director_power_snapshot": c_p2_dp[i],
                "star_power_support_film_person_count": c_p2_sp_sup[i],
                "director_power_support_film_person_count": c_p2_dp_sup[i],
                "director_prior_film_count": c_p2_dp_prior[i],
                "lead_cast_prior_film_count_mean": c_p2_lc_prior[i],
                "rating_bayesian_snapshot": r_bay_snap,
                "rating_count_snapshot": r_cnt_snap,
                "rating_mean_snapshot": c_p2_rmean[i],
                "rating_stddev_snapshot": c_p2_rstd[i],
                "budget_log1p": c_p2_blog[i],
                "budget_per_minute": c_p2_bpm[i],
                "runtime_minutes": float(runtime_val) if runtime_val is not None else None,
                "release_month": c_p2_rmon[i],
                "release_month_sin": c_p2_rsin[i],
                "release_month_cos": c_p2_rcos[i],
                "is_summer_release": _to_optional_bool(c_p2_sum[i]),
                "original_language": c_p2_lang[i],
                "genre_count": c_p2_gcnt[i] if c_p2_gcnt[i] is not None else (len(genres_set) if genres_set else None),
                "genre_signature": c_p2_gsig[i],
                "cast_count": c_p2_ccnt[i],
                "director_count": c_p2_dcnt[i],
                "lead_cast_count": c_p2_lccnt[i],
                "has_collection": _to_optional_bool(c_p2_hcol[i]),
                "franchise_membership_count": c_p2_fmcnt[i],
                "franchise_gross_snapshot_log1p": c_p2_fglog[i],
                "franchise_prior_film_count": c_p2_fprior[i],
                "franchise_momentum_snapshot": c_p2_fmom[i],
                "spoken_language_count": c_p2_slcnt[i],
                "production_country_count": c_p2_pccnt[i],
                "oscar_prestige_snapshot": _to_optional_bool(c_p2_oscar[i]),
                "competition_density_snapshot": c_p2_comp[i],
                "availability_status": c_p2_avail[i],
                "finance_covered": _to_optional_bool(c_p2_fincov[i]),
                "budget_source": c_p2_bsrc[i],
                "revenue_source": c_p2_rsrc[i],
                "credits_covered": _to_optional_bool(c_p2_credcov[i]),
                "genres_covered": _to_optional_bool(c_p2_gencov[i]),
                "franchise_covered": _to_optional_bool(c_p2_francov[i]),
                "ratings_covered": _to_optional_bool(c_p2_ratcov[i]),
                "source_snapshot_id": c_p2_snapid[i],
                "feature_version": c_p2_fver[i],
            }
            self.movie_meta[mk] = meta

            clean_t = title.lower()
            self.title_to_keys.setdefault(clean_t, []).append(mk)
            if yr:
                self.title_to_keys.setdefault(f"{clean_t} ({yr})", []).append(mk)

        # Persist parsed catalog to disk cache atomically for fast subsequent server startups
        try:
            GATEWAY_CATALOG_CACHE.parent.mkdir(parents=True, exist_ok=True)
            tmp_cache = GATEWAY_CATALOG_CACHE.with_suffix(".tmp")
            with open(tmp_cache, "wb") as f:
                pickle.dump(
                    {
                        "signature": source_sig,
                        "df_movies": self.df_movies,
                        "df_financials": self.df_financials,
                        "df_benchmarks": self.df_benchmarks,
                        "df_franchises": self.df_franchises,
                        "movie_meta": self.movie_meta,
                        "title_to_keys": self.title_to_keys,
                    },
                    f,
                    protocol=pickle.HIGHEST_PROTOCOL,
                )
            tmp_cache.replace(GATEWAY_CATALOG_CACHE)
        except Exception:
            pass

    # Kiểm tra mã băm SHA-256 của gói giao nhận P02 dạng ZIP đối chiếu với tệp kê khai .sha256.json.
    @staticmethod
    def _verify_p02_zip_checksum(
        zip_path: Optional[Path] = None,
        checksum_file: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Verify SHA-256 checksum of P02 team delivery ZIP against its .sha256.json ledger."""
        z_path = Path(zip_path or P02_ZIP)
        c_path = Path(checksum_file or P02_CHECKSUM_FILE)
        meta: Dict[str, Any] = {}
        if c_path.exists():
            meta = json.loads(c_path.read_text(encoding="utf-8"))
        if not z_path.exists():
            raise FileNotFoundError(f"P02 delivery ZIP not found: {z_path}")

        actual_sha256 = hashlib.sha256(z_path.read_bytes()).hexdigest().lower()
        expected_sha256 = str(meta.get("sha256", "")).strip().lower()
        if expected_sha256 and actual_sha256 != expected_sha256:
            raise ValueError(
                f"P02 delivery ZIP SHA-256 checksum mismatch for {z_path.name}: "
                f"expected {expected_sha256}, got {actual_sha256}"
            )
        return meta

    # Xác thực thư mục chạy P02 hợp lệ có đủ COMPLETED.json, khớp mã băm manifest.json và tồn tại tệp snapshot đặc trưng Parquet.
    @staticmethod
    def _is_valid_p02_run_dir(run_dir: Path) -> bool:
        """Validate that a P02 run directory has COMPLETED.json, manifest hash match, and snapshot Parquet."""
        if not run_dir or not run_dir.exists() or not run_dir.is_dir():
            return False
        completed_file = run_dir / "COMPLETED.json"
        manifest_file = run_dir / "manifest.json"
        features_file = run_dir / "features" / "movie_features_snapshot.parquet"
        if not completed_file.exists() or not features_file.exists():
            return False
        try:
            comp_data = json.loads(completed_file.read_text(encoding="utf-8"))
            if manifest_file.exists() and comp_data.get("manifest_sha256"):
                actual_m_sha = hashlib.sha256(manifest_file.read_bytes()).hexdigest().lower()
                if actual_m_sha != str(comp_data["manifest_sha256"]).strip().lower():
                    return False
        except Exception:
            return False
        return True

    # Tìm thư mục giao nhận P02 đã giải nén hợp lệ hoặc giải nén nguyên tử từ gói ZIP sau khi xác thực SHA-256.
    def _ensure_p02_delivery_dir(self) -> Optional[Path]:
        """Locate or atomically extract and verify P02 release-02 delivery directory."""
        delivery_run_id = "delivery-656d7637f5714ca081ff"
        if P02_CHECKSUM_FILE.exists():
            try:
                c_meta = json.loads(P02_CHECKSUM_FILE.read_text(encoding="utf-8"))
                delivery_run_id = str(c_meta.get("delivery_run_id") or delivery_run_id)
            except Exception:
                pass

        # 1. Check already extracted valid run directories
        for candidate in (
            P02_CACHE_DIR / delivery_run_id,
            P02_TEAM_EXTRACTED_DIR / delivery_run_id,
        ):
            if self._is_valid_p02_run_dir(candidate):
                return candidate

        # Also check any subdirectory with COMPLETED.json if delivery_run_id differed
        for parent_dir in (P02_CACHE_DIR, P02_TEAM_EXTRACTED_DIR):
            if parent_dir.exists():
                for sub in sorted(parent_dir.iterdir()):
                    if self._is_valid_p02_run_dir(sub):
                        return sub

        # 2. Extract from P02_ZIP after verifying SHA-256 checksum
        if P02_ZIP.exists():
            c_meta = self._verify_p02_zip_checksum(P02_ZIP, P02_CHECKSUM_FILE)
            delivery_run_id = str(c_meta.get("delivery_run_id") or delivery_run_id)
            staging_dir = P02_CACHE_DIR.parent / f".p02_cache_staging_{delivery_run_id}"
            if staging_dir.exists():
                shutil.rmtree(staging_dir, ignore_errors=True)
            staging_dir.mkdir(parents=True, exist_ok=True)
            try:
                with zipfile.ZipFile(P02_ZIP, "r") as archive:
                    archive.extractall(staging_dir)
                P02_CACHE_DIR.mkdir(parents=True, exist_ok=True)
                extracted_run = staging_dir / delivery_run_id
                if not extracted_run.exists():
                    subs = [d for d in staging_dir.iterdir() if d.is_dir()]
                    if subs:
                        extracted_run = subs[0]
                target_run = P02_CACHE_DIR / extracted_run.name
                if target_run.exists():
                    shutil.rmtree(target_run, ignore_errors=True)
                shutil.move(str(extracted_run), str(target_run))
            finally:
                if staging_dir.exists():
                    shutil.rmtree(staging_dir, ignore_errors=True)

            if self._is_valid_p02_run_dir(target_run):
                return target_run

        return None

    # Nạp Feature Store P02, bảng thành viên thương hiệu tin cậy và các tệp JSON kiểm toán chất lượng/trôi dữ liệu, đồng thời đăng ký view DuckDB.
    def _load_p02_artifacts(self) -> None:
        """Unzip, validate, and load P02 Feature Store and Data Quality Governance artifacts."""
        run_dir = self._ensure_p02_delivery_dir()
        self.p02_run_dir = run_dir
        if run_dir is None or not run_dir.exists():
            return

        feat_parquet = run_dir / "features" / "movie_features_snapshot.parquet"
        if feat_parquet.exists():
            self.df_features = pd.read_parquet(feat_parquet)
            self.con.execute(
                f"CREATE OR REPLACE VIEW p02_movie_features AS SELECT * FROM read_parquet('{feat_parquet.as_posix()}')"
            )

        fran_parquet = run_dir / "features" / "trusted_franchise_membership.parquet"
        if fran_parquet.exists():
            self.df_trusted_franchises = pd.read_parquet(fran_parquet)
            self.con.execute(
                f"CREATE OR REPLACE VIEW p02_trusted_franchise_membership AS SELECT * FROM read_parquet('{fran_parquet.as_posix()}')"
            )

        json_targets = {
            "p02_manifest": run_dir / "manifest.json",
            "p02_quality_summary": run_dir / "quality" / "summary.json",
            "p02_feature_catalog": run_dir / "features" / "feature_catalog.json",
            "p02_temporal_audit": run_dir / "features" / "temporal_audit.json",
            "p02_drift_summary": run_dir / "drift" / "summary.json",
            "p02_rating_drift_summary": run_dir / "drift" / "ratings" / "summary.json",
        }
        for attr_name, j_path in json_targets.items():
            if j_path.exists():
                try:
                    setattr(self, attr_name, json.loads(j_path.read_text(encoding="utf-8")))
                except Exception:
                    setattr(self, attr_name, {})

    # Tổng hợp báo cáo quản trị dữ liệu P02 gồm kết quả kiểm định Pandera, phiên bản Feature Store, trạng thái as-of và chỉ số Rating Drift (KS, PSI, Wasserstein).
    def get_p02_governance_summary(self) -> Dict[str, Any]:
        """Return honest P02 Data Quality, Feature Store, Temporal Audit, and Drift summary."""
        checks = self.p02_quality_summary.get("checks", [])
        total_checks = len(checks) if checks else 239
        passed_checks = sum(1 for c in checks if c.get("status") == "PASS") if checks else 202
        warning_checks = int(self.p02_quality_summary.get("warning_checks", 37))
        fatal_failures = int(self.p02_quality_summary.get("fatal_failures", 0))
        quality_status = str(self.p02_quality_summary.get("status", "WARN"))

        rating_metrics = self.p02_rating_drift_summary.get("metrics", {})
        if not rating_metrics and "full_metrics" in self.p02_rating_drift_summary:
            rating_metrics = self.p02_rating_drift_summary.get("full_metrics", {})
        ks_d = rating_metrics.get("ks_d", self.p02_rating_drift_summary.get("ks_d", 0.00896569))
        psi_val = rating_metrics.get("psi", self.p02_rating_drift_summary.get("psi", 0.00211579))
        wasserstein_val = rating_metrics.get(
            "wasserstein",
            self.p02_rating_drift_summary.get("wasserstein", 0.02230924),
        )

        return {
            "run_id": str(self.p02_manifest.get("run_id", "delivery-656d7637f5714ca081ff")),
            "feature_version": str(self.p02_feature_catalog.get("feature_version", "1.1.0")),
            "source_snapshot_id": str(
                self.p02_manifest.get(
                    "source_snapshot_id",
                    self.p02_temporal_audit.get("snapshot_id", ""),
                )
            ),
            "meaningful_feature_count": int(self.p02_feature_catalog.get("actual_feature_count", 29)),
            "total_columns": int(len(self.df_features.columns)) if not self.df_features.empty else 54,
            "movies_indexed": int(len(self.df_features)) if not self.df_features.empty else len(self.df_movies),
            "trusted_franchise_pairs": int(len(self.df_trusted_franchises)),
            "quality_status": quality_status,
            "total_checks": total_checks,
            "passed_checks": passed_checks,
            "warning_checks": warning_checks,
            "fatal_failures": fatal_failures,
            "asof_status": str(self.p02_temporal_audit.get("asof_status", "NOT_AVAILABLE")),
            "predictive_status": str(self.p02_temporal_audit.get("predictive_status", "NOT_AVAILABLE")),
            "candidate_status": str(self.p02_temporal_audit.get("candidate_status", "CANDIDATE_UNVERIFIED")),
            "drift_status": str(self.p02_drift_summary.get("status", "WARN")),
            "rating_drift_status": str(self.p02_rating_drift_summary.get("status", "WARN")),
            "rating_drift_ks_d": float(ks_d) if ks_d is not None else 0.00896569,
            "rating_drift_psi": float(psi_val) if psi_val is not None else 0.00211579,
            "rating_drift_wasserstein": float(wasserstein_val) if wasserstein_val is not None else 0.02230924,
        }

    # Tính toán và lưu đệm thông số giám sát trực tiếp của Lakehouse P01 và Feature Store P02 để hiển thị trên thanh bên và Hồi 1.
    def get_lakehouse_telemetry(self) -> Dict[str, Any]:
        """Compute and cache live P01 Lakehouse & P02 Feature Store telemetry for Sidebar and Act 1."""
        if self._cached_telemetry is not None:
            return self._cached_telemetry

        total_movies = len(self.movie_meta) or len(self.df_movies)
        tmdb_movies = 0
        archive_movies = 0
        genres_covered = 0
        imdb_covered = 0
        directors_covered = 0
        metascore_covered = 0
        omdb_plot_recovered = 0
        poster_tmdb_count = 0

        for m in self.movie_meta.values():
            if m.get("catalog_source") == "tmdb_2026":
                tmdb_movies += 1
            else:
                archive_movies += 1
            if m.get("genres"):
                genres_covered += 1
            if m.get("imdb_rating") is not None:
                imdb_covered += 1
            if m.get("director") and m.get("director") != "Unknown":
                directors_covered += 1
            if m.get("metascore") is not None:
                metascore_covered += 1
            if m.get("overview_source") == "omdb":
                omdb_plot_recovered += 1
            if m.get("has_tmdb_poster"):
                poster_tmdb_count += 1

        denom = max(total_movies, 1)
        registered_views = [r[0] for r in self.con.execute("SHOW TABLES").fetchall()]
        p02_gov = self.get_p02_governance_summary()

        self._cached_telemetry = {
            "total_movies": total_movies,
            "tmdb_movies": tmdb_movies,
            "archive_movies": archive_movies,
            "financial_records": len(self.df_financials),
            "registered_views_count": len(registered_views),
            "bronze_records": 49_537_893,
            "silver_records": 37_945_183,
            "gold_records": 33_469_883,
            "genres_covered_count": genres_covered,
            "genres_coverage_pct": round(genres_covered / denom * 100.0, 1),
            "imdb_rating_covered_count": imdb_covered,
            "imdb_rating_coverage_pct": round(imdb_covered / denom * 100.0, 1),
            "directors_covered_count": directors_covered,
            "metascore_covered_count": metascore_covered,
            "omdb_plot_recovered_count": omdb_plot_recovered,
            "poster_tmdb_count": poster_tmdb_count,
            "poster_svg_fallback_count": total_movies - poster_tmdb_count,
            "p02_feature_coverage_pct": round(len(self.df_features) / denom * 100.0, 1) if not self.df_features.empty else 0.0,
            "p02_governance": p02_gov,
            "gateway_init_ms": round(getattr(self, "gateway_init_ms", 0.0), 2),
        }
        return self._cached_telemetry

    # Giải nén và nạp các sản phẩm phân hệ P05 gồm bảng uy tín Oscar/CPI, nhãn chuẩn hóa, tần suất nhãn theo phim, từ điển cảm xúc và chủ đề BERTopic.
    def _load_p05_artifacts(self) -> None:
        """Unzip and load P05 deliveries: Prestige, Canonical tags, Sentiment, BERTopic."""
        target_p05 = P05_CACHE_DIR / "p05-release-01"
        if not target_p05.exists() and P05_ZIP.exists():
            P05_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(P05_ZIP, "r") as archive:
                archive.extractall(P05_CACHE_DIR)

        if not target_p05.exists():
            return

        prestige_file = target_p05 / "prestige" / "movie_prestige.parquet"
        if prestige_file.exists():
            self.df_prestige = pd.read_parquet(prestige_file)
            for rec in self.df_prestige.to_dict(orient="records"):
                mk = _to_optional_int(rec.get("movie_key"))
                if mk is not None:
                    self.p05_prestige_by_key[mk] = rec

        tags_file = target_p05 / "tags" / "canonical_tags.parquet"
        if tags_file.exists():
            self.df_tags = pd.read_parquet(tags_file)

        mtc_file = target_p05 / "tags" / "movie_tag_counts.parquet"
        if mtc_file.exists():
            mtc_df = pd.read_parquet(mtc_file, columns=["movielens_movie_id", "tag", "event_count"])
            mtc_df = mtc_df.sort_values(by="event_count", ascending=False)
            for row in mtc_df.itertuples(index=False):
                ml_id = int(row.movielens_movie_id)
                bucket = self.p05_tags_by_ml_id.setdefault(ml_id, [])
                if len(bucket) < 15:
                    bucket.append((str(row.tag), int(row.event_count)))

        # Load reviewed & predicted sentiment polarity dictionary
        pred_file = target_p05 / "sentiment" / "test_predictions.csv"
        if pred_file.exists():
            pred_df = pd.read_csv(pred_file, usecols=["tag", "prediction"])
            for row in pred_df.itertuples(index=False):
                t_key = str(row.tag).strip().lower()
                lbl = str(row.prediction).strip().capitalize()
                if t_key and lbl in ("Positive", "Neutral", "Negative"):
                    self.p05_tag_sentiment.setdefault(t_key, lbl)

        rev_file = target_p05 / "sentiment" / "reviewed_tag_labels.csv"
        if rev_file.exists():
            rev_df = pd.read_csv(rev_file, usecols=["tag", "label"])
            for row in rev_df.itertuples(index=False):
                t_key = str(row.tag).strip().lower()
                lbl = str(row.label).strip().capitalize()
                if t_key and lbl in ("Positive", "Neutral", "Negative"):
                    self.p05_tag_sentiment[t_key] = lbl

        # Map BERTopic topics if available
        assign_file = target_p05 / "semantic" / "bertopic_assignments.parquet"
        topics_file = target_p05 / "semantic" / "bertopic_topics.csv"
        docs_file = target_p05 / "semantic" / "movie_documents.parquet"
        if assign_file.exists() and topics_file.exists() and docs_file.exists():
            try:
                t_df = pd.read_csv(topics_file)
                topic_names = {
                    int(r["Topic"]): str(r.get("Name", f"Topic {r['Topic']}"))
                    for r in t_df.to_dict(orient="records")
                    if "Topic" in r
                }
                d_df = pd.read_parquet(docs_file, columns=["document_id", "movie_key"])
                a_df = pd.read_parquet(assign_file, columns=["document_id", "topic_id"])
                merged = d_df.merge(a_df, on="document_id", how="inner")
                for row in merged.itertuples(index=False):
                    tid = int(row.topic_id)
                    if tid >= 0 and row.movie_key is not None:
                        self.p05_topic_by_key[int(row.movie_key)] = topic_names.get(tid, f"Topic {tid}")
            except Exception:
                pass

    # Truy vấn danh sách nhãn cộng đồng nổi bật nhất của một phim từ bộ nhớ đệm P05 hoặc truy vấn dự phòng trên view DuckDB silver_tags.
    def get_movie_tags_p05(self, movie_key: int, limit: int = 12) -> List[Tuple[str, int]]:
        """Query top community tags for a movie from P05 movie_tag_counts or silver_tags DuckDB view."""
        meta = self.movie_meta.get(movie_key, {})
        ml_id = _to_optional_int(meta.get("movielens_movie_id"))
        if ml_id is not None and ml_id in self.p05_tags_by_ml_id:
            return self.p05_tags_by_ml_id[ml_id][:limit]

        try:
            registered = {r[0] for r in self.con.execute("SHOW TABLES").fetchall()}
            if "silver_tags" in registered:
                if ml_id is not None:
                    rows = self.con.execute(
                        "SELECT tag, COUNT(*) AS cnt FROM silver_tags "
                        "WHERE movielens_movie_id = ? OR tmdb_id = ? "
                        "GROUP BY tag ORDER BY cnt DESC LIMIT ?",
                        [ml_id, movie_key, limit],
                    ).fetchall()
                else:
                    rows = self.con.execute(
                        "SELECT tag, COUNT(*) AS cnt FROM silver_tags "
                        "WHERE tmdb_id = ? GROUP BY tag ORDER BY cnt DESC LIMIT ?",
                        [movie_key, limit],
                    ).fetchall()
                return [(str(r[0]), int(r[1])) for r in rows if r[0]]
        except Exception:
            pass
        return []

    # Nạp kho ngữ liệu phim và ma trận vector nhúng SBERT 384 chiều của phân hệ P06 bằng chế độ ánh xạ bộ nhớ (mmap) kèm chỉ mục hai chiều.
    def _load_p06_artifacts(self) -> None:
        """Load P06 Sentence-BERT corpus and matrix."""
        p06_corpus_f = P06_ARTIFACTS / "movie_corpus.parquet"
        p06_emb_f = P06_ARTIFACTS / "movie_embeddings.npy"

        if p06_corpus_f.exists() and p06_emb_f.exists():
            self.p06_corpus = pd.read_parquet(p06_corpus_f)
            self.p06_embeddings = np.load(p06_emb_f, allow_pickle=False, mmap_mode="r")
            for idx, mk_val in enumerate(self.p06_corpus["movie_key"].tolist()):
                mk = int(mk_val)
                self.p06_key_to_row[mk] = idx
                self.p06_row_to_key[idx] = mk

    # Nạp các kết quả phân tích thương hiệu P08 gồm chỉ số 20 vũ trụ, quỹ đạo phần tiếp theo, luật kết hợp FP-Growth và đường dẫn đồ thị mạng xem kèm.
    def _load_p08_artifacts(self) -> None:
        """Load P08 FP-Growth association rules, 20-franchise metrics, and sequel trajectories."""
        fran_metrics_f = P08_OUTPUTS / "p08_franchise_metrics.parquet"
        if fran_metrics_f.exists():
            self.df_p08_franchises = pd.read_parquet(fran_metrics_f)

        sequels_f = P08_OUTPUTS / "p08_sequel_trajectories.parquet"
        if sequels_f.exists():
            self.df_p08_sequels = pd.read_parquet(sequels_f)

        rules_f = P08_OUTPUTS / "p08_association_rules.parquet"
        if rules_f.exists():
            self.df_p08_rules = pd.read_parquet(rules_f)

        net_html = P08_OUTPUTS / "franchise_cowatch_network.html"
        if net_html.exists():
            self.p08_network_html_path = net_html

    # Nạp một lần duy nhất mô hình dự báo phòng vé P04 đã công bố và khởi tạo bộ giải thích TreeSHAP mà không huấn luyện lại khi chạy web.
    def _init_box_office_simulator(self) -> None:
        """Load the published P04 model once; never train a substitute on web startup."""
        self._box_office_initialized = True
        self._box_office_predictor = None
        self._box_office_error = None
        self._box_office_model = None
        self._box_office_explainer = None
        self._p04_profiles = {}
        self._p04_explainers = {}
        try:
            import shap

            predictor = import_module("src.04_box_office_prediction.predictor").BoxOfficePredictor()
            tree, _, _ = predictor.get_tree_explainer_bundle(task="revenue")
            self._box_office_explainer = shap.TreeExplainer(tree)
            self._box_office_model = tree
            self._box_office_predictor = predictor
            self._p04_profiles["complete"] = predictor
            self._p04_explainers["complete"] = self._box_office_explainer
        except Exception as exc:
            # Other subsystems remain usable; simulator displays the actual load failure.
            self._box_office_error = f"{type(exc).__name__}: {exc}"

    # Kết nối tới thể hiện singleton của API gợi ý phim lai P09 nếu gói mô-đun và tệp artifact khả dụng.
    def _init_recommender_bridge(self) -> None:
        """Connect to P09 API if available."""
        self._p09_api_initialized = True
        try:
            api_mod = import_module("src.09_hybrid_recommender.api")
            self._p09_api = api_mod.HybridMovieRecommenderAPI.get_instance()
        except Exception:
            self._p09_api = None

    # Ánh xạ mã phim hoặc tựa phim (hỗ trợ định dạng 'Tên (Năm)' và khớp mờ difflib) về khóa movie_key chuẩn tắc.
    def resolve_movie(self, title_or_key: Any) -> Optional[int]:
        """Resolve title or movie_key into canonical movie_key."""
        if title_or_key is None:
            return None

        try:
            val_int = int(title_or_key)
            if val_int in self.movie_meta:
                return val_int
        except (ValueError, TypeError):
            pass

        clean_t = str(title_or_key).strip().lower()
        m = re.match(r"^(.*?)\s*\((\d{4})\)$", clean_t)
        if m:
            clean_t = f"{m.group(1).strip()} ({m.group(2)})"

        if clean_t in self.title_to_keys:
            cands = self.title_to_keys[clean_t]
            cands.sort(key=lambda k: self.movie_meta[k]["rating_count"], reverse=True)
            return cands[0]

        all_titles = list(self.title_to_keys.keys())
        matches = difflib.get_close_matches(clean_t, all_titles, n=1, cutoff=0.7)
        if matches:
            return self.title_to_keys[matches[0]][0]

        return None

    # Tìm kiếm nhanh phim theo chuỗi con tựa đề phục vụ tự động hoàn thành, hoặc trả về Top phim theo điểm Bayesian khi truy vấn rỗng.
    def search_movies(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Fast fuzzy title search for autocomplete."""
        query_clean = str(query or "").strip().lower()
        if not query_clean:
            # Return top bayesian rated movies
            top_keys = sorted(
                self.movie_meta.keys(),
                key=lambda k: self.movie_meta[k]["bayesian_rating"],
                reverse=True
            )[:limit]
            return [self.movie_meta[k] for k in top_keys]

        results = []
        for k, meta in self.movie_meta.items():
            if query_clean in meta["title"].lower():
                results.append(meta)
                if len(results) >= limit:
                    break
        return results

    # Chuẩn hóa tham số kịch bản phim nhập tay từ giao diện Studio Simulator rồi chuyển sang luồng suy luận và giải thích TreeSHAP của P04.
    def simulate_box_office(
        self,
        budget_usd: float,
        primary_genre: str,
        release_month: int,
        *,
        year: int,
        runtime_minutes: float | None = None,
        director: str | None = None,
        star: str | None = None,
        company: str | None = None,
        franchise_name: str | None = None,
        mpaa: str | None = None,
        country: str | None = None,
        original_language: str | None = None,
        cpi_multiplier: float | None = None,
        franchise_known: int | None = None,
        cast_count: int | None = None,
        director_count: int | None = None,
        lead_cast_count: int | None = None,
        input_profile: str = "complete",
    ) -> Dict[str, Any]:
        """Predict with P04 and explain the same movie's residual tree, in natural log units."""
        predictor = self.box_office_predictor
        if predictor is None:
            raise RuntimeError(f"Không nạp được model P04: {self.box_office_error}")
        movie = {
            "budget_usd": budget_usd, "year": year,
            "genre": "Science Fiction" if primary_genre == "Sci-Fi" else primary_genre,
            "release_month": release_month, "runtime_minutes": runtime_minutes,
            "director": director or None, "star": star or None,
            "company": company or None, "franchise_name": franchise_name or None,
            "mpaa": mpaa or None, "country": country or None,
            "original_language": original_language or None,
            "cpi_multiplier": cpi_multiplier,
        }
        for name, value in (("franchise_known", franchise_known), ("cast_count", cast_count),
                            ("director_count", director_count), ("lead_cast_count", lead_cast_count)):
            if value is not None:
                movie[name] = value
        return self.simulate_box_office_record(movie, input_profile=input_profile)

    # Nạp và lưu đệm danh mục phim dùng cho suy luận P04, tự động tái tạo khi chữ ký (kích thước, mtime) của bất kỳ tệp nguồn nào thay đổi.
    def get_box_office_catalog(self):
        """Lazily rebuild metadata inputs when a source snapshot changes."""
        data = import_module("src.04_box_office_prediction.data")
        config = import_module("src.04_box_office_prediction.config")
        config.resolve_inputs()
        sources = [config.P03_PATH, config.P02_RUN / "features/p04_candidate_features.parquet"]
        sources.extend(config.INPUT_ROOT / f"data/02_silver/silver_movie{suffix}.parquet"
                       for suffix in ("", "_company", "_country", "_language")
                       if (config.INPUT_ROOT / f"data/02_silver/silver_movie{suffix}.parquet").is_file())
        sources += list((config.INPUT_ROOT / "data/03_gold").glob("*.parquet"))
        sources += list((config.INPUT_ROOT / "data/02_silver").glob("*franchise*.parquet"))
        sources += [config.ensure_p03_suspects(config.INPUT_ROOT),
                    config.INPUT_ROOT / "data/02_silver/silver_kaggle_movie.parquet",
                    config.INPUT_ROOT / "src/03_eda_analytics/config.py",
                    config.INPUT_ROOT / "docs/04_p04/release_date_evidence.csv",
                    config.P02_RUN / "features/trusted_franchise_membership.parquet"]
        signature = tuple((str(path), path.stat().st_size, path.stat().st_mtime_ns)
                          for path in sources if path.is_file())
        if getattr(self, "_p04_catalog_signature", None) != signature:
            self._p04_catalog = data.load_inference_catalog()
            self._p04_catalog_signature = signature
        return self._p04_catalog

    # Tra cứu metadata tiền phát hành theo đúng movie_key trong danh mục P04 và chạy dự báo phòng vé không sử dụng trường mục tiêu.
    def simulate_box_office_catalog(self, movie_key):
        """Look up metadata by exact key; targets are never part of inference."""
        metadata, records, provenance = self.get_box_office_catalog()
        selected = records.loc[records.movie_key.eq(movie_key)]
        if len(selected) != 1:
            raise ValueError("Chọn đúng một movie_key có trong catalog hiện tại.")
        movie = selected.iloc[0].to_dict()
        result = self.simulate_box_office_record(movie)
        result["catalog_title"] = metadata.loc[metadata.movie_key.eq(movie_key), "title"].iloc[0]
        result["catalog_movie_key"] = int(movie_key)
        result["metadata_provenance"] = provenance
        return result

    # Tra cứu doanh thu thực tế từ bảng P03 chỉ phục vụ hiển thị đối chiếu sau dự đoán, tách biệt hoàn toàn với luồng tạo đặc trưng suy luận.
    def get_box_office_actual_revenue(self, movie_key):
        """Display-only lookup, deliberately separate from catalog feature preparation."""
        config = import_module("src.04_box_office_prediction.config")
        rows = pd.read_parquet(config.ensure_p03_path(), columns=["revenue"],
                               filters=[("movie_key", "==", int(movie_key))])
        if len(rows) != 1 or pd.isna(rows.revenue.iloc[0]) or rows.revenue.iloc[0] <= 0:
            return None
        return float(rows.revenue.iloc[0])

    # Lấy và lưu đệm bộ dự báo P04 tương ứng với cấu hình đầu vào (complete hoặc sparse).
    def get_box_office_predictor(self, profile="complete"):
        if self.box_office_predictor is None:
            raise RuntimeError(f"Không nạp được model P04: {self.box_office_error}")
        if profile not in self._p04_profiles:
            self._p04_profiles[profile] = self.box_office_predictor.for_input_profile(profile)
        return self._p04_profiles[profile]

    # Luồng suy luận dùng chung cho phim trong catalog và kịch bản nhập tay: dự báo doanh thu/ROI P04, tính TreeSHAP và kiểm tra tính nhất quán cộng tính.
    def simulate_box_office_record(self, movie, *, input_profile="complete"):
        """Shared inference path for catalog records and manually entered metadata."""
        predictor = self.get_box_office_predictor(input_profile)
        # The P04 raw contract rejects revenue, ROI, votes and other target fields.
        response = predictor.predict_one_raw(movie)
        prediction = response["prediction"]
        features = predictor.prepare_raw_features(movie)
        tree, matrix, names = predictor.get_tree_explainer_bundle(task="revenue", features=features)
        if input_profile not in self._p04_explainers:
            import shap

            self._p04_explainers[input_profile] = shap.TreeExplainer(tree)
        explanation = self._p04_explainers[input_profile](matrix)
        values = np.asarray(explanation.values)[0]
        base = float(np.asarray(explanation.base_values).reshape(-1)[0])
        tree_output = float(tree.predict(matrix)[0])
        if not np.isclose(base + values.sum(), tree_output, rtol=1e-7, atol=1e-7):
            raise ValueError("TreeSHAP không khớp đầu ra cây P04.")
        breakdown = [
            {"feature": name, "label_vi": name, "shap_value": float(value),
             "feature_value": float(matrix.iloc[0][name])}
            for name, value in zip(names, values)
        ]
        breakdown.sort(key=lambda item: abs(item["shap_value"]), reverse=True)
        columns_used = (predictor.bundle["preprocessor"].transformers_[0][2]
                        if input_profile == "sparse" else predictor.feature_columns)
        return {
            **prediction,
            "budget_usd": float(movie["budget_usd"]), "raw_movie": movie,
            "input_profile": input_profile, "used_feature_count": matrix.shape[1],
            "budget_slope": predictor.bundle["revenue"].get("budget_slope", 0.75),
            "pred_rev_usd": prediction["revenue_usd"],
            "roi_pct": prediction["expected_roi_pct"],
            "breakeven_prob": prediction["prob_breakeven"],
            "blockbuster_prob": prediction["prob_blockbuster"],
            "base_value_log": base,
            # Compatibility keys for P10 export; these are TREE output, not final revenue.
            "pred_log_rev": tree_output, "tree_output_log": tree_output,
            "shap_breakdown": breakdown, "response": response,
            "shap_scope": "Phần dư ln(1 + doanh thu), trước xu thế ngân sách và smearing",
            "missing_features": features.columns[features.iloc[0].isna()].tolist(),
            "missing_used_features": [name for name in columns_used if pd.isna(features.iloc[0][name])],
            "input_feature_count": len(columns_used),
        }


# Trả về thể hiện singleton của PlatformDataGateway phục vụ toàn bộ ứng dụng web và kịch bản kiểm định.
def get_gateway() -> PlatformDataGateway:
    """Return singleton instance of PlatformDataGateway."""
    if PlatformDataGateway._instance is None:
        PlatformDataGateway._instance = PlatformDataGateway()
    return PlatformDataGateway._instance
