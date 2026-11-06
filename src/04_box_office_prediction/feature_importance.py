"""Phân tích permutation importance trên validation."""

import pandas as pd

from sklearn.inspection import permutation_importance
from sklearn.linear_model import HuberRegressor, LogisticRegression

from .experiments import make_pipeline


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