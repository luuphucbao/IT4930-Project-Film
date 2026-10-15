"""
Module Ingestion Tu Dong Hang Ngay Cho OMDb (Daily OMDb Automation)
Hoc phan: IT4930 - Movie Intelligence Lakehouse
"""

import os
import sys
import time
import argparse
from datetime import datetime
from pathlib import Path
import pandas as pd

# Them thu muc goc vao sys.path de import cac module noi bo
CURRENT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = CURRENT_DIR.parent.parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ingestion import MovieDataIngestionPipeline
from config import BRONZE_DIR


def run_daily_omdb(omdb_limit: int = 1000):
    """
    Thuc hien mot phien lay du lieu OMDb hang ngay (toi da 1,000 phim theo han muc Free Tier).
    """
    print("\n" + "=" * 70)
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] BAT DAU TIEN TRINH DAILY OMDB INGESTION")
    print("=" * 70)

    bronze_dir = Path(BRONZE_DIR)
    movies_path = bronze_dir / "bronze_raw_tmdb_movies.parquet"
    external_ids_path = bronze_dir / "bronze_raw_tmdb_external_ids.parquet"
    omdb_path = bronze_dir / "bronze_raw_omdb_movies.parquet"

    if not movies_path.exists() or not external_ids_path.exists():
        print("[LOI] Khong tim thay cac tep TMDB can thiet trong bronze_dir:")
        print(f"  - {movies_path}: {'OK' if movies_path.exists() else 'THIEU'}")
        print(f"  - {external_ids_path}: {'OK' if external_ids_path.exists() else 'THIEU'}")
        return False

    # 1. Doc du lieu TMDB co san
    print("[1/3] Doc danh muc phim va IMDb IDs tu TMDB...")
    all_movie_cols = pd.read_parquet(movies_path).columns.tolist()
    use_cols = [c for c in ["tmdb_id", "title", "release_date", "vote_count", "popularity"] if c in all_movie_cols]
    movies_df = pd.read_parquet(movies_path, columns=use_cols)
    external_df = pd.read_parquet(external_ids_path, columns=["tmdb_id", "imdb_id"])
    print(f"  + Tong so phim TMDB: {len(movies_df):,}")
    print(f"  + Tong so external IDs: {len(external_df):,}")

    # 2. Khoi tao Pipeline
    pipeline = MovieDataIngestionPipeline(resume=True)
    if not pipeline.omdb_api_key:
        print("[LOI] Khong tim thay OMDB_API_KEY trong file .env hoac bien moi truong.")
        return False

    # Dem so luong hien co
    current_count = 0
    if omdb_path.exists():
        try:
            curr_df = pd.read_parquet(omdb_path)
            current_count = len(curr_df)
        except Exception:
            pass
    print(f"  + So phim OMDb hien co trong bronze: {current_count:,} phim")

    # 3. Thu thap tiep phim theo limit
    print(f"[2/3] Goi OMDb API cho cac phim chua co (Limit = {omdb_limit})...")
    start_time = time.time()
    omdb_updated_df = pipeline.fetch_omdb_data(
        movies=movies_df,
        external_ids=external_df,
        omdb_limit=omdb_limit,
    )

    duration = time.time() - start_time
    new_count = len(omdb_updated_df)
    added = new_count - current_count

    # 4. Ghi lai tep bronze
    if added > 0:
        print(f"[3/3] Luu {new_count:,} ban ghi vao {omdb_path.name}...")
        pipeline.save_to_bronze({"bronze_raw_omdb_movies": omdb_updated_df})
        print(f"[THANH CONG] Da nạp them {added:,} phim moi sau {duration:.1f} giay.")
        print(f"[TONG CONG] Hien tai bronze_raw_omdb_movies.parquet co {new_count:,} phim.")
    else:
        print(f"[THONG BAO] Khong co phim moi nao duoc bo sung sau {duration:.1f} giay.")
        print("  -> Co the da het han muc API 1,000 req/ngay hoac tat ca phim trong hang doi da duoc xu ly.")

    print("=" * 70)
    return True


def schedule_daemon(target_time: str, omdb_limit: int = 1000):
    """
    Chay che do daemon lap lich bang Python (neu khong dung Windows Task Scheduler).
    target_time: Dinh dang 'HH:MM' (vi du: '07:00').
    """
    print(f"[*] Che do Scheduler Daemon da kich hoat. Se tu dong chay vao {target_time} moi ngay.")
    print("    Nhan Ctrl + C de thoat.")

    while True:
        now = datetime.now()
        current_time_str = now.strftime("%H:%M")
        if current_time_str == target_time:
            print(f"\n[DA TOI GIO: {target_time}] Kich hoat phien ingestion hom nay...")
            run_daily_omdb(omdb_limit=omdb_limit)
            # Nghi 65 giay de tranh chay trung lap trong cung 1 phut
            time.sleep(65)
        else:
            time.sleep(20)


def main():
    parser = argparse.ArgumentParser(description="Cong cu tu dong hoa lay OMDb hang ngay")
    parser.add_argument(
        "--limit",
        type=int,
        default=1000,
        help="So luong phim toi da can lay hom nay (Mac dinh: 1,000 phim - Free Tier)",
    )
    parser.add_argument(
        "--schedule-at",
        type=str,
        default=None,
        help="Gio chay hang ngay dang HH:MM (vi du: '07:00'). Neu khong truyen, se chay ngay lap tuc 1 lan roi thoat.",
    )

    args = parser.parse_args()

    if args.schedule_at:
        schedule_daemon(target_time=args.schedule_at, omdb_limit=args.limit)
    else:
        success = run_daily_omdb(omdb_limit=args.limit)
        if not success:
            sys.exit(1)


if __name__ == "__main__":
    main()
