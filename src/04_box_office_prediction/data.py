"""Các hàm chuẩn bị dữ liệu cho thực nghiệm P04."""

import numpy as np
import pandas as pd


def load_raw_data(*, p03_path=None, p02_run=None):
    """Nạp trực tiếp bảng P03 và bảng đặc trưng P02 với tự động định vị zero-config."""
    from . import config
    resolved_p03 = config.ensure_p03_path(p03_path)
    resolved_p02 = config.ensure_p02_run(p02_run)
    df3 = pd.read_parquet(resolved_p03)
    df2 = pd.read_parquet(resolved_p02 / "features" / "p04_candidate_features.parquet")
    return df3, df2


def open_gold_catalog(*, input_root=None, tables=None):
    """Mở DuckDB trong bộ nhớ, đọc trực tiếp Gold Parquet, không sửa dữ liệu P01.

    Dùng ``with open_gold_catalog() as connection`` để tự đóng kết nối.
    Chỉ tạo views; không cần CSDL DuckDB chứa đường dẫn từ máy khác.
    """
    import duckdb
    from . import config

    paths = config.gold_table_paths(input_root, tables=tables)
    connection = duckdb.connect(":memory:")
    try:
        for name, path in paths.items():
            connection.read_parquet(str(path)).create_view(name)
    except Exception:
        connection.close()
        raise
    return connection


def split_regression_data(
    X,
    y,
    metadata,
    *,
    train_end_year,
    validation_end_year,
    test_end_year,
):
    """Chia dữ liệu theo năm, giữ nguyên giá trị thiếu trong X."""

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    require(
        train_end_year < validation_end_year < test_end_year,
        "Cac moc nam phai tang dan.",
    )
    require(
        X.index.equals(y.index) and X.index.equals(metadata.index),
        "Chi muc X, y va metadata khong khop.",
    )
    require(X.index.is_unique, "Chi muc dong bi trung.")
    require(
        metadata["movie_key"].notna().all()
        and metadata["movie_key"].is_unique,
        "Ma phim bi thieu hoac trung.",
    )

    years = metadata["year"]
    require(
        np.isfinite(years.to_numpy(dtype=float)).all()
        and years.le(test_end_year).all(),
        "Nam bi thieu, vo cuc hoac vuot pham vi thuc nghiem.",
    )

    masks = {
        "train": years.le(train_end_year),
        "validation": years.between(
            train_end_year + 1, validation_end_year
        ),
        "test": years.between(
            validation_end_year + 1, test_end_year
        ),
    }

    splits = {}
    for name, mask in masks.items():
        X_part = X.loc[mask].copy()
        y_part = y.loc[mask].copy()
        meta_part = metadata.loc[mask].copy()
        meta_part["split"] = name

        require(not X_part.empty, f"Tap {name} rong.")
        require(
            not np.isinf(X_part.to_numpy(dtype=float)).any(),
            f"Tap {name} co dac trung vo cuc.",
        )
        require(
            np.isfinite(y_part.to_numpy(dtype=float)).all(),
            f"Tap {name} co muc tieu thieu/vo cuc.",
        )

        splits[name] = {
            "X": X_part,
            "y": y_part,
            "metadata": meta_part,
        }

    keys = pd.concat([
        part["metadata"]["movie_key"] for part in splits.values()
    ])
    require(
        len(keys) == len(metadata) and keys.is_unique,
        "Chia tap lam mat phim hoac trung phim.",
    )
    require(
        splits["train"]["metadata"]["year"].max()
        < splits["validation"]["metadata"]["year"].min()
        and splits["validation"]["metadata"]["year"].max()
        < splits["test"]["metadata"]["year"].min(),
        "Thu tu thoi gian khong hop le.",
    )
    require(
        not splits["train"]["X"].isna().all().any(),
        "Train co dac trung thieu hoan toan.",
    )

    return splits

