import importlib
import hashlib
import json

import duckdb
import pandas as pd
import pandera.pandas as pa
import pytest

contracts = importlib.import_module("src.02_data_quality.contracts")
governance = importlib.import_module("src.02_data_quality.governance")


@pytest.fixture
def con():
    connection = duckdb.connect(":memory:")
    for name, contract in contracts.CONTRACTS.items():
        columns = ",".join(f'"{key}" {kind}' for key, kind in contract.physical_types.items())
        connection.execute(f'CREATE TABLE "{name}" ({columns})')
    for table, key in governance.GOLD_KEYS.items():
        extra = ",budget DOUBLE,revenue DOUBLE" if table == "fact_box_office_financials" else ",title VARCHAR,release_year INTEGER" if table == "dim_movie" else ""
        connection.execute(f'CREATE TABLE "{table}" ("{key}" {"INTEGER" if table in {"dim_date", "dim_user"} else "BIGINT"}{extra})')
    connection.execute("CREATE TABLE fact_movie_ratings(rating_key BIGINT,user_key INTEGER,movie_key BIGINT,rating DOUBLE,rating_timestamp BIGINT)")
    connection.execute("CREATE TABLE bridge_movie_person(movie_key BIGINT,person_key BIGINT)")
    yield connection
    connection.close()


def check(result, table, name):
    return next(item for item in result["checks"] if item["table"] == table and item["check_id"] == name)


def test_all_20_explicit_models_validate_typed_empty_samples(con, tmp_path):
    assert len(contracts.CONTRACTS) == 20
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert result["status"] == "PASS"
    assert result["fatal_failures"] == 0
    assert sum(item["check_id"] == "pandera_sample" for item in result["checks"]) == 20


def test_typed_ratings_valid_invalid_and_null_not_zero():
    frame = pd.DataFrame({"movielens_user_id": [1], "movielens_movie_id": [2], "tmdb_id": [None], "rating": [4.5], "rating_timestamp": [0], "rating_date": ["1970-01-01"]})
    canonical = contracts.canonical_sample(frame, "silver_ratings")
    assert pd.isna(canonical.loc[0, "tmdb_id"])
    contracts.SilverRatings.validate(canonical)
    canonical.loc[0, "rating"] = 0.0
    with pytest.raises(pa.errors.SchemaError):
        contracts.SilverRatings.validate(canonical)


def test_typed_imdb_ratings_valid_invalid_range():
    frame = pd.DataFrame({"imdb_id": ["tt0111161"], "average_rating": [9.3], "num_votes": [2800000], "_ingested_at": ["2026-10-15T00:00:00Z"], "_source_file": ["bronze.parquet"]})
    canonical = contracts.canonical_sample(frame, "silver_imdb_title_ratings")
    contracts.SilverImdbTitleRatings.validate(canonical)
    canonical.loc[0, "average_rating"] = 11.0
    with pytest.raises(pa.errors.SchemaError):
        contracts.SilverImdbTitleRatings.validate(canonical)
    canonical.loc[0, "average_rating"] = 0.5
    with pytest.raises(pa.errors.SchemaError):
        contracts.SilverImdbTitleRatings.validate(canonical)


def test_typed_imdb_basics_valid_and_missing_key():
    frame = pd.DataFrame({
        "imdb_id": ["tt0111161"], "title_type": ["movie"], "primary_title": ["The Shawshank Redemption"],
        "original_title": ["The Shawshank Redemption"], "is_adult": [0], "start_year": [1994],
        "end_year": [None], "runtime_minutes": [142], "genres": ["Drama"],
        "_ingested_at": ["2026-10-15T00:00:00Z"], "_source_file": ["bronze.parquet"]
    })
    canonical = contracts.canonical_sample(frame, "silver_imdb_title_basics")
    contracts.SilverImdbTitleBasics.validate(canonical)


def test_global_duplicates_beyond_sample_are_fatal(con, tmp_path):
    con.execute("INSERT INTO silver_person VALUES (1,'A'),(2,'B'),(2,'B')")
    con.execute("INSERT INTO dim_person VALUES (1),(2)")
    result = governance.MovieDataQualityGovernance(con, tmp_path, sample_rows=1).run()
    assert check(result, "silver_person", "pandera_sample")["rows_checked"] == 1
    item = check(result, "silver_person", "global_key_unique")
    assert item["status"] == "FAIL" and item["violation_count"] == 1
    assert result["fatal_failures"] > 0


def test_missing_column_hard_fails_and_no_invalid_sample_attempt(con, tmp_path):
    con.execute("ALTER TABLE silver_person DROP COLUMN person_name")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "silver_person", "physical_schema")["status"] == "FAIL"
    assert not any(item["table"] == "silver_person" and item["check_id"] == "pandera_sample" for item in result["checks"])


def test_known_optional_credit_coverage_warns_and_reports_distinct_ids(con, tmp_path):
    con.execute("INSERT INTO silver_person VALUES (1,'Person')")
    con.execute("INSERT INTO dim_person VALUES(1)")
    con.execute("INSERT INTO silver_movie_person VALUES (9,1,'cast',NULL,'A','Acting',0),(9,1,'cast',NULL,'B','Acting',1)")
    result = governance.MovieDataQualityGovernance(con, tmp_path, 1).run()
    item = check(result, "silver_movie_person", "credit_movie_coverage_investigation")
    assert item["status"] == "WARN" and item["violation_count"] == 2
    assert item["detail"]["distinct_movie_ids"] == 1
    assert result["fatal_failures"] == 0
    assert con.execute("SELECT count(*) FROM silver_movie_person").fetchone()[0] == 2


def test_ambiguous_gold_key_is_fatal(con, tmp_path):
    con.execute("INSERT INTO dim_movie(movie_key) VALUES (1),(1)")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "dim_movie", "gold_key_unique")["status"] == "FAIL"


