# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/experiments.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Triển khai các thử nghiệm hồi cứu, benchmark mô hình hồi quy và phân loại ROI,
#            nghiên cứu đặc trưng ứng viên P02 và quy trình huấn luyện/lưu bundle cơ sở cho
#            P04.
# ==============================================================================

"""So sánh mô hình hồi quy và phân loại trên validation."""

import importlib.util

import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor, Lasso, LogisticRegression, Ridge
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .preprocessing import create_imputer


# Tạo pipeline sklearn gồm bộ điền thiếu trung vị, chuẩn hóa tùy chọn (StandardScaler) và mô hình
# truyền vào.
def make_pipeline(model, *, scale=False):
    """Tạo pipeline học xử lý thiếu chỉ trên dữ liệu train."""
    steps = [("imputer", create_imputer())]

    if scale:
        steps.append(("scaler", StandardScaler()))

    steps.append(("model", model))
    return Pipeline(steps)


# Tạo pipeline hồi quy Commit 2 gắn PreReleaseFeatureBuilder, imputer và scaler tùy chọn để fit lại
# trọn vẹn trong từng fold.
def make_enriched_pipeline(model, *, feature_parameters, scale=False):
    """Pipeline hồi quy Commit 2: fit encoder và imputer lại trong mỗi fold.

    y phải là log1p doanh thu. Với phân loại, fit builder bằng y_reg train
    trước rồi fit classifier bằng y_class; không dùng nhãn 0/1 làm doanh thu.
    """
    from .preprocessing import PreReleaseFeatureBuilder
    from sklearn.base import is_classifier

    if is_classifier(model):
        raise ValueError("Encoder lich su can y_reg log doanh thu, khong nhan nhan phan loai 0/1.")

    steps = [("features", PreReleaseFeatureBuilder(**feature_parameters)),
             ("imputer", create_imputer(keep_empty=True))]
    if scale:
        steps.append(("scaler", StandardScaler()))
    return Pipeline(steps + [("model", model)])


# Khởi tạo từ điển các mô hình hồi quy và phân loại khả dụng (tuyến tính và GBDT) đồng thời liệt kê
# các thư viện còn thiếu.
def build_models():
    """Tạo các mô hình sẵn có và báo thư viện chưa được cài."""
    regression = {
        "ridge": make_pipeline(Ridge(alpha=1.0), scale=True),
        "lasso": make_pipeline(
            Lasso(alpha=0.01, max_iter=30000),
            scale=True,
        ),
        "huber": make_pipeline(
            HuberRegressor(epsilon=1.35, max_iter=30000),
            scale=True,
        ),
    }

    classification = {
        "logistic": make_pipeline(
            LogisticRegression(max_iter=1000),
            scale=True,
        ),
    }

    missing_packages = []

    if importlib.util.find_spec("lightgbm") is not None:
        from lightgbm import LGBMClassifier, LGBMRegressor

        regression["lightgbm"] = make_pipeline(
            LGBMRegressor(
                n_estimators=200,
                random_state=42,
                n_jobs=2,
                verbosity=-1,
            )
        )
        classification["lightgbm"] = make_pipeline(
            LGBMClassifier(
                n_estimators=200,
                random_state=42,
                n_jobs=2,
                verbosity=-1,
            )
        )
    else:
        missing_packages.append("lightgbm")

    if importlib.util.find_spec("catboost") is not None:
        from catboost import CatBoostClassifier, CatBoostRegressor

        regression["catboost"] = make_pipeline(
            CatBoostRegressor(
                iterations=200,
                random_seed=42,
                thread_count=2,
                verbose=False,
                allow_writing_files=False,
            )
        )
        classification["catboost"] = make_pipeline(
            CatBoostClassifier(
                iterations=200,
                random_seed=42,
                thread_count=2,
                verbose=False,
                allow_writing_files=False,
            )
        )
    else:
        missing_packages.append("catboost")

    if importlib.util.find_spec("xgboost") is not None:
        from xgboost import XGBClassifier, XGBRegressor

        regression["xgboost"] = make_pipeline(
            XGBRegressor(
                n_estimators=200,
                random_state=42,
                n_jobs=2,
                objective="reg:squarederror",
            )
        )
        classification["xgboost"] = make_pipeline(
            XGBClassifier(
                n_estimators=200,
                random_state=42,
                n_jobs=2,
                objective="binary:logistic",
            )
        )
    else:
        missing_packages.append("xgboost")

    return regression, classification, missing_packages


# Huấn luyện từng mô hình hồi quy trên tập train và tổng hợp MAE, RMSE, R² trên thang log doanh thu
# validation.
def compare_regression(models, X_train, y_train, X_valid, y_valid):
    """Đánh giá hồi quy trên thang log doanh thu."""
    results = []

    for name, model in models.items():
        print(f"Dang huan luyen hoi quy: {name}", flush=True)

        model.fit(X_train, y_train)
        prediction = model.predict(X_valid)

        results.append({
            "model": name,
            "mae_log": mean_absolute_error(y_valid, prediction),
            "rmse_log": np.sqrt(
                mean_squared_error(y_valid, prediction)
            ),
            "r2_log": r2_score(y_valid, prediction),
        })

    return pd.DataFrame(results).sort_values("rmse_log")


# Huấn luyện từng mô hình phân loại trên tập train và đánh giá Precision, Recall, F1 và Average
# Precision trên validation.
def compare_classification(models, X_train, y_train, X_valid, y_valid):
    """Đánh giá phân loại ROI trên validation."""
    if y_train.nunique() != 2 or y_valid.nunique() != 2:
        raise ValueError("Train va validation can co du hai lop.")

    results = []

    for name, model in models.items():
        print(f"Dang huan luyen phan loai: {name}", flush=True)

        model.fit(X_train, y_train)

        predicted_class = model.predict(X_valid)
        predicted_probability = model.predict_proba(X_valid)[:, 1]

        results.append({
            "model": name,
            "precision": precision_score(
                y_valid, predicted_class, zero_division=0
            ),
            "recall": recall_score(
                y_valid, predicted_class, zero_division=0
            ),
            "f1": f1_score(
                y_valid, predicted_class, zero_division=0
            ),
            "pr_auc": average_precision_score(
                y_valid, predicted_probability
            ),
        })

    return pd.DataFrame(results).sort_values(
        "pr_auc",
        ascending=False,
    )


# Xây dựng pipeline hồi quy hoặc phân loại (Huber, Ridge, tương tác bậc hai, Logistic) với tập cột
# đặc trưng và mức regularization chỉ định.
def build_feature_study_pipeline(feature_columns, *, task, kind, strength=None):
    """Tạo pipeline hồi cứu để có thể tái sử dụng cấu hình đã khảo sát."""
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import PolynomialFeatures

    if not feature_columns or len(feature_columns) != len(set(feature_columns)):
        raise ValueError("Danh sach dac trung rong hoac trung lap.")
    if task not in {"hoi_quy", "phan_loai"}:
        raise ValueError("Tac vu khong hop le.")
    if task == "hoi_quy" and kind not in {"huber", "ridge", "tuong_tac_bac_hai"}:
        raise ValueError("Loai mo hinh hoi quy khong hop le.")
    if task == "phan_loai" and kind not in {"logistic", "tuong_tac_bac_hai"}:
        raise ValueError("Loai mo hinh phan loai khong hop le.")
    if kind != "huber" and (strength is None or not np.isfinite(strength) or strength <= 0):
        raise ValueError("Tham so dieu chinh phai huu han va duong.")

    select = ColumnTransformer(
        [("selected", "passthrough", list(feature_columns))],
        remainder="drop",
        verbose_feature_names_out=False,
    )
    steps = [("select", select), ("imputer", create_imputer()), ("scale", StandardScaler())]
    if kind == "tuong_tac_bac_hai":
        steps += [
            ("interactions", PolynomialFeatures(degree=2, include_bias=False)),
            ("interaction_scale", StandardScaler()),
        ]
    if task == "hoi_quy":
        estimator = HuberRegressor(epsilon=1.35, max_iter=30000) if kind == "huber" else Ridge(alpha=strength)
    else:
        estimator = LogisticRegression(C=strength, max_iter=3000)
    steps.append(("model", estimator))
    return Pipeline(steps)