def select_historical_candidates(merged, hold_keys, *, end_year):
    """Giữ phim lịch sử ngoài danh sách đang rà soát định danh."""
    return merged.loc[
        merged["year"].le(end_year) & ~merged["movie_key"].isin(hold_keys)
    ].copy()


def enrich_candidate_dataframe(df):
    """Làm giàu và vá lỗi thiếu nhân tạo cho tập candidate từ P03/Gold."""
    res = df.copy()
    if "release_month" in res.columns:
        month = pd.to_numeric(res["release_month"], errors="coerce").fillna(6.0)
        sin_val = np.sin(2 * np.pi * month / 12.0)
        cos_val = np.cos(2 * np.pi * month / 12.0)
        is_summer = month.isin([5, 6, 7]).astype(float)

        if "release_month_sin" in res.columns:
            res["release_month_sin"] = res["release_month_sin"].fillna(sin_val).astype(float)
        else:
            res["release_month_sin"] = sin_val

        if "release_month_cos" in res.columns:
            res["release_month_cos"] = res["release_month_cos"].fillna(cos_val).astype(float)
        else:
            res["release_month_cos"] = cos_val

        if "is_summer_release" in res.columns:
            res["is_summer_release"] = res["is_summer_release"].fillna(is_summer).astype(float)
        else:
            res["is_summer_release"] = is_summer

        res["is_holiday_release"] = month.isin([11, 12]).astype(float)

    if "runtime_min" in res.columns:
        if "runtime_minutes" in res.columns:
            res["runtime_minutes"] = res["runtime_minutes"].fillna(res["runtime_min"]).astype(float)
        else:
            res["runtime_minutes"] = res["runtime_min"].astype(float)

    if "budget_per_minute" in res.columns and "budget" in res.columns and "runtime_minutes" in res.columns:
        budget_num = pd.to_numeric(res["budget"], errors="coerce").fillna(0.0)
        runtime_num = pd.to_numeric(res["runtime_minutes"], errors="coerce").fillna(100.0).clip(lower=1.0)
        calc_bpm = budget_num / runtime_num
        res["budget_per_minute"] = res["budget_per_minute"].fillna(calc_bpm).astype(float)

    standard_genres = [
        "Action", "Adventure", "Animation", "Comedy", "Crime", "Documentary",
        "Drama", "Family", "Fantasy", "History", "Horror", "Music",
        "Mystery", "Romance", "Science Fiction", "Thriller", "War", "Western", "TV Movie"
    ]
    if "genre" in res.columns or "primary_genre_tmdb" in res.columns:
        g_series = res["genre"].fillna("") if "genre" in res.columns else pd.Series("", index=res.index)
        if "primary_genre_tmdb" in res.columns:
            g_series = g_series.astype(str) + " " + res["primary_genre_tmdb"].fillna("").astype(str)
        for g in standard_genres:
            col_name = "genre_" + g.lower().replace(" ", "_")
            res[col_name] = g_series.str.contains(g, case=False, na=False).astype(float)

    if "country" in res.columns:
        res["is_us_production"] = (res["country"].fillna("") == "United States").astype(float)
    if "year" in res.columns:
        res["year_norm"] = ((pd.to_numeric(res["year"], errors="coerce").fillna(2000.0) - 1920.0) / 100.0).astype(float)

    return res


def make_regression_inputs(frame, candidate_names, *, enrich=False):
    """Tách đặc trưng hồi cứu, mục tiêu và metadata nguồn."""
    metadata = frame[[
        "movie_key", "title", "cohort", "year",
        "source_snapshot_id", "feature_version",
    ]].copy()
    working_frame = enrich_candidate_dataframe(frame) if enrich else frame
    X = working_frame[candidate_names].copy()
    if "is_summer_release" in X.columns:
        X["is_summer_release"] = pd.to_numeric(X["is_summer_release"], errors="coerce").astype(float)
    y = np.log1p(frame["revenue"]).rename("target_log_revenue")
    return X, y, metadata
