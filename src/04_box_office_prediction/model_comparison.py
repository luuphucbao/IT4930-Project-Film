# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/model_comparison.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : So sánh chặt chẽ hai bundle mô hình P04 tin cậy trên cùng tập validation hồi cứu
#            về cả chỉ số hồi quy doanh thu lẫn phân loại ROI mà không huấn luyện lại.
# ==============================================================================

"""So sánh hai bundle tin cậy trên cùng một tập validation hồi cứu.

Không fit lại mô hình, không sử dụng tập test và không ghi file. Kết quả
chỉ mô tả tập được truyền vào, không bảo đảm hiệu quả trên phim tương lai.
"""

import numpy as np
import pandas as pd

from .classification_selection import summarize_roi_validation
from .data_checks import verify_training_key_overlap
from .error_analysis import summarize_revenue_errors
from .predictor import BoxOfficePredictor

LOWER_IS_BETTER = (
    "mae_usd", "median_absolute_error_usd", "rmse_log",
    "mean_absolute_percentage_error", "median_absolute_percentage_error",
)
HIGHER_IS_BETTER = (
    "r2_log", "within_50_percent_fraction", "f1", "precision", "recall",
    "balanced_accuracy", "average_precision", "pr_auc_trapezoidal", "roc_auc",
)


# So sánh đồng thời mọi chỉ số tối thiểu hóa và tối đa hóa giữa ứng viên và baseline để xác định
# trạng thái không suy giảm và cải thiện nghiêm ngặt.
def _compare_metrics(baseline, candidate):
    """So sánh chặt tất cả chỉ số; giá trị chưa xác định không được coi là đạt."""
    checks = {
        key: (None if candidate[key] is None or baseline[key] is None
              else bool(candidate[key] <= baseline[key]))
        for key in LOWER_IS_BETTER
    }
    checks.update({
        key: (None if candidate[key] is None or baseline[key] is None
              else bool(candidate[key] >= baseline[key]))
        for key in HIGHER_IS_BETTER
    })
    strictly_better = (any(candidate[key] < baseline[key] for key in LOWER_IS_BETTER
                           if candidate[key] is not None and baseline[key] is not None)
                       or any(candidate[key] > baseline[key] for key in HIGHER_IS_BETTER
                              if candidate[key] is not None and baseline[key] is not None))
    not_worse = all(value is True for value in checks.values())
    return checks, not_worse, not_worse and strictly_better


