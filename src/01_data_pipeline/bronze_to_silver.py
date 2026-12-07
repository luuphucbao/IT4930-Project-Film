# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/bronze_to_silver.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Điều phối đường ống ETL chuyển đổi 20 tệp tầng Bronze sang 20 bảng quan hệ tầng Silver, chạy Entity Resolution và đăng ký View DuckDB.
# ==============================================================================

"""
Pipeline Chuyen Doi Du Lieu Phim tu Tang Bronze sang Tang Silver (Bronze -> Silver ETL)
He thong Ho Du lieu Dien anh (Movie Intelligence Medallion Lakehouse)
Phu trach boi Module Leader P01 - IT4930

Chuc nang chinh:
1. Kiem tra tinh day du cua 20 tep Parquet nguon tang Bronze (tu 6 nguon du lieu).
2. Thuc hien Entity Resolution 2 lop (Exact Matching + Fuzzy Matching Jaro-Winkler).
3. Xay dung 20 bang Silver chuan hoa (Cleaned & Conformed Relational Layer).
4. Dang ky toan bo 20 bang Silver vao CSDL DuckDB (data/movie_lakehouse.duckdb).
5. Xuat bao cao thong ke truoc/sau bien doi (Data Transformation & Quality Audit).

Tuan thu nghiem ngat:
- KHONG chong lan sang mang chuyen mon 2 cua P02 (Khong chua Pandera Contracts, Drift Monitoring hay Feature Store).
"""

import argparse
import os
import sys
import time
from datetime import datetime, timezone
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
        BRONZE_DIR,
        SILVER_DIR,
        DUCKDB_PATH,
        ensure_directories,
    )
    from .connection import DuckDBManager
    from .entity_resolution import MovieEntityResolver
    from .silver_builder import SilverLayerBuilder
except ImportError:
    from config import (
        BRONZE_DIR,
        SILVER_DIR,
        DUCKDB_PATH,
        ensure_directories,
    )
    from connection import DuckDBManager
    from entity_resolution import MovieEntityResolver
    from silver_builder import SilverLayerBuilder


