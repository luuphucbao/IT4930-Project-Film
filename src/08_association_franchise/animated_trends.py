# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/animated_trends.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Phân tích xu hướng doanh thu theo thập kỷ, tính mùa vụ phát hành và điểm đánh giá MovieLens của 50 phim hoạt hình ăn khách nhất.
# ==============================================================================
"""Bước 4: xu hướng 50 phim hoạt hình có doanh thu cao nhất (Wikipedia).

Chạy từ thư mục gốc repo:
    python -m src.08_association_franchise.animated_trends
"""
import duckdb
import numpy as np
import pandas as pd

from .config import DIM_MOVIE_PATH, FACT_MOVIE_RATINGS_PATH, SILVER_DIR
from .franchise_dynamics import load_trusted

BENCHMARKS_PATH = SILVER_DIR / "silver_wikipedia_benchmarks.parquet"
SEASON_MONTHS = [5, 6, 7, 11, 12]    # mùa phim hoạt hình: hè (5-7) và cuối năm (11-12)


# Nạp 50 phim hoạt hình từ benchmark Wikipedia, ghép dim_movie, nguồn franchise P02/TMDB và điểm đánh giá MovieLens.
def load_animated():
    """50 phim hoạt hình, mỗi phim một dòng. Các cột:

    rank, title, release_year, worldwide_gross_usd, peak (hạng cao nhất, lấy từ cột notes),
    movie_key (NULL nếu không khớp dim_movie), release_month (NULL nếu thiếu hoặc là ngày giả 01/01),
    is_franchise, franchise_source, ml_n_ratings, ml_avg_rating.
    """
    trusted, _ = load_trusted()
    con = duckdb.connect()
    con.register("trusted", trusted)
    # Join dim_movie phải có CẢ khóa lẫn năm: nếu chỉ dùng khóa thì "Inside Out 2" (2024) bị nối
    # với một tập phim truyền hình năm 2009, "Ne Zha" (2019) bị nối với phim năm 2006.
    movies = con.execute("""
        SELECT a.rank, a.title_source AS title, a.release_year,
               a.benchmark_metric_usd AS worldwide_gross_usd,
               TRY_CAST(a.notes AS INTEGER) AS peak,
               m.movie_key,
               CASE WHEN m.release_date IS NULL
                      OR (month(m.release_date) = 1 AND day(m.release_date) = 1)
                    THEN NULL ELSE month(m.release_date) END AS release_month,
               m.collection_name IS NOT NULL AS has_collection,
               m.movie_key IN (SELECT movie_key FROM trusted) AS in_p02_mapping
        FROM read_parquet(?) a
        LEFT JOIN read_parquet(?) m
               ON m.movie_key = a.tmdb_id AND m.release_year = a.release_year
        WHERE a.benchmark_type = 'animated'
        ORDER BY a.rank
    """, [str(BENCHMARKS_PATH), str(DIM_MOVIE_PATH)]).df()

    # Ghi rõ nguồn của cờ franchise: mapping P02 (tin cậy) hay chỉ có collection_name của TMDB
    movies["in_p02_mapping"] = movies["in_p02_mapping"].fillna(False).astype(bool)
    movies["has_collection"] = movies["has_collection"].fillna(False).astype(bool)
    movies["is_franchise"] = movies["in_p02_mapping"] | movies["has_collection"]
    movies["franchise_source"] = np.where(movies["in_p02_mapping"], "p02_mapping",
                                          np.where(movies["has_collection"], "tmdb_collection", None))

    ratings = con.execute("""
        SELECT movie_key, count(*) AS ml_n_ratings, avg(rating) AS ml_avg_rating
        FROM read_parquet(?) WHERE movie_key IS NOT NULL   -- bỏ lượt chưa ánh xạ, kẻo pandas ghép NULL với NULL
        GROUP BY movie_key
    """, [str(FACT_MOVIE_RATINGS_PATH)]).df()
    movies = movies.merge(ratings, on="movie_key", how="left")
    return movies.drop(columns=["in_p02_mapping", "has_collection"])


# Tính điểm đánh giá MovieLens trung bình trên toàn bộ tập fact_movie_ratings làm mốc đối chiếu.
def overall_ml_avg():
    """Rating trung bình của TOÀN BỘ MovieLens (mốc so sánh, khoảng 3.53)."""
    return duckdb.connect().execute("SELECT avg(rating) FROM read_parquet(?)",
                                    [str(FACT_MOVIE_RATINGS_PATH)]).fetchone()[0]


# Bổ sung cột decade (thập kỷ phát hành, ví dụ 1994 -> 1990) vào bảng phim hoạt hình.
def add_decade(trends):
    """Thêm cột `decade` = thập kỷ của phim: 1994 -> 1990, 2019 -> 2010, 2005 -> 2000."""
    trends["decade"] = trends["release_year"] // 10 * 10
    return trends


# Tính tỷ trọng doanh thu của các phim phát hành vào mùa hè (tháng 5-7) và cuối năm (tháng 11-12) trên nhóm có tháng hợp lệ.
def season_share(trends):
    """% doanh thu của các phim ra mắt trong mùa hè (tháng 5-7) hoặc cuối năm (tháng 11-12).

    Chỉ tính trên phim CÓ release_month (khoảng 35 phim; phim thiếu tháng bỏ ra).
    Trả về số trong khoảng 0-1:  tổng doanh thu phim thuộc mùa / tổng doanh thu mọi phim có tháng.
    """
    known = trends[trends["release_month"].notna()]
    in_season = known["release_month"].isin(SEASON_MONTHS)
    total = known["worldwide_gross_usd"].sum()
    if total == 0:
        return
    return known.loc[in_season, "worldwide_gross_usd"].sum()/total


# Tổng hợp số lượng phim và doanh thu trung vị theo từng thập kỷ phát hành.
def decade_summary(trends):
    """Mỗi thập kỷ một dòng: n_films (số phim) và median_gross (doanh thu trung vị).

    Trả về DataFrame có 3 cột: decade, n_films, median_gross.
    """
    trends = add_decade(trends)
    return trends.groupby("decade").agg(n_films=("title", "size"),
                                        median_gross=("worldwide_gross_usd", "median")).reset_index()


# Điểm vào dòng lệnh chạy phân tích 50 phim hoạt hình và in bảng thống kê thập kỷ, mùa vụ, điểm MovieLens.
def main():
    trends = load_animated()
    print(f"Phim hoạt hình: {len(trends)} dòng, {trends['movie_key'].notna().sum()} khớp dim_movie, "
          f"{trends['release_month'].notna().sum()} có tháng phát hành dùng được, "
          f"{trends['ml_n_ratings'].notna().sum()} có ratings MovieLens")

    trends = add_decade(trends)
    share = season_share(trends)
    by_decade = decade_summary(trends)

    print("\nTheo thập kỷ:")
    print(by_decade.to_string(index=False))
    n_known = trends["release_month"].notna().sum()
    print(f"\n% doanh thu rơi vào tháng 5-7 và 11-12: {share:.1%} (mẫu {n_known} phim; kế hoạch gốc: 58.3%)")

    rated = trends["ml_avg_rating"].dropna()
    print(f"Rating MovieLens trung bình của {len(rated)} phim hoạt hình có ratings: {rated.mean():.2f} "
          f"(toàn bộ MovieLens: {overall_ml_avg():.2f})")
    print("\nNguồn cờ franchise:", trends["franchise_source"].value_counts(dropna=False).to_dict())


if __name__ == "__main__":
    main()
