"""Các hàm chuẩn bị dữ liệu cho thực nghiệm P04."""

import numpy as np
import pandas as pd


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


def make_regression_inputs(frame, candidate_names):
    """Tách đặc trưng hồi cứu, mục tiêu và metadata nguồn."""
    metadata = frame[[
        "movie_key", "title", "cohort", "year",
        "source_snapshot_id", "feature_version",
    ]].copy()
    X = frame[candidate_names].copy()
    y = np.log1p(frame["revenue"]).rename("target_log_revenue")
    return X, y, metadata