# Khảo sát hồi cứu các cấu hình đặc trưng, trọng số thời gian và mô hình trên các fold train rồi báo
# cáo kết quả trên validation.
def study_candidate_features(
    X_train, y_reg_train, y_class_train, train_metadata,
    X_valid, y_reg_valid, y_class_valid, validation_metadata,
    *, periods=None,
):
    """So sánh cấu hình hồi cứu; chọn bằng train, không dùng test.

    Trọng số thời gian chỉ áp dụng vào loss của estimator; bộ điền thiếu và
    scaler được fit không trọng số trên fold train. Tùy chọn train đủ đặc
    trưng chỉ lọc trong bộ nhớ, còn validation được giữ nguyên. Ngưỡng F1
    và mô hình dùng cùng các fold nội bộ nên điểm chọn có thể lạc quan.
    Trả về bảng CV, bảng validation và các pipeline đã fit trong bộ nhớ.
    """
    if periods is None:
        from . import config
        periods = config.FOLD_PERIODS
    if not (
        X_train.index.equals(y_reg_train.index)
        and X_train.index.equals(y_class_train.index)
        and X_train.index.equals(train_metadata.index)
        and X_valid.index.equals(y_reg_valid.index)
        and X_valid.index.equals(y_class_valid.index)
        and X_valid.index.equals(validation_metadata.index)
    ):
        raise ValueError("Chi muc du lieu, nhan va metadata khong khop.")
    if not X_train.index.is_unique or not X_valid.index.is_unique:
        raise ValueError("Chi muc du lieu bi trung.")
    if not X_train.index.intersection(X_valid.index).empty:
        raise ValueError("Train va validation chong lan.")
    if "movie_key" in train_metadata and "movie_key" in validation_metadata:
        if (train_metadata["movie_key"].isna().any() or validation_metadata["movie_key"].isna().any()
                or not train_metadata["movie_key"].is_unique or not validation_metadata["movie_key"].is_unique):
            raise ValueError("Ma phim train hoac validation bi trung.")
        if set(train_metadata["movie_key"]) & set(validation_metadata["movie_key"]):
            raise ValueError("Ma phim train va validation chong lan.")
    if not X_train.columns.equals(X_valid.columns) or X_train.columns.has_duplicates:
        raise ValueError("Cac cot train va validation khong khop hoac bi trung.")
    if "competition_density_snapshot" not in X_train.columns:
        raise ValueError("Thieu cot can kiem tra competition_density_snapshot.")

    years = train_metadata["year"]
    if not np.isfinite(years.to_numpy(dtype=float)).all():
        raise ValueError("Nam train phai huu han.")
    valid_years = validation_metadata["year"]
    if not np.isfinite(valid_years.to_numpy(dtype=float)).all() or years.max() >= valid_years.min():
        raise ValueError("Thu tu thoi gian train/validation khong hop le.")
    folds = []
    seen = pd.Series(False, index=X_train.index)
    for end, start, stop in periods:
        if not end < start <= stop:
            raise ValueError("Cac moc thoi gian noi bo khong hop le.")
        if stop >= valid_years.min():
            raise ValueError("Giai doan noi bo cham moc validation ben ngoai.")
        train_mask = years.le(end)
        valid_mask = years.between(start, stop)
        if not train_mask.any() or not valid_mask.any():
            raise ValueError(f"Tap rong trong giai doan {start}-{stop}.")
        if (seen & valid_mask).any():
            raise ValueError("Cac giai doan validation noi bo chong lan.")
        seen |= valid_mask
        if y_class_train.loc[train_mask].nunique() != 2 or y_class_train.loc[valid_mask].nunique() != 2:
            raise ValueError(f"Giai doan {start}-{stop} can du hai lop ROI.")
        folds.append((train_mask, valid_mask))

    columns = X_train.columns.tolist()
    variants = {"day_du": columns, "khong_canh_tranh": [
        col for col in columns if col != "competition_density_snapshot"
    ]}

    candidates = []
    for variant in variants:
        candidates.extend([
            ("hoi_quy", variant, "huber", None, None, "tat_ca"),
            ("hoi_quy", variant, "ridge", 1.0, None, "tat_ca"),
            ("phan_loai", variant, "logistic", 1.0, None, "tat_ca"),
            ("hoi_quy", variant, "huber", None, None, "train_du_dac_trung"),
            ("hoi_quy", variant, "ridge", 1.0, None, "train_du_dac_trung"),
            ("phan_loai", variant, "logistic", 1.0, None, "train_du_dac_trung"),
        ])
        for alpha in (0.1, 1.0, 10.0, 100.0, 1000.0):
            candidates.append(("hoi_quy", variant, "tuong_tac_bac_hai", alpha, None, "tat_ca"))
        for c in (0.001, 0.01, 0.1, 1.0, 10.0):
            candidates.append(("phan_loai", variant, "tuong_tac_bac_hai", c, None, "tat_ca"))
        # Thử trọng số thời gian dựa riêng trên năm của fold huấn luyện.
        for half_life in (5.0, 10.0, 20.0):
            candidates.extend([
                ("hoi_quy", variant, "huber", None, half_life, "tat_ca"),
                ("hoi_quy", variant, "ridge", 1.0, half_life, "tat_ca"),
                ("phan_loai", variant, "logistic", 1.0, half_life, "tat_ca"),
            ])

    # Tính trọng số suy giảm lũy thừa theo tuổi năm phát hành với chu kỳ bán rã half_life và chuẩn
    # hóa trung bình bằng 1.
    def training_weights(train_years, half_life):
        if half_life is None or pd.isna(half_life):
            return None
        age = train_years.max() - train_years.to_numpy(dtype=float)
        weights = np.exp2(-age / half_life)
        return weights / weights.mean()

    records = []
    probabilities = {}
    for task, variant, kind, strength, half_life, fit_policy in candidates:
        name = f"{task}:{variant}:{kind}:{strength}:nua_doi={half_life}:train={fit_policy}"
        print(f"Dang thu dac trung: {name}", flush=True)
        target = y_reg_train if task == "hoi_quy" else y_class_train
        scores, oof_prob, oof_y, fit_sizes = [], [], [], []
        for train_mask, valid_mask in folds:
            if fit_policy == "train_du_dac_trung":
                fit_mask = train_mask & X_train[variants[variant]].notna().all(axis=1)
            else:
                fit_mask = train_mask
            if not fit_mask.any() or (task == "phan_loai" and target.loc[fit_mask].nunique() != 2):
                raise ValueError("Chinh sach loc train khong du du lieu hoac lop ROI.")
            fit_sizes.append(int(fit_mask.sum()))
            model = build_feature_study_pipeline(variants[variant], task=task, kind=kind, strength=strength)
            weights = training_weights(years.loc[fit_mask], half_life)
            fit_params = {} if weights is None else {"model__sample_weight": weights}
            model.fit(X_train.loc[fit_mask], target.loc[fit_mask], **fit_params)
            if task == "hoi_quy":
                prediction = model.predict(X_train.loc[valid_mask])
                scores.append(float(np.sqrt(mean_squared_error(target.loc[valid_mask], prediction))))
            else:
                probability = model.predict_proba(X_train.loc[valid_mask])[:, 1]
                scores.append(float(average_precision_score(target.loc[valid_mask], probability)))
                oof_prob.extend(probability.tolist())
                oof_y.extend(target.loc[valid_mask].tolist())
        records.append({
            "name": name, "task": task, "variant": variant, "kind": kind,
            "strength": strength, "half_life": half_life, "fit_policy": fit_policy,
            "fit_sizes": fit_sizes, "mean_cv": float(np.mean(scores)),
            "fold_scores": [round(score, 4) for score in scores],
        })
        if task == "phan_loai":
            probabilities[name] = (np.asarray(oof_prob), np.asarray(oof_y))

    results = pd.DataFrame(records)
    reg = results.loc[results["task"].eq("hoi_quy")].sort_values(["mean_cv", "name"])
    cls = results.loc[results["task"].eq("phan_loai")].sort_values(["mean_cv", "name"], ascending=[False, True])
    selected = [reg.iloc[0], cls.iloc[0]]
    evaluations = []
    fitted_models = {}
    for row in selected:
        task, variant, kind, strength = row["task"], row["variant"], row["kind"], row["strength"]
        # pandas đổi None thành NaN, Huber không sử dụng strength.
        model = build_feature_study_pipeline(variants[variant], task=task, kind=kind, strength=strength)
        target = y_reg_train if task == "hoi_quy" else y_class_train
        fit_mask = (
            X_train[variants[variant]].notna().all(axis=1)
            if row["fit_policy"] == "train_du_dac_trung"
            else pd.Series(True, index=X_train.index)
        )
        weights = training_weights(years.loc[fit_mask], row["half_life"])
        fit_params = {} if weights is None else {"model__sample_weight": weights}
        model.fit(X_train.loc[fit_mask], target.loc[fit_mask], **fit_params)
        fitted_models[task] = model
        if task == "hoi_quy":
            prediction = model.predict(X_valid)
            evaluations.append({
                "name": row["name"], "task": task, "so_phim_huan_luyen": int(fit_mask.sum()),
                "mae_log": float(mean_absolute_error(y_reg_valid, prediction)),
                "rmse_log": float(np.sqrt(mean_squared_error(y_reg_valid, prediction))),
                "r2_log": float(r2_score(y_reg_valid, prediction)),
            })
        else:
            oof_prob, oof_y = probabilities[row["name"]]
            thresholds = [(f1_score(oof_y, oof_prob >= t, zero_division=0), round(float(t), 2))
                          for t in np.arange(0.1, 0.81, 0.05)]
            _, threshold = sorted(thresholds, key=lambda v: (-v[0], v[1]))[0]
            probability = model.predict_proba(X_valid)[:, 1]
            prediction = probability >= threshold
            evaluations.append({
                "name": row["name"], "task": task, "so_phim_huan_luyen": int(fit_mask.sum()), "threshold": threshold,
                "average_precision": float(average_precision_score(y_class_valid, probability)),
                "precision": float(precision_score(y_class_valid, prediction, zero_division=0)),
                "recall": float(recall_score(y_class_valid, prediction, zero_division=0)),
                "f1": float(f1_score(y_class_valid, prediction, zero_division=0)),
            })
    return results, pd.DataFrame(evaluations), fitted_models


