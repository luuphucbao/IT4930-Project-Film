# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/feature_importance.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Tính toán độ quan trọng đặc trưng (Tree split gain, permutation importance theo
#            cột và theo nhóm) cũng như ablation từng nhóm đặc trưng trên tập validation.
# ==============================================================================

"""Phân tích permutation importance trên validation."""

import pandas as pd
import numpy as np

from sklearn.inspection import permutation_importance
from sklearn.linear_model import HuberRegressor, LogisticRegression
from sklearn.utils.validation import check_is_fitted

from .experiments import make_pipeline


# Ánh xạ tên cột đặc trưng đã biến đổi sang nhóm ngữ nghĩa phục vụ tổng hợp và trình bày biểu đồ
# diễn giải.
def publication_feature_group(name):
    """Nhóm cột để diễn giải, không biến importance thành tác động nhân quả."""
    name = name.removeprefix("missingindicator_")
    if name.startswith(("linear_prior_", "logistic_prior_", "tree_prior_")):
        return "Learned forecast priors"
    if name.startswith(("director_prior_", "star_prior_")):
        return "Star Power"
    if "franchise" in name:
        return "Franchise"
    if name.startswith("studio_prior_") or name == "is_major_studio":
        return "Studio"
    if name.startswith(("genre_", "primary_genre_")):
        return "Genre"
    if "budget" in name:
        return "Budget"
    if "release_month" in name or name in ("is_summer_release", "is_holiday_release"):
        return "Season"
    if "cpi" in name or "decade" in name:
        return "CPI / time"
    if "runtime" in name:
        return "Runtime"
    if "competition" in name:
        return "Competition"
    return "Other metadata"


# Tính độ quan trọng theo split gain của cây và permutation importance theo nhóm đầu vào trên toàn
# pipeline dự báo doanh thu.
def publication_importance(predictor, features, target, *, n_repeats=20, seed=42):
    """Gain cây thật và permutation theo nhóm đầu vào của toàn dự báo doanh thu.

    Hoán vị trước preprocessor để tính lại các prior dự báo dẫn xuất. Các
    cột trong cùng nhóm dùng chung một phép hoán vị. SD phản ánh các lần
    shuffle, không phải CI hiệu ứng nhân quả hoặc CI tổng quát tương lai.
    """
    if n_repeats < 2 or not features.index.equals(target.index):
        raise ValueError("Importance can >= 2 repeats va chi muc X/y khop.")
    tree, matrix, names = predictor.get_tree_explainer_bundle("revenue", features)
    if hasattr(tree, "booster_"):
        gain = tree.booster_.feature_importance(importance_type="gain")
        kind = "LightGBM split gain (tree output)"
    else:
        gain = tree.get_feature_importance()
        kind = "CatBoost PredictionValuesChange (not split gain)"
    gain_table = pd.DataFrame({"feature": names, "importance": gain})
    gain_table["group"] = gain_table.feature.map(publication_feature_group)
    total = gain_table.importance.sum()
    gain_table["share"] = gain_table.importance / total if total > 0 else 0.
    # Tính RMSE thang log doanh thu (đã cộng hiệu chỉnh smearing) cho một DataFrame đặc trưng đầu
    # vào.
    def rmse(frame):
        X = predictor._transform_v2(frame)
        log_prediction = np.maximum(predictor.revenue_pipeline.predict(X)
                                    + np.log(predictor.bundle["revenue"]["smearing_factor"]), 0)
        return float(np.sqrt(np.mean((np.asarray(target) - log_prediction) ** 2)))
    baseline = rmse(features)
    groups = {}
    for col in features:
        groups.setdefault(publication_feature_group(col), []).append(col)
    rng, rows = np.random.default_rng(seed), []
    for group, columns in groups.items():
        changes = []
        for _ in range(n_repeats):
            permuted = features.copy()
            permuted.loc[:, columns] = features.iloc[rng.permutation(len(features))][columns].to_numpy()
            changes.append(rmse(permuted) - baseline)
        rows.append({"group": group, "columns": columns, "mean_increase_rmse_log": float(np.mean(changes)),
                     "std_shuffle": float(np.std(changes, ddof=1)), "repeats": n_repeats})
    return {"tree_importance_kind": kind, "gain": gain_table.to_dict("records"),
            "group_permutation": rows, "baseline_rmse_log": baseline,
            "limitation": "Correlated inputs and derived history limit interpretation; no causal claim. Budget includes its fixed trend; gain describes only the residual tree."}


# Đo mức tăng RMSE trên tập validation khi hoán vị từng cột đặc trưng với pipeline đã huấn luyện
# sẵn.
def regression_permutation_importance(
    fitted_pipeline, X_valid, y_valid, *, n_repeats=30, random_state=42
):
    """Đo mức tăng RMSE khi xáo trộn từng cột validation.

    Pipeline phải đã được huấn luyện và hàm không huấn luyện lại mô hình.
    Kết quả không chứng minh quan hệ nhân quả; độ lệch chuẩn chỉ phản ánh
    biến thiên giữa các lần xáo trộn trên cùng tập validation.
    """
    if not isinstance(X_valid, pd.DataFrame) or X_valid.empty:
        raise ValueError("X_valid phai la DataFrame khong rong.")
    if not X_valid.columns.is_unique:
        raise ValueError("Ten cot X_valid khong duoc trung.")
    if isinstance(y_valid, (pd.Series, pd.DataFrame)) and not X_valid.index.equals(y_valid.index):
        raise ValueError("Chi muc X va y validation khong khop.")
    check_is_fitted(fitted_pipeline)
    result = permutation_importance(
        fitted_pipeline,
        X_valid,
        y_valid,
        scoring="neg_root_mean_squared_error",
        n_repeats=n_repeats,
        random_state=random_state,
        n_jobs=1,
    )
    table = pd.DataFrame({
        "feature": X_valid.columns,
        "importance_mean": result.importances_mean,
        "importance_std": result.importances_std,
        "importance_min": result.importances.min(axis=1),
        "importance_max": result.importances.max(axis=1),
    })
    return table.sort_values("importance_mean", ascending=False, ignore_index=True)


