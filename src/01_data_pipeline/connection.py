# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/connection.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Quản lý kết nối DuckDB theo mẫu Context Manager và thiết lập các pragma tối ưu hóa truy vấn OLAP.
# ==============================================================================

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

    # Khởi tạo trình quản lý kết nối với đường dẫn cơ sở dữ liệu DuckDB và chế độ chỉ đọc.
    def __init__(self, db_path: Optional[str] = None, read_only: bool = False):
        ensure_directories()
        self.db_path = str(db_path or DUCKDB_PATH)
        self.read_only = read_only
        self.conn: Optional[duckdb.DuckDBPyConnection] = None

    # Mở kết nối DuckDB và cấu hình giới hạn bộ nhớ, số luồng cùng chế độ vectorized OLAP.
    def connect(self) -> duckdb.DuckDBPyConnection:
        """Khoi tao ket noi va cau hinh cac pragma toi uu hoa OLAP."""
        if self.conn is None:
            self.conn = duckdb.connect(self.db_path, read_only=self.read_only)
            # Cau hinh pragmas cho Vectorized OLAP
            self.conn.execute(f"SET memory_limit = '{DUCKDB_MEMORY_LIMIT}';")
            self.conn.execute(f"SET threads = {DUCKDB_THREADS};")
            self.conn.execute("SET preserve_insertion_order = false;")
        return self.conn

    # Đóng kết nối DuckDB hiện tại và giải phóng tham chiếu kết nối.
    def close(self):
        """Dong ket noi DuckDB neu dang mo."""
        if self.conn is not None:
            self.conn.close()
            self.conn = None

    # Trả về kết nối DuckDB khi đi vào khối ngữ cảnh with.
    def __enter__(self) -> duckdb.DuckDBPyConnection:
        return self.connect()

    # Tự động đóng kết nối DuckDB khi thoát khỏi khối ngữ cảnh with.
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

# Hàm tiện ích khởi tạo nhanh và trả về một kết nối DuckDB tới Movie Lakehouse.
def get_connection(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Ham tien ich lay ket noi DuckDB nhanh toi Movie Lakehouse."""
    manager = DuckDBManager(read_only=read_only)
    return manager.connect()
