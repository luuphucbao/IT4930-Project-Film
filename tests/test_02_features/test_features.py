"""Small, hand-calculated fixtures protecting aggregation and temporal semantics."""
import importlib.util
import json
import math
from pathlib import Path

import duckdb
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("p02_features", ROOT / "src/02_data_quality/features.py")
features = importlib.util.module_from_spec(spec)
spec.loader.exec_module(features)


@pytest.fixture
def connection():
    c = duckdb.connect()
    c.execute("""
    CREATE TABLE dim_movie(movie_key BIGINT,title VARCHAR,original_title VARCHAR,catalog_source VARCHAR,
      release_date DATE,release_year INTEGER,original_language VARCHAR,runtime BIGINT,
      collection_id BIGINT,movielens_movie_id BIGINT);
    INSERT INTO dim_movie SELECT i,'Film '||i,'Film '||i,'tmdb_2026',
      make_date(2000+i::INTEGER,6,1),2000+i,'en',100,1,i FROM range(1,9) t(i);
    INSERT INTO dim_movie VALUES(9,'Archive','Archive','movielens_archive','1980-01-01',1980,'en',NULL,NULL,9);
    CREATE TABLE silver_movie AS SELECT movie_key AS tmdb_id,100.0::DOUBLE AS budget,
      (movie_key*100.0)::DOUBLE AS revenue FROM dim_movie WHERE catalog_source='tmdb_2026';
    CREATE TABLE silver_kaggle_movie(tmdb_id BIGINT,name VARCHAR,year INTEGER,score DOUBLE,votes BIGINT,budget DOUBLE,gross DOUBLE,runtime INTEGER);
    CREATE TABLE fact_box_office_financials AS SELECT movie_key,100.0 AS budget,
      (movie_key*100.0)::DOUBLE AS revenue FROM dim_movie WHERE movie_key<9;
    CREATE TABLE dim_genre(genre_key BIGINT,genre_name VARCHAR);
    INSERT INTO dim_genre VALUES(1,'Drama'),(2,'Comedy');
    CREATE TABLE bridge_movie_genre AS SELECT i AS movie_key,g AS genre_key FROM range(1,9)t(i) CROSS JOIN range(1,3)u(g);
    CREATE TABLE bridge_movie_person(movie_key BIGINT,person_key BIGINT,credit_type VARCHAR,job VARCHAR,credit_order INTEGER);
    INSERT INTO bridge_movie_person SELECT i,p,'cast',NULL,p-1 FROM range(1,9)t(i) CROSS JOIN range(1,4)u(p);
    INSERT INTO bridge_movie_person SELECT i,10,'crew','Director',NULL FROM range(1,9)t(i);
    INSERT INTO bridge_movie_person VALUES(1,1,'cast',NULL,0);
    CREATE TABLE silver_ratings(tmdb_id BIGINT,rating DOUBLE);
    INSERT INTO silver_ratings VALUES(1,2),(1,4),(2,5);
    CREATE TABLE fact_movie_ratings AS SELECT tmdb_id AS movie_key,rating,tmdb_id AS movielens_movie_id FROM silver_ratings;
    CREATE TABLE silver_movie_language AS SELECT i AS tmdb_id,'en' AS language_code FROM range(1,9)t(i);
    CREATE TABLE silver_movie_country AS SELECT i AS tmdb_id,'US' AS country_code FROM range(1,9)t(i);
    CREATE TABLE silver_franchise(franchise_name VARCHAR,total_worldwide_gross_usd DOUBLE);
    INSERT INTO silver_franchise VALUES('Correct name',3600);
    CREATE TABLE silver_franchise_movie AS SELECT 'Correct name' AS franchise_name,i AS tmdb_id,
      'Film '||i AS title_source,2000+i AS release_year,i AS movie_rank_in_franchise,
      i*100.0 AS worldwide_gross_usd FROM range(1,9)t(i);
    CREATE TABLE silver_wikipedia_benchmarks(tmdb_id BIGINT,benchmark_type VARCHAR,awards_count INTEGER,nominations_count INTEGER,title_source VARCHAR,release_year INTEGER);
    INSERT INTO silver_wikipedia_benchmarks VALUES(1,'oscars',2,4,'Film 1',2001);
    """)
    yield c
    c.close()