# Huấn luyện mô hình Huber và Logistic trên train rồi tính permutation importance cho cả bài toán
# hồi quy và phân loại trên validation.
def calculate_feature_importance(
    X_train,
    y_reg_train,
    y_class_train,
    X_valid,
    y_reg_valid,
    y_class_valid,
):
    """Đo mức thay đổi điểm khi xáo trộn từng đặc trưng."""
    if not (
        X_train.index.equals(y_reg_train.index)
        and X_train.index.equals(y_class_train.index)
    ):
        raise ValueError("Chi muc X va cac nhan train khong khop.")
    if not (
        X_valid.index.equals(y_reg_valid.index)
        and X_valid.index.equals(y_class_valid.index)
    ):
        raise ValueError("Chi muc X va cac nhan validation khong khop.")

    models = {
        "huber": (
            make_pipeline(
                HuberRegressor(epsilon=1.35, max_iter=30000), scale=True
            ),
            y_reg_train,
            y_reg_valid,
            "neg_root_mean_squared_error",
        ),
        "logistic": (
            make_pipeline(LogisticRegression(max_iter=1000), scale=True),
            y_class_train,
            y_class_valid,
            "average_precision",
        ),
    }

    tables = []
    for name, (model, train_target, valid_target, scoring) in models.items():
        print(f"Dang tinh permutation importance: {name}")
        model.fit(X_train, train_target)
        result = permutation_importance(
            model,
            X_valid,
            valid_target,
            scoring=scoring,
            n_repeats=5,
            random_state=42,
            n_jobs=1,
        )
        table = pd.DataFrame({
            "model": name,
            "feature": X_valid.columns,
            "importance_mean": result.importances_mean,
            "importance_std": result.importances_std,
        })
        tables.append(table.sort_values("importance_mean", ascending=False))

    return pd.concat(tables, ignore_index=True)

# Thực hiện thử nghiệm loại bỏ từng nhóm đặc trưng (ablation) để so sánh mức thay đổi RMSE hồi quy
# và AP phân loại trên validation.
def compare_feature_groups(
    X_train,
    y_reg_train,
    y_class_train,
    X_valid,
    y_reg_valid,
    y_class_valid,
):
    """So sánh mô hình đầy đủ với mô hình bỏ từng nhóm đặc trưng."""

    from sklearn.metrics import (
        average_precision_score,
        mean_squared_error,
    )

    groups = {
        "ngan_sach": [
            "budget_log1p",
            "budget_per_minute",
        ],
        "mua_phat_hanh": [
            "release_month_sin",
            "release_month_cos",
            "is_summer_release",
        ],
        "nhan_su_va_the_loai": [
            "genre_count",
            "cast_count",
            "director_count",
            "lead_cast_count",
        ],
        "canh_tranh": [
            "competition_density_snapshot",
        ],
        "thoi_luong": [
            "runtime_minutes",
        ],
    }

    results = []

    # "day_du" giữ toàn bộ đặc trưng.
    comparisons = {"day_du": []}
    comparisons.update(groups)

    for group_name, removed_columns in comparisons.items():
        missing_columns = set(removed_columns) - set(X_train.columns)

        if missing_columns:
            raise ValueError(
                f"Khong tim thay cac cot: {sorted(missing_columns)}"
            )

        train_features = X_train.drop(columns=removed_columns)
        valid_features = X_valid.drop(columns=removed_columns)

        reg_model = make_pipeline(
            HuberRegressor(
                epsilon=1.35,
                max_iter=30000,
            ),
            scale=True,
        )

        class_model = make_pipeline(
            LogisticRegression(max_iter=1000),
            scale=True,
        )

        reg_model.fit(train_features, y_reg_train)
        class_model.fit(train_features, y_class_train)

        revenue_prediction = reg_model.predict(valid_features)
        roi_probability = class_model.predict_proba(valid_features)[:, 1]

        rmse_log = mean_squared_error(
            y_reg_valid,
            revenue_prediction,
        ) ** 0.5

        average_precision = average_precision_score(
            y_class_valid,
            roi_probability,
        )

        results.append({
            "nhom_bi_bo": group_name,
            "so_dac_trung_con_lai": len(train_features.columns),
            "rmse_log": rmse_log,
            "average_precision": average_precision,
        })

    result = pd.DataFrame(results)

    full_rmse = result.loc[
        result["nhom_bi_bo"] == "day_du",
        "rmse_log",
    ].iloc[0]

    full_ap = result.loc[
        result["nhom_bi_bo"] == "day_du",
        "average_precision",
    ].iloc[0]

    result["rmse_tang_so_voi_day_du"] = (
        result["rmse_log"] - full_rmse
    )

    result["ap_giam_so_voi_day_du"] = (
        full_ap - result["average_precision"]
    )

    return result
