# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/data_loader.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Xây dựng và nạp bảng dữ liệu phân tích dùng chung cho phân hệ P03,
#            hợp nhất Gold/Silver/Bronze, quy đổi trượt giá CPI-U và tách biệt 3 cohort.
# ==============================================================================
"""
P03 - Bảng phân tích dùng chung cho mọi script.

Ba cohort:
- archive         : 2,588 phim Kaggle 1980-2001 (movie_key = tmdb_id).
                    Có genre, MPAA, runtime, ngày công chiếu thật, đạo diễn, ngôi sao, hãng.
- tmdb_historical : 1,462 phim TMDB 1925-2025 (ngoài Kaggle) có budget >= $100K và revenue > 0.
- recent_2026     : 158 phim TMDB phát hành 01-09/2026, crawl ngày 26/09/2026
                    -> doanh thu có thể chưa chốt; popularity/metascore/OMDb chỉ có ở cohort này.

Hai cohort archive và recent_2026 KHÔNG được trộn khi suy luận có kiểm soát.
Gold đặt date_key = YYYY0101 cho phim archive (gold_builder.py), nên tháng phát hành
được khôi phục từ cột `released` ở Bronze (dòng Bronze = kaggle_key - 1).
"""
import numpy as np
import pandas as pd

from config import (ANALYSIS_TABLE_PATH, BASE_CPI_YEAR, BRONZE_DIR, CPI_U, GOLD_DIR,
                    HOLIDAY_MONTHS, MIN_BUDGET, SILVER_DIR, SUMMER_MONTHS)

MPAA_MAIN = ["G", "PG", "PG-13", "R"]


# Tách ngày công chiếu đầy đủ và tháng phát hành từ chuỗi văn bản cột `released` của Kaggle.
def _parse_release_month(released):
    text = released.astype(str).str.replace(r"\s*\(.*\)$", "", regex=True).str.strip()
    full = pd.to_datetime(text, format="%B %d, %Y", errors="coerce")
    month_only = pd.to_datetime(text, format="%B %Y", errors="coerce")
    return full, full.dt.month.fillna(month_only.dt.month)


# Nạp siêu dữ liệu phim Kaggle (thể loại, MPAA, thời lượng, ngày chiếu thật) và khử trùng theo tmdb_id.
def _kaggle_metadata():
    k = pd.read_parquet(SILVER_DIR / "silver_kaggle_movie.parquet")
    bronze = pd.read_parquet(BRONZE_DIR / "bronze_raw_kaggle_movies_dataset.parquet").reset_index(drop=True)
    k["kaggle_row"] = k["kaggle_key"].astype(int) - 1
    k["released_raw"] = bronze.loc[k["kaggle_row"], "released"].values
    k["release_country"] = k["released_raw"].astype(str).str.extract(r"\((.*)\)$")[0]
    k["release_date_actual"], k["release_month"] = _parse_release_month(k["released_raw"])

    # same dedup rule as gold_builder.kaggle_unique
    k = (k[k["tmdb_id"].notna()]
         .sort_values("gross", ascending=False, na_position="last")
         .drop_duplicates("tmdb_id"))
    k["movie_key"] = k["tmdb_id"].astype("int64")
    return k.rename(columns={"year": "kaggle_year", "rating": "mpaa_raw", "genre": "genre",
                             "score": "imdb_score", "votes": "imdb_votes_k",
                             "runtime": "runtime_min"})[
        ["movie_key", "kaggle_year", "genre", "mpaa_raw", "runtime_min", "imdb_score",
         "imdb_votes_k", "director", "writer", "star", "country", "company",
         "release_date_actual", "release_month", "release_country"]]


