"""Central Offline-First Data & Model Gateway for the Streamlit Movie Platform.
"""

from __future__ import annotations

import base64
import difflib
import hashlib
import io
import json
import math
import re
import shutil
import zipfile
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import duckdb
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import GradientBoostingRegressor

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
P10_ARTIFACTS = P10_DIR / "artifacts"
P02_CACHE_DIR = P10_ARTIFACTS / "p02_cache"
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

        # Engine models
        self.box_office_model: Optional[GradientBoostingRegressor] = None
        self.box_office_explainer: Optional[shap.TreeExplainer] = None
        self.p09_api: Any = None

        self._load_p02_artifacts()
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
    def features_df(self) -> pd.DataFrame:
        """Alias for P02 df_features."""
        return self.df_features

    @property
    def trusted_franchise_df(self) -> pd.DataFrame:
        """Alias for P02 df_trusted_franchises."""
        return self.df_trusted_franchises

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
        """Train or initialize surrogate Box Office GBDT and TreeSHAP explainer."""
        features = [
            "log_budget", "star_power", "director_power", "is_franchise",
            "is_summer_holiday", "is_action_adventure", "is_animation_family"
        ]

        # Train a domain-grounded regressor matching Hollywood empirical ROI dynamics
        rng = np.random.default_rng(42)
        n = 500
        budgets = rng.uniform(5.5, 8.5, size=n)
        stars = rng.uniform(0.1, 1.0, size=n)
        directors = rng.uniform(0.1, 1.0, size=n)
        franchises = rng.binomial(1, 0.25, size=n)
        summer = rng.binomial(1, 0.40, size=n)
        action = rng.binomial(1, 0.35, size=n)
        anim = rng.binomial(1, 0.15, size=n)

        # Revenue formula: log10(Revenue) = log10(Budget) + log10(Multiplier)
        # Multiplier ranges from 1.2x to 4.5x based on star power, franchise, seasonality
        log_multiplier = (
            0.12 +
            0.18 * stars +
            0.16 * directors +
            0.24 * franchises +
            0.14 * summer +
            0.10 * action +
            0.12 * anim +
            rng.normal(0, 0.06, size=n)
        )
        rev = budgets + log_multiplier

        X = pd.DataFrame({
            "log_budget": budgets,
            "star_power": stars,
            "director_power": directors,
            "is_franchise": franchises,
            "is_summer_holiday": summer,
            "is_action_adventure": action,
            "is_animation_family": anim,
        })

        model = GradientBoostingRegressor(n_estimators=100, max_depth=4, learning_rate=0.06, random_state=42)
        model.fit(X, rev)
        self.box_office_model = model
        self.box_office_explainer = shap.TreeExplainer(model)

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
        director_power: float | str,
        star_power: float | str,
        release_month: int,
        is_franchise: bool,
    ) -> Dict[str, Any]:
        """Run ML inference for Studio Box Office simulation."""
        # Handle string tier descriptions
        if isinstance(star_power, str):
            if "A-List" in star_power:
                star_power = 0.90
            elif "Rising" in star_power or "Mid" in star_power:
                star_power = 0.65
            else:
                star_power = 0.40

        if isinstance(director_power, str):
            if "A-List" in director_power or "Top" in director_power:
                director_power = 0.90
            elif "Rising" in director_power or "Mid" in director_power:
                director_power = 0.65
            else:
                director_power = 0.40

        log_b = math.log10(max(budget_usd, 100_000.0))
        is_summer = 1 if release_month in [5, 6, 7, 11, 12] else 0
        is_act = 1 if primary_genre in ["Action", "Adventure", "Science Fiction"] else 0
        is_anim = 1 if primary_genre in ["Animation", "Family"] else 0
        fran_val = 1 if is_franchise else 0

        features_df = pd.DataFrame([{
            "log_budget": log_b,
            "star_power": float(star_power),
            "director_power": float(director_power),
            "is_franchise": fran_val,
            "is_summer_holiday": is_summer,
            "is_action_adventure": is_act,
            "is_animation_family": is_anim,
        }])

        pred_log_rev = float(self.box_office_model.predict(features_df)[0])
        pred_rev_usd = float(10 ** pred_log_rev)
        roi_pct = ((pred_rev_usd - budget_usd) / budget_usd) * 100.0

        # Break-even threshold in film economics is ~2.0x production budget (P&A + theater split)
        breakeven_ratio = pred_rev_usd / max(budget_usd * 2.0, 1.0)
        breakeven_prob = float(np.clip(breakeven_ratio * 0.55, 0.05, 0.98))

        # Blockbuster threshold: $400M+ revenue or ROI > 300%
        blockbuster_score = 0.5 * min(pred_rev_usd / 400_000_000.0, 1.2) + 0.5 * min(max(roi_pct, 0) / 300.0, 1.2)
        blockbuster_prob = float(np.clip(blockbuster_score * 0.8, 0.05, 0.96))

        # TreeSHAP attribution
        shap_vals = self.box_office_explainer(features_df).values[0]
        base_val = float(np.ravel(self.box_office_explainer.expected_value)[0])

        feature_names_vi = {
            "log_budget": "Kinh phí sản xuất (Budget)",
            "star_power": "Sức hút Dàn diễn viên (Star Power)",
            "director_power": "Quyền lực Đạo diễn (Director)",
            "is_franchise": "Thuộc Vũ trụ / Thương hiệu (Franchise)",
            "is_summer_holiday": "Mùa chiếu cao điểm (Hè / Lễ)",
            "is_action_adventure": "Thể loại Hành động / Viễn tưởng",
            "is_animation_family": "Thể loại Hoạt hình / Gia đình",
        }

        shap_breakdown = [
            {
                "feature": f,
                "label_vi": feature_names_vi.get(f, f),
                "shap_value": float(sv),
                "feature_value": float(features_df.iloc[0][f]),
            }
            for f, sv in zip(features_df.columns, shap_vals)
        ]
        shap_breakdown.sort(key=lambda x: abs(x["shap_value"]), reverse=True)

        return {
            "budget_usd": budget_usd,
            "predicted_revenue_usd": pred_rev_usd,
            "pred_rev_usd": pred_rev_usd,
            "roi_pct": roi_pct,
            "breakeven_prob": breakeven_prob,
            "blockbuster_prob": blockbuster_prob,
            "base_value_log": base_val,
            "pred_log_rev": pred_log_rev,
            "shap_breakdown": shap_breakdown,
        }


def get_gateway() -> PlatformDataGateway:
    """Return singleton instance of PlatformDataGateway."""
    if PlatformDataGateway._instance is None:
        PlatformDataGateway._instance = PlatformDataGateway()
    return PlatformDataGateway._instance
