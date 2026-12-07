# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/models.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Huấn luyện, tối ưu Optuna, hiệu chuẩn xác suất 3 mức ROI (Platt + PAV), ước lượng
#            khoảng tin cậy P10–P90 (CQR), tinh chỉnh các nhánh mô hình và xác minh bundle v2
#            cho P04.
# ==============================================================================

"""Huấn luyện ứng viên Commit 3; không ghi đè mô hình bàn giao hiện tại.

Tất cả lựa chọn dùng các fold trong train. Validation chỉ để báo cáo;
test không được nạp. Metadata và CPI vẫn là snapshot hồi cứu.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import ttest_rel
from sklearn.base import clone
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Lasso, LogisticRegression, Ridge
from sklearn.metrics import (
    average_precision_score, brier_score_loss, f1_score, log_loss,
    mean_absolute_error, mean_squared_error, precision_recall_curve,
    r2_score, roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .preprocessing import PreReleaseFeatureBuilder, CPIAdjustedRegressor, BudgetResidualRegressor, TemporalPriorPreprocessor, FinancialStackPreprocessor, create_imputer


ROI_TASKS = {"breakeven": 0.0, "high_roi": 1.0, "blockbuster": 2.5}
DEFAULT_OUTPUT = Path(__file__).parent / "artifacts" / "commit3"


# Tính các chỉ số đánh giá hồi quy doanh thu gồm RMSE log, R² log, MAE USD và MdAPE phần trăm.
def regression_metrics(actual, predicted):
    actual, predicted = np.asarray(actual), np.maximum(np.asarray(predicted), 0)
    dollars, estimate = np.expm1(actual), np.expm1(predicted)
    return {
        "rmse_log": float(np.sqrt(mean_squared_error(actual, predicted))),
        "r2_log": float(r2_score(actual, predicted)),
        "mae_usd": float(mean_absolute_error(dollars, estimate)),
        "mdape_pct": float(np.median(np.abs(estimate - dollars) / dollars) * 100),
    }


# Tính các chỉ số phân loại nhị phân gồm PR-AUC (AP), ROC-AUC, F1, Brier score và log loss tại
# ngưỡng chỉ định.
def classification_metrics(labels, probability, threshold):
    labels, probability = np.asarray(labels), np.asarray(probability)
    return {
        "pr_auc_average_precision": float(average_precision_score(labels, probability)),
        "roc_auc": float(roc_auc_score(labels, probability)) if len(np.unique(labels)) == 2 else None,
        "f1": float(f1_score(labels, probability >= threshold, zero_division=0)),
        "brier": float(brier_score_loss(labels, probability)),
        "log_loss": float(log_loss(labels, probability, labels=[0, 1])),
        "threshold": float(threshold) if np.ndim(threshold) == 0 else None,
        "positive_fraction": float(np.mean(labels)),
    }


# Tổng hợp bảng đối chiếu số lượng tiêu chí nghiệm thu đạt/chưa đạt so với các baseline hồi quy và
# phân loại.
def acceptance_comparisons(report):
    """Đếm minh bạch các phép so sánh số; không thay gate bàn giao."""
    checks = [{"name": f"regression.{name}", "passed": bool(passed)}
              for name, passed in report["acceptance"]["regression"].items()]
    for task, record in report["classification"].items():
        result = record["deployed_validation"]
        for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"])):
            for key in ("pr_auc_average_precision", "roc_auc", "f1"):
                passed = result[key] is not None and base[key] is not None and result[key] > base[key]
                checks.append({"name": f"{task}.{key}>{name}", "passed": bool(passed),
                               "candidate": result[key], "baseline": base[key]})
    passed = sum(row["passed"] for row in checks)
    return {"scope": "3 regression checks + 3 ROI tasks x 2 baselines x 3 metrics; not overall project completion or prediction accuracy.",
            "passed": passed, "total": len(checks), "passed_pct": passed / len(checks) * 100,
            "does_not_override_release_gate": True, "checks": checks}


# Kiểm tra điều kiện bảo toàn hiệu năng phân loại (PR-AUC, ROC-AUC, F1, Brier, log loss) của ứng
# viên so với bản mốc tham chiếu.
def classification_preservation(report, reference):
    """Bảo vệ cả ranking, F1 và calibration; qua baseline chưa đủ để thay bản mốc."""
    checks = []
    for task in ROI_TASKS:
        candidate = report["classification"][task]["deployed_validation"]
        previous = reference["classification"][task]["deployed_validation"]
        for metric in ("pr_auc_average_precision", "roc_auc", "f1", "brier", "log_loss"):
            value, baseline = candidate[metric], previous[metric]
            higher = metric not in ("brier", "log_loss")
            passed = (value is not None and baseline is not None and np.isfinite(value) and np.isfinite(baseline)
                      and (value >= baseline - 1e-12 if higher else value <= baseline + 1e-12))
            checks.append({"task": task, "metric": metric, "candidate": value, "reference": baseline,
                           "higher_is_better": higher, "passed": bool(passed)})
    return {"all_primary_metrics_nonworse": all(row["passed"] for row in checks), "checks": checks,
            "scope": "Same repeatedly inspected validation only; not independent confirmation of future quality."}


# Tìm ngưỡng xác suất tối ưu hóa điểm F1 trên đường cong Precision–Recall.
def select_f1_threshold(labels, probability):
    precision, recall, thresholds = precision_recall_curve(labels, probability)
    if not len(thresholds):
        return 0.5
    values = np.divide(2 * precision[:-1] * recall[:-1], precision[:-1] + recall[:-1],
                       out=np.zeros_like(thresholds), where=(precision[:-1] + recall[:-1]) > 0)
    return float(thresholds[np.argmax(values)])


# Chọn ngưỡng quyết định trên tập train theo chính sách chỉ định (pooled_oof_F1, cohort_maximin,
# macro_f1, balanced_accuracy, expected_f1).
def select_decision_threshold(labels, probability, policy, prior_scenarios=None):
    """Chọn ngưỡng trên train; giữ nguyên score, không thay mô hình/xác suất."""
    labels, probability = np.asarray(labels), np.asarray(probability, dtype=float)
    if (labels.ndim != 1 or probability.shape != labels.shape or set(np.unique(labels)) != {0, 1}
            or not np.isfinite(probability).all() or ((probability < 0) | (probability > 1)).any()):
        raise ValueError("Nguong can hai lop va xac suat hop le, cung chieu.")
    if policy == "pooled_oof_F1":
        return select_f1_threshold(labels, probability)
    if policy == "cohort_maximin":
        return select_robust_threshold(labels, probability, prior_scenarios)
    order = np.argsort(-probability, kind="stable")
    scores, actual = probability[order], labels[order]
    # Chỉ cắt sau cả nhóm đồng điểm, giống phép so sánh p >= threshold.
    ends = np.r_[np.flatnonzero(scores[:-1] != scores[1:]), len(scores) - 1]
    count = ends + 1
    tp = np.cumsum(actual)[ends]
    fp, fn = count - tp, labels.sum() - tp
    tn = len(labels) - labels.sum() - fp
    if policy == "macro_f1":
        values = (2 * tp / (2 * tp + fp + fn) + 2 * tn / np.maximum(2 * tn + fp + fn, 1)) / 2
    elif policy == "balanced_accuracy":
        values = (tp / labels.sum() + tn / (len(labels) - labels.sum())) / 2
    elif policy == "expected_f1":
        # F1 kỳ vọng dưới xác suất đã calibration, không lấy nhãn query.
        values = 2 * np.cumsum(scores)[ends] / (count + scores.sum())
    else:
        raise ValueError(f"Chinh sach nguong khong ho tro: {policy}")
    best = np.flatnonzero(values >= values.max() - 1e-12)
    return float(scores[ends[best[-1]]])


# Áp dụng quy tắc ngưỡng quyết định cho từng phim (ngưỡng cố định, theo nhóm ngân sách hoặc nhánh
# tinh chỉnh hãng phim) độc lập với batch.
def apply_decision_rule(record, features):
    """Ngưỡng từng phim phụ thuộc metadata của chính phim, không phụ thuộc batch."""
    rule = record.get("threshold_rule")
    if rule is None:
        return np.full(len(features), float(record["threshold"]))
    if rule.get("kind") == "studio_refinement":
        observed = features.reindex(columns=rule["context_columns"]).notna().any(axis=1).to_numpy()
        fallback = {**record, "threshold": rule["fallback_threshold"], "threshold_rule": rule.get("fallback_rule")}
        return np.where(observed, float(record["threshold"]), apply_decision_rule(fallback, features))
    feature = rule.get("feature")
    if feature not in ("budget_log1p", "budget_real_log1p") or feature not in features:
        raise ValueError("Quy tac nguong can dac trung ngan sach hop le.")
    edges, thresholds = np.asarray(rule["edges"], dtype=float), np.asarray(rule["thresholds"], dtype=float)
    if (edges.ndim != 1 or thresholds.shape != (len(edges) + 1,) or not np.isfinite(edges).all()
            or (np.diff(edges) <= 0).any() or not np.isfinite(thresholds).all()
            or ((thresholds < 0) | (thresholds > 1)).any()):
        raise ValueError("Quy tac nguong khong hop le.")
    values = features[feature].to_numpy(dtype=float)
    result = thresholds[np.searchsorted(edges, values, side="right")]
    return np.where(np.isfinite(values), result, float(record["threshold"]))


# Học quy tắc ngưỡng quyết định phân theo 2–3 nhóm phân vị ngân sách bằng tìm kiếm coordinate
# descent tối ưu F1 toàn tập train.
def fit_budget_decision_rule(labels, probability, features, feature, bins):
    """Tối ưu F1 train bằng ngưỡng trong tối đa ba nhóm kinh phí.

    Phân vị chỉ học từ phần train truyền vào; nhóm nhỏ/thiếu hai lớp giữ
    ngưỡng chung. Coordinate descent dùng F1 toàn tập, không F1 từng nhóm.
    """
    labels, probability = np.asarray(labels), np.asarray(probability)
    fallback = select_f1_threshold(labels, probability)
    values = features[feature].to_numpy(dtype=float)
    observed = np.isfinite(values)
    if bins not in (2, 3) or not observed.any():
        raise ValueError("Chon hai/ba nhom va can it nhat mot ngan sach.")
    edges = np.unique(np.quantile(values[observed], np.arange(1, bins) / bins))
    groups = np.searchsorted(edges, values, side="right")
    thresholds = np.full(len(edges) + 1, fallback)
    prediction = probability >= fallback
    for _ in range(4):
        changed = False
        for group in range(len(thresholds)):
            mask = observed & (groups == group)
            if mask.sum() < 80 or min(labels[mask].sum(), mask.sum() - labels[mask].sum()) < 10:
                continue
            outside = ~mask
            order = np.argsort(-probability[mask], kind="stable")
            scores, actual = probability[mask][order], labels[mask][order]
            ends = np.r_[np.flatnonzero(scores[:-1] != scores[1:]), len(scores)-1]
            count, tp = ends + 1, np.cumsum(actual)[ends]
            cutoffs = scores[ends]
            if scores[0] < 1:
                count, tp, cutoffs = np.r_[0, count], np.r_[0, tp], np.r_[1.0, cutoffs]
            numerator = 2 * ((prediction[outside] & (labels[outside] == 1)).sum() + tp)
            denominator = prediction[outside].sum() + count + labels.sum()
            objective = numerator / np.maximum(denominator, 1)
            current = 2 * (prediction & (labels == 1)).sum() / max(prediction.sum() + labels.sum(), 1)
            if objective.max() > current + 1e-12:
                best = np.flatnonzero(objective >= objective.max() - 1e-12)[-1]
                thresholds[group] = cutoffs[best]
                prediction[mask] = probability[mask] >= thresholds[group]
                changed = True
        if not changed:
            break
    return {"threshold": fallback, "threshold_rule": {"feature": feature, "edges": edges.tolist(),
                                                       "thresholds": thresholds.tolist(), "bins_requested": bins}}


# Ước lượng các kịch bản tỷ lệ nhãn dương đã làm mượt từ các cohort đủ lớn trong tập train phục vụ
# chọn ngưỡng bền vững.
def cohort_prior_scenarios(labels, cohorts):
    """Các tỷ lệ dương đã thấy trong train, không ước lượng từ validation."""
    table = pd.DataFrame({"label": np.asarray(labels), "cohort": np.asarray(cohorts)})
    groups = table.groupby("cohort").label.agg(["sum", "count"])
    values = [(table.label.sum() + 1) / (len(table) + 2)]
    values.extend((row["sum"] + 1) / (row["count"] + 2) for _, row in groups.iterrows() if row["count"] >= 30)
    return sorted(set(float(value) for value in values))


# Chọn ngưỡng theo nguyên lý maximin mức cải thiện F1 so với mốc toàn dương dưới các kịch bản dịch
# chuyển tỷ lệ lớp.
def select_robust_threshold(labels, probability, prior_scenarios):
    """Maximin mức cải thiện F1 so với toàn dương khi tỷ lệ lớp thay đổi.

    TPR/FPR học từ OOF; các tỷ lệ lớp lấy từ cohort train. Đây là giả định
    label shift để chọn ngưỡng bền hơn, không bảo đảm mọi cohort tương lai.
    """
    labels, probability = np.asarray(labels), np.asarray(probability)
    if set(np.unique(labels)) != {0, 1}:
        raise ValueError("Chon nguong can hai lop.")
    priors = np.asarray(prior_scenarios, dtype=float)
    if not len(priors) or not np.isfinite(priors).all() or ((priors <= 0) | (priors >= 1)).any():
        raise ValueError("Ty le lop phai nam trong (0,1).")
    precision, recall, thresholds = precision_recall_curve(labels, probability)
    tp = recall[:-1] * labels.sum()
    fp = np.divide(tp, precision[:-1], out=np.zeros_like(tp), where=precision[:-1] > 0) - tp
    tpr, fpr = recall[:-1], np.maximum(fp, 0) / (len(labels) - labels.sum())
    pi = priors[:, None]
    scenario_f1 = 2 * pi * tpr / np.maximum(pi * (1 + tpr) + (1 - pi) * fpr, 1e-12)
    gain = (scenario_f1 - 2 * pi / (1 + pi)).min(axis=0)
    best = np.flatnonzero(gain >= gain.max() - 1e-12)
    # Hòa mục tiêu thì lấy ngưỡng thấp hơn để không mất recall tùy tiện.
    return float(thresholds[best[0]])


# Huấn luyện bộ hiệu chuẩn Platt (LogisticRegression trên logit xác suất) chỉ từ dự đoán ngoài mẫu
# OOF.
def fit_platt(probability, labels, sample_weight=None):
    """Chỉ fit trên dự đoán ngoài fold, không trên dự đoán lại train."""
    if len(np.unique(labels)) != 2:
        raise ValueError("Tap calibration can du hai lop.")
    calibrator = LogisticRegression(C=1.0, max_iter=2000, random_state=42)
    return calibrator.fit(logit(np.clip(probability, 1e-6, 1 - 1e-6)).reshape(-1, 1), labels, sample_weight=sample_weight)


# Tính trọng số mẫu sao cho mỗi nhóm cohort/nguồn có tổng trọng số bằng nhau và trung bình toàn tập
# bằng 1.
def cohort_weights(cohorts):
    """Mỗi nguồn quan sát có tổng trọng số bằng nhau, trung bình weights=1."""
    values = pd.Series(np.asarray(cohorts))
    counts = values.value_counts(dropna=False)
    return (len(values) / (len(counts) * values.map(counts))).to_numpy(dtype=float)


# Phân nhóm phim theo độ phủ nguồn TMDB đã xác minh khóa, tên chuẩn hóa và năm từ bảng Gold
# dim_movie mà không đọc nhãn y.
def catalog_support_groups(metadata, movies):
    """Đối chiếu coverage P01 độc lập với nhãn cohort P03, không đọc y.

    Chỉ nhận nhóm TMDB khi khóa duy nhất, tên chuẩn hóa và năm cùng khớp.
    Phim khác/không xác minh vẫn được giữ trong train, không tự ghép alias.
    """
    from .preprocessing import normalize_entity
    if movies.movie_key.duplicated().any():
        raise ValueError("Catalog movie_key phai duy nhat.")
    lookup = movies.set_index("movie_key")
    catalog = metadata.movie_key.map(lookup.catalog_source).fillna("")
    year = metadata.movie_key.map(lookup.release_year)
    title = metadata.movie_key.map(lookup.title).map(normalize_entity)
    matched = (catalog.str.casefold().str.startswith("tmdb") & year.eq(metadata.year)
               & title.eq(metadata.title.map(normalize_entity)))
    return pd.Series(np.where(matched, "tmdb_supported", "other_or_unverified"), index=metadata.index)


# Tìm ngưỡng tối ưu F1 có trọng số cân bằng theo cohort trên đường cong Precision–Recall.
def select_weighted_f1_threshold(labels, probability, cohorts):
    precision, recall, thresholds = precision_recall_curve(labels, probability, sample_weight=cohort_weights(cohorts))
    values = np.divide(2 * precision[:-1] * recall[:-1], precision[:-1] + recall[:-1],
                       out=np.zeros_like(thresholds), where=(precision[:-1] + recall[:-1]) > 0)
    return float(thresholds[np.argmax(values)])


# Mở rộng danh sách fold thời gian cho bộ phân loại về các giai đoạn lịch sử sớm hơn ngay khi tập
# fit đạt đủ số mẫu tối thiểu.
def classifier_periods_with_earlier_history(years, periods, minimum_fit=80):
    """Mở rộng CV trong train; cutoff đầu có đủ mẫu, mỗi query khoảng 10 năm."""
    counts = pd.Series(years).value_counts().sort_index().cumsum()
    eligible = counts[counts >= minimum_fit]
    if eligible.empty:
        raise ValueError("Khong du du lieu cho classifier temporal folds.")
    cutoff, old_cutoff = int(eligible.index[0]), periods[0][0]
    early = []
    while cutoff < old_cutoff:
        end = min(cutoff + 10, old_cutoff)
        early.append((cutoff, cutoff + 1, end))
        cutoff = end
    return early + list(periods)


# Biến đổi xác suất thô qua bộ hiệu chuẩn Platt đã fit để thu về xác suất đã hiệu chỉnh.
def calibrated_probability(model, probability):
    return model.predict_proba(logit(np.clip(probability, 1e-6, 1 - 1e-6)).reshape(-1, 1))[:, 1]


# [P04-ROI-PAV-CALIB] Hiệu chuẩn xác suất 3 mức ROI (Platt xuôi thời gian + chiếu đơn điệu PAV) chống đảo chiều xác suất
# Chiếu ma trận xác suất 3 mức ROI bằng thuật toán Pool-Adjacent-Violators để đảm bảo P(hòa vốn) >=
# P(ROI cao) >= P(bom tấn).
def ordered_probabilities(probabilities):
    """Chiếu ba xác suất lên P(hòa vốn) >= P(ROI cao) >= P(bom tấn).

    Pool-adjacent-violators với trọng số bằng nhau; không dùng nhãn đầu vào.
    """
    values = np.asarray(probabilities, dtype=float)
    if values.ndim != 2 or values.shape[1] != 3 or not np.isfinite(values).all() or ((values < 0) | (values > 1)).any():
        raise ValueError("Can ma tran xac suat hop le n x 3.")
    result = values.copy()
    for i, row in enumerate(values):
        pools = []
        for value in row:
            pools.append([float(value), 1])
            while len(pools) >= 2 and pools[-2][0] < pools[-1][0]:
                right, left = pools.pop(), pools.pop()
                weight = left[1] + right[1]
                pools.append([(left[0] * left[1] + right[0] * right[1]) / weight, weight])
        result[i] = [mean for mean, count in pools for _ in range(count)]
    return result


# Hiệu chuẩn Platt và chiếu đơn điệu PAV cho từng fold truy vấn chỉ bằng nhãn và dự đoán OOF của các
# giai đoạn trước đó.
def forward_decision_probabilities(raw_scores, labels, start, stop, calibration_weights=None):
    """Platt/PAV của query chỉ dùng nhãn OOF trước start."""
    if isinstance(calibration_weights, dict):
        groups = np.asarray(calibration_weights["groups"])[:start]
        calibration_weights = np.column_stack([catalog_calibration_weights(groups, policy)
                                               for policy in calibration_weights["policies"]])
    calibrators = [fit_platt(raw_scores[:start, j], labels[:start, j],
                   sample_weight=None if calibration_weights is None else calibration_weights[:start, j]) for j in range(3)]
    # Áp dụng bộ ba calibrator Platt đã fit rồi chiếu đơn điệu PAV lên ma trận điểm thô.
    def project(scores):
        return ordered_probabilities(np.column_stack([
            calibrated_probability(c, scores[:, j]) for j, c in enumerate(calibrators)]))
    return project(raw_scores[:start]), project(raw_scores[start:stop])


# Khởi tạo estimator hồi quy hoặc phân loại cho LightGBM/CatBoost với cấu hình mặc định (hàm mất mát
# Huber cho hồi quy) và bọc CPI/residual nếu cần.
def _estimator(family, parameters=None, *, classification=False):
    p = dict(parameters or {})
    real_target = p.pop("target_real", False)
    if family == "lightgbm":
        from lightgbm import LGBMClassifier, LGBMRegressor
        cls = LGBMClassifier if classification else LGBMRegressor
        defaults = dict(n_estimators=250, learning_rate=0.035, num_leaves=15,
                        min_child_samples=40, reg_lambda=3.0, verbosity=-1, n_jobs=2, random_state=42)
        if not classification:
            defaults.update(objective="huber", alpha=0.9)
        estimator = cls(**(defaults | p))
        return CPIAdjustedRegressor(estimator) if real_target else estimator
    if family == "catboost":
        from catboost import CatBoostClassifier, CatBoostRegressor
        cls = CatBoostClassifier if classification else CatBoostRegressor
        defaults = dict(iterations=250, learning_rate=0.035, depth=4, l2_leaf_reg=5.0,
                        random_seed=42, thread_count=2, verbose=False, allow_writing_files=False)
        if not classification:
            defaults["loss_function"] = "Huber:delta=1.35"
        estimator = cls(**(defaults | p))
        return CPIAdjustedRegressor(estimator) if real_target else estimator
    if family == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000, random_state=42))
    raise ValueError(f"Ho mo hinh khong hop le: {family}")


# Biến đổi DataFrame qua imputer đã fit và giữ nguyên chỉ mục cùng tên cột đầu ra.
def _numeric(imputer, X):
    return pd.DataFrame(imputer.transform(X), index=X.index, columns=imputer.get_feature_names_out())


# Chuẩn bị các fold mở rộng theo thời gian trong train, fit lại độc lập feature builder và
# preprocessor trong từng fold để chống rò rỉ.
def _prepare_folds(raw, y, years, parameters, periods, *, linear_prior=False, class_priors=False, tree_priors=False):
    folds, used = [], set()
    previous_end = None
    for fit_end, start, end in periods:
        if not fit_end < start <= end <= years.max() or (previous_end is not None and start <= previous_end):
            raise ValueError("Fold phai tang dan, khong chong lan va nam trong train.")
        fit, check = years.le(fit_end), years.between(start, end)
        if not fit.any() or not check.any() or used.intersection(raw.index[check]):
            raise ValueError("Fold rong hoac trung chi muc.")
        builder = PreReleaseFeatureBuilder(**parameters).fit(raw.loc[fit], y.loc[fit])
        Xfit, Xcheck = builder.transform(raw.loc[fit]), builder.transform(raw.loc[check])
        imputer = create_imputer(keep_empty=True).fit(Xfit)
        numeric_fit, numeric_check = _numeric(imputer, Xfit), _numeric(imputer, Xcheck)
        if linear_prior:
            prior = TemporalPriorPreprocessor(class_priors=class_priors, tree_priors=tree_priors).fit(Xfit, y.loc[fit])
            augmented_fit, augmented_check = prior.transform(Xfit), prior.transform(Xcheck)
        else:
            augmented_fit, augmented_check = numeric_fit, numeric_check
        folds.append(dict(fit_end=fit_end, start=start, end=end, fit_index=raw.index[fit],
                          check_index=raw.index[check], Xfit=augmented_fit, Xcheck=augmented_check,
                          plain_Xfit=numeric_fit, plain_Xcheck=numeric_check, yfit=y.loc[fit].to_numpy(),
                          ycheck=y.loc[check].to_numpy()))
        used.update(raw.index[check])
        previous_end = end
    if len(folds) < 3:
        raise ValueError("Can it nhat 3 fold de calibration/ngưỡng co danh gia theo thoi gian.")
    return folds


# Tính vector dự đoán log doanh thu ngoài mẫu (OOF) của estimator hồi quy trên toàn bộ các fold thời
# gian.
def _regression_oof(estimator, folds):
    predictions = []
    for fold in folds:
        model = clone(estimator).fit(fold["Xfit"], fold["yfit"])
        predictions.append(np.maximum(model.predict(fold["Xcheck"]), 0))
    return np.concatenate(predictions)


# Tính vector xác suất ngoài mẫu (OOF) của bộ phân loại qua các fold thời gian, hỗ trợ trọng số mẫu
# theo thời gian.
def _classifier_oof(estimator, folds, labels, *, metadata=None, weight_spec=None):
    probabilities = []
    for fold in folds:
        target = labels.loc[fold["fit_index"]]
        if target.nunique() != 2:
            raise ValueError("Fold phan loai can hai lop.")
        options = {}
        if weight_spec is not None:
            if metadata is None:
                raise ValueError("Replay trong so can metadata train.")
            options["sample_weight"] = temporal_sample_weights(metadata.loc[fold["fit_index"]], **weight_spec)
        model = clone(estimator).fit(fold["Xfit"], target, **options)
        probabilities.append(model.predict_proba(fold["Xcheck"])[:, 1])
    return np.concatenate(probabilities)


# Tối ưu siêu tham số cho LightGBM hoặc CatBoost bằng Optuna chỉ trên dự đoán OOF của tập train.
def _tune(family, folds, trials, *, labels=None, seed=42, robust=False):
    """Optuna chỉ xem train OOF, cùng số trial cho hai họ cây."""
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    is_class = labels is not None
    actual = (labels.loc[np.concatenate([f["check_index"] for f in folds])].to_numpy()
              if is_class else np.concatenate([f["ycheck"] for f in folds]))
    # Hàm mục tiêu Optuna lấy mẫu siêu tham số của họ cây và trả về điểm OOF (PR-AUC cho phân loại
    # hoặc RMSE/MAE tổng hợp cho hồi quy).
    def objective(trial):
        if family == "lightgbm":
            params = dict(n_estimators=trial.suggest_int("n_estimators", 150, 550, step=100),
                          learning_rate=trial.suggest_float("learning_rate", 0.015, 0.09, log=True),
                          num_leaves=trial.suggest_int("num_leaves", 5, 31),
                          min_child_samples=trial.suggest_int("min_child_samples", 20, 120),
                          reg_lambda=trial.suggest_float("reg_lambda", 0.1, 30, log=True),
                          colsample_bytree=trial.suggest_float("colsample_bytree", 0.65, 1.0))
            if not is_class:
                params["alpha"] = trial.suggest_float("alpha", 0.25 if robust else 0.7, 0.98)
        else:
            params = dict(iterations=trial.suggest_int("iterations", 150, 550, step=100),
                          learning_rate=trial.suggest_float("learning_rate", 0.015, 0.09, log=True),
                          depth=trial.suggest_int("depth", 3, 6),
                          l2_leaf_reg=trial.suggest_float("l2_leaf_reg", 1, 30, log=True))
            if not is_class:
                delta = trial.suggest_float("huber_delta", 0.7, 2.0)
                params["loss_function"] = f"Huber:delta={delta}"
        if not is_class:
            params["target_real"] = trial.suggest_categorical("target_real", [False, True])
        model = _estimator(family, params, classification=is_class)
        prediction = _classifier_oof(model, folds, labels) if is_class else _regression_oof(model, folds)
        trial.set_user_attr("estimator_params", params)
        if is_class:
            return -average_precision_score(actual, prediction)
        rmse = np.sqrt(mean_squared_error(actual, prediction))
        return mean_absolute_error(actual, prediction) + 0.1 * rmse if robust else rmse
    study = optuna.create_study(direction="minimize", sampler=optuna.samplers.TPESampler(seed=seed))
    study.optimize(objective, n_trials=trials)
    params = study.best_trial.user_attrs["estimator_params"]
    model = _estimator(family, params, classification=is_class)
    prediction = _classifier_oof(model, folds, labels) if is_class else _regression_oof(model, folds)
    return model, prediction, {"best_parameters": params, "trials": [
        {"number": t.number, "objective": t.value, "parameters": t.params} for t in study.trials]}


# Đánh giá hiệu chuẩn Platt và chọn ngưỡng theo đúng thứ tự thời gian sao cho mỗi fold chỉ dùng lịch
# sử của các fold trước.
def _forward_calibration(raw_probability, labels, folds, *, robust=False, full_labels=None, cohorts=None):
    """Fold k hiệu chỉnh và chọn ngưỡng chỉ từ các fold < k."""
    offset, history_p, history_y, rows = 0, [], [], []
    for fold in folds:
        count = len(fold["ycheck"])
        probability, actual = raw_probability[offset:offset + count], labels[offset:offset + count]
        if history_y:
            past_p, past_y = np.concatenate(history_p), np.concatenate(history_y)
            calibrator = fit_platt(past_p, past_y)
            threshold = select_f1_threshold(past_y, calibrated_probability(calibrator, past_p))
            if robust:
                if full_labels is None or cohorts is None:
                    raise ValueError("Nguong robust can nhan/cohort train theo cutoff.")
                prior = cohort_prior_scenarios(full_labels.loc[fold["fit_index"]], cohorts.loc[fold["fit_index"]])
                threshold = select_robust_threshold(past_y, calibrated_probability(calibrator, past_p), prior)
            calibrated = calibrated_probability(calibrator, probability)
            rows.append({"start": fold["start"], "end": fold["end"],
                         "calibration_max_year": folds[len(history_y) - 1]["end"],
                         "threshold_policy": "cohort_maximin" if robust else "pooled_oof_F1",
                         **classification_metrics(actual, calibrated, threshold)})
        history_p.append(probability)
        history_y.append(actual)
        offset += count
    return rows


# So sánh chính sách chọn ngưỡng pooled_oof_F1 và cohort_maximin bằng F1 xuôi thời gian trong train.
def choose_threshold_policy(probability, labels, folds, full_labels, cohorts):
    """So sánh cách chọn ngưỡng bằng forward F1 trong train, không xem val."""
    studies = {"pooled_oof_F1": _forward_calibration(probability, labels, folds),
               "cohort_maximin": _forward_calibration(probability, labels, folds, robust=True,
                                                        full_labels=full_labels, cohorts=cohorts)}
    scores = {name: float(np.mean([row["f1"] for row in rows])) for name, rows in studies.items()}
    policy = max(scores, key=scores.get)
    return policy, studies, scores


# [P04-GBDT-HUBER] Huấn luyện LightGBM/CatBoost hàm mất mát Huber theo chuỗi thời gian mở rộng & hiệu chỉnh Duan smearing
# Thực thi toàn bộ quy trình huấn luyện ứng viên Commit 3: tối ưu hồi quy Huber, hiệu chỉnh Duan
# smearing, ước lượng CQR P10–P90, huấn luyện 3 bộ phân loại ROI và lưu bundle cùng báo cáo.
def train_models(output_dir=None, *, trials=24, classifier_trials=12, linear_prior=False,
                 class_priors=False, robust_selection=False, robust_thresholds=False):
    """Lưu report + bundle ứng viên; nghiệm thu hiệu năng độc lập với code pass."""
    from . import config, data_checks
    from .experiments import load_retrospective_study_data
    if trials < 1 or classifier_trials < 1:
        raise ValueError("So trial phai >= 1.")
    output = Path(output_dir or DEFAULT_OUTPUT)
    if output.exists():
        raise FileExistsError(f"Chon thu muc ket qua moi: {output}")
    (raw, y, _, metadata, raw_valid, y_valid, _, valid_metadata,
     _, context) = load_retrospective_study_data(enriched=True)
    print(f"TRAIN {len(raw)} | VALIDATION {len(raw_valid)} | KHONG NAP TEST", flush=True)
    if class_priors and not linear_prior:
        raise ValueError("Class priors can --linear-prior.")
    folds = _prepare_folds(raw, y, metadata.year, context["parameters"], config.FOLD_PERIODS,
                           linear_prior=linear_prior, class_priors=class_priors)
    plain_folds = [f | {"Xfit": f["plain_Xfit"], "Xcheck": f["plain_Xcheck"]} for f in folds]
    index = np.concatenate([f["check_index"] for f in folds])
    actual = y.loc[index].to_numpy()
    baseline_models = {
        "dummy": DummyRegressor(strategy="median"),
        "ridge": make_pipeline(StandardScaler(), Ridge(alpha=1.0)),
        "lasso": make_pipeline(StandardScaler(), Lasso(alpha=0.01, max_iter=30000)),
        "huber": make_pipeline(StandardScaler(), HuberRegressor(max_iter=10000)),
        "random_forest": RandomForestRegressor(n_estimators=250, min_samples_leaf=12,
                                               max_features=0.8, n_jobs=2, random_state=42),
    }
    models, predictions, tuning = dict(baseline_models), {}, {}
    for name, model in baseline_models.items():
        predictions[name] = _regression_oof(model, plain_folds)
        print("REG OOF", name, regression_metrics(actual, predictions[name]), flush=True)
    for family in ("lightgbm", "catboost"):
        print("OPTUNA REG", family, trials, "trials", flush=True)
        models[family], predictions[family], tuning[family] = _tune(family, folds, trials, robust=robust_selection)
        print("REG OOF", family, regression_metrics(actual, predictions[family]), flush=True)
    # Tính tiêu chí chọn mô hình hồi quy trên OOF (RMSE hoặc MAE + 0.1*RMSE khi bật chế độ
    # robust_selection).
    def selection_score(name):
        rmse = np.sqrt(mean_squared_error(actual, predictions[name]))
        return mean_absolute_error(actual, predictions[name]) + 0.1 * rmse if robust_selection else rmse
    selected = min(("lightgbm", "catboost"), key=selection_score)
    # Blend là phép so sánh có ghi nhận; chỉ model cây thực được xuất cho TreeSHAP.
    blends = []
    for weight in (0.25, 0.5, 0.75):
        blended = weight * predictions[selected] + (1 - weight) * predictions["ridge"]
        blends.append({"tree_weight": weight, **regression_metrics(actual, blended)})

    builder = PreReleaseFeatureBuilder(**context["parameters"]).fit(raw, y)
    features, valid_features = builder.transform(raw), builder.transform(raw_valid)
    imputer = (TemporalPriorPreprocessor(class_priors=class_priors).fit(features, y) if linear_prior
               else create_imputer(keep_empty=True).fit(features))
    X, Xvalid = _numeric(imputer, features), _numeric(imputer, valid_features)
    plain_imputer = create_imputer(keep_empty=True).fit(features)
    plain_X, plain_Xvalid = _numeric(plain_imputer, features), _numeric(plain_imputer, valid_features)
    reg_model = clone(models[selected]).fit(X, y)
    reg_validation = {}
    for name, model in models.items():
        is_baseline = name in baseline_models
        fit_matrix, valid_matrix = (plain_X, plain_Xvalid) if is_baseline else (X, Xvalid)
        fitted = reg_model if name == selected else clone(model).fit(fit_matrix, y)
        reg_validation[name] = regression_metrics(y_valid, fitted.predict(valid_matrix))
    # Duan smearing được fit từ OOF; shrinkage chọn theo các fold sau fold đầu.
    # RMSE log có thể xấu đi khi sửa bias USD, nên ghi riêng cả hai kết quả.
    smear_rows = []
    for power in (0.0, 0.25, 0.5, 1.0):
        checked_y, checked_prediction, start = [], [], 0
        for number, fold in enumerate(folds):
            stop = start + len(fold["ycheck"])
            if number:
                factor = float(np.mean(np.exp(actual[:start] - predictions[selected][:start]))) ** power
                checked_y.extend(actual[start:stop])
                checked_prediction.extend(predictions[selected][start:stop] + np.log(factor))
            start = stop
        smear_rows.append({"power": power, **regression_metrics(checked_y, checked_prediction)})
    # Chọn MAE USD nhưng không chấp nhận RMSE log tăng > 2% trên kiểm tra train.
    log_limit = smear_rows[0]["rmse_log"] * 1.02
    power = min((r for r in smear_rows if r["rmse_log"] <= log_limit), key=lambda r: r["mae_usd"])["power"]
    smear = float(np.mean(np.exp(actual - predictions[selected]))) ** power
    adjusted_valid_log = np.maximum(reg_model.predict(Xvalid) + np.log(smear), 0)

    # Quantile models, CQR correction từ train OOF. Không có bảo đảm coverage
    # phân phối độc lập vì dữ liệu theo thời gian; báo cáo coverage validation.
    # [P04-CQR-P10-P90] Xây dựng khoảng tin cậy doanh thu P10-P90 bằng LightGBM Quantile + Conformalized Quantile Regression
    quantile_parameters = {"n_estimators": 300, "num_leaves": 15, "min_child_samples": 40,
                           "learning_rate": 0.035, "reg_lambda": 3.0}
    quantile_models, quantile_oof = {}, {}
    for alpha in (0.1, 0.9):
        quantile = _estimator("lightgbm", quantile_parameters | {"objective": "quantile", "alpha": alpha})
        quantile_oof[alpha] = _regression_oof(quantile, folds)
        quantile_models[alpha] = clone(quantile).fit(X, y)
    lo = np.minimum(quantile_oof[0.1], quantile_oof[0.9])
    hi = np.maximum(quantile_oof[0.1], quantile_oof[0.9])
    scores = np.maximum(lo - actual, actual - hi)
    level = min(1.0, np.ceil((len(scores) + 1) * 0.8) / len(scores))
    correction = float(max(np.quantile(scores, level, method="higher"), 0))
    valid_q = np.column_stack([quantile_models[a].predict(Xvalid) for a in (0.1, 0.9)])
    lower, upper = np.maximum(np.min(valid_q, axis=1) - correction, 0), np.maximum(np.max(valid_q, axis=1) + correction, 0)
    interval_report = {"nominal_coverage": 0.8, "validation_coverage": float(np.mean((y_valid >= lower) & (y_valid <= upper))),
                       "mean_width_usd": float(np.mean(np.expm1(upper) - np.expm1(lower))),
                       "oof_correction_log": correction, "calibration_movies": len(scores),
                       "method": "LightGBM quantiles + train-OOF CQR correction; temporal coverage is empirical"}

    classifier_report, roi_models, candidate_probabilities = {}, {}, []
    budgets = np.expm1(features["budget_log1p"].to_numpy(dtype=float))
    valid_budgets = np.expm1(valid_features["budget_log1p"].to_numpy(dtype=float))
    for task, roi_cutoff in ROI_TASKS.items():
        labels = pd.Series((y.to_numpy() >= np.log1p((1 + roi_cutoff) * budgets)).astype(int), index=raw.index)
        valid_labels = (y_valid.to_numpy() >= np.log1p((1 + roi_cutoff) * valid_budgets)).astype(int)
        oof_labels = labels.loc[index].to_numpy()
        classifier_candidates, class_predictions, class_search = {}, {}, {}
        logistic = _estimator("logistic", classification=True)
        classifier_candidates["logistic"] = logistic
        class_predictions["logistic"] = _classifier_oof(logistic, plain_folds, labels)
        for family in ("lightgbm", "catboost"):
            print("OPTUNA CLASS", task, family, classifier_trials, "trials", flush=True)
            classifier_candidates[family], class_predictions[family], class_search[family] = _tune(
                family, folds, classifier_trials, labels=labels)
        # Tree model sélection dựa AP OOF. Không lựa chọn bằng validation.
        winner = max(("lightgbm", "catboost"), key=lambda name: average_precision_score(oof_labels, class_predictions[name]))
        validations, forward_checks, fitted_records = {}, {}, {}
        for name, estimator in classifier_candidates.items():
            platt = fit_platt(class_predictions[name], oof_labels)
            threshold = select_f1_threshold(oof_labels, calibrated_probability(platt, class_predictions[name]))
            prior_scenarios = cohort_prior_scenarios(labels, metadata.cohort)
            policy = "pooled_oof_F1"
            if robust_thresholds and name != "logistic":
                policy, _, _ = choose_threshold_policy(class_predictions[name], oof_labels, folds, labels, metadata.cohort)
                if policy == "cohort_maximin":
                    threshold = select_robust_threshold(oof_labels, calibrated_probability(platt, class_predictions[name]), prior_scenarios)
            fit_matrix, valid_matrix = (plain_X, plain_Xvalid) if name == "logistic" else (X, Xvalid)
            classifier = clone(estimator).fit(fit_matrix, labels)
            calibrated = calibrated_probability(platt, classifier.predict_proba(valid_matrix)[:, 1])
            validations[name] = classification_metrics(valid_labels, calibrated, threshold)
            forward_checks[name] = _forward_calibration(class_predictions[name], oof_labels, folds,
                                                       robust=policy == "cohort_maximin", full_labels=labels, cohorts=metadata.cohort)
            fitted_records[name] = {"model": classifier, "calibrator": platt, "threshold": threshold,
                                    "family": name, "roi_cutoff": roi_cutoff, "threshold_policy": policy}
        selected_record = fitted_records[winner]
        # Hậu xử lý đơn điệu dùng cùng phép biến đổi ở validation và inference.
        candidate_probabilities.append(calibrated_probability(selected_record["calibrator"], selected_record["model"].predict_proba(Xvalid)[:, 1]))
        roi_models[task] = selected_record
        classifier_report[task] = {"roi_cutoff": roi_cutoff, "selected_family": winner,
                                   "oof_selection": {name: float(average_precision_score(oof_labels, p)) for name, p in class_predictions.items()},
                                   "validation": validations, "tuning": class_search,
                                   "forward_calibration": forward_checks,
                                   "threshold_policy": selected_record["threshold_policy"],
                                   "train_prior_scenarios": prior_scenarios,
                                   "always_positive": classification_metrics(valid_labels, np.ones(len(valid_labels)), 0.5)}
    monotone = ordered_probabilities(np.column_stack(candidate_probabilities))
    classification_passes = []
    for number, (task, roi_cutoff) in enumerate(ROI_TASKS.items()):
        labels = (y_valid.to_numpy() >= np.log1p((1 + roi_cutoff) * valid_budgets)).astype(int)
        result = classification_metrics(labels, monotone[:, number], roi_models[task]["threshold"])
        baseline = classifier_report[task]
        checks = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                           for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                  for name, base in (("logistic", baseline["validation"]["logistic"]), ("always_positive", baseline["always_positive"]))}
        baseline.update(deployed_validation=result, acceptance=checks)
        classification_passes.append(all(checks.values()))

    candidate_errors = np.abs(actual - predictions[selected])
    ridge_errors = np.abs(actual - predictions["ridge"])
    test = ttest_rel(candidate_errors, ridge_errors)
    pvalue = float(test.pvalue) if np.isfinite(test.pvalue) else None
    paired = {"statistic": float(test.statistic) if np.isfinite(test.statistic) else None,
              "p_value_two_sided": pvalue, "movies": len(actual),
              "mean_absolute_log_error_candidate": float(np.mean(candidate_errors)),
              "mean_absolute_log_error_ridge": float(np.mean(ridge_errors)),
              "comparison_space": "Absolute log errors of raw tree vs Ridge on train OOF, before USD smearing.",
              "limitation": "OOF selected by tuning; movie errors may be dependent. Exploratory, not independent confirmation."}
    candidate_metrics = regression_metrics(y_valid, adjusted_valid_log)
    ridge_metrics = reg_validation["ridge"]
    regression_checks = {"validation_rmse_better_than_ridge": candidate_metrics["rmse_log"] < ridge_metrics["rmse_log"],
                         "validation_r2_better_than_ridge": candidate_metrics["r2_log"] > ridge_metrics["r2_log"],
                         "paired_p_below_0_05_and_error_lower": pvalue is not None and pvalue < 0.05 and np.mean(candidate_errors) < np.mean(ridge_errors)}
    acceptance = {"regression": regression_checks, "classification_all_thresholds": all(classification_passes),
                  "performance_passed": all(regression_checks.values()) and all(classification_passes)}
    report = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(), "mode": "retrospective",
        "test_loaded": False, "pre_release_verified": False,
        "counts": {"train": len(raw), "validation": len(raw_valid), "oof": len(actual)},
        "folds": [{k: f[k] for k in ("fit_end", "start", "end")} | {"fit_movies": len(f["yfit"]), "check_movies": len(f["ycheck"])} for f in folds],
        "selection_rule": ("Train OOF MAE_log + 0.1 RMSE_log" if robust_selection else "Train OOF RMSE_log") + "; train OOF AP for ROI GBDT. No validation tuning.",
        "feature_count": len(features.columns), "transformed_feature_count": len(X.columns),
        "temporal_linear_prior": linear_prior,
        "temporal_class_priors": class_priors, "robust_regression_selection": robust_selection,
        "robust_roi_thresholds": robust_thresholds,
        "regression": {"selected_family": selected, "oof": {name: regression_metrics(actual, p) for name, p in predictions.items()},
                       "validation": reg_validation, "deployed_validation": candidate_metrics,
                       "blend_study_not_deployed": blends, "tuning": tuning,
                       "smearing": {"factor": smear, "power": power, "forward_train_study": smear_rows}, "paired_test": paired},
        "intervals": interval_report, "classification": classifier_report, "acceptance": acceptance,
        "limitations": ["Validation repeatedly inspected; previous test already seen.",
                        "Metadata, CPI and calendar snapshots are not verified as available before release.",
                        "Calibration and tuning share train OOF; forward calibration diagnostics are provided.",
                        "TreeSHAP explains the actual tree raw output; probability calibration and monetary corrections are separate.",
                        "Blend candidates reported but not deployed to preserve a single-tree explanation contract."],
    }
    from .delivery import sha256
    sources = {"p03_analysis": config.P03_PATH, "p02_candidate_features": config.P02_RUN / "features/p04_candidate_features.parquet"}
    import sklearn, lightgbm, catboost, optuna, platform
    bundle = {
        "bundle_format_version": 2, "mode": "retrospective", "model_version": "p04-commit3-candidate",
        "feature_builder": builder, "preprocessor": imputer, "feature_columns": list(features),
        "transformed_feature_names": list(X), "explanation_background": X.iloc[:64].copy(),
        "revenue": {"model": reg_model, "tree_model": getattr(reg_model, "estimator_", reg_model),
                    "family": selected, "target": "log1p(revenue)",
                    "tree_target": "log1p(revenue_real_2024)" if isinstance(reg_model, CPIAdjustedRegressor) else "log1p(revenue)",
                    "smearing_factor": smear},
        "intervals": {"lower_model": quantile_models[0.1], "upper_model": quantile_models[0.9], "correction_log": correction},
        "roi_models": roi_models, "budget_log_median": float(features.budget_log1p.median()),
        "data": {"train_end_year": config.TRAIN_END_YEAR, "validation_end_year": config.VALIDATION_END_YEAR,
                 "test_end_year": config.TEST_END_YEAR, "fold_periods": config.FOLD_PERIODS,
                 "training_movie_keys": data_checks.training_key_evidence(metadata.movie_key),
                 "counts": report["counts"], "test_used_for_training_or_this_evaluation": False,
                 **{name: {"sha256": sha256(path)} for name, path in sources.items()}},
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
                     "scikit_learn": sklearn.__version__, "joblib": joblib.__version__,
                     "lightgbm": lightgbm.__version__, "catboost": catboost.__version__, "optuna": optuna.__version__},
        "report": report,
    }
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("\nREGRESSION VALIDATION", json.dumps(candidate_metrics), flush=True)
    print("\nACCEPTANCE", json.dumps(acceptance), flush=True)
    print("SAVED", output, flush=True)
    return bundle, report


# Điểm vào CLI điều phối huấn luyện ứng viên, tinh chỉnh các nhánh (ngưỡng, trọng số, mục tiêu,
# stack, sparse profile) và xác minh bundle.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--attach-sparse-input", type=Path, help="Attach a verified sparse profile without replacing the full-feature model.")
    parser.add_argument("--sparse-input", action="store_true", help="Train a separate missing-metadata profile using forward train folds.")
    parser.add_argument("--trials", type=int, default=24)
    parser.add_argument("--classifier-trials", type=int, default=12)
    parser.add_argument("--linear-prior", action="store_true", help="Them Ridge du bao tu cac nam truoc lam dac trung cay.")
    parser.add_argument("--class-priors", action="store_true")
    parser.add_argument("--robust-selection", action="store_true")
    parser.add_argument("--robust-thresholds", action="store_true")
    parser.add_argument("--verify-bundle", type=Path, help="Chi nghiem thu bundle da train: validation, SHAP, ZIP, khong train lai.")
    parser.add_argument("--reference-bundle", type=Path, help="Bundle moc de so sanh khi nghiem thu, vi du ZIP cu da luu truoc khi thay ban ban giao.")
    parser.add_argument("--refine-thresholds", type=Path, help="Chon cach dat nguong bang forward train; giu nguyen mo hinh da fit.")
    parser.add_argument("--refine-weights", type=Path, help="So sanh 9 cach trong so train; khong chon bang validation.")
    parser.add_argument("--refine-revenue-target", type=Path, help="So sanh cay hoc phan du sau xu the ngan sach.")
    parser.add_argument("--refine-decision-rules", type=Path, help="Chon nguong tren xac suat OOF da calibration va PAV nhu inference.")
    parser.add_argument("--refine-budget-rules", type=Path, help="Dong bang mo hinh; so sanh nguong theo nhom kinh phi tren train.")
    parser.add_argument("--refine-classifiers", type=Path, help="Toi uu hai bo phan loai con thieu bang forward F1 co rang buoc AP/ROC train.")
    parser.add_argument("--reuse-classifier-trials", type=Path, help="Tai su dung trial da co cung bundle nguon, khong chay lai Optuna.")
    parser.add_argument("--refine-revenue-priors", type=Path, help="Them du bao doanh thu phi tuyen chi hoc cac nam truoc cho ROI classifier.")
    parser.add_argument("--refine-cohort-protocol", type=Path, help="Mo rong CV trong train va chon calibration/nguong can bang nguon.")
    parser.add_argument("--refine-financial-stack", type=Path, help="Stack GBDT tren score classification va du bao doanh thu OOF prefix.")
    parser.add_argument("--native-teacher", action="store_true", help="Them native Logistic OOF va thu rang buoc don dieu o cay tang hai.")
    parser.add_argument("--refine-catalog-decisions", type=Path, help="Chon nguong theo catalog coverage da xac minh thay vi nham voi cohort P03.")
    parser.add_argument("--catalog-reweight", action="store_true", help="Cung thu trong so hoc theo Gold catalog da xac minh.")
    parser.add_argument("--catalog-calibrate", action="store_true", help="Chon hieu chinh xac suat theo catalog bang forward Brier trong train.")
    parser.add_argument("--decision-evidence", type=Path, help="Parquet OOF tu refine-decision-rules, co checksum bundle nguon.")
    args = parser.parse_args()
    if sum(bool(value) for value in (args.verify_bundle, args.refine_thresholds, args.refine_weights, args.refine_revenue_target, args.refine_decision_rules, args.refine_budget_rules, args.refine_classifiers, args.refine_revenue_priors, args.refine_cohort_protocol, args.refine_financial_stack, args.refine_catalog_decisions)) > 1:
        parser.error("Chon verify hoac refine, khong dung dong thoi.")
    if args.decision_evidence and not (args.refine_budget_rules or args.refine_classifiers):
        parser.error("Decision evidence chi dung voi refine-budget-rules.")
    if args.reuse_classifier_trials and not args.refine_classifiers:
        parser.error("Reuse classifier trials chi dung voi refine-classifiers.")
    if (args.catalog_reweight or args.catalog_calibrate) and not args.refine_catalog_decisions:
        parser.error("Catalog reweight/calibrate chi dung voi refine-catalog-decisions.")
    if args.native_teacher and not args.refine_financial_stack:
        parser.error("Native teacher chi dung voi refine-financial-stack.")
    if args.reference_bundle and not args.verify_bundle:
        parser.error("Reference bundle chi dung voi verify-bundle.")
    if args.attach_sparse_input:
        attach_sparse_input_profile(args.attach_sparse_input, args.output)
    elif args.sparse_input:
        train_sparse_input_profile(args.output)
    elif args.refine_catalog_decisions:
        refine_catalog_decisions(args.refine_catalog_decisions, args.output, retrain=args.catalog_reweight,
                                 recalibrate=args.catalog_calibrate)
    elif args.refine_financial_stack:
        refine_financial_stack(args.refine_financial_stack, args.output, native_teacher=args.native_teacher)
    elif args.refine_cohort_protocol:
        refine_cohort_protocol(args.refine_cohort_protocol, args.output)
    elif args.refine_revenue_priors:
        refine_revenue_priors(args.refine_revenue_priors, args.output)
    elif args.refine_classifiers:
        if not args.decision_evidence:
            parser.error("Can --decision-evidence cua bundle nguon.")
        refine_classifiers(args.refine_classifiers, args.decision_evidence, args.output, trials=args.classifier_trials,
                           previous_trials=args.reuse_classifier_trials)
    elif args.refine_budget_rules:
        if not args.decision_evidence:
            parser.error("Can --decision-evidence de tai su dung score OOF da kiem chung.")
        refine_budget_rules(args.refine_budget_rules, args.decision_evidence, args.output)
    elif args.refine_decision_rules:
        refine_decision_rules(args.refine_decision_rules, args.output)
    elif args.refine_revenue_target:
        refine_revenue_target(args.refine_revenue_target, args.output)
    elif args.refine_weights:
        refine_training_weights(args.refine_weights, args.output)
    elif args.refine_thresholds:
        refine_roi_thresholds(args.refine_thresholds, args.output)
    elif args.verify_bundle:
        verify_model_bundle(args.verify_bundle, reference_bundle=args.reference_bundle)
    else:
        train_models(args.output, trials=args.trials, classifier_trials=args.classifier_trials, linear_prior=args.linear_prior,
                     class_priors=args.class_priors, robust_selection=args.robust_selection, robust_thresholds=args.robust_thresholds)


# Nghiệm thu toàn diện bundle đã lưu: đối chiếu validation, kiểm tra TreeSHAP, đóng gói thử ZIP và
# ghi kết quả vào model_selection.json.
def verify_model_bundle(bundle_path, *, reference_bundle=None):
    """Nghiệm thu artifact thật, đọc lại validation nhưng không fit mô hình.

    Ghi vào model_selection.json cạnh bundle, không sửa trọng số hay ZIP cũ.
    """
    import os
    import subprocess
    import sys
    import tempfile
    import zipfile
    import shap
    from . import config
    from .delivery import build_delivery, sha256
    from .experiments import load_retrospective_study_data
    from .model_comparison import compare_bundles
    from .predictor import BoxOfficePredictor

    path = Path(bundle_path)
    candidate = BoxOfficePredictor(path)
    if candidate.bundle["bundle_format_version"] != 2:
        raise ValueError("Nghiem thu Commit 3 can bundle v2.")
    report_path = path.with_name("model_selection.json")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("robust_roi_thresholds"):
        for task_report in report["classification"].values():
            for rows in task_report["forward_calibration"].values():
                for row in rows:
                    if "threshold_policy" not in row:
                        row["threshold_policy"] = "pooled_OOF_F1_control; deployed robust threshold assessed on validation"
        note = "Robust thresholds assume class-conditional score stability across train-cohort prior scenarios; future label shift may violate this."
        if note not in report["limitations"]:
            report["limitations"].append(note)
    report["regression"]["paired_test"].setdefault("comparison_space", "Absolute log errors of raw model vs Ridge on train OOF, before USD smearing.")
    (_, _, _, _, raw_valid, y_valid, _, metadata, _, context) = load_retrospective_study_data(enriched=True)
    features = candidate.feature_builder.transform(raw_valid)
    predicted = candidate.predict(features)
    metrics = regression_metrics(y_valid, predicted.predicted_log_revenue)
    for key, value in metrics.items():
        if not np.isclose(value, report["regression"]["deployed_validation"][key], rtol=1e-10):
            raise ValueError("Du lieu/runtime khac lan train: chi so validation khong khop.")
    probability_fields = ("prob_breakeven", "prob_high_roi", "prob_blockbuster")
    for (task, cutoff), field in zip(ROI_TASKS.items(), probability_fields):
        target = (y_valid.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int)
        result = classification_metrics(target, predicted[field], apply_decision_rule(candidate.bundle["roi_models"][task], features))
        stored = report["classification"][task]["deployed_validation"]
        for key in ("pr_auc_average_precision", "roc_auc", "f1", "brier", "log_loss", "positive_fraction"):
            if result[key] is None or stored[key] is None:
                if result[key] is not stored[key]:
                    raise ValueError(f"Chi so phan loai {task}.{key} khong khop.")
            elif not np.isclose(result[key], stored[key], rtol=1e-10):
                raise ValueError(f"Chi so phan loai {task}.{key} khong khop.")
    labels = pd.Series((y_valid.to_numpy() >= np.log1p(3.5 * np.expm1(features.budget_log1p))).astype(int), index=features.index)
    reference = BoxOfficePredictor(reference_bundle)
    reference_features = (reference.feature_builder.transform(raw_valid) if reference.bundle.get("bundle_format_version") == 2
                          else context["original_features"].loc[features.index])
    comparison = compare_bundles(reference_bundle, path, reference_features,
                                 y_valid, labels, metadata, candidate_features=features)
    raw_allowed = {"movie_key", "year", "budget_usd", "runtime_minutes", "release_month", "genre_count",
                   "cast_count", "director_count", "lead_cast_count", "competition_density_snapshot",
                   "genre", "genres_gold", "primary_genre_tmdb", "mpaa", "country", "company", "original_language",
                   "director", "star", "franchise_name", "director_entities", "star_entities", "studio_entities",
                   "franchise_entities", "competition_density", "cpi_multiplier", "release_month_market_proxy",
                   "studio_context_entities"}
    # Chuẩn hóa budget/runtime theo raw contract thay vì suy đoán field thiếu.
    raw_sample = raw_valid.copy()
    raw_sample["budget_usd"] = np.expm1(features.budget_log1p)
    raw_sample["runtime_minutes"] = features.runtime_minutes
    raw_sample = raw_sample.loc[:, raw_sample.columns.intersection(sorted(raw_allowed))].iloc[:12]
    raw_prediction = candidate.predict_raw(raw_sample)
    pd.testing.assert_frame_equal(raw_prediction, predicted.iloc[:len(raw_sample)])
    shap_checks = {}
    for task in ("revenue", "breakeven", "roi", "blockbuster"):
        tree, X, names = candidate.get_tree_explainer_bundle(task, features.iloc[:8])
        explanation = shap.TreeExplainer(tree)(X)
        raw_output = (tree.predict(X, raw_score=True) if hasattr(tree, "booster_")
                      else np.asarray(tree.predict(X, prediction_type="RawFormulaVal")).reshape(-1))
        reconstructed = explanation.values.sum(axis=1) + explanation.base_values
        np.testing.assert_allclose(reconstructed, raw_output, rtol=1e-6, atol=1e-6)
        shap_checks[task] = {"passed": True, "movies": len(X), "features": len(names),
                             "max_abs_additivity_error": float(np.max(np.abs(reconstructed - raw_output)))}
    archive = build_delivery(path, path.parent / "delivery", overwrite=True)
    with tempfile.TemporaryDirectory(prefix="standalone-", dir=path.parent) as tmp:
        if not Path(tmp).resolve().is_relative_to(path.parent.resolve()):
            raise ValueError("Thu muc standalone phai nam canh bundle.")
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        movie = {"year": int(metadata.year.iloc[0]), "budget_usd": 12_000_000,
                 "runtime_minutes": 110, "release_month": 6, "genre": "Action"}
        script = ("import sys,json; sys.path.insert(0,'.'); from predictor import BoxOfficePredictor; "
                  f"p=BoxOfficePredictor('training_plan.joblib'); print(json.dumps(p.predict_one_raw({movie!r}),allow_nan=False))")
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        execution = subprocess.run([sys.executable, "-I", "-c", script], cwd=tmp, env=env,
                                   capture_output=True, text=True, check=True)
        if json.loads(execution.stdout) != candidate.predict_one_raw(movie):
            raise ValueError("Bundle ZIP standalone khong khop.")
    default = BoxOfficePredictor()
    baseline_prediction = reference.predict(reference_features.loc[:, reference.feature_columns])
    candidate_error = np.abs(y_valid.to_numpy() - predicted.predicted_log_revenue.to_numpy())
    baseline_error = np.abs(y_valid.to_numpy() - baseline_prediction.predicted_log_revenue.to_numpy())
    identical_errors = np.array_equal(candidate_error, baseline_error)
    validation_p = None if identical_errors else float(ttest_rel(candidate_error, baseline_error).pvalue)
    report["regression"]["paired_validation_vs_shipped"] = {
        "p_value_two_sided": validation_p, "movies": len(y_valid),
        "comparison_status": "identical_errors_no_statistical_test" if identical_errors else "paired_test",
        "reference_model_version": reference.bundle.get("model_version", "legacy-v1"),
        "reference_bundle_sha256": sha256(reference_bundle) if reference_bundle is not None else None,
        "mean_absolute_log_error_candidate": float(np.mean(candidate_error)),
        "mean_absolute_log_error_baseline": float(np.mean(baseline_error)),
        "role": "Supplementary comparison on repeatedly inspected validation; does not replace the train OOF gate."}
    signature_keys = ("feature_builder", "preprocessor", "revenue", "intervals", "roi_models", "feature_columns")
    default_is_candidate = (default.bundle.get("bundle_format_version") == 2
                            and default.bundle.get("model_version") == candidate.bundle["model_version"]
                            and joblib.hash({k: default.bundle[k] for k in signature_keys})
                            == joblib.hash({k: candidate.bundle[k] for k in signature_keys}))
    report["verification"] = {
        "bundle_sha256": sha256(path), "validation_reproduced": True,
        "classification_reproduced": True,
        "raw_and_numeric_predictions_match": True, "tree_shap": shap_checks,
        "standalone_zip_round_trip": True, "candidate_zip_sha256": sha256(archive),
        "runtime_code_sha256_at_verification": {name: sha256(Path(__file__).with_name(name))
                                                 for name in ("models.py", "predictor.py", "preprocessing.py", "history_audit.py")},
        "default_predictor_works": default.bundle is not None,
        "default_is_candidate": default_is_candidate,
        "note": ("Default predictor uses the selected bundle; unmet performance checks remain unmet." if default_is_candidate
                 else "Default predictor uses a different bundle; explicit path required for this candidate."),
    }
    report["comparison_to_existing_bundle"] = comparison
    report["acceptance"].update(candidate_contracts_passed=True,
                                default_uses_candidate=default_is_candidate,
                                all_commit3_gates_passed=report["acceptance"]["performance_passed"] and default_is_candidate)
    report["acceptance_comparisons"] = acceptance_comparisons(report)
    report["input_sha256_at_verification"] = {
        **{name: sha256(p) for name, p in config.gold_table_paths().items()},
        "p03": sha256(config.P03_PATH), "p02": sha256(config.P02_RUN / "features/p04_candidate_features.parquet"),
        "p03_suspects": sha256(config.ensure_p03_suspects()),
        "cpi_reference": sha256(config.INPUT_ROOT / "src/03_eda_analytics/config.py"),
    }
    for name, p in (("release_date_evidence", config.INPUT_ROOT / "docs/04_p04/release_date_evidence.csv"),
                    ("silver_franchise", config.INPUT_ROOT / "data/02_silver/silver_franchise_movie.parquet"),
                    ("trusted_franchise", config.P02_RUN / "features/trusted_franchise_membership.parquet")):
        if p.is_file():
            report["input_sha256_at_verification"][name] = sha256(p)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"verification": report["verification"], "acceptance": report["acceptance"]}, ensure_ascii=False, indent=2), flush=True)
    return report


# Replay các mô hình ROI đã chọn trên tập train để đánh giá và chọn lại chính sách ngưỡng quyết định
# mà không chạy lại Optuna.
def refine_roi_thresholds(bundle_path, output_dir):
    """Chỉ replay mô hình đã chọn trên train để chọn chính sách ngưỡng.

    Không chạy Optuna, không chọn bằng validation, không sửa trọng số nguồn.
    """
    from copy import deepcopy
    from . import config
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor
    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    bundle = deepcopy(source.bundle)
    report = deepcopy(bundle["report"])
    raw, y, _, metadata, raw_valid, y_valid, _, _, _, context = load_retrospective_study_data(enriched=True)
    folds = _prepare_folds(raw, y, metadata.year, context["parameters"], config.FOLD_PERIODS,
                           linear_prior=report.get("temporal_linear_prior", False),
                           class_priors=report.get("temporal_class_priors", False))
    index = np.concatenate([f["check_index"] for f in folds])
    features = source.feature_builder.transform(raw)
    valid_features = source.feature_builder.transform(raw_valid)
    valid_X = source._transform_v2(valid_features)
    all_probabilities, studies = [], {}
    for task, cutoff in ROI_TASKS.items():
        record = bundle["roi_models"][task]
        labels = pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
        oof_labels = labels.loc[index].to_numpy()
        oof = _classifier_oof(record["model"], folds, labels, metadata=metadata,
                              weight_spec=record.get("training_weights"))
        policy, rows, scores = choose_threshold_policy(oof, oof_labels, folds, labels, metadata.cohort)
        calibrated_oof = calibrated_probability(record["calibrator"], oof)
        prior = cohort_prior_scenarios(labels, metadata.cohort)
        thresholds = {"pooled_oof_F1": select_f1_threshold(oof_labels, calibrated_oof),
                      "cohort_maximin": select_robust_threshold(oof_labels, calibrated_oof, prior)}
        record["threshold"] = thresholds[policy]
        record.pop("threshold_rule", None)
        record["threshold_policy"] = policy
        studies[task] = {"selected_policy": policy, "forward_train_mean_f1": scores,
                         "thresholds": thresholds, "forward_checks": rows}
        all_probabilities.append(calibrated_probability(record["calibrator"], record["model"].predict_proba(valid_X)[:, 1]))
        report["classification"][task]["forward_calibration"][record["family"]] = rows[policy]
        report["classification"][task]["threshold_policy"] = policy
        print("THRESHOLD", task, policy, thresholds[policy], scores, flush=True)
    ordered = ordered_probabilities(np.column_stack(all_probabilities))
    passes = []
    report["classification_before_threshold_selection"] = {
        task: {"deployed_validation": deepcopy(record["deployed_validation"]),
               "threshold": source.bundle["roi_models"][task]["threshold"]}
        for task, record in report["classification"].items()}
    for number, (task, cutoff) in enumerate(ROI_TASKS.items()):
        labels = (y_valid.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        result = classification_metrics(labels, ordered[:, number], bundle["roi_models"][task]["threshold"])
        record = report["classification"][task]
        record["deployed_validation"] = result
        record["acceptance"] = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                                          for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                                for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
        passes.append(all(record["acceptance"].values()))
    report["threshold_policy_study"] = studies
    report["threshold_refined_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["acceptance"]["classification_all_thresholds"] = all(passes)
    report["acceptance"]["performance_passed"] = all(report["acceptance"]["regression"].values()) and all(passes)
    bundle["report"] = report
    bundle["model_version"] = "p04-commit3-forward-thresholds-" + report["created_at_utc"]
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# Tính trọng số huấn luyện theo năm phát hành (half_life) và nguồn dữ liệu TMDB trên lát cắt đang
# fit, chuẩn hóa trung bình bằng 1.
def temporal_sample_weights(metadata, *, half_life=None, tmdb_weight=1.0, catalog_support=False):
    """Trọng số chỉ phụ thuộc năm/nguồn của lát cắt đang fit, không dùng y.

    Chuẩn hóa trung bình 1 để không đổi tổng trọng số và mức regularization.
    Không dùng số lượng hay metadata của validation để ước lượng trọng số.
    """
    years = metadata.year.to_numpy(dtype=float)
    if not len(years) or not np.isfinite(years).all():
        raise ValueError("Nam train phai huu han va khong rong.")
    if half_life is not None and (not np.isfinite(half_life) or half_life <= 0):
        raise ValueError("Half-life phai duong.")
    if not np.isfinite(tmdb_weight) or tmdb_weight <= 0:
        raise ValueError("Trong so nguon phai duong.")
    weights = np.ones(len(years)) if half_life is None else np.exp2((years - years.max()) / half_life)
    if catalog_support:
        from . import config
        movies = pd.read_parquet(config.gold_table_paths()["dim_movie"], columns=["movie_key", "catalog_source", "title", "release_year"])
        preferred = catalog_support_groups(metadata, movies).eq("tmdb_supported")
    else:
        preferred = metadata.cohort.astype(str).eq("tmdb_historical")
    weights *= np.where(preferred, tmdb_weight, 1.0)
    return weights / weights.mean()


# Khảo sát lưới cố định 9 cấu hình trọng số thời gian/nguồn trên train OOF và kiểm chứng một lượt
# trên validation mà không thay đổi siêu tham số cây.
def refine_training_weights(bundle_path, output_dir):
    """Thử cố định 9 cấu hình trên train OOF, đánh giá validation đúng một lượt.

    Giữ ma trận đặc trưng, họ cây/siêu tham số đã chọn, baseline và khoảng
    dự báo nguồn. Không điều chỉnh nhãn, split, ngưỡng bằng validation/test.
    Đây là nghiên cứu bổ sung, không tự thay thế bundle bàn giao.
    """
    from copy import deepcopy
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor

    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    bundle = deepcopy(source.bundle)
    report = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    # Các kiểm chứng artifact cũ không áp dụng cho trọng số mới.
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests"):
        report.pop(key, None)
    report["acceptance"] = {k: v for k, v in report["acceptance"].items()
                            if k in ("regression", "classification_all_thresholds", "performance_passed")}
    report["regression"].pop("paired_validation_vs_shipped", None)
    raw, y, _, metadata, raw_valid, y_valid, _, _, _, context = load_retrospective_study_data(enriched=True)
    print(f"WEIGHT STUDY train={len(raw)} validation={len(raw_valid)}; TEST NOT LOADED", flush=True)
    folds = _prepare_folds(raw, y, metadata.year, context["parameters"], config.FOLD_PERIODS,
                           linear_prior=report.get("temporal_linear_prior", False),
                           class_priors=report.get("temporal_class_priors", False))
    index = np.concatenate([f["check_index"] for f in folds])
    actual = y.loc[index].to_numpy()
    features = source.feature_builder.transform(raw)
    valid_features = source.feature_builder.transform(raw_valid)
    X, Xvalid = source._transform_v2(features), source._transform_v2(valid_features)
    specs = [{"half_life": half, "tmdb_weight": weight}
             for half in (None, 40.0, 20.0) for weight in (1.0, 2.0, 4.0)]
    studies, selected_predictions = {}, {}

    # Đánh giá lần lượt 9 cấu hình trọng số mẫu qua các fold thời gian cho một tác vụ hồi quy hoặc
    # phân loại.
    def search(task, estimator, labels=None):
        rows, probabilities = [], []
        for spec in specs:
            predictions = []
            for fold in folds:
                target = fold["yfit"] if labels is None else labels.loc[fold["fit_index"]].to_numpy()
                weights = temporal_sample_weights(metadata.loc[fold["fit_index"]], **spec)
                fitted = clone(estimator).fit(fold["Xfit"], target, sample_weight=weights)
                predictions.append(np.maximum(fitted.predict(fold["Xcheck"]), 0) if labels is None
                                   else fitted.predict_proba(fold["Xcheck"])[:, 1])
            prediction = np.concatenate(predictions)
            probabilities.append(prediction)
            if labels is None:
                metrics = regression_metrics(actual, prediction)
                score = mean_absolute_error(actual, prediction) + 0.1 * metrics["rmse_log"]
            else:
                truth = labels.loc[index].to_numpy()
                # Hai chỉ số xếp hạng; cùng trọng số, chỉ train OOF.
                metrics = {"average_precision": float(average_precision_score(truth, prediction)),
                           "roc_auc": float(roc_auc_score(truth, prediction))}
                score = -(metrics["average_precision"] + metrics["roc_auc"]) / 2
            rows.append({**spec, "objective": float(score), **metrics})
            print("WEIGHT OOF", task, json.dumps(rows[-1]), flush=True)
        winner = min(range(len(rows)), key=lambda i: rows[i]["objective"])
        selected_spec = specs[winner]
        studies[task] = {"selected": selected_spec, "configurations": rows}
        selected_predictions[task] = probabilities[winner]
        target = y if labels is None else labels
        return clone(estimator).fit(X, target, sample_weight=temporal_sample_weights(metadata, **selected_spec))

    revenue = bundle["revenue"]
    revenue["model"] = search("revenue", revenue["model"])
    revenue["training_weights"] = studies["revenue"]["selected"]
    revenue["tree_model"] = getattr(revenue["model"], "estimator_", revenue["model"])
    reg_oof = selected_predictions["revenue"]
    # Sửa thiên lệch cùng quy tắc với thí nghiệm nguồn, chỉ train-forward.
    smear_rows = []
    for power in (0.0, 0.25, 0.5, 1.0):
        checked_y, checked_p, start = [], [], 0
        for number, fold in enumerate(folds):
            stop = start + len(fold["ycheck"])
            if number:
                factor = float(np.mean(np.exp(actual[:start] - reg_oof[:start]))) ** power
                checked_y.extend(actual[start:stop])
                checked_p.extend(reg_oof[start:stop] + np.log(factor))
            start = stop
        smear_rows.append({"power": power, **regression_metrics(checked_y, checked_p)})
    limit = smear_rows[0]["rmse_log"] * 1.02
    power = min((row for row in smear_rows if row["rmse_log"] <= limit), key=lambda row: row["mae_usd"])["power"]
    revenue["smearing_factor"] = float(np.mean(np.exp(actual - reg_oof))) ** power
    report["regression"]["smearing"] = {"factor": revenue["smearing_factor"], "power": power, "forward_train_study": smear_rows}
    plain_folds = [f | {"Xfit": f["plain_Xfit"], "Xcheck": f["plain_Xcheck"]} for f in folds]
    ridge_oof = _regression_oof(make_pipeline(StandardScaler(), Ridge(alpha=1.0)), plain_folds)
    errors, ridge_errors = np.abs(actual - reg_oof), np.abs(actual - ridge_oof)
    paired = ttest_rel(errors, ridge_errors)
    pvalue = float(paired.pvalue) if np.isfinite(paired.pvalue) else None
    report["regression"]["paired_test"] = {
        "statistic": float(paired.statistic), "p_value_two_sided": pvalue, "movies": len(actual),
        "mean_absolute_log_error_candidate": float(errors.mean()), "mean_absolute_log_error_ridge": float(ridge_errors.mean()),
        "comparison_space": "Absolute log errors of raw tree vs Ridge on train OOF, before USD smearing.",
        "limitation": "Exploratory after train-OOF selection; not independent confirmation."}
    reg_metrics = regression_metrics(y_valid, revenue["model"].predict(Xvalid) + np.log(revenue["smearing_factor"]))
    report["regression"]["deployed_validation"] = reg_metrics
    report["regression"]["oof"][revenue["family"]] = regression_metrics(actual, reg_oof)
    report["regression"]["validation"][revenue["family"]] = regression_metrics(y_valid, revenue["model"].predict(Xvalid))
    ridge_valid = report["regression"]["validation"]["ridge"]
    report["acceptance"]["regression"] = {
        "validation_rmse_better_than_ridge": reg_metrics["rmse_log"] < ridge_valid["rmse_log"],
        "validation_r2_better_than_ridge": reg_metrics["r2_log"] > ridge_valid["r2_log"],
        "paired_p_below_0_05_and_error_lower": pvalue is not None and pvalue < 0.05 and errors.mean() < ridge_errors.mean()}

    valid_probabilities = []
    for task, cutoff in ROI_TASKS.items():
        record = bundle["roi_models"][task]
        labels = pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
        record["model"] = search(task, record["model"], labels)
        record["training_weights"] = studies[task]["selected"]
        oof, truth = selected_predictions[task], labels.loc[index].to_numpy()
        record["calibrator"] = fit_platt(oof, truth)
        policy, rows, scores = choose_threshold_policy(oof, truth, folds, labels, metadata.cohort)
        calibrated = calibrated_probability(record["calibrator"], oof)
        record["threshold"] = (select_f1_threshold(truth, calibrated) if policy == "pooled_oof_F1" else
                               select_robust_threshold(truth, calibrated, cohort_prior_scenarios(labels, metadata.cohort)))
        record["threshold_policy"] = policy
        record.pop("threshold_rule", None)
        task_report = report["classification"][task]
        task_report["threshold_policy"] = policy
        task_report["forward_calibration"][record["family"]] = rows[policy]
        task_report["weighted_oof_selection"] = studies[task]
        task_report["weighted_threshold_selection"] = {"forward_mean_f1": scores, "selected_policy": policy}
        valid_probabilities.append(calibrated_probability(record["calibrator"], record["model"].predict_proba(Xvalid)[:, 1]))
    ordered = ordered_probabilities(np.column_stack(valid_probabilities))
    passes = []
    for number, (task, cutoff) in enumerate(ROI_TASKS.items()):
        labels = (y_valid.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        result = classification_metrics(labels, ordered[:, number], bundle["roi_models"][task]["threshold"])
        task_report = report["classification"][task]
        task_report["validation"][bundle["roi_models"][task]["family"]] = classification_metrics(labels, valid_probabilities[number], bundle["roi_models"][task]["threshold"])
        task_report["deployed_validation"] = result
        task_report["acceptance"] = {name: all(result[k] is not None and base[k] is not None and result[k] > base[k]
                                               for k in ("pr_auc_average_precision", "roc_auc", "f1"))
                                     for name, base in (("logistic", task_report["validation"]["logistic"]),
                                                        ("always_positive", task_report["always_positive"]))}
        passes.append(all(task_report["acceptance"].values()))
    report["acceptance"]["classification_all_thresholds"] = all(passes)
    report["acceptance"]["performance_passed"] = all(report["acceptance"]["regression"].values()) and all(passes)
    report["weight_study"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "tasks": studies,
                              "selection": "Train OOF only; regression MAE_log+0.1*RMSE_log, classification mean AP and ROC-AUC.",
                              "no_validation_selection": True, "test_loaded": False}
    # Bảng chọn ngưỡng cũ thuộc mô hình nguồn, tránh đọc nhầm với kết quả mới.
    report.pop("threshold_policy_study", None)
    report.pop("classification_before_threshold_selection", None)
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["selection_rule"] = report["weight_study"]["selection"]
    report["limitations"].append("Additional weight selection reuses train OOF; repeated validation is exploratory. Quantile models remain from source bundle.")
    bundle["model_version"] = "p04-commit3-weighted-" + report["created_at_utc"]
    bundle["report"] = report
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("WEIGHT VALIDATION", json.dumps(reg_metrics), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# So sánh các biến thể mục tiêu hồi quy (danh nghĩa, quy đổi CPI, phần dư ngân sách) trên train OOF
# trong khi giữ nguyên nhánh ROI và khoảng tin cậy.
def refine_revenue_target(bundle_path, output_dir):
    """Giữ ROI/khoảng dự báo nguồn; chọn target hồi quy bằng train OOF."""
    from copy import deepcopy
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor
    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    bundle = deepcopy(source.bundle)
    report = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests"):
        report.pop(key, None)
    report["regression"].pop("paired_validation_vs_shipped", None)
    raw, y, _, meta, valid_raw, valid_y, _, _, _, ctx = load_retrospective_study_data(enriched=True)
    print("REVENUE TARGET STUDY; TRAIN OOF ONLY; TEST NOT LOADED", flush=True)
    folds = _prepare_folds(raw, y, meta.year, ctx["parameters"], config.FOLD_PERIODS,
                           linear_prior=report.get("temporal_linear_prior", False),
                           class_priors=report.get("temporal_class_priors", False))
    actual = np.concatenate([f["ycheck"] for f in folds])
    plain = [f | {"Xfit": f["plain_Xfit"], "Xcheck": f["plain_Xcheck"]} for f in folds]
    ridge = _regression_oof(make_pipeline(StandardScaler(), Ridge(alpha=1)), plain)
    candidates, records, predictions = [], [], []
    for family in ("lightgbm", "catboost"):
        params = dict(report["regression"]["tuning"][family]["best_parameters"])
        params["target_real"] = False
        for slope in (0.5, 0.75, 1.0):
            candidates.append((family, slope, BudgetResidualRegressor(_estimator(family, params), budget_slope=slope)))
    # Điều khiển không thay target: replay chính xác trọng số nguồn.
    candidates.append((bundle["revenue"]["family"], None, clone(bundle["revenue"]["model"])))
    for family, slope, estimator in candidates:
        if slope is None and bundle["revenue"].get("training_weights"):
            values = []
            for f in folds:
                weights = temporal_sample_weights(meta.loc[f["fit_index"]], **bundle["revenue"]["training_weights"])
                fitted = clone(estimator).fit(f["Xfit"], f["yfit"], sample_weight=weights)
                values.append(np.maximum(fitted.predict(f["Xcheck"]), 0))
            prediction = np.concatenate(values)
        else:
            prediction = _regression_oof(estimator, folds)
        metrics = regression_metrics(actual, prediction)
        objective = float(mean_absolute_error(actual, prediction) + 0.1 * metrics["rmse_log"])
        records.append({"family": family, "budget_slope": slope, "objective": objective, **metrics})
        predictions.append(prediction)
        print("REVENUE TARGET OOF", json.dumps(records[-1]), flush=True)
    winner = min(range(len(records)), key=lambda i: records[i]["objective"])
    family, slope, estimator = candidates[winner]
    features = source.feature_builder.transform(raw)
    valid_features = source.feature_builder.transform(valid_raw)
    X, Xvalid = source._transform_v2(features), source._transform_v2(valid_features)
    options = {}
    if slope is None and bundle["revenue"].get("training_weights"):
        options["sample_weight"] = temporal_sample_weights(meta, **bundle["revenue"]["training_weights"])
    fitted = clone(estimator).fit(X, y, **options)
    oof = predictions[winner]
    smear_rows = []
    for power in (0.0, 0.25, 0.5, 1.0):
        truth, predicted, start = [], [], 0
        for k, fold in enumerate(folds):
            stop = start + len(fold["ycheck"])
            if k:
                factor = float(np.mean(np.exp(actual[:start] - oof[:start]))) ** power
                truth.extend(actual[start:stop])
                predicted.extend(oof[start:stop] + np.log(factor))
            start = stop
        smear_rows.append({"power": power, **regression_metrics(truth, predicted)})
    limit = smear_rows[0]["rmse_log"] * 1.02
    power = min((row for row in smear_rows if row["rmse_log"] <= limit), key=lambda row: row["mae_usd"])["power"]
    smear = float(np.mean(np.exp(actual - oof))) ** power
    revenue = bundle["revenue"]
    revenue.update(model=fitted, tree_model=getattr(fitted, "estimator_", fitted), family=family, smearing_factor=smear)
    if slope is not None:
        revenue.pop("training_weights", None)
        revenue["tree_target"] = f"log1p(revenue) - {slope} * log1p(budget)"
        revenue["budget_slope"] = slope
    metrics = regression_metrics(valid_y, fitted.predict(Xvalid) + np.log(smear))
    errors, ridge_errors = np.abs(actual - oof), np.abs(actual - ridge)
    paired = ttest_rel(errors, ridge_errors)
    report["regression"].update(selected_family=family, deployed_validation=metrics,
        smearing={"factor": smear, "power": power, "forward_train_study": smear_rows},
        paired_test={"statistic": float(paired.statistic), "p_value_two_sided": float(paired.pvalue),
                     "movies": len(actual), "mean_absolute_log_error_candidate": float(errors.mean()),
                     "mean_absolute_log_error_ridge": float(ridge_errors.mean()),
                     "comparison_space": "Absolute log errors of reconstructed raw model vs Ridge on train OOF, before smearing.",
                     "limitation": "Exploratory after multiple train OOF selections; not independent confirmation."})
    report["regression"]["oof"][family] = regression_metrics(actual, oof)
    report["regression"]["validation"][family] = regression_metrics(valid_y, fitted.predict(Xvalid))
    baseline = report["regression"]["validation"]["ridge"]
    checks = {"validation_rmse_better_than_ridge": metrics["rmse_log"] < baseline["rmse_log"],
              "validation_r2_better_than_ridge": metrics["r2_log"] > baseline["r2_log"],
              "paired_p_below_0_05_and_error_lower": paired.pvalue < 0.05 and errors.mean() < ridge_errors.mean()}
    report["acceptance"] = {"regression": {k: bool(v) for k, v in checks.items()},
                            "classification_all_thresholds": report["acceptance"]["classification_all_thresholds"],
                            "performance_passed": bool(all(checks.values()) and report["acceptance"]["classification_all_thresholds"])}
    report["revenue_target_study"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "candidates": records,
                                       "selected": records[winner], "selection": "Train OOF MAE_log + 0.1 RMSE_log only."}
    report["selection_rule"] = "Revenue target/slope selected by train OOF MAE_log+0.1 RMSE_log; ROI source weights by train OOF mean AP/ROC; thresholds by forward train F1."
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["limitations"].append("Revenue TreeSHAP explains budget-residual tree output; fixed budget trend is added separately. ROI and quantile models retained from source.")
    bundle["model_version"] = "p04-commit3-residual-" + report["created_at_utc"]
    bundle["report"] = report
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("REVENUE TARGET VALIDATION", json.dumps(metrics), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# Giữ cố định các mô hình và calibrator nguồn, thử nghiệm các chính sách ngưỡng quyết định xuôi thời
# gian sau bước chiếu PAV.
def refine_decision_rules(bundle_path, output_dir):
    """Đóng băng hồi quy/ROI models/calibrators; thử ngưỡng bằng forward train.

    Mỗi fold fit ba calibrator trên OOF của các fold trước, rồi chiếu PAV
    trước khi chọn/đánh giá ngưỡng. Validation chỉ kiểm tra ứng viên đã chốt.
    Không sửa ngưỡng của ROI>=1 đã đạt, không tự thay bản đang bàn giao.
    """
    from copy import deepcopy
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor

    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    # Chỉ sao chép cấu hình ngưỡng; chia sẻ model đã fit để không đổi state
    # hay so hash pickle của deepcopy (CatBoost có serialization khác).
    bundle = dict(source.bundle)
    bundle["roi_models"] = {task: dict(record) for task, record in source.bundle["roi_models"].items()}
    report = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    previous_report = deepcopy(report)
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests", "acceptance_comparisons"):
        report.pop(key, None)
    raw, y, _, meta, valid_raw, valid_y, _, _, _, context = load_retrospective_study_data(enriched=True)
    print("DECISION STUDY: train only; frozen models/calibrators; TEST NOT LOADED", flush=True)
    folds = _prepare_folds(raw, y, meta.year, context["parameters"], config.FOLD_PERIODS,
                           linear_prior=report.get("temporal_linear_prior", False),
                           class_priors=report.get("temporal_class_priors", False))
    index = np.concatenate([f["check_index"] for f in folds])
    features = source.feature_builder.transform(raw)
    full_labels, raw_scores = {}, []
    for task, cutoff in ROI_TASKS.items():
        labels = pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
        full_labels[task] = labels
        record = bundle["roi_models"][task]
        raw_scores.append(_classifier_oof(record["model"], folds, labels, metadata=meta,
                                          weight_spec=record.get("training_weights")))
    raw_scores = np.column_stack(raw_scores)
    truth = np.column_stack([full_labels[task].loc[index].to_numpy() for task in ROI_TASKS])
    tasks = list(ROI_TASKS)
    studies = {}
    for task in ("breakeven", "blockbuster"):
        incumbent = bundle["roi_models"][task].get("threshold_policy", "pooled_oof_F1")
        policies = list(dict.fromkeys([incumbent, "pooled_oof_F1", "cohort_maximin", "macro_f1", "balanced_accuracy", "expected_f1"]))
        studies[task] = {"policies": {p: [] for p in policies}}
    start = 0
    for k, fold in enumerate(folds):
        stop = start + len(fold["ycheck"])
        if k:
            past, query = forward_decision_probabilities(raw_scores, truth, start, stop)
            for task, study in studies.items():
                j = tasks.index(task)
                priors = cohort_prior_scenarios(full_labels[task].loc[fold["fit_index"]], meta.cohort.loc[fold["fit_index"]])
                for policy, rows in study["policies"].items():
                    threshold = select_decision_threshold(truth[:start, j], past[:, j], policy, priors)
                    rows.append({"start": fold["start"], "end": fold["end"], "calibration_max_year": folds[k-1]["end"],
                                 **classification_metrics(truth[start:stop, j], query[:, j], threshold)})
        start = stop
    calibrated_oof = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], raw_scores[:, j]) for j, task in enumerate(tasks)]))
    for task, study in studies.items():
        scores = {policy: float(np.mean([row["f1"] for row in rows])) for policy, rows in study["policies"].items()}
        selected = max(scores, key=scores.get)
        j = tasks.index(task)
        priors = cohort_prior_scenarios(full_labels[task], meta.cohort)
        threshold = select_decision_threshold(truth[:, j], calibrated_oof[:, j], selected, priors)
        record = bundle["roi_models"][task]
        study.update(selected_policy=selected, mean_forward_f1=scores, source_threshold=record["threshold"], selected_threshold=threshold)
        record.update(threshold=threshold, threshold_policy=selected)
        record.pop("threshold_rule", None)
        report["classification"][task]["threshold_policy"] = selected
        report["classification"][task]["forward_calibration"][record["family"]] = study["policies"][selected]
        print("DECISION SELECTED", task, selected, threshold, scores, flush=True)
    # Lưu dự đoán train để kiểm toán; không đưa vào gói inference.
    output.mkdir(parents=True)
    evidence = pd.DataFrame({"movie_key": meta.loc[index].movie_key, "year": meta.loc[index].year,
                             "cohort": meta.loc[index].cohort}, index=index)
    for j, task in enumerate(tasks):
        evidence[task + "_label"] = truth[:, j]
        evidence[task + "_raw_probability"] = raw_scores[:, j]
        evidence[task + "_calibrated_ordered_probability"] = calibrated_oof[:, j]
    evidence.attrs["source_bundle_sha256"] = sha256(Path(bundle_path))
    evidence.to_parquet(output / "train_oof_decisions.parquet", index=False)
    valid_features = source.feature_builder.transform(valid_raw)
    Xvalid = source._transform_v2(valid_features)
    valid_probs = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], bundle["roi_models"][task]["model"].predict_proba(Xvalid)[:, 1])
        for task in tasks]))
    original_probs = source.predict(valid_features)[["prob_breakeven", "prob_high_roi", "prob_blockbuster"]].to_numpy()
    np.testing.assert_array_equal(valid_probs, original_probs)
    passes, nonworse_f1 = [], []
    for j, (task, cutoff) in enumerate(ROI_TASKS.items()):
        labels = (valid_y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        result = classification_metrics(labels, valid_probs[:, j], bundle["roi_models"][task]["threshold"])
        record = report["classification"][task]
        record["deployed_validation"] = result
        record["acceptance"] = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                                          for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                                for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
        passes.append(all(record["acceptance"].values()))
        nonworse_f1.append(result["f1"] >= previous_report["classification"][task]["deployed_validation"]["f1"])
    report["acceptance"] = {"regression": previous_report["acceptance"]["regression"],
                            "classification_all_thresholds": all(passes),
                            "performance_passed": all(previous_report["acceptance"]["regression"].values()) and all(passes)}
    report["acceptance_comparisons"] = acceptance_comparisons(report)
    current_checks = {row["name"]: row["passed"] for row in report["acceptance_comparisons"]["checks"]}
    old_checks = acceptance_comparisons(previous_report)["checks"]
    lost = [row["name"] for row in old_checks if row["passed"] and not current_checks[row["name"]]]
    frozen_keys = ("feature_builder", "preprocessor", "revenue", "intervals", "feature_columns")
    frozen_same = joblib.hash({k: source.bundle[k] for k in frozen_keys}) == joblib.hash({k: bundle[k] for k in frozen_keys})
    if not frozen_same:
        raise ValueError("Nghien cuu nguong khong duoc thay mo hinh hoi quy/bo xu ly.")
    report["decision_rule_study"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "tasks": studies,
                                      "selection": "Mean forward train F1 after Platt + joint PAV; validation release checks only.",
                                      "models_and_probabilities_unchanged": True, "high_roi_threshold_unchanged": True,
                                      "lost_previously_passed_checks": lost, "all_validation_f1_nonworse": all(nonworse_f1),
                                      "validation_metric_preservation": classification_preservation(report, previous_report),
                                      "safe_to_replace_source": not lost and classification_preservation(report, previous_report)["all_primary_metrics_nonworse"], "test_loaded": False,
                                      "oof_source_counts": meta.loc[index].cohort.value_counts().to_dict()}
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["limitations"].append("Extra decision policy selection shares train OOF; validation repeatedly inspected. Safety checks reject regressions but do not prove future improvement.")
    bundle["report"] = report
    bundle["model_version"] = "p04-commit3-decisions-" + report["created_at_utc"]
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("DECISION SAFETY", json.dumps(report["decision_rule_study"] | {"tasks": list(studies)}), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# So sánh bốn quy tắc ngưỡng phân tầng theo ngân sách với ngưỡng nguồn dựa trên bảng bằng chứng OOF
# đã lưu mà không fit lại mô hình.
def refine_budget_rules(bundle_path, evidence_path, output_dir):
    """So sánh bốn quy tắc ngân sách với ngưỡng nguồn; không fit lại model."""
    from copy import deepcopy
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor

    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    evidence = pd.read_parquet(evidence_path)
    if evidence.attrs.get("source_bundle_sha256") != sha256(Path(bundle_path)):
        raise ValueError("Bang OOF khong thuoc bundle nguon nay.")
    previous = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    report = deepcopy(previous)
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests", "acceptance_comparisons"):
        report.pop(key, None)
    bundle = dict(source.bundle)
    bundle["roi_models"] = {task: dict(record) for task, record in source.bundle["roi_models"].items()}
    raw, y, _, meta, valid_raw, valid_y, _, _, _, _ = load_retrospective_study_data(enriched=True)
    print("BUDGET RULE STUDY: frozen regression/models/probabilities; TEST NOT LOADED", flush=True)
    folds = [{"fit_index": meta.index[meta.year.le(cut)], "check_index": meta.index[meta.year.between(start, end)],
              "start": start, "end": end} for cut, start, end in config.FOLD_PERIODS]
    index = np.concatenate([f["check_index"] for f in folds])
    if evidence.movie_key.tolist() != meta.loc[index].movie_key.tolist():
        raise ValueError("Bang OOF khac phim/thu tu so voi snapshot train.")
    features = source.feature_builder.transform(raw)
    contexts = features.loc[index]
    tasks = list(ROI_TASKS)
    full_labels = {task: pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
                   for task, cutoff in ROI_TASKS.items()}
    truth = np.column_stack([full_labels[t].loc[index].to_numpy() for t in tasks])
    if not np.array_equal(truth, evidence[[t + "_label" for t in tasks]].to_numpy()):
        raise ValueError("Nhan OOF da thay doi; can replay tren snapshot moi.")
    scores = evidence[[t + "_raw_probability" for t in tasks]].to_numpy()
    final_probability = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], scores[:, j]) for j, task in enumerate(tasks)]))
    specifications = [(feature, bins) for feature in ("budget_log1p", "budget_real_log1p") for bins in (2, 3)]
    studies = {}
    for task in ("breakeven", "blockbuster"):
        rows = {"source_policy": []} | {f"{feature}_{bins}": [] for feature, bins in specifications}
        start, j = 0, tasks.index(task)
        incumbent_policy = bundle["roi_models"][task].get("threshold_policy", "pooled_oof_F1")
        for k, fold in enumerate(folds):
            stop = start + len(fold["check_index"])
            if k:
                past, query = forward_decision_probabilities(scores, truth, start, stop)
                priors = cohort_prior_scenarios(full_labels[task].loc[fold["fit_index"]], meta.cohort.loc[fold["fit_index"]])
                cutoff = select_decision_threshold(truth[:start, j], past[:, j], incumbent_policy, priors)
                rows["source_policy"].append({"start": fold["start"], "end": fold["end"],
                                               **classification_metrics(truth[start:stop, j], query[:, j], cutoff)})
                for feature, bins in specifications:
                    rule = fit_budget_decision_rule(truth[:start, j], past[:, j], contexts.iloc[:start], feature, bins)
                    thresholds = apply_decision_rule(rule, contexts.iloc[start:stop])
                    rows[f"{feature}_{bins}"].append({"start": fold["start"], "end": fold["end"], "rule": rule,
                                                       **classification_metrics(truth[start:stop, j], query[:, j], thresholds)})
            start = stop
        averages = {name: float(np.mean([r["f1"] for r in checks])) for name, checks in rows.items()}
        selected = max(averages, key=averages.get)
        if selected != "source_policy":
            feature, bins = next((feature, bins) for feature, bins in specifications if f"{feature}_{bins}" == selected)
            rule = fit_budget_decision_rule(truth[:, j], final_probability[:, j], contexts, feature, bins)
            bundle["roi_models"][task].update(rule)
            bundle["roi_models"][task]["threshold_policy"] = "budget_stratified_train_F1"
        studies[task] = {"selected": selected, "mean_forward_f1": averages, "forward_checks": rows,
                         "final_rule": {k: v for k, v in bundle["roi_models"][task].items() if k in ("threshold", "threshold_rule", "threshold_policy")}}
        print("BUDGET RULE SELECTED", task, selected, averages, flush=True)
    valid_features = source.feature_builder.transform(valid_raw)
    Xvalid = source._transform_v2(valid_features)
    probabilities = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], bundle["roi_models"][task]["model"].predict_proba(Xvalid)[:, 1])
        for task in tasks]))
    np.testing.assert_array_equal(probabilities, source.predict(valid_features)[["prob_breakeven", "prob_high_roi", "prob_blockbuster"]].to_numpy())
    passes, nonworse = [], []
    for j, (task, cutoff) in enumerate(ROI_TASKS.items()):
        labels = (valid_y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        thresholds = apply_decision_rule(bundle["roi_models"][task], valid_features)
        result = classification_metrics(labels, probabilities[:, j], thresholds)
        record = report["classification"][task]
        record["deployed_validation"] = result
        record["acceptance"] = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                                          for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                                for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
        passes.append(all(record["acceptance"].values()))
        nonworse.append(result["f1"] >= previous["classification"][task]["deployed_validation"]["f1"])
    report["acceptance"] = {"regression": previous["acceptance"]["regression"], "classification_all_thresholds": all(passes),
                            "performance_passed": all(previous["acceptance"]["regression"].values()) and all(passes)}
    report["acceptance_comparisons"] = acceptance_comparisons(report)
    new_checks = {row["name"]: row["passed"] for row in report["acceptance_comparisons"]["checks"]}
    lost = [row["name"] for row in acceptance_comparisons(previous)["checks"] if row["passed"] and not new_checks[row["name"]]]
    report["budget_rule_study"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "evidence_sha256": sha256(Path(evidence_path)),
                                    "selection": "Mean forward train F1; validation only for non-regression/release checks.",
                                    "tasks": studies, "models_and_probabilities_unchanged": True,
                                    "lost_previously_passed_checks": lost, "all_validation_f1_nonworse": all(nonworse),
                                    "validation_metric_preservation": classification_preservation(report, previous),
                                    "safe_to_replace_source": not lost and classification_preservation(report, previous)["all_primary_metrics_nonworse"], "test_loaded": False}
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["limitations"].append("Budget decision rules are post-calibration policies, not part of TreeSHAP. Additional OOF selection is exploratory.")
    bundle["report"] = report
    bundle["model_version"] = "p04-commit3-budget-rule-" + report["created_at_utc"]
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("BUDGET RULE SAFETY", json.dumps(report["budget_rule_study"] | {"tasks": list(studies)}), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# So sánh năm chính sách chọn ngưỡng F1 trên các fold truy vấn sau khi hiệu chuẩn Platt và chiếu đơn
# điệu PAV đồng bộ 3 tác vụ.
def joint_forward_threshold_study(scores, truth, folds, full_labels, cohorts, task_index):
    """Chọn chính sách F1 trên các query fold sau calibration/PAV đúng luồng."""
    policies = ("pooled_oof_F1", "cohort_maximin", "macro_f1", "balanced_accuracy", "expected_f1")
    rows, start = {p: [] for p in policies}, 0
    for k, fold in enumerate(folds):
        stop = start + len(fold["check_index"])
        if k:
            past, query = forward_decision_probabilities(scores, truth, start, stop)
            priors = cohort_prior_scenarios(full_labels.loc[fold["fit_index"]], cohorts.loc[fold["fit_index"]])
            for policy in policies:
                cutoff = select_decision_threshold(truth[:start, task_index], past[:, task_index], policy, priors)
                rows[policy].append({"start": fold["start"], "end": fold["end"], "calibration_max_year": folds[k-1]["end"],
                                     **classification_metrics(truth[start:stop, task_index], query[:, task_index], cutoff)})
        start = stop
    averages = {policy: float(np.mean([row["f1"] for row in values])) for policy, values in rows.items()}
    winner = max(averages, key=averages.get)
    return {"selected_policy": winner, "mean_forward_f1": averages, "rows": rows}


# Tinh chỉnh lại các bộ phân loại ROI bằng Optuna hướng tới mục tiêu forward F1 trên train OOF kèm
# ràng buộc vượt baseline AP/ROC.
def refine_classifiers(bundle_path, evidence_path, output_dir, *, trials=12, previous_trials=None):
    """48 trial khi trials=12: hai họ cây x hai head, chỉ train OOF.

    Mục tiêu forward F1 thay vì chỉ AP; trial phải vượt AP/ROC OOF của
    Logistic và toàn dương, đúng các baseline trong kế hoạch.
    Validation chỉ báo cáo/kiểm tra không suy giảm; không tự promote.
    """
    from copy import deepcopy
    import optuna
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor
    if trials < 1:
        raise ValueError("Can it nhat mot trial.")
    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    replay = None
    if previous_trials is not None:
        replay = json.loads(Path(previous_trials).read_text(encoding="utf-8"))
        if replay["classifier_refinement"]["source_bundle_sha256"] != sha256(Path(bundle_path)):
            raise ValueError("Trial cu khac bundle nguon.")
    evidence = pd.read_parquet(evidence_path)
    if evidence.attrs.get("source_bundle_sha256") != sha256(Path(bundle_path)):
        raise ValueError("Evidence khong thuoc bundle nguon.")
    previous = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    report = deepcopy(previous)
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests", "acceptance_comparisons"):
        report.pop(key, None)
    bundle = dict(source.bundle)
    bundle["roi_models"] = {task: dict(record) for task, record in source.bundle["roi_models"].items()}
    raw, y, _, meta, valid_raw, valid_y, _, _, _, context = load_retrospective_study_data(enriched=True)
    print(f"CLASSIFIER REFINEMENT {trials} trials/family/task; frozen regression; TEST NOT LOADED", flush=True)
    folds = _prepare_folds(raw, y, meta.year, context["parameters"], config.FOLD_PERIODS,
                           linear_prior=report.get("temporal_linear_prior", False),
                           class_priors=report.get("temporal_class_priors", False))
    plain_folds = [fold | {"Xfit": fold["plain_Xfit"], "Xcheck": fold["plain_Xcheck"]} for fold in folds]
    index = np.concatenate([f["check_index"] for f in folds])
    if evidence.movie_key.tolist() != meta.loc[index].movie_key.tolist():
        raise ValueError("Phim/thu tu OOF da thay doi.")
    features = source.feature_builder.transform(raw)
    labels = {task: pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
              for task, cutoff in ROI_TASKS.items()}
    tasks = list(ROI_TASKS)
    truth = np.column_stack([labels[t].loc[index].to_numpy() for t in tasks])
    if not np.array_equal(truth, evidence[[t + "_label" for t in tasks]].to_numpy()):
        raise ValueError("Nhan OOF da thay doi.")
    base_scores = evidence[[t + "_raw_probability" for t in tasks]].to_numpy()
    final_scores, selected, studies = base_scores.copy(), {}, {}
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    for task in ("breakeven", "blockbuster"):
        j = tasks.index(task)
        logistic_oof = _classifier_oof(_estimator("logistic", classification=True), plain_folds, labels[task])
        baseline_ap = max(average_precision_score(truth[:, j], logistic_oof), truth[:, j].mean())
        baseline_roc = max(roc_auc_score(truth[:, j], logistic_oof), .5)
        baseline_study = joint_forward_threshold_study(base_scores, truth, folds, labels[task], meta.cohort, j)
        incumbent_score = baseline_study["mean_forward_f1"][baseline_study["selected_policy"]]
        best_score, best_model, best_oof, best_family = incumbent_score, None, base_scores[:, j], "source"
        family_reports = {}
        weight_spec = bundle["roi_models"][task].get("training_weights")
        for family in ("lightgbm", "catboost"):
            print("FORWARD F1 SEARCH", task, family, flush=True)
            predictions = {}
            if replay is not None:
                rows = deepcopy(replay["classifier_refinement"]["tasks"][task]["families"][family]["trials"])
                for row in rows:
                    row["previous_ranking_constraints_passed"] = row["ranking_constraints_passed"]
                    row["ranking_constraints_passed"] = bool(row["oof_ap"] > baseline_ap and row["oof_roc"] > baseline_roc)
                    row["objective"] = row["forward_f1"] if row["ranking_constraints_passed"] else row["forward_f1"] - 1
                winning_row = max(rows, key=lambda row: row["objective"])
                family_reports[family] = {"best_trial": winning_row["number"], "trials": rows}
                if winning_row["objective"] > best_score:
                    best_score, best_family = winning_row["objective"], family
                    best_model = _estimator(family, winning_row["estimator_params"], classification=True)
                    best_oof = _classifier_oof(best_model, folds, labels[task], metadata=meta, weight_spec=weight_spec)
                continue
            # Hàm mục tiêu Optuna tối ưu siêu tham số LightGBM/CatBoost theo điểm forward F1 OOF có
            # kiểm tra điều kiện vượt baseline.
            def objective(trial):
                if family == "lightgbm":
                    params = {"n_estimators": trial.suggest_int("n_estimators", 100, 600, step=100),
                              "learning_rate": trial.suggest_float("learning_rate", .02, .1, log=True),
                              "num_leaves": trial.suggest_int("num_leaves", 5, 31),
                              "min_child_samples": trial.suggest_int("min_child_samples", 30, 120),
                              "reg_lambda": trial.suggest_float("reg_lambda", .5, 30, log=True),
                              "colsample_bytree": trial.suggest_float("colsample_bytree", .75, 1)}
                else:
                    params = {"iterations": trial.suggest_int("iterations", 200, 800, step=200),
                              "learning_rate": trial.suggest_float("learning_rate", .02, .1, log=True),
                              "depth": trial.suggest_int("depth", 3, 6),
                              "l2_leaf_reg": trial.suggest_float("l2_leaf_reg", .5, 25, log=True)}
                params["scale_pos_weight"] = trial.suggest_float("scale_pos_weight", .5, 2, log=True)
                model = _estimator(family, params, classification=True)
                probability = _classifier_oof(model, folds, labels[task], metadata=meta, weight_spec=weight_spec)
                ap, roc = average_precision_score(truth[:, j], probability), roc_auc_score(truth[:, j], probability)
                combined = base_scores.copy()
                combined[:, j] = probability
                checks = joint_forward_threshold_study(combined, truth, folds, labels[task], meta.cohort, j)
                f1 = checks["mean_forward_f1"][checks["selected_policy"]]
                feasible = bool(ap > baseline_ap and roc > baseline_roc)
                trial.set_user_attr("estimator_params", params)
                trial.set_user_attr("oof_ap", float(ap))
                trial.set_user_attr("oof_roc", float(roc))
                trial.set_user_attr("forward_f1", f1)
                trial.set_user_attr("ranking_constraints_passed", feasible)
                predictions[trial.number] = probability
                return f1 if feasible else f1 - 1
            study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=42))
            study.optimize(objective, n_trials=trials)
            winning = study.best_trial
            family_reports[family] = {"best_trial": winning.number, "trials": [
                {"number": t.number, "objective": t.value, **t.user_attrs} for t in study.trials]}
            if winning.value > best_score:
                best_score = winning.value
                best_family = family
                best_model = _estimator(family, winning.user_attrs["estimator_params"], classification=True)
                best_oof = predictions[winning.number]
        final_scores[:, j] = best_oof
        selected[task] = (best_family, best_model)
        studies[task] = {"selected": best_family, "source_forward_f1": incumbent_score, "selected_forward_f1": best_score,
                         "train_reference_ap": float(baseline_ap), "train_reference_roc": float(baseline_roc),
                         "source_oof_ap": float(average_precision_score(truth[:, j], base_scores[:, j])),
                         "source_oof_roc": float(roc_auc_score(truth[:, j], base_scores[:, j])), "families": family_reports}
        print("FORWARD F1 SELECTED", task, best_family, best_score, flush=True)
    X = source._transform_v2(features)
    for task, (family, estimator) in selected.items():
        if estimator is None:
            continue
        j = tasks.index(task)
        record = bundle["roi_models"][task]
        options = {} if record.get("training_weights") is None else {
            "sample_weight": temporal_sample_weights(meta, **record["training_weights"])}
        record["model"] = estimator.fit(X, labels[task], **options)
        record["family"] = family
        record["calibrator"] = fit_platt(final_scores[:, j], truth[:, j])
        report["classification"][task]["selected_family"] = family
    final_calibrated = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], final_scores[:, j]) for j, task in enumerate(tasks)]))
    for task, (_, estimator) in selected.items():
        if estimator is None:
            continue
        j = tasks.index(task)
        checks = joint_forward_threshold_study(final_scores, truth, folds, labels[task], meta.cohort, j)
        policy = checks["selected_policy"]
        cutoff = select_decision_threshold(truth[:, j], final_calibrated[:, j], policy, cohort_prior_scenarios(labels[task], meta.cohort))
        bundle["roi_models"][task].update(threshold=cutoff, threshold_policy=policy)
        bundle["roi_models"][task].pop("threshold_rule", None)
        studies[task]["final_threshold_selection"] = checks
    valid_features = source.feature_builder.transform(valid_raw)
    Xvalid = source._transform_v2(valid_features)
    probabilities = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], bundle["roi_models"][task]["model"].predict_proba(Xvalid)[:, 1])
        for task in tasks]))
    passes, nonworse = [], []
    for j, (task, cutoff) in enumerate(ROI_TASKS.items()):
        target = (valid_y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        result = classification_metrics(target, probabilities[:, j], apply_decision_rule(bundle["roi_models"][task], valid_features))
        record = report["classification"][task]
        record["deployed_validation"] = result
        record["threshold_policy"] = bundle["roi_models"][task].get("threshold_policy")
        record["acceptance"] = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                                          for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                                for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
        passes.append(all(record["acceptance"].values()))
        nonworse.append(result["f1"] >= previous["classification"][task]["deployed_validation"]["f1"])
    report["acceptance"] = {"regression": previous["acceptance"]["regression"], "classification_all_thresholds": all(passes),
                            "performance_passed": all(previous["acceptance"]["regression"].values()) and all(passes)}
    report["acceptance_comparisons"] = acceptance_comparisons(report)
    checks = {row["name"]: row["passed"] for row in report["acceptance_comparisons"]["checks"]}
    lost = [row["name"] for row in acceptance_comparisons(previous)["checks"] if row["passed"] and not checks[row["name"]]]
    report["classifier_refinement"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "trials_per_family_task": trials,
                                        "selection": "Forward train F1 with train OOF AP/ROC above Logistic and always-positive; no validation selection.",
                                        "reused_trials_sha256": None if previous_trials is None else sha256(Path(previous_trials)),
                                        "tasks": studies, "regression_unchanged": True, "high_roi_model_unchanged": True,
                                        "lost_previously_passed_checks": lost, "all_validation_f1_nonworse": all(nonworse),
                                        "validation_metric_preservation": classification_preservation(report, previous),
                                        "safe_to_replace_source": not lost and classification_preservation(report, previous)["all_primary_metrics_nonworse"], "test_loaded": False}
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["limitations"].append("Additional classifier/threshold search reuses train OOF; reported p remains exploratory; validation repeatedly inspected.")
    bundle["model_version"] = "p04-commit3-classifier-refinement-" + report["created_at_utc"]
    bundle["report"] = report
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("CLASSIFIER SAFETY", json.dumps(report["classifier_refinement"] | {"tasks": list(studies)}), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# Thực hiện thử nghiệm ablation bổ sung đặc trưng tiền nghiệm phi tuyến (year < t) cho hai bộ phân
# loại ROI trong khi giữ nguyên nhánh hồi quy.
def refine_revenue_priors(bundle_path, output_dir):
    """Ablation phi tuyến: prior year<t, chọn hai classifier bằng forward F1.

    Regressor/interval/high-ROI head nguồn giữ nguyên. Hai họ cây, hai mức
    regularization và đối chứng không prior; không nạp test, không promote.
    """
    from copy import deepcopy
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor

    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    previous = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    report = deepcopy(previous)
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests", "acceptance_comparisons"):
        report.pop(key, None)
    bundle = dict(source.bundle)
    bundle["roi_models"] = {task: dict(record) for task, record in source.bundle["roi_models"].items()}
    raw, y, _, meta, valid_raw, valid_y, _, _, _, context = load_retrospective_study_data(enriched=True)
    print("NONLINEAR REVENUE PRIORS: strictly year<t; train only; TEST NOT LOADED", flush=True)
    folds = _prepare_folds(raw, y, meta.year, context["parameters"], config.FOLD_PERIODS,
                           linear_prior=True, class_priors=True, tree_priors=True)
    control_folds = [f | {"Xfit": f["Xfit"].drop(columns=list(TemporalPriorPreprocessor.TREE_EXTRA)),
                           "Xcheck": f["Xcheck"].drop(columns=list(TemporalPriorPreprocessor.TREE_EXTRA))} for f in folds]
    plain_folds = [f | {"Xfit": f["plain_Xfit"], "Xcheck": f["plain_Xcheck"]} for f in folds]
    index = np.concatenate([f["check_index"] for f in folds])
    features = source.feature_builder.transform(raw)
    labels = {task: pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
              for task, cutoff in ROI_TASKS.items()}
    tasks = list(ROI_TASKS)
    truth = np.column_stack([labels[t].loc[index].to_numpy() for t in tasks])
    base_scores = np.column_stack([_classifier_oof(bundle["roi_models"][task]["model"], control_folds, labels[task], metadata=meta,
                                                  weight_spec=bundle["roi_models"][task].get("training_weights")) for task in tasks])
    final_scores, studies, winners = base_scores.copy(), {}, {}
    for task in ("breakeven", "blockbuster"):
        j = tasks.index(task)
        source_record = bundle["roi_models"][task]
        control = joint_forward_threshold_study(base_scores, truth, folds, labels[task], meta.cohort, j)
        best_value = control["mean_forward_f1"][control["selected_policy"]]
        reference = _classifier_oof(_estimator("logistic", classification=True), plain_folds, labels[task])
        reference_ap = max(average_precision_score(truth[:, j], reference), truth[:, j].mean())
        reference_roc = max(roc_auc_score(truth[:, j], reference), .5)
        candidates = {}
        for family in ("lightgbm", "catboost"):
            model = (clone(source_record["model"]) if source_record["family"] == family else
                     _estimator(family, previous["classification"][task]["tuning"][family]["best_parameters"], classification=True))
            candidates[family] = model
            tightened = clone(model)
            if family == "lightgbm":
                tightened.set_params(num_leaves=7, min_child_samples=80, reg_lambda=10.)
            else:
                tightened.set_params(depth=3, l2_leaf_reg=15.)
            candidates[family + "_regularized"] = tightened
        rows, best = {}, None
        for name, model in candidates.items():
            probability = _classifier_oof(model, folds, labels[task], metadata=meta, weight_spec=source_record.get("training_weights"))
            combined = base_scores.copy()
            combined[:, j] = probability
            selection = joint_forward_threshold_study(combined, truth, folds, labels[task], meta.cohort, j)
            value = selection["mean_forward_f1"][selection["selected_policy"]]
            ap, roc = average_precision_score(truth[:, j], probability), roc_auc_score(truth[:, j], probability)
            feasible = bool(ap > reference_ap and roc > reference_roc)
            rows[name] = {"forward_f1": value, "oof_ap": float(ap), "oof_roc": float(roc),
                          "ranking_constraints_passed": feasible, "threshold_study": selection}
            print("NONLINEAR PRIOR OOF", task, name, value, float(ap), float(roc), feasible, flush=True)
            if feasible and value > best_value:
                best_value, best = value, (name, model, probability)
        studies[task] = {"control_forward_f1": control["mean_forward_f1"][control["selected_policy"]],
                         "selected": "source" if best is None else best[0], "selected_forward_f1": best_value,
                         "reference_ap": float(reference_ap), "reference_roc": float(reference_roc), "candidates": rows}
        winners[task] = best
        if best is not None:
            final_scores[:, j] = best[2]
    if any(best is not None for best in winners.values()):
        transformer = TemporalPriorPreprocessor(class_priors=True, tree_priors=True).fit(features, y)
        matrix = transformer.transform(features)
        for task, best in winners.items():
            if best is None:
                continue
            j = tasks.index(task)
            name, model, _ = best
            record = bundle["roi_models"][task]
            options = {} if record.get("training_weights") is None else {"sample_weight": temporal_sample_weights(meta, **record["training_weights"])}
            record.update(model=clone(model).fit(matrix, labels[task], **options), family=name.split("_")[0],
                          calibrator=fit_platt(final_scores[:, j], truth[:, j]), preprocessor=transformer,
                          transformed_feature_names=list(matrix), explanation_background=matrix.iloc[:64].copy())
        calibrated = ordered_probabilities(np.column_stack([
            calibrated_probability(bundle["roi_models"][task]["calibrator"], final_scores[:, j]) for j, task in enumerate(tasks)]))
        for task, best in winners.items():
            if best is None:
                continue
            j = tasks.index(task)
            selection = joint_forward_threshold_study(final_scores, truth, folds, labels[task], meta.cohort, j)
            policy = selection["selected_policy"]
            record = bundle["roi_models"][task]
            record.update(threshold=select_decision_threshold(truth[:, j], calibrated[:, j], policy, cohort_prior_scenarios(labels[task], meta.cohort)),
                          threshold_policy=policy)
            record.pop("threshold_rule", None)
            report["classification"][task]["selected_family"] = record["family"]
            studies[task]["final_threshold_study"] = selection
    # Tạo predictor tạm trong bộ nhớ để đánh giá đúng per-head preprocessor.
    candidate = object.__new__(BoxOfficePredictor)
    candidate.bundle, candidate.bundle_path = bundle, Path(bundle_path)
    candidate._validate_bundle()
    valid_features = source.feature_builder.transform(valid_raw)
    predicted = candidate.predict(valid_features)
    original = source.predict(valid_features)
    preserved = ("revenue_usd", "predicted_log_revenue", "revenue_usd_p10", "revenue_usd_p90")
    for field in preserved:
        np.testing.assert_array_equal(predicted[field], original[field])
    passes, nonworse = [], []
    for (task, cutoff), field in zip(ROI_TASKS.items(), ("prob_breakeven", "prob_high_roi", "prob_blockbuster")):
        target = (valid_y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        result = classification_metrics(target, predicted[field], apply_decision_rule(bundle["roi_models"][task], valid_features))
        record = report["classification"][task]
        record["deployed_validation"] = result
        record["acceptance"] = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                                          for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                                for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
        passes.append(all(record["acceptance"].values()))
        nonworse.append(result["f1"] >= previous["classification"][task]["deployed_validation"]["f1"])
    report["acceptance"] = {"regression": previous["acceptance"]["regression"], "classification_all_thresholds": all(passes),
                            "performance_passed": all(previous["acceptance"]["regression"].values()) and all(passes)}
    report["acceptance_comparisons"] = acceptance_comparisons(report)
    checks = {row["name"]: row["passed"] for row in report["acceptance_comparisons"]["checks"]}
    lost = [row["name"] for row in acceptance_comparisons(previous)["checks"] if row["passed"] and not checks[row["name"]]]
    report["nonlinear_revenue_prior_study"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "tasks": studies,
        "selection": "Forward train F1 with AP/ROC above train Logistic/always-positive; validation acceptance only.",
        "regression_outputs_exactly_unchanged": True, "lost_previously_passed_checks": lost,
        "all_validation_f1_nonworse": all(nonworse), "validation_metric_preservation": classification_preservation(report, previous),
        "safe_to_replace_source": not lost and classification_preservation(report, previous)["all_primary_metrics_nonworse"], "test_loaded": False}
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["limitations"].append("Nonlinear revenue priors are derived forecasts, not causal effects; all earlier validation inspections remain exploratory.")
    bundle["report"] = report
    bundle["model_version"] = "p04-nonlinear-revenue-priors-" + report["created_at_utc"]
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("NONLINEAR PRIOR SAFETY", json.dumps(report["nonlinear_revenue_prior_study"] | {"tasks": list(studies)}), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# So sánh năm giao thức kết hợp hiệu chuẩn Platt và chọn ngưỡng theo F1 OOF có trọng số cân bằng
# giữa các nguồn dữ liệu.
def cohort_protocol_selection(scores, truth, cohorts, folds, task_index, full_labels, metadata, source_policy):
    """Chọn calibration/ngưỡng bằng F1 OOF với tổng trọng số mỗi nguồn bằng nhau."""
    choices = [("source_policy", "pooled", source_policy),
               ("pooled_f1", "pooled", "pooled_oof_F1"),
               ("balanced_threshold", "pooled", "balanced_f1"),
               ("balanced_calibration", "balanced", "pooled_oof_F1"),
               ("balanced_both", "balanced", "balanced_f1")]
    results = {name: {"labels": [], "prediction": [], "cohorts": [], "rows": []} for name, _, _ in choices}
    start = 0
    for k, fold in enumerate(folds):
        stop = start + len(fold["check_index"])
        if k:
            for calibration in ("pooled", "balanced"):
                calibrators = [fit_platt(scores[:start, j], truth[:start, j],
                               sample_weight=cohort_weights(cohorts[:start]) if calibration == "balanced" and j == task_index else None)
                               for j in range(3)]
                # Hiệu chuẩn Platt ba tác vụ ROI rồi chiếu đơn điệu PAV lên ma trận điểm thô trong
                # từng bước kiểm chứng giao thức.
                def project(raw):
                    return ordered_probabilities(np.column_stack([calibrated_probability(c, raw[:, j]) for j, c in enumerate(calibrators)]))
                past, query = project(scores[:start]), project(scores[start:stop])
                for name, cal, policy in choices:
                    if cal != calibration:
                        continue
                    if policy == "balanced_f1":
                        cutoff = select_weighted_f1_threshold(truth[:start, task_index], past[:, task_index], cohorts[:start])
                    else:
                        priors = cohort_prior_scenarios(full_labels.loc[fold["fit_index"]], metadata.cohort.loc[fold["fit_index"]])
                        cutoff = select_decision_threshold(truth[:start, task_index], past[:, task_index], policy, priors)
                    record = results[name]
                    record["labels"].extend(truth[start:stop, task_index])
                    record["prediction"].extend(query[:, task_index] >= cutoff)
                    record["cohorts"].extend(cohorts[start:stop])
                    record["rows"].append({"start": fold["start"], "end": fold["end"], "calibration_max_year": folds[k-1]["end"],
                                            **classification_metrics(truth[start:stop, task_index], query[:, task_index], cutoff)})
        start = stop
    report = {}
    for name, calibration, policy in choices:
        values = results[name]
        report[name] = {"balanced_source_f1": float(f1_score(values["labels"], values["prediction"], sample_weight=cohort_weights(values["cohorts"]), zero_division=0)),
                        "pooled_f1": float(f1_score(values["labels"], values["prediction"], zero_division=0)),
                        "calibration": calibration, "threshold_policy": policy, "forward_checks": values["rows"]}
    selected = max(report, key=lambda name: report[name]["balanced_source_f1"])
    return selected, report


# Mở rộng CV lịch sử và chạy ablation loại bỏ biến đếm đo lường để kiểm tra độ bền của giao thức
# phân loại theo cohort.
def refine_cohort_protocol(bundle_path, output_dir):
    """CV mở rộng và ablation measurement coverage; chỉ train, không đổi test/split."""
    from copy import deepcopy
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor
    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    previous = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    report = deepcopy(previous)
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests", "acceptance_comparisons"):
        report.pop(key, None)
    bundle = dict(source.bundle)
    bundle["roi_models"] = {task: dict(record) for task, record in source.bundle["roi_models"].items()}
    raw, y, _, meta, valid_raw, valid_y, _, _, _, context = load_retrospective_study_data(enriched=True)
    periods = classifier_periods_with_earlier_history(meta.year, config.FOLD_PERIODS)
    print("COHORT PROTOCOL classifier folds", periods, "; regression/split unchanged; TEST NOT LOADED", flush=True)
    folds = _prepare_folds(raw, y, meta.year, context["parameters"], periods, linear_prior=True, class_priors=True)
    plain_folds = [f | {"Xfit": f["plain_Xfit"], "Xcheck": f["plain_Xcheck"]} for f in folds]
    index = np.concatenate([f["check_index"] for f in folds])
    cohorts = meta.loc[index].cohort.to_numpy()
    print("COHORT OOF SOURCES", meta.loc[index].cohort.value_counts().to_dict(), flush=True)
    features = source.feature_builder.transform(raw)
    labels = {task: pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
              for task, cutoff in ROI_TASKS.items()}
    tasks = list(ROI_TASKS)
    truth = np.column_stack([labels[task].loc[index].to_numpy() for task in tasks])
    base_scores = np.column_stack([_classifier_oof(bundle["roi_models"][task]["model"], folds, labels[task], metadata=meta,
                                                  weight_spec=bundle["roi_models"][task].get("training_weights")) for task in tasks])
    measured_counts = ("cast_count", "director_count", "lead_cast_count")
    # Lọc danh sách cột đặc trưng khi bật chế độ stable để loại bỏ các cột đếm nhạy cảm với nguồn đo
    # lường.
    def columns(matrix, stable):
        return [name for name in matrix if not stable or not any(name == col or name.endswith("_" + col) for col in measured_counts)]
    studies, winners, final_scores = {}, {}, base_scores.copy()
    for task in ("breakeven", "blockbuster"):
        j = tasks.index(task)
        record = bundle["roi_models"][task]
        reference = _classifier_oof(_estimator("logistic", classification=True), plain_folds, labels[task])
        weights = cohort_weights(cohorts)
        ref_ap = max(average_precision_score(truth[:, j], reference, sample_weight=weights), np.average(truth[:, j], weights=weights))
        ref_roc = max(roc_auc_score(truth[:, j], reference, sample_weight=weights), .5)
        alternative = "catboost" if record["family"] == "lightgbm" else "lightgbm"
        alternate = _estimator(alternative, previous["classification"][task]["tuning"][alternative]["best_parameters"], classification=True)
        tightened = clone(record["model"])
        if record["family"] == "lightgbm":
            tightened.set_params(num_leaves=7, min_child_samples=80, reg_lambda=10.)
        else:
            tightened.set_params(depth=3, l2_leaf_reg=15.)
        candidates = {"source_all": (clone(record["model"]), False, record["family"]),
                      "source_stable_counts": (clone(record["model"]), True, record["family"]),
                      "regularized_stable_counts": (tightened, True, record["family"]),
                      "alternate_stable_counts": (alternate, True, alternative)}
        rows, best, best_score = {}, None, -np.inf
        for name, (model, stable, family) in candidates.items():
            selected_folds = [f | {"Xfit": f["Xfit"].loc[:, columns(f["Xfit"], stable)],
                                   "Xcheck": f["Xcheck"].loc[:, columns(f["Xcheck"], stable)]} for f in folds]
            probability = (base_scores[:, j] if name == "source_all" else
                           _classifier_oof(model, selected_folds, labels[task], metadata=meta, weight_spec=record.get("training_weights")))
            combined = base_scores.copy()
            combined[:, j] = probability
            policy, protocols = cohort_protocol_selection(combined, truth, cohorts, folds, j, labels[task], meta, record.get("threshold_policy", "pooled_oof_F1"))
            ap = average_precision_score(truth[:, j], probability, sample_weight=weights)
            roc = roc_auc_score(truth[:, j], probability, sample_weight=weights)
            feasible = bool(ap > ref_ap and roc > ref_roc)
            value = protocols[policy]["balanced_source_f1"]
            rows[name] = {"balanced_oof_ap": float(ap), "balanced_oof_roc": float(roc), "ranking_constraints_passed": feasible,
                          "selected_protocol": policy, "protocols": protocols}
            print("COHORT PROTOCOL OOF", task, name, value, float(ap), float(roc), feasible, policy, flush=True)
            if (feasible or name == "source_all") and value > best_score:
                best_score = value
                best = (name, model, stable, family, probability, protocols[policy])
        winners[task] = best
        final_scores[:, j] = best[4]
        studies[task] = {"selected_model": best[0], "selected_protocol": best[5], "balanced_reference_ap": float(ref_ap),
                         "balanced_reference_roc": float(ref_roc), "candidates": rows}
    X = source._transform_v2(features)
    for task, best in winners.items():
        name, model, stable, family, probability, protocol = best
        j = tasks.index(task)
        record = bundle["roi_models"][task]
        selected_columns = columns(X, stable)
        if name != "source_all":
            options = {} if record.get("training_weights") is None else {"sample_weight": temporal_sample_weights(meta, **record["training_weights"])}
            record["model"] = model.fit(X.loc[:, selected_columns], labels[task], **options)
        record.update(family=family, transformed_feature_names=selected_columns,
                      explanation_background=X.loc[:, selected_columns].iloc[:64].copy())
        record["calibrator"] = fit_platt(probability, truth[:, j], sample_weight=cohort_weights(cohorts) if protocol["calibration"] == "balanced" else None)
        report["classification"][task]["selected_family"] = family
    projected = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], final_scores[:, j]) for j, task in enumerate(tasks)]))
    for task, best in winners.items():
        j = tasks.index(task)
        policy = best[5]["threshold_policy"]
        record = bundle["roi_models"][task]
        record["threshold"] = (select_weighted_f1_threshold(truth[:, j], projected[:, j], cohorts) if policy == "balanced_f1" else
                               select_decision_threshold(truth[:, j], projected[:, j], policy, cohort_prior_scenarios(labels[task], meta.cohort)))
        record["threshold_policy"] = policy
        record.pop("threshold_rule", None)
    candidate = object.__new__(BoxOfficePredictor)
    candidate.bundle, candidate.bundle_path = bundle, Path(bundle_path)
    candidate._validate_bundle()
    valid_features = source.feature_builder.transform(valid_raw)
    predicted, original = candidate.predict(valid_features), source.predict(valid_features)
    for field in ("revenue_usd", "predicted_log_revenue", "revenue_usd_p10", "revenue_usd_p90"):
        np.testing.assert_array_equal(predicted[field], original[field])
    passes, nonworse = [], []
    for (task, cutoff), field in zip(ROI_TASKS.items(), ("prob_breakeven", "prob_high_roi", "prob_blockbuster")):
        target = (valid_y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        result = classification_metrics(target, predicted[field], apply_decision_rule(bundle["roi_models"][task], valid_features))
        record = report["classification"][task]
        record["deployed_validation"] = result
        record["acceptance"] = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                                          for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                                for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
        passes.append(all(record["acceptance"].values()))
        nonworse.append(result["f1"] >= previous["classification"][task]["deployed_validation"]["f1"])
    report["acceptance"] = {"regression": previous["acceptance"]["regression"], "classification_all_thresholds": all(passes),
                            "performance_passed": all(previous["acceptance"]["regression"].values()) and all(passes)}
    report["acceptance_comparisons"] = acceptance_comparisons(report)
    checks = {row["name"]: row["passed"] for row in report["acceptance_comparisons"]["checks"]}
    lost = [row["name"] for row in acceptance_comparisons(previous)["checks"] if row["passed"] and not checks[row["name"]]]
    report["cohort_protocol_study"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "classifier_fold_periods": periods,
        "classifier_oof_movies": len(index), "classifier_oof_sources": meta.loc[index].cohort.value_counts().to_dict(), "tasks": studies,
        "selection": "Source-balanced forward train F1; source-balanced AP/ROC references; no validation selection.",
        "regression_outputs_exactly_unchanged": True, "lost_previously_passed_checks": lost,
        "all_validation_f1_nonworse": all(nonworse), "validation_metric_preservation": classification_preservation(report, previous),
        "safe_to_replace_source": not lost and classification_preservation(report, previous)["all_primary_metrics_nonworse"], "test_loaded": False}
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["limitations"].append("Extended classifier CV/weights balance observed sources; historical TMDB movies may differ from new TMDB movies. Validation remains exploratory.")
    bundle["report"] = report
    bundle["model_version"] = "p04-cohort-protocol-" + report["created_at_utc"]
    output.mkdir(parents=True)
    evidence = meta.loc[index, ["movie_key", "year", "cohort"]].copy()
    for j, task in enumerate(tasks):
        evidence[task + "_label"] = truth[:, j]
        evidence[task + "_raw_probability"] = final_scores[:, j]
    evidence.attrs["source_bundle_sha256"] = sha256(Path(bundle_path))
    evidence.to_parquet(output / "train_cohort_oof.parquet", index=False)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("COHORT PROTOCOL SAFETY", json.dumps(report["cohort_protocol_study"] | {"tasks": list(studies)}), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# Huấn luyện bộ phân loại cây tầng hai (stacking) trên dự báo tài chính OOF của tầng một trong khi
# giữ nghiêm ngặt cutoff thời gian của từng outer fold.
def refine_financial_stack(bundle_path, output_dir, *, native_teacher=False):
    """Stack cây trên dự báo tài chính OOF; mọi tầng giữ cutoff outer fold.

    Bank OOF rộng hơn cung cấp phim nguồn cũ; model/meta/calibrator không
    nhận nhãn query fold. TreeSHAP giải thích cây tầng hai trên X thực.
    """
    from copy import deepcopy
    from scipy.special import logit
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor
    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    previous = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    report = deepcopy(previous)
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests", "acceptance_comparisons"):
        report.pop(key, None)
    bundle = dict(source.bundle)
    bundle["roi_models"] = {task: dict(record) for task, record in source.bundle["roi_models"].items()}
    raw, y, _, meta, valid_raw, valid_y, _, _, _, context = load_retrospective_study_data(enriched=True)
    periods = classifier_periods_with_earlier_history(meta.year, config.FOLD_PERIODS)
    print("FINANCIAL STACK OOF bank", periods, "; all levels respect fold cutoff; TEST NOT LOADED", flush=True)
    bank_folds = _prepare_folds(raw, y, meta.year, context["parameters"], periods, linear_prior=True, class_priors=True)
    folds = [f for f in bank_folds if (f["fit_end"], f["start"], f["end"]) in config.FOLD_PERIODS]
    bank_index = np.concatenate([f["check_index"] for f in bank_folds])
    index = np.concatenate([f["check_index"] for f in folds])
    features = source.feature_builder.transform(raw)
    labels = {task: pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
              for task, cutoff in ROI_TASKS.items()}
    tasks = list(ROI_TASKS)
    truth = np.column_stack([labels[task].loc[index].to_numpy() for task in tasks])
    base_probability = pd.DataFrame({task: _classifier_oof(bundle["roi_models"][task]["model"], bank_folds, labels[task], metadata=meta,
                                        weight_spec=bundle["roi_models"][task].get("training_weights")) for task in tasks}, index=bank_index)
    regression_oof = _regression_oof(bundle["revenue"]["model"], bank_folds)
    bank_numeric = pd.concat([fold["Xcheck"] for fold in bank_folds])
    bank_plain = [f | {"Xfit": f["plain_Xfit"], "Xcheck": f["plain_Xcheck"]} for f in bank_folds]
    teacher_imputer = create_imputer(keep_empty=True).fit(features) if native_teacher else None
    if native_teacher:
        movies = pd.read_parquet(config.gold_table_paths()["dim_movie"], columns=["movie_key", "catalog_source", "title", "release_year"])
        catalog_groups = catalog_support_groups(meta, movies)
    numeric_features = [name for name in bundle["feature_columns"] if name not in ("cast_count", "director_count", "lead_cast_count")]
    static = bank_numeric.loc[:, numeric_features].copy()
    bank_ratio = pd.Series(regression_oof - bank_numeric.budget_log1p.to_numpy(), index=bank_index)
    base_scores = base_probability.loc[index].to_numpy()
    plain = [f | {"Xfit": f["plain_Xfit"], "Xcheck": f["plain_Xcheck"]} for f in folds]
    studies, winners, final_scores, banks = {}, {}, base_scores.copy(), {}
    for task in ("breakeven", "blockbuster"):
        j = tasks.index(task)
        bank = static.copy()
        bank[FinancialStackPreprocessor.EXTRA[0]] = logit(np.clip(base_probability[task].to_numpy(), 1e-6, 1-1e-6))
        bank[FinancialStackPreprocessor.EXTRA[1]] = bank_ratio
        if native_teacher:
            teacher_probability = _classifier_oof(_estimator("logistic", classification=True), bank_plain, labels[task])
            bank["financial_logistic_logit"] = logit(np.clip(teacher_probability, 1e-6, 1-1e-6))
        banks[task] = bank
        reference = _classifier_oof(_estimator("logistic", classification=True), plain, labels[task])
        ref_ap = max(average_precision_score(truth[:, j], reference), truth[:, j].mean())
        ref_roc = max(roc_auc_score(truth[:, j], reference), .5)
        control = joint_forward_threshold_study(base_scores, truth, folds, labels[task], meta.cohort, j)
        best_score = control["mean_forward_f1"][control["selected_policy"]]
        candidates = {
            "lightgbm": _estimator("lightgbm", {"n_estimators": 150, "num_leaves": 5, "min_child_samples": 40, "reg_lambda": 10.}, classification=True),
            "catboost": _estimator("catboost", {"iterations": 250, "depth": 3, "l2_leaf_reg": 10.}, classification=True)}
        if native_teacher:
            monotone = [0] * (len(bank.columns) - 1) + [1]
            candidates = {
                "lightgbm_small": _estimator("lightgbm", {"n_estimators": 250, "num_leaves": 5, "min_child_samples": 60,
                    "reg_lambda": 20., "learning_rate": .025, "monotone_constraints": monotone}, classification=True),
                "lightgbm_medium": _estimator("lightgbm", {"n_estimators": 350, "num_leaves": 9, "min_child_samples": 40,
                    "reg_lambda": 10., "learning_rate": .025, "monotone_constraints": monotone}, classification=True),
                "catboost_small": _estimator("catboost", {"iterations": 300, "depth": 3, "l2_leaf_reg": 20.,
                    "learning_rate": .025, "monotone_constraints": "(" + ",".join(map(str, monotone)) + ")"}, classification=True),
                "catboost_medium": _estimator("catboost", {"iterations": 400, "depth": 4, "l2_leaf_reg": 10.,
                    "learning_rate": .025, "monotone_constraints": "(" + ",".join(map(str, monotone)) + ")"}, classification=True)}
        rows, best = {}, None
        for family, model in candidates.items():
            for weighting in ("pooled", "source_balanced"):
                predictions = []
                for fold in folds:
                    fit_index = bank.index[meta.year.loc[bank.index].le(fold["fit_end"]) ]
                    if not len(fit_index) or meta.year.loc[fit_index].max() >= fold["start"]:
                        raise ValueError("Meta fold khong hop le: can chi phim truoc query cutoff.")
                    groups = catalog_groups if native_teacher else meta.cohort
                    options = {} if weighting == "pooled" else {"sample_weight": cohort_weights(groups.loc[fit_index])}
                    fitted = clone(model).fit(bank.loc[fit_index], labels[task].loc[fit_index], **options)
                    predictions.append(fitted.predict_proba(bank.loc[fold["check_index"]])[:, 1])
                probability = np.concatenate(predictions)
                combined = base_scores.copy()
                combined[:, j] = probability
                selection = joint_forward_threshold_study(combined, truth, folds, labels[task], meta.cohort, j)
                value = selection["mean_forward_f1"][selection["selected_policy"]]
                ap, roc = average_precision_score(truth[:, j], probability), roc_auc_score(truth[:, j], probability)
                feasible = bool(ap > ref_ap and roc > ref_roc)
                name = family + "_" + weighting
                rows[name] = {"forward_f1": value, "oof_ap": float(ap), "oof_roc": float(roc),
                              "ranking_constraints_passed": feasible, "threshold_study": selection}
                print("FINANCIAL STACK OOF", task, name, value, float(ap), float(roc), feasible, flush=True)
                if feasible and value > best_score:
                    best_score, best = value, (family.split("_")[0], weighting, model, probability)
        winners[task] = best
        if best is not None:
            final_scores[:, j] = best[3]
        studies[task] = {"selected": "source" if best is None else best[0] + "_" + best[1],
                         "selected_forward_f1": best_score, "control_forward_f1": control["mean_forward_f1"][control["selected_policy"]],
                         "candidates": rows}
    for task, best in winners.items():
        if best is None:
            continue
        family, weighting, model, _ = best
        j = tasks.index(task)
        source_record = source.bundle["roi_models"][task]
        teacher = (_estimator("logistic", classification=True).fit(_numeric(teacher_imputer, features), labels[task])
                   if native_teacher else None)
        transformer = FinancialStackPreprocessor(source.bundle["preprocessor"], source.bundle["revenue"]["model"],
            source_record["model"], numeric_features, teacher_model=teacher, teacher_preprocessor=teacher_imputer).fit(features)
        groups = catalog_groups if native_teacher else meta.cohort
        options = {} if weighting == "pooled" else {"sample_weight": cohort_weights(groups.loc[bank_index])}
        record = bundle["roi_models"][task]
        record.update(model=clone(model).fit(banks[task], labels[task].loc[bank_index], **options), family=family,
                      preprocessor=transformer, transformed_feature_names=list(banks[task]),
                      explanation_background=banks[task].iloc[:64].copy(), calibrator=fit_platt(final_scores[:, j], truth[:, j]))
        record.pop("training_weights", None)
        report["classification"][task]["selected_family"] = family
    projected = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], final_scores[:, j]) for j, task in enumerate(tasks)]))
    for task, best in winners.items():
        if best is None:
            continue
        j = tasks.index(task)
        selection = joint_forward_threshold_study(final_scores, truth, folds, labels[task], meta.cohort, j)
        policy = selection["selected_policy"]
        record = bundle["roi_models"][task]
        record.update(threshold=select_decision_threshold(truth[:, j], projected[:, j], policy, cohort_prior_scenarios(labels[task], meta.cohort)),
                      threshold_policy=policy)
        record.pop("threshold_rule", None)
        studies[task]["final_threshold_selection"] = selection
    candidate = object.__new__(BoxOfficePredictor)
    candidate.bundle, candidate.bundle_path = bundle, Path(bundle_path)
    candidate._validate_bundle()
    valid_features = source.feature_builder.transform(valid_raw)
    predicted, original = candidate.predict(valid_features), source.predict(valid_features)
    for field in ("revenue_usd", "predicted_log_revenue", "revenue_usd_p10", "revenue_usd_p90"):
        np.testing.assert_array_equal(predicted[field], original[field])
    passes, nonworse = [], []
    for (task, cutoff), field in zip(ROI_TASKS.items(), ("prob_breakeven", "prob_high_roi", "prob_blockbuster")):
        target = (valid_y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        result = classification_metrics(target, predicted[field], apply_decision_rule(bundle["roi_models"][task], valid_features))
        record = report["classification"][task]
        record["deployed_validation"] = result
        record["acceptance"] = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                                          for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                                for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
        passes.append(all(record["acceptance"].values()))
        nonworse.append(result["f1"] >= previous["classification"][task]["deployed_validation"]["f1"])
    report["acceptance"] = {"regression": previous["acceptance"]["regression"], "classification_all_thresholds": all(passes),
                            "performance_passed": all(previous["acceptance"]["regression"].values()) and all(passes)}
    report["acceptance_comparisons"] = acceptance_comparisons(report)
    checks = {row["name"]: row["passed"] for row in report["acceptance_comparisons"]["checks"]}
    lost = [row["name"] for row in acceptance_comparisons(previous)["checks"] if row["passed"] and not checks[row["name"]]]
    report["financial_stack_study"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "tasks": studies,
        "base_oof_bank_movies": len(bank_index), "base_oof_bank_sources": meta.loc[bank_index].cohort.value_counts().to_dict(),
        "base_periods": periods, "selection_periods": config.FOLD_PERIODS,
        "native_logistic_teacher": native_teacher,
        "teacher_protocol": "Teacher predictions for meta training come only from strictly earlier temporal prefixes; inference teacher fit on all train, never validation." if native_teacher else None,
        "selection": "Nested temporal OOF at both levels, forward train F1; no query labels or validation selection.",
        "regression_outputs_exactly_unchanged": True, "lost_previously_passed_checks": lost,
        "all_validation_f1_nonworse": all(nonworse), "validation_metric_preservation": classification_preservation(report, previous),
        "safe_to_replace_source": not lost and classification_preservation(report, previous)["all_primary_metrics_nonworse"], "test_loaded": False}
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["limitations"].append("Stack TreeSHAP explains the terminal GBDT on real metadata and derived financial scores, not end-to-end attribution through base models. Repeated validation remains exploratory.")
    bundle["report"] = report
    bundle["model_version"] = "p04-financial-stack-" + report["created_at_utc"]
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("FINANCIAL STACK SAFETY", json.dumps(report["financial_stack_study"] | {"tasks": list(studies)}), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report


# Chọn ngưỡng quyết định theo chính sách catalog (target_catalog_f1, catalog_balanced_f1,
# catalog_maximin hoặc pooled_f1) dùng chung cho CV và ngưỡng cuối.
def select_catalog_threshold(labels, probability, policy, groups, prior_scenarios=None):
    """Một chính sách dùng chung cho forward CV và ngưỡng cuối; không nhãn query."""
    if policy == "target_catalog_f1":
        target = np.asarray(groups) == "tmdb_supported"
        if len(np.unique(np.asarray(labels)[target])) != 2:
            raise ValueError("Can hai lop trong nhom catalog de chon nguong.")
        return select_f1_threshold(np.asarray(labels)[target], np.asarray(probability)[target])
    if policy == "catalog_balanced_f1":
        return select_weighted_f1_threshold(labels, probability, groups)
    equivalent = {"catalog_maximin": "cohort_maximin", "pooled_f1": "pooled_oof_F1"}
    return select_decision_threshold(labels, probability, equivalent.get(policy, policy), prior_scenarios)


# So sánh các chính sách ngưỡng trên các phim thuộc catalog TMDB đã xác minh qua các fold truy vấn
# chỉ bằng nhãn train.
def catalog_threshold_study(scores, truth, folds, labels, metadata, groups, task_index, source_policy, calibration_weights=None):
    """So sánh ngưỡng trên query thuộc catalog đã xác minh; chỉ nhãn train."""
    index = np.concatenate([f["check_index"] for f in folds])
    target = groups.loc[index].eq("tmdb_supported").to_numpy()
    policies = ("source_policy", "pooled_f1", "target_catalog_f1", "catalog_balanced_f1", "catalog_maximin")
    rows, start = {p: [] for p in policies}, 0
    for k, fold in enumerate(folds):
        stop = start + len(fold["check_index"])
        if k:
            past, query = forward_decision_probabilities(scores, truth, start, stop, calibration_weights)
            if target[:start].sum() < 40 or len(np.unique(truth[:start, task_index][target[:start]])) != 2:
                raise ValueError("Can du support catalog hai lop de chon nguong.")
            for policy in policies:
                effective = source_policy if policy == "source_policy" else policy
                group_source = groups if effective == "catalog_maximin" else metadata.cohort
                priors = cohort_prior_scenarios(labels.loc[fold["fit_index"]], group_source.loc[fold["fit_index"]])
                cutoff = select_catalog_threshold(truth[:start, task_index], past[:, task_index], effective,
                                                  groups.loc[index[:start]], priors)
                selected = target[start:stop]
                rows[policy].append({"start": fold["start"], "end": fold["end"], "calibration_max_year": folds[k-1]["end"],
                    "target_catalog_movies": int(selected.sum()),
                    "target_catalog_f1": float(f1_score(truth[start:stop, task_index][selected], query[:, task_index][selected] >= cutoff, zero_division=0)),
                    **classification_metrics(truth[start:stop, task_index], query[:, task_index], cutoff)})
        start = stop
    averages = {policy: float(np.mean([row["target_catalog_f1"] for row in values])) for policy, values in rows.items()}
    selected = max(averages, key=averages.get)
    return {"selected_policy": selected, "mean_forward_target_f1": averages, "forward_checks": rows}


# Tạo vector trọng số hiệu chuẩn Platt theo nhóm hỗ trợ catalog (pooled, balanced, supported_x2/x4
# hoặc supported_only).
def catalog_calibration_weights(groups, policy):
    groups = np.asarray(groups)
    supported = groups == "tmdb_supported"
    if policy == "pooled":
        return np.ones(len(groups))
    if policy == "catalog_balanced":
        return cohort_weights(groups)
    if policy == "supported_only":
        return supported.astype(float)
    if policy in ("supported_x2", "supported_x4"):
        return np.where(supported, 2. if policy == "supported_x2" else 4., 1.)
    raise ValueError(f"Calibration policy khong ho tro: {policy}")


# Chọn chiến lược trọng số hiệu chuẩn Platt tối ưu Brier score trên nhóm catalog truy vấn chỉ bằng
# nhãn quá khứ.
def catalog_calibration_study(scores, truth, folds, groups, task_index, current_weights=None):
    """Chọn Platt theo Brier trên catalog query; chỉ hiệu chỉnh bằng nhãn trước query."""
    target = np.asarray(groups) == "tmdb_supported"
    policies = ["pooled"] * 3 if current_weights is None else list(current_weights["policies"])
    strategies = ("pooled", "catalog_balanced", "supported_x2", "supported_x4", "supported_only")
    results = {}
    for name in strategies:
        rows, start = [], 0
        for k, fold in enumerate(folds):
            stop = start + len(fold["check_index"])
            if k:
                # Tổng trọng số mỗi nhóm được tính lại bằng chính prefix.
                selected_policies = policies.copy()
                selected_policies[task_index] = name
                fit_weights = {"groups": groups, "policies": selected_policies}
                _, query = forward_decision_probabilities(scores, truth, start, stop, fit_weights)
                support = target[start:stop]
                rows.append({"start": fold["start"], "end": fold["end"], "calibration_max_year": folds[k-1]["end"],
                    "target_catalog_movies": int(support.sum()),
                    "target_brier": float(brier_score_loss(truth[start:stop, task_index][support], query[:, task_index][support])),
                    "all_brier": float(brier_score_loss(truth[start:stop, task_index], query[:, task_index]))})
            start = stop
        results[name] = {"mean_forward_target_brier": float(np.mean([row["target_brier"] for row in rows])), "forward_checks": rows}
    selected = min(results, key=lambda name: results[name]["mean_forward_target_brier"])
    return catalog_calibration_weights(groups, selected), {"selected": selected, "strategies": results}


# Tinh chỉnh ngưỡng quyết định và hiệu chuẩn Platt theo độ phủ catalog P01 đã xác minh trong khi giữ
# hoặc tái huấn luyện có kiểm soát mô hình nguồn.
def refine_catalog_decisions(bundle_path, output_dir, *, retrain=False, recalibrate=False):
    """Đóng băng models/calibrators; ngưỡng chọn bằng coverage đúng của P01."""
    from copy import deepcopy
    from . import config
    from .delivery import sha256
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor
    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Chon thu muc moi: {output}")
    source = BoxOfficePredictor(bundle_path)
    previous = json.loads(Path(bundle_path).with_name("model_selection.json").read_text(encoding="utf-8"))
    report = deepcopy(previous)
    for key in ("verification", "comparison_to_existing_bundle", "input_sha256_at_verification", "unit_tests", "acceptance_comparisons"):
        report.pop(key, None)
    bundle = dict(source.bundle)
    bundle["roi_models"] = {task: dict(record) for task, record in source.bundle["roi_models"].items()}
    raw, y, _, meta, valid_raw, valid_y, _, _, _, context = load_retrospective_study_data(enriched=True)
    movies = pd.read_parquet(config.gold_table_paths()["dim_movie"], columns=["movie_key", "catalog_source", "title", "release_year"])
    groups = catalog_support_groups(meta, movies)
    print("CATALOG GROUPS train", groups.value_counts().to_dict(), "; TEST NOT LOADED", flush=True)
    folds = _prepare_folds(raw, y, meta.year, context["parameters"], config.FOLD_PERIODS, linear_prior=True, class_priors=True)
    index = np.concatenate([f["check_index"] for f in folds])
    features = source.feature_builder.transform(raw)
    labels = {task: pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(features.budget_log1p))).astype(int), index=raw.index)
              for task, cutoff in ROI_TASKS.items()}
    tasks = list(ROI_TASKS)
    truth = np.column_stack([labels[t].loc[index].to_numpy() for t in tasks])
    scores = np.column_stack([_classifier_oof(bundle["roi_models"][task]["model"], folds, labels[task], metadata=meta,
                              weight_spec=bundle["roi_models"][task].get("training_weights")) for task in tasks])
    target = groups.loc[index].eq("tmdb_supported").to_numpy()
    original_policies = {task: bundle["roi_models"][task].get("threshold_policy", "pooled_oof_F1") for task in ROI_TASKS}
    selected_models = {}
    training_studies = {}
    if retrain:
        plain_folds = [f | {"Xfit": f["plain_Xfit"], "Xcheck": f["plain_Xcheck"]} for f in folds]
        base_scores = scores.copy()
        for task in ("breakeven", "blockbuster"):
            j = tasks.index(task)
            record = bundle["roi_models"][task]
            control = catalog_threshold_study(base_scores, truth, folds, labels[task], meta, groups, j, original_policies[task])
            best_value = control["mean_forward_target_f1"][control["selected_policy"]]
            reference = _classifier_oof(_estimator("logistic", classification=True), plain_folds, labels[task])
            ref_ap = max(average_precision_score(truth[target, j], reference[target]), truth[target, j].mean())
            ref_roc = max(roc_auc_score(truth[target, j], reference[target]), .5)
            rows, best = [], None
            for family in ("lightgbm", "catboost"):
                model = (clone(record["model"]) if record["family"] == family else
                         _estimator(family, previous["classification"][task]["tuning"][family]["best_parameters"], classification=True))
                for half_life in (None, 20.0):
                    for weight in (1.0, 2.0, 4.0):
                        spec = {"half_life": half_life, "tmdb_weight": weight, "catalog_support": True}
                        probability = _classifier_oof(model, folds, labels[task], metadata=meta, weight_spec=spec)
                        combined = base_scores.copy()
                        combined[:, j] = probability
                        study = catalog_threshold_study(combined, truth, folds, labels[task], meta, groups, j, original_policies[task])
                        value = study["mean_forward_target_f1"][study["selected_policy"]]
                        ap = average_precision_score(truth[target, j], probability[target])
                        roc = roc_auc_score(truth[target, j], probability[target])
                        feasible = bool(ap > ref_ap and roc > ref_roc)
                        rows.append({"family": family, "weights": spec, "forward_target_f1": value,
                                     "target_oof_ap": float(ap), "target_oof_roc": float(roc), "ranking_constraints_passed": feasible})
                        print("CATALOG REWEIGHT OOF", task, json.dumps(rows[-1]), flush=True)
                        if feasible and value > best_value:
                            best_value, best = value, (family, clone(model), spec, probability)
            selected_models[task] = best
            training_studies[task] = {"selected_family": "source" if best is None else best[0],
                "source_target_forward_f1": control["mean_forward_target_f1"][control["selected_policy"]],
                "selected_target_forward_f1": best_value, "target_reference_ap": float(ref_ap), "target_reference_roc": float(ref_roc), "candidates": rows}
            if best is not None:
                scores[:, j] = best[3]
        X = source._transform_v2(features)
        for task, best in selected_models.items():
            if best is None:
                continue
            j = tasks.index(task)
            family, model, spec, probability = best
            bundle["roi_models"][task].update(model=model.fit(X, labels[task], sample_weight=temporal_sample_weights(meta, **spec)),
                family=family, training_weights=spec, calibrator=fit_platt(probability, truth[:, j]))
            report["classification"][task]["selected_family"] = family
    calibration_studies, changed_calibrators = {}, set()
    calibration_weights = None
    if recalibrate:
        calibration_weights = {"groups": groups.loc[index], "policies": ["pooled"] * 3}
        for task in ("breakeven", "blockbuster"):
            j = tasks.index(task)
            weights, study = catalog_calibration_study(scores, truth, folds, groups.loc[index], j, calibration_weights)
            calibration_weights["policies"][j] = study["selected"]
            calibration_studies[task] = study
            print("CATALOG CALIBRATION", task, study["selected"],
                  {name: row["mean_forward_target_brier"] for name, row in study["strategies"].items()}, flush=True)
            if study["selected"] != "pooled":
                changed_calibrators.add(task)
                bundle["roi_models"][task]["calibrator"] = fit_platt(scores[:, j], truth[:, j], sample_weight=weights)
                bundle["roi_models"][task]["calibration_policy"] = study["selected"]
    studies = {}
    for task in ("breakeven", "blockbuster"):
        j = tasks.index(task)
        studies[task] = catalog_threshold_study(scores, truth, folds, labels[task], meta, groups, j, original_policies[task], calibration_weights)
        print("CATALOG DECISION SELECTED", task, studies[task]["selected_policy"], studies[task]["mean_forward_target_f1"], flush=True)
    calibrated = ordered_probabilities(np.column_stack([
        calibrated_probability(bundle["roi_models"][task]["calibrator"], scores[:, j]) for j, task in enumerate(tasks)]))
    for task, study in studies.items():
        j, policy = tasks.index(task), study["selected_policy"]
        record = bundle["roi_models"][task]
        if policy == "source_policy" and selected_models.get(task) is None and task not in changed_calibrators:
            continue
        effective = original_policies[task] if policy == "source_policy" else policy
        group_source = groups if effective == "catalog_maximin" else meta.cohort
        cutoff = select_catalog_threshold(truth[:, j], calibrated[:, j], effective, groups.loc[index],
                                          cohort_prior_scenarios(labels[task], group_source))
        record.update(threshold=cutoff, threshold_policy=effective)
        record.pop("threshold_rule", None)
        study["final_threshold"] = cutoff
    candidate = object.__new__(BoxOfficePredictor)
    candidate.bundle, candidate.bundle_path = bundle, Path(bundle_path)
    candidate._validate_bundle()
    valid_features = source.feature_builder.transform(valid_raw)
    predicted, original = candidate.predict(valid_features), source.predict(valid_features)
    frozen_fields = ("revenue_usd", "predicted_log_revenue", "revenue_usd_p10", "revenue_usd_p90")
    if not any(selected_models.values()) and not changed_calibrators:
        frozen_fields += ("prob_breakeven", "prob_high_roi", "prob_blockbuster")
    for field in frozen_fields:
        np.testing.assert_array_equal(predicted[field], original[field])
    passes, nonworse, brier_nonworse = [], [], []
    for (task, cutoff), field in zip(ROI_TASKS.items(), ("prob_breakeven", "prob_high_roi", "prob_blockbuster")):
        actual = (valid_y.to_numpy() >= np.log1p((1 + cutoff) * np.expm1(valid_features.budget_log1p))).astype(int)
        result = classification_metrics(actual, predicted[field], apply_decision_rule(bundle["roi_models"][task], valid_features))
        record = report["classification"][task]
        record["deployed_validation"] = result
        record["acceptance"] = {name: all(result[key] is not None and base[key] is not None and result[key] > base[key]
                                          for key in ("pr_auc_average_precision", "roc_auc", "f1"))
                                for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
        passes.append(all(record["acceptance"].values()))
        nonworse.append(result["f1"] >= previous["classification"][task]["deployed_validation"]["f1"])
        brier_nonworse.append(result["brier"] <= previous["classification"][task]["deployed_validation"]["brier"] + 1e-12)
    report["acceptance"] = {"regression": previous["acceptance"]["regression"], "classification_all_thresholds": all(passes),
                            "performance_passed": all(previous["acceptance"]["regression"].values()) and all(passes)}
    report["acceptance_comparisons"] = acceptance_comparisons(report)
    checks = {row["name"]: row["passed"] for row in report["acceptance_comparisons"]["checks"]}
    lost = [row["name"] for row in acceptance_comparisons(previous)["checks"] if row["passed"] and not checks[row["name"]]]
    report["catalog_decision_study"] = {"source_bundle_sha256": sha256(Path(bundle_path)), "tasks": studies,
        "grouping": "Unique Gold movie_key + normalized title + release year, catalog_source starts with tmdb; no financial-label changes.",
        "train_catalog_groups": groups.value_counts().to_dict(), "oof_catalog_groups": groups.loc[index].value_counts().to_dict(),
        "p03_cohort_is_not_catalog_source": True, "regression_outputs_exactly_unchanged": True,
        "probabilities_exactly_unchanged": not any(selected_models.values()) and not changed_calibrators,
        "catalog_retraining": training_studies, "calibration_studies": calibration_studies,
        "selection": "Forward train F1 on verified TMDB-supported catalog; no validation selection.",
        "lost_previously_passed_checks": lost, "all_validation_f1_nonworse": all(nonworse),
        "all_validation_brier_nonworse": all(brier_nonworse),
        "validation_metric_preservation": classification_preservation(report, previous),
        "safe_to_replace_source": not lost and classification_preservation(report, previous)["all_primary_metrics_nonworse"],
        "test_loaded": False}
    report["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    report["limitations"].append("P03 cohort and Gold catalog coverage are distinct; verified TMDB-supported catalog is a metadata-domain proxy, not proof of availability before release. Validation repeatedly inspected.")
    bundle["report"] = report
    bundle["model_version"] = "p04-catalog-decisions-" + report["created_at_utc"]
    output.mkdir(parents=True)
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("CATALOG DECISION SAFETY", json.dumps(report["catalog_decision_study"] | {"tasks": list(studies)}), flush=True)
    print("ACCEPTANCE", json.dumps(report["acceptance"]), flush=True)
    return bundle, report



# Huấn luyện hồ sơ mô hình GBDT gọn nhẹ chuyên dụng cho đầu vào nhập tay thiếu metadata bằng ba góc
# nhìn (complete, basic, minimal) trên tập train.
def train_sparse_input_profile(output_dir, *, reference=None):
    """Select a small GBDT profile for manual inputs; no validation labels used for selection.

    Three metadata views of each TRAIN movie simulate complete/basic/minimal
    input. They are weighted equally, not treated as independent new films.
    The published full-feature model is never overwritten by this experiment.
    """
    from copy import deepcopy
    from sklearn.compose import ColumnTransformer
    from lightgbm import LGBMRegressor, LGBMClassifier
    from catboost import CatBoostClassifier
    from threadpoolctl import threadpool_limits
    from . import config
    from .experiments import load_retrospective_study_data
    from .predictor import BoxOfficePredictor
    output = Path(output_dir)
    if output.exists():
        raise FileExistsError(f"Choose a new sparse-profile output directory: {output}")
    output.mkdir(parents=True)
    reference = BoxOfficePredictor() if reference is None else reference
    raw, y, _, meta, raw_v, y_v, _, meta_v, _, context = load_retrospective_study_data(enriched=True)
    builder = PreReleaseFeatureBuilder(**context["parameters"]).fit(raw, y)

    # Tạo ba phiên bản đặc trưng (đầy đủ, cơ bản, tối giản) cho cùng một tập phim để mô phỏng kịch
    # bản người dùng nhập thiếu thông tin.
    def views(records):
        basic = pd.DataFrame({"year": records.year, "budget_usd": records.budget,
                              "release_month": records.release_month, "runtime_minutes": records.runtime_minutes,
                              "genre": records.primary_genre_tmdb}, index=records.index)
        minimal = basic.drop(columns="runtime_minutes")
        return [builder.transform(records), builder.transform(basic), builder.transform(minimal)]

    train_views, valid_views = views(raw), views(raw_v)
    # Credits, identity histories and coverage proxies are intentionally excluded.
    core = [name for name in train_views[0] if name in {
        "budget_log1p", "runtime_minutes", "release_month_sin", "release_month_cos",
        "is_summer_release", "is_holiday_release", "budget_real_log1p", "cpi_deflator_log",
        "release_decade_trend", "is_us_production", "is_english_primary", "is_major_studio"
    } or name.startswith(("genre_", "primary_genre_", "mpaa_"))]

    # Tạo ColumnTransformer điền trung vị cho tập cột cốt lõi của hồ sơ đầu vào thưa.
    def preprocessing():
        return ColumnTransformer([("core", create_imputer(keep_empty=True), core)],
                                 verbose_feature_names_out=False).set_output(transform="pandas")

    folds = []
    for stop, start, end in config.FOLD_PERIODS:
        fit, check = meta.year.le(stop), meta.year.between(start, end)
        augmented = pd.concat([view.loc[fit] for view in train_views])
        check_views = pd.concat([view.loc[check] for view in train_views[1:]])
        processor = preprocessing().fit(augmented)
        folds.append({"fit_index": raw.index[fit], "check_index": np.tile(raw.index[check], 2),
                      "Xfit": processor.transform(augmented), "Xcheck": processor.transform(check_views),
                      "yfit": np.tile(y.loc[fit].to_numpy(), 3), "ycheck": np.tile(y.loc[check].to_numpy(), 2),
                      "start": start, "end": end})
    actual = np.concatenate([fold["ycheck"] for fold in folds])
    oof_keys = np.concatenate([fold["check_index"] for fold in folds])
    candidates, studies = {}, []
    with threadpool_limits(limits=1):
        for slope in (.75, 1.0):
            for leaves in (7, 15):
                model = BudgetResidualRegressor(LGBMRegressor(
                    objective="huber", alpha=.9, n_estimators=180, learning_rate=.035,
                    num_leaves=leaves, min_child_samples=40, reg_lambda=10.,
                    verbosity=-1, n_jobs=1, random_state=42), budget_slope=slope)
                prediction = np.concatenate([clone(model).fit(f["Xfit"], f["yfit"]).predict(f["Xcheck"]) for f in folds])
                key = f"huber_slope{slope}_leaves{leaves}"
                score = regression_metrics(actual, prediction)
                studies.append({"name": key, **score})
                candidates[key] = (model, prediction)
                print("SPARSE OOF", key, json.dumps(score), flush=True)
        winner = min(studies, key=lambda row: (row["rmse_log"], row["mdape_pct"]))["name"]
        estimator, oof = candidates[winner]
        # Monetary correction chosen with TRAIN OOF only; validation is not a selector.
        raw_factor = float(np.mean(np.exp(actual - oof)))
        smear_study = [{"power": power, "factor": raw_factor ** power,
                        **regression_metrics(actual, oof + power * np.log(raw_factor))}
                       for power in (0., .25, .5, 1.)]
        smear_choice = min(smear_study, key=lambda row: (row["mae_usd"], row["rmse_log"]))
        processor = preprocessing().fit(pd.concat(train_views))
        matrices = [processor.transform(view) for view in train_views]
        augmented = pd.concat(matrices)
        augmented_y = np.tile(y.to_numpy(), 3)
        fitted = clone(estimator).fit(augmented, augmented_y)
        quantiles, quantile_oof = {}, {}
        for alpha in (.1, .9):
            q = LGBMRegressor(objective="quantile", alpha=alpha, n_estimators=180,
                              learning_rate=.035, num_leaves=7, min_child_samples=40,
                              reg_lambda=10., verbosity=-1, n_jobs=1, random_state=42)
            quantile_oof[alpha] = np.concatenate([clone(q).fit(f["Xfit"], f["yfit"]).predict(f["Xcheck"]) for f in folds])
            quantiles[alpha] = clone(q).fit(augmented, augmented_y)
        low, high = quantile_oof[.1], quantile_oof[.9]
        correction = max(0., float(np.quantile(np.maximum(np.minimum(low, high) - actual,
                                                          actual - np.maximum(low, high)), .8, method="higher")))
        roi_models, classification_studies = {}, {}
        for task, cutoff in ROI_TASKS.items():
            labels = pd.Series((y.to_numpy() >= np.log1p((1 + cutoff) * raw.budget)).astype(int), index=raw.index)
            oof_labels = labels.loc[oof_keys].to_numpy()
            options = {
                "lightgbm": LGBMClassifier(n_estimators=160, learning_rate=.035, num_leaves=7,
                    min_child_samples=40, reg_lambda=10., verbosity=-1, n_jobs=1, random_state=42),
                "catboost": CatBoostClassifier(iterations=250, learning_rate=.035, depth=3,
                    l2_leaf_reg=10., verbose=False, allow_writing_files=False, thread_count=1, random_seed=42),
            }
            choices = {}
            for family, classifier in options.items():
                probabilities = np.concatenate([
                    clone(classifier).fit(f["Xfit"], np.tile(labels.loc[f["fit_index"]].to_numpy(), 3))
                    .predict_proba(f["Xcheck"])[:, 1] for f in folds])
                choices[family] = probabilities
            family = max(choices, key=lambda name: average_precision_score(oof_labels, choices[name]))
            calibrator = fit_platt(choices[family], oof_labels)
            threshold = select_f1_threshold(oof_labels, calibrated_probability(calibrator, choices[family]))
            classifier = clone(options[family]).fit(augmented, np.tile(labels.to_numpy(), 3))
            roi_models[task] = {"model": classifier, "calibrator": calibrator, "threshold": threshold,
                                "family": family, "roi_cutoff": cutoff, "threshold_policy": "train_oof_f1"}
            classification_studies[task] = {"selected": family,
                "train_oof_ap": {name: float(average_precision_score(oof_labels, proba)) for name, proba in choices.items()},
                "threshold": threshold}
            print("SPARSE CLASS", task, family, flush=True)
    bundle = deepcopy(reference.bundle)
    bundle.pop("sparse_input_model", None)
    bundle.pop("blockbuster_refinement", None)
    from . import data_checks
    from .delivery import sha256
    bundle["data"] = {
        "train_end_year": config.TRAIN_END_YEAR,
        "validation_end_year": config.VALIDATION_END_YEAR,
        "test_end_year": config.TEST_END_YEAR,
        "fold_periods": config.FOLD_PERIODS,
        "training_movie_keys": data_checks.training_key_evidence(meta.movie_key),
        "counts": {"train": len(raw), "validation": len(raw_v)},
        "p03_analysis": {"sha256": sha256(config.P03_PATH)},
        "p02_candidate_features": {"sha256": sha256(config.P02_RUN / "features/p04_candidate_features.parquet")},
        "test_used_for_training_or_this_evaluation": False,
    }
    bundle.update(feature_builder=builder, preprocessor=processor,
                  model_version=reference.bundle["model_version"] + "/sparse-input-v1",
                  transformed_feature_names=list(augmented), explanation_background=augmented.iloc[:32].copy(),
                  feature_columns=list(train_views[0]), roi_models=roi_models,
                  intervals={"lower_model": quantiles[.1], "upper_model": quantiles[.9], "correction_log": correction})
    bundle["revenue"] = {"model": fitted, "tree_model": fitted.estimator_, "family": "lightgbm",
                         "target": "log1p(revenue)", "tree_target": f"log1p(revenue) - {fitted.budget_slope} * log1p(budget)",
                         "budget_slope": fitted.budget_slope, "smearing_factor": smear_choice["factor"]}
    candidate = BoxOfficePredictor.__new__(BoxOfficePredictor)
    candidate.bundle = bundle
    candidate._validate_bundle()
    validation = {}
    for name, features in zip(("complete", "basic", "minimal"), valid_views):
        predicted = candidate.predict(features)
        baseline = reference.predict(features)
        measured = {"candidate": regression_metrics(y_v, predicted.revenue_log1p),
                    "reference": regression_metrics(y_v, baseline.revenue_log1p), "classification": {}, "reference_classification": {}}
        for task, cutoff in ROI_TASKS.items():
            truth = (y_v.to_numpy() >= np.log1p((1 + cutoff) * raw_v.budget)).astype(int)
            column = {"breakeven": "prob_breakeven", "high_roi": "high_roi_score", "blockbuster": "prob_blockbuster"}[task]
            measured["classification"][task] = classification_metrics(truth, predicted[column], roi_models[task]["threshold"])
            measured["reference_classification"][task] = classification_metrics(
                truth, baseline[column], reference.bundle["roi_models"][task]["threshold"])
        validation[name] = measured
        print("SPARSE VALIDATION", name, json.dumps(measured), flush=True)
    report = {"scope": "Separate manual-input profile; full-feature model is preserved.",
              "training_movies": len(raw), "validation_movies": len(raw_v),
              "unique_oof_movies": int(len(np.unique(oof_keys))), "oof_input_views_per_movie": 2,
              "training_views_per_movie": 3, "core_features": core, "selection": "minimum train forward OOF RMSElog",
              "regression_study": studies, "selected": winner, "smearing_study": smear_study,
              "smearing": smear_choice, "classification_study": classification_studies,
              "validation": validation, "source_metadata_audit": context["provenance"],
              "test_evaluated": False, "validation_used_for_training_or_hyperparameter_selection": False,
              "limitations": ["Validation previously inspected; no new independent evaluation.",
                              "All metadata variants of a film remain in its own temporal fold.",
                              "Money calibration and thresholds use the same train OOF used for development."]}
    report["input_source_sha256"] = sparse_input_source_fingerprints()
    joblib.dump(bundle, output / "training_plan.joblib", compress=3)
    (output / "model_selection.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return bundle, report



# Tính mã băm SHA-256 của toàn bộ tệp nguồn dữ liệu phục vụ khóa cache cho hồ sơ đầu vào thưa.
def sparse_input_source_fingerprints():
    from . import config
    from .delivery import sha256
    config.resolve_inputs()
    paths = [config.P03_PATH, config.P02_RUN / "features/p04_candidate_features.parquet",
             config.INPUT_ROOT / "src/03_eda_analytics/config.py",
             config.INPUT_ROOT / "docs/04_p04/release_date_evidence.csv"]
    paths += list((config.INPUT_ROOT / "data/03_gold").glob("*.parquet"))
    return {(str(path.relative_to(config.INPUT_ROOT)) if path.is_relative_to(config.INPUT_ROOT)
             else "external/" + path.name): sha256(path) for path in paths if path.is_file()}


# Gắn hồ sơ đầu vào thưa đã qua kiểm định vào bản sao bundle đầy đủ mà không thay đổi trọng số mô
# hình chính.
def attach_sparse_input_profile(profile_path, output_path):
    """Keep full-model weights and add a separately validated manual-input bundle."""
    from copy import deepcopy
    from .predictor import BoxOfficePredictor
    from .delivery import _release_bundle
    profile_path, output_path = Path(profile_path), Path(output_path)
    if output_path.exists():
        raise FileExistsError(f"Choose a new output bundle: {output_path}")
    profile = BoxOfficePredictor(profile_path)
    report = json.loads(profile_path.with_name("model_selection.json").read_text(encoding="utf-8"))
    reference = BoxOfficePredictor()
    if profile.bundle["data"]["training_movie_keys"] != reference.bundle["data"]["training_movie_keys"]:
        raise ValueError("Sparse profile and full model have different training movie keys.")
    if report.get("input_source_sha256") != sparse_input_source_fingerprints():
        raise ValueError("Sparse profile source fingerprint changed; train the profile again.")
    validate_sparse_profile_report(report)
    # This is a development release gate on repeatedly viewed validation, not a new independent test.
    bundle = deepcopy(reference.bundle)
    bundle["sparse_input_model"] = _release_bundle(profile.bundle)
    bundle["report"] = reference.bundle.get("report", {})
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, output_path, compress=3)
    print("ATTACHED SPARSE INPUT PROFILE", output_path, flush=True)
    return bundle



# Kiểm tra cổng chất lượng xác nhận hồ sơ đầu vào thưa cải thiện đồng thời RMSE log, MAE USD và
# MdAPE trên cả kịch bản basic và minimal.
def validate_sparse_profile_report(report):
    """Development gate for manual revenue; not a claim that every ROI metric improves."""
    for name in ("basic", "minimal"):
        metrics = report["validation"][name]
        if any(not np.isfinite(metrics["candidate"][key])
               or metrics["candidate"][key] >= metrics["reference"][key]
               for key in ("rmse_log", "mae_usd", "mdape_pct")):
            raise ValueError("Sparse profile does not improve protected manual revenue metrics; no automatic release.")


# Tái sử dụng hoặc huấn luyện mới hồ sơ đầu vào thưa có bộ nhớ đệm xác minh SHA-256 gắn với nguồn dữ
# liệu, khóa train và mã nguồn.
def ensure_sparse_input_profile(reference, cache_directory):
    """Checksum-verified cache tied to input files, training keys and profile code."""
    import hashlib
    import tempfile
    from .delivery import sha256
    source = sparse_input_source_fingerprints()
    code = {name: sha256(Path(__file__).parent / name)
            for name in ("models.py", "preprocessing.py", "data.py", "predictor.py")}
    evidence = {"sources": source, "code": code,
                "training_keys": reference.bundle["data"]["training_movie_keys"]}
    key = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    cache = Path(cache_directory)
    cache.mkdir(parents=True, exist_ok=True)
    manifest_path = cache / "sparse_profile_cache.json"
    if manifest_path.is_file():
        cached = json.loads(manifest_path.read_text(encoding="utf-8"))
        model_path = cache / cached["relative_model_path"]
        if (model_path.resolve().is_relative_to(cache.resolve()) and cached.get("key") == key
                and model_path.is_file() and sha256(model_path) == cached.get("sha256")):
            report = json.loads(model_path.with_name("model_selection.json").read_text(encoding="utf-8"))
            validate_sparse_profile_report(report)
            return joblib.load(model_path), report
    # Train in a fresh child directory; interrupted runs cannot be mistaken for a complete cache.
    stage = Path(tempfile.mkdtemp(prefix="sparse-", dir=cache)) / "profile"
    bundle, report = train_sparse_input_profile(stage, reference=reference)
    validate_sparse_profile_report(report)
    model_path = stage / "training_plan.joblib"
    manifest_path.write_text(json.dumps({"key": key, "sha256": sha256(model_path),
        "relative_model_path": str(model_path.relative_to(cache))}, indent=2)+"\n", encoding="utf-8")
    return bundle, report


if __name__ == "__main__":
    main()