# Tải dữ liệu P02/P03 trong mốc cutoff train/validation (không đọc tập test), hỗ trợ chế độ enriched
# trả về raw records và context.
def load_retrospective_study_data(*, train_only=False, enriched=False):
    """Tải P02/P03 trong cutoff; enriched thêm raw X và context ở cuối tuple.

    Context chứa tham số builder, nguồn và X cũ để so độ thiếu; tránh lưu
    mapping lớn trong DataFrame.attrs vì pandas sao chép attrs khi slicing.
    """
    import contextlib
    import importlib
    import io

    from . import classification, config, data, data_checks

    config.resolve_inputs()
    consumer = importlib.import_module("src.02_data_quality.consumer")
    consumer.inspect_handoff(config.P02_RUN)
    candidate_names = consumer.candidate_feature_names(config.P02_RUN)
    # Chỉ nạp các năm phục vụ nghiên cứu; không đưa tập test vào DataFrame.
    end_year = config.TRAIN_END_YEAR if train_only else config.VALIDATION_END_YEAR
    p03 = pd.read_parquet(
        config.P03_PATH,
        filters=[("year", "<=", end_year)],
    )
    p02 = pd.read_parquet(config.P02_RUN / "features" / "p04_candidate_features.parquet")
    if p03["movie_key"].duplicated().any() or p02["movie_key"].duplicated().any():
        raise ValueError("Nguon co movie_key trung.")

    with contextlib.redirect_stdout(io.StringIO()):
        merged = data_checks.report_join(p03, p02)
        suspects, flagged = data_checks.report_suspects(merged, config.INPUT_ROOT)
        hold_keys = data_checks.report_identity(merged, flagged, config.INPUT_ROOT)
    if not merged["p02_match"].eq("both").all():
        raise ValueError("Co phim P03 khong tim thay trong candidate P02.")
    candidates = data.select_historical_candidates(
        merged, hold_keys, end_year=end_year
    )
    data_checks.validate_candidate_budgets(candidates)
    X, y_reg, metadata = data.make_regression_inputs(candidates, candidate_names)
    if enriched:
        original = X.copy()
        X, parameters, provenance = data.attach_source_metadata(
            candidates, input_root=config.INPUT_ROOT, p02_run=config.P02_RUN,
        )
        feature_context = {"parameters": parameters, "provenance": provenance, "original_features": original}
    y_class = classification.create_high_roi_labels(candidates)
    train = metadata["year"].le(config.TRAIN_END_YEAR)
    if train_only:
        if not train.any():
            raise ValueError("Train rong.")
        result = (X.loc[train], y_reg.loc[train], y_class.loc[train], metadata.loc[train])
        return result + (feature_context,) if enriched else result
    valid = metadata["year"].between(config.TRAIN_END_YEAR + 1, config.VALIDATION_END_YEAR)
    if not train.any() or not valid.any():
        raise ValueError("Train hoac validation rong.")

    result = (
        X.loc[train], y_reg.loc[train], y_class.loc[train], metadata.loc[train],
        X.loc[valid], y_reg.loc[valid], y_class.loc[valid], metadata.loc[valid],
        hold_keys,
    )
    return result + (feature_context,) if enriched else result


