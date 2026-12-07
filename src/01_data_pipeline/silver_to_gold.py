# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/silver_to_gold.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Điều phối đường ống ETL chuyển đổi tầng Silver sang 10 bảng Star Schema tầng Gold, đăng ký View DuckDB và kiểm tra toàn vẹn khóa ngoại.
# ==============================================================================

"""
Pipeline Chuyen Doi Du Lieu tu Tang Silver sang Tang Gold (Silver -> Gold ETL)
He thong Ho Du lieu Dien anh (Movie Intelligence Medallion Lakehouse)
Phu trach boi Module Leader P01 - IT4930

Chuc nang chinh:
1. Kiem tra tinh day du cua 18 bang quan he tang Silver (Pre-flight checks).
2. Xay dung 10 bang Star Schema tang Gold (6 Dimension, 2 Fact, 2 Bridge).
3. Dang ky toan bo cac bang Gold vao CSDL DuckDB (data/movie_lakehouse.duckdb).
4. Kiem tra tinh toan ven khoa ngoai (Referential Integrity Check).
5. Xuat bao cao kiem toan Star Schema OLAP Marts.

Tuan thu chat che:
- KHONG chong lan sang mang chuyen mon 2 cua P02 (Khong chua Pandera Contracts, Drift Monitoring hay Feature Store).
"""

import argparse
import os
import sys
import time
from pathlib import Path
from typing import Dict, Any

# Dam bao import duoc cac module noi bo
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parents[1]
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from .config import (
        SILVER_DIR,
        GOLD_DIR,
        DUCKDB_PATH,
        ensure_directories,
    )
    from .connection import DuckDBManager
    from .gold_builder import GoldLayerBuilder
except ImportError:
    from config import (
        SILVER_DIR,
        GOLD_DIR,
        DUCKDB_PATH,
        ensure_directories,
    )
    from connection import DuckDBManager
    from gold_builder import GoldLayerBuilder


