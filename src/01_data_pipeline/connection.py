"""
Quan ly ket noi DuckDB an toan da luong (Thread-safe DuckDB Manager)
Ho tro Context Manager, cau hinh Pragmas va truy van OLAP cho Movie Lakehouse
Phu trach boi Module Leader P01 - IT4930
"""

import duckdb
from typing import Optional
try:
    from .config import (
        DUCKDB_PATH,
        DUCKDB_MEMORY_LIMIT,
        DUCKDB_THREADS,
        ensure_directories,
    )
except ImportError:
    from config import (
        DUCKDB_PATH,
        DUCKDB_MEMORY_LIMIT,
        DUCKDB_THREADS,
        ensure_directories,
    )

class DuckDBManager:
    """Lop quan ly ket noi DuckDB va Context Manager cho Movie Lakehouse."""

    def __init__(self, db_path: Optional[str] = None, read_only: bool = False):
        ensure_directories()
        self.db_path = str(db_path or DUCKDB_PATH)
        self.read_only = read_only
        self.conn: Optional[duckdb.DuckDBPyConnection] = None

    def connect(self) -> duckdb.DuckDBPyConnection:
        """Khoi tao ket noi va cau hinh cac pragma toi uu hoa OLAP."""
        if self.conn is None:
            self.conn = duckdb.connect(self.db_path, read_only=self.read_only)
            # Cau hinh pragmas cho Vectorized OLAP
            self.conn.execute(f"SET memory_limit = '{DUCKDB_MEMORY_LIMIT}';")
            self.conn.execute(f"SET threads = {DUCKDB_THREADS};")
            self.conn.execute("SET preserve_insertion_order = false;")
        return self.conn

    def close(self):
        """Dong ket noi DuckDB neu dang mo."""
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    def __enter__(self) -> duckdb.DuckDBPyConnection:
        return self.connect()

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

def get_connection(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Ham tien ich lay ket noi DuckDB nhanh toi Movie Lakehouse."""
    manager = DuckDBManager(read_only=read_only)
    return manager.connect()
