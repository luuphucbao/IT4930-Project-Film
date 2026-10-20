"""Tiny isolated Parquet fixtures exercise mapping; never substitute team data."""

import importlib
from pathlib import Path
import sys

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
loader = importlib.import_module("src.05_nlp_movie_absa.shared.data_loader")
runner = importlib.import_module("src.05_nlp_movie_absa.run_baseline")


@pytest.fixture
def bronze(tmp_path):
    # An apostrophe in the directory tests path handling without SQL interpolation.
    directory = tmp_path / "team's bronze"
    directory.mkdir()
    tables = {
        "movielens_tags": """SELECT 1 AS movielens_user_id, id AS movielens_movie_id,
            'not good' AS tag, 123 AS tag_timestamp, 'tags.parquet' AS _source_file
            FROM (VALUES (10),(20),(30)) t(id)""",
        "omdb_movies": """SELECT 100 AS tmdb_id, 'tt1' AS imdb_id,
            'A film' AS omdb_title, '2020' AS year, 'Won 1 Oscar.' AS awards,
            'Plot text' AS plot""",
        "wikipedia_oscars": """SELECT 'A film' AS title, 2020.0 AS release_year,
            1.0 AS awards, 2.0 AS nominations""",
        "tmdb_movies": """SELECT 100 AS tmdb_id, 'A film' AS title,
            'A film' AS original_title, 'Overview text' AS overview,
            '2020-01-01' AS release_date""",
    }
    with duckdb.connect() as connection:
        for name, sql in tables.items():
            connection.sql(sql).write_parquet(str(directory / f"bronze_raw_{name}.parquet"))
    return directory


def test_missing_links_preserves_tags_and_raw_fields(bronze):
    with loader.connect_bronze(bronze) as connection:
        frames = loader.load_inputs(connection)
        assert frames["tags"]["movie_key"].isna().all()
        assert set(frames["tags"]["mapping_status"]) == {"missing_links"}
        assert len(frames["tags"]) == 3
        assert frames["tags"]["_source_file"].tolist() == ["tags.parquet"] * 3
        assert frames["awards"].iloc[0]["awards_raw"] == "Won 1 Oscar."
        assert frames["movies"].iloc[0]["release_year"] == 2020
        assert frames["oscars"]["movie_key"].isna().all()
        assert frames["oscars"].iloc[0]["awards_count"] == 1
        assert loader.input_summary(connection)["tags"]["rows"] == 3


def test_optional_links_no_fanout_and_no_arbitrary_conflict_choice(bronze):
    with duckdb.connect() as connection:
        connection.sql("""SELECT * FROM (VALUES (10,100),(10,100),(20,200),
            (20,201),(30,-1)) t(movielens_movie_id,tmdb_id)""").write_parquet(
                str(bronze / "bronze_raw_movielens_links.parquet"))
    with loader.connect_bronze(bronze) as connection:
        rows = connection.execute("""SELECT movielens_movie_id, movie_key, mapping_status
            FROM p05_bronze_tags ORDER BY movielens_movie_id""").fetchall()
    assert rows == [(10, 100, "tmdb_id_from_links"), (20, None, "conflicting_links"),
                    (30, None, "unmapped")]


def test_required_files_fail_before_creating_database(tmp_path):
    with pytest.raises(FileNotFoundError, match="bronze_raw_movielens_tags"):
        with loader.connect_bronze(tmp_path):
            pytest.fail("Missing inputs must fail")
    assert list(tmp_path.iterdir()) == []


def test_invalid_schema_reports_source_filename(bronze):
    with duckdb.connect() as connection:
        connection.sql("SELECT 'wrong schema' AS text").write_parquet(
            str(bronze / "bronze_raw_omdb_movies.parquet"))
    with pytest.raises(ValueError, match="bronze_raw_omdb_movies.parquet: missing columns"):
        with loader.connect_bronze(bronze):
            pytest.fail("Invalid input must fail")


def test_cli_accepts_bronze_without_lakehouse(bronze, capsys):
    assert runner.main(["--studies", "semantic", "--bronze-dir", str(bronze), "--check-inputs"]) == 0
    import json
    summary = json.loads(capsys.readouterr().out)
    assert set(summary) == {"semantic"}
    assert all(item["exists"] for item in summary["semantic"])


def test_existing_lakehouse_mode_stays_read_only(tmp_path):
    database = tmp_path / "source.duckdb"
    with duckdb.connect(str(database)) as connection:
        connection.execute("CREATE TABLE original(id INTEGER)")
    with loader.connect_read_only(database) as connection:
        with pytest.raises(duckdb.InvalidInputException):
            connection.execute("CREATE TABLE unexpected(id INTEGER)")


def test_relocated_view_is_shadowed_without_changing_database(tmp_path):
    source = tmp_path / "old.parquet"
    database = tmp_path / "source.duckdb"
    with duckdb.connect(str(database)) as connection:
        connection.sql("SELECT 100 AS movie_key").write_parquet(str(source))
        literal = str(source).replace("'", "''")
        connection.execute(f"CREATE VIEW dim_movie AS SELECT * FROM read_parquet('{literal}')")
    gold = tmp_path / "03_gold"
    gold.mkdir()
    source.rename(gold / "dim_movie.parquet")
    before = database.read_bytes()
    with loader.connect_read_only(database) as connection:
        assert connection.execute("SELECT movie_key FROM dim_movie").fetchall() == [(100,)]
    assert database.read_bytes() == before
    with duckdb.connect(str(database), read_only=True) as connection:
        with pytest.raises(duckdb.IOException):
            connection.execute("SELECT * FROM dim_movie")


def test_relocated_view_requires_local_delivery(tmp_path):
    source = tmp_path / "old.parquet"
    database = tmp_path / "source.duckdb"
    with duckdb.connect(str(database)) as connection:
        connection.sql("SELECT 100 AS movie_key").write_parquet(str(source))
        literal = str(source).replace("'", "''")
        connection.execute(f"CREATE VIEW dim_movie AS SELECT * FROM read_parquet('{literal}')")
    source.rename(tmp_path / "unrelated.parquet")
    with pytest.raises(FileNotFoundError, match="Expected local delivery"):
        with loader.connect_read_only(database):
            pytest.fail("A broken view must not silently fall back to Bronze")