def build(c, path):
    result = features.CinematicFeatureStore(c, path, "fixture", computed_at_utc="2026-10-06T00:00:00+00:00").build()
    return result, c.execute("SELECT * FROM _p02_feature_mart ORDER BY movie_key").fetchdf().set_index("movie_key")


def test_fanout_leave_one_out_and_ratings(connection, tmp_path):
    result, frame = build(connection, tmp_path)
    assert len(frame) == 9
    assert frame.loc[1, "genre_count"] == 2
    assert frame.loc[1, "cast_count"] == 3
    assert frame.loc[1, "lead_cast_count"] == 3
    expected = sum(math.log1p(i * 100) for i in range(2,9)) / 7
    assert frame.loc[1, "star_power_snapshot"] == pytest.approx(expected)
    assert frame.loc[1, "director_power_snapshot"] == pytest.approx(expected)
    assert frame.loc[1, "star_power_support_film_person_count"] == 21
    assert frame.loc[1, "rating_count_snapshot"] == 2
    assert frame.loc[1, "rating_stddev_snapshot"] == pytest.approx(math.sqrt(2))
    assert math.isnan(frame.loc[2, "rating_stddev_snapshot"])
    assert frame.loc[1, "rating_bayesian_snapshot"] == pytest.approx((6+20*(11/3))/22)
    assert frame.loc[3, "rating_count_snapshot"] == 0
    assert math.isnan(frame.loc[3, "rating_mean_snapshot"])
    assert frame.loc[1, "oscar_prestige_snapshot"] == 3
    assert result["actual_feature_count"] == 29  # 31 implemented minus 2 boolean flags


def test_archive_temporal_deny_and_portable_database(connection, tmp_path):
    result, frame = build(connection, tmp_path)
    assert pd.isna(frame.loc[9, "release_month"])
    assert pd.isna(frame.loc[9, "original_language"])
    assert frame.loc[9, "date_precision"] == "YEAR"
    audit = json.loads((tmp_path / result["output_paths"]["temporal_audit"]).read_text())
    assert audit["approved_p04_allowlist"] == []
    assert audit["asof_status"] == "NOT_AVAILABLE"
    assert not (tmp_path / "features/movie_features_asof.parquet").exists()
    copied = tmp_path / "copied.duckdb"
    copied.write_bytes((tmp_path / result["output_paths"]["database"]).read_bytes())
    (tmp_path / result["output_paths"]["snapshot"]).unlink()
    with duckdb.connect(str(copied), read_only=True) as db:
        assert db.execute("SELECT count(*) FROM gold_feature_mart").fetchone()[0] == 9
        assert db.execute("SELECT count(*) FROM trusted_franchise_membership").fetchone()[0] == 8
        assert db.execute("SELECT count(*) FROM duckdb_views() WHERE NOT internal").fetchone()[0] == 0


def test_release_history_future_invariance_and_ties(connection, tmp_path):
    _, before = build(connection, tmp_path / "before")
    connection.execute("UPDATE dim_movie SET release_date='2001-06-01',release_year=2001 WHERE movie_key=2")
    _, tied = build(connection, tmp_path / "tied")
    assert tied.loc[1, "director_prior_film_count"] == 0
    assert tied.loc[2, "director_prior_film_count"] == 0
    assert before.loc[3, "director_prior_film_count"] == tied.loc[3, "director_prior_film_count"] == 2
    connection.execute("INSERT INTO dim_movie VALUES(11,'Future','Future','tmdb_2026','2050-06-01',2050,'en',100,NULL,NULL)")
    connection.execute("INSERT INTO silver_movie VALUES(11,NULL,NULL)")
    connection.execute("INSERT INTO bridge_movie_person VALUES(11,10,'crew','Director',NULL)")
    _, after = build(connection, tmp_path / "after")
    assert after.loc[3, "director_prior_film_count"] == tied.loc[3, "director_prior_film_count"]
    assert after.loc[3, "lead_cast_prior_film_count_mean"] == tied.loc[3, "lead_cast_prior_film_count_mean"]