# Tạo báo cáo nghiệm thu Commit 2 về độ phủ đặc trưng, kiểm tra rò rỉ theo fold và lưu artifact
# chuẩn bị đặc trưng cho Commit 3.
def prepare_feature_report(output_dir=None):
    """Nghiệm thu Commit 2, không huấn luyện/chọn mô hình hay đánh giá test.

    Builder được fit lại theo từng fold. Bundle đặc trưng là artifact chuẩn
    bị cho Commit 3; không thay ZIP hay bundle dự báo đã bàn giao.
    """
    import hashlib
    import json
    from pathlib import Path
    import joblib
    from . import config, data_checks
    from .preprocessing import PreReleaseFeatureBuilder

    output = Path(output_dir) if output_dir else config.PROJECT_ROOT / "src/04_box_office_prediction/artifacts/feature_preparation"
    if output.exists():
        raise FileExistsError(f"Thu muc da ton tai: {output}; chon --output moi.")
    (train, target, labels, train_meta, valid, _, _, valid_meta, _, context) = load_retrospective_study_data(enriched=True)
    parameters = context["parameters"]
    original = context["original_features"]
    fold_rows = []
    for end, start, stop in config.FOLD_PERIODS:
        fit, check = train.year.le(end), train.year.between(start, stop)
        if not fit.any() or not check.any():
            raise ValueError("Fold dac trung khong du du lieu.")
        builder = PreReleaseFeatureBuilder(**parameters).fit(train.loc[fit], target.loc[fit])
        transformed = builder.transform(train.loc[check])
        data_checks.validate_enriched_features(transformed)
        fold_rows.append({"fit_end": end, "check_start": start, "check_end": stop,
                          "fit_count": int(fit.sum()), "check_count": int(check.sum()),
                          "history_max_year": builder.history_.max_training_year_})
    builder = PreReleaseFeatureBuilder(**parameters).fit(train, target)
    train_features, valid_features = builder.transform(train), builder.transform(valid)
    data_checks.validate_enriched_features(train_features)
    data_checks.validate_enriched_features(valid_features)
    coverage = data_checks.enriched_feature_coverage(
        original, train_features, valid_features, train_meta, valid_meta,
    )
    fingerprints = {}
    paths = {"p03": config.P03_PATH, "p02": config.P02_RUN / "features/p04_candidate_features.parquet",
             "cpi_reference": config.INPUT_ROOT / "src/03_eda_analytics/config.py",
             **config.gold_table_paths(config.INPUT_ROOT)}
    paths["p03_suspects"] = config.ensure_p03_suspects(config.INPUT_ROOT)
    for name, path in (("release_date_evidence", config.INPUT_ROOT / "docs/04_p04/release_date_evidence.csv"),
                       ("silver_franchise", config.INPUT_ROOT / "data/02_silver/silver_franchise_movie.parquet"),
                       ("trusted_franchise", config.P02_RUN / "features/trusted_franchise_membership.parquet")):
        if path.is_file():
            paths[name] = path
    for name, path in paths.items():
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        fingerprints[name] = digest.hexdigest()
    seasonal_columns = ["release_month_sin", "release_month_cos", "is_summer_release", "is_holiday_release"]
    genre_columns = [name for name in train_features if name.startswith(("genre_", "primary_genre_"))]
    seasonal_rates = (train_features[seasonal_columns].isna().mean() * 100).to_dict()
    genre_rates = (train_features[genre_columns].isna().mean() * 100).to_dict()
    seasonal_missing = float(max(seasonal_rates.values()))
    from .history_audit import verify_temporal_invariance
    temporal_check = verify_temporal_invariance(train, target, smoothing=builder.smoothing)
    report = {"stage": "commit_2_feature_preparation", "mode": "retrospective",
              "test_loaded": False, "pre_release_verified": False,
              "feature_count": len(train_features.columns), "counts": {"train": len(train), "validation": len(valid)},
              "target": "log1p(nominal_revenue)", "inflation_mode": "2024_real_budget_and_deflator_features",
              "provenance": context["provenance"], "input_sha256": fingerprints,
              "folds": fold_rows, "coverage": coverage,
              "acceptance_checks": {"seasonal_missing_below_0_1_percent": seasonal_missing < 0.1,
                                    "seasonal_missing_pct": seasonal_missing,
                                    "seasonal_missing_by_column_pct": seasonal_rates,
                                    "genre_missing_below_0_1_percent": max(genre_rates.values()) < 0.1,
                                    "genre_missing_by_column_pct": genre_rates,
                                    "missing_month_movie_keys": train.loc[train.release_month.isna(), "movie_key"].astype(int).tolist(),
                                    "temporal_invariance": temporal_check},
              "notes": ["CPI la bang snapshot P03, khong phai CPI du bao duoc biet tai moi cutoff.",
                        "Competition la mat do lich phat hanh hoi cuu trong catalog; khong chung nhan lich da duoc cong bo truoc phat hanh.",
                        "Ten nguoi trung nhieu person_key bi loai khoi name fallback; ten chua co ID van la lien ket ung vien.",
                        "is_franchise_film=0 chi la chua tim thay lien ket, khong chung minh phim doc lap.",
                        "Train history chi dung year < t; transform validation khong them doanh thu validation vao lich su.",
                        "Chua danh gia/chon lai mo hinh; bundle du bao cu duoc giu nguyen."]}
    report["acceptance_checks"]["passed"] = bool(
        report["acceptance_checks"]["seasonal_missing_below_0_1_percent"]
        and report["acceptance_checks"]["genre_missing_below_0_1_percent"]
        and temporal_check["passed"])
    output.mkdir(parents=True)
    joblib.dump({"stage": "features_only", "feature_builder": builder,
                 "raw_train": train, "target_log_nominal": target, "roi_labels": labels,
                 "train_features": train_features, "validation_features": valid_features,
                 "report": report}, output / "feature_preparation.joblib")
    (output / "feature_preparation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "coverage"}, ensure_ascii=False, indent=2))
    monitored = {"release_month_sin", "release_month_cos", "is_summer_release", "genre_count", "runtime_minutes", "budget_per_minute", "competition_density", "director_prior_mean_rev_log1p", "star_prior_mean_rev_log1p", "franchise_prior_rev_log1p"}
    print(pd.DataFrame([row for row in coverage if row["cohort"] == "all" and row["feature"] in monitored]).to_string(index=False))
    print(f"Artifacts: {output}")
    if not report["acceptance_checks"]["passed"]:
        raise ValueError(f"Commit 2 chua dat tieu chi nghiem thu; xem {output / 'feature_preparation.json'}")
    return report


# Nạp dữ liệu hồi cứu và chạy nghiên cứu tương tác trong 11 đặc trưng ứng viên P02 trên tập train và
# validation.
def run_retrospective_feature_study():
    """Chạy nghiên cứu tương tác trong 11 cột P02 trên train/validation."""
    X_train, y_reg_train, y_class_train, train_metadata, X_valid, y_reg_valid, y_class_valid, validation_metadata, _ = (
        load_retrospective_study_data()
    )
    print("CHE DO HOI CUU: candidate P02 chua duoc chung nhan truoc cong chieu.")
    print(f"Train: {len(X_train)} phim; validation: {len(X_valid)} phim; khong danh gia test.")
    cv_results, validation_results, fitted_models = study_candidate_features(
        X_train, y_reg_train, y_class_train, train_metadata,
        X_valid, y_reg_valid, y_class_valid, validation_metadata,
    )
    for task in ("hoi_quy", "phan_loai"):
        ascending = task == "hoi_quy"
        subset = cv_results.loc[cv_results["task"].eq(task)].sort_values(
            ["mean_cv", "name"], ascending=[ascending, True]
        )
        print(f"\n--- {task.upper()}: KET QUA TREN BA GIAI DOAN TRAIN ---")
        print(subset[["name", "fit_sizes", "mean_cv", "fold_scores"]].to_string(index=False))
    print("\n--- DANH GIA VALIDATION CUA CAU HINH CHON TU TRAIN ---")
    print(validation_results.round(4).to_string(index=False))
    print("Mo hinh da fit trong bo nho; chua luu hay ban giao.")
    print("\nLuu y: validation da duoc su dung nhieu lan; can du lieu doc lap moi.")
    return cv_results, validation_results, fitted_models


# Chạy khảo sát hồi cứu riêng nhóm đặc trưng Star Power lịch sử mà không thay đổi đầu vào chuẩn P02.
def run_retrospective_history_study():
    """Chạy phép thử Star Power hồi cứu riêng, không sửa đầu vào P02."""
    from . import config, history_audit

    X_train, y_train, _, metadata_train, X_valid, y_valid, _, metadata_valid, hold_keys = (
        load_retrospective_study_data()
    )
    print("THU NGHIEM HOI CUU NGOAI DANH SACH P02; KHONG CHUNG NHAN TRUOC CONG CHIEU.")
    print("Khong dung test. Nam phat hanh truoc khong chung minh thoi diem biet doanh thu.")
    results = history_audit.compare_prior_power_on_folds(
        X_train, y_train, metadata_train, X_valid, y_valid, metadata_valid,
        config.INPUT_ROOT, exclude_keys=hold_keys, train_end_year=config.TRAIN_END_YEAR,
    )
    print("\n--- SO SANH GOC VA STAR POWER HOI CUU ---")
    print(results.round(4).to_string(index=False))
    print("Luu y: validation da duoc xem nhieu lan; can du lieu doc lap moi.")
    return results


# Chạy khảo sát hồi cứu riêng đặc trưng số phim cùng franchise phát hành trước đó từ snapshot P02.
def run_retrospective_franchise_study():
    """Khảo sát riêng số phim trước có trong mapping franchise snapshot."""
    from . import config, history_audit

    X_train, y_train, _, metadata_train, X_valid, y_valid, _, metadata_valid, hold_keys = (
        load_retrospective_study_data()
    )
    print("THU NGHIEM FRANCHISE HOI CUU NGOAI CANDIDATE P02; KHONG DUNG TEST.")
    print("Khong co mapping la thieu du lieu; mapping snapshot chua chung nhan thoi diem.")
    results = history_audit.compare_franchise_retrospective(
        X_train, y_train, metadata_train, X_valid, y_valid, metadata_valid,
        config.INPUT_ROOT, config.P02_RUN, exclude_keys=hold_keys,
        train_end_year=config.TRAIN_END_YEAR,
    )
    print("\n--- SO SANH GOC VA FRANCHISE HOI CUU ---")
    print(results.round(4).to_string(index=False))
    print("Do phu thap khong du bang chung ket luan anh huong franchise.")
    return results


# Chạy thực nghiệm so sánh các hàm mất mát robust cho mô hình cây và tuyến tính trên
# train/validation.
def run_retrospective_loss_study():
    """So sánh loss robust trên train/validation, không đánh giá test."""
    from . import tuning

    X_train, y_train, _, metadata_train, X_valid, y_valid, _, metadata_valid, _ = (
        load_retrospective_study_data()
    )
    print("CHE DO HOI CUU: candidate P02 chua chung nhan truoc cong chieu.")
    results, trials = tuning.compare_robust_tree_losses(
        X_train, y_train, metadata_train, X_valid, y_valid, metadata_valid,
    )
    print("\n--- SO SANH LOSS ROBUST TREN TRAIN VA VALIDATION ---")
    print(results.round(4).to_string(index=False))
    print("Luu y: validation da duoc xem nhieu lan; can du lieu doc lap moi.")
    return results, trials


# Chạy so sánh hồi cứu giữa phân loại ROI trực tiếp và điểm xếp hạng ROI suy diễn từ mô hình hồi quy
# doanh thu.
def run_retrospective_roi_study():
    """So sánh phân loại trực tiếp và điểm ROI suy từ hồi quy."""
    from . import classification_selection

    X_train, y_reg_train, y_class_train, metadata_train, X_valid, _, y_class_valid, metadata_valid, _ = (
        load_retrospective_study_data()
    )
    print("CHE DO HOI CUU: 11 candidate P02 chua chung nhan truoc cong chieu.")
    print("Diem ROI suy tu hoi quy KHONG phai xac suat; khong dung test.")
    cv, validation = classification_selection.compare_roi_scores(
        X_train, y_reg_train, y_class_train, metadata_train,
        X_valid, y_class_valid, metadata_valid,
    )
    print("\n--- AP TUNG GIAI DOAN TRAIN ---")
    print(cv.round(4).to_string(index=False))
    print("\n--- AP TRUNG BINH TRAIN ---")
    print(cv.groupby("phuong_an")["average_precision"].mean().sort_values(ascending=False).round(4).to_string())
    print("\n--- VALIDATION CUA PHUONG AN CHON TU TRAIN ---")
    print(validation.round(4).to_string(index=False))
    print("Luu y: chon mo hinh va nguong tren cung fold co the lac quan; validation da duoc xem nhieu lan.")
    return cv, validation


# So sánh các mô hình hồi quy theo MAE USD trên các fold thời gian trong train rồi báo cáo chỉ số
# validation của phương án thắng.
def compare_revenue_benchmark(
    X_train, y_train, train_metadata, X_valid, y_valid, valid_metadata, models,
    *, periods=None,
):
    """So sánh theo MAE USD trên các fold train, rồi báo validation của phương án chọn.

    Các mô hình đều học mục tiêu log1p; đây là so sánh theo MAE USD,
    không phải huấn luyện trực tiếp với loss MAE USD. Không dùng test.
    """
    if periods is None:
        from . import config
        periods = config.FOLD_PERIODS
    from sklearn.base import clone

    if not models:
        raise ValueError("Khong co mo hinh de so sanh.")
    if not (X_train.index.equals(y_train.index) and X_train.index.equals(train_metadata.index)
            and X_valid.index.equals(y_valid.index) and X_valid.index.equals(valid_metadata.index)):
        raise ValueError("Chi muc du lieu, nhan va metadata khong khop.")
    if (not X_train.index.is_unique or not X_valid.index.is_unique
            or not X_train.index.intersection(X_valid.index).empty):
        raise ValueError("Chi muc train va validation bi trung hoac chong lan.")
    if not X_train.columns.equals(X_valid.columns) or X_train.columns.has_duplicates:
        raise ValueError("Cac cot train va validation khong khop hoac bi trung.")
    years, valid_years = train_metadata["year"], valid_metadata["year"]
    if (not np.isfinite(years.to_numpy(dtype=float)).all()
            or not np.isfinite(valid_years.to_numpy(dtype=float)).all()
            or years.max() >= valid_years.min()):
        raise ValueError("Thu tu thoi gian train/validation khong hop le.")
    if not (np.isfinite(y_train.to_numpy(dtype=float)).all()
            and np.isfinite(y_valid.to_numpy(dtype=float)).all()
            and (y_train >= 0).all() and (y_valid >= 0).all()):
        raise ValueError("Nhan log doanh thu phai huu han va khong am.")

    # Tính bộ chỉ số hồi quy trên cả thang log và thang USD (cắt log âm về 0 trước expm1).
    def metrics(target, predicted):
        predicted = np.asarray(predicted, dtype=float)
        if not np.isfinite(predicted).all():
            raise ValueError("Du doan log khong huu han.")
        # Giống predictor: log âm được cắt về 0 trước khi đổi sang USD.
        with np.errstate(over="ignore", invalid="ignore"):
            usd = np.expm1(np.maximum(predicted, 0))
            actual_usd = np.expm1(target.to_numpy(dtype=float))
        if not np.isfinite(usd).all() or not np.isfinite(actual_usd).all():
            raise ValueError("Gia tri doanh thu vuot mien so huu han.")
        return {
            "mae_usd": float(mean_absolute_error(actual_usd, usd)),
            "median_absolute_percentage_error": float(np.median(
                np.abs(usd - actual_usd) / np.maximum(actual_usd, 1e-12)
            )),
            "rmse_log": float(np.sqrt(mean_squared_error(target, predicted))),
        }

    rows = []
    seen = pd.Series(False, index=X_train.index)
    masks = []
    for end, start, stop in periods:
        fit, check = years.le(end), years.between(start, stop)
        if (not end < start <= stop or stop >= valid_years.min()
                or not fit.any() or not check.any() or (seen & check).any()):
            raise ValueError("Cac giai doan fold khong hop le hoac bi chong lan.")
        seen |= check
        masks.append((fit, check, f"{start}-{stop}"))
    for name, template in models.items():
        for fit, check, period in masks:
            model = clone(template).fit(X_train.loc[fit], y_train.loc[fit])
            rows.append({"model": name, "period": period, "n": int(check.sum()),
                         **metrics(y_train.loc[check], model.predict(X_train.loc[check]))})
    folds = pd.DataFrame(rows)
    ranking = (folds.groupby("model", as_index=False)[["mae_usd", "rmse_log"]]
               .mean().sort_values(["mae_usd", "model"]).reset_index(drop=True))
    chosen = ranking.iloc[0]["model"]
    model = clone(models[chosen]).fit(X_train, y_train)
    validation = {"model": chosen, "n": len(X_valid),
                  **metrics(y_valid, model.predict(X_valid))}
    return folds, ranking, validation


# So sánh sai số log ghép cặp bằng t-test hai phía giữa LightGBM, RandomForest và Ridge trên các dự
# đoán ngoài mẫu của fold train.
def paired_revenue_train_study(
    X_train, y_train, metadata, models, *,
    periods=None,
):
    """So sánh sai số log ghép cặp trên các phim ngoài mẫu của fold train.

    Các p-value hai phía chỉ mang tính thăm dò: phim có thể phụ thuộc theo
    năm và các mô hình fold dùng tập huấn luyện chồng lấn. Chênh lệch là
    MAE log LightGBM trừ MAE log của mô hình đối chứng.
    """
    if periods is None:
        from . import config
        periods = config.FOLD_PERIODS
    from scipy.stats import ttest_rel
    from sklearn.base import clone

    required = {"lightgbm", "random_forest", "ridge"}
    if not required.issubset(models):
        raise ValueError("Can du mo hinh lightgbm, random_forest va ridge.")
    if not X_train.index.equals(y_train.index) or not X_train.index.equals(metadata.index):
        raise ValueError("Chi muc train va metadata khong khop.")
    if not X_train.index.is_unique or X_train.empty or X_train.columns.has_duplicates:
        raise ValueError("Train rong hoac chi muc/cot bi trung.")
    years = metadata["year"]
    if not np.isfinite(years.to_numpy(dtype=float)).all() or not np.isfinite(y_train.to_numpy(dtype=float)).all():
        raise ValueError("Nam va nhan log doanh thu phai huu han.")

    rows = []
    previous_end = None
    for fit_end, start, end in periods:
        if fit_end >= start or start > end or (previous_end is not None and start <= previous_end):
            raise ValueError("Thu tu cac fold khong hop le hoac bi chong lan.")
        fit, check = years.le(fit_end), years.between(start, end)
        if not fit.any() or not check.any():
            raise ValueError("Mot phan fit hoac danh gia fold rong.")
        actual = y_train.loc[check].to_numpy(dtype=float)
        result = pd.DataFrame({"period": f"{start}-{end}", "year": years.loc[check],
                               "actual_log_revenue": actual}, index=X_train.index[check])
        for name in sorted(required):
            prediction = clone(models[name]).fit(X_train.loc[fit], y_train.loc[fit]).predict(X_train.loc[check])
            if not np.isfinite(prediction).all():
                raise ValueError(f"Du doan {name} khong huu han.")
            result[f"absolute_error_{name}"] = np.abs(actual - prediction)
        rows.append(result)
        previous_end = end
    if not rows:
        raise ValueError("Can it nhat mot fold.")
    oof = pd.concat(rows)
    error_columns = [f"absolute_error_{name}" for name in sorted(required)]
    folds = oof.groupby("period", sort=False)[error_columns].mean()
    folds.insert(0, "n", oof.groupby("period", sort=False).size())

    comparisons = []
    for reference in ("random_forest", "ridge"):
        lightgbm_errors = oof["absolute_error_lightgbm"].to_numpy()
        reference_errors = oof[f"absolute_error_{reference}"].to_numpy()
        difference = lightgbm_errors - reference_errors
        result = {"comparison": f"lightgbm_minus_{reference}", "n": len(oof),
                  "mean_delta_mae_log": float(difference.mean()),
                  "t_statistic": None, "p_value_two_sided": None,
                  "ci95_low": None, "ci95_high": None}
        if len(difference) >= 2 and np.ptp(difference) > 0:
            test = ttest_rel(lightgbm_errors, reference_errors)
            interval = test.confidence_interval(confidence_level=0.95)
            result.update(t_statistic=float(test.statistic), p_value_two_sided=float(test.pvalue),
                          ci95_low=float(interval.low), ci95_high=float(interval.high))
        comparisons.append(result)
    return oof, folds, pd.DataFrame(comparisons)


# Nạp dữ liệu train và thực thi so sánh ghép cặp ba cấu hình LightGBM, RandomForest, Ridge mà không
# thay đổi bundle.
def run_paired_revenue_train_study():
    """Thử ba cấu hình trên train; không đánh giá test hay thay model."""
    from lightgbm import LGBMRegressor
    from sklearn.ensemble import RandomForestRegressor

    X, y, _, metadata = load_retrospective_study_data(train_only=True)
    models = {
        "lightgbm": make_pipeline(LGBMRegressor(n_estimators=200, random_state=42, n_jobs=2, verbosity=-1)),
        "random_forest": make_pipeline(RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=2)),
        "ridge": make_pipeline(Ridge(alpha=1.0), scale=True),
    }
    oof, folds, comparisons = paired_revenue_train_study(X, y, metadata, models)
    print("KHAO SAT HOI CUU TRAIN: MAE log, LightGBM tru doi chung; p-value hai phia chua hieu chinh.")
    print(folds.to_string())
    print(comparisons.to_string(index=False))
    print("Ghep cap tren phim; phim co the phu thuoc theo thoi gian, cac fold dung tap fit chong lan.")
    print("P-value va khoang tin cay co the lac quan; khong chung minh nhan qua hay kha nang du bao doc lap.")
    print("Khong nap nhan hay danh gia validation/test, khong thay model; P02 chua chung nhan truoc phat hanh.")
    return oof, folds, comparisons


