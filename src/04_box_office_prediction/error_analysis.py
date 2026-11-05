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