def test_franchise_semantics_momentum_and_bad_mapping(connection, tmp_path):
    connection.execute("INSERT INTO silver_franchise_movie VALUES('Wrong name',1,'Film 8',2008,1,99999)")
    result, frame = build(connection, tmp_path)
    assert frame.loc[1, "franchise_membership_count"] == 1
    assert frame.loc[1, "franchise_momentum_snapshot"] == pytest.approx((700-400)/400)
    assert frame.loc[1, "franchise_prior_film_count"] == 0
    assert frame.loc[3, "franchise_prior_film_count"] == 2
    assert result["diagnostics"]["franchise_year_mismatch_rows"] == 1


@pytest.mark.parametrize("table", ["dim_movie", "fact_box_office_financials", "silver_movie"])
def test_critical_duplicate_fails_before_outputs(connection, tmp_path, table):
    connection.execute(f"INSERT INTO {table} SELECT * FROM {table} LIMIT 1")
    with pytest.raises(ValueError, match="Critical"):
        build(connection, tmp_path)
    assert not (tmp_path / "features/movie_features_snapshot.parquet").exists()


def test_oscar_conflicts_are_not_summed(connection, tmp_path):
    connection.execute("INSERT INTO silver_wikipedia_benchmarks VALUES(1,'oscars',9,4,'Film 1',2001),(2,'oscars',0,0,'Film 2',2002)")
    result, frame = build(connection, tmp_path)
    assert math.isnan(frame.loc[1, "oscar_prestige_snapshot"])
    assert frame.loc[2, "oscar_prestige_snapshot"] == 0
    assert result["diagnostics"]["oscar_conflict_movies"] == 1


def test_franchise_same_year_wrong_title_and_conflicting_gross(connection, tmp_path):
    connection.execute("INSERT INTO silver_franchise_movie VALUES('Other franchise',1,'Wrong title',2001,1,100)")
    connection.execute("INSERT INTO silver_franchise_movie VALUES('Correct name',8,'Film 8',2008,8,9999)")
    result, frame = build(connection, tmp_path)
    assert frame.loc[1, "franchise_membership_count"] == 1
    assert result["diagnostics"]["franchise_title_or_year_rejected_rows"] == 1
    assert result["diagnostics"]["franchise_source_gross_conflicts"] == 1
    # Conflicting Film 8 excluded from franchise sequence; newest becomes 7.
    assert frame.loc[1, "franchise_momentum_snapshot"] == pytest.approx((600-300)/300)


def test_title_normalization_and_momentum_year_rank_tie(connection, tmp_path):
    assert features.normalize_title('  Ｆｉｌｍ: １ (2001) ') == features.normalize_title('film 1')
    connection.execute("UPDATE silver_franchise_movie SET release_year=2008 WHERE tmdb_id=7")
    # Year tie resolved by source rank: rank8 then rank7 then rank6.
    _, frame = build(connection, tmp_path)
    assert frame.loc[1, "franchise_momentum_snapshot"] == pytest.approx(.75)


def test_oscar_wrong_title_excluded_and_uncovered_count_null(connection, tmp_path):
    connection.execute("INSERT INTO silver_wikipedia_benchmarks VALUES(2,'oscars',4,8,'Different film',2002)")
    connection.execute("INSERT INTO dim_movie VALUES(10,'Unknown','Unknown','movielens_archive',NULL,NULL,'en',NULL,NULL,NULL)")
    result, frame = build(connection, tmp_path)
    assert pd.isna(frame.loc[2, "oscar_prestige_snapshot"])
    assert result["diagnostics"]["oscar_title_or_year_rejected_rows"] == 1
    assert pd.isna(frame.loc[10, "rating_count_snapshot"])
    assert pd.isna(frame.loc[10, "cast_count"])
    assert pd.isna(frame.loc[10, "budget_log1p"])