# Chạy benchmark so sánh mặc định giữa Ridge, LightGBM, CatBoost và XGBoost theo fold train rồi báo
# cáo validation.
def run_retrospective_revenue_benchmark():
    """Chạy so sánh mặc định và chỉ đánh giá validation sau khi chọn bằng train."""
    (X_train, y_train, _, train_metadata, X_valid, y_valid, _, valid_metadata, _) = (
        load_retrospective_study_data()
    )
    regression, _, missing = build_models()
    names = ("ridge", "lightgbm", "catboost", "xgboost")
    models = {name: regression[name] for name in names if name in regression}
    if missing:
        print("Thieu thu vien, khong so sanh du: " + ", ".join(missing))
    folds, ranking, validation = compare_revenue_benchmark(
        X_train, y_train, train_metadata, X_valid, y_valid, valid_metadata, models
    )
    print("HOI CUU: 1 cau hinh/moi mo hinh; fit log, chon MAE USD trung binh 3 fold train.")
    print(folds.round(4).to_string(index=False))
    print("\nTRUNG BINH FOLD (don vi USD):")
    print(ranking.round(4).to_string(index=False))
    print("\nVALIDATION CUA MO HINH DUOC CHON THEO FOLD:")
    print(pd.DataFrame([validation]).round(4).to_string(index=False))
    print("Validation da xem nhieu lan; khong danh gia test va khong sua bundle.")
    return folds, ranking, validation


# Đánh giá từng mô hình hồi quy qua các giai đoạn thời gian trong tập train mà không tải dữ liệu
# validation hay test.
def compare_revenue_train_folds(X, y, metadata, models, *, periods=None):
    """So sánh hồi quy theo các giai đoạn train; không tải validation/test.

    Mỗi pipeline được fit riêng trong fold; trung bình cho trọng số bằng nhau
    giữa các giai đoạn. Các kết quả là thăm dò, không phải đánh giá độc lập.
    """
    from sklearn.base import clone

    from . import config

    if periods is None:
        periods = config.FOLD_PERIODS
    if not models or not periods:
        raise ValueError("Can co mo hinh va giai doan de so sanh.")
    if (X.empty or X.columns.has_duplicates or not X.index.is_unique
            or not X.index.equals(y.index) or not X.index.equals(metadata.index)):
        raise ValueError("Du lieu rong, cot trung hoac chi muc khong khop.")
    if "year" not in metadata:
        raise ValueError("Thieu nam phat hanh.")
    years = metadata["year"]
    if (not np.isfinite(years.to_numpy(dtype=float)).all()
            or years.max() > config.TRAIN_END_YEAR):
        raise ValueError("Chi nhan du lieu trong pham vi train.")
    if not np.isfinite(y.to_numpy(dtype=float)).all() or (y < 0).any():
        raise ValueError("Nhan log doanh thu phai huu han va khong am.")

    masks, previous_end = [], None
    for fit_end, start, end in periods:
        fit, check = years.le(fit_end), years.between(start, end)
        if (fit_end >= start or start > end
                or (previous_end is not None and start <= previous_end)
                or end > config.TRAIN_END_YEAR or not fit.any() or not check.any()):
            raise ValueError("Thu tu fold khong hop le hoac co tap rong.")
        masks.append((fit, check, f"{start}-{end}"))
        previous_end = end

    rows = []
    for name, template in models.items():
        for fit, check, period in masks:
            prediction = np.asarray(clone(template).fit(X.loc[fit], y.loc[fit]).predict(X.loc[check]))
            actual = y.loc[check].to_numpy(dtype=float)
            with np.errstate(over="ignore", invalid="ignore"):
                actual_usd = np.expm1(actual)
                predicted_usd = np.expm1(np.maximum(prediction, 0))
            if not (np.isfinite(prediction).all() and np.isfinite(predicted_usd).all()
                    and np.isfinite(actual_usd).all()):
                raise ValueError("Gia tri doanh thu khong huu han.")
            rows.append({
                "model": name, "period": period, "n_fit": int(fit.sum()),
                "n_check": int(check.sum()),
                "rmse_log": float(np.sqrt(mean_squared_error(actual, prediction))),
                "mae_usd": float(mean_absolute_error(actual_usd, predicted_usd)),
            })
    folds = pd.DataFrame(rows)
    summary = folds.groupby("model", as_index=False)[["rmse_log", "mae_usd"]].mean()
    return folds, summary.sort_values(["rmse_log", "model"]).reset_index(drop=True)


