# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/figures.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Vẽ các biểu đồ Matplotlib cho nghiên cứu ngữ nghĩa tag gồm mặt phẳng chiếu UMAP của BERTopic, so sánh mô hình và độ ổn định qua nhiều seed.
# ==============================================================================
"""Các biểu đồ Matplotlib của thí nghiệm; không huấn luyện hoặc sửa dữ liệu."""
from pathlib import Path

import matplotlib

# Server/tmux không có màn hình: Agg ghi trực tiếp ảnh PNG ra đĩa.
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# Vẽ biểu đồ phân tán 2 chiều đầu của phép chiếu UMAP cho BERTopic tô màu theo mã chủ đề huấn luyện và lưu PNG/PDF.
def plot_bertopic_projection(projection, path: Path) -> None:
    """Vẽ hai chiều đầu của projection dùng cho clustering, tô màu theo topic train."""
    figure, axes = plt.subplots(figsize=(9, 6))
    axes.scatter(
        projection.component_1,
        projection.component_2,
        c=projection.topic_id,
        s=5,
        alpha=0.6,
        cmap="tab20",
    )
    axes.set_xlabel("UMAP component 1")
    axes.set_ylabel("UMAP component 2")
    axes.set_title("BERTopic training corpus: first 2 clustering dimensions")
    figure.tight_layout()
    figure.savefig(path, dpi=170)
    figure.savefig(Path(path).with_suffix(".pdf"))
    plt.close(figure)


# Đọc các bảng kết quả và tọa độ chiếu đã lưu của nghiên cứu ngữ nghĩa để dựng lại toàn bộ biểu đồ PNG/PDF.
def build_from_saved(input_dir, output_dir):
    """Load saved semantic artifacts and draw through the same plotting functions."""
    import json
    import pandas as pd

    input_dir, output_dir = Path(input_dir), Path(output_dir)
    figures = output_dir / "figures"
    figures.mkdir(exist_ok=True)
    plot_model_comparison(pd.read_csv(input_dir / "comparison.csv"), figures / "comparison.png")
    manifest = json.loads((input_dir / "manifest.json").read_text(encoding="utf-8"))
    summary = input_dir / "seed_summary.csv"
    if summary.is_file():
        plot_seed_comparison(pd.read_csv(summary), figures / "seed_comparison.png")
    projection = input_dir / "bertopic_projection.parquet"
    if projection.is_file() or "bertopic" in manifest.get("models", []):
        plot_bertopic_projection(pd.read_parquet(projection), figures / "bertopic_projection.png")


# Vẽ biểu đồ cột song song so sánh coherence c_v và tỷ lệ nhiễu trên tập test giữa các mô hình chủ đề.
def plot_model_comparison(comparison, path: Path) -> None:
    """Đặt coherence và noise cạnh nhau; không diễn giải chúng như accuracy."""
    figure, axes = plt.subplots(1, 2, figsize=(10, 4))
    # NA chỉ được biểu diễn bằng cột 0 trên hình; CSV/JSON vẫn giữ null.
    labels = [f"{row.model}\nK={int(row.n_topics)}" for row in comparison.itertuples()]
    axes[0].bar(labels, comparison.coherence_cv.fillna(0))
    axes[0].set_title("Held-out supported-word c_v (NA shown as 0)")
    axes[1].bar(labels, comparison.test_noise_fraction)
    axes[1].set_title("Held-out noise / unassigned fraction")
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    figure.savefig(Path(path).with_suffix(".pdf"))
    plt.close(figure)


# Vẽ biểu đồ trung bình kèm độ lệch chuẩn qua các seed cho coherence c_v, tỷ lệ nhiễu và số chủ đề không nhiễu.
def plot_seed_comparison(summary, path):
    """Mean/sample SD on the fixed held-out split; support remains in the CSV."""
    figure, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    for axis, metric, title in zip(axes, ('coherence_cv', 'test_noise_fraction', 'n_topics'),
                                  ('Supported-word c_v', 'Held-out noise / unassigned', 'Non-noise topic count')):
        valid = summary[f'{metric}_mean'].notna()
        rows = summary[valid]
        axis.bar(rows.model, rows[f'{metric}_mean'], yerr=rows[f'{metric}_std'].fillna(0), capsize=4)
        axis.set_title(title)
    figure.suptitle('Fixed corpus/split: model-seed mean ± sample SD')
    figure.tight_layout()
    figure.savefig(path, dpi=170)
    figure.savefig(Path(path).with_suffix('.pdf'))
    plt.close(figure)
