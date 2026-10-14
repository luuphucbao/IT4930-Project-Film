"""
P03 - Bảng phân tích dùng chung cho mọi script.

Hai cohort KHÔNG được trộn khi suy luận:
- archive     : 2,461 phim 1980-2001 (Kaggle Movie Industry, movie_key = tmdb_id).
                Có genre, MPAA, runtime, ngày công chiếu thật, đạo diễn, ngôi sao, hãng.
- recent_2026 : 158 phim TMDB phát hành 01-09/2026, crawl ngày 26/09/2026
                -> doanh thu có thể chưa chốt; popularity/metascore/OMDB chỉ có ở cohort này.

Gold đặt date_key = YYYY0101 cho phim archive (gold_builder.py), nên tháng phát hành
được khôi phục từ cột `released` ở Bronze (dòng Bronze = kaggle_key - 1).
"""
import numpy as np
import pandas as pd

from config import (ANALYSIS_TABLE_PATH, BASE_CPI_YEAR, BRONZE_DIR, CPI_U, GOLD_DIR,
                    HOLIDAY_MONTHS, MIN_BUDGET, SILVER_DIR, SUMMER_MONTHS)

MPAA_MAIN = ["G", "PG", "PG-13", "R"]


def _parse_release_month(released):
    text = released.astype(str).str.replace(r"\s*\(.*\)$", "", regex=True).str.strip()
    full = pd.to_datetime(text, format="%B %d, %Y", errors="coerce")
    month_only = pd.to_datetime(text, format="%B %Y", errors="coerce")
    return full, full.dt.month.fillna(month_only.dt.month)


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


def build_analysis_table():
    ff = pd.read_parquet(GOLD_DIR / "fact_box_office_financials.parquet")
    dm = pd.read_parquet(GOLD_DIR / "dim_movie.parquet")[
        ["movie_key", "title", "release_year", "release_date", "catalog_source", "runtime"]]

    df = ff[ff["budget"].notna() & ff["revenue"].notna() & (ff["budget"] >= MIN_BUDGET)]
    df = df.merge(dm, on="movie_key", how="left")
    df["cohort"] = np.where(df["catalog_source"] == "movielens_archive", "archive", "recent_2026")
    df = df.merge(_kaggle_metadata(), on="movie_key", how="left")

    is_arch = df["cohort"] == "archive"
    df["year"] = np.where(is_arch, df["kaggle_year"], df["release_year"]).astype(int)
    tmdb_month = pd.to_datetime(df["release_date"], errors="coerce").dt.month
    df.loc[~is_arch, "release_month"] = tmdb_month[~is_arch]
    df.loc[~is_arch, "runtime_min"] = df.loc[~is_arch, "runtime"]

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
            "genre", "mpaa", "mpaa_raw", "runtime_min", "imdb_score", "imdb_votes_k",
            "director", "writer", "star", "country", "company",
            "vote_average", "vote_count", "popularity", "imdb_rating", "imdb_votes",
            "metascore", "box_office_omdb"]
    return df[keep].sort_values(["cohort", "year", "title"]).reset_index(drop=True)


def load_all(rebuild=False):
    if rebuild or not ANALYSIS_TABLE_PATH.exists():
        table = build_analysis_table()
        table.to_parquet(ANALYSIS_TABLE_PATH, index=False)
        table.to_csv(ANALYSIS_TABLE_PATH.with_suffix(".csv"), index=False, encoding="utf-8-sig")
        return table
    return pd.read_parquet(ANALYSIS_TABLE_PATH)


def load_main():
    """Tập phân tích chính: cohort archive 1980-2001."""
    df = load_all()
    return df[df["cohort"] == "archive"].reset_index(drop=True)


if __name__ == "__main__":
    t = load_all(rebuild=True)
    print(t["cohort"].value_counts().to_string())
    a = t[t["cohort"] == "archive"]
    print(f"archive: year {a['year'].min()}-{a['year'].max()} | genre {a['genre'].notna().mean():.1%} | "
          f"month {a['release_month'].notna().mean():.1%} | mpaa {a['mpaa'].notna().mean():.1%} | "
          f"runtime {a['runtime_min'].notna().mean():.1%}")
    print(f"[saved] {ANALYSIS_TABLE_PATH.name}")