# Khảo sát các mô hình hồi quy robust và biến đổi spline cho ngân sách/thời lượng trên tập train.
def run_revenue_robust_study():
    """Khảo sát nhỏ trên train; không lưu hoặc thay thế mô hình bàn giao."""
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import SplineTransformer

    X, y, _, metadata = load_retrospective_study_data(train_only=True)
    spline_columns = ["budget_log1p", "runtime_minutes"]
    if not set(spline_columns).issubset(X.columns):
        raise ValueError("Thieu dac trung ngan sach hoac thoi luong.")
    spline = Pipeline([
        ("imputer", create_imputer().set_output(transform="pandas")),
        ("transform", ColumnTransformer([
            ("spline", SplineTransformer(n_knots=3, degree=3, extrapolation="linear",
                                         include_bias=False), spline_columns),
        ], remainder="passthrough")),
        ("scale", StandardScaler()),
        ("model", Ridge(alpha=10.0)),
    ])
    models = {
        "ridge_alpha_1": build_feature_study_pipeline(
            X.columns.tolist(), task="hoi_quy", kind="ridge", strength=1.0),
        "ridge_alpha_10": build_feature_study_pipeline(
            X.columns.tolist(), task="hoi_quy", kind="ridge", strength=10.0),
        "spline_budget_runtime_alpha_10": spline,
    }
    folds, summary = compare_revenue_train_folds(X, y, metadata, models)
    print("KHAO SAT TRAIN: khong dung validation/test, khong luu hay thay bundle.")
    print(folds.to_string(index=False))
    print("\nTRUNG BINH DEU BA FOLD (MAE don vi USD):")
    print(summary.to_string(index=False))
    print("Ket qua tham do; chon cau hinh tren cung fold co the lac quan.")
    return folds, summary


# Huấn luyện phương án hồi cứu đã chọn (Ridge hồi quy và phân loại ROI theo ngưỡng F1 OOF) và in kết
# quả trên validation.
def run_retrospective_training_plan():
    """Huấn luyện phương án hồi cứu đã chọn, báo validation, không dùng test.

    Ridge(alpha=1) với 11 candidate P02 được chọn trước theo RMSE trung bình
    của ba fold trong các nghiên cứu đã chạy. Phân loại chọn theo AP của cùng
    ba fold; ngưỡng F1 cũng chọn từ các dự đoán ngoài mẫu đó. Cả hai pipeline
    chỉ tồn tại trong bộ nhớ và không phải dự báo trước công chiếu được P02
    chứng nhận. Trả về pipeline, thông số ngưỡng và bảng kết quả để tái sử dụng.
    """
    from . import classification_selection, config, data_checks

    (X_train, y_reg_train, y_class_train, train_metadata,
     X_valid, y_reg_valid, y_class_valid, valid_metadata, _) = (
        load_retrospective_study_data()
    )
    print("CHE DO HOI CUU: candidate P02 chua chung nhan truoc cong chieu.")
    print(f"Train: {len(X_train)}; validation: {len(X_valid)}; khong nap nhan hay danh gia test.")

    # Các fold giống các nghiên cứu trước; scaler và imputer chỉ fit trên
    # phần train của từng fold. Validation ngoài chỉ dùng để báo kết quả.
    years = train_metadata["year"]
    periods = config.FOLD_PERIODS
    if not np.isfinite(years.to_numpy(dtype=float)).all() or years.max() >= valid_metadata["year"].min():
        raise ValueError("Thu tu thoi gian train/validation khong hop le.")
    regression_folds = []
    previous_stop = None
    for end, start, stop in periods:
        if (end != start - 1 or start > stop or stop > config.TRAIN_END_YEAR
                or (previous_stop is not None and start <= previous_stop)):
            raise ValueError("Cac fold phai theo thu tu, khong chong lan va nam trong train.")
        fit = years.le(end)
        check = years.between(start, stop)
        if not fit.any() or not check.any() or stop >= valid_metadata["year"].min():
            raise ValueError("Khong du du lieu hoac thu tu fold khong hop le.")
        model = build_feature_study_pipeline(X_train.columns.tolist(), task="hoi_quy", kind="ridge", strength=1.0)
        model.fit(X_train.loc[fit], y_reg_train.loc[fit])
        prediction = model.predict(X_train.loc[check])
        regression_folds.append({
            "giai_doan": f"{start}-{stop}", "so_phim": int(check.sum()),
            "rmse_log": float(np.sqrt(mean_squared_error(y_reg_train.loc[check], prediction))),
        })
        previous_stop = stop

    if len(regression_folds) < 2:
        raise ValueError("Can it nhat hai fold thoi gian trong train.")

    revenue_model = build_feature_study_pipeline(X_train.columns.tolist(), task="hoi_quy", kind="ridge", strength=1.0)
    revenue_model.fit(X_train, y_reg_train)
    prediction = revenue_model.predict(X_valid)
    revenue_metrics = {
        "mo_hinh": "ridge", "alpha": 1.0,
        "rmse_log_trung_binh_fold": float(np.mean([r["rmse_log"] for r in regression_folds])),
        "mae_log_validation": float(mean_absolute_error(y_reg_valid, prediction)),
        "rmse_log_validation": float(np.sqrt(mean_squared_error(y_reg_valid, prediction))),
        "r2_log_validation": float(r2_score(y_reg_valid, prediction)),
    }

    roi_folds, roi_validation = classification_selection.compare_roi_scores(
        X_train, y_reg_train, y_class_train, train_metadata,
        X_valid, y_class_valid, valid_metadata,
        periods=tuple((start, stop) for _, start, stop in periods),
    )
    selected = roi_validation.iloc[0]
    roi_columns = [col for col in X_train.columns if col not in selected["cot_loai_bo"]]
    is_logistic = selected["mo_hinh"] == "logistic"
    roi_model = build_feature_study_pipeline(
        roi_columns, task="phan_loai" if is_logistic else "hoi_quy",
        kind=selected["mo_hinh"], strength=1.0 if selected["mo_hinh"] != "huber" else None,
    )
    roi_model.fit(X_train, y_class_train if is_logistic else y_reg_train)
    budget_log_median = float(X_train["budget_log1p"].median())
    if not np.isfinite(budget_log_median) or budget_log_median <= 0:
        raise ValueError("Train khong co ngan sach P02 hop le.")

    print("\n--- RIDGE: RMSE LOG TREN BA FOLD TRAIN ---")
    print(pd.DataFrame(regression_folds).round(4).to_string(index=False))
    print("\n--- RIDGE: VALIDATION ---")
    print(pd.DataFrame([revenue_metrics]).round(4).to_string(index=False))
    print("\n--- PHAN LOAI ROI: AP TRUNG BINH TREN BA FOLD TRAIN ---")
    print(roi_folds.groupby("phuong_an")["average_precision"].mean().sort_values(ascending=False).round(4).to_string())
    print("\n--- PHAN LOAI ROI: VALIDATION CUA PHUONG AN CHON TU TRAIN ---")
    print(roi_validation.round(4).to_string(index=False))
    print("Mo hinh chi o trong bo nho, chua luu. Diem hoi quy ROI khong phai xac suat.")
    print("Chon giua nhieu ung vien cung tren fold co the lac quan.")
    print("Validation da duoc xem nhieu lan; test cu da duoc xem, can danh gia doc lap moi.")

    import lightgbm as lgb
    tree_model = lgb.LGBMRegressor(
        objective="huber", alpha=0.9, n_estimators=100,
        learning_rate=0.04, num_leaves=15, random_state=42, verbose=-1,
    )
    imp = create_imputer()
    X_tr_imp = imp.fit_transform(X_train)
    tree_model.fit(X_tr_imp, y_reg_train)

    return {
        "revenue_model": revenue_model,
        "roi_model": roi_model,
        "tree_model": tree_model,
        "roi_method": selected["mo_hinh"],
        "roi_score_type": selected["loai_diem"],
        "roi_feature_columns": roi_columns,
        "revenue_feature_columns": X_train.columns.tolist(),
        "roi_threshold": float(selected["nguong_chon_tu_oof"]),
        "roi_budget_log_median": budget_log_median,
        "regression_folds": pd.DataFrame(regression_folds),
        "revenue_metrics": revenue_metrics,
        "roi_folds": roi_folds,
        "roi_validation": roi_validation,
        "sample_counts": {"train": len(X_train), "validation": len(X_valid)},
        "training_movie_keys": data_checks.training_key_evidence(train_metadata["movie_key"]),
        "source_versions": (
            pd.concat([train_metadata, valid_metadata])[["source_snapshot_id", "feature_version"]]
            .drop_duplicates().to_dict(orient="records")
            if {"source_snapshot_id", "feature_version"}.issubset(train_metadata.columns)
            and {"source_snapshot_id", "feature_version"}.issubset(valid_metadata.columns)
            else None
        ),
    }


