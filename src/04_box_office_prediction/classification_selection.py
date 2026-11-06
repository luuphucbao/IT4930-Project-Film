"""Chọn mô hình phân loại ROI theo thời gian."""

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from .experiments import build_models


def select_classifier(
    X_train,
    y_train,
    train_metadata,
    X_valid,
    y_valid,
    *,
    inner_train_end_year=1997,
):
    """Chọn mô hình và ngưỡng trong train, đánh giá trên validation."""
    if not (
        X_train.index.equals(y_train.index)
        and X_train.index.equals(train_metadata.index)
    ):
        raise ValueError("Chi muc X, nhan va metadata train khong khop.")
    if not X_valid.index.equals(y_valid.index):
        raise ValueError("Chi muc X va nhan validation khong khop.")

    years = train_metadata["year"]
    inner_train = years.le(inner_train_end_year)
    inner_valid = years.gt(inner_train_end_year)
    if not inner_train.any() or not inner_valid.any():
        raise ValueError("Mot tap train noi bo dang rong.")
    if (
        y_train.loc[inner_train].nunique() != 2
        or y_train.loc[inner_valid].nunique() != 2
    ):
        raise ValueError("Hai tap noi bo can co du hai lop.")

    _, models, missing = build_models()
    if missing:
        print("Thu vien chua cai, bo qua:", ", ".join(missing))

    results = []
    probabilities = {}
    for name, model in models.items():
        print(f"Dang danh gia phan loai noi bo: {name}")
        model.fit(X_train.loc[inner_train], y_train.loc[inner_train])
        probability = model.predict_proba(X_train.loc[inner_valid])[:, 1]
        probabilities[name] = probability
        results.append({
            "model": name,
            "average_precision": average_precision_score(
                y_train.loc[inner_valid], probability
            ),
        })

    ranking = pd.DataFrame(results).sort_values(
        ["average_precision", "model"], ascending=[False, True]
    ).reset_index(drop=True)
    selected_name = ranking.loc[0, "model"]
    selected_probability = probabilities[selected_name]
    inner_labels = y_train.loc[inner_valid]

    threshold_results = []
    for threshold in np.arange(0.10, 0.81, 0.05):
        predicted = (selected_probability >= threshold).astype(int)
        threshold_results.append({
            "threshold": round(float(threshold), 2),
            "f1": f1_score(inner_labels, predicted, zero_division=0),
        })
    thresholds = pd.DataFrame(threshold_results).sort_values(
        ["f1", "threshold"], ascending=[False, True]
    )
    selected_threshold = float(thresholds.iloc[0]["threshold"])

    selected_model = models[selected_name]
    selected_model.fit(X_train, y_train)
    valid_probability = selected_model.predict_proba(X_valid)[:, 1]
    valid_prediction = (valid_probability >= selected_threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(
        y_valid, valid_prediction, labels=[0, 1]
    ).ravel()
    valid_metrics = {
        "model": selected_name,
        "threshold": selected_threshold,
        "precision": precision_score(y_valid, valid_prediction, zero_division=0),
        "recall": recall_score(y_valid, valid_prediction, zero_division=0),
        "f1": f1_score(y_valid, valid_prediction, zero_division=0),
        "average_precision": average_precision_score(y_valid, valid_probability),
        "du_dung_roi_thap": int(tn),
        "du_nham_roi_cao": int(fp),
        "bo_sot_roi_cao": int(fn),
        "du_dung_roi_cao": int(tp),
    }
    return ranking, thresholds, valid_metrics
