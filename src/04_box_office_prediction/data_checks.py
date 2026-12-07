# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/data_checks.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Kiểm tra chất lượng nguồn dữ liệu P01/P02/P03, xác minh vân tay định danh/khóa
#            huấn luyện, đối chiếu ngân sách và thống kê độ phủ đặc trưng cho phân hệ P04.
# ==============================================================================

"""Báo cáo kiểm tra nguồn, định danh và đặc trưng cho P04."""

import json
import hashlib
from numbers import Integral
from pathlib import Path

import numpy as np
import pandas as pd


TRAINING_KEY_SCHEME = "sha256-p04-movie-key-bigint-v1"


# Băm SHA-256 chuẩn hóa từng movie_key kiểu BIGINT và kiểm tra tính duy nhất để so khớp nhất quán
# giữa các snapshot.
def movie_key_hashes(keys):
    """Băm movie_key BIGINT nhất quán giữa các snapshot; không nhận ép kiểu mơ hồ."""
    hashes = []
    for key in keys:
        if (isinstance(key, (bool, np.bool_)) or not isinstance(key, Integral)
                or not -(2 ** 63) <= int(key) < 2 ** 63):
            raise ValueError("movie_key phai la BIGINT hop le, khong thieu va khong ep kieu.")
        canonical = f"p04-movie-key-bigint-v1:{int(key)}".encode("ascii")
        hashes.append(hashlib.sha256(canonical).hexdigest())
    if not hashes or len(set(hashes)) != len(hashes):
        raise ValueError("Danh sach movie_key rong hoac trung lap.")
    return sorted(hashes)


# Đóng gói danh sách mã băm movie_key tập train kèm tên lược đồ băm làm bằng chứng lưu trong bundle.
def training_key_evidence(keys):
    return {"scheme": TRAINING_KEY_SCHEME, "hashes": movie_key_hashes(keys)}


# Kiểm tra xem tập khóa validation có trùng với bằng chứng movie_key tập train trong bundle hay
# không.
def verify_training_key_overlap(bundle_data, validation_keys):
    """Phát hiện trùng khóa train/validation; None nghĩa là bundle cũ không có chứng cứ."""
    evidence = bundle_data.get("training_movie_keys")
    if evidence is None:
        return "unavailable"
    if not isinstance(evidence, dict) or evidence.get("scheme") != TRAINING_KEY_SCHEME:
        raise ValueError("Bang chung movie_key train co dinh dang khong duoc ho tro.")
    hashes = evidence.get("hashes")
    if (not isinstance(hashes, list) or not hashes
            or any(not isinstance(item, str) or len(item) != 64
                   or any(char not in "0123456789abcdef" for char in item) for item in hashes)
            or len(set(hashes)) != len(hashes)):
        raise ValueError("Bang chung movie_key train khong hop le.")
    counts = bundle_data.get("counts", {})
    if isinstance(counts, dict) and "train" in counts and counts["train"] != len(hashes):
        raise ValueError("So bang chung movie_key khong khop so phim train.")
    if validation_keys is None:
        raise ValueError("Can movie_key validation de doi chieu voi train.")
    if set(hashes).intersection(movie_key_hashes(validation_keys)):
        raise ValueError("movie_key validation trung voi phim train cua bundle.")
    return "verified_no_matching_movie_key"


# In thống kê tổng quan, tỷ lệ thiếu và phân bố các cột chính của bảng phân tích P03.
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



# In thống kê bảng đặc trưng ứng viên P02, phiên bản snapshot và thông tin bàn giao.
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
    


# Thực hiện ghép 1-1 bảng P03 với P02 theo movie_key và in báo cáo tỷ lệ khớp.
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


# Kiểm tra tính dương, hữu hạn và sự nhất quán giữa ngân sách P03 và budget_log1p của P02 trên tập
# phim ứng viên.
def validate_candidate_budgets(candidates):
    """Chặn ngân sách P02/P03 bất đồng ở các phim được đưa vào mô hình.

    P02 có thể thiếu ngân sách; các giá trị thiếu vẫn được xử lý trong fold.
    Các dòng đã cách ly định danh phải được loại trước khi gọi hàm này.
    """
    if not {"movie_key", "budget", "budget_log1p"}.issubset(candidates.columns):
        raise ValueError("Thieu cot ngan sach P02/P03 de doi chieu.")
    budget = pd.to_numeric(candidates["budget"], errors="raise").to_numpy(dtype=float)
    log_budget = pd.to_numeric(candidates["budget_log1p"], errors="raise").to_numpy(dtype=float)
    if not np.isfinite(budget).all() or (budget <= 0).any() or np.isinf(log_budget).any():
        raise ValueError("Ngan sach P03 phai duong, huu han; ngan sach P02 khong duoc vo cuc.")
    with np.errstate(over="ignore", invalid="ignore"):
        budget_p02 = np.expm1(log_budget)
    present = ~np.isnan(log_budget)
    mismatch = present & (~np.isfinite(budget_p02) | ~np.isclose(budget, budget_p02, rtol=1e-9, atol=0.01))
    if mismatch.any():
        keys = candidates.loc[mismatch, "movie_key"].head(5).tolist()
        raise ValueError(f"Ngan sach P02/P03 khong khop: {int(mismatch.sum())} phim; vi du movie_key {keys}.")


