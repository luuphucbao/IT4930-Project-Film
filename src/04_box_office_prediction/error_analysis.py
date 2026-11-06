"""Phân tích sai số hồi quy trên tập validation."""

import numpy as np

from sklearn.linear_model import Lasso
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .preprocessing import create_imputer


def analyze_lasso_errors(X_train, y_train, X_valid, y_valid, metadata):
    """Huấn luyện Lasso trên train và trả về sai số của validation."""
    if len(X_valid) != len(y_valid) or len(X_valid) != len(metadata):
        raise ValueError("X, y và metadata của validation không khớp số dòng.")

    model = Pipeline([
        ("imputer", create_imputer()),
        ("scaler", StandardScaler()),
        ("model", Lasso(alpha=0.01, max_iter=30000)),
    ])

    model.fit(X_train, y_train)
    predicted_log = model.predict(X_valid)

    # Lấy theo thứ tự dòng để giữ thông tin phim đi cùng dự đoán.
    result = metadata[["movie_key", "title", "year"]].copy()
    result = result.reset_index(drop=True)

    result["actual_log"] = np.asarray(y_valid)
    result["revenue"] = np.expm1(result["actual_log"])
    result["predicted_log"] = predicted_log
    result["error_log"] = result["predicted_log"] - result["actual_log"]
    result["absolute_error_log"] = result["error_log"].abs()

    return result.sort_values("absolute_error_log", ascending=False)

def compare_huber_by_year(
    X_train,
    y_train,
    X_valid,
    y_valid,
    valid_metadata,
    tuned_model,
):
    """So sánh sai số của hai mô hình Huber theo năm validation."""

    import pandas as pd

    from sklearn.linear_model import HuberRegressor
    from sklearn.metrics import mean_absolute_error, mean_squared_error

    from .experiments import make_pipeline

    if not (
        X_valid.index.equals(y_valid.index)
        and X_valid.index.equals(valid_metadata.index)
    ):
        raise ValueError(
            "Chỉ mục X, y và metadata của validation không khớp."
        )

    baseline_model = make_pipeline(
        HuberRegressor(
            epsilon=1.35,
            max_iter=30000,
        ),
        scale=True,
    )
    baseline_model.fit(X_train, y_train)

    # tuned_model đã được fit trên toàn bộ train trong tuning.py.
    predictions = {
        "huber_ban_dau": baseline_model.predict(X_valid),
        "huber_optuna": tuned_model.predict(X_valid),
    }

    results = []

    for model_name, prediction in predictions.items():
        details = pd.DataFrame({
            "year": valid_metadata["year"].to_numpy(),
            "actual": y_valid.to_numpy(),
            "predicted": prediction,
        })

        for year, group in details.groupby("year", sort=True):
            results.append({
                "model": model_name,
                "year": int(year),
                "so_phim": len(group),
                "mae_log": mean_absolute_error(
                    group["actual"],
                    group["predicted"],
                ),
                "rmse_log": np.sqrt(
                    mean_squared_error(
                        group["actual"],
                        group["predicted"],
                    )
                ),
            })

    return pd.DataFrame(results)