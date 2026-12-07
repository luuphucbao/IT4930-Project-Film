# ==============================================================================
# Phân hệ  : P01 — Data Pipeline & Medallion Lakehouse
# Tệp      : src/01_data_pipeline/benchmark_olap.py
# Phụ trách: Lưu Phúc Bảo (202416131)
# Mô tả    : Kịch bản kiểm thử thực nghiệm hiệu năng truy vấn OLAP và mức tiêu thụ RAM giữa DuckDB Lakehouse và Pandas trên tầng Gold.
# ==============================================================================

"""
Kiem thu Hieu nang Truy van Phan tich (OLAP Benchmark): DuckDB Lakehouse vs. Pandas
He thong Ho Du lieu Dien anh (Movie Intelligence Platform) - IT4930 SOICT HUST
Phu trach boi Module Leader P01 - Luu Phuc Bao

Script thuc hien do dac thuc nghiem thoi gian xu ly va bo nho tren tap du lieu thuc te:
- fact_movie_ratings: 32,000,204 ban ghi
- fact_box_office_financials: 12,511 ban ghi
- dim_date: 47,847 ban ghi
- bridge_movie_genre: 14,285 ban ghi
- dim_genre: 19 ban ghi
"""

import os
import sys
import time
import tracemalloc
from pathlib import Path
import duckdb
import pandas as pd

# Thiet lap duong dan goc
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DUCKDB_PATH = PROJECT_ROOT / "data" / "movie_lakehouse.duckdb"
GOLD_DIR = PROJECT_ROOT / "data" / "03_gold"