# Kiểm tra ma trận đặc trưng số không trùng chỉ mục/cột, không chứa vô cực và không để lọt các cột
# nhãn hậu phát hành.
def validate_enriched_features(features):
    """Kiểm tra X số, không chứa nhãn; để NaN thật cho imputer trong fold."""
    if not features.index.is_unique or not features.columns.is_unique:
        raise ValueError("Chi muc/cot dac trung bi trung.")
    forbidden = {"revenue", "revenue_real", "roi", "profit", "is_blockbuster", "vote_count", "imdb_rating"}
    if set(features.columns) & forbidden:
        raise ValueError("Nhan/hau phat hanh lot vao X.")
    if np.isinf(features.to_numpy(dtype=float)).any():
        raise ValueError("Dac trung bo sung co vo cuc.")
    for column in features:
        if column != "genre_count" and column.startswith(("genre_", "primary_genre_", "mpaa_", "is_")):
            if not features[column].dropna().isin([0.0, 1.0]).all():
                raise ValueError(f"Co nhi phan khong hop le: {column}")


# Thống kê tỷ lệ dữ liệu thiếu thực tế của từng đặc trưng theo từng tập và cohort trước bước điền
# thiếu.
def enriched_feature_coverage(original, train, valid, train_meta, valid_meta):
    """Báo tỷ lệ thiếu thật theo tập/cohort, trước khi impute."""
    result = []
    for split, features, metadata in (("train", train, train_meta), ("validation", valid, valid_meta)):
        for cohort in ["all"] + sorted(metadata.cohort.unique()):
            index = metadata.index if cohort == "all" else metadata.index[metadata.cohort.eq(cohort)]
            for name in features:
                before = original.loc[index, name] if name in original else None
                result.append({"split": split, "cohort": cohort, "feature": name, "count": len(index),
                               "missing_before_pct": float(before.isna().mean() * 100) if before is not None else None,
                               "missing_after_pct": float(features.loc[index, name].isna().mean() * 100)})
    return result


# Trả về đường dẫn các tệp phụ (P03 suspects, Silver Kaggle, Gold dim_movie) dùng cho kiểm tra định
# danh.
def identity_input_paths(input_root):
    """Các nguồn phụ được dùng để kiểm tra và cách ly định danh."""
    from . import config

    root = Path(input_root)
    return {
        "p03_suspects": config.ensure_p03_suspects(root, require_exists=False),
        "silver_kaggle": root / "data" / "02_silver" / "silver_kaggle_movie.parquet",
        "gold_movies": root / "data" / "03_gold" / "dim_movie.parquet",
    }


# Đối chiếu mã băm SHA-256 của các tệp nguồn định danh với fingerprint đã lưu trong bundle.
def verify_identity_inputs(bundle_data, input_root):
    """Kiểm tra nguồn phụ nếu bundle có lưu fingerprint; bundle cũ giữ tương thích."""
    import hashlib

    expected = bundle_data.get("identity_inputs")
    if expected is None:
        return
    paths = identity_input_paths(input_root)
    if not isinstance(expected, dict) or set(expected) != set(paths):
        raise ValueError("Bundle thieu fingerprint nguon dinh danh.")
    for name, path in paths.items():
        digest = hashlib.sha256()
        with path.open("rb") as file:
            for chunk in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(chunk)
        metadata = expected[name]
        if not isinstance(metadata, dict) or digest.hexdigest() != metadata.get("sha256"):
            raise ValueError(f"Du lieu dinh danh {name} khac ban huan luyen.")


# Đối chiếu bảng đã ghép với danh sách cảnh báo định danh P03 và trả về các phim bị gắn cờ.
def report_suspects(merged, project_root):
    from . import config

    suspects_path = config.ensure_p03_suspects(project_root)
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


# So sánh ngân sách P03 với ngân sách quy đổi từ budget_log1p của P02 để phát hiện sai lệch lớn.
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
    


# In bảng số lượng và tỷ lệ phần trăm thiếu của các đặc trưng ứng viên P02 theo từng cohort.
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
    


# Đối chiếu định danh phim nghi vấn với bảng Silver Kaggle và Gold dim_movie để phát hiện lệch tên,
# năm hoặc ngân sách.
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


# Kiểm tra danh sách cột X_train khớp hợp đồng allowlist P02 và in thống kê phân bố cơ bản trên tập
# train.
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


# Đếm số phim trong tập khóa đầu vào có ánh xạ franchise tin cậy từ snapshot P02.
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
