"""Chọn mô hình phân loại ROI theo thời gian."""

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    precision_recall_curve,
)
from sklearn.linear_model import HuberRegressor, LogisticRegression, Ridge

from .experiments import build_models, make_pipeline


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


def compare_roi_scores(
    X_train,
    y_reg_train,
    y_class_train,
    train_metadata,
    X_valid,
    y_class_valid,
    valid_metadata,
    *,
    periods=((1991, 1994), (1995, 1998), (1999, 2001)),
    logistic_c=1.0,
):
    """So sánh hồi cứu AP theo thời gian; không đọc hoặc đánh giá test.

    Hai điểm từ hồi quy là log1p(doanh thu dự đoán) trừ
    log1p(3.5 * budget P02). Đây là điểm xếp hạng, KHÔNG là xác suất.
    Các đặc trưng P02 chưa được xác nhận có sẵn trước công chiếu.
    Chọn mô hình bằng AP trung bình các fold, chọn ngưỡng F1 bằng các
    dự đoán ngoài mẫu của cùng fold; điểm chọn có thể lạc quan.

    Trả về (bảng từng fold, bảng validation của phương án được chọn).
    """
    if not (
        X_train.index.equals(y_reg_train.index)
        and X_train.index.equals(y_class_train.index)
        and X_train.index.equals(train_metadata.index)
        and X_valid.index.equals(y_class_valid.index)
        and X_valid.index.equals(valid_metadata.index)
    ):
        raise ValueError("Chi muc X, nhan va metadata khong khop.")
    if not X_train.index.is_unique or not X_valid.index.is_unique:
        raise ValueError("Chi muc dong bi trung.")
    if not X_train.index.intersection(X_valid.index).empty:
        raise ValueError("Chi muc train va validation chong lan.")
    if X_train.columns.has_duplicates or not X_train.columns.equals(X_valid.columns):
        raise ValueError("Danh sach dac trung train va validation khong khop.")
    if not {"budget_log1p", "competition_density_snapshot"}.issubset(X_train.columns):
        raise ValueError("Thieu budget_log1p hoac competition_density_snapshot.")
    if not np.isfinite(y_reg_train.to_numpy(dtype=float)).all():
        raise ValueError("Nhan doanh thu log khong huu han.")
    for labels in (y_class_train, y_class_valid):
        if labels.isna().any() or set(labels.unique()) != {0, 1}:
            raise ValueError("Nhan ROI can co du hai lop 0 va 1.")
    for metadata in (train_metadata, valid_metadata):
        if not np.isfinite(metadata["year"].to_numpy(dtype=float)).all():
            raise ValueError("Nam phai huu han.")
    if train_metadata["year"].max() >= valid_metadata["year"].min():
        raise ValueError("Validation phai nam sau train.")
    if "movie_key" in train_metadata and "movie_key" in valid_metadata:
        if set(train_metadata["movie_key"]) & set(valid_metadata["movie_key"]):
            raise ValueError("Train va validation trung ma phim.")

    years = train_metadata["year"]
    folds = []
    used_years = set()
    for start, end in periods:
        if start > end or any(year in used_years for year in range(start, end + 1)):
            raise ValueError("Cac giai doan phai hop le va khong trung nhau.")
        if end >= valid_metadata["year"].min():
            raise ValueError("Giai doan noi bo cham moc validation ben ngoai.")
        used_years.update(range(start, end + 1))
        fit_mask = years.lt(start)
        check_mask = years.between(start, end)
        if not fit_mask.any() or not check_mask.any():
            raise ValueError(f"Khong du du lieu cho giai doan {start}-{end}.")
        if y_class_train.loc[fit_mask].nunique() != 2 or y_class_train.loc[check_mask].nunique() != 2:
            raise ValueError("Moi phan train va validation noi bo can du hai lop.")
        folds.append((start, end, fit_mask, check_mask))
    if not folds:
        raise ValueError("Can it nhat mot giai doan noi bo.")

    factories = {
        "huber": lambda: HuberRegressor(epsilon=1.35, max_iter=30000),
        "ridge": lambda: Ridge(alpha=1.0),
        "logistic": lambda: LogisticRegression(C=logistic_c, max_iter=2000),
    }

    def score_model(name, columns, train_X, train_reg, train_class, check_X):
        model = make_pipeline(factories[name](), scale=True)
        model.fit(train_X[columns], train_class if name == "logistic" else train_reg)
        if name == "logistic":
            return model.predict_proba(check_X[columns])[:, 1]
        median = train_X["budget_log1p"].median()
        if not np.isfinite(median) or median <= 0:
            raise ValueError("Train khong co ngan sach P02 hop le.")
        budget_log = check_X["budget_log1p"].fillna(median).to_numpy(dtype=float)
        if not np.isfinite(budget_log).all() or (budget_log <= 0).any():
            raise ValueError("Ngan sach P02 khong hop le.")
        boundary = np.log1p(3.5 * np.expm1(budget_log))
        return model.predict(check_X[columns]) - boundary

    candidates = [
        (name, f"{name}_{suffix}", excluded)
        for name in factories
        for suffix, excluded in (
            ("day_du", ()),
            ("bo_canh_tranh", ("competition_density_snapshot",)),
        )
    ]
    # Một ứng viên được khảo sát thêm sau các thử nghiệm ban đầu. Việc thử
    # nhiều nhóm và chọn trên cùng các fold làm AP chọn được có thể lạc quan.
    extra_excluded = ("competition_density_snapshot", "cast_count", "director_count", "lead_cast_count")
    if set(extra_excluded).issubset(X_train.columns):
        candidates.append(("logistic", "logistic_bo_canh_tranh_va_so_luong_credits", extra_excluded))

    rows, oof = [], {}
    for name, variant, excluded in candidates:
        columns = [c for c in X_train.columns if c not in excluded]
        labels_parts, score_parts = [], []
        for start, end, fit_mask, check_mask in folds:
            scores = score_model(
                name, columns, X_train.loc[fit_mask], y_reg_train.loc[fit_mask],
                y_class_train.loc[fit_mask], X_train.loc[check_mask],
            )
            labels = y_class_train.loc[check_mask].to_numpy()
            labels_parts.append(labels)
            score_parts.append(scores)
            rows.append({
                "phuong_an": variant, "mo_hinh": name,
                "bo_canh_tranh": "competition_density_snapshot" in excluded,
                "cot_loai_bo": excluded,
                "giai_doan": f"{start}-{end}", "so_phim": len(labels),
                "average_precision": average_precision_score(labels, scores),
            })
        oof[variant] = (np.concatenate(labels_parts), np.concatenate(score_parts))

    cv = pd.DataFrame(rows)
    ranking = cv.groupby("phuong_an")["average_precision"].mean().sort_values(
        ascending=False, kind="stable"
    )
    selected = ranking.index[0]
    selected_row = cv.loc[cv["phuong_an"].eq(selected)].iloc[0]
    labels, scores = oof[selected]
    precision, recall, thresholds = precision_recall_curve(labels, scores)
    f1 = np.divide(
        2 * precision[:-1] * recall[:-1], precision[:-1] + recall[:-1],
        out=np.zeros_like(precision[:-1]), where=(precision[:-1] + recall[:-1]) != 0,
    )
    # thresholds tăng dần: argmax ưu tiên ngưỡng thấp hơn nếu bằng điểm.
    threshold = float(thresholds[np.argmax(f1)])
    name = selected_row["mo_hinh"]
    excluded = selected_row["cot_loai_bo"]
    drop_competition = bool(selected_row["bo_canh_tranh"])
    columns = [c for c in X_train.columns if c not in excluded]
    valid_scores = score_model(name, columns, X_train, y_reg_train, y_class_train, X_valid)
    predicted = (valid_scores >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_class_valid, predicted, labels=[0, 1]).ravel()
    result = pd.DataFrame([{
        "phuong_an": selected, "mo_hinh": name, "bo_canh_tranh": drop_competition,
        "cot_loai_bo": excluded,
        "loai_diem": "xac_suat_logistic" if name == "logistic" else "diem_hoi_quy_khong_phai_xac_suat",
        "ap_trung_binh_fold": float(ranking.iloc[0]), "nguong_chon_tu_oof": threshold,
        "average_precision": average_precision_score(y_class_valid, valid_scores),
        "precision": precision_score(y_class_valid, predicted, zero_division=0),
        "recall": recall_score(y_class_valid, predicted, zero_division=0),
        "f1": f1_score(y_class_valid, predicted, zero_division=0),
        "tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp),
    }])
    return cv, result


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