class BronzeToSilverPipeline:
    """Lop dieu phoi toan bo quy trinh ETL Bronze -> Silver cho Movie Lakehouse."""

    EXPECTED_BRONZE_FILES = [
        "bronze_raw_tmdb_movies.parquet",
        "bronze_raw_tmdb_details.parquet",
        "bronze_raw_tmdb_credits.parquet",
        "bronze_raw_tmdb_external_ids.parquet",
        "bronze_raw_tmdb_genres.parquet",
        "bronze_raw_omdb_movies.parquet",
        "bronze_raw_movielens_ratings.parquet",
        "bronze_raw_movielens_tags.parquet",
        "bronze_raw_movielens_movies.parquet",
        "bronze_raw_movielens_links.parquet",
        "bronze_raw_wikipedia_highest_grossing.parquet",
        "bronze_raw_wikipedia_most_expensive.parquet",
        "bronze_raw_wikipedia_afi_100.parquet",
        "bronze_raw_wikipedia_franchises.parquet",
        "bronze_raw_wikipedia_franchise_movies.parquet",
        "bronze_raw_wikipedia_oscars.parquet",
        "bronze_raw_wikipedia_animated.parquet",
        "bronze_raw_kaggle_movies_dataset.parquet",
        "bronze_raw_imdb_title_basics.parquet",
        "bronze_raw_imdb_title_ratings.parquet",
    ]

    SILVER_TABLES = [
        "silver_movie",
        "silver_movie_ids",
        "silver_person",
        "silver_movie_person",
        "silver_genre",
        "silver_movie_genre",
        "silver_movie_company",
        "silver_movie_country",
        "silver_movie_language",
        "silver_movie_enrichment",
        "silver_ratings",
        "silver_tags",
        "silver_franchise",
        "silver_franchise_movie",
        "silver_wikipedia_benchmarks",
        "silver_kaggle_movie",
        "silver_entity_match",
        "silver_entity_unresolved",
        "silver_imdb_title_basics",
        "silver_imdb_title_ratings",
    ]

    # Khởi tạo đường ống Bronze -> Silver với các đường dẫn lưu trữ và cờ rút gọn dữ liệu đánh giá.
    def __init__(self, skip_large_ratings: bool = False):
        ensure_directories()
        self.bronze_dir = Path(BRONZE_DIR)
        self.silver_dir = Path(SILVER_DIR)
        self.duckdb_path = Path(DUCKDB_PATH)
        self.skip_large_ratings = skip_large_ratings
        self.stats: Dict[str, Any] = {}

    # Kiểm tra sự tồn tại và dung lượng của đủ 20 tệp Parquet tầng Bronze trước khi chạy ETL.
    def pre_flight_checks(self) -> bool:
        """Kiem tra truoc khi chay: 20 tep Bronze da ton tai va san sang."""
        print("=" * 70)
        print(" [1/5] PRE-FLIGHT CHECKS: KIEM TRA NGUON DU LIEU BRONZE (20 TEP)")
        print("=" * 70)
        missing_files = []
        for fname in self.EXPECTED_BRONZE_FILES:
            fpath = self.bronze_dir / fname
            if not fpath.exists():
                missing_files.append(fname)
            else:
                size_mb = fpath.stat().st_size / (1024 * 1024)
                print(f"  [+] {fname:<46} ({size_mb:>7.2f} MB) - OK")

        if missing_files:
            print(f"\n[!] CANH BAO: Thieu {len(missing_files)} tep Bronze:")
            for m in missing_files:
                print(f"    - {m}")
            print("Vui long chay 'python src/01_data_pipeline/ingestion.py' truoc de thu thap day du.")
            return False

        print(f"\n[OK] Tat ca 20/20 tep Bronze deu san sang trong '{self.bronze_dir}'.")
        return True

    # Chạy bước đối khớp thực thể đa nguồn (Exact + Fuzzy Jaro-Winkler) để hợp nhất khóa phim.
    def run_entity_resolution(self):
        """Thuc thi buoc 2: Entity Resolution (Exact + Jaro-Winkler Fuzzy Matching)."""
        print("\n" + "=" * 70)
        print(" [2/5] ENTITY RESOLUTION: HOP NHAT THUC THE DA NGUON")
        print("=" * 70)
        start_time = time.time()

        resolver = MovieEntityResolver()
        resolver.run_all()

        elapsed = time.time() - start_time
        print(f"[OK] Entity Resolution hoan tat trong {elapsed:.2f} giay.")

    # Khởi chạy SilverLayerBuilder để chuẩn hóa và xuất các bảng Parquet tầng Silver.
    def run_silver_builder(self):
        """Thuc thi buoc 3: Xay dung 20 bang Parquet tang Silver."""
        print("\n" + "=" * 70)
        print(" [3/5] SILVER BUILDER: XAY DUNG CAC BANG RELATION TANG SILVER")
        print("=" * 70)
        start_time = time.time()

        builder = SilverLayerBuilder()
        builder.build_all(skip_large_ratings=self.skip_large_ratings)

        elapsed = time.time() - start_time
        print(f"[OK] Silver Layer Builder hoan tat trong {elapsed:.2f} giay.")

    # Đăng ký toàn bộ các bảng Silver Parquet hiện có thành View trong cơ sở dữ liệu DuckDB.
    def register_duckdb_views(self):
        """
        Thuc thi buoc 4: Dang ky toan bo 20 bang Silver vao file DuckDB.
        Tao View hoac Table tro truc tiep vao Parquet, giup cac module sau (P02 - P10)
        co the truy van SQL voi hieu nang cuc cao ma khong can copy du lieu.
        """
        print("\n" + "=" * 70)
        print(" [4/5] DUCKDB LAKEHOUSE REGISTRATION: DANG KY 18 BANG SILVER")
        print("=" * 70)

        db_manager = DuckDBManager(self.duckdb_path)
        with db_manager as conn:
            for table_name in self.SILVER_TABLES:
                parquet_file = self.silver_dir / f"{table_name}.parquet"
                if parquet_file.exists():
                    conn.execute(f"""
                        CREATE OR REPLACE VIEW {table_name} AS 
                        SELECT * FROM '{parquet_file.as_posix()}';
                    """)
                    row_count = conn.execute(f"SELECT count(*) FROM {table_name}").fetchone()[0]
                    print(f"  [+] View DuckDB '{table_name}': {row_count:,} dong")
                else:
                    print(f"  [-] Khong tim thay '{parquet_file.name}', bo qua dang ky.")

        print(f"[OK] Hoan tat dang ky 18 bang Silver vao '{self.duckdb_path}'.")

    # In bảng thống kê số bản ghi, dung lượng tầng Silver và kết quả kiểm toán Entity Resolution theo nguồn.
    def print_transformation_audit_summary(self):
        """Thuc thi buoc 5: Xuat bao cao kiem toan bien doi du lieu (Audit Summary)."""
        print("\n" + "=" * 70)
        print(" [5/5] DATA TRANSFORMATION & LINEAGE AUDIT SUMMARY")
        print("=" * 70)

        db_manager = DuckDBManager(self.duckdb_path, read_only=True)
        with db_manager as conn:
            print(f"{'Bang Silver':<32} | {'So ban ghi':>12} | {'Kich thuoc':>10}")
            print("-" * 60)
            total_silver_rows = 0
            for table_name in self.SILVER_TABLES:
                p_file = self.silver_dir / f"{table_name}.parquet"
                if p_file.exists():
                    rows = conn.execute(f"SELECT count(*) FROM '{p_file.as_posix()}'").fetchone()[0]
                    size_kb = p_file.stat().st_size / 1024
                    size_str = f"{size_kb / 1024:.2f} MB" if size_kb > 1024 else f"{size_kb:.1f} KB"
                    total_silver_rows += rows
                    print(f"{table_name:<32} | {rows:>12,} | {size_str:>10}")

            print("-" * 60)
            print(f"{'TONG CONG TANG SILVER':<32} | {total_silver_rows:>12,} ban ghi\n")

            # Thong ke Entity Resolution
            match_file = self.silver_dir / "silver_entity_match.parquet"
            if match_file.exists():
                print("THONG KE ENTITY RESOLUTION THEO NGUON:")
                print(f"{'Nguon du lieu':<28} | {'Phuong phap':<22} | {'So khop':>8} | {'Avg Sim':>7}")
                print("-" * 72)
                matches_by_src = conn.execute(f"""
                    SELECT 
                        source_name,
                        match_method,
                        count(*) AS cnt,
                        round(avg(similarity_score), 3) AS avg_sim
                    FROM '{match_file.as_posix()}'
                    GROUP BY source_name, match_method
                    ORDER BY cnt DESC
                """).fetchall()
                for r in matches_by_src:
                    print(f"{r[0]:<28} | {r[1]:<22} | {r[2]:>8,} | {r[3]:>7.3f}")

        print("=" * 70)
        print("[SUCCESS] PIPELINE BRONZE -> SILVER HOAN TAT 100% THANH CONG!")
        print(f"Du lieu sach duoc luu tai: {self.silver_dir}")
        print(f"CSDL DuckDB san sang tai:  {self.duckdb_path}")
        print("Bao cao va hop dong du lieu tiep theo se do Module P02 thuc hien.")
        print("=" * 70)

    # Điều phối thực thi tuần tự cả 5 bước của đường ống ETL từ tầng Bronze sang tầng Silver.
    def run(self):
        """Chay toan bo pipeline theo trinh tu chuan hoa."""
        total_start = time.time()
        if not self.pre_flight_checks():
            sys.exit(1)

        self.run_entity_resolution()
        self.run_silver_builder()
        self.register_duckdb_views()
        self.print_transformation_audit_summary()

        total_elapsed = time.time() - total_start
        print(f"\n[TIME] Tong thoi gian thuc thi pipeline: {total_elapsed:.2f} giay.")


# Phân tích tham số dòng lệnh CLI và khởi chạy toàn bộ đường ống hoặc chế độ chỉ đăng ký View DuckDB.
def main():
    parser = argparse.ArgumentParser(
        description="Movie Lakehouse Bronze -> Silver ETL Pipeline (Module P01)"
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
        help="Chi dang ky cac bang Silver Parquet san co vao DuckDB ma khong build lai",
    )
    args = parser.parse_args()

    pipeline = BronzeToSilverPipeline(skip_large_ratings=args.skip_large_ratings)

    if args.register_only:
        print("[*] Che do --register-only: Dang ky cac bang Silver vao DuckDB...")
        pipeline.register_duckdb_views()
        pipeline.print_transformation_audit_summary()
    else:
        pipeline.run()


if __name__ == "__main__":
    main()
