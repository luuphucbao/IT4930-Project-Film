# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/classification_selection.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Khảo sát, lựa chọn mô hình và ngưỡng phân loại ROI theo các giai đoạn thời gian
#            trong tập train, đồng thời xuất báo cáo đối chiếu validation hồi cứu.
# ==============================================================================

"""Chọn mô hình phân loại ROI theo thời gian."""

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    auc,
    f1_score,
    precision_score,
    recall_score,
    precision_recall_curve,
    roc_auc_score,
)
from sklearn.linear_model import HuberRegressor, LogisticRegression, Ridge

from .experiments import build_models, make_pipeline


# Đánh giá LogisticRegression theo các fold mở rộng trong train với ngưỡng F1 chọn từ dự đoán ngoài
# mẫu của các giai đoạn trước.
def compare_forward_roi_thresholds(
    features, labels, metadata,
    *, periods=None,
):
    """So sánh Logistic trên train theo thời gian, không dùng validation/test.

    Ngưỡng của mỗi giai đoạn được chọn theo F1 trên các dự đoán ngoài mẫu
    của các giai đoạn trước. Giai đoạn đầu chưa có ngưỡng để đánh giá.
    Kết quả là khảo sát hồi cứu, không thay đổi mô hình bàn giao.
    """
    from . import config
    from .experiments import ROI_BENCHMARK_FEATURES

    if periods is None:
        periods = tuple((start, stop) for _, start, stop in config.FOLD_PERIODS)
    columns = list(ROI_BENCHMARK_FEATURES)
    if not (features.index.equals(labels.index) and features.index.equals(metadata.index)):
        raise ValueError("Chi muc dac trung, nhan va metadata khong khop.")
    if not features.index.is_unique or features.columns.has_duplicates:
        raise ValueError("Chi muc hoac cot dac trung bi trung.")
    if not set(columns).issubset(features.columns):
        raise ValueError("Thieu cot dac trung ROI can thiet.")
    if np.isinf(features[columns].to_numpy(dtype=float)).any():
        raise ValueError("Dac trung khong duoc chua vo cuc.")
    if labels.isna().any() or set(labels.unique()) != {0, 1}:
        raise ValueError("Nhan ROI can co du hai lop 0 va 1.")
    if "year" not in metadata or not np.isfinite(metadata["year"].to_numpy(dtype=float)).all():
        raise ValueError("Nam phai ton tai va huu han.")
    years = metadata["year"].to_numpy(dtype=float)
    if (years <= 0).any() or (years != np.floor(years)).any():
        raise ValueError("Nam phai la so nguyen duong.")
    if (years > config.TRAIN_END_YEAR).any():
        raise ValueError("Du lieu vuot moc train; khong dung validation hoac test.")
    if "movie_key" in metadata and (metadata["movie_key"].isna().any()
                                     or not metadata["movie_key"].is_unique):
        raise ValueError("Ma phim thieu hoac trung lap.")

    folds = []
    last_end = None
    for start, end in periods:
        if (isinstance(start, (bool, np.bool_)) or isinstance(end, (bool, np.bool_))
                or not isinstance(start, (int, np.integer)) or not isinstance(end, (int, np.integer))):
            raise ValueError("Moc giai doan phai la nam nguyen.")
        if start <= 0 or end > config.TRAIN_END_YEAR:
            raise ValueError("Giai doan vuot moc train hoac nam khong hop le.")
        if start > end or (last_end is not None and start <= last_end):
            raise ValueError("Cac giai doan phai theo thu tu va khong chong lan.")
        fit, check = metadata["year"].lt(start), metadata["year"].between(start, end)
        if not fit.any() or not check.any() or labels.loc[fit].nunique() != 2 or labels.loc[check].nunique() != 2:
            raise ValueError("Moi phan train va danh gia can co du hai lop.")
        folds.append((start, end, fit, check))
        last_end = end
    if len(folds) < 2:
        raise ValueError("Can it nhat hai giai doan de danh gia nguong.")

    summaries, predictions = [], []
    for name, weight in (("logistic", None), ("logistic_balanced", "balanced")):
        previous_labels, previous_scores = [], []
        for start, end, fit, check in folds:
            model = make_pipeline(LogisticRegression(C=1.0, class_weight=weight, max_iter=2000), scale=True)
            model.fit(features.loc[fit, columns], labels.loc[fit])
            scores = model.predict_proba(features.loc[check, columns])[:, 1]
            actual = labels.loc[check].to_numpy()
            threshold = None
            metrics = {"precision": None, "recall": None, "f1": None, "balanced_accuracy": None}
            predicted = np.full(len(actual), np.nan)
            if previous_labels:
                precision, recall, thresholds = precision_recall_curve(
                    np.concatenate(previous_labels), np.concatenate(previous_scores)
                )
                denominator = precision[:-1] + recall[:-1]
                f1 = np.divide(2 * precision[:-1] * recall[:-1], denominator,
                               out=np.zeros_like(thresholds), where=denominator != 0)
                threshold = float(thresholds[np.argmax(f1)])
                predicted = (scores >= threshold).astype(int)
                metrics = {
                    "precision": float(precision_score(actual, predicted, zero_division=0)),
                    "recall": float(recall_score(actual, predicted, zero_division=0)),
                    "f1": float(f1_score(actual, predicted, zero_division=0)),
                    "balanced_accuracy": float(balanced_accuracy_score(actual, predicted)),
                }
            period = f"{start}-{end}"
            summaries.append({"model": name, "period": period, "n": len(actual),
                              "positive_rate": float(actual.mean()),
                              "average_precision": float(average_precision_score(actual, scores)),
                              "threshold": threshold,
                              "threshold_history_n": sum(len(part) for part in previous_labels),
                              **metrics})
            predictions.append(pd.DataFrame({
                "model": name, "period": period, "year": metadata.loc[check, "year"],
                "label": actual, "score": scores, "threshold": threshold, "prediction": predicted,
            }, index=features.index[check]))
            previous_labels.append(actual)
            previous_scores.append(scores)
    non_empty = [p for p in predictions if not p.empty]
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=FutureWarning)
        pred_df = pd.concat(non_empty) if non_empty else pd.DataFrame()
    return pd.DataFrame(summaries), pred_df


