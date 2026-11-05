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


def make_pipeline(model, *, scale=False):
    """Tạo pipeline học xử lý thiếu chỉ trên dữ liệu train."""
    steps = [("imputer", create_imputer())]

    if scale:
        steps.append(("scaler", StandardScaler()))

    steps.append(("model", model))
    return Pipeline(steps)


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