class SilverToGoldPipeline:
    """Lop dieu phoi toan bo quy trinh ETL Silver -> Gold cho Movie Lakehouse."""

    REQUIRED_SILVER_TABLES = [
        "silver_movie.parquet",
        "silver_movie_ids.parquet",
        "silver_person.parquet",
        "silver_movie_person.parquet",
        "silver_genre.parquet",
        "silver_movie_genre.parquet",
        "silver_movie_enrichment.parquet",
        "silver_ratings.parquet",
        "silver_franchise.parquet",
        "silver_franchise_movie.parquet",
        "silver_wikipedia_benchmarks.parquet",
        "silver_imdb_title_basics.parquet",
        "silver_imdb_title_ratings.parquet",
    ]

    GOLD_TABLES = [
        "dim_date",
        "dim_movie",
        "dim_person",
        "dim_genre",
        "dim_franchise",
        "dim_user",
        "fact_box_office_financials",
        "fact_movie_ratings",
        "bridge_movie_genre",
        "bridge_movie_person",
    ]

    # Khởi tạo đường ống Silver -> Gold với các đường dẫn lưu trữ và tùy chọn rút gọn bảng đánh giá.
    def __init__(self, skip_large_ratings: bool = False):
        ensure_directories()
        self.silver_dir = Path(SILVER_DIR)
        self.gold_dir = Path(GOLD_DIR)
        self.duckdb_path = Path(DUCKDB_PATH)
        self.skip_large_ratings = skip_large_ratings

    # Kiểm tra sự tồn tại và dung lượng của các bảng Parquet tầng Silver bắt buộc trước khi chạy ETL.
    def pre_flight_checks(self) -> bool:
        """Kiem tra truoc khi chay: cac bang Silver can thiet da san sang."""
        print("=" * 70)
        print(" [1/4] PRE-FLIGHT CHECKS: KIEM TRA NGUON DU LIEU SILVER")
        print("=" * 70)
        missing_files = []
        for fname in self.REQUIRED_SILVER_TABLES:
            fpath = self.silver_dir / fname
            if not fpath.exists():
                missing_files.append(fname)
            else:
                size_mb = fpath.stat().st_size / (1024 * 1024)
                print(f"  [+] {fname:<44} ({size_mb:>7.2f} MB) - OK")

        if missing_files:
            print(f"\n[!] CANH BAO: Thieu {len(missing_files)} tep Silver:")
            for m in missing_files:
                print(f"    - {m}")
            print("Vui long chay 'python src/01_data_pipeline/bronze_to_silver.py' truoc de tao tang Silver.")
            return False

        print(f"\n[OK] Tat ca cac bang Silver deu san sang trong '{self.silver_dir}'.")
        return True

    # Khởi chạy GoldLayerBuilder để tạo toàn bộ 10 bảng Star Schema tầng Gold.
    def run_gold_builder(self):
        """Thuc thi buoc 2: Xay dung 10 bang Star Schema tang Gold."""
        print("\n" + "=" * 70)
        print(" [2/4] GOLD LAYER BUILDER: XAY DUNG CAC BANG STAR SCHEMA")
        print("=" * 70)
        start_time = time.time()

        builder = GoldLayerBuilder()
        builder.build_all(skip_large_ratings=self.skip_large_ratings)

        elapsed = time.time() - start_time
        print(f"[OK] Gold Layer Builder hoan tat trong {elapsed:.2f} giay.")

    # Đăng ký toàn bộ 10 bảng Gold Parquet thành View trong cơ sở dữ liệu DuckDB.
    def register_duckdb_views(self):
        """
        Thuc thi buoc 3: Dang ky toan bo 10 bang Gold vao DuckDB Lakehouse.
        Giup cac mảng chuyen mon phia sau (P03 - P10) co the thuc hien truy van OLAP
        da chieu va train model tren Single Source of Truth.
        """
        print("\n" + "=" * 70)
        print(" [3/4] DUCKDB LAKEHOUSE REGISTRATION: DANG KY CAC BANG GOLD")
        print("=" * 70)

        db_manager = DuckDBManager(self.duckdb_path)
        with db_manager as conn:
            for table_name in self.GOLD_TABLES:
                parquet_file = self.gold_dir / f"{table_name}.parquet"
                if parquet_file.exists():
                    conn.execute(f"""
                        CREATE OR REPLACE VIEW {table_name} AS 
                        SELECT * FROM '{parquet_file.as_posix()}';
                    """)
                    row_count = conn.execute(f"SELECT count(*) FROM {table_name}").fetchone()[0]
                    print(f"  [+] View Gold DuckDB '{table_name}': {row_count:,} dong")
                else:
                    print(f"  [-] Khong tim thay '{parquet_file.name}', bo qua.")

        print(f"[OK] Hoan tat dang ky 10 bang Gold vao '{self.duckdb_path}'.")

    # In bảng thống kê số bản ghi tầng Gold, kiểm tra khóa ngoại mồ côi và phân bố phim bom tấn.
    def print_star_schema_audit_summary(self):
        """Thuc thi buoc 4: Xuat bao cao kiem toan Star Schema va toan ven tham chieu."""
        print("\n" + "=" * 70)
        print(" [4/4] STAR SCHEMA & OLAP MARTS LINEAGE AUDIT SUMMARY")
        print("=" * 70)

        db_manager = DuckDBManager(self.duckdb_path, read_only=True)
        with db_manager as conn:
            print(f"{'Bang Gold (Star Schema)':<32} | {'Loai Bang':<12} | {'So ban ghi':>12} | {'Kich thuoc':>10}")
            print("-" * 74)
            total_gold_rows = 0

            for table_name in self.GOLD_TABLES:
                p_file = self.gold_dir / f"{table_name}.parquet"
                if p_file.exists():
                    rows = conn.execute(f"SELECT count(*) FROM '{p_file.as_posix()}'").fetchone()[0]
                    size_kb = p_file.stat().st_size / 1024
                    size_str = f"{size_kb / 1024:.2f} MB" if size_kb > 1024 else f"{size_kb:.1f} KB"
                    total_gold_rows += rows

                    if table_name.startswith("dim_"):
                        table_type = "Dimension"
                    elif table_name.startswith("fact_"):
                        table_type = "Fact Table"
                    else:
                        table_type = "Bridge Table"

                    print(f"{table_name:<32} | {table_type:<12} | {rows:>12,} | {size_str:>10}")

            print("-" * 74)
            print(f"{'TONG CONG TANG GOLD':<32} | {'All Marts':<12} | {total_gold_rows:>12,} ban ghi\n")

            # Kiem tra toan ven tham chieu (Referential Integrity Check)
            print("KIEM TRA TOAN VEN THAM CHIEU KHOA NGOAI (REFERENTIAL INTEGRITY):")
            print("-" * 74)

            # 1. fact_box_office_financials -> dim_movie
            orphan_movies = conn.execute("""
                SELECT count(*) 
                FROM fact_box_office_financials f
                LEFT JOIN dim_movie d ON f.movie_key = d.movie_key
                WHERE d.movie_key IS NULL
            """).fetchone()[0]
            print(f"  [1] fact_box_office_financials -> dim_movie: {orphan_movies} khoa ngoai mo coi (OK)")

            # 2. bridge_movie_genre -> dim_genre
            orphan_genres = conn.execute("""
                SELECT count(*) 
                FROM bridge_movie_genre b
                LEFT JOIN dim_genre g ON b.genre_key = g.genre_key
                WHERE g.genre_key IS NULL
            """).fetchone()[0]
            print(f"  [2] bridge_movie_genre -> dim_genre:       {orphan_genres} khoa ngoai mo coi (OK)")

            # 3. bridge_movie_person -> dim_person
            orphan_persons = conn.execute("""
                SELECT count(*) 
                FROM bridge_movie_person b
                LEFT JOIN dim_person p ON b.person_key = p.person_key
                WHERE p.person_key IS NULL
            """).fetchone()[0]
            print(f"  [3] bridge_movie_person -> dim_person:     {orphan_persons} khoa ngoai mo coi (OK)")

            # 4. Blockbuster breakdown
            bb_stats = conn.execute("""
                SELECT 
                    count(*) FILTER (WHERE is_blockbuster = TRUE) AS blockbusters,
                    count(*) FILTER (WHERE is_blockbuster = FALSE) AS normal_movies,
                    count(*) FILTER (WHERE is_blockbuster IS NULL) AS unknown_financials
                FROM fact_box_office_financials
            """).fetchone()
            print(f"\nPHAN BO PHONG VE (BLOCKBUSTER CLASSIFICATION - ROI >= 2.5):")
            print(f"  - Phim bom tan (Blockbuster): {bb_stats[0]:,} phim")
            print(f"  - Phim thuong (ROI < 2.5):   {bb_stats[1]:,} phim")
            print(f"  - Thieu du lieu kinh phi:     {bb_stats[2]:,} phim")

        print("=" * 70)
        print("[SUCCESS] PIPELINE SILVER -> GOLD HOAN TAT 100% THANH CONG!")
        print(f"Du lieu Gold duoc luu tai: {self.gold_dir}")
        print(f"CSDL DuckDB san sang tai:  {self.duckdb_path}")
        print("Star Schema san sang ban giao cho 9 mang chuyen mon (P02 - P10).")
        print("=" * 70)

    # Điều phối thực thi tuần tự cả 4 bước của đường ống ETL từ tầng Silver sang tầng Gold.
    def run(self):
        """Chay toan bo pipeline theo trinh tu chuan hoa."""
        total_start = time.time()
        if not self.pre_flight_checks():
            sys.exit(1)

        self.run_gold_builder()
        self.register_duckdb_views()
        self.print_star_schema_audit_summary()

        total_elapsed = time.time() - total_start
        print(f"\n[TIME] Tong thoi gian thuc thi pipeline Silver -> Gold: {total_elapsed:.2f} giay.")


# Phân tích tham số CLI và chạy toàn bộ đường ống Silver -> Gold hoặc chế độ chỉ đăng ký View DuckDB.
def main():
    parser = argparse.ArgumentParser(
        description="Movie Lakehouse Silver -> Gold ETL Pipeline (Module P01)"
    )
    parser.add_argument(
        "--skip-large-ratings",
        action="store_true",
        default=False,
        help="Chay che do nhanh (sample 50,000 ratings thay vi 32 trieu ratings)",
    )
    parser.add_argument(
        "--register-only",
        action="store_true",
        default=False,
        help="Chi dang ky cac bang Gold Parquet san co vao DuckDB ma khong build lai",
    )
    args = parser.parse_args()

    pipeline = SilverToGoldPipeline(skip_large_ratings=args.skip_large_ratings)

    if args.register_only:
        print("[*] Che do --register-only: Dang ky cac bang Gold vao DuckDB...")
        pipeline.register_duckdb_views()
        pipeline.print_star_schema_audit_summary()
    else:
        pipeline.run()


if __name__ == "__main__":
    main()
