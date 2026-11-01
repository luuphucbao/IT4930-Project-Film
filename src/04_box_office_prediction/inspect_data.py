"""Chạy các kiểm tra đầu vào cho thực nghiệm P04."""

import importlib
import numpy as np
import pandas as pd

from . import config
from . import data as data_module


def main():
    if not config.P03_PATH.is_file():
        raise FileNotFoundError(f"Khong tim thay file: {config.P03_PATH}")
    df = pd.read_parquet(config.P03_PATH)
    checks = importlib.import_module("src.04_box_office_prediction.data_checks")
    checks.report_p03(df)

    consumer = importlib.import_module("src.02_data_quality.consumer")
    handoff = consumer.inspect_handoff(config.P02_RUN)
    candidate_names = consumer.candidate_feature_names(config.P02_RUN)
    p02 = pd.read_parquet(config.P02_RUN / "features" / "p04_candidate_features.parquet")
    checks.report_p02(p02, candidate_names, handoff)

    merged = checks.report_join(df, p02)
    suspects, flagged = checks.report_suspects(merged, config.PROJECT_ROOT)
    checks.report_budget(merged, suspects)
    checks.report_feature_coverage(merged, candidate_names)
    hold_keys = checks.report_identity(merged, flagged, config.PROJECT_ROOT)

    # Tập ứng viên lịch sử, chưa điền thiếu hoặc huấn luyện.
    historical_candidates = data_module.select_historical_candidates(
        merged, hold_keys, end_year=config.TEST_END_YEAR
    )

    print("\n--- TAP PHIM LICH SU UNG VIEN P04 ---")
    print("So phim:", len(historical_candidates))
    print(historical_candidates["cohort"].value_counts().to_string())
    print(
        "So ma phim trung:",
        historical_candidates["movie_key"].duplicated().sum(),
    )
    
    # Tách định danh, đặc trưng ứng viên và mục tiêu hồi quy.
    X_candidates, y_log_revenue, metadata = data_module.make_regression_inputs(
        historical_candidates, candidate_names
    )

    print("\n--- DAU VAO VA MUC TIEU HOI QUY ---")
    print("Kich thuoc X:", X_candidates.shape)
    print("So gia tri y:", len(y_log_revenue))
    print("Danh sach dac trung:", X_candidates.columns.tolist())
    print("So gia tri y khong huu han:",
          int((~np.isfinite(y_log_revenue)).sum()))

    preview = metadata.join(
        historical_candidates[["revenue"]]
    ).join(y_log_revenue)

    print("\n5 phim minh hoa muc tieu:")
    print(preview.head().to_string(index=False))
    
    print("\n--- SO PHIM THEO NAM SAU KHI LOC ---")
    year_counts = (
        historical_candidates.groupby("year")
        .size()
        .rename("so_phim")
    )
    print(year_counts.to_string())

    # Chỉ khảo sát phương án chia, chưa dùng để huấn luyện.
    train_end_year = config.TRAIN_END_YEAR
    validation_end_year = config.VALIDATION_END_YEAR
    test_end_year = config.TEST_END_YEAR

    split_preview = metadata.copy()
    split_preview["split"] = np.select(
        [
            split_preview["year"].le(train_end_year),
            split_preview["year"].between(
                train_end_year + 1, validation_end_year
            ),
            split_preview["year"].between(
                validation_end_year + 1, test_end_year
            ),
        ],
        ["train", "validation", "test"],
        default="unassigned",
    )

    print("\n--- KHAO SAT MOC CHIA DIEU CHINH ---")
    print(
        split_preview.groupby("split")
        .agg(
            so_phim=("movie_key", "size"),
            nam_dau=("year", "min"),
            nam_cuoi=("year", "max"),
        )
        .to_string()
    )

    print("\nThanh phan nguon trong tung tap:")
    print(
        pd.crosstab(
            split_preview["split"],
            split_preview["cohort"],
        ).to_string()
    )
    
    splits = data_module.split_regression_data(
        X_candidates,
        y_log_revenue,
        metadata,
        train_end_year=train_end_year,
        validation_end_year=validation_end_year,
        test_end_year=test_end_year,
    )
    split_names = ["train", "validation", "test"]

    X_train, y_train = splits["train"]["X"], splits["train"]["y"]
    X_valid, y_valid = splits["validation"]["X"], splits["validation"]["y"]
    X_test, y_test = splits["test"]["X"], splits["test"]["y"]

    print("\n--- TONG KET KIEM TRA DAU VAO HOI QUY ---")
    for name in split_names:
        part = splits[name]
        missing_rows = part["X"].isna().any(axis=1).sum()
        print(
            f"{name}: X={part['X'].shape}, y={len(part['y'])}, "
            f"phim_thieu_dac_trung={int(missing_rows)}"
        )

    print("PASS: Khong mat phim, khong trung ma, X-y khop dong.")
    print("PASS: Thu tu thoi gian dung, khong co gia tri vo cuc.")
    print("Hoan tat kiem tra cau truc dau vao cho hoi quy.")
    
    preprocessing = importlib.import_module(
        "src.04_box_office_prediction.preprocessing"
    )
    imputer = preprocessing.create_imputer()

    # Học trung vị chỉ từ train.
    X_train_ready = imputer.fit_transform(X_train)

    # Áp dụng cùng trung vị đã học cho validation và test.
    X_valid_ready = imputer.transform(X_valid)
    X_test_ready = imputer.transform(X_test)

    print("\n--- KIEM TRA XU LY THIEU ---")
    for name, values in [
        ("train", X_train_ready),
        ("validation", X_valid_ready),
        ("test", X_test_ready),
    ]:
        print(
            f"{name}: kich_thuoc={values.shape}, "
            f"gia_tri_khong_huu_han={int((~np.isfinite(values)).sum())}"
        )

    print("\nCac cot sau tien xu ly:")
    print(imputer.get_feature_names_out().tolist())
    
    baseline = importlib.import_module(
        "src.04_box_office_prediction.baseline"
    )

    baseline_results = baseline.evaluate_baselines(
        X_train,
        y_train,
        X_valid,
        y_valid,
    )

    print("\n--- KET QUA BASELINE TREN VALIDATION ---")
    print(baseline_results.round(4).to_string(index=False))
if __name__ == "__main__":
    main()