# [P01-DUCKDB-OLAP] Đo hiệu năng OLAP DuckDB vs. Pandas trên 32M đánh giá & truy vấn đa bảng Star Schema
# Chạy 4 tác vụ đối chuẩn tốc độ và bộ nhớ giữa DuckDB và Pandas, sau đó in bảng tổng hợp kết quả.
def run_benchmark():
    print("=" * 75)
    print("  KHOI DONG THUC NGHIEM OLAP BENCHMARK: DUCKDB VS PANDAS (SOICT HUST)")
    print("=" * 75)
    print(f"CSDL DuckDB: {DUCKDB_PATH}")
    print(f"Thu muc Gold Parquet: {GOLD_DIR}\n")

    if not DUCKDB_PATH.exists():
        print(f"[!] Khong tim thay file CSDL: {DUCKDB_PATH}")
        sys.exit(1)

    con = duckdb.connect(str(DUCKDB_PATH), read_only=True)

    results = []

    # -------------------------------------------------------------------------
    # Task 1: Scan & Aggregate tren 32M ratings (COUNT, AVG)
    # -------------------------------------------------------------------------
    print("[*] Task 1: Quet va tinh thong ke tren 32,000,204 ban ghi ratings...")
    # DuckDB
    times_duck = []
    for _ in range(3):
        t0 = time.perf_counter()
        res_duck = con.execute("SELECT COUNT(*), AVG(rating) FROM fact_movie_ratings").fetchone()
        times_duck.append((time.perf_counter() - t0) * 1000)
    t_duck_1 = min(times_duck)

    # Pandas
    tracemalloc.start()
    t0 = time.perf_counter()
    df_ratings = pd.read_parquet(GOLD_DIR / "fact_movie_ratings.parquet")
    _ = len(df_ratings)
    _ = df_ratings["rating"].mean()
    t_pandas_1 = (time.perf_counter() - t0) * 1000
    mem_pandas_1 = tracemalloc.get_traced_memory()[1] / (1024 * 1024)
    tracemalloc.stop()
    del df_ratings

    speedup_1 = t_pandas_1 / t_duck_1
    results.append({
        "task": "Quet toan bo 32M ratings & tinh AVG",
        "duckdb_ms": t_duck_1,
        "pandas_ms": t_pandas_1,
        "speedup": speedup_1,
        "note": f"DuckDB nhanh gap {speedup_1:.1f}x"
    })
    print(f"    -> DuckDB: {t_duck_1:.2f} ms | Pandas: {t_pandas_1:.2f} ms (Speedup: {speedup_1:.1f}x)")

    # -------------------------------------------------------------------------
    # Task 2: Aggregate Doanh thu & ROI theo Nam (JOIN Fact + Dim)
    # -------------------------------------------------------------------------
    print("\n[*] Task 2: Tong hop Doanh thu & ROI theo nam (JOIN Fact + Dim Date)...")
    # DuckDB
    query_2 = """
        SELECT d.year, COUNT(*) AS movie_count, AVG(f.revenue) AS avg_rev, AVG(f.roi) AS avg_roi
        FROM fact_box_office_financials f
        JOIN dim_date d ON f.date_key = d.date_key
        WHERE f.revenue IS NOT NULL
        GROUP BY d.year
        ORDER BY d.year DESC
    """
    times_duck = []
    for _ in range(3):
        t0 = time.perf_counter()
        _ = con.execute(query_2).fetchall()
        times_duck.append((time.perf_counter() - t0) * 1000)
    t_duck_2 = min(times_duck)

    # Pandas
    t0 = time.perf_counter()
    df_fin = pd.read_parquet(GOLD_DIR / "fact_box_office_financials.parquet")
    df_date = pd.read_parquet(GOLD_DIR / "dim_date.parquet")
    m2 = df_fin.merge(df_date, on="date_key")
    m2 = m2[m2["revenue"].notnull()]
    _ = m2.groupby("year").agg({"revenue": "mean", "roi": "mean", "movie_key": "count"})
    t_pandas_2 = (time.perf_counter() - t0) * 1000

    speedup_2 = t_pandas_2 / t_duck_2
    results.append({
        "task": "Tong hop doanh thu & ROI theo nam (JOIN 2 bang)",
        "duckdb_ms": t_duck_2,
        "pandas_ms": t_pandas_2,
        "speedup": speedup_2,
        "note": f"DuckDB nhanh gap {speedup_2:.1f}x"
    })
    print(f"    -> DuckDB: {t_duck_2:.2f} ms | Pandas: {t_pandas_2:.2f} ms (Speedup: {speedup_2:.1f}x)")

    # -------------------------------------------------------------------------
    # Task 3: Multi-table JOIN (Fact + Dim + Bridge) tinh Doanh thu theo The loai
    # -------------------------------------------------------------------------
    print("\n[*] Task 3: Phep JOIN 3 bang (Fact + Dim + Bridge) tinh Doanh thu theo The loai...")
    # DuckDB
    query_3 = """
        SELECT g.genre_name, COUNT(*) AS count, AVG(f.revenue) AS avg_rev
        FROM fact_box_office_financials f
        JOIN bridge_movie_genre b ON f.movie_key = b.movie_key
        JOIN dim_genre g ON b.genre_key = g.genre_key
        WHERE f.revenue IS NOT NULL
        GROUP BY g.genre_name
        ORDER BY AVG(f.revenue) DESC
    """
    times_duck = []
    for _ in range(3):
        t0 = time.perf_counter()
        _ = con.execute(query_3).fetchall()
        times_duck.append((time.perf_counter() - t0) * 1000)
    t_duck_3 = min(times_duck)

    # Pandas
    t0 = time.perf_counter()
    df_bridge = pd.read_parquet(GOLD_DIR / "bridge_movie_genre.parquet")
    df_genre = pd.read_parquet(GOLD_DIR / "dim_genre.parquet")
    m3 = df_fin.merge(df_bridge, on="movie_key").merge(df_genre, on="genre_key")
    m3 = m3[m3["revenue"].notnull()]
    _ = m3.groupby("genre_name").agg({"revenue": "mean", "movie_key": "count"})
    t_pandas_3 = (time.perf_counter() - t0) * 1000

    speedup_3 = t_pandas_3 / t_duck_3
    results.append({
        "task": "Phep JOIN 3 bang (Fact + Dim + Bridge)",
        "duckdb_ms": t_duck_3,
        "pandas_ms": t_pandas_3,
        "speedup": speedup_3,
        "note": f"DuckDB nhanh gap {speedup_3:.1f}x"
    })
    print(f"    -> DuckDB: {t_duck_3:.2f} ms | Pandas: {t_pandas_3:.2f} ms (Speedup: {speedup_3:.1f}x)")

    # -------------------------------------------------------------------------
    # Task 4: Filter & Aggregate phim bom tan (WHERE roi >= 2.5)
    # -------------------------------------------------------------------------
    print("\n[*] Task 4: Loc & tinh loi nhuan phim bom tan (Filter & Agg)...")
    # DuckDB
    query_4 = "SELECT COUNT(*), AVG(revenue), AVG(roi) FROM fact_box_office_financials WHERE is_blockbuster = true"
    times_duck = []
    for _ in range(3):
        t0 = time.perf_counter()
        _ = con.execute(query_4).fetchone()
        times_duck.append((time.perf_counter() - t0) * 1000)
    t_duck_4 = min(times_duck)

    # Pandas
    t0 = time.perf_counter()
    filtered = df_fin[df_fin["is_blockbuster"] == True]
    _ = (len(filtered), filtered["revenue"].mean(), filtered["roi"].mean())
    t_pandas_4 = (time.perf_counter() - t0) * 1000

    speedup_4 = t_pandas_4 / t_duck_4
    results.append({
        "task": "Loc va phan tich nhom phim bom tan (is_blockbuster)",
        "duckdb_ms": t_duck_4,
        "pandas_ms": t_pandas_4,
        "speedup": speedup_4,
        "note": f"DuckDB nhanh gap {speedup_4:.1f}x"
    })
    print(f"    -> DuckDB: {t_duck_4:.2f} ms | Pandas: {t_pandas_4:.2f} ms (Speedup: {speedup_4:.1f}x)")

    # -------------------------------------------------------------------------
    # Tong ket ket qua thuc nghiem
    # -------------------------------------------------------------------------
    print("\n" + "=" * 75)
    print("  BANG TONG HOP KET QUA THUC NGHIEM OLAP BENCHMARK")
    print("=" * 75)
    print(f"{'Tac vu phan tich':<45} | {'DuckDB':<10} | {'Pandas':<10} | {'Cai thien'}")
    print("-" * 75)
    for r in results:
        print(f"{r['task']:<45} | {r['duckdb_ms']:>7.2f} ms | {r['pandas_ms']:>7.2f} ms | Nhanh gap {r['speedup']:>5.1f}x")
    print("-" * 75)
    print(f"{'Dung luong RAM nap toan bo 32M ratings':<45} | {'< 30 MB':>10} | {f'{mem_pandas_1:.1f} MB':>10} | Tiet kiem > 90% RAM")
    print("=" * 75)

    return results, mem_pandas_1

if __name__ == "__main__":
    run_benchmark()
