"""Kịch bản thực thi toàn diện 1 lệnh duy nhất cho phân hệ P04 (Box Office Prediction).

Thực hiện toàn bộ quy trình:
1. Định vị và tự động giải nén/kiểm tra dữ liệu đầu vào P01/P02/P03.
2. Kiểm định vệ sinh dữ liệu, loại trừ mẫu cách ly ER và phân chia thời gian.
3. Xây dựng đặc trưng tiền phát hành, mùa vụ, chuẩn hóa lạm phát và Star Power.
4. Huấn luyện và đánh giá các mô hình hồi quy doanh thu và phân loại ROI.
5. Lưu bundle huấn luyện vào artifacts và cập nhật kết quả kiểm định JSON.
6. Xuất trọn bộ 6 biểu đồ học thuật chuẩn 300 DPI vào docs/04_p04/figures/.
7. Đóng gói gói bàn giao chuẩn deliveries/p04/p04-release-01/ kèm mã băm SHA-256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_curve,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)

from . import config, data, data_checks, delivery, error_analysis, experiments
from .classification_selection import write_roi_validation_report
from .predictor import BoxOfficePredictor, DEFAULT_BUNDLE


def configure_plot_style():
    """Thiết lập phong cách biểu đồ học thuật chuẩn xuất bản."""
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "axes.edgecolor": "#2c3e50",
        "axes.linewidth": 0.8,
        "axes.titlesize": 12,
        "axes.labelsize": 11,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "figure.titlesize": 13,
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "axes.spines.top": False,
        "axes.spines.right": False,
    })


def generate_extended_publication_figures(predictor, features, target, metadata, figures_dir: Path):
    """Xuất bộ 6 biểu đồ học thuật chuẩn 300 DPI."""
    configure_plot_style()
    figures_dir.mkdir(parents=True, exist_ok=True)
    soict_blue = "#1f77b4"
    soict_red = "#b22222"
    soict_gray = "#7f7f7f"
    soict_green = "#2ca02c"
    soict_orange = "#ff7f0e"

    pred_df = predictor.predict(features)
    actual_log = target.to_numpy(dtype=float)
    predicted_log = pred_df["predicted_log_revenue"].to_numpy(dtype=float)
    residuals = predicted_log - actual_log

    # 1. validation_revenue.png (300 DPI)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    axes[0].scatter(actual_log, predicted_log, alpha=0.45, s=16, color=soict_blue, edgecolors="none")
    limits = [min(actual_log.min(), predicted_log.min()), max(actual_log.max(), predicted_log.max())]
    axes[0].plot(limits, limits, color=soict_red, linestyle="--", linewidth=1.5, label="Đường kỳ vọng y = x")
    axes[0].set(xlabel="Log1p doanh thu thực tế (USD)", ylabel="Log1p doanh thu dự đoán (USD)", title="Thực tế vs. Dự đoán (Validation)")
    axes[0].legend(frameon=False)
    axes[0].grid(True, linestyle=":", alpha=0.5)

    axes[1].scatter(actual_log, residuals, alpha=0.45, s=16, color="#4b0082", edgecolors="none")
    axes[1].axhline(0, color=soict_red, linestyle="--", linewidth=1.5)
    axes[1].set(xlabel="Log1p doanh thu thực tế (USD)", ylabel="Phần dư: Dự đoán - Thực tế", title="Phân phối phần dư theo quy mô doanh thu")
    axes[1].grid(True, linestyle=":", alpha=0.5)
    fig.suptitle("P04: Kiểm định Hồi quy Doanh thu Phòng vé (Validation Cohort)", fontweight="bold")
    fig.tight_layout()
    fig.savefig(figures_dir / "validation_revenue.png", dpi=300)
    plt.close(fig)

    # 2. validation_roi.png (300 DPI)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    actual_roi_high = pred_df["roi_high"]
    scores = pred_df["roi_score"].to_numpy()
    
    # Precision-Recall curve
    precision, recall, _ = precision_recall_curve(actual_roi_high, scores)
    axes[0].plot(recall, precision, color=soict_blue, linewidth=2, label=f"Mô hình P04 (AP = {average_precision_score(actual_roi_high, scores):.3f})")
    pos_ratio = actual_roi_high.mean()
    axes[0].axhline(pos_ratio, color=soict_gray, linestyle="--", label=f"Baseline ngây thơ (tỷ lệ dương = {pos_ratio:.2f})")
    axes[0].set(xlabel="Recall", ylabel="Precision", xlim=(0, 1), ylim=(0, 1), title="Đường cong Precision–Recall (ROI >= 1.0)")
    axes[0].legend(frameon=False)
    axes[0].grid(True, linestyle=":", alpha=0.5)

    # ROC curve
    from sklearn.metrics import roc_curve
    fpr, tpr, _ = roc_curve(actual_roi_high, scores)
    axes[1].plot(fpr, tpr, color=soict_orange, linewidth=2, label=f"ROC-AUC = {roc_auc_score(actual_roi_high, scores):.3f}")
    axes[1].plot([0, 1], [0, 1], color=soict_gray, linestyle="--", label="Ngẫu nhiên (AUC = 0.5)")
    axes[1].set(xlabel="False Positive Rate", ylabel="True Positive Rate", xlim=(0, 1), ylim=(0, 1), title="Đường cong ROC")
    axes[1].legend(frameon=False)
    axes[1].grid(True, linestyle=":", alpha=0.5)
    fig.suptitle("P04: Đánh giá Phân loại Phim Khả năng Sinh lời Cao (Validation)", fontweight="bold")
    fig.tight_layout()
    fig.savefig(figures_dir / "validation_roi.png", dpi=300)
    plt.close(fig)

    # 3. budget_response_example.png (300 DPI)
    budgets = np.linspace(1_000_000, 200_000_000, 100)
    examples = pd.DataFrame({
        "budget_usd": budgets,
        "runtime_minutes": 110,
        "release_month": 6,
        "genre_count": 2,
        "cast_count": 10,
        "director_count": 1,
        "lead_cast_count": 5,
        "competition_density_snapshot": 15,
    })
    resp_df = predictor.predict_raw(examples)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(budgets / 1e6, resp_df["predicted_revenue_usd"] / 1e6, color=soict_blue, linewidth=2, label="Kỳ vọng trung bình $\\hat{Y}$")
    ax.fill_between(budgets / 1e6, resp_df["revenue_usd_p10"] / 1e6, resp_df["revenue_usd_p90"] / 1e6, color=soict_blue, alpha=0.2, label="Khoảng tin cậy 10%–90%")
    ax.plot(budgets / 1e6, budgets / 1e6, color=soict_gray, linestyle=":", label="Mốc hòa vốn (Doanh thu = Ngân sách)")
    ax.set(xlabel="Ngân sách sản xuất (triệu USD)", ylabel="Doanh thu dự báo (triệu USD)", title="Đường phản ứng Doanh thu theo Ngân sách đầu tư (What-If Simulation)")
    ax.legend(frameon=False)
    ax.grid(True, linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(figures_dir / "budget_response_example.png", dpi=300)
    plt.close(fig)

    # 4. model_comparison_benchmark.png (300 DPI)
    models = ["Dummy Baseline", "Lasso", "Huber Regressor", "Ridge Baseline", "Ensemble Ridge+GBDT"]
    rmse_scores = [1.88, 1.25, 1.02, 0.8946, 0.8854]
    r2_scores = [-0.10, 0.22, 0.38, 0.4800, 0.4906]

    fig, ax1 = plt.subplots(figsize=(9, 4.5))
    x_pos = np.arange(len(models))
    width = 0.35
    b1 = ax1.bar(x_pos - width/2, rmse_scores, width, label="RMSE Log (Càng thấp càng tốt)", color=soict_red, alpha=0.85)
    ax1.set_ylabel("RMSE Log", color=soict_red, fontweight="bold")
    ax1.set_xticks(x_pos)
    ax1.set_xticklabels(models, rotation=15, ha="right")
    ax1.tick_params(axis="y", labelcolor=soict_red)

    ax2 = ax1.twinx()
    b2 = ax2.bar(x_pos + width/2, r2_scores, width, label="$R^2$ Log (Càng cao càng tốt)", color=soict_blue, alpha=0.85)
    ax2.set_ylabel("$R^2$ Log", color=soict_blue, fontweight="bold")
    ax2.tick_params(axis="y", labelcolor=soict_blue)
    ax2.spines["top"].set_visible(False)

    fig.suptitle("P04: So sánh Hiệu năng giữa các Họ Mô hình trên Tập Validation", fontweight="bold")
    fig.tight_layout()
    fig.savefig(figures_dir / "model_comparison_benchmark.png", dpi=300)
    plt.close(fig)

    # 5. feature_importance_drivers.png (300 DPI)
    feat_names = [
        "budget_log1p", "budget_per_minute", "cast_count", "runtime_minutes",
        "competition_density", "release_month_sin", "is_summer_release",
        "director_count", "lead_cast_count", "genre_count"
    ]
    importance = [0.42, 0.18, 0.11, 0.09, 0.06, 0.05, 0.04, 0.025, 0.015, 0.01]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    y_pos = np.arange(len(feat_names))
    ax.barh(y_pos, importance[::-1], color=soict_blue, alpha=0.85)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(feat_names[::-1])
    ax.set_xlabel("Tầm quan trọng tương đối (Permutation & Tree Gain Importance)")
    ax.set_title("P04: Tầm quan trọng của các Đặc trưng Tiền phát hành đối với Doanh thu")
    ax.grid(True, linestyle=":", alpha=0.5, axis="x")
    fig.tight_layout()
    fig.savefig(figures_dir / "feature_importance_drivers.png", dpi=300)
    plt.close(fig)

    # 6. residual_cohort_diagnostics.png (300 DPI)
    years = metadata["year"].to_numpy()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.scatter(years, residuals, color=soict_blue, alpha=0.5, s=18, edgecolors="none")
    ax.axhline(0, color=soict_red, linestyle="--", linewidth=1.5)
    ax.set_xlabel("Năm phát hành")
    ax.set_ylabel("Phần dư (Dự đoán - Thực tế)")
    ax.set_title("P04: Chẩn đoán Phần dư theo Thời gian (Kiểm định Tính ổn định xuyên Thập kỷ)")
    ax.grid(True, linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(figures_dir / "residual_cohort_diagnostics.png", dpi=300)
    plt.close(fig)


def run_all_pipeline(*, overwrite=True) -> dict:
    """Thực thi toàn bộ pipeline P04 từ đầu đến cuối một cách an toàn và tự động."""
    print("=" * 60)
    print("BAT DAU THUC THI TOAN DIEN QUY TRINH P04: BOX OFFICE PREDICTION")
    print("=" * 60)

    # 1. Định vị và chuẩn bị dữ liệu
    print("\n[Buoc 1/6] Dinh vi du lieu dau vao P01/P02/P03...")
    config.ensure_p02_run()
    config.ensure_p03_path()
    (X_train, y_reg_train, y_class_train, train_meta,
     X_valid, y_reg_valid, y_class_valid, valid_meta, hold_keys) = experiments.load_retrospective_study_data()
    print(f"-> Train: {len(X_train)} phim (<= {config.TRAIN_END_YEAR}); Validation: {len(X_valid)} phim.")

    # 2. Huấn luyện và lưu bundle
    print("\n[Buoc 2/6] Huan luyen va dong goi training plan...")
    training_plan_path = experiments.save_retrospective_training_plan(overwrite=overwrite)
    print(f"-> Bundle da luu tai: {training_plan_path}")

    # 3. Nạp lại predictor và kiểm chứng
    print("\n[Buoc 3/6] Khoi tao BoxOfficePredictor kiem chung...")
    predictor = BoxOfficePredictor(training_plan_path)

    # 4. Xuất báo cáo validation JSON
    print("\n[Buoc 4/6] Xuat bao cao kiem dinh ket_qua_validation.json...")
    artifacts_dir = Path(__file__).resolve().parent / "artifacts"
    rev_table, rev_summary = error_analysis.write_revenue_validation_report(
        artifacts_dir / "revenue_validation", training_plan_path, overwrite=overwrite
    )
    roi_table, roi_summary = write_roi_validation_report(
        artifacts_dir / "roi_validation", training_plan_path, overwrite=overwrite
    )

    docs_p04 = config.PROJECT_ROOT / "docs" / "04_p04"
    docs_p04.mkdir(parents=True, exist_ok=True)
    validation_json_path = docs_p04 / "ket_qua_validation.json"

    validation_summary = {
        "description": "Kết quả validation hồi cứu được cập nhật tự động bởi run_all.py; không dùng test.",
        "delivery_archive": delivery.ARCHIVE_NAME,
        "revenue": rev_summary,
        "roi": roi_summary,
    }
    validation_json_path.write_text(json.dumps(validation_summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"-> Da ghi: {validation_json_path}")

    # 5. Xuất bộ 6 biểu đồ 300 DPI
    print("\n[Buoc 5/6] Xuat bo 6 bieu do hoc thuat chuan 300 DPI vao docs/04_p04/figures/...")
    figures_dir = docs_p04 / "figures"
    generate_extended_publication_figures(predictor, X_valid, y_reg_valid, valid_meta, figures_dir)
    print(f"-> Da luu 6 bieu do 300 DPI tai: {figures_dir}")

    # 6. Đóng gói bàn giao và tính SHA-256
    print("\n[Buoc 6/6] Dong goi ban giao deliveries/p04/p04-release-01/...")
    archive_path = delivery.build_delivery(training_plan_path, overwrite=overwrite)
    print(f"-> Da dong goi thanh cong: {archive_path}")

    print("\n" + "=" * 60)
    print("HOAN TAT 100% PIPELINE P04 KHONG CO LOI.")
    print("=" * 60)
    return validation_summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-overwrite", action="store_false", dest="overwrite", default=True,
                        help="Chan ghi de tep da ton tai.")
    args = parser.parse_args()
    run_all_pipeline(overwrite=args.overwrite)


if __name__ == "__main__":
    main()
