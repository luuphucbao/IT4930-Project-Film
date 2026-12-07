# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/inspect_data.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Kịch bản CLI kiểm tra toàn diện dữ liệu đầu vào P02/P03, định danh, ngân sách, độ
#            phủ đặc trưng và chạy các bước khảo sát mô hình cơ sở cho P04.
# ==============================================================================

"""Chạy các kiểm tra đầu vào cho thực nghiệm P04."""

import importlib
import argparse
import numpy as np
import pandas as pd

from . import config
from . import data as data_module


# Phân tích tham số dòng lệnh để chọn snapshot đồng bộ, mốc thời gian và chế độ kiểm tra/chọn mô
# hình.
def parse_args(argv=None):
    """Select one synchronized snapshot and explicit retrospective cutoffs."""
    # Phân tích chuỗi fold dạng FIT_END:CHECK_START:CHECK_END thành bộ ba số nguyên.
    def parse_fold(value):
        try:
            fields = value.split(":")
            if len(fields) != 3:
                raise ValueError
            return tuple(int(field) for field in fields)
        except ValueError as exc:
            raise argparse.ArgumentTypeError("Fold can dang FIT_END:CHECK_START:CHECK_END.") from exc

    parser = argparse.ArgumentParser(description="Kiem tra va nghien cuu dau vao P04.")
    parser.add_argument("--model-selection", action="store_true")
    final = parser.add_mutually_exclusive_group()
    final.add_argument("--final-test-huber", action="store_true")
    final.add_argument("--final-test-catboost", action="store_true")
    parser.add_argument("--input-root", help="Thu muc goc nguon P01/P03 dong bo.")
    parser.add_argument("--p03-path", help="Duong dan parquet bang phan tich P03.")
    parser.add_argument("--p02-run", help="Thu muc ban ban giao P02 hop le.")
    parser.add_argument("--train-end-year", type=int)
    parser.add_argument("--validation-end-year", type=int)
    parser.add_argument("--test-end-year", type=int)
    parser.add_argument("--fold", type=parse_fold, action="append", dest="fold_periods",
                        help="Fold FIT_END:CHECK_START:CHECK_END; lap lai it nhat hai lan.")
    args = parser.parse_args(argv)
    sources = (args.input_root, args.p03_path, args.p02_run)
    if any(sources) and not all(sources):
        parser.error("Can cung cap dong thoi --input-root, --p03-path va --p02-run de chon snapshot dong bo.")
    try:
        config.configure(input_root=args.input_root, p03_path=args.p03_path, p02_run=args.p02_run,
                         train_end_year=args.train_end_year, validation_end_year=args.validation_end_year,
                         test_end_year=args.test_end_year, fold_periods=args.fold_periods)
    except ValueError as exc:
        parser.error(str(exc))
    return args


