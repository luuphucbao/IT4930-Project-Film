# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/config.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Cấu hình đường dẫn các tầng Medallion, đường dẫn cơ sở dữ liệu DuckDB và tham số chuẩn hóa/Entity Resolution.
# ==============================================================================

"""
Cau hinh he thong duong dan va tham so DuckDB Lakehouse cho Nen tang Du lieu Dien anh (Movie Intelligence)
Phu trach boi Module Leader P01 - IT4930
"""

import os
from pathlib import Path

# Thu muc goc cua du an
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Cac thu muc du lieu phan tang Medallion
DATA_DIR = PROJECT_ROOT / "data"
BRONZE_DIR = DATA_DIR / "01_bronze"
SILVER_DIR = DATA_DIR / "02_silver"
GOLD_DIR = DATA_DIR / "03_gold"

# File co so du lieu DuckDB Lakehouse
DUCKDB_PATH = DATA_DIR / "movie_lakehouse.duckdb"

# Tham so toi uu hoa DuckDB (Vectorized execution & Memory constraints)
DUCKDB_MEMORY_LIMIT = os.getenv("DUCKDB_MEMORY_LIMIT", "4GB")
DUCKDB_THREADS = int(os.getenv("DUCKDB_THREADS", "4"))
DUCKDB_PRESERVE_INSERTION_ORDER = False

# Tham so chuan hoa va Entity Resolution (Jaro-Winkler)
JARO_WINKLER_THRESHOLD = 0.88
MAX_YEAR_DIFF = 1

# Tạo tự động các thư mục lưu trữ dữ liệu Bronze, Silver, Gold nếu chưa tồn tại.
def ensure_directories():
    """Dam bao tat ca cac thu muc luu tru can thiet deu ton tai."""
    for folder in [DATA_DIR, BRONZE_DIR, SILVER_DIR, GOLD_DIR]:
        folder.mkdir(parents=True, exist_ok=True)