# Nạp hai bundle, kiểm tra chồng lấn khóa train/validation và đối chiếu toàn bộ chỉ số doanh thu
# cùng phân loại ROI trên cùng tập phim.
def compare_bundles(baseline_path, candidate_path, features, target_log_revenue, roi_labels, metadata,
                    *, candidate_features=None):
    """Đánh giá hai mô hình trên cùng phim; các chỉ mục phải trùng thứ tự.

    ``features`` là DataFrame đặc trưng P02, ``target_log_revenue`` và
    ``roi_labels`` là Series. ``metadata`` phải có cột ``year``; nếu có
    cột ``split``, mọi giá trị phải là ``validation``. Caller chịu trách
    nhiệm chọn đúng tập validation và bảo vệ tập test. Cả hai file joblib
    phải là nguồn tin cậy vì việc nạp joblib có thể thực thi mã.
    """
    if not isinstance(features, pd.DataFrame) or not isinstance(metadata, pd.DataFrame):
        raise TypeError("features va metadata phai la DataFrame.")
    if not isinstance(target_log_revenue, pd.Series) or not isinstance(roi_labels, pd.Series):
        raise TypeError("Muc tieu doanh thu va nhan ROI phai la Series.")
    if len(features) == 0 or not features.index.is_unique:
        raise ValueError("Validation rong hoac chi muc phim bi trung.")
    if any(not features.index.equals(item.index) for item in (target_log_revenue, roi_labels, metadata)):
        raise ValueError("Chi muc validation khong khop thu tu.")
    if not features.columns.is_unique or not metadata.columns.is_unique:
        raise ValueError("Ten cot bi trung.")
    if "year" not in metadata:
        raise ValueError("Metadata validation thieu nam.")
    if "split" in metadata and not metadata["split"].eq("validation").fillna(False).all():
        raise ValueError("Chi duoc so sanh tren validation, khong dung test.")
    if "movie_key" in metadata and (metadata["movie_key"].isna().any()
                                    or not metadata["movie_key"].is_unique):
        raise ValueError("Ma phim validation thieu hoac trung.")

    try:
        years = pd.to_numeric(metadata["year"], errors="raise").to_numpy(dtype=float)
        actual_log = pd.to_numeric(target_log_revenue, errors="raise").to_numpy(dtype=float)
        labels = pd.to_numeric(roi_labels, errors="raise").to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("Nam, muc tieu va nhan phai la so.") from exc
    if not np.isfinite(years).all() or (years != np.floor(years)).any():
        raise ValueError("Nam validation phai la so nguyen huu han.")
    if not np.isfinite(actual_log).all() or (actual_log <= 0).any():
        raise ValueError("Log doanh thu thuc te phai huu han va duong.")
    if not np.isfinite(labels).all() or set(labels) != {0.0, 1.0}:
        raise ValueError("Validation ROI can du hai lop 0 va 1.")
    try:
        with np.errstate(over="raise", invalid="raise"):
            actual_usd = np.expm1(actual_log)
    except FloatingPointError as exc:
        raise ValueError("Doanh thu thuc te qua lon.") from exc
    if not np.isfinite(actual_usd).all():
        raise ValueError("Doanh thu thuc te khong huu han.")

    models = {"baseline": BoxOfficePredictor(baseline_path),
              "candidate": BoxOfficePredictor(candidate_path)}
    if candidate_features is not None:
        if not isinstance(candidate_features, pd.DataFrame) or not candidate_features.index.equals(features.index):
            raise ValueError("Dac trung ung vien phai khop chi muc validation goc.")
    metrics = {}
    train_ends = {}
    overlap_checks = {}
    for name, model in models.items():
        bundle_data = model.bundle.get("data")
        train_end = bundle_data.get("train_end_year") if isinstance(bundle_data, dict) else None
        if (isinstance(train_end, (bool, np.bool_)) or not isinstance(train_end, (int, np.integer))
                or train_end >= years.min()):
            raise ValueError(f"Bundle {name} thieu moc train hop le hoac trung validation.")
        train_ends[name] = int(train_end)
        try:
            overlap_checks[name] = verify_training_key_overlap(
                bundle_data, metadata["movie_key"] if "movie_key" in metadata else None
            )
        except ValueError as exc:
            raise ValueError(f"Bundle {name}: {exc}") from exc
        model_features = candidate_features if name == "candidate" and candidate_features is not None else features
        missing = set(model.feature_columns) - set(model_features.columns)
        if missing:
            raise ValueError(f"Validation thieu cot cua {name}: {sorted(missing)}.")
        prediction = model.predict(model_features.loc[:, model.feature_columns])
        # Bundle v1 dùng ROI >= 2.5 cho roi_score. V2 tách ba nhiệm vụ,
        # high_roi là ROI >= 1.0 nên phải so cùng nhãn blockbuster >= 2.5.
        if model.bundle["bundle_format_version"] == 2:
            prediction["roi_score"] = prediction["prob_blockbuster"]
            prediction["roi_high"] = prediction["is_blockbuster_pred"]
        if not prediction.index.equals(features.index):
            raise ValueError("Chi muc du doan khong khop validation.")
        predicted_usd = prediction["predicted_revenue_usd"].to_numpy(dtype=float)
        predicted_log = prediction["predicted_log_revenue"].to_numpy(dtype=float)
        scores = prediction["roi_score"].to_numpy(dtype=float)
        if not all(np.isfinite(values).all() for values in (predicted_usd, predicted_log, scores)):
            raise ValueError("Du doan phai huu han.")
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            absolute_usd = np.abs(predicted_usd - actual_usd)
            revenue_table = pd.DataFrame({
                "actual_log_revenue": actual_log,
                "predicted_log_revenue": predicted_log,
                "absolute_error_usd": absolute_usd,
                "absolute_percentage_error": absolute_usd / actual_usd * 100,
            })
            revenue_summary = summarize_revenue_errors(revenue_table)
            roi_summary = summarize_roi_validation(pd.DataFrame({
                "actual_roi_high": labels,
                "roi_score": scores,
                "predicted_roi_high": prediction["roi_high"].to_numpy(dtype=int),
            }))["model"]
        result = {key: revenue_summary[key] for key in (
            "mae_usd", "median_absolute_error_usd", "rmse_log", "r2_log",
            "mean_absolute_percentage_error", "median_absolute_percentage_error",
            "within_50_percent_fraction",
        )}
        result.update({key: roi_summary[key] for key in (
            "f1", "precision", "recall", "balanced_accuracy", "average_precision",
            "pr_auc_trapezoidal", "roc_auc",
        )})
        if not all(value is None or np.isfinite(value) for value in result.values()):
            raise ValueError("Chi so so sanh khong huu han.")
        metrics[name] = result

    baseline, candidate = metrics["baseline"], metrics["candidate"]
    checks, not_worse, strictly_better = _compare_metrics(baseline, candidate)
    return {
        "scope": "retrospective_validation_only",
        "count": int(len(features)),
        "validation_year_min": int(years.min()),
        "validation_year_max": int(years.max()),
        "train_end_year": train_ends,
        "training_key_overlap_verification": overlap_checks,
        "movie_key_overlap_verified_for_both": all(
            value == "verified_no_matching_movie_key" for value in overlap_checks.values()
        ),
        "metrics": metrics,
        "candidate_not_worse_by_metric": checks,
        "candidate_not_worse_on_this_validation": not_worse,
        "candidate_strictly_better_on_this_validation": strictly_better,
        "warning": ("Chi so chi ap dung cho tap validation nay, co the da duoc xem khi chon mo hinh; "
                    "khong bao dam ket qua tuong lai va khong phai danh gia doc lap. "
                    "Can xac nhan y nghia/nguon tung dac trung cua hai snapshot truoc khi dien giai; "
                    "Neu bang chung movie_key train cua bundle cu khong co, khong the xac minh "
                    "trung phim train/validation. Khoa thay doi khong duoc phat hien; "
                    "khong ket luan validation doc lap chi dua tren doi chieu nay. "
                    "chi so khong xac dinh duoc ghi null va khong du dieu kien ket luan. "
                    "Phep so sanh khong tu dong thay bundle dang dung."),
    }
