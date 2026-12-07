# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/__init__.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Khởi tạo gói P01, xuất các cấu hình đường dẫn, trình quản lý kết nối DuckDB và các lớp đường ống Medallion.
# ==============================================================================

"""
Module 01: Multi-Source Movie Lakehouse & Medallion Pipeline tren DuckDB
Phu trach boi Module Leader P01 - IT4930 Movie Intelligence Platform
"""

from .config import (
    BRONZE_DIR,
    SILVER_DIR,
    GOLD_DIR,
    DATA_DIR,
    DUCKDB_PATH,
    ensure_directories,
)
from .connection import DuckDBManager, get_connection
from .cleaning import MovieDataCleaner
from .entity_resolution import MovieEntityResolver
from .silver_builder import SilverLayerBuilder
from .bronze_to_silver import BronzeToSilverPipeline
from .gold_builder import GoldLayerBuilder
from .silver_to_gold import SilverToGoldPipeline

__version__ = "1.0.0"

__all__ = [
    "BRONZE_DIR",
    "SILVER_DIR",
    "GOLD_DIR",
    "DATA_DIR",
    "DUCKDB_PATH",
    "ensure_directories",
    "DuckDBManager",
    "get_connection",
    "MovieDataCleaner",
    "MovieEntityResolver",
    "SilverLayerBuilder",
    "BronzeToSilverPipeline",
    "GoldLayerBuilder",
    "SilverToGoldPipeline",
]