# Huấn luyện và lưu bundle joblib cục bộ kèm siêu dữ liệu phiên bản và mã băm SHA-256 của nguồn dữ
# liệu đầu vào.
def save_retrospective_training_plan(output_path=None, *, overwrite=False):
    """Train and save one verified, local bundle; never overwrite an existing file unless overwrite=True.

    Only load bundles created locally by this workflow: joblib uses pickle and
    loading an untrusted file can execute arbitrary code.
    """
    import hashlib
    import platform
    from datetime import datetime, timezone
    from pathlib import Path

    import joblib
    import sklearn

    from . import config, data_checks

    output_path = Path(output_path) if output_path is not None else (
        Path(__file__).resolve().parent / "artifacts" / "training" / "training_plan.joblib"
    )
    if output_path.exists() and not overwrite:
        raise FileExistsError(
            f"File da ton tai, khong ghi de: {output_path}. "
            "Dung --output cho mot duong dan moi hoac overwrite=True."
        )

    # Tính mã băm SHA-256 của một tệp dữ liệu và trả về dict gồm đường dẫn cùng chuỗi băm.
    def fingerprint(path):
        digest = hashlib.sha256()
        with path.open("rb") as file:
            for chunk in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(chunk)
        return {"path": str(path), "sha256": digest.hexdigest()}

    result = run_retrospective_training_plan()
    bundle = {
        "bundle_format_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "retrospective",
        "tree_model": result.get("tree_model"),
        "revenue": {
            "pipeline": result["revenue_model"],
            "feature_columns": result["revenue_feature_columns"],
            "target": "log1p(revenue)",
            "metrics": result["revenue_metrics"],
            "folds": result["regression_folds"],
        },
        "roi": {
            "pipeline": result["roi_model"],
            "method": result["roi_method"],
            "score_type": result["roi_score_type"],
            "feature_columns": result["roi_feature_columns"],
            "threshold": result["roi_threshold"],
            "budget_log_median": result["roi_budget_log_median"],
            "definition": "(revenue - budget) / budget >= 2.5",
            "regression_score_formula": "predicted_log1p_revenue - log1p(3.5 * budget)",
            "validation": result["roi_validation"],
            "folds": result["roi_folds"],
        },
        "data": {
            "train_end_year": config.TRAIN_END_YEAR,
            "validation_end_year": config.VALIDATION_END_YEAR,
            "test_end_year": config.TEST_END_YEAR,
            "fold_periods": [list(period) for period in config.FOLD_PERIODS],
            "source_versions": result["source_versions"],
            "counts": result["sample_counts"],
            "training_movie_keys": result["training_movie_keys"],
            "test_used_for_training_or_this_evaluation": False,
            "p03_analysis": fingerprint(config.P03_PATH),
            "p02_candidate_features": fingerprint(
                config.P02_RUN / "features" / "p04_candidate_features.parquet"
            ),
            "identity_inputs": {name: fingerprint(path) for name, path in
                                data_checks.identity_input_paths(config.INPUT_ROOT).items()},
        },
        "versions": {
            "python": platform.python_version(), "numpy": np.__version__,
            "pandas": pd.__version__, "scikit_learn": sklearn.__version__,
            "joblib": joblib.__version__,
        },
        "limitations": [
            "P02 candidate features are not certified as known before release.",
            "Validation was repeatedly inspected and the old test was already seen.",
            "Input fingerprints cover selected parquet and identity files, not the entire P02/P03 handoff.",
            "Regression ROI scores are not probabilities.",
        ],
    }

    # These synthetic rows exercise both normal values and fitted missing-value handling.
    sample = pd.DataFrame(
        [dict.fromkeys(result["revenue_feature_columns"], 0.0),
         dict.fromkeys(result["revenue_feature_columns"], np.nan)]
    )
    revenue_expected = bundle["revenue"]["pipeline"].predict(sample)
    roi_pipeline = bundle["roi"]["pipeline"]
    roi_expected = (roi_pipeline.predict_proba(sample) if result["roi_method"] == "logistic"
                    else roi_pipeline.predict(sample))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        # Exclusive creation also protects against another process creating the path.
        mode = "wb" if overwrite else "xb"
        with output_path.open(mode) as file:
            created = True
            joblib.dump(bundle, file)
        restored = joblib.load(output_path)
        np.testing.assert_allclose(revenue_expected, restored["revenue"]["pipeline"].predict(sample))
        restored_roi = restored["roi"]["pipeline"]
        actual = (restored_roi.predict_proba(sample) if result["roi_method"] == "logistic"
                  else restored_roi.predict(sample))
        np.testing.assert_allclose(roi_expected, actual)
    except Exception:
        if created:
            output_path.unlink(missing_ok=True)
        raise
    print(f"Da luu va kiem tra bundle hoi cuu: {output_path}")
    return output_path


