"""Kiểm tra đặc trưng P02 và phạm vi dữ liệu P04."""

import json
from pathlib import Path

import pandas as pd


def audit_candidate_features(X_train, run_dir):
    """Thống kê đặc trưng train và đọc điều kiện bàn giao P02."""
    run_dir = Path(run_dir)

    policy_path = (
        run_dir / "features" / "p04_candidate_allowlist.json"
    )
    policy = json.loads(policy_path.read_text(encoding="utf-8"))

    if list(X_train.columns) != policy["candidate_features"]:
        raise ValueError("Danh sach cot khac voi ban giao P02.")

    summary = pd.DataFrame({
        "co_du_lieu": X_train.notna().sum(),
        "bi_thieu": X_train.isna().sum(),
        "ty_le_thieu_pct": (
            X_train.isna().mean() * 100
        ).round(2),
    })

    conditions = {}
    for feature in policy["features"]:
        conditions[feature["name"]] = feature["conditions"]

    return summary, policy, conditions


def count_trusted_franchise_movies(movie_keys, run_dir):
    """Đếm phim có mapping franchise P02 trong snapshot hiện tại.

    Đây là thống kê độ phủ; không chứng nhận thông tin trước cutoff.
    """
    path = (
        Path(run_dir)
        / "features"
        / "trusted_franchise_membership.parquet"
    )

    membership = pd.read_parquet(
        path,
        columns=["movie_key", "franchise_name"],
    )

    matched = membership.loc[
        membership["movie_key"].isin(movie_keys)
    ]

    return {
        "so_phim_duoc_kiem_tra": len(movie_keys),
        "so_phim_co_mapping": matched["movie_key"].nunique(),
        "so_cap_phim_franchise": len(matched),
    }