"""
Unit test kiem tra ket noi DuckDB cho Movie Lakehouse
Phu trach boi Module Leader P01 - IT4930
"""

import sys
from pathlib import Path
import pytest

# Them goc repo vao sys.path de import cac module
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Import module can kiem tra
import importlib
pipeline_module = importlib.import_module("src.01_data_pipeline.connection")
DuckDBManager = pipeline_module.DuckDBManager
get_connection = pipeline_module.get_connection

def test_duckdb_connection_in_memory():
    """Kiem tra ket noi DuckDB in-memory chay dung."""
    manager = DuckDBManager(db_path=":memory:")
    conn = manager.connect()
    assert conn is not None

    # Chay truy van tinh toan so hoc co ban
    res = conn.execute("SELECT 42 AS answer").fetchone()
    assert res[0] == 42
    manager.close()

def test_duckdb_context_manager():
    """Kiem tra DuckDB Context Manager hoat dong an toan khi chen du lieu phim."""
    with DuckDBManager(db_path=":memory:") as conn:
        conn.execute("CREATE TABLE test_movies (id INT, title VARCHAR, score DOUBLE);")
        conn.execute("INSERT INTO test_movies VALUES (1, 'Inception', 8.8), (2, 'Interstellar', 8.6);")
        count = conn.execute("SELECT COUNT(*) FROM test_movies").fetchone()[0]
        assert count == 2

        avg_score = conn.execute("SELECT AVG(score) FROM test_movies").fetchone()[0]
        assert round(avg_score, 2) == 8.70

def test_get_connection_utility():
    """Kiem tra ham tien ich get_connection."""
    conn = get_connection()
    assert conn is not None
    res = conn.execute("SELECT current_date").fetchone()
    assert res is not None
    conn.close()
