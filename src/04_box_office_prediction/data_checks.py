"""Báo cáo kiểm tra nguồn, định danh và đặc trưng cho P04."""

import json
from pathlib import Path

import numpy as np
import pandas as pd


def report_p03(df):
    print("So dong, so cot:", df.shape)
    print("So ma phim bi thieu:", df["movie_key"].isna().sum())
    print("So ma phim bi trung:", df["movie_key"].duplicated().sum())

    columns = [
        "movie_key",
        "title",
        "cohort",
        "year",
        "budget",
        "revenue",
        "budget_real",
        "revenue_real",
        "genre",
        "runtime_min",
    ]

    print("\n5 phim dau tien:")
    print(df[columns].head().to_string(index=False))

    print("\nSo phim theo nhom du lieu:")
    print(df["cohort"].value_counts(dropna=False))

    print("\nSo gia tri thieu trong cac cot dang xem:")
    print(df[columns].isna().sum())
    
    numeric_columns = [
        "budget",
        "revenue",
        "budget_real",
        "revenue_real",
        "runtime_min",
    ]

    print("\nThong ke cac cot so:")
    print(df[numeric_columns].describe().to_string())

    print("\nSo gia tri khong hop le:")
    for column in numeric_columns:
        values = df[column]
        nonfinite = (~np.isfinite(values)).sum()
        nonpositive = (values <= 0).sum()
        print(
            f"{column}: "
            f"thieu/vo cuc={nonfinite}, "
            f"nho hon hoac bang 0={nonpositive}"
        )

    print("\nKhoang nam theo nhom du lieu:")
    print(
        df.groupby("cohort")["year"]
        .agg(["count", "min", "max"])
        .to_string()
    )



def report_p02(p02, candidate_names, handoff):
    print("\n--- DU LIEU UNG VIEN P02 ---")
    print("So dong, so cot:", p02.shape)
    print("So ma phim bi thieu:", p02["movie_key"].isna().sum())
    print("So ma phim bi trung:", p02["movie_key"].duplicated().sum())

    print("\nPhien ban du lieu:")
    print(
        p02[["source_snapshot_id", "feature_version"]]
        .drop_duplicates()
        .to_string(index=False)
    )

    print("\nMuc do thieu du lieu cua tung dac trung:")
    summary = pd.DataFrame({
        "non_null": p02[candidate_names].notna().sum(),
        "missing": p02[candidate_names].isna().sum(),
        "missing_pct": (
            p02[candidate_names].isna().mean() * 100
        ).round(2),
    })
    print(summary.to_string())

    audit = handoff["temporal_audit"]
    print("\nTrang thai dac trung:", audit["candidate_status"])
    print("Chung nhan du bao truoc cong chieu:", audit["predictive_status"])
    


def report_join(df, p02):
    # Giữ các phim P03, bổ sung đặc trưng P02 theo mã phim.
    merged = df.merge(
        p02,
        on="movie_key",
        how="left",
        validate="one_to_one",
        indicator="p02_match",
    )

    print("\n--- KIEM TRA GHEP P03 VOI P02 ---")
    print("So phim P03 truoc khi ghep:", len(df))
    print("So dong sau khi ghep:", len(merged))
    print("So ma phim bi trung:", merged["movie_key"].duplicated().sum())

    print("\nTinh trang ghep:")
    print(merged["p02_match"].value_counts().to_string())

    unmatched = merged.loc[
        merged["p02_match"] == "left_only",
        ["movie_key", "title", "cohort"],
    ]

    if unmatched.empty:
        print("\nTat ca phim P03 deu tim thay ma tuong ung trong P02.")
    else:
        print("\nCac phim chua tim thay trong P02:")
        print(unmatched.to_string(index=False))
        
    return merged


def report_suspects(merged, project_root):
    suspects_path = (
        project_root
        / "src"
        / "03_eda_analytics"
        / "extra"
        / "outputs"
        / "er_suspects.csv"
    )
    suspects = pd.read_csv(suspects_path)

    flagged = merged[
        ["movie_key", "title", "year", "cohort"]
    ].merge(
        suspects[["movie_key", "kaggle_name"]],
        on="movie_key",
        how="inner",
        validate="one_to_one",
    )

    print("\n--- DOI CHIEU DANH SACH NGHI GHEP SAI CUA P03 ---")
    print("So dong trong danh sach canh bao:", len(suspects))
    print("So phim hien tai co ma nam trong danh sach:", len(flagged))
    print(flagged.to_string(index=False))
    
    return suspects, flagged


