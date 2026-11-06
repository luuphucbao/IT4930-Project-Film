"""Chọn ngưỡng phân loại ROI bằng dữ liệu train theo thời gian."""

import numpy as np
import pandas as pd

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from .experiments import make_pipeline


def evaluate_thresholds(
    X_train,
    y_train,
    train_metadata,
    X_valid,
    y_valid,
    *,
    inner_train_end_year=1997,
):
    """Chọn ngưỡng trên train nội bộ, đánh giá trên validation."""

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

    print("\n--- CHIA TRAIN NOI BO CHO NGUONG ROI ---")
    print(
        f"Train noi bo: {inner_train.sum()} phim, "
        f"den nam {inner_train_end_year}"
    )
    print(
        f"Validation noi bo: {inner_valid.sum()} phim, "
        f"tu nam {inner_train_end_year + 1}"
    )

    inner_model = make_pipeline(
        LogisticRegression(max_iter=1000),
        scale=True,
    )

    inner_model.fit(
        X_train.loc[inner_train],
        y_train.loc[inner_train],
    )

    inner_probability = inner_model.predict_proba(
        X_train.loc[inner_valid]
    )[:, 1]

    inner_labels = y_train.loc[inner_valid]

    # Các ngưỡng ứng viên được chọn trước.
    thresholds = np.arange(0.10, 0.81, 0.05)

    threshold_scores = []

    for threshold in thresholds:
        predicted = (inner_probability >= threshold).astype(int)

        threshold_scores.append({
            "threshold": round(float(threshold), 2),
            "f1": f1_score(
                inner_labels,
                predicted,
                zero_division=0,
            ),
        })

    # Nếu bằng điểm F1, ưu tiên ngưỡng nhỏ hơn.
    scores = pd.DataFrame(threshold_scores)
    best_row = scores.sort_values(
        ["f1", "threshold"],
        ascending=[False, True],
    ).iloc[0]

    selected_threshold = float(best_row["threshold"])

    # Fit lại trên toàn bộ train, sau đó đánh giá validation.
    final_model = make_pipeline(
        LogisticRegression(max_iter=1000),
        scale=True,
    )
    final_model.fit(X_train, y_train)

    valid_probability = final_model.predict_proba(X_valid)[:, 1]

    rows = []

    for name, threshold in [
        ("tat_ca_roi_cao", 0.0),
        ("mac_dinh", 0.5),
        ("chon_tren_train_noi_bo", selected_threshold),
    ]:
        predicted = (valid_probability >= threshold).astype(int)

        tn, fp, fn, tp = confusion_matrix(
            y_valid,
            predicted,
            labels=[0, 1],
        ).ravel()

        rows.append({
            "du_dung_roi_thap": int(tn),
            "du_nham_roi_cao": int(fp),
            "bo_sot_roi_cao": int(fn),
            "du_dung_roi_cao": int(tp),
            "cach_chon": name,
            "threshold": threshold,
            "precision": precision_score(
                y_valid,
                predicted,
                zero_division=0,
            ),
            "recall": recall_score(
                y_valid,
                predicted,
                zero_division=0,
            ),
            "f1": f1_score(
                y_valid,
                predicted,
                zero_division=0,
            ),
            "average_precision": average_precision_score(
                y_valid,
                valid_probability,
            ),
            "so_phim_du_doan_roi_cao": int(predicted.sum()),
        })

    return selected_threshold, scores, pd.DataFrame(rows)