"""Central Offline-First Data & Model Gateway for the Streamlit Movie Platform.
"""

from __future__ import annotations

import base64
import difflib
import io
import re
import zipfile
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import duckdb
import numpy as np
import pandas as pd
import shap

# ---------------------------------------------------------------------------
# Path Configuration
# ---------------------------------------------------------------------------
P10_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = P10_DIR.parent.parent

DATA_DIR = PROJECT_ROOT / "data"
GOLD_DIR = DATA_DIR / "03_gold"
SILVER_DIR = DATA_DIR / "02_silver"
DELIVERIES_DIR = PROJECT_ROOT / "deliveries"

P05_ZIP = DELIVERIES_DIR / "p05" / "p05-release-01-team.zip"
P06_ARTIFACTS = PROJECT_ROOT / "src" / "06_semantic_search" / "artifacts"
P10_ARTIFACTS = P10_DIR / "artifacts"
P05_CACHE_DIR = P10_ARTIFACTS / "p05_cache"


# ---------------------------------------------------------------------------
# Platform Data Gateway
# ---------------------------------------------------------------------------
class PlatformDataGateway:
    """Singleton Gateway providing fast, offline access to Lakehouse tables and ML models."""

    _instance: Optional[PlatformDataGateway] = None

    def __init__(self):
        self.con = duckdb.connect(":memory:")
        self._register_lakehouse_views()

        # In-memory cached tables
        self.df_movies: pd.DataFrame = pd.DataFrame()
        self.df_financials: pd.DataFrame = pd.DataFrame()
        self.df_benchmarks: pd.DataFrame = pd.DataFrame()
        self.df_franchises: pd.DataFrame = pd.DataFrame()
        self.df_prestige: pd.DataFrame = pd.DataFrame()
        self.df_tags: pd.DataFrame = pd.DataFrame()

        # P06 embeddings
        self.p06_embeddings: Optional[np.ndarray] = None
        self.p06_corpus: pd.DataFrame = pd.DataFrame()
        self.p06_key_to_row: Dict[int, int] = {}
        self.p06_row_to_key: Dict[int, int] = {}

        # Lookups
        self.title_to_keys: Dict[str, List[int]] = {}
        self.movie_meta: Dict[int, Dict[str, Any]] = {}

        # Engine models
        self.box_office_model: Any = None
        self.box_office_explainer: Optional[shap.TreeExplainer] = None
        self.p09_api: Any = None

        self._load_core_catalogs()
        self._load_p05_artifacts()
        self._load_p06_artifacts()
        self._init_box_office_simulator()
        self._init_recommender_bridge()

    @property
    def movies_df(self) -> pd.DataFrame:
        """Alias for df_movies."""
        return self.df_movies

    @property
    def franchise_df(self) -> pd.DataFrame:
        """Alias for df_franchises."""
        return self.df_franchises

    @property
    def benchmarks_df(self) -> pd.DataFrame:
        """Alias for df_benchmarks."""
        return self.df_benchmarks

    @property
    def prestige_df(self) -> pd.DataFrame:
        """Alias for df_prestige."""
        return self.df_prestige

    def query_top_grossing(self, limit: int = 50) -> pd.DataFrame:
        """Query top worldwide grossing films from Lakehouse views."""
        if not self.df_benchmarks.empty:
            return self.df_benchmarks.head(limit)
        return self.df_movies.sort_values(by="bayesian_rating", ascending=False).head(limit)

    @classmethod
    def get_instance(cls) -> PlatformDataGateway:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _register_lakehouse_views(self) -> None:
        """Register memory views directly pointing to Gold/Silver Parquet files."""
        tables_to_register = {
            "dim_movie": GOLD_DIR / "dim_movie.parquet",
            "fact_box_office_financials": GOLD_DIR / "fact_box_office_financials.parquet",
            "fact_movie_ratings": GOLD_DIR / "fact_movie_ratings.parquet",
            "dim_genre": GOLD_DIR / "dim_genre.parquet",
            "dim_franchise": GOLD_DIR / "dim_franchise.parquet",
            "bridge_movie_genre": GOLD_DIR / "bridge_movie_genre.parquet",
            "silver_wikipedia_benchmarks": SILVER_DIR / "silver_wikipedia_benchmarks.parquet",
            "silver_franchise_movie": SILVER_DIR / "silver_franchise_movie.parquet",
        }

        for view_name, p_path in tables_to_register.items():
            if p_path.exists():
                self.con.execute(f"CREATE OR REPLACE VIEW {view_name} AS SELECT * FROM read_parquet('{p_path.as_posix()}')")

    def _load_core_catalogs(self) -> None:
        """Load and index Gold and Silver metadata tables in memory."""
        # 1. dim_movie
        movie_file = GOLD_DIR / "dim_movie.parquet"
        if movie_file.exists():
            self.df_movies = pd.read_parquet(
                movie_file,
                columns=[
                    "movie_key", "title", "release_year", "collection_name",
                    "poster_path", "tagline", "overview", "movielens_movie_id", "catalog_source"
                ]
            )

        # 2. bridge_movie_genre + dim_genre
        genres_by_movie: Dict[int, Set[str]] = {}
        bridge_g = GOLD_DIR / "bridge_movie_genre.parquet"
        dim_g = GOLD_DIR / "dim_genre.parquet"
        if bridge_g.exists() and dim_g.exists():
            gdf = self.con.execute("""
                SELECT b.movie_key, g.genre_name
                FROM bridge_movie_genre b
                JOIN dim_genre g ON b.genre_key = g.genre_key
            """).df()
            for _, r in gdf.iterrows():
                genres_by_movie.setdefault(int(r["movie_key"]), set()).add(str(r["genre_name"]).strip())

        # 3. P06 directors & cast if available
        director_by_movie: Dict[int, str] = {}
        cast_by_movie: Dict[int, List[str]] = {}
        p06_corpus_file = P06_ARTIFACTS / "movie_corpus.parquet"
        if p06_corpus_file.exists():
            c_df = pd.read_parquet(p06_corpus_file, columns=["movie_key", "directors", "top_cast"])
            for _, r in c_df.iterrows():
                mk = int(r["movie_key"])
                if r["directors"]:
                    dirs = [d.strip() for d in str(r["directors"]).split(",") if d.strip()]
                    if dirs:
                        director_by_movie[mk] = dirs[0]
                if r["top_cast"]:
                    casts = [c.strip() for c in str(r["top_cast"]).split(",") if c.strip()]
                    cast_by_movie[mk] = casts[:5]

        # 4. Bayesian ratings
        ratings_summary: Dict[int, Tuple[float, int]] = {}
        fact_ratings = GOLD_DIR / "fact_movie_ratings.parquet"
        if fact_ratings.exists():
            r_df = self.con.execute("""
                SELECT movie_key, AVG(rating) AS mean_r, COUNT(*) AS count_r
                FROM fact_movie_ratings
                WHERE movie_key IS NOT NULL AND rating IS NOT NULL
                GROUP BY movie_key
                HAVING COUNT(*) >= 5
            """).df()
            C, m = 3.53, 100.0
            for _, r in r_df.iterrows():
                mk = int(r["movie_key"])
                v = float(r["count_r"])
                R = float(r["mean_r"])
                bayesian = (v / (v + m)) * R + (m / (v + m)) * C
                ratings_summary[mk] = (float(bayesian), int(v))

        # Build movie_meta dictionary and title index
        for _, r in self.df_movies.iterrows():
            mk = int(r["movie_key"])
            title = str(r["title"] or "").strip()
            yr = int(r["release_year"]) if pd.notnull(r["release_year"]) else None
            poster = str(r["poster_path"] or "") if pd.notnull(r["poster_path"]) else ""
            b_rating, b_count = ratings_summary.get(mk, (3.53, 0))

            meta = {
                "movie_key": mk,
                "title": title,
                "release_year": yr,
                "collection_name": str(r["collection_name"] or "").strip(),
                "poster_path": poster,
                "overview": str(r["overview"] or ""),
                "tagline": str(r["tagline"] or ""),
                "genres": genres_by_movie.get(mk, set()),
                "director": director_by_movie.get(mk, "Unknown"),
                "top_cast": cast_by_movie.get(mk, []),
                "bayesian_rating": b_rating,
                "rating_count": b_count,
            }
            self.movie_meta[mk] = meta

            clean_t = title.lower()
            self.title_to_keys.setdefault(clean_t, []).append(mk)
            if yr:
                self.title_to_keys.setdefault(f"{clean_t} ({yr})", []).append(mk)

        # 5. fact_box_office_financials
        fin_file = GOLD_DIR / "fact_box_office_financials.parquet"
        if fin_file.exists():
            self.df_financials = pd.read_parquet(fin_file)

        # 6. Wikipedia Benchmarks & Franchise
        bench_file = SILVER_DIR / "silver_wikipedia_benchmarks.parquet"
        if bench_file.exists():
            self.df_benchmarks = pd.read_parquet(bench_file)

        fran_file = SILVER_DIR / "silver_franchise_movie.parquet"
        if fran_file.exists():
            self.df_franchises = pd.read_parquet(fran_file)

    def _load_p05_artifacts(self) -> None:
        """Unzip and load P05 deliveries: Prestige, Canonical tags, BERTopic."""
        target_p05 = P05_CACHE_DIR / "p05-release-01"
        if not target_p05.exists() and P05_ZIP.exists():
            P05_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(P05_ZIP, "r") as archive:
                archive.extractall(P05_CACHE_DIR)

        if target_p05.exists():
            prestige_file = target_p05 / "prestige" / "movie_prestige.parquet"
            if prestige_file.exists():
                self.df_prestige = pd.read_parquet(prestige_file)

            tags_file = target_p05 / "tags" / "canonical_tags.parquet"
            if tags_file.exists():
                self.df_tags = pd.read_parquet(tags_file)

    def _load_p06_artifacts(self) -> None:
        """Load P06 Sentence-BERT corpus and matrix."""
        p06_corpus_f = P06_ARTIFACTS / "movie_corpus.parquet"
        p06_emb_f = P06_ARTIFACTS / "movie_embeddings.npy"

        if p06_corpus_f.exists() and p06_emb_f.exists():
            self.p06_corpus = pd.read_parquet(p06_corpus_f)
            self.p06_embeddings = np.load(p06_emb_f, allow_pickle=False)
            for idx, r in self.p06_corpus.iterrows():
                mk = int(r["movie_key"])
                self.p06_key_to_row[mk] = idx
                self.p06_row_to_key[idx] = mk

    def _init_box_office_simulator(self) -> None:
        """Load the published P04 model once; never train a substitute on web startup."""
        self.box_office_predictor = None
        self.box_office_error = None
        self.box_office_model = None
        self.box_office_explainer = None
        self._p04_profiles = {}
        self._p04_explainers = {}
        try:
            predictor = import_module("src.04_box_office_prediction.predictor").BoxOfficePredictor()
            tree, _, _ = predictor.get_tree_explainer_bundle(task="revenue")
            self.box_office_explainer = shap.TreeExplainer(tree)
            self.box_office_model = tree
            self.box_office_predictor = predictor
            self._p04_profiles["complete"] = predictor
            self._p04_explainers["complete"] = self.box_office_explainer
        except Exception as exc:
            # Other subsystems remain usable; simulator displays the actual load failure.
            self.box_office_error = f"{type(exc).__name__}: {exc}"

    def _init_recommender_bridge(self) -> None:
        """Connect to P09 API if available."""
        try:
            api_mod = import_module("src.09_hybrid_recommender.api")
            self.p09_api = api_mod.HybridMovieRecommenderAPI.get_instance()
        except Exception:
            self.p09_api = None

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

    def get_box_office_catalog(self):
        """Lazily rebuild metadata inputs when a source snapshot changes."""
        data = import_module("src.04_box_office_prediction.data")
        config = import_module("src.04_box_office_prediction.config")
        config.resolve_inputs()
        sources = [config.P03_PATH, config.P02_RUN / "features/p04_candidate_features.parquet"]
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

    def get_box_office_actual_revenue(self, movie_key):
        """Display-only lookup, deliberately separate from catalog feature preparation."""
        config = import_module("src.04_box_office_prediction.config")
        rows = pd.read_parquet(config.ensure_p03_path(), columns=["revenue"],
                               filters=[("movie_key", "==", int(movie_key))])
        if len(rows) != 1 or pd.isna(rows.revenue.iloc[0]) or rows.revenue.iloc[0] <= 0:
            return None
        return float(rows.revenue.iloc[0])

    def get_box_office_predictor(self, profile="complete"):
        if self.box_office_predictor is None:
            raise RuntimeError(f"Không nạp được model P04: {self.box_office_error}")
        if profile not in self._p04_profiles:
            self._p04_profiles[profile] = self.box_office_predictor.for_input_profile(profile)
        return self._p04_profiles[profile]

    def simulate_box_office_record(self, movie, *, input_profile="complete"):
        """Shared inference path for catalog records and manually entered metadata."""
        predictor = self.get_box_office_predictor(input_profile)
        # The P04 raw contract rejects revenue, ROI, votes and other target fields.
        response = predictor.predict_one_raw(movie)
        prediction = response["prediction"]
        features = predictor.prepare_raw_features(movie)
        tree, matrix, names = predictor.get_tree_explainer_bundle(task="revenue", features=features)
        if input_profile not in self._p04_explainers:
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


def get_gateway() -> PlatformDataGateway:
    """Return singleton instance of PlatformDataGateway."""
    if PlatformDataGateway._instance is None:
        PlatformDataGateway._instance = PlatformDataGateway()
    return PlatformDataGateway._instance
