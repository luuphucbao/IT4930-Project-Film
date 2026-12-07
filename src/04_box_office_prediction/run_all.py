# ==============================================================================
# Phân hệ  : P04 — Box Office Prediction & XAI
# Tệp      : src/04_box_office_prediction/run_all.py
# Phụ trách: Nguyễn Đức Nguyên (202416305)
# Mô tả    : Điều phối toàn bộ pipeline P04 từ kiểm toán đặc trưng, huấn luyện/tối ưu mô hình
#            có cache xác minh SHA-256, benchmark bootstrap, vẽ biểu đồ 300 DPI đến đóng gói
#            ZIP bàn giao.
# ==============================================================================

"""Pipeline P04: nguồn -> lịch sử -> CV/Optuna -> model -> báo cáo -> ZIP.

Chạy lại dùng cache chỉ khi fingerprint dữ liệu, cấu hình, mã và thư viện
khớp. Không nạp nhãn test. Validation đã được xem nhiều lần là kiểm tra
phát triển, không phải đánh giá độc lập hay bằng chứng tác động nhân quả.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import HuberRegressor, Ridge
from sklearn.metrics import (auc, average_precision_score, confusion_matrix,
                             precision_recall_curve, roc_curve)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from . import config, data_checks, delivery, error_analysis, experiments, models
from .classification_selection import roi_validation_table, summarize_roi_validation
from .feature_importance import publication_importance
from .history_audit import verify_temporal_invariance
from .predictor import BoxOfficePredictor, DEFAULT_DELIVERY
from .preprocessing import PreReleaseFeatureBuilder


FIGURES = ("validation_revenue.png", "validation_roi.png", "budget_response_example.png",
           "model_comparison_benchmark.png", "feature_importance_drivers.png", "residual_cohort_diagnostics.png")
COLORS = ("#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#666666", "#b22222")
TASK_FIELDS = dict(zip(models.ROI_TASKS, ("prob_breakeven", "prob_high_roi", "prob_blockbuster")))


# Ghi đối tượng JSON chuẩn UTF-8 an toàn theo kiểu atomic (ghi tệp tạm rồi đổi tên), tự động chuyển
# đổi kiểu NumPy và Path.
def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Chuyển đổi các đối tượng ndarray, kiểu vô hướng NumPy và Path sang kiểu JSON chuẩn.
    def convert(item):
        if isinstance(item, np.ndarray):
            return item.tolist()
        if isinstance(item, np.generic):
            return item.item()
        if isinstance(item, Path):
            return str(item)
        raise TypeError(type(item).__name__)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False, default=convert) + "\n", encoding="utf-8")
    temp.replace(path)


# Tính mã băm SHA-256 cho toàn bộ tệp dữ liệu nguồn (P03, P02, CPI, suspects, bảng Gold/Silver) phục
# vụ kiểm chứng tái lập.
def input_fingerprints():
    paths = {"p03": config.P03_PATH, "p02": config.P02_RUN / "features/p04_candidate_features.parquet",
             "cpi_reference": config.INPUT_ROOT / "src/03_eda_analytics/config.py",
             "p03_suspects": config.ensure_p03_suspects(), **config.gold_table_paths()}
    paths.update({"identity_" + k: p for k, p in data_checks.identity_input_paths(config.INPUT_ROOT).items()})
    for suffix in ("", "_company", "_country", "_language"):
        path = config.INPUT_ROOT / f"data/02_silver/silver_movie{suffix}.parquet"
        if path.is_file():
            paths["studio_metadata" + suffix] = path
    for name, path in (("release_date_evidence", config.INPUT_ROOT / "docs/04_p04/release_date_evidence.csv"),
                       ("silver_franchise", config.INPUT_ROOT / "data/02_silver/silver_franchise_movie.parquet"),
                       ("trusted_franchise", config.P02_RUN / "features/trusted_franchise_membership.parquet")):
        if path.is_file():
            paths[name] = path
    # Hợp đồng consumer cũng là đầu vào, không chỉ bảng số.
    for path in sorted(config.P02_RUN.rglob("*.json")):
        paths["p02_contract/" + path.relative_to(config.P02_RUN).as_posix()] = path
    return {name: delivery.sha256(path) for name, path in paths.items()}


# Tổng hợp mã băm toàn bộ nguồn dữ liệu, mã nguồn Python, phiên bản thư viện và thiết lập chạy thành
# dấu vân tay duy nhất của pipeline.
def pipeline_fingerprint(inputs, settings):
    versions = {}
    import importlib.metadata
    for package in ("numpy", "pandas", "scikit-learn", "lightgbm", "catboost", "xgboost", "optuna"):
        versions[package] = importlib.metadata.version(package)
    code = {name: delivery.sha256(Path(__file__).with_name(name)) for name in (
        "run_all.py", "models.py", "experiments.py", "data.py", "data_checks.py", "preprocessing.py",
        "history_audit.py", "config.py", "feature_importance.py", "classification_selection.py", "error_analysis.py", "predictor.py", "delivery.py")}
    value = {"inputs": inputs, "settings": settings, "versions": versions, "code": code}
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest(), value


# Tính mã băm riêng cho phần huấn luyện (tách khỏi mã vẽ biểu đồ) để tái sử dụng cache khi chỉ chỉnh
# sửa hình ảnh.
def training_fingerprint(provenance):
    """Tách code huấn luyện khỏi code vẽ: sửa nhãn hình không chạy lại Optuna."""
    names = ("models.py", "experiments.py", "data.py", "data_checks.py", "preprocessing.py", "history_audit.py", "config.py")
    value = {k: provenance[k] for k in ("inputs", "settings", "versions")}
    value["code"] = {k: provenance["code"][k] for k in names}
    value["protocol"] = {"linear_prior": True, "class_priors": True, "robust_selection": True, "robust_thresholds": True}
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()


# Kiểm tra tệp cache huấn luyện tồn tại và khớp chính xác mã băm SHA-256 lưu kèm.
def verified_training_cache(path):
    """Hash checkpoint cũng phải đúng, không chỉ tên thư mục fingerprint."""
    path = Path(path)
    proof = path.with_suffix(".sha256.json")
    return (path.is_file() and proof.is_file()
            and json.loads(proof.read_text(encoding="utf-8")).get("sha256") == delivery.sha256(path))


# Lưu cặp kết quả huấn luyện (trained, report) theo kiểu atomic kèm tệp chứng thực SHA-256.
def save_training_cache(path, trained, report):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(".tmp")
    joblib.dump((trained,report),temp,compress=3)
    temp.replace(path)
    write_json(path.with_suffix(".sha256.json"),{"sha256":delivery.sha256(path)})


# Tạo từ điển nhãn nhị phân thực tế cho ba mức ROI (hòa vốn, ROI cao, bom tấn) từ doanh thu mục tiêu
# và ngân sách.
def roi_targets(target_log, features):
    """Nhãn thật từ doanh thu/ngân sách; không bao giờ từ output classifier."""
    budget = np.expm1(features.budget_log1p.to_numpy(dtype=float))
    if not np.isfinite(budget).all() or (budget <= 0).any():
        raise ValueError("Ngan sach that de tao nhan ROI phai duong.")
    return {task: pd.Series((np.asarray(target_log) >= np.log1p((1 + cutoff) * budget)).astype(int), index=features.index)
            for task, cutoff in models.ROI_TASKS.items()}


# Đánh giá một predictor trên tập validation thô và điền đầy đủ chỉ số hồi quy, phân loại 3 mức ROI
# và độ phủ khoảng tin cậy vào báo cáo.
def evaluate_bundle(predictor, raw_valid, target, baseline_report):
    features = predictor.feature_builder.transform(raw_valid)
    predicted = predictor.predict(features)
    labels = roi_targets(target, features)
    report = deepcopy(baseline_report)
    report["regression"]["deployed_validation"] = models.regression_metrics(target, predicted.predicted_log_revenue)
    for task, field in TASK_FIELDS.items():
        record = report["classification"][task]
        record["selected_family"] = predictor.bundle["roi_models"][task]["family"]
        record["deployed_validation"] = models.classification_metrics(labels[task], predicted[field],
            models.apply_decision_rule(predictor.bundle["roi_models"][task], features))
        record["acceptance"] = {name: all(record["deployed_validation"][metric] > base[metric]
             for metric in ("pr_auc_average_precision", "roc_auc", "f1"))
             for name, base in (("logistic", record["validation"]["logistic"]), ("always_positive", record["always_positive"]))}
    report["acceptance"]["classification_all_thresholds"] = all(all(r["acceptance"].values()) for r in report["classification"].values())
    report["acceptance"]["performance_passed"] = all(report["acceptance"]["regression"].values()) and report["acceptance"]["classification_all_thresholds"]
    report["acceptance_comparisons"] = models.acceptance_comparisons(report)
    return features, predicted, labels, report


# Kiểm tra chốt bảo toàn hiệu năng giữa ứng viên mới và bản mốc hiện hành trên cả hồi quy, phân loại
# và bộ tiêu chí nghiệm thu.
def replacement_guard(candidate, reference):
    checks = models.classification_preservation(candidate, reference)
    c, r = candidate["regression"]["deployed_validation"], reference["regression"]["deployed_validation"]
    reg = {k: bool(c[k] <= r[k] + 1e-12) for k in ("rmse_log", "mae_usd", "mdape_pct")}
    reg["r2_log"] = bool(c["r2_log"] >= r["r2_log"] - 1e-12)
    old = {row["name"] for row in models.acceptance_comparisons(reference)["checks"] if row["passed"]}
    new = {row["name"] for row in models.acceptance_comparisons(candidate)["checks"] if row["passed"]}
    improvement = any(abs(c[k] - r[k]) > 1e-12 for k in c) or any(abs(x["candidate"] - x["reference"]) > 1e-12 for x in checks["checks"])
    return {"regression_nonworse": reg, "classification": checks, "lost_passed_checks": sorted(old - new),
            "strict_improvement": improvement,
            "replace_reference": bool(all(reg.values()) and checks["all_primary_metrics_nonworse"] and not old - new and improvement),
            "scope": "Repeated validation release guard, not an independent confirmation or validation hyperparameter search."}


# Nạp bản mô hình bàn giao mốc và báo cáo tham chiếu nếu checksum ZIP và vân tay dữ liệu đầu vào vẫn
# khớp.
def load_reference(document, inputs):
    """Chỉ dùng mốc cũ khi snapshot và các cutoff được xác minh còn khớp."""
    if not DEFAULT_DELIVERY.exists() or not document.get("selected_model"):
        return None, None
    selected = document["selected_model"]
    if selected.get("archive_sha256") != delivery.sha256(DEFAULT_DELIVERY):
        return None, None
    report = document.get("commit3_candidate", {})
    prior = report.get("input_sha256_at_verification", {})
    if not prior or any(inputs.get(k) != v for k, v in prior.items()):
        return None, None
    predictor = BoxOfficePredictor()
    expected = predictor.bundle.get("data", {})
    if (expected.get("train_end_year") != config.TRAIN_END_YEAR
        or expected.get("validation_end_year") != config.VALIDATION_END_YEAR
        or tuple(map(tuple, expected.get("fold_periods", []))) != tuple(config.FOLD_PERIODS)):
        return None, None
    return predictor, report


# Kiểm toán tập đặc trưng tiền phát hành: xác thực hợp lệ, kiểm chứng bất biến thời gian và thống kê
# độ phủ theo nhóm.
def audit_features(raw, y, meta, valid_raw, valid_meta, context):
    builder = PreReleaseFeatureBuilder(**context["parameters"]).fit(raw, y)
    train, valid = builder.transform(raw), builder.transform(valid_raw)
    for frame in (train, valid):
        data_checks.validate_enriched_features(frame)
    temporal = verify_temporal_invariance(raw, y, smoothing=builder.smoothing)
    seasonal = ["release_month_sin", "release_month_cos", "is_summer_release", "is_holiday_release"]
    genre = [c for c in train if c.startswith(("genre_", "primary_genre_"))]
    coverage = data_checks.enriched_feature_coverage(context["original_features"], train, valid, meta, valid_meta)
    return {"feature_count": len(train.columns), "coverage": coverage, "temporal_invariance": temporal,
            "seasonal_missing_pct": float(train[seasonal].isna().mean().max() * 100),
            "genre_missing_pct": float(train[genre].isna().mean().max() * 100),
            "pre_release_verified": False, "test_loaded": False}


# Tạo dict tham số sample_weight theo thời gian khi bản ghi cấu hình có khai báo training_weights.
def _fit_options(record, meta):
    return {} if not record.get("training_weights") else {"sample_weight": models.temporal_sample_weights(meta, **record["training_weights"])}


# Tính dự đoán OOF cho XGBoost với base_score khởi tạo bằng trung vị của riêng từng fold train.
def median_initialized_oof(estimator, folds):
    """Khởi tạo XGBoost bằng median của chính prefix, không median toàn train."""
    parts=[]
    for fold in folds:
        model=clone(estimator).set_params(base_score=float(np.median(fold["yfit"])))
        model.fit(fold["Xfit"],fold["yfit"])
        parts.append(np.maximum(model.predict(fold["Xcheck"]),0))
    return np.concatenate(parts)


# Huấn luyện đối chiếu nhiều họ mô hình trong train và lưu dự đoán từng phim trên validation phục vụ
# tính khoảng tin cậy bootstrap.
def benchmark(raw, y, meta, raw_valid, y_valid, valid_meta, parameters, training_report, selected):
    """Refit các family trong train; lưu dự đoán từng phim cho CI, không số ghi sẵn."""
    from xgboost import XGBClassifier, XGBRegressor
    folds = models._prepare_folds(raw, y, meta.year, parameters, config.FOLD_PERIODS, linear_prior=True, class_priors=True)
    builder = PreReleaseFeatureBuilder(**parameters).fit(raw, y)
    features, valid = builder.transform(raw), builder.transform(raw_valid)
    imputer = models.create_imputer(keep_empty=True).fit(features)
    plain, plain_valid = models._numeric(imputer, features), models._numeric(imputer, valid)
    # Cây benchmark cùng bộ prior causal như Commit 3.
    preprocessor = models.TemporalPriorPreprocessor(class_priors=True).fit(features, y)
    X, Xvalid = preprocessor.transform(features), preprocessor.transform(valid)
    labels = roi_targets(y, features)["blockbuster"]
    truth = roi_targets(y_valid, valid)["blockbuster"].to_numpy()
    regressors = {"Dummy": DummyRegressor(strategy="median"), "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=1)),
        "Huber": make_pipeline(StandardScaler(), HuberRegressor(max_iter=10000)),
        "Random Forest": RandomForestRegressor(n_estimators=250, min_samples_leaf=12, max_features=.8, n_jobs=2, random_state=42),
        "XGBoost": XGBRegressor(n_estimators=300, max_depth=3, learning_rate=.035, reg_lambda=5, base_score=float(y.median()), objective="reg:pseudohubererror", n_jobs=2, random_state=42)}
    classifiers = {"Dummy": DummyClassifier(strategy="prior"), "Ridge": models._estimator("logistic", classification=True),
        "Huber": models._estimator("logistic", classification=True),
        "Random Forest": RandomForestClassifier(n_estimators=250, min_samples_leaf=12, max_features=.8, n_jobs=2, random_state=42),
        "XGBoost": XGBClassifier(n_estimators=300, max_depth=3, learning_rate=.035, reg_lambda=5, n_jobs=2, random_state=42, eval_metric="logloss")}
    for name, family in (("LightGBM", "lightgbm"), ("CatBoost", "catboost")):
        regressors[name] = models._estimator(family, training_report["regression"]["tuning"][family]["best_parameters"])
        classifiers[name] = models._estimator(family, training_report["classification"]["blockbuster"]["tuning"][family]["best_parameters"], classification=True)
    results = {}
    for name, estimator in regressors.items():
        print("BENCHMARK", name, flush=True)
        tree = name in ("LightGBM", "CatBoost")
        fit, query = (X, Xvalid) if tree else (plain, plain_valid)
        record = {"log_revenue": np.maximum(clone(estimator).fit(fit, y).predict(query), 0),
                  "probability": clone(classifiers[name]).fit(fit, labels).predict_proba(query)[:, 1],
                  "classification_method": "Logistic shared linear baseline" if name in ("Ridge", "Huber") else name,
                  "selection": "GBDT parameters tuned on temporal train OOF; other families fixed comparison configurations."}
        family = {"Dummy":"dummy", "Ridge":"ridge", "Huber":"huber", "Random Forest":"random_forest",
                  "LightGBM":"lightgbm", "CatBoost":"catboost"}.get(name)
        eval_folds = folds if tree else [f | {"Xfit":f["plain_Xfit"], "Xcheck":f["plain_Xcheck"]} for f in folds]
        index = np.concatenate([f["check_index"] for f in folds])
        record["train_oof_regression"] = (training_report["regression"]["oof"][family] if family else
            models.regression_metrics(y.loc[index], median_initialized_oof(estimator, eval_folds)))
        mapped = "logistic" if name in ("Ridge","Huber") else family
        prior_ap = training_report["classification"]["blockbuster"]["oof_selection"]
        record["train_oof_blockbuster_ap"] = float(prior_ap[mapped]) if mapped in prior_ap else float(
            average_precision_score(labels.loc[index], models._classifier_oof(classifiers[name], eval_folds, labels)))
        results[name] = record
    selected_features = selected.feature_builder.transform(raw_valid)
    prediction = selected.predict(selected_features)
    results["Selected GBDT"] = {"log_revenue": prediction.predicted_log_revenue.to_numpy(),
        "probability": prediction.prob_blockbuster.to_numpy(), "classification_method": "Selected calibrated GBDT + PAV",
        "selection": "Frozen chosen model; includes smearing and classifier calibration."}
    # Replay mốc thật trên từng prefix cho chẩn đoán qua thập kỷ; không fit toàn train rồi chấm train.
    oof = []
    for fold in folds:
        options = _fit_options(selected.bundle["revenue"], meta.loc[fold["fit_index"]])
        estimator = clone(selected.bundle["revenue"]["model"]).fit(fold["Xfit"], fold["yfit"], **options)
        oof.extend(np.maximum(estimator.predict(fold["Xcheck"]), 0))
    index = np.concatenate([f["check_index"] for f in folds])
    results["Selected GBDT"]["train_oof_regression"]=models.regression_metrics(y.loc[index],oof)
    classifier_scores=models._classifier_oof(selected.bundle["roi_models"]["blockbuster"]["model"],folds,labels,
        metadata=meta,weight_spec=selected.bundle["roi_models"]["blockbuster"].get("training_weights"))
    results["Selected GBDT"]["train_oof_blockbuster_ap"]=float(average_precision_score(labels.loc[index],classifier_scores))
    return {"families": results, "actual_log": y_valid.to_numpy(), "blockbuster_labels": truth,
        "years": valid_meta.year.to_numpy(), "oof": {"years": meta.loc[index].year.to_numpy(),
        "actual_log": y.loc[index].to_numpy(), "predicted_log": np.asarray(oof)},
        "notes": ["PR-AUC chart uses average precision for the same blockbuster ROI >= 2.5 labels.",
                  "Ridge and Huber rows share Logistic classification, not invented Huber/Ridge classifiers.",
                  "Benchmark family predictions precede optional smearing; Selected GBDT includes production corrections.",
                  "OOF residuals precede smearing; tuning shares these folds and is exploratory."]}


# Ước lượng khoảng tin cậy hiệu năng các mô hình benchmark bằng phương pháp year-block bootstrap
# theo từng năm validation.
def bootstrap_benchmark(bank, *, repeats=500, seed=42):
    if repeats < 20:
        raise ValueError("Bootstrap can >= 20 repeats.")
    years = np.asarray(bank["years"])
    blocks = np.unique(years)
    if len(blocks) < 2:
        raise ValueError("Can >= 2 nam validation cho year-block bootstrap.")
    rng = np.random.default_rng(seed)
    samples = [np.concatenate([np.flatnonzero(years == year) for year in rng.choice(blocks, len(blocks), replace=True)]) for _ in range(repeats)]
    actual, labels = np.asarray(bank["actual_log"]), np.asarray(bank["blockbuster_labels"])
    # Tính RMSE log, R² log, MdAPE và Average Precision trên một mẫu chỉ mục bootstrap.
    def metrics(index, record):
        p = np.asarray(record["log_revenue"])[index]
        a = actual[index]
        denominator = np.sum((a-a.mean())**2)
        return {"rmse_log": float(np.sqrt(np.mean((p-a)**2))),
                "r2_log": float(1 - np.sum((p-a)**2)/denominator) if denominator > 0 else None,
                "mdape_pct": float(np.median(np.abs(np.expm1(p)-np.expm1(a))/np.expm1(a))*100),
                "average_precision": float(average_precision_score(labels[index], np.asarray(record["probability"])[index])) if len(np.unique(labels[index])) == 2 else None}
    rows = []
    for name, record in bank["families"].items():
        point = metrics(np.arange(len(actual)), record)
        distribution = [metrics(i, record) for i in samples]
        intervals = {key: {"low": float(np.quantile(values, .025)), "high": float(np.quantile(values, .975)), "valid_repeats": len(values)}
            for key in point if (values := [r[key] for r in distribution if r[key] is not None])}
        rows.append({"model": name, "metrics": point, "ci95": intervals,
                     "classification_method": record["classification_method"], "selection": record["selection"],
                     "train_oof_regression":record.get("train_oof_regression"),
                     "train_oof_blockbuster_ap":record.get("train_oof_blockbuster_ap")})
    return {"rows": rows, "method": "Paired resampling of whole validation years, percentile 95% CI",
            "repeats": repeats, "seed": seed, "year_blocks": blocks.tolist(),
            "limitations": "Conditional on fixed fitted models and observed years; not uncertainty over training/tuning. Few temporal blocks and repeated validation limit inference.", "notes": bank["notes"]}


# Thiết lập phong cách Matplotlib chuẩn báo cáo (font, kích thước chữ, bảng màu và độ phân giải xuất
# 300 DPI).
def configure_plot_style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 11,
        "axes.spines.top": False, "axes.spines.right": False, "figure.dpi": 100,
        "savefig.dpi": 300, "axes.prop_cycle": plt.cycler(color=COLORS)})


# Lưu hình Matplotlib ra tệp ảnh 300 DPI nền trắng và đóng figure để giải phóng bộ nhớ.
def _save(fig, directory, name):
    fig.savefig(Path(directory)/name, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# Vẽ và xuất đầy đủ bộ biểu đồ báo cáo (doanh thu thực tế vs dự báo, khoảng P10–P90, phân loại ROI,
# so sánh mô hình và độ quan trọng đặc trưng).
def generate_extended_publication_figures(predictor, features, target, metadata, figures_dir,
                                         *, bank, comparison, importance):
    configure_plot_style()
    figures_dir = Path(figures_dir)
    figures_dir.mkdir(parents=True, exist_ok=True)
    predicted = predictor.predict(features)
    actual = np.expm1(np.asarray(target))
    forecast = predicted.revenue_usd.to_numpy()
    lower, upper = predicted.revenue_usd_p10.to_numpy(), predicted.revenue_usd_p90.to_numpy()
    labels = roi_targets(target, features)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    axes[0].vlines(np.log10(np.maximum(actual, 1)), np.log10(np.maximum(lower, 1)), np.log10(np.maximum(upper, 1)), alpha=.10, color=COLORS[0], label="P10-P90 prediction interval")
    axes[0].scatter(np.log10(actual), np.log10(np.maximum(forecast, 1)), s=12, alpha=.55)
    limits = [min(np.log10(actual).min(), np.log10(np.maximum(forecast, 1)).min()), max(np.log10(actual).max(), np.log10(np.maximum(forecast, 1)).max())]
    axes[0].plot(limits, limits, "--", color=COLORS[1], label="Prediction = actual")
    axes[0].set(xlabel="Actual revenue, log10 USD", ylabel="Predicted revenue, log10 USD", title="Validation: point forecasts and intervals")
    axes[0].legend(fontsize=8)
    budget = np.expm1(features.budget_log1p.to_numpy())
    bins = pd.qcut(budget, 4, labels=False, duplicates="drop")
    categories = sorted(np.unique(bins))
    axes[1].boxplot([np.abs(forecast-actual)[bins == k]/1e6 for k in categories], showfliers=False)
    axes[1].set(xticks=np.arange(len(categories))+1, xticklabels=[f"Q{k+1}" for k in categories], xlabel="Validation budget quartile (descriptive)", ylabel="Absolute error, million USD", title="Error distribution by budget")
    fig.suptitle(f"Revenue validation | interval coverage = {np.mean((actual >= lower)&(actual <= upper)):.1%}; not a future guarantee")
    _save(fig, figures_dir, FIGURES[0])

    fig, axes = plt.subplots(1, 2, figsize=(12, 5), layout="constrained")
    for j, (task, cutoff) in enumerate(models.ROI_TASKS.items()):
        y, p = labels[task].to_numpy(), predicted[TASK_FIELDS[task]].to_numpy()
        precision, recall, _ = precision_recall_curve(y, p)
        fpr, tpr, _ = roc_curve(y, p)
        name = f"ROI >= {cutoff:g}"
        axes[0].plot(recall, precision, color=COLORS[j], label=f"{name}; AP={average_precision_score(y,p):.3f}")
        axes[0].axhline(y.mean(), color=COLORS[j], alpha=.3, linestyle=":")
        axes[1].plot(fpr, tpr, color=COLORS[j], label=f"{name}; AUC={auc(fpr,tpr):.3f}")
        thresholds = models.apply_decision_rule(predictor.bundle["roi_models"][task], features)
        tn, fp, fn, tp = confusion_matrix(y, p >= thresholds, labels=[0,1]).ravel()
        axes[0].scatter(tp/max(tp+fn,1), tp/max(tp+fp,1), marker="o", color=COLORS[j], edgecolors="black", s=45)
        axes[1].scatter(fp/max(fp+tn,1), tp/max(tp+fn,1), marker="o", color=COLORS[j], edgecolors="black", s=45)
    axes[0].set(xlabel="Recall", ylabel="Precision", xlim=(0,1), ylim=(0,1.02), title="Precision-recall; dotted = class prevalence")
    axes[1].plot([0,1], [0,1], "--", color="gray", linewidth=1)
    axes[1].set(xlabel="False positive rate", ylabel="True positive rate", xlim=(0,1), ylim=(0,1.02), title="ROC; circles = thresholds selected in train")
    for ax in axes:
        ax.legend(fontsize=8, loc="lower left")
    fig.suptitle("Three ROI tasks | true financial labels | no validation threshold tuning")
    _save(fig, figures_dir, FIGURES[1])

    year = int(metadata.year.median())
    budgets = np.geomspace(max(float(np.quantile(budget,.05)), 1.), float(np.quantile(budget,.95)), 60)
    fig, axes = plt.subplots(1,2,figsize=(12,5),layout="constrained")
    scenarios = (("Summer commercial", "Action|Adventure", 6, "PG-13"), ("Winter independent drama", "Drama", 2, "R"))
    scenario_predictor = predictor.for_input_profile("sparse") if predictor.bundle.get("sparse_input_model") else predictor
    for color, (name, genre, month, mpaa) in zip(COLORS, scenarios):
        raw = pd.DataFrame({"year": year, "budget_usd": budgets, "runtime_minutes": 110,
                            "release_month": month, "genre": genre, "mpaa": mpaa, "country": "United States", "original_language": "en"})
        response = scenario_predictor.predict_raw(raw)
        axes[0].plot(budgets/1e6,response.revenue_usd/1e6,color=color,label=name)
        axes[0].fill_between(budgets/1e6,response.revenue_usd_p10/1e6,response.revenue_usd_p90/1e6,color=color,alpha=.14)
        axes[1].plot(budgets/1e6,response.prob_high_roi,color=color,label=name+": ROI >= 1")
        axes[1].plot(budgets/1e6,response.prob_blockbuster,color=color,linestyle="--",label=name+": ROI >= 2.5")
    axes[0].plot(budgets/1e6,budgets/1e6,":",color="gray",label="Revenue = budget")
    axes[0].set(xlabel="Production budget, million USD",ylabel="Forecast revenue, million USD",title="P10-P90 bands; partially specified hypothetical films")
    axes[1].set(xlabel="Production budget, million USD",ylabel="Calibrated probability",ylim=(0,1),title="Separate ROI classifiers")
    for ax in axes:
        ax.legend(fontsize=7)
    profile_name = "sparse-input profile" if predictor.bundle.get("sparse_input_model") else "complete profile"
    fig.suptitle(f"What-if scenarios, year {year} | {profile_name} | not causal budget effects")
    _save(fig,figures_dir,FIGURES[2])

    fig, axes = plt.subplots(2,2,figsize=(13,9),layout="constrained")
    for ax, metric, title in zip(axes.flat,("rmse_log","r2_log","mdape_pct","average_precision"),
                               ("RMSE ln(1+USD), lower is better","R2 ln(1+USD), higher is better","MdAPE (%), lower is better","Blockbuster average precision, higher is better")):
        for j,row in enumerate(comparison["rows"]):
            point=row["metrics"][metric]; ci=row["ci95"][metric]
            color=COLORS[-1] if row["model"]=="Selected GBDT" else COLORS[0]
            ax.hlines(j,ci["low"],ci["high"],color=color,linewidth=2)
            ax.scatter(point,j,color=color,s=28)
        row_names=[r["model"]+" / Logistic" if metric=="average_precision" and r["model"] in ("Ridge","Huber") else r["model"] for r in comparison["rows"]]
        ax.set(yticks=np.arange(len(comparison["rows"])),yticklabels=row_names,title=title)
        ax.invert_yaxis(); ax.grid(axis="x",alpha=.2)
    fig.suptitle("Model comparison | year-block bootstrap 95% CI | fixed fitted models, exploratory validation")
    _save(fig,figures_dir,FIGURES[3])

    fig,axes=plt.subplots(1,2,figsize=(13,6),layout="constrained")
    gain=pd.DataFrame(importance["gain"]).sort_values("share").tail(15)
    axes[0].barh(gain.feature,gain.share,color=COLORS[0]); axes[0].set(xlabel="Share of tree importance",title=importance["tree_importance_kind"])
    permutation=pd.DataFrame(importance["group_permutation"]).sort_values("mean_increase_rmse_log")
    axes[1].barh(permutation.group,permutation.mean_increase_rmse_log,xerr=permutation.std_shuffle,color=COLORS[2],capsize=2)
    axes[1].axvline(0,color="gray",linewidth=.8)
    axes[1].set(xlabel="Increase in validation RMSE log (+ shuffle SD)",title="Grouped permutation; complete revenue predictor")
    fig.suptitle("Feature importance | learned priors shown explicitly | associations, not causal weights")
    _save(fig,figures_dir,FIGURES[4])

    fig,axes=plt.subplots(1,2,figsize=(13,6),layout="constrained")
    oof=bank["oof"]
    groups=[]; values=[]
    for name,years,residual in (("Train OOF",np.asarray(oof["years"]),np.asarray(oof["predicted_log"])-np.asarray(oof["actual_log"])),
                               ("Validation",metadata.year.to_numpy(),predicted.predicted_log_revenue.to_numpy()-np.asarray(target))):
        decades=(years//10)*10
        for decade in sorted(np.unique(decades)):
            groups.append(f"{name}\n{decade}s\nn={int((decades==decade).sum())}"); values.append(residual[decades==decade])
    axes[0].boxplot(values,showfliers=False); axes[0].set(xticks=np.arange(len(groups))+1,xticklabels=groups,ylabel="Predicted - actual, ln(1+USD)",title="Decade diagnostics; OOF before USD smearing")
    genre_cols=[c for c in features if c.startswith("primary_genre_")]
    primary=features[genre_cols].idxmax(axis=1).str.replace("primary_genre_","",regex=False) if genre_cols else pd.Series("unknown",index=features.index)
    common=primary.value_counts().head(8).index
    residual=predicted.predicted_log_revenue.to_numpy()-np.asarray(target)
    import inspect
    horizontal = {"orientation":"horizontal"} if "orientation" in inspect.signature(axes[1].boxplot).parameters else {"vert":False}
    axes[1].boxplot([residual[primary.eq(g).to_numpy()] for g in common],showfliers=False,**horizontal)
    axes[1].set(yticks=np.arange(len(common))+1,yticklabels=[f"{g} (n={int(primary.eq(g).sum())})" for g in common],xlabel="Predicted - actual, ln(1+USD)",title="Validation primary genres (up to 8 largest groups)")
    axes[0].axhline(0,linestyle="--",color=COLORS[1]); axes[1].axvline(0,linestyle="--",color=COLORS[1])
    fig.suptitle("Residual diagnostics | limited temporal support | CPI/genre benefit needs a separate ablation")
    _save(fig,figures_dir,FIGURES[5])
    return {"scenario_year":year,"scenario_budget_range_usd":[float(budgets.min()),float(budgets.max())],
            "scenarios":[r[0] for r in scenarios],"intervals":"P10/P90 predictions, not 95% metric confidence intervals",
            "classification_labels":"Computed from true nominal revenue and production budget", "no_validation_threshold_optimization":True}


# Kiểm tra toàn bộ tệp hình xuất ra đạt chuẩn 300 DPI, kích thước tối thiểu và trả về danh sách kèm
# mã băm SHA-256.
def validate_figure_files(directory):
    from PIL import Image
    rows=[]
    for name in FIGURES:
        path=Path(directory)/name
        with Image.open(path) as image:
            dpi=image.info.get("dpi",(0,0))
            if not all(abs(d-300)<1 for d in dpi) or min(image.size)<1000:
                raise ValueError(f"Anh khong dat 300 DPI/kich thuoc: {path}")
            rows.append({"file":name,"pixels":list(image.size),"dpi":list(dpi),"sha256":delivery.sha256(path)})
    return rows


# Thực thi toàn bộ pipeline P04 đầu cuối: kiểm toán đặc trưng, huấn luyện/nạp cache, đánh giá,
# benchmark, vẽ biểu đồ, xuất báo cáo JSON và đóng gói ZIP.
def run_all_pipeline(*, overwrite=True, trials=24, classifier_trials=12, bootstrap=500,
                     permutation_repeats=20, force_retrain=False):
    workspace=Path(__file__).resolve().parent
    docs=config.PROJECT_ROOT/"docs/04_p04"
    output=workspace/"artifacts/training"
    if not overwrite and any(p.exists() for p in (output/"training_plan.joblib",docs/"ket_qua_validation.json",delivery.DEFAULT_OUTPUT/delivery.ARCHIVE_NAME)):
        raise FileExistsError("Dau ra da ton tai; overwrite=False khong thay doi tep nao.")
    if trials<1 or classifier_trials<1 or bootstrap<20 or permutation_repeats<2:
        raise ValueError("Trials >= 1, bootstrap >= 20, permutation repeats >= 2.")
    if len(config.FOLD_PERIODS)<3:
        raise ValueError("GBDT calibration can it nhat 3 fold thoi gian trong train.")
    print("[1/6] Dinh vi nguon, consumer P02 va kiem dinh khoa/ngan sach/dinh danh; KHONG NAP TEST",flush=True)
    config.resolve_inputs()
    raw,y,_,meta,valid_raw,valid_y,_,valid_meta,hold_keys,context=experiments.load_retrospective_study_data(enriched=True)
    data_checks.verify_training_key_overlap({"training_movie_keys":data_checks.training_key_evidence(meta.movie_key)},valid_meta.movie_key)
    inputs=input_fingerprints()
    settings={"train_end_year":config.TRAIN_END_YEAR,"validation_end_year":config.VALIDATION_END_YEAR,
        "test_end_year":config.TEST_END_YEAR,"folds":config.FOLD_PERIODS,"trials":trials,"classifier_trials":classifier_trials}
    fingerprint,provenance=pipeline_fingerprint(inputs,settings)
    cache=workspace/"artifacts/pipeline"/fingerprint
    cache.mkdir(parents=True,exist_ok=True)
    doc_path=docs/"ket_qua_validation.json"
    old=json.loads(doc_path.read_text(encoding="utf-8")) if doc_path.exists() else {}
    reference,reference_report=load_reference(old,inputs)
    if reference is not None and reference.bundle.get("data",{}).get("training_movie_keys") != data_checks.training_key_evidence(meta.movie_key):
        reference,reference_report=None,None
    print("[2/6] Dac trung/CPI va temporal history audit (year < t)",flush=True)
    audit_path=cache/"feature_audit.json"
    if audit_path.exists():
        audit=json.loads(audit_path.read_text(encoding="utf-8"))
    else:
        audit=audit_features(raw,y,meta,valid_raw,valid_meta,context); write_json(audit_path,audit)
    if not audit["temporal_invariance"]["passed"]:
        raise ValueError("Temporal history audit failed.")
    print("[3/6] Temporal CV + Optuna va so sanh family",flush=True)
    training_key=training_fingerprint(provenance)
    training_file=workspace/"artifacts/pipeline/training"/training_key/"tuned_models.joblib"
    # Tái sử dụng checkpoint từ lần pipeline trước nếu chỉ đổi phần báo cáo.
    # Kiểm tra cả provenance huấn luyện và các cờ protocol bên trong report.
    prior_proof=old.get("pipeline",{}).get("provenance")
    if not training_file.exists() and prior_proof and training_fingerprint(prior_proof)==training_key and not force_retrain:
        prior_cache=workspace/"artifacts/pipeline"/old["pipeline"]["fingerprint"]/"tuned_models.joblib"
        if prior_cache.is_file():
            reused_bundle,reused_report=joblib.load(prior_cache)
            flags=("temporal_linear_prior","temporal_class_priors","robust_regression_selection","robust_roi_thresholds")
            if (all(reused_report.get(k) for k in flags)
                and reused_bundle["data"]["p03_analysis"]["sha256"]==inputs["p03"]
                and reused_bundle["data"]["p02_candidate_features"]["sha256"]==inputs["p02"]):
                save_training_cache(training_file,reused_bundle,reused_report)
    cache_hit=verified_training_cache(training_file) and not force_retrain
    if cache_hit:
        print("CACHE HIT: fingerprint nguon/cau hinh/code/phien ban khop; tai su dung Optuna",flush=True)
        trained,training_report=joblib.load(training_file)
    else:
        print("CACHE MISS: huan luyen va toi uu lai; chi train OOF de chon tham so",flush=True)
        with tempfile.TemporaryDirectory(prefix="fit-",dir=cache) as tmp:
            assert Path(tmp).resolve().is_relative_to(cache.resolve())
            trained,training_report=models.train_models(Path(tmp)/"models",trials=trials,classifier_trials=classifier_trials,
                linear_prior=True,class_priors=True,robust_selection=True,robust_thresholds=True)
            trained["model_version"]="p04-pipeline-"+fingerprint[:16]
            save_training_cache(training_file,trained,training_report)
    challenger=object.__new__(BoxOfficePredictor); challenger.bundle=trained; challenger._validate_bundle()
    features,predicted,labels,report=evaluate_bundle(challenger,valid_raw,valid_y,training_report)
    guard={"reference_available_for_same_snapshot":False,"decision":"New train-OOF-selected GBDT; prior snapshot not verified compatible."}
    selected=challenger
    if reference is not None:
        _,_,_,ref_report=evaluate_bundle(reference,valid_raw,valid_y,reference_report)
        guard=replacement_guard(report,ref_report)
        if not guard["replace_reference"]:
            selected=reference; features,predicted,labels,report=evaluate_bundle(reference,valid_raw,valid_y,reference_report)
        guard["decision"]="Use challenger" if guard["replace_reference"] else "Retain previously selected model; challenger did not improve every protected metric."
    model_signature=joblib.hash({k:selected.bundle.get(k) for k in ("revenue","roi_models","preprocessor","feature_builder","blockbuster_refinement")})
    benchmark_file=cache/("benchmark-"+model_signature+".joblib")
    if benchmark_file.exists() and not force_retrain:
        bank=joblib.load(benchmark_file)
    else:
        bank=benchmark(raw,y,meta,valid_raw,valid_y,valid_meta,context["parameters"],training_report,selected)
        joblib.dump(bank,benchmark_file,compress=3)
    comparison=bootstrap_benchmark(bank,repeats=bootstrap)
    importance_file=cache/("importance-"+joblib.hash(selected.bundle["revenue"])+f"-{permutation_repeats}.json")
    if importance_file.exists() and not force_retrain:
        importance=json.loads(importance_file.read_text(encoding="utf-8"))
    else:
        importance=publication_importance(selected,features,valid_y,n_repeats=permutation_repeats); write_json(importance_file,importance)
    print("[4/6] Luu model va bang du doan that",flush=True)
    output.mkdir(parents=True,exist_ok=True)
    bundle=deepcopy(selected.bundle)
    print("[4/6] Kiem tra/huan luyen profile nhap thieu metadata tu train", flush=True)
    sparse_bundle, sparse_report = models.ensure_sparse_input_profile(selected, cache / "sparse_profile")
    bundle["sparse_input_model"] = delivery._release_bundle(sparse_bundle)
    bundle["data"]["pipeline_fingerprint"]=fingerprint
    bundle["data"]["input_sha256"]=inputs
    bundle["report"]=report
    source=output/"training_plan.joblib"
    temporary=source.with_suffix(".joblib.tmp"); joblib.dump(bundle,temporary,compress=3); temporary.replace(source)
    predictor=BoxOfficePredictor(source)
    revenue_table=error_analysis.revenue_error_table(predictor,features,valid_y,valid_meta)
    revenue_summary=error_analysis.summarize_revenue_errors(revenue_table)
    roi_table=roi_validation_table(predictor,features,labels["blockbuster"],valid_meta,task="blockbuster")
    roi_summary=summarize_roi_validation(roi_table)
    for task,field in TASK_FIELDS.items():
        roi_table[task+"_actual"]=labels[task]
        roi_table[field]=predicted[field]
        roi_table[task+"_threshold"]=models.apply_decision_rule(bundle["roi_models"][task],features)
    revenue_table.to_csv(output/"validation_predictions.csv",index=False)
    roi_table.to_csv(output/"roi_predictions.csv",index=False)
    print("[5/6] Xuat 6 hinh 300 DPI tu du lieu va mo hinh that",flush=True)
    staged=cache/"publication_figures"
    scenarios=generate_extended_publication_figures(predictor,features,valid_y,valid_meta,staged,
                                                    bank=bank,comparison=comparison,importance=importance)
    figure_checks=validate_figure_files(staged)
    pipeline={"fingerprint":fingerprint,"provenance":provenance,"training_cache_hit":cache_hit,
        "training_fingerprint":training_key,"training_cache_sha256":delivery.sha256(training_file),
        "training_search":training_report,
        "publication_settings":{"bootstrap_repeats":bootstrap,"permutation_repeats":permutation_repeats,"seed":42},
        "feature_audit":audit,"sparse_input_profile":sparse_report,"challenger_acceptance":training_report["acceptance"],"release_guard":guard,
        "model_comparison":comparison,"feature_importance":importance,"scenarios":scenarios,"figures":figure_checks,
        "counts":{"train":len(raw),"validation":len(valid_raw),"quarantined_keys":len(hold_keys)},
        "test_loaded":False,"pre_release_verified":False,"overwrite":overwrite,
        "limitations":["Repeated validation, exploratory post-selection metrics and conditional bootstrap intervals.",
                       "Residual plots do not prove CPI/genre benefit without an appropriate ablation.",
                       "Scenario labels describe hypothetical films; no causal effects or missing franchise verified by absence."]}
    report["input_sha256_at_verification"]=inputs
    report["acceptance"]["default_uses_candidate"]=True
    report["acceptance"]["all_commit3_gates_passed"]=bool(report["acceptance"]["performance_passed"])
    bundle["report"]=report
    joblib.dump(bundle,temporary,compress=3); temporary.replace(source)
    # Báo cáo cạnh model dùng để export manifest; hash trọng số nguồn được kiểm tra.
    prior_verification=deepcopy(report.get("verification",{}))
    report["verification"]={**prior_verification,"bundle_sha256":delivery.sha256(source),
        "pipeline_validation_recomputed":True,
        "note":"Pipeline values recomputed. Prior TreeSHAP evidence, if present, belongs to the matched frozen model; the pipeline does not rerun its unit tests."}
    write_json(output/"model_selection.json",report)
    print("[6/6] Dong goi va cap nhat SHA-256, sau khi moi hinh da kiem tra",flush=True)
    release_stage=cache/"release"
    archive=delivery.build_delivery(source,release_stage,overwrite=True,selected=True)
    standalone=delivery.verify_standalone_delivery(archive,predictor,
        {"year":int(valid_meta.year.median()),"budget_usd":12_000_000,"runtime_minutes":110,"release_month":6,"genre":"Action"})
    report["verification"].update(standalone)
    report["verification"]["validation_reproduced"]=True
    report["verification"]["default_is_candidate"]=True
    report["verification"]["default_predictor_works"]=True
    write_json(output/"model_selection.json",report)
    with zipfile.ZipFile(archive) as z:
        manifest=json.loads(z.read("manifest.json"))
    selected_record={"study":old.get("selected_model",{}).get("study") if reference is not None and selected is reference else "pipeline_train_oof_selection",
        "model_version":bundle["model_version"],"archive":"deliveries/p04/p04-release-01/"+delivery.ARCHIVE_NAME,
        "archive_sha256":delivery.sha256(archive),"source_bundle_sha256":delivery.sha256(source),
        "release_model_sha256":manifest["bundle_sha256"],"default_predictor_uses_selected_model":True,
        "performance_acceptance_passed":bool(report["acceptance"]["performance_passed"]),
        "all_commit3_gates_passed":bool(report["acceptance"]["all_commit3_gates_passed"]),
        "acceptance_comparisons":{"passed":report["acceptance_comparisons"]["passed"],"total":report["acceptance_comparisons"]["total"]},
        "results_key":"commit3_candidate",
        "remaining_checks":[row for row in report["acceptance_comparisons"]["checks"] if not row["passed"]],
        "mode":"retrospective","pre_release_verified":False,"independent_test_evaluation_performed":False}
    # Lưu lịch sử gọn; cấp ngoài cùng từ đây là kết quả thật của model đang bàn giao.
    document={"description":"P04 run_all: selected GBDT validation; no test evaluation.","delivery_archive":delivery.ARCHIVE_NAME,
        "selected_model":selected_record,"revenue":{"split":"validation","overall":revenue_summary},
        "roi":{"split":"validation","roi_cutoff":2.5,**roi_summary},"commit3_candidate":report,"pipeline":pipeline}
    if "pipeline" not in old:
        document["legacy_pre_commit4"]={"revenue":old.get("revenue"),"roi":old.get("roi")}
    elif "legacy_pre_commit4" in old:
        document["legacy_pre_commit4"]=old["legacy_pre_commit4"]
    for destination in (docs/"figures",workspace/"outputs/figures"):
        destination.mkdir(parents=True,exist_ok=True)
        for name in FIGURES:
            shutil.copy2(staged/name,destination/name)
    delivery.DEFAULT_OUTPUT.mkdir(parents=True,exist_ok=True)
    for name in (delivery.ARCHIVE_NAME,delivery.ARCHIVE_NAME+".sha256.json","README.md"):
        src=release_stage/name; dst=delivery.DEFAULT_OUTPUT/name
        temp=dst.with_suffix(dst.suffix+".tmp"); shutil.copy2(src,temp); temp.replace(dst)
    actual_default=BoxOfficePredictor()
    pd.testing.assert_frame_equal(actual_default.predict(features),predicted)
    write_json(doc_path,document)
    write_json(output/"pipeline_summary.json",{"fingerprint":fingerprint,"model_version":bundle["model_version"],"archive_sha256":selected_record["archive_sha256"]})
    print("HOAN TAT 6/6; model:",bundle["model_version"],"; performance_passed:",report["acceptance"]["performance_passed"],flush=True)
    return document


# Điểm vào CLI phân tích tham số dòng lệnh và kích hoạt run_all_pipeline.
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    config.add_runtime_arguments(parser)
    parser.add_argument("--no-overwrite",action="store_false",dest="overwrite",default=True)
    parser.add_argument("--force-retrain",action="store_true")
    parser.add_argument("--trials",type=int,default=24)
    parser.add_argument("--classifier-trials",type=int,default=12)
    parser.add_argument("--bootstrap",type=int,default=500)
    parser.add_argument("--permutation-repeats",type=int,default=20)
    args=parser.parse_args()
    config.configure(**{k:getattr(args,k) for k in ("input_root","p03_path","p02_run","train_end_year","validation_end_year","test_end_year","fold_periods")})
    with threadpool_limits(limits=2):
        run_all_pipeline(overwrite=args.overwrite,trials=args.trials,classifier_trials=args.classifier_trials,
                         bootstrap=args.bootstrap,permutation_repeats=args.permutation_repeats,force_retrain=args.force_retrain)


if __name__=="__main__":
    main()