def report_budget(merged, suspects):
     # Đối chiếu ngân sách danh nghĩa, cùng đơn vị USD.
    budget_check = merged[
        ["movie_key", "title", "year", "cohort", "budget", "budget_log1p"]
    ].copy()

    budget_check["budget_p02"] = np.expm1(
        budget_check["budget_log1p"]
    )
    budget_check["in_p03_warning_list"] = budget_check[
        "movie_key"
    ].isin(suspects["movie_key"])

    has_both = (
        budget_check["budget"].notna()
        & budget_check["budget_p02"].notna()
    )

    same_budget = np.isclose(
        budget_check["budget"],
        budget_check["budget_p02"],
        rtol=1e-9,
        atol=0.01,
    )

    differences = budget_check.loc[
        has_both & ~same_budget,
        [
            "movie_key", "title", "year", "cohort",
            "budget", "budget_p02", "in_p03_warning_list",
        ],
    ]

    print("\n--- DOI CHIEU NGAN SACH P03 VA P02 ---")
    print("So phim co ngan sach o ca hai nguon:", int(has_both.sum()))
    print("So phim thieu ngan sach P02:",
          int(budget_check["budget_p02"].isna().sum()))
    print("So phim co ngan sach khac nhau:", len(differences))
    print(differences.to_string(index=False))
    


def report_feature_coverage(merged, candidate_names):
    print("\n--- THIEU DAC TRUNG P02 TREN TAP SAU GHEP ---")

    for cohort, group in merged.groupby("cohort"):
        print(f"\nNhom: {cohort} | So phim: {len(group)}")

        coverage = pd.DataFrame({
            "co_du_lieu": group[candidate_names].notna().sum(),
            "bi_thieu": group[candidate_names].isna().sum(),
            "ty_le_thieu_pct": (
                group[candidate_names].isna().mean() * 100
            ).round(2),
        })
        print(coverage.to_string())

        complete_count = group[candidate_names].notna().all(axis=1).sum()
        print("So phim du ca 11 dac trung:", int(complete_count))

    total_complete = merged[candidate_names].notna().all(axis=1).sum()
    print("\nTong so phim du ca 11 dac trung:", int(total_complete))
    print("Tong so phim thieu it nhat mot dac trung:",
          int(len(merged) - total_complete))
    


def report_identity(merged, flagged, project_root):
    # Giữ mọi dòng Kaggle ứng với mã cảnh báo để thấy các ánh xạ trùng.
    kaggle = pd.read_parquet(
        project_root / "data" / "02_silver" / "silver_kaggle_movie.parquet",
        columns=["tmdb_id", "name", "year", "budget", "gross"],
    )
    kaggle = kaggle.loc[kaggle["tmdb_id"].notna()].copy()
    kaggle["tmdb_id"] = kaggle["tmdb_id"].astype("int64")

    kaggle = kaggle.rename(columns={
        "tmdb_id": "movie_key",
        "name": "kaggle_name_current",
        "year": "kaggle_year",
        "budget": "kaggle_budget",
        "gross": "kaggle_gross",
    })

    flagged_current = merged.loc[
        merged["movie_key"].isin(flagged["movie_key"]),
        ["movie_key", "title", "year", "budget", "revenue"],
    ]

    source_check = flagged_current.merge(
        kaggle,
        on="movie_key",
        how="left",
        validate="one_to_many",
        indicator="kaggle_match",
    )

    print("\n--- DOI CHIEU CANH BAO VOI KAGGLE HIEN TAI ---")
    print(
        source_check.sort_values(["movie_key", "kaggle_year"])
        .to_string(index=False)
    )

    print("\nSo dong Kaggle ung voi tung ma canh bao:")
    print(
        source_check.groupby("movie_key")["kaggle_name_current"]
        .count()
        .to_string()
    )
    
    gold_movies = pd.read_parquet(
        project_root / "data" / "03_gold" / "dim_movie.parquet",
        columns=["movie_key", "title", "release_year"],
    ).rename(columns={
        "title": "gold_title",
        "release_year": "gold_year",
    })

    identity_check = flagged[
        ["movie_key", "title", "year", "cohort"]
    ].merge(
        gold_movies,
        on="movie_key",
        how="left",
        validate="one_to_one",
    )

    has_years = (
        identity_check["year"].notna()
        & identity_check["gold_year"].notna()
    )
    identity_check["year_differs"] = (
        has_years
        & identity_check["year"].ne(identity_check["gold_year"])
    )

    print("\n--- DOI CHIEU DINH DANH P03 VOI GOLD ---")
    print(identity_check.to_string(index=False))
    print(
        "So phim co nam P03 khac Gold:",
        int(identity_check["year_differs"].sum()),
    )
    
    # Quy tắc tạm thời cho snapshot đã đối chiếu:
    # cách ly phim archive có cảnh báo và còn ánh xạ Kaggle.
    current_kaggle_keys = source_check.loc[
        source_check["kaggle_match"] == "both",
        "movie_key",
    ].unique()

    review = identity_check.copy()
    review["hold_for_review"] = (
        review["cohort"].eq("archive")
        & review["movie_key"].isin(current_kaggle_keys)
    )

    hold_keys = review.loc[
        review["hold_for_review"], "movie_key"
    ]

    print("\n--- CAC PHIM TAM CACH LY DE KIEM TRA DINH DANH ---")
    print(
        review.loc[
            review["hold_for_review"],
            ["movie_key", "title", "year", "gold_year"],
        ].to_string(index=False)
    )
    print("So phim tam cach ly:", len(hold_keys))

    return hold_keys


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