# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/classification.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Tạo nhãn phân loại phim có ROI cao từ ngân sách và doanh thu thực tế, đồng thời
#            đánh giá các mô hình cơ sở (Dummy Prior, LogisticRegression).
# ==============================================================================

"""Tạo nhãn và đánh giá baseline phân loại ROI cho P04."""

import numpy as np
import pandas as pd

from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .preprocessing import create_imputer


# Kiểm tra tính hợp lệ của ngân sách/doanh thu và tạo nhãn nhị phân high_roi theo ngưỡng ROI chỉ
# định.
def create_high_roi_labels(frame, threshold=2.5):
    """Tạo nhãn từ tài chính thực tế của phim."""
    budget = frame["budget"]
    revenue = frame["revenue"]

    if not np.isfinite(budget).all() or (budget <= 0).any():
        raise ValueError("Ngan sach phai huu han va lon hon 0.")

    if not np.isfinite(revenue).all() or (revenue <= 0).any():
        raise ValueError("Doanh thu phai huu han va lon hon 0.")

    roi = (revenue - budget) / budget
    return (roi >= threshold).astype(int).rename("high_roi")


# Huấn luyện DummyClassifier và LogisticRegression trên tập train rồi đánh giá Precision, Recall, F1
# và Average Precision trên validation.
def evaluate_classification_baselines(
    X_train,
    y_train,
    X_valid,
    y_valid,
):
    """Huấn luyện trên train, đánh giá trên validation."""
    if not (
        X_train.index.equals(y_train.index)
        and X_valid.index.equals(y_valid.index)
    ):
        raise ValueError("Chi muc dac trung va nhan khong khop.")

    if y_train.nunique() != 2 or y_valid.nunique() != 2:
        raise ValueError("Train va validation can co du hai lop.")

    models = {
        "dummy_prior": Pipeline([
            ("imputer", create_imputer()),
            ("model", DummyClassifier(strategy="prior")),
        ]),
        "logistic": Pipeline([
            ("imputer", create_imputer()),
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(max_iter=1000)),
        ]),
    }

    results = []

    for name, model in models.items():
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

    return pd.DataFrame(results)