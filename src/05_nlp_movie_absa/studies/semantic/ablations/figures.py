# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/ablations/figures.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Vẽ biểu đồ cột trung bình kèm độ lệch chuẩn qua các seed cho các nhóm thí nghiệm ablation A1–A3 từ bảng tổng hợp.
# ==============================================================================
"""A1–A3 figures from saved summaries; no report or metric rewriting."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt

GROUP_LABELS = {
    "reduction": "A1 — Giảm chiều",
    "weighting": "A2 — Trọng số từ khóa",
    "model": "A3 — So sánh mô hình",
}


# Dựng và lưu biểu đồ PNG/PDF so sánh c_v_movie, c_v_tag và tỷ lệ phủ cho từng nhóm ablation (reduction, weighting, model).
def make_figures(summary, output_dir):
    """Shared plotting function for experiment reporting and saved-run builds."""
    output_dir = Path(output_dir)
    figures = output_dir / "figures"
    figures.mkdir(exist_ok=True)
    for group in ("reduction", "weighting", "model"):
        rows = summary[summary.group.eq(group)]
        fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))
        x = np.arange(len(rows))
        for column, title, axis in zip(
            ("c_v_movie", "c_v_tag", "coverage"),
            ("c_v movie reference", "c_v tag reference", "Assigned tag coverage"), axes,
        ):
            means = rows[f"{column}_mean"].to_numpy(dtype=float)
            std = rows[f"{column}_std"].fillna(0).to_numpy(dtype=float)
            valid = np.isfinite(means)
            axis.bar(x[valid], means[valid], yerr=std[valid], capsize=3)
            axis.set_xticks(x)
            axis.set_xticklabels(rows.variant, rotation=35, ha="right")
            axis.set_title(title)
            axis.grid(axis="y", alpha=.2)
            for index in x[~valid]:
                axis.text(index, 0, "NA", ha="center")
        fig.suptitle(f"{GROUP_LABELS[group]}: seed mean ± sample SD (transductive)")
        fig.tight_layout()
        fig.savefig(figures / f"{group}.png", dpi=160)
        fig.savefig(figures / f"{group}.pdf")
        plt.close(fig)


# Đọc tệp summary.csv đã lưu của thí nghiệm ablation và gọi make_figures để tái tạo toàn bộ biểu đồ.
def build_from_saved(input_dir, output_dir):
    """Adapter used by the common build_figures entry point."""
    make_figures(pd.read_csv(Path(input_dir) / "summary.csv"), output_dir)