def test_bounded_quarantine_and_html_escape(con, tmp_path):
    con.execute("INSERT INTO silver_tags SELECT i,i,NULL,'<script>alert(1)</script>',-1 FROM range(30) x(i)")
    result = governance.MovieDataQualityGovernance(con, tmp_path, 2).run()
    assert all(len(item["bounded_examples"]) <= 2 for item in result["checks"])
    quarantine = json.loads((tmp_path / "quarantine.json").read_text(encoding="utf-8"))
    assert all(len(item["examples"]) <= 2 for item in quarantine)
    report = (tmp_path / "report.html").read_text(encoding="utf-8")
    assert "<script>" not in report and "&lt;script&gt;" in report


def test_readonly_source_database_remains_byte_identical(tmp_path):
    path = tmp_path / "source.duckdb"
    with duckdb.connect(str(path)) as source:
        source.execute("CREATE TABLE silver_person(person_id BIGINT,person_name VARCHAR)")
        source.execute("INSERT INTO silver_person VALUES(1,'Person')")
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    with duckdb.connect(str(path), read_only=True) as source:
        result = governance.MovieDataQualityGovernance(source, tmp_path / "reports").run()
    assert result["status"] == "FAIL"  # Other required structures absent.
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before


def test_rating_half_increment_is_checked_globally(con, tmp_path):
    con.execute("INSERT INTO dim_user VALUES (1)")
    con.execute("INSERT INTO silver_ratings VALUES (1,2,NULL,3.7,0,DATE '1970-01-01')")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "silver_ratings", "rating_domain")["violation_count"] == 1


def test_blank_imdb_is_missing_but_nonblank_ambiguity_fatal(con, tmp_path):
    con.execute("INSERT INTO silver_movie_ids(tmdb_id,imdb_id) VALUES(1,''),(2,''),(3,'tt1234567'),(4,'tt1234567')")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "silver_movie_ids", "mapping_unique_imdb_id")["violation_count"] == 1
    assert check(result, "silver_movie_ids", "mapping_unique_imdb_id")["status"] == "FAIL"
    assert check(result, "silver_movie_ids", "imdb_empty_or_invalid")["violation_count"] == 2


def test_wrong_physical_type_is_fatal(con, tmp_path):
    con.execute("ALTER TABLE silver_person ALTER COLUMN person_id SET DATA TYPE INTEGER")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "silver_person", "physical_schema")["status"] == "FAIL"


def test_date_difference_warning_preserves_observed_date(con, tmp_path):
    con.execute("INSERT INTO dim_user VALUES(1)")
    con.execute("INSERT INTO silver_ratings VALUES(1,2,NULL,4,0,DATE '1970-01-02')")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "silver_ratings", "rating_date_utc_difference")["status"] == "WARN"
    assert check(result, "silver_ratings", "rating_timestamp")["status"] == "PASS"
    assert con.execute("SELECT rating_date FROM silver_ratings").fetchone()[0].isoformat() == "1970-01-02"


def test_optional_benchmark_blank_title_warns_but_primary_movie_blank_fails(con, tmp_path):
    con.execute("INSERT INTO silver_wikipedia_benchmarks(benchmark_type,title_source) VALUES('oscars','')")
    con.execute("INSERT INTO silver_movie(tmdb_id,movie_title) VALUES(1,'')")
    con.execute("INSERT INTO dim_movie(movie_key) VALUES(1)")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "silver_wikipedia_benchmarks", "required_text_title_source")["status"] == "WARN"
    assert check(result, "silver_movie", "required_text_movie_title")["status"] == "FAIL"


def test_nonfinite_gold_finance_is_fatal(con, tmp_path):
    con.execute("INSERT INTO dim_movie(movie_key) VALUES(1)")
    con.execute("INSERT INTO fact_box_office_financials VALUES(1,10,'Infinity'::DOUBLE)")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "fact_box_office_financials", "financial_finite")["status"] == "FAIL"


def test_invalid_gold_rating_and_duplicate_rating_pk_are_fatal(con, tmp_path):
    con.execute("INSERT INTO dim_movie(movie_key) VALUES(1)")
    con.execute("INSERT INTO dim_user VALUES(1)")
    con.execute("INSERT INTO fact_movie_ratings VALUES(1,1,1,3.7,0),(1,1,1,4,0)")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "fact_movie_ratings", "gold_rating_domain")["status"] == "FAIL"
    assert check(result, "fact_movie_ratings", "gold_rating_pk_unique")["status"] == "FAIL"


def test_gold_orphan_rating_fk_is_fatal(con, tmp_path):
    con.execute("INSERT INTO dim_user VALUES(1)")
    con.execute("INSERT INTO fact_movie_ratings VALUES(1,1,99,4,0)")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    assert check(result, "fact_movie_ratings", "gold_fk_movie_key")["status"] == "FAIL"


def test_kaggle_key_match_does_not_prove_financial_identity(con, tmp_path):
    con.execute("INSERT INTO dim_movie(movie_key,title,release_year) VALUES(1,'Harry Potter Chamber',2002)")
    con.execute("INSERT INTO silver_kaggle_movie(kaggle_key,tmdb_id,name,year,budget) VALUES('source',1,'Harry Potter Stone',2001,10)")
    result = governance.MovieDataQualityGovernance(con, tmp_path).run()
    year = check(result, "silver_kaggle_movie", "mapped_release_year_agreement")
    title = check(result, "silver_kaggle_movie", "mapped_title_agreement")
    assert year["status"] == "WARN" and year["violation_count"] == 1
    assert title["status"] == "WARN" and title["violation_count"] == 1
    assert con.execute("SELECT budget FROM silver_kaggle_movie").fetchone()[0] == 10