# Điều phối toàn bộ quy trình kiểm tra dữ liệu P03/P02, đối chiếu định danh, ngân sách và chạy khảo
# sát hồi cứu theo tham số CLI.
def main(args=None):
    if args is None:
        args = parse_args()
    config.resolve_inputs()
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
    if not merged["p02_match"].eq("both").all():
        raise ValueError("Co phim P03 khong tim thay ma tuong ung trong snapshot P02.")
    suspects, flagged = checks.report_suspects(merged, config.INPUT_ROOT)
    checks.report_budget(merged, suspects)
    checks.report_feature_coverage(merged, candidate_names)
    hold_keys = checks.report_identity(merged, flagged, config.INPUT_ROOT)

    # Tập ứng viên lịch sử, chưa điền thiếu hoặc huấn luyện.
    historical_candidates = data_module.select_historical_candidates(
        merged, hold_keys, end_year=config.TEST_END_YEAR
    )
    checks.validate_candidate_budgets(historical_candidates)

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
    
    classification = importlib.import_module(
        "src.04_box_office_prediction.classification"
    )

    y_high_roi = classification.create_high_roi_labels(
        historical_candidates
    )

    y_class_train = y_high_roi.loc[X_train.index]
    y_class_valid = y_high_roi.loc[X_valid.index]

    print("\n--- PHAN BO NHAN PHAN LOAI ---")
    for name, labels in [
        ("train", y_class_train),
        ("validation", y_class_valid),
    ]:
        counts = labels.value_counts().reindex([0, 1], fill_value=0)
        print(
            f"{name}: tong={len(labels)}, "
            f"nhan_0={counts[0]}, nhan_1={counts[1]}, "
            f"ty_le_nhan_1={labels.mean() * 100:.2f}%"
        )

    classification_results = (
        classification.evaluate_classification_baselines(
            X_train,
            y_class_train,
            X_valid,
            y_class_valid,
        )
    )

    print("\n--- BASELINE PHAN LOAI TREN VALIDATION ---")
    print(classification_results.round(4).to_string(index=False))
    
    experiments = importlib.import_module(
        "src.04_box_office_prediction.experiments"
    )

    regression_models, classification_models, missing = (
        experiments.build_models()
    )

    print("\n--- CAC THU VIEN MO HINH CHUA CAI ---")
    if missing:
        print(", ".join(missing))
    else:
        print("Da co LightGBM, CatBoost va XGBoost.")

    regression_comparison = experiments.compare_regression(
        regression_models,
        X_train,
        y_train,
        X_valid,
        y_valid,
    )

    classification_comparison = experiments.compare_classification(
        classification_models,
        X_train,
        y_class_train,
        X_valid,
        y_class_valid,
    )

    print("\n--- SO SANH HOI QUY TREN VALIDATION ---")
    print(regression_comparison.round(4).to_string(index=False))

    print("\n--- SO SANH PHAN LOAI TREN VALIDATION ---")
    print(classification_comparison.round(4).to_string(index=False))
    
    feature_summary, policy, conditions = (
        checks.audit_candidate_features(
            X_train,
            config.P02_RUN,
        )
    )

    print("\n--- DAC TRUNG P02 TREN TRAIN ---")
    print(feature_summary.to_string())

    print("\nTrang thai ung vien:", policy["status"])
    print("Trang thai du bao:", policy["predictive_status"])

    print("\n--- DIEU KIEN SU DUNG TUNG DAC TRUNG ---")
    for feature_name, feature_conditions in conditions.items():
        print(f"\n{feature_name}:")
        for condition in feature_conditions:
            print(f"  - {condition}")

    franchise_coverage = checks.count_trusted_franchise_movies(
        splits["train"]["metadata"]["movie_key"],
        config.P02_RUN,
    )

    print("\n--- DO PHU FRANCHISE P02 TREN TRAIN ---")
    for key, value in franchise_coverage.items():
        print(f"{key}: {value}")

    print(
        "\nLuu y: mapping franchise la snapshot, "
        "chua chung nhan truoc thoi diem du bao."
    )
    
    history_audit = importlib.import_module(
        "src.04_box_office_prediction.history_audit"
    )

    person_coverage = history_audit.report_person_coverage(
        splits["train"]["metadata"]["movie_key"],
        config.INPUT_ROOT,
    )

    print("\n--- DO PHU NHAN SU CHO STAR POWER TREN TRAIN ---")
    for key, value in person_coverage.items():
        print(f"{key}: {value}")    
        
    prior_revenue_coverage, star_power_candidates = (
        history_audit.report_prior_revenue_coverage(
            splits["train"]["metadata"],
            config.INPUT_ROOT,
            exclude_keys=hold_keys,
        )
    )

    print("\n--- DO PHU LICH SU DOANH THU TREN TRAIN ---")
    for key, value in prior_revenue_coverage.items():
        print(f"{key}: {value}")

    print(
        "Luu y: nam phat hanh som hon chua chung minh "
        "doanh thu da duoc biet truoc cutoff."
    )
    
    print("\n--- STAR POWER UNG VIEN: 5 PHIM DAU ---")
    print(star_power_candidates.head().to_string(index=False))

    print("\nSo ma phim bi trung:")
    print(star_power_candidates["movie_key"].duplicated().sum())
    
    valid_history_summary, valid_star_candidates, valid_history = (
        history_audit.report_prior_revenue_coverage(
            splits["validation"]["metadata"],
            config.INPUT_ROOT,
            exclude_keys=hold_keys,
            max_history_year=config.TRAIN_END_YEAR,
            return_history=True,
        )
    )

    print("\n--- STAR POWER UNG VIEN TREN VALIDATION ---")
    print("Nam lich su muon nhat:", config.TRAIN_END_YEAR)

    for key, value in valid_history_summary.items():
        print(f"{key}: {value}")

    print("So ma phim bi trung:",
          valid_star_candidates["movie_key"].duplicated().sum())
    
    franchise_history_summary, franchise_history = (
        history_audit.report_franchise_history(
            splits["train"]["metadata"],
            config.P02_RUN,
            config.INPUT_ROOT,
            exclude_keys=hold_keys,
        )
    )

    print("\n--- LICH SU FRANCHISE TREN TRAIN ---")
    for key, value in franchise_history_summary.items():
        print(f"{key}: {value}")

    print("\nMot so cap phim va phim truoc:")
    print(
        franchise_history[
            [
                "movie_key",
                "year",
                "franchise_name",
                "previous_movie_key",
                "previous_title",
                "previous_year",
            ]
        ].head(10).to_string(index=False)
    )    

    history_checks = {
        "phim_tu_dung_chinh_no": int(
            valid_history["previous_movie_key"]
            .eq(valid_history["movie_key"])
            .sum()
        ),
        "lich_su_khong_som_hon_phim_muc_tieu": int(
            valid_history["previous_year"]
            .ge(valid_history["year"])
            .sum()
        ),
        "lich_su_sau_nam_train": int(
            valid_history["previous_year"]
            .gt(config.TRAIN_END_YEAR)
            .sum()
        ),
        "lich_su_nam_trong_danh_sach_cach_ly": int(
            valid_history["previous_movie_key"]
            .isin(hold_keys)
            .sum()
        ),
    }

    print("\n--- KIEM TRA QUY TAC LICH SU VALIDATION ---")
    for key, value in history_checks.items():
        print(f"{key}: {value}")

    if any(history_checks.values()):
        raise ValueError("Lich su validation vi pham quy tac kiem tra.")
    
    valid_franchise_summary, valid_franchise_history = (
        history_audit.report_franchise_history(
            splits["validation"]["metadata"],
            config.P02_RUN,
            config.INPUT_ROOT,
            exclude_keys=hold_keys,
            max_history_year=config.TRAIN_END_YEAR,
        )
    )

    print("\n--- LICH SU FRANCHISE TREN VALIDATION ---")
    for key, value in valid_franchise_summary.items():
        print(f"{key}: {value}")

    print("\nMot so cap phim va phim truoc:")
    print(
        valid_franchise_history[
            [
                "movie_key",
                "year",
                "franchise_name",
                "previous_movie_key",
                "previous_title",
                "previous_year",
            ]
        ].head(10).to_string(index=False)
    )
    
    error_analysis = importlib.import_module(
        "src.04_box_office_prediction.error_analysis"
    )

    valid_errors = error_analysis.analyze_lasso_errors(
        X_train,
        y_train,
        X_valid,
        y_valid,
        splits["validation"]["metadata"],
    )

    print("\n--- 15 PHIM LASSO DU DOAN SAI NHIEU NHAT TREN VALIDATION ---")
    print(
        valid_errors[
            [
                "movie_key",
                "title",
                "year",
                "revenue",
                "actual_log",
                "predicted_log",
                "error_log",
                "absolute_error_log",
            ]
        ].head(15).round(4).to_string(index=False)
    )

    huber_audit = error_analysis.audit_huber_errors(
        X_train,
        y_train,
        X_valid,
        y_valid,
        splits["validation"]["metadata"],
        historical_candidates,
        suspects,
        config.INPUT_ROOT,
    )

    print("\n--- DOI CHIEU 15 PHIM HUBER SAI NHIEU NHAT ---")
    print(
        huber_audit[
            [
                "movie_key",
                "title",
                "title_gold",
                "year",
                "year_gold",
                "budget_p03",
                "budget_gold",
                "revenue_p03",
                "revenue_gold",
                "predicted_revenue",
                "error_log",
                "budget_khac_gold",
                "revenue_khac_gold",
                "nam_khac_gold",
                "co_canh_bao_p03",
            ]
        ].head(15).round(2).to_string(index=False)
    )

    tuning = importlib.import_module(
        "src.04_box_office_prediction.tuning"
    )
    study, tuned_huber, tuned_metrics = tuning.tune_huber(
        X_train,
        y_train,
        splits["train"]["metadata"],
        X_valid,
        y_valid,
        n_trials=25,
    )

    print("\n--- KET QUA OPTUNA CHO HUBER ---")
    print("Tham so tot nhat:", study.best_params)
    print(
        "RMSE log tung giai doan noi bo:",
        [round(value, 4) for value in study.best_trial.user_attrs["fold_rmse"]],
    )
    print("RMSE log trung binh cac giai doan:", round(study.best_value, 4))

    print("RMSE log tung giai doan:")
    for period, score in zip(
        [f"{start}-{stop}" for _, start, stop in config.FOLD_PERIODS],
        study.best_trial.user_attrs["fold_rmse"],
    ):
        print(f"  {period}: {score:.4f}")
    print("\nDanh gia Huber toi uu tren validation:")
    for name, value in tuned_metrics.items():
        print(f"{name}: {value:.4f}")
        
    yearly_errors = error_analysis.compare_huber_by_year(
        X_train,
        y_train,
        X_valid,
        y_valid,
        splits["validation"]["metadata"],
        tuned_huber,
    )

    print("\n--- SO SANH SAI SO HUBER THEO NAM VALIDATION ---")
    print(
        yearly_errors.round(4).to_string(index=False)
    )

    classification_selection = importlib.import_module(
        "src.04_box_office_prediction.classification_selection"
    )

    _, inner_start, inner_stop = config.FOLD_PERIODS[len(config.FOLD_PERIODS) // 2]
    inner_train_end_year = (inner_start + inner_stop + 1) // 2
    selected_threshold, threshold_scores, threshold_results = (
        classification_selection.evaluate_thresholds(
            X_train,
            y_class_train,
            splits["train"]["metadata"],
            X_valid,
            y_class_valid,
            inner_train_end_year=inner_train_end_year,
        )
    )

    print("\n--- CHON NGUONG PHAN LOAI ROI ---")
    print("Nguong chon tren train noi bo:", selected_threshold)

    print("\nKet qua cac nguong tren validation noi bo:")
    print(threshold_scores.round(4).to_string(index=False))

    print("\nSo sanh tren validation:")
    print(threshold_results.round(4).to_string(index=False))

    ranking, model_thresholds, selected_metrics = (
        classification_selection.select_classifier(
            X_train,
            y_class_train,
            splits["train"]["metadata"],
            X_valid,
            y_class_valid,
            inner_train_end_year=inner_train_end_year,
        )
    )

    print("\n--- SO SANH MO HINH PHAN LOAI NOI BO ---")
    print(ranking.round(4).to_string(index=False))
    print("\n--- KET QUA MO HINH DUOC CHON TREN VALIDATION ---")
    for name, value in selected_metrics.items():
        if isinstance(value, float):
            print(f"{name}: {value:.4f}")
        else:
            print(f"{name}: {value}")

    feature_importance = importlib.import_module(
        "src.04_box_office_prediction.feature_importance"
    )
    importance_results = feature_importance.calculate_feature_importance(
        X_train,
        y_train,
        y_class_train,
        X_valid,
        y_valid,
        y_class_valid,
    )
    print("\n--- MUC DO QUAN TRONG DAC TRUNG TREN VALIDATION ---")
    print(importance_results.round(4).to_string(index=False))

    group_results = feature_importance.compare_feature_groups(
        X_train,
        y_train,
        y_class_train,
        X_valid,
        y_valid,
        y_class_valid,
    )

    print("\n--- SO SANH KHI BO TUNG NHOM DAC TRUNG ---")
    print(group_results.round(4).to_string(index=False))

    chosen = "huber" if args.final_test_huber else ("catboost_reg" if args.final_test_catboost else None)
    if args.model_selection or chosen:
        test_data = None
        if chosen:
            test_data = (X_test, y_test, y_high_roi.loc[X_test.index])
        ranking, parameters, validation_comparison, selected, test_metrics = tuning.compare_tuned_models(
            X_train,
            y_train,
            y_class_train,
            splits["train"]["metadata"],
            X_valid,
            y_valid,
            y_class_valid,
            n_trials=10,
            regression_choice=chosen,
            test_data=test_data,
        )
        print("\n--- SO SANH CAC GIAI DOAN NOI BO ---")
        print(ranking.to_string(index=False))
        print("\n--- THAM SO CUA TUNG MO HINH ---")
        for name, params in parameters.items():
            print(f"{name}: {params}")
        print("\n--- SO SANH CAC MO HINH TREN VALIDATION ---")
        print(validation_comparison.round(4).to_string(index=False))
        print("\n--- PHUONG AN CHON TU TRAIN: VALIDATION ---")
        for name, value in selected.items():
            print(f"{name}: {value}")
        if test_metrics is not None:
            print("\n--- DANH GIA CUOI TREN TEST HOI CUU ---")
            for name, value in test_metrics.items():
                print(f"{name}: {value}")
if __name__ == "__main__":
    main()