# Huấn luyện mô hình, lưu bundle và xuất đồng bộ báo cáo phân tích sai số doanh thu cùng báo cáo
# phân loại ROI vào thư mục mới.
def run_revenue_workflow(output_dir=None, *, baseline_bundle=None):
    """Train hai mô hình và tạo báo cáo validation trong một thư mục mới.

    Không đánh giá test. Nếu lỗi, giữ kết quả đã tạo để kiểm tra.
    """
    from pathlib import Path

    from . import classification_selection, error_analysis

    output_dir = Path(output_dir) if output_dir is not None else (
        Path(__file__).resolve().parent / "artifacts" / "revenue_run"
    )
    try:
        output_dir.mkdir(parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise FileExistsError(
            f"Thu muc da ton tai, khong ghi de: {output_dir}. "
            "Dung --output de chon thu muc moi."
        ) from exc

    bundle_path = output_dir / "training_plan.joblib"
    report_path = output_dir / "validation"
    try:
        save_retrospective_training_plan(bundle_path)
        error_analysis.write_revenue_validation_report(report_path, bundle_path)
        classification_selection.write_roi_validation_report(
            output_dir / "roi_validation", bundle_path
        )
        if baseline_bundle is not None:
            import json
            from . import model_comparison

            (_, _, _, _, X_valid, y_reg_valid, y_roi_valid, valid_metadata, _) = (
                load_retrospective_study_data()
            )
            valid_metadata = valid_metadata.copy()
            valid_metadata["split"] = "validation"
            comparison = model_comparison.compare_bundles(
                baseline_bundle, bundle_path, X_valid, y_reg_valid, y_roi_valid, valid_metadata
            )
            with (output_dir / "comparison_validation.json").open("x", encoding="utf-8") as file:
                json.dump(comparison, file, ensure_ascii=False, indent=2, allow_nan=False)
    except Exception as exc:
        raise RuntimeError(
            f"Quy trinh chua hoan thanh. Ket qua da tao duoc giu tai {output_dir}; "
            "kiem tra loi va dung thu muc moi khi chay lai."
        ) from exc
    print(f"Da luu bundle va bao cao validation doanh thu, ROI tai: {output_dir}")
    if baseline_bundle is not None:
        print("Da so sanh hai bundle tren cung validation; khong tu thay model ban giao.")
        print("Khong te hon tren cac chi so da so sanh:", comparison["candidate_not_worse_on_this_validation"])
        print("Tot hon it nhat mot chi so va khong te hon cac chi so con lai:",
              comparison["candidate_strictly_better_on_this_validation"])
    print("Ket qua hoi cuu; khong danh gia test.")
    return output_dir



ROI_BENCHMARK_FEATURES = (
    "budget_log1p", "runtime_minutes", "release_month_sin", "release_month_cos",
    "is_summer_release", "genre_count", "budget_per_minute",
)


# So sánh sáu cấu hình LogisticRegression theo Average Precision trên các fold thời gian trong train
# và đánh giá ngưỡng F1 trên validation.
def benchmark_logistic_roi(
    X_train, y_train, train_metadata, X_valid, y_valid, valid_metadata,
    *, periods=None,
):
    """So sánh sáu Logistic theo AP trên fold thời gian, không dùng test.

    Ngưỡng F1 được chọn trên chính các dự đoán ngoài mẫu dùng để chọn mô hình;
    điểm chọn có thể lạc quan. Validation đã xem nhiều lần là khảo sát hồi cứu.
    Trả về bảng từng fold, bảng xếp hạng và kết quả validation kèm baseline.
    """
    if periods is None:
        from . import config
        periods = tuple((start, stop) for _, start, stop in config.FOLD_PERIODS)
    from sklearn.metrics import balanced_accuracy_score, confusion_matrix, precision_recall_curve

    if not (X_train.index.equals(y_train.index) and X_train.index.equals(train_metadata.index)
            and X_valid.index.equals(y_valid.index) and X_valid.index.equals(valid_metadata.index)):
        raise ValueError("Chi muc dac trung, nhan va metadata khong khop.")
    if (not X_train.index.is_unique or not X_valid.index.is_unique
            or not X_train.index.intersection(X_valid.index).empty):
        raise ValueError("Chi muc trung hoac chong lan giua cac tap.")
    if (X_train.columns.has_duplicates or not X_train.columns.equals(X_valid.columns)
            or not set(ROI_BENCHMARK_FEATURES).issubset(X_train.columns)):
        raise ValueError("Cot dac trung trung, khong khop hoac thieu cot can thiet.")
    for X in (X_train, X_valid):
        values = X.loc[:, ROI_BENCHMARK_FEATURES].to_numpy(dtype=float)
        if np.isinf(values).any():
            raise ValueError("Dac trung khong duoc chua vo cuc.")
    for labels in (y_train, y_valid):
        if labels.isna().any() or set(labels.unique()) != {0, 1}:
            raise ValueError("Moi tap can du hai nhan ROI 0 va 1.")
    for metadata in (train_metadata, valid_metadata):
        if "year" not in metadata or not np.isfinite(metadata["year"].to_numpy(dtype=float)).all():
            raise ValueError("Nam phai ton tai va huu han.")
        if "movie_key" in metadata and (metadata["movie_key"].isna().any()
                                         or not metadata["movie_key"].is_unique):
            raise ValueError("Ma phim thieu hoac trung lap.")
    if train_metadata["year"].max() >= valid_metadata["year"].min():
        raise ValueError("Validation phai nam sau train.")
    if "movie_key" in train_metadata and "movie_key" in valid_metadata:
        if set(train_metadata["movie_key"]) & set(valid_metadata["movie_key"]):
            raise ValueError("Ma phim train va validation chong lan.")

    years = train_metadata["year"]
    folds, last_end = [], None
    for start, end in periods:
        if (start > end or (last_end is not None and start <= last_end)
                or end >= valid_metadata["year"].min()):
            raise ValueError("Giai doan fold khong hop le hoac chong lan.")
        fit, check = years.lt(start), years.between(start, end)
        if (not fit.any() or not check.any() or y_train.loc[fit].nunique() != 2
                or y_train.loc[check].nunique() != 2):
            raise ValueError("Moi fold can du du lieu va hai lop nhan.")
        folds.append((start, end, fit, check))
        last_end = end
    if not folds:
        raise ValueError("Can it nhat mot fold.")

    # Tạo pipeline LogisticRegression với tham số regularization C và trọng số lớp chỉ định.
    def build(c, weight):
        return build_feature_study_pipeline(
            ROI_BENCHMARK_FEATURES, task="phan_loai", kind="logistic", strength=c,
        ).set_params(model__class_weight=weight)

    # Thứ tự cũng là quy tắc phá hòa điểm AP: ưu tiên cấu hình hiện tại.
    candidates = [(1.0, None), (0.1, None), (10.0, None),
                  (1.0, "balanced"), (0.1, "balanced"), (10.0, "balanced")]
    fold_rows, ranking_rows, predictions = [], [], {}
    for c, weight in candidates:
        parts_labels, parts_scores, aps = [], [], []
        for start, end, fit, check in folds:
            model = build(c, weight)
            model.fit(X_train.loc[fit], y_train.loc[fit])
            scores = model.predict_proba(X_train.loc[check])[:, 1]
            labels = y_train.loc[check].to_numpy()
            ap = float(average_precision_score(labels, scores))
            fold_rows.append({"C": c, "class_weight": weight or "none",
                              "period": f"{start}-{end}", "n": len(labels),
                              "positive_rate": float(labels.mean()), "average_precision": ap})
            parts_labels.append(labels)
            parts_scores.append(scores)
            aps.append(ap)
        predictions[(c, weight)] = (np.concatenate(parts_labels), np.concatenate(parts_scores))
        ranking_rows.append({"C": c, "class_weight": weight or "none", "mean_ap": float(np.mean(aps))})

    ranking = pd.DataFrame(ranking_rows).sort_values("mean_ap", ascending=False, kind="stable").reset_index(drop=True)
    c = float(ranking.iloc[0]["C"])
    weight = None if ranking.iloc[0]["class_weight"] == "none" else "balanced"
    labels, scores = predictions[(c, weight)]
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    f1 = np.divide(2 * precision[:-1] * recall[:-1], precision[:-1] + recall[:-1],
                   out=np.zeros_like(thresholds), where=(precision[:-1] + recall[:-1]) != 0)
    # thresholds tăng dần; chọn ngưỡng nhỏ nhất khi F1 bằng nhau.
    threshold = float(thresholds[np.argmax(f1)])
    model = build(c, weight)
    model.fit(X_train, y_train)
    valid_scores = model.predict_proba(X_valid)[:, 1]

    # Tính các chỉ số phân loại (AP, Precision, Recall, F1, Balanced Accuracy) và ma trận nhầm lẫn
    # trên tập validation.
    def evaluate(name, scores, predicted, selected_threshold):
        tn, fp, fn, tp = confusion_matrix(y_valid, predicted, labels=[0, 1]).ravel()
        return {"model": name, "threshold": selected_threshold,
                "average_precision": average_precision_score(y_valid, scores),
                "precision": precision_score(y_valid, predicted, zero_division=0),
                "recall": recall_score(y_valid, predicted, zero_division=0),
                "f1": f1_score(y_valid, predicted, zero_division=0),
                "balanced_accuracy": balanced_accuracy_score(y_valid, predicted),
                "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}

    results = [evaluate("logistic_selected", valid_scores, valid_scores >= threshold, threshold),
               evaluate("always_positive", np.ones(len(y_valid)), np.ones(len(y_valid)), 0.0)]
    return pd.DataFrame(fold_rows), ranking, pd.DataFrame(results)


# Chạy benchmark khám phá các cấu hình Logistic phân loại ROI mà không lưu hay ghi đè bundle hiện
# tại.
def run_retrospective_roi_benchmark():
    """Chạy benchmark Logistic khám phá; không lưu hoặc thay bundle."""
    (X_train, _, y_train, train_metadata, X_valid, _, y_valid, valid_metadata, _) = (
        load_retrospective_study_data()
    )
    print("KHAO SAT HOI CUU: validation da xem; P02 chua chung nhan truoc cong chieu.")
    print("Chon cau hinh va nguong tren cung cac fold: diem chon co the lac quan.")
    print("Khong danh gia test, khong thay bundle hien tai.")
    folds, ranking, validation = benchmark_logistic_roi(
        X_train, y_train, train_metadata, X_valid, y_valid, valid_metadata,
    )
    print("\n--- AP THEO FOLD TRAIN ---")
    print(folds.to_string(index=False))
    print("\n--- XEP HANG THEO AP TRAIN ---")
    print(ranking.to_string(index=False))
    print("\n--- VALIDATION VA BASELINE ---")
    print(validation.to_string(index=False))
    return folds, ranking, validation


if __name__ == "__main__":
    import argparse

    # Phân tích chuỗi tham số CLI dạng FIT_END:CHECK_START:CHECK_END thành bộ ba năm nguyên cho fold
    # thời gian.
    def parse_fold(value):
        try:
            fields = value.split(":")
            if len(fields) != 3:
                raise ValueError
            return tuple(int(field) for field in fields)
        except ValueError as exc:
            raise argparse.ArgumentTypeError("Fold can dang FIT_END:CHECK_START:CHECK_END.") from exc

    parser = argparse.ArgumentParser(description="Nghien cuu dac trung P04 tren train/validation.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--feature-study", action="store_true")
    group.add_argument("--history-study", action="store_true")
    group.add_argument("--franchise-study", action="store_true")
    group.add_argument("--loss-study", action="store_true")
    group.add_argument("--roi-study", action="store_true")
    group.add_argument("--roi-benchmark", action="store_true")
    group.add_argument("--revenue-benchmark", action="store_true")
    group.add_argument("--regression-robust-study", action="store_true")
    group.add_argument("--paired-revenue-study", action="store_true")
    group.add_argument("--training-plan", action="store_true")
    group.add_argument("--save-training-plan", action="store_true")
    group.add_argument("--run-revenue", action="store_true")
    group.add_argument("--prepare-features", action="store_true", help="Nghiem thu Commit 2: dac trung, CPI, lich su theo fold; khong train mo hinh.")
    group.add_argument("--train-models", action="store_true", help="Commit 3: GBDT Huber, ROI da nguong, calibration, quantile va bundle ung vien.")
    parser.add_argument("--trials", type=int, default=24, help="So Optuna trial moi ho hoi quy cho --train-models.")
    parser.add_argument("--classifier-trials", type=int, default=12, help="So trial moi ho/moi nguong ROI.")
    parser.add_argument("--linear-prior", action="store_true")
    parser.add_argument("--class-priors", action="store_true")
    parser.add_argument("--robust-selection", action="store_true")
    parser.add_argument("--robust-thresholds", action="store_true")
    parser.add_argument(
        "--output", help="File bundle moi cho --save-training-plan, hoac thu muc moi cho --run-revenue/--prepare-features"
    )
    parser.add_argument("--input-root", help="Thu muc goc nguon P01/P03 dong bo, co data/ va src/.")
    parser.add_argument("--p03-path", help="Duong dan parquet bang phan tich P03.")
    parser.add_argument("--p02-run", help="Thu muc ban ban giao P02 hop le, co features/ va manifest.")
    parser.add_argument("--train-end-year", type=int, help="Nam cuoi tap train.")
    parser.add_argument("--validation-end-year", type=int, help="Nam cuoi tap validation.")
    parser.add_argument("--test-end-year", type=int, help="Nam cuoi pham vi test du kien; khong danh gia test.")
    parser.add_argument("--fold", type=parse_fold, action="append", dest="fold_periods",
                        help="Fold FIT_END:CHECK_START:CHECK_END; lap lai it nhat hai lan khi doi train.")
    parser.add_argument("--baseline-bundle", help="Bundle tin cay de so sanh tren cung validation voi --run-revenue.")
    args = parser.parse_args()
    if args.output and not (args.save_training_plan or args.run_revenue or args.prepare_features or args.train_models):
        parser.error("--output chi dung voi --save-training-plan, --run-revenue, --prepare-features hoac --train-models")
    if args.baseline_bundle and not args.run_revenue:
        parser.error("--baseline-bundle chi dung voi --run-revenue")
    sources = (args.input_root, args.p03_path, args.p02_run)
    if any(sources) and not all(sources):
        parser.error("Can cung cap dong thoi --input-root, --p03-path va --p02-run de chon snapshot dong bo.")
    from . import config
    try:
        config.configure(input_root=args.input_root, p03_path=args.p03_path, p02_run=args.p02_run,
                         train_end_year=args.train_end_year, validation_end_year=args.validation_end_year,
                         test_end_year=args.test_end_year, fold_periods=args.fold_periods)
    except ValueError as exc:
        parser.error(str(exc))
    if args.train_models:
        from .models import train_models
        train_models(args.output, trials=args.trials, classifier_trials=args.classifier_trials,
                     linear_prior=args.linear_prior, class_priors=args.class_priors,
                     robust_selection=args.robust_selection, robust_thresholds=args.robust_thresholds)
    elif args.prepare_features:
        prepare_feature_report(args.output)
    elif args.feature_study:
        run_retrospective_feature_study()
    elif args.history_study:
        run_retrospective_history_study()
    elif args.franchise_study:
        run_retrospective_franchise_study()
    elif args.loss_study:
        run_retrospective_loss_study()
    elif args.roi_study:
        run_retrospective_roi_study()
    elif args.roi_benchmark:
        run_retrospective_roi_benchmark()
    elif args.revenue_benchmark:
        run_retrospective_revenue_benchmark()
    elif args.regression_robust_study:
        run_revenue_robust_study()
    elif args.paired_revenue_study:
        run_paired_revenue_train_study()
    elif args.save_training_plan:
        save_retrospective_training_plan(args.output)
    elif args.run_revenue:
        if args.baseline_bundle:
            run_revenue_workflow(args.output, baseline_bundle=args.baseline_bundle)
        else:
            run_revenue_workflow(args.output)
    else:
        run_retrospective_training_plan()