# Nạp dữ liệu train, chạy khảo sát ngưỡng ROI xuôi thời gian và in bảng tổng hợp mà không thay đổi
# bundle.
def run_forward_roi_threshold_study():
    """Chỉ nạp train; in kết quả khảo sát và không ghi tệp hay bundle."""
    from .experiments import load_retrospective_study_data

    features, _, labels, metadata = load_retrospective_study_data(train_only=True)
    summary, predictions = compare_forward_roi_thresholds(features, labels, metadata)
    print("Khao sat ROI hoi cuu tren train; khong nap P03 validation/test va khong doi bundle.")
    print("Nguong chon theo F1 tren cac du doan ngoai mau cua cac fold truoc.")
    print(summary.round(5).to_string(index=False))
    print("Cac fold da duoc khao sat nhieu lan; day khong la danh gia doc lap.")
    return summary, predictions



# Chọn bộ phân loại và ngưỡng quyết định trên lát cắt train nội bộ theo năm rồi đánh giá trên tập
# validation.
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


# So sánh hồi cứu điểm xếp hạng ROI giữa Logistic trực tiếp và điểm suy từ mô hình hồi quy trên các
# fold thời gian và validation.
def compare_roi_scores(
    X_train,
    y_reg_train,
    y_class_train,
    train_metadata,
    X_valid,
    y_class_valid,
    valid_metadata,
    *,
    periods=None,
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
    if periods is None:
        from . import config
        periods = tuple((start, stop) for _, start, stop in config.FOLD_PERIODS)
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

    # Huấn luyện mô hình thành phần và tính xác suất (Logistic) hoặc điểm xếp hạng chênh lệch log
    # doanh thu so với ngưỡng ROI (hồi quy).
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


# Tối ưu ngưỡng phân loại ROI trên lát cắt train nội bộ theo năm và đo các chỉ số phân loại tương
# ứng trên tập validation.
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


# Tạo bảng đối chiếu từng phim giữa nhãn ROI thực tế và xác suất/dự đoán từ bundle predictor đã lưu.
def roi_validation_table(predictor, features, labels, metadata, *, task="blockbuster"):
    """Đối chiếu nhãn ROI thực tế với kết quả của bundle đã lưu."""
    if features.empty or not features.index.is_unique:
        raise ValueError("Du lieu rong hoac chi muc bi trung.")
    if not features.index.equals(labels.index) or not features.index.equals(metadata.index):
        raise ValueError("Chi muc dac trung, nhan va metadata khong khop.")
    if not {"movie_key", "title", "year"}.issubset(metadata.columns):
        raise ValueError("Metadata thieu movie_key, title hoac year.")
    if labels.isna().any() or not labels.isin([0, 1]).all():
        raise ValueError("Nhan validation phai la 0 hoac 1.")
    predictions = predictor.predict(features)
    if not predictions.index.equals(features.index):
        raise ValueError("Chi muc ket qua du doan khong khop.")
    table = metadata[["movie_key", "title", "year"]].copy()
    table["actual_roi_high"] = labels.astype(int)
    table["roi_score"] = predictions["roi_score"]
    table["roi_score_type"] = predictions["roi_score_type"]
    table["roi_threshold"] = predictions["roi_threshold"]
    table["predicted_roi_high"] = predictions["roi_high"].astype(int)
    if getattr(predictor, "bundle", {}).get("bundle_format_version") == 2:
        from .models import ROI_TASKS, apply_decision_rule
        if task not in ROI_TASKS:
            raise ValueError("Tac vu ROI khong hop le.")
        field = {"breakeven": "prob_breakeven", "high_roi": "prob_high_roi", "blockbuster": "prob_blockbuster"}[task]
        thresholds = apply_decision_rule(predictor.bundle["roi_models"][task], features)
        table["roi_score"] = predictions[field]
        table["roi_threshold"] = thresholds
        table["predicted_roi_high"] = (predictions[field] >= thresholds).astype(int)
    table["outcome"] = np.select(
        [table.actual_roi_high.eq(1) & table.predicted_roi_high.eq(1),
         table.actual_roi_high.eq(0) & table.predicted_roi_high.eq(1),
         table.actual_roi_high.eq(1) & table.predicted_roi_high.eq(0)],
        ["TP", "FP", "FN"], default="TN",
    )
    table["missing_feature_count"] = predictions["missing_feature_count"]
    table["budget_imputed"] = predictions["budget_imputed"]
    return table


# Tổng hợp các chỉ số phân loại (Precision, Recall, F1, Balanced Accuracy, AP, ROC-AUC) của mô hình
# và so với mốc dự đoán toàn dương.
def summarize_roi_validation(table):
    """Tính chỉ số mô hình và mốc dự đoán tất cả phim có ROI cao."""
    from sklearn.metrics import balanced_accuracy_score

    actual = table["actual_roi_high"].to_numpy()
    classes = set(np.unique(actual))
    if len(actual) == 0 or not classes.issubset({0, 1}):
        raise ValueError("Validation phai co nhan ROI 0 hoac 1.")
    has_both_classes = classes == {0, 1}
    has_positive = 1 in classes
    score = table["roi_score"].to_numpy(dtype=float)
    if not np.isfinite(score).all():
        raise ValueError("Diem ROI phai huu han.")
    # Tính bộ chỉ số phân loại và ma trận nhầm lẫn từ vector nhãn dự đoán nhị phân.
    def metrics(predicted):
        tn, fp, fn, tp = confusion_matrix(actual, predicted, labels=[0, 1]).ravel()
        return {
            "precision": float(precision_score(actual, predicted, zero_division=0)),
            "recall": float(recall_score(actual, predicted, zero_division=0)),
            "f1": float(f1_score(actual, predicted, zero_division=0)),
            "balanced_accuracy": (float(balanced_accuracy_score(actual, predicted))
                                  if has_both_classes else None),
            "confusion": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
        }

    model = metrics(table["predicted_roi_high"].to_numpy())
    model["average_precision"] = (float(average_precision_score(actual, score))
                                  if has_positive else None)
    if has_positive:
        precision, recall, _ = precision_recall_curve(actual, score)
        model["pr_auc_trapezoidal"] = float(auc(recall, precision))
    else:
        model["pr_auc_trapezoidal"] = None
    model["roc_auc"] = float(roc_auc_score(actual, score)) if has_both_classes else None
    baseline = metrics(np.ones(len(actual), dtype=int))
    baseline["average_precision"] = (float(average_precision_score(actual, np.ones(len(actual))))
                                     if has_positive else None)
    baseline["roc_auc"] = 0.5 if has_both_classes else None
    return {
        "count": len(actual), "actual_high_count": int(actual.sum()),
        "actual_high_fraction": float(actual.mean()),
        "model": model, "baseline_always_high": baseline,
    }


# Xuất báo cáo JSON, bảng CSV và biểu đồ đánh giá phân loại ROI trên tập validation hồi cứu kèm kiểm
# tra vân tay dữ liệu.
def write_roi_validation_report(output_dir=None, bundle_path=None, *, overwrite=False):
    """Tạo báo cáo validation hồi cứu, không đánh giá test hoặc ghi đè trừ khi overwrite=True."""
    import hashlib
    import json
    from pathlib import Path

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from . import config, data_checks
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor, DEFAULT_BUNDLE

    output_dir = Path(output_dir) if output_dir is not None else (
        Path(__file__).resolve().parent / "artifacts" / "roi_validation"
    )
    if output_dir.exists() and not overwrite:
        raise FileExistsError(f"Thu muc da ton tai, khong ghi de: {output_dir}")
    config.resolve_inputs()
    predictor = BoxOfficePredictor(bundle_path)
    bundle_data = predictor.bundle.get("data", {})
    if (bundle_data.get("train_end_year") != config.TRAIN_END_YEAR
            or bundle_data.get("validation_end_year") != config.VALIDATION_END_YEAR):
        raise ValueError("Moc chia hien tai khac bundle; khong the doi chieu validation.")
    paths = {
        "p03_analysis": config.P03_PATH,
        "p02_candidate_features": config.P02_RUN / "features" / "p04_candidate_features.parquet",
    }
    for name, path in paths.items():
        digest = hashlib.sha256()
        with path.open("rb") as file:
            for chunk in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != bundle_data.get(name, {}).get("sha256"):
            raise ValueError(f"Du lieu {name} khac ban huan luyen bundle.")

    data_checks.verify_identity_inputs(bundle_data, config.INPUT_ROOT)

    # Cùng bộ lọc nhận diện như lúc huấn luyện; hàm nạp train và validation,
    # nhưng không nạp P03 test và báo cáo chỉ dùng validation.
    from .error_analysis import load_validation_features
    features, _, labels, metadata = load_validation_features(predictor)
    table = roi_validation_table(predictor, features, labels, metadata)
    summary = {
        "split": "validation", "mode": "retrospective",
        "roi_definition": "(revenue - budget) / budget >= 2.5",
        "method": predictor.roi_method, "score_type": predictor.roi_score_type,
        "threshold": float(predictor.bundle["roi_models"]["blockbuster"]["threshold"] if predictor.bundle.get("bundle_format_version") == 2 else predictor.roi_threshold),
        "results": summarize_roi_validation(table),
        "notes": [
            "Validation has been inspected repeatedly; this is not an independent evaluation.",
            "P02 features are not certified available before release.",
            ("Input fingerprints cover three identity inputs but not the entire handoff."
             if bundle_data.get("identity_inputs") else
             "Input fingerprints do not cover all handoff and identity files."),
            "A regression-derived ROI score is a ranking score, not a probability.",
            "ROC-AUC and balanced accuracy are null when validation has one class; average precision is null when there are no positive labels.",
            "PR-AUC uses trapezoidal interpolation and is distinct from average precision; it is null without positive labels.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_dir / "validation_predictions.csv", index=False, encoding="utf-8-sig")
    with (output_dir / "validation_summary.json").open("w" if overwrite else "x", encoding="utf-8") as file:
        json.dump(summary, file, ensure_ascii=False, indent=2, allow_nan=False)

    matrix = confusion_matrix(table.actual_roi_high, table.predicted_roi_high, labels=[0, 1])
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    axes[0].imshow(matrix, cmap="Blues")
    for row in range(2):
        for col in range(2):
            color = "white" if matrix[row, col] > matrix.max() / 2 else "black"
            axes[0].text(col, row, str(matrix[row, col]), ha="center", va="center", color=color)
    axes[0].set(xticks=[0, 1], yticks=[0, 1], xticklabels=["Không cao", "Cao"],
                yticklabels=["Không cao", "Cao"], xlabel="Nhãn ROI dự đoán",
                ylabel="Nhãn ROI thực tế", title="Ma trận phân loại")
    if summary["results"]["actual_high_count"]:
        precision, recall, _ = precision_recall_curve(table.actual_roi_high, table.roi_score)
        axes[1].plot(recall, precision, label=f"Mô hình AP = {summary['results']['model']['average_precision']:.3f}")
    else:
        axes[1].text(0.5, 0.5, "Không có phim ROI cao", ha="center", va="center")
    axes[1].axhline(summary["results"]["actual_high_fraction"], linestyle="--", color="black",
                    label="Mốc: dự đoán tất cả ROI cao")
    axes[1].set(xlabel="Recall", ylabel="Precision", xlim=(0, 1), ylim=(0, 1),
                title="Đường Precision–Recall")
    axes[1].legend()
    fig.suptitle("P04 ROI – validation hồi cứu (chưa độc lập)")
    fig.tight_layout()
    fig.savefig(output_dir / "validation_roi.png", dpi=300)
    plt.close(fig)
    print(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False))
    print(f"Da luu bao cao ROI: {output_dir}")
    return table, summary


# Phân tích tham số dòng lệnh để chạy chế độ xuất báo cáo validation hoặc khảo sát ngưỡng xuôi thời
# gian.
def parse_args(argv=None):
    import argparse
    from . import config

    parser = argparse.ArgumentParser(description="Danh gia phan loai ROI hoi cuu.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true", help="Tao bao cao validation.")
    mode.add_argument("--forward-threshold-study", action="store_true",
                      help="So sanh nguong tren cac fold thoi gian trong train.")
    parser.add_argument("--output-dir", help="Thu muc moi de luu bao cao; khong ghi de.")
    parser.add_argument("--bundle", help="Duong dan bundle do nhom tao, chi nap file tin cay.")
    config.add_runtime_arguments(parser)
    args = parser.parse_args(argv)
    if args.forward_threshold_study:
        if args.output_dir or args.bundle:
            parser.error("--output-dir va --bundle chi dung voi --report")
    config.configure_from_args(parser, args)
    return args


if __name__ == "__main__":
    args = parse_args()
    if args.forward_threshold_study:
        run_forward_roi_threshold_study()
    else:
        write_roi_validation_report(args.output_dir, args.bundle)
