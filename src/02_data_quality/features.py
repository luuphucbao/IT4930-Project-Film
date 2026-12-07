# ==============================================================================
# Phân hệ  : P02 — Data Quality, Governance & Feature Store
# Tệp      : src/02_data_quality/features.py
# Phụ trách: Nguyễn Tất Lê Huy (20235109)
# Mô tả    : Xây dựng kho đặc trưng phim ngoại tuyến (Feature Store v1.1.0) theo
#            độ hạt phim, kiểm soát tính toàn vẹn khóa, xuất danh mục đặc trưng,
#            kiểm toán thời gian và tách riêng 11 đặc trưng ứng viên P04.
# ==============================================================================

"""Movie-grain snapshot features; historical availability is deliberately denied.

The supplied connection owns immutable Silver/Gold views. Only TEMP tables are
created there. The delivered DuckDB contains a physical table, not source views.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import duckdb


# Chuẩn hóa tên phim theo NFKC, chuyển chữ thường, bỏ hậu tố năm phát hành và
# giữ lại ký tự chữ-số để đối khớp nghiêm ngặt liên nguồn.
def normalize_title(value: str | None) -> str | None:
    if value is None:
        return None
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"\s*\(\d{4}\)\s*$", "", value)
    return "".join(ch for ch in value if ch.isalnum()) or None


# Proposal order is retained, including the explicitly unavailable as-of feature.
SPECS = [
    ("budget_log1p", "ln(1+positive finite canonical budget): Silver TMDB first, strictly matched unique Kaggle fallback", "silver_movie.tmdb_id,budget;silver_kaggle_movie.tmdb_id,name,year,budget;dim_movie.movie_key,title,original_title,release_year", "C", "log USD"),
    ("runtime_minutes", "positive runtime", "dim_movie.runtime", "C", "minutes"),
    ("release_year", "Gold release_year (archive is year precision)", "dim_movie.release_year", "C", "year"),
    ("release_month", "month(exact release_date); archive NULL", "dim_movie.release_date,catalog_source", "C", "month"),
    ("release_month_sin", "sin(2*pi*(month-1)/12)", "dim_movie.release_date,catalog_source", "C", "unitless"),
    ("release_month_cos", "cos(2*pi*(month-1)/12)", "dim_movie.release_date,catalog_source", "C", "unitless"),
    ("is_summer_release", "exact month in 5,6,7,8", "dim_movie.release_date,catalog_source", "C", "boolean"),
    ("original_language", "observed Gold language; archive default excluded", "dim_movie.original_language,catalog_source", "C", "ISO language"),
    ("genre_count", "count distinct genre_key per covered film", "bridge_movie_genre.movie_key,genre_key", "C", "genres"),
    ("genre_signature", "sorted distinct genre names joined by |", "bridge_movie_genre.genre_key;dim_genre.genre_name", "C", "set text"),
    ("cast_count", "count distinct cast person", "bridge_movie_person.credit_type,person_key", "C", "people"),
    ("director_count", "count distinct crew Director person", "bridge_movie_person.credit_type,job,person_key", "C", "people"),
    ("lead_cast_count", "distinct cast with order between 0 and 4", "bridge_movie_person.credit_order,person_key", "C", "people"),
    ("has_collection", "collection_id is not null for observed TMDB cohort", "dim_movie.collection_id,catalog_source", "C", "boolean"),
    ("franchise_membership_count", "distinct Silver franchise_name with year and normalized title/original_title agreement and unique source identity", "silver_franchise_movie.franchise_name,tmdb_id,release_year,title_source;dim_movie.release_year,title,original_title", "C", "franchises"),
    ("rating_count_snapshot", "count canonical Gold rating events; zero for observed MovieLens ID", "fact_movie_ratings.movie_key,rating;dim_movie.movielens_movie_id", "S", "events"),
    ("rating_mean_snapshot", "average canonical Gold rating", "fact_movie_ratings.movie_key,rating", "S", "0.5-5 rating"),
    ("rating_stddev_snapshot", "STDDEV_SAMP; n<2 NULL", "fact_movie_ratings.movie_key,rating", "S", "rating"),
    ("rating_bayesian_snapshot", "(sum+20*global canonical Gold mean)/(n+20), n>0", "fact_movie_ratings.movie_key,rating", "S", "rating"),
    ("star_power_snapshot", "mean person mean ln(1+positive finite canonical revenue) over other distinct films for top-5 cast; Silver TMDB first, strict unique Kaggle fallback", "bridge_movie_person.movie_key,person_key,credit_type,credit_order;silver_movie.tmdb_id,revenue;silver_kaggle_movie.tmdb_id,name,year,gross;dim_movie.movie_key,title,original_title,release_year", "S", "log USD"),
    ("director_power_snapshot", "mean person mean ln(1+positive finite canonical revenue) over other distinct films for directors; Silver TMDB first, strict unique Kaggle fallback", "bridge_movie_person.movie_key,person_key,credit_type,job;silver_movie.tmdb_id,revenue;silver_kaggle_movie.tmdb_id,name,year,gross;dim_movie.movie_key,title,original_title,release_year", "S", "log USD"),
    ("franchise_gross_snapshot_log1p", "mean ln(1+positive franchise total) across validated memberships", "silver_franchise.total_worldwide_gross_usd,franchise_name;silver_franchise_movie", "S", "log USD"),
    ("franchise_prior_film_count", "distinct other validated member movies with exact release_date < target date", "silver_franchise_movie.franchise_name,tmdb_id,title_source,release_year;dim_movie.movie_key,title,original_title,release_year,release_date,catalog_source", "H", "films"),
    ("franchise_momentum_asof", "NOT_AVAILABLE: no gross observation time or precise source member dates", "silver_franchise_movie.worldwide_gross_usd,release_year", "H", "relative change"),
    ("spoken_language_count", "count distinct nonempty language_code", "silver_movie_language.tmdb_id,language_code", "C", "languages"),
    ("production_country_count", "count distinct nonempty country_code", "silver_movie_country.tmdb_id,country_code", "C", "countries"),
    ("director_prior_film_count", "mean directors' distinct film counts with exact date < target date", "bridge_movie_person.movie_key,person_key,credit_type,job;dim_movie.movie_key,release_date,catalog_source", "H", "films"),
    ("lead_cast_prior_film_count_mean", "mean top-5 cast's distinct film counts with exact date < target date", "bridge_movie_person.movie_key,person_key,credit_type,credit_order;dim_movie.movie_key,release_date,catalog_source", "H", "films"),
    ("oscar_prestige_snapshot", "awards_count+0.25*nominations_count; both known; exact year/normalized title mapping; conflicting records excluded", "silver_wikipedia_benchmarks.benchmark_type,awards_count,nominations_count,tmdb_id,title_source,release_year;dim_movie.title,original_title,release_year", "S", "weighted awards"),
    ("competition_density_snapshot", "other exact-date films in same release year-month", "dim_movie.release_date,catalog_source", "S", "films"),
    ("budget_per_minute", "positive finite canonical budget/positive runtime; Silver TMDB first, strict unique Kaggle fallback", "silver_movie.tmdb_id,budget;silver_kaggle_movie.tmdb_id,name,year,budget;dim_movie.movie_key,title,original_title,release_year,runtime", "C", "USD/minute"),
    ("franchise_momentum_snapshot", "mean CURRENT franchise metric across trusted film memberships: (last3 mean gross-prior3 mean gross)/prior3 mean; >=6 unique source title/year films, excluding gross conflicts; year DESC, source rank DESC, normalized title ASC ties", "silver_franchise_movie.franchise_name,title_source,release_year,movie_rank_in_franchise,worldwide_gross_usd", "S", "relative change"),
]

P04_CANDIDATE_FEATURES = [
    "budget_log1p", "runtime_minutes", "release_month_sin", "release_month_cos",
    "is_summer_release", "genre_count", "cast_count", "director_count",
    "lead_cast_count", "competition_density_snapshot", "budget_per_minute",
]


# Trả về danh sách điều kiện kiểm chứng thời gian và độ phủ cần đáp ứng trước
# khi một đặc trưng ứng viên P04 có thể được xem xét phê duyệt dự báo.
def _candidate_conditions(name):
    conditions = [
        "Historical field values and revisions must be observed on or before the prediction cutoff; snapshot values alone are unverified.",
        "Validate canonical movie/source mapping; preserve unknown NULL values and assess coverage before fitting.",
        "Split train/validation/test by time before fitting imputers, encoders, scalers or statistics; keep outcomes and targets separate.",
    ]
    if name in {"release_month_sin", "release_month_cos", "is_summer_release", "competition_density_snapshot"}:
        conditions.append("Require an exact release date and the schedule version known before cutoff; archive year-only dates remain NULL.")
    if name == "competition_density_snapshot":
        conditions.append("WARNING: current cohort release-month density is retrospective; announced schedule history is missing, so prospective competition is not certified.")
    if name in {"cast_count", "director_count", "lead_cast_count", "genre_count"}:
        conditions.append("Require dated credits/genre observations before cutoff; missing bridge coverage is NULL, not observed zero.")
    if name == "lead_cast_count":
        conditions.append("Top-five orders 0..4 must themselves be known before cutoff; missing credit order is not zero.")
    if name in {"budget_log1p", "budget_per_minute"}:
        conditions.append("Require a positive finite budget revision known before cutoff, using Silver TMDB priority or strictly title/year-validated unique Kaggle mapping.")
    if name in {"runtime_minutes", "budget_per_minute"}:
        conditions.append("Require positive runtime known before cutoff; final theatrical runtime may differ from the earlier announced value.")
    return conditions


# [P02-FEATURE-STORE] Đóng gói Feature Store v1.1.0 (29 đặc trưng), tách riêng 11 đặc trưng tiền phát hành chống rò rỉ cho P04
class CinematicFeatureStore:
    """Build snapshot features in ``output_dir/features`` with fail-closed keys."""

    # Khởi tạo bộ xây dựng kho đặc trưng với kết nối DuckDB, thư mục xuất, mã
    # ảnh chụp nguồn, phiên bản đặc trưng và dấu thời gian tính toán UTC.
    def __init__(self, connection, output_dir: Path, snapshot_id: str,
                 feature_version: str = "1.1.0", computed_at_utc: str | None = None):
        self.connection = connection
        self.output_dir = Path(output_dir) / "features"
        self.snapshot_id = snapshot_id
        self.feature_version = feature_version
        self.computed_at_utc = computed_at_utc or datetime.now(timezone.utc).isoformat()

    # Thực thi câu lệnh SQL đếm và trả về kết quả kiểu số nguyên.
    def _count(self, sql):
        return int(self.connection.execute(sql).fetchone()[0])

    # Kiểm tra cột khóa của bảng không chứa NULL và không bị trùng lặp; ném lỗi
    # ngay nếu vi phạm để ngăn chặn phình dòng khi nối bảng.
    def _assert_unique(self, table, key):
        if self._count(f"SELECT count(*) FROM {table} WHERE {key} IS NULL") or self._count(
            f"SELECT count(*) FROM (SELECT {key} FROM {table} GROUP BY {key} HAVING count(*)>1)"
        ):
            raise ValueError(f"Critical non-null unique key violated: {table}.{key}")

    # Kiểm định toàn vẹn đầu vào, thực thi SQL tổng hợp đặc trưng phim, xuất
    # Parquet/DuckDB cùng danh mục đặc trưng, kiểm toán thời gian và tệp ứng viên P04.
    def build(self) -> dict:
        c = self.connection
        try:
            c.remove_function("p02_normalize_title")
        except duckdb.InvalidInputException:
            pass
        c.create_function("p02_normalize_title", normalize_title, ["VARCHAR"], "VARCHAR", null_handling="special")
        self._assert_unique("dim_movie", "movie_key")
        self._assert_unique("silver_movie", "tmdb_id")
        self._assert_unique("fact_box_office_financials", "movie_key")
        self._assert_unique("silver_franchise", "franchise_name")
        self._assert_unique("dim_genre", "genre_key")
        if self._count("SELECT count(*) FROM fact_box_office_financials WHERE (budget IS NOT NULL AND NOT isfinite(budget)) OR (revenue IS NOT NULL AND NOT isfinite(revenue))"):
            raise ValueError("Nonfinite Gold budget/revenue; feature build rejected")
        if self._count("SELECT count(*) FROM fact_movie_ratings r LEFT JOIN dim_movie m USING(movie_key) WHERE (r.movie_key IS NOT NULL AND m.movie_key IS NULL) OR r.rating IS NULL OR NOT isfinite(r.rating) OR r.rating<0.5 OR r.rating>5 OR r.rating*2<>floor(r.rating*2)"):
            raise ValueError("Invalid Gold canonical rating domain or movie key")
        if self._count("SELECT count(*) FROM fact_movie_ratings r JOIN dim_movie m USING(movielens_movie_id) WHERE r.movie_key IS NULL"):
            raise ValueError("Unresolved Gold rating has an existing MovieLens movie identity; resolve explicitly before asserting zero")
        rating_identity_conflicts = self._count("SELECT count(*) FROM fact_movie_ratings r JOIN dim_movie m USING(movielens_movie_id) WHERE r.movie_key IS NOT NULL AND r.movie_key<>m.movie_key")
        if rating_identity_conflicts:
            raise ValueError(f"Gold rating movie_key contradicts MovieLens movie identity: {rating_identity_conflicts} events")
        silver_rating_count = self._count("SELECT count(*) FROM silver_ratings")
        gold_rating_count = self._count("SELECT count(*) FROM fact_movie_ratings")
        if silver_rating_count != gold_rating_count:
            raise ValueError("Silver/Gold rating event counts do not reconcile")
        if self._count("SELECT count(*) FROM silver_movie s LEFT JOIN dim_movie m ON s.tmdb_id=m.movie_key WHERE m.movie_key IS NULL OR m.catalog_source <> 'tmdb_2026'"):
            raise ValueError("Canonical Silver TMDB-to-Gold identity mapping is incomplete")
        base_count = self._count("SELECT count(*) FROM dim_movie")
        diagnostics = {
            "finance_policy": "Gold finance key/domain structurally checked. Actual feature money is positive finite Silver TMDB first, then strictly Gold year/title-matched unique Kaggle fallback; uncertain mappings stay NULL.",
            "canonical_mapping": "P01 Gold movie_key equals TMDB ID; every Silver movie checked against tmdb_2026 cohort; archives retain P01 identity.",
            "orphan_credit_rows": self._count("SELECT count(*) FROM bridge_movie_person p LEFT JOIN dim_movie m USING(movie_key) WHERE m.movie_key IS NULL"),
            "orphan_credit_movies": self._count("SELECT count(DISTINCT p.movie_key) FROM bridge_movie_person p LEFT JOIN dim_movie m USING(movie_key) WHERE m.movie_key IS NULL"),
            "unmapped_rating_rows": self._count("SELECT count(*) FROM silver_ratings r LEFT JOIN dim_movie m ON r.tmdb_id=m.movie_key WHERE m.movie_key IS NULL"),
            "unmapped_franchise_rows": self._count("SELECT count(*) FROM silver_franchise_movie s LEFT JOIN dim_movie m ON s.tmdb_id=m.movie_key WHERE m.movie_key IS NULL"),
            "franchise_year_mismatch_rows": self._count("SELECT count(*) FROM silver_franchise_movie s JOIN dim_movie m ON s.tmdb_id=m.movie_key WHERE s.release_year IS DISTINCT FROM m.release_year"),
            "franchise_identity_conflicts": self._count("SELECT count(*) FROM (SELECT franchise_name,tmdb_id FROM silver_franchise_movie WHERE tmdb_id IS NOT NULL GROUP BY 1,2 HAVING count(DISTINCT (title_source,release_year,worldwide_gross_usd))>1)"),
            "oscar_conflict_movies": self._count("SELECT count(*) FROM (SELECT tmdb_id FROM silver_wikipedia_benchmarks WHERE lower(benchmark_type)='oscars' AND tmdb_id IS NOT NULL GROUP BY 1 HAVING count(DISTINCT (awards_count,nominations_count))>1)"),
        }
        sql_path = Path(__file__).parent / "sql" / "movie_features_snapshot.sql"
        c.execute(sql_path.read_text(encoding="utf-8"))
        if self._count("SELECT count(*) FROM _p02_franchise_members WHERE movie_key IS NULL OR franchise_name IS NULL") or self._count("SELECT count(*) FROM (SELECT movie_key,franchise_name FROM _p02_franchise_members GROUP BY 1,2 HAVING count(*)>1)"):
            raise ValueError("Trusted franchise membership requires unique non-null movie/franchise pairs")
        c.execute("CREATE OR REPLACE TEMP TABLE _p02_franchise_members_output AS SELECT movie_key,franchise_name,?::VARCHAR AS source_snapshot_id,?::VARCHAR AS feature_version FROM _p02_franchise_members", [self.snapshot_id, self.feature_version])
        self._assert_unique("_p02_finance", "movie_key")
        self._assert_unique("_p02_trusted_kaggle", "tmdb_id")
        diagnostics.update({
            "silver_rating_event_count": silver_rating_count,
            "gold_rating_event_count": gold_rating_count,
            "aggregated_rating_event_count": self._count("SELECT coalesce(sum(rating_count_snapshot),0) FROM _p02_ratings"),
            "excluded_gold_rating_events": self._count("SELECT count(*) FROM fact_movie_ratings WHERE movie_key IS NULL"),
            "gold_rating_identity_conflicts": rating_identity_conflicts,
            "ratings_mapping_policy": "Aggregate nonnull Gold canonical movie_key; Silver missing TMDB is a source diagnostic. Gold NULL keys with no dim_movie MovieLens match are unresolved and excluded; existing MovieLens identities fail for explicit resolution.",
            "franchise_trust_policy": "Exact source year plus NFKC/casefold/alphanumeric title agreement with Gold title/original_title; ambiguous source identity per franchise/movie excluded; no fuzzy match or Gold franchise_key.",
            "franchise_trusted_memberships": self._count("SELECT count(*) FROM _p02_franchise_members"),
            "franchise_trusted_movies": self._count("SELECT count(DISTINCT movie_key) FROM _p02_franchise_members"),
            "franchise_source_gross_conflicts": self._count("SELECT count(*) FROM _p02_franchise_source WHERE gross_values>1"),
            "franchise_title_or_year_rejected_rows": self._count("SELECT count(*) FROM silver_franchise_movie s JOIN dim_movie m ON s.tmdb_id=m.movie_key WHERE s.release_year IS DISTINCT FROM m.release_year OR coalesce(p02_normalize_title(s.title_source) IN(p02_normalize_title(m.title),p02_normalize_title(m.original_title)),false)=false"),
            "financial_orphan_rows": self._count("SELECT count(*) FROM fact_box_office_financials f LEFT JOIN dim_movie m USING(movie_key) WHERE m.movie_key IS NULL"),
            "trusted_kaggle_movies": self._count("SELECT count(*) FROM _p02_trusted_kaggle"),
            "kaggle_title_or_year_rejected_rows": self._count("SELECT count(*) FROM silver_kaggle_movie s JOIN dim_movie m ON s.tmdb_id=m.movie_key WHERE s.year IS DISTINCT FROM m.release_year OR coalesce(p02_normalize_title(s.name) IN(p02_normalize_title(m.title),p02_normalize_title(m.original_title)),false)=false"),
            "canonical_budget_movies": self._count("SELECT count(budget) FROM _p02_finance"),
            "canonical_revenue_movies": self._count("SELECT count(revenue) FROM _p02_finance"),
            "oscar_title_or_year_rejected_rows": self._count("SELECT count(*) FROM silver_wikipedia_benchmarks s JOIN dim_movie m ON s.tmdb_id=m.movie_key WHERE lower(s.benchmark_type)='oscars' AND (s.release_year IS DISTINCT FROM m.release_year OR coalesce(p02_normalize_title(s.title_source) IN(p02_normalize_title(m.title),p02_normalize_title(m.original_title)),false)=false)"),
        })
        if diagnostics["aggregated_rating_event_count"] + diagnostics["excluded_gold_rating_events"] != gold_rating_count:
            raise ValueError("Canonical rating aggregation lost or multiplied events")
        self._assert_unique("_p02_feature_mart", "movie_key")
        actual_count = self._count("SELECT count(*) FROM _p02_feature_mart")
        if actual_count != base_count:
            raise ValueError(f"Unexpected join fan-out: {actual_count} vs base {base_count}")
        c.execute("ALTER TABLE _p02_feature_mart ADD COLUMN source_snapshot_id VARCHAR")
        c.execute("ALTER TABLE _p02_feature_mart ADD COLUMN feature_version VARCHAR")
        c.execute("ALTER TABLE _p02_feature_mart ADD COLUMN computed_at_utc VARCHAR")
        c.execute("UPDATE _p02_feature_mart SET source_snapshot_id=?,feature_version=?,computed_at_utc=?",
                  [self.snapshot_id, self.feature_version, self.computed_at_utc])
        schema = dict((r[0], r[1]) for r in c.execute("DESCRIBE _p02_feature_mart").fetchall())
        numeric_columns = [name for name, dtype in schema.items() if any(token in dtype for token in ("INT", "DOUBLE", "FLOAT", "DECIMAL"))]
        if numeric_columns and self._count("SELECT count(*) FROM _p02_feature_mart WHERE " + " OR ".join(f'NOT isfinite("{name}")' for name in numeric_columns)):
            raise ValueError("Feature output contains nonfinite numeric values")
        entries = []
        for name, formula, source, temporal, unit in SPECS:
            implemented = name in schema
            non_null = self._count(f'SELECT count("{name}") FROM _p02_feature_mart') if implemented else 0
            entries.append({
                "name": name, "dtype": schema.get(name, "DOUBLE"), "unit": unit,
                "grain": "one movie per source snapshot", "description": formula,
                "formula": formula, "source_tables": sorted({s.split('.')[0] for s in source.split(';')}),
                "source_columns": source, "lineage": source,
                "join_policy": "canonical TMDB identity; movie-grain independent aggregates; franchise name with exact year/title validation; never Gold franchise_key",
                "null_policy": "Unknown/uncovered remains NULL; positive-only finance; count zero only with observed group or MovieLens coverage; sample std n<2 NULL",
                "coverage_fields": ["catalog_source", "date_precision", "language_availability", "credits_covered", "genres_covered", "finance_covered", "franchise_covered", "ratings_covered"],
                "temporal_class": temporal,
                "point_in_time_confidence": "RECONSTRUCTED_EVENT_HISTORY" if temporal == "H" and implemented else "SNAPSHOT_ONLY" if temporal == "S" else "UNKNOWN",
                "availability_status": "SNAPSHOT_AVAILABLE" if implemented and non_null else "NOT_AVAILABLE",
                "availability_evidence": "No field-level historical observation timestamps. Release event history is reconstructed; snapshot ingest is not availability evidence.",
                "p04_approved": False, "allowed_consumers": ["P03", "P08", "P09 snapshot display only", "P10"] if implemented else [],
                "p04_candidate": name in P04_CANDIDATE_FEATURES,
                "p04_candidate_status": "CANDIDATE_UNVERIFIED" if name in P04_CANDIDATE_FEATURES else "NOT_CANDIDATE",
                "p04_candidate_conditions": _candidate_conditions(name) if name in P04_CANDIDATE_FEATURES else [],
                "feature_version": self.feature_version, "implemented": implemented,
                "non_null_count": non_null, "row_count": actual_count,
                "coverage": non_null / actual_count if actual_count else 0,
                "counts_toward_meaningful_minimum": implemented and non_null > 0 and name not in {"has_collection", "is_summer_release"},
            })
        available = sum(e["counts_toward_meaningful_minimum"] for e in entries)
        candidate_columns = ["movie_key", "source_snapshot_id", "feature_version"] + P04_CANDIDATE_FEATURES
        c.execute("CREATE OR REPLACE TEMP TABLE _p02_p04_candidates AS SELECT " + ",".join(candidate_columns) + " FROM _p02_feature_mart")
        candidate_allowlist = {
            "source_snapshot_id": self.snapshot_id, "feature_version": self.feature_version,
            "computed_at_utc": self.computed_at_utc, "status": "CANDIDATE_UNVERIFIED",
            "predictive_status": "NOT_AVAILABLE", "p04_approved": False,
            "approved_p04_features": [], "approved_p04_allowlist": [],
            "candidate_features": P04_CANDIDATE_FEATURES,
            "columns": candidate_columns, "row_count": actual_count,
            "data_path": "features/p04_candidate_features.parquet",
            "grain": "one movie per source snapshot; retrospective candidate values",
            "permitted_scenarios": ["retrospective exploration with disclosed coverage and availability limitations"],
            "prospective_use": "Not certified for pre-release prediction. Validate historical field observations, source mappings, release schedule revisions and cutoff-safe transformations before approval.",
            "excluded_outcome_lineage": ["revenue", "profit", "roi", "ratings", "awards", "star_power_snapshot", "director_power_snapshot", "franchise_gross_snapshot_log1p", "franchise_momentum_snapshot"],
            "features": [{"name": name, "status": "CANDIDATE_UNVERIFIED", "p04_approved": False,
                          "conditions": _candidate_conditions(name),
                          "non_null_count": next(e["non_null_count"] for e in entries if e["name"] == name)} for name in P04_CANDIDATE_FEATURES],
            "studio_simulator_power_policy": "Star/Director Power may support descriptive StudioSimulator scenarios only with support/coverage disclosure; snapshot association is noncausal and implies no R2 or forecast gain. These outcome-derived features are excluded from the candidate set.",
        }
        catalog = {"feature_version": self.feature_version, "snapshot_id": self.snapshot_id,
                   "computed_at_utc": self.computed_at_utc, "mode": "snapshot",
                   "parameters": {"rating_prior_strength": 20, "oscar_nomination_lambda": .25, "lead_cast_orders": [0, 4], "momentum_window": 3},
                   "proposal_count": 32, "implemented_count": sum(e["implemented"] for e in entries),
                   "actual_feature_count": available, "features": entries}
        catalog["support_outputs"] = [{
            "name": "trusted_franchise_membership", "path": "features/trusted_franchise_membership.parquet",
            "grain": "one movie_key/franchise_name pair per snapshot",
            "key": ["source_snapshot_id", "feature_version", "movie_key", "franchise_name"],
            "columns": ["movie_key", "franchise_name", "source_snapshot_id", "feature_version"],
            "row_count": diagnostics["franchise_trusted_memberships"],
            "trust_policy": diagnostics["franchise_trust_policy"],
            "availability_status": "SNAPSHOT_AVAILABLE", "p04_approved": False,
        }]
        audit = {"snapshot_id": self.snapshot_id, "feature_version": self.feature_version,
                 "mode": "snapshot", "asof_status": "NOT_AVAILABLE",
                 "asof_reason": "Missing historical source observation timestamps; franchise members supply years, not exact release or gross availability dates.",
                 "approved_p04_allowlist": [],
                 "approved_p04_features": [], "predictive_status": "NOT_AVAILABLE",
                 "candidate_p04_features": P04_CANDIDATE_FEATURES,
                 "candidate_status": "CANDIDATE_UNVERIFIED",
                 "candidate_allowlist_path": "features/p04_candidate_allowlist.json",
                 "candidate_data_path": "features/p04_candidate_features.parquet",
                 "reconstructed_history_features": [e["name"] for e in entries if e["temporal_class"] == "H" and e["implemented"]],
                 "denied_features": [e["name"] for e in entries],
                 "direct_and_indirect_outcome_policy": "Rating, awards, final gross and power lineage blocked; budget/runtime candidates require availability proof. No targets exported.",
                 "computed_at_utc": self.computed_at_utc}
        # Refuse replacement so a failed rerun cannot damage a completed run.
        self.output_dir.mkdir(parents=True, exist_ok=True)
        paths = {"snapshot": self.output_dir / "movie_features_snapshot.parquet",
                 "catalog": self.output_dir / "feature_catalog.json",
                 "temporal_audit": self.output_dir / "temporal_audit.json",
                 "trusted_franchise_membership": self.output_dir / "trusted_franchise_membership.parquet",
                 "p04_candidate_allowlist": self.output_dir / "p04_candidate_allowlist.json",
                 "p04_candidate_features": self.output_dir / "p04_candidate_features.parquet",
                 "database": self.output_dir / "feature_store.duckdb"}
        if any(p.exists() for p in paths.values()):
            raise FileExistsError("Feature outputs already exist; use a fresh run staging directory")
        if available < 25:
            raise ValueError(f"Only {available} meaningful non-all-NULL features; minimum is 25")
        parquet = paths["snapshot"].resolve().as_posix().replace("'", "''")
        c.execute(f"COPY (SELECT * FROM _p02_feature_mart ORDER BY movie_key) TO '{parquet}' (FORMAT PARQUET)")
        membership_parquet = paths["trusted_franchise_membership"].resolve().as_posix().replace("'", "''")
        c.execute(f"COPY (SELECT * FROM _p02_franchise_members_output ORDER BY movie_key,franchise_name) TO '{membership_parquet}' (FORMAT PARQUET)")
        candidate_parquet = paths["p04_candidate_features"].resolve().as_posix().replace("'", "''")
        c.execute(f"COPY (SELECT * FROM _p02_p04_candidates ORDER BY movie_key) TO '{candidate_parquet}' (FORMAT PARQUET)")
        with duckdb.connect(str(paths["database"])) as out:
            out.execute("CREATE TABLE gold_feature_mart AS SELECT * FROM read_parquet(?)", [str(paths["snapshot"])])
            out.execute("CREATE TABLE trusted_franchise_membership AS SELECT * FROM read_parquet(?)", [str(paths["trusted_franchise_membership"])])
            out.execute("CREATE TABLE p04_candidate_features AS SELECT * FROM read_parquet(?)", [str(paths["p04_candidate_features"])])
            out.execute("CHECKPOINT")
        paths["catalog"].write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
        paths["temporal_audit"].write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        paths["p04_candidate_allowlist"].write_text(json.dumps(candidate_allowlist, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"status": "WARN", "actual_feature_count": available,
                "implemented_feature_count": catalog["implemented_count"], "catalog_coverage": entries,
                "row_count": actual_count, "output_paths": {k: str(Path('features') / p.name).replace('\\', '/') for k, p in paths.items()},
                "asof_status": "NOT_AVAILABLE", "diagnostics": diagnostics,
                "warnings": ["Snapshot features are not approved for P04; historical availability is unknown.",
                             "Unjoinable credits and invalid franchise mappings excluded from aggregates only; Gold ratings retain canonical fallback mappings; sources preserved."]}