# [P03-CPIU-COHORT] Quy đổi trượt giá CPI-U về USD thực 2001 & tách biệt cohort archive, tmdb_historical, recent_2026
# Hợp nhất bảng fact/dim tầng Gold với siêu dữ liệu Kaggle, tính biến thực, biến log và cờ thắng/lỗ.
def build_analysis_table():
    ff = pd.read_parquet(GOLD_DIR / "fact_box_office_financials.parquet")
    dm = pd.read_parquet(GOLD_DIR / "dim_movie.parquet")[
        ["movie_key", "title", "release_year", "release_date", "catalog_source", "runtime"]]

    df = ff[ff["budget"].notna() & ff["revenue"].notna() & (ff["budget"] >= MIN_BUDGET)].copy()
    df = df.merge(dm, on="movie_key", how="left")

    # Ghép metadata từ Kaggle
    km = _kaggle_metadata()
    df = df.merge(km, on="movie_key", how="left")

    # Phân loại cohort:
    # archive: Phim thuộc Kaggle 1980-2001 (có kaggle_year)
    # recent_2026: Phim phát hành năm 2026 (right-censored)
    # tmdb_historical: Phim lịch sử TMDB 1925-2025 ngoài Kaggle
    df["cohort"] = np.select(
        [df["kaggle_year"].notna(), df["release_year"] == 2026],
        ["archive", "recent_2026"],
        default="tmdb_historical"
    )

    # Làm giàu thể loại chính từ bridge_movie_genre + dim_genre cho các phim chưa có genre
    bmg = pd.read_parquet(GOLD_DIR / "bridge_movie_genre.parquet")
    dg = pd.read_parquet(GOLD_DIR / "dim_genre.parquet")
    mg = (bmg.merge(dg, on="genre_key")
          .drop_duplicates("movie_key", keep="first")
          .rename(columns={"genre_name": "primary_genre_tmdb"}))
    df = df.merge(mg[["movie_key", "primary_genre_tmdb"]], on="movie_key", how="left")
    df["genre"] = df["genre"].fillna(df["primary_genre_tmdb"])

    is_arch = df["cohort"] == "archive"
    df["year"] = np.where(is_arch, df["kaggle_year"], df["release_year"]).astype(int)

    tmdb_date = pd.to_datetime(df["release_date"], errors="coerce")
    tmdb_month = tmdb_date.dt.month
    df.loc[~is_arch, "release_month"] = tmdb_month[~is_arch]
    df.loc[~is_arch, "runtime_min"] = df.loc[~is_arch, "runtime"]
    df.loc[~is_arch, "release_date_actual"] = tmdb_date[~is_arch]

    df["season"] = np.select(
        [df["release_month"].isin(SUMMER_MONTHS), df["release_month"].isin(HOLIDAY_MONTHS),
         df["release_month"].notna()],
        ["Summer", "Holiday", "Other"], default=None)
    df["mpaa"] = np.where(df["mpaa_raw"].isin(MPAA_MAIN), df["mpaa_raw"],
                          np.where(df["mpaa_raw"].notna(), "Other", None))

    deflator = df["year"].map(lambda y: CPI_U[BASE_CPI_YEAR] / CPI_U[y] if y in CPI_U else np.nan)
    df["budget_real"] = df["budget"] * deflator
    df["revenue_real"] = df["revenue"] * deflator

    df["log_budget"] = np.log(df["budget"])
    df["log_revenue"] = np.log(df["revenue"].clip(lower=1))
    df["log_multiple"] = df["log_revenue"] - df["log_budget"]
    df["is_loss"] = df["roi"] < 0
    df["is_hit_5x"] = df["roi"] >= 5

    keep = ["movie_key", "title", "cohort", "year", "release_month", "season",
            "release_date_actual", "release_country", "budget", "revenue", "profit", "roi",
            "budget_real", "revenue_real", "log_budget", "log_revenue", "log_multiple",
            "is_loss", "is_hit_5x", "is_blockbuster", "is_oscar_winner", "awards_count",
            "nominations_count", "is_afi_100", "is_top_grossing", "franchise_key",
            "genre", "primary_genre_tmdb", "mpaa", "mpaa_raw", "runtime_min", "imdb_score", "imdb_votes_k",
            "director", "writer", "star", "country", "company",
            "vote_average", "vote_count", "popularity", "imdb_rating", "imdb_votes",
            "metascore", "box_office_omdb"]
    return df[keep].sort_values(["cohort", "year", "title"]).reset_index(drop=True)


# Đọc bảng phân tích tổng hợp từ cache Parquet, hoặc dựng lại và xuất Parquet/CSV khi cần.
def load_all(rebuild=False):
    if rebuild or not ANALYSIS_TABLE_PATH.exists():
        table = build_analysis_table()
        table.to_parquet(ANALYSIS_TABLE_PATH, index=False)
        table.to_csv(ANALYSIS_TABLE_PATH.with_suffix(".csv"), index=False, encoding="utf-8-sig")
        return table
    return pd.read_parquet(ANALYSIS_TABLE_PATH)


# Nạp tập phân tích chính chỉ gồm cohort archive (Kaggle 1980-2001).
def load_main():
    """Tập phân tích chính: cohort archive 1980-2001."""
    df = load_all()
    return df[df["cohort"] == "archive"].reset_index(drop=True)


# Nạp toàn bộ phim lịch sử đến năm 2025 (archive + tmdb_historical), loại trừ cohort 2026 chưa chốt doanh thu.
def load_historical_all():
    """Tất cả 4.050 phim lịch sử 1925-2025 (archive + tmdb_historical), loại trừ 2026 right-censored."""
    df = load_all()
    return df[df["year"] <= 2025].reset_index(drop=True)


if __name__ == "__main__":
    t = load_all(rebuild=True)
    print(t["cohort"].value_counts().to_string())
    print(f"Total rows: {len(t)}")
    print(f"NaN budget_real: {t['budget_real'].isna().sum()}, NaN revenue_real: {t['revenue_real'].isna().sum()}")
    a = t[t["cohort"] == "archive"]
    print(f"archive: {len(a)} movies | year {a['year'].min()}-{a['year'].max()} | genre {a['genre'].notna().mean():.1%} | "
          f"month {a['release_month'].notna().mean():.1%} | mpaa {a['mpaa'].notna().mean():.1%} | "
          f"runtime {a['runtime_min'].notna().mean():.1%}")
    rec = t[t["cohort"] == "recent_2026"]
    print(f"recent_2026: {len(rec)} movies | years: {rec['year'].unique()}")
    hist = load_historical_all()
    print(f"historical_all (<=2025): {len(hist)} movies | min-max: {hist['year'].min()}-{hist['year'].max()}")
    print(f"[saved] {ANALYSIS_TABLE_PATH.name}")