def test_gold_canonical_rating_fallback_retains_silver_null_mapping(connection, tmp_path):
    connection.execute("INSERT INTO silver_ratings VALUES(NULL,4.5)")
    connection.execute("INSERT INTO fact_movie_ratings VALUES(3,4.5,3)")
    result, frame = build(connection, tmp_path)
    assert frame.loc[3, "rating_count_snapshot"] == 1
    assert frame.loc[3, "rating_mean_snapshot"] == 4.5
    assert result["diagnostics"]["unmapped_rating_rows"] == 1
    assert result["diagnostics"]["aggregated_rating_event_count"] == 4
    assert result["diagnostics"]["excluded_gold_rating_events"] == 0


@pytest.mark.parametrize("bad", ["'NaN'::DOUBLE", "'Infinity'::DOUBLE"])
def test_nonfinite_finance_rejected(connection, tmp_path, bad):
    connection.execute(f"UPDATE fact_box_office_financials SET revenue={bad} WHERE movie_key=1")
    with pytest.raises(ValueError, match="Nonfinite"):
        build(connection, tmp_path)


def test_rating_event_count_mismatch_rejected(connection, tmp_path):
    connection.execute("DELETE FROM fact_movie_ratings WHERE movie_key=2")
    with pytest.raises(ValueError, match="reconcile"):
        build(connection, tmp_path)


def test_unresolved_gold_rating_reconciles_exclusions(connection, tmp_path):
    connection.execute("INSERT INTO silver_ratings VALUES(NULL,4.5)")
    connection.execute("INSERT INTO fact_movie_ratings VALUES(NULL,4.5,999)")
    result, frame = build(connection, tmp_path)
    assert result["diagnostics"]["gold_rating_event_count"] == 4
    assert result["diagnostics"]["aggregated_rating_event_count"] == 3
    assert result["diagnostics"]["excluded_gold_rating_events"] == 1
    assert frame.loc[3, "rating_count_snapshot"] == 0


def test_unresolved_gold_with_existing_movie_cannot_false_zero(connection, tmp_path):
    connection.execute("INSERT INTO silver_ratings VALUES(NULL,4.5)")
    connection.execute("INSERT INTO fact_movie_ratings VALUES(NULL,4.5,3)")
    with pytest.raises(ValueError, match="existing MovieLens"):
        build(connection, tmp_path)


def test_finance_strict_semantic_mapping_and_tmdb_priority(connection, tmp_path):
    connection.execute("INSERT INTO silver_kaggle_movie VALUES(1,'Film 1',2001,8,100,900,9900,100),(9,'Archive',1981,8,100,800,8800,100)")
    result, frame = build(connection, tmp_path)
    assert frame.loc[1, "budget_log1p"] == pytest.approx(math.log1p(100))
    assert frame.loc[1, "budget_source"] == "silver_tmdb"
    assert pd.isna(frame.loc[9, "budget_log1p"])
    connection.execute("UPDATE silver_kaggle_movie SET year=1980,name='Wrong archive' WHERE tmdb_id=9")
    _, wrong = build(connection, tmp_path / "wrong_title")
    assert pd.isna(wrong.loc[9, "budget_log1p"])
    connection.execute("UPDATE silver_kaggle_movie SET name='Archive' WHERE tmdb_id=9")
    _, trusted = build(connection, tmp_path / "trusted")
    assert trusted.loc[9, "budget_log1p"] == pytest.approx(math.log1p(800))
    assert trusted.loc[9, "budget_source"] == "strict_kaggle"


def test_conflicting_trusted_kaggle_values_excluded(connection, tmp_path):
    connection.execute("INSERT INTO silver_kaggle_movie VALUES(9,'Archive',1980,8,100,800,8800,100),(9,'Archive',1980,8,100,900,8800,100)")
    result, frame = build(connection, tmp_path)
    assert pd.isna(frame.loc[9, "budget_log1p"])
    assert connection.execute("SELECT count(*) FROM _p02_trusted_kaggle").fetchone()[0] == 0


