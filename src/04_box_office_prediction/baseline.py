# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/baseline.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Định nghĩa và đánh giá các mô hình cơ sở (Dummy Mean, Ridge) cho bài toán hồi quy
#            doanh thu log1p của phân hệ P04.
# ==============================================================================

"""Mô hình cơ sở cho bài toán hồi quy doanh thu P04."""

import numpy as np
import pandas as pd

from sklearn.dummy import DummyRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .preprocessing import create_imputer


# Huấn luyện pipeline DummyRegressor và Ridge trên tập train rồi đánh giá MAE, RMSE và R² trên tập
# validation.
def evaluate_baselines(X_train, y_train, X_valid, y_valid):
    """Huấn luyện baseline trên train và đánh giá trên validation."""
    models = {
        "dummy_mean": Pipeline([
            ("imputer", create_imputer()),
            ("model", DummyRegressor(strategy="mean")),
        ]),
        "ridge": Pipeline([
            ("imputer", create_imputer()),
            ("scaler", StandardScaler()),
            ("model", Ridge(alpha=1.0)),
        ]),
    }

    results = []

    for name, model in models.items():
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

    return pd.DataFrame(results)