def test_trusted_franchise_membership_export(connection, tmp_path):
    result, _ = build(connection, tmp_path)
    path = tmp_path / result["output_paths"]["trusted_franchise_membership"]
    rows = connection.execute("SELECT * FROM read_parquet(?) ORDER BY movie_key", [str(path)]).fetchall()
    columns = [r[0] for r in connection.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]).fetchall()]
    assert columns == ["movie_key", "franchise_name", "source_snapshot_id", "feature_version"]
    assert rows == [(i, "Correct name", "fixture", "1.1.0") for i in range(1, 9)]
    assert len({(r[0], r[1]) for r in rows}) == len(rows)
    catalog = json.loads((tmp_path / result["output_paths"]["catalog"]).read_text())
    assert catalog["support_outputs"][0]["row_count"] == 8


def test_gold_rating_existing_keys_with_wrong_movielens_identity_fail(connection, tmp_path):
    connection.execute("UPDATE fact_movie_ratings SET movielens_movie_id=2 WHERE movie_key=1")
    with pytest.raises(ValueError, match="contradicts MovieLens"):
        build(connection, tmp_path)
    assert not (tmp_path / "features/movie_features_snapshot.parquet").exists()


def test_p04_candidate_exact_schema_values_and_approval_denied(connection, tmp_path):
    result, _ = build(connection, tmp_path)
    names = ["budget_log1p", "runtime_minutes", "release_month_sin", "release_month_cos",
             "is_summer_release", "genre_count", "cast_count", "director_count",
             "lead_cast_count", "competition_density_snapshot", "budget_per_minute"]
    columns = ["movie_key", "source_snapshot_id", "feature_version"] + names
    candidate_path = tmp_path / result["output_paths"]["p04_candidate_features"]
    actual_columns = [r[0] for r in connection.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(candidate_path)]).fetchall()]
    assert actual_columns == columns
    assert not set(actual_columns) & {"revenue", "star_power_snapshot", "director_power_snapshot", "oscar_prestige_snapshot"}
    connection.execute("CREATE TEMP TABLE exported_candidates AS SELECT * FROM read_parquet(?)", [str(candidate_path)])
    differences = " OR ".join(f'c."{name}" IS DISTINCT FROM m."{name}"' for name in columns)
    assert connection.execute("SELECT count(*) FROM exported_candidates c JOIN _p02_feature_mart m USING(movie_key) WHERE " + differences).fetchone()[0] == 0
    assert connection.execute("SELECT count(*) FROM exported_candidates").fetchone()[0] == 9
    allowlist = json.loads((tmp_path / result["output_paths"]["p04_candidate_allowlist"]).read_text())
    assert allowlist["candidate_features"] == names
    assert allowlist["status"] == "CANDIDATE_UNVERIFIED"
    assert allowlist["approved_p04_features"] == []
    assert allowlist["feature_version"] == "1.1.0"
    assert all(e["conditions"] and not e["p04_approved"] for e in allowlist["features"])
    competition = next(e for e in allowlist["features"] if e["name"] == "competition_density_snapshot")
    assert any("schedule history is missing" in condition for condition in competition["conditions"])
    catalog = json.loads((tmp_path / result["output_paths"]["catalog"]).read_text())
    assert {e["name"] for e in catalog["features"] if e["p04_candidate"]} == set(names)
    assert all(not e["p04_approved"] for e in catalog["features"])
    with duckdb.connect(str(tmp_path / result["output_paths"]["database"]), read_only=True) as db:
        assert db.execute("SELECT count(*) FROM p04_candidate_features").fetchone()[0] == 9


def test_candidate_version_explicit_override_preserved(connection, tmp_path):
    result = features.CinematicFeatureStore(connection, tmp_path, "fixture", feature_version="custom-version").build()
    allowlist = json.loads((tmp_path / result["output_paths"]["p04_candidate_allowlist"]).read_text())
    assert allowlist["feature_version"] == "custom-version"
    assert connection.execute("SELECT DISTINCT feature_version FROM _p02_p04_candidates").fetchall() == [("custom-version",)]
