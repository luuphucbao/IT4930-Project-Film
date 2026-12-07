# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/reporting.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Xuất các bảng kết quả từ khóa chủ đề, gán cụm phim, tọa độ chiếu UMAP, bảng so sánh mô hình và manifest nghiên cứu ngữ nghĩa.
# ==============================================================================
"""Xuất artifacts và manifest; tách khỏi thuật toán và luồng điều phối."""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import pandas as pd
from ...shared.artifacts import write_json, artifact_inventory


# Giữ một thứ tự cột chung giữa CSV, bảng console và hình so sánh.
COMPARISON_COLUMNS = (
    "n_topics",
    "coherence_cv",
    "topic_diversity",
    "test_noise_fraction",
    "test_largest_topic_share",
    "topic_word_reference_coverage",
    "coherence_evaluated_topics",
    "fit_and_inference_seconds",
    "embedding_seconds",
)


# Lưu tọa độ 2 chiều UMAP của tập huấn luyện BERTopic ra Parquet và dựng biểu đồ phân tán tương ứng.
def save_bertopic_projection(result, corpus, train_mask, output_dir: Path) -> None:
    """Tọa độ phải cùng thứ tự với document train đã đưa vào UMAP."""
    from .figures import plot_bertopic_projection

    reduced = result.model.umap_model.embedding_
    projection = pd.DataFrame({
        "document_id": corpus.loc[train_mask, "document_id"].to_numpy(),
        "component_1": reduced[:, 0],
        "component_2": reduced[:, 1],
        "topic_id": result.train_labels,
    })
    projection.to_parquet(output_dir / "bertopic_projection.parquet", index=False)
    plot_bertopic_projection(projection, output_dir / "figures/bertopic_projection.png")


# Xuất bảng từ khóa kèm điểm coherence từng chủ đề ra CSV và bảng gán cụm theo thứ tự corpus ra Parquet.
def save_topic_outputs(name, result, per_topic, corpus, train_mask, output_dir: Path) -> None:
    """Xuất từ khóa/topic và nhãn từng document mà không chứa user IDs."""
    rows = [
        {
            "topic_id": topic_id,
            "keywords": " | ".join(words),
            "coherence_cv": per_topic.get(topic_id),
            "train_documents": int((result.train_labels == topic_id).sum()),
            "test_documents": int((result.test_labels == topic_id).sum()),
        }
        for topic_id, words in result.topics.items()
    ]
    columns = ["topic_id", "keywords", "coherence_cv", "train_documents", "test_documents"]
    pd.DataFrame(rows, columns=columns).to_csv(output_dir / f"{name}_topics.csv", index=False)

    # Gán bằng mask để khôi phục thứ tự corpus, không nối train/test thành hai khối.
    assignments = corpus[["document_id", "split"]].copy()
    assignments["topic_id"] = -1
    assignments.loc[train_mask, "topic_id"] = result.train_labels
    assignments.loc[~train_mask, "topic_id"] = result.test_labels
    assignments.to_parquet(output_dir / f"{name}_assignments.parquet", index=False)


# Tổng hợp bảng chỉ số so sánh giữa các mô hình chủ đề ra comparison.csv và vẽ biểu đồ so sánh.
def save_comparison(metrics, output_dir: Path) -> pd.DataFrame:
    """Dùng cùng một DataFrame để xuất bảng số liệu và biểu đồ."""
    from .figures import plot_model_comparison

    rows = [
        {"model": name, **{column: values[column] for column in COMPARISON_COLUMNS}}
        for name, values in metrics.items()
    ]
    comparison = pd.DataFrame(rows)
    comparison.to_csv(output_dir / "comparison.csv", index=False)
    plot_model_comparison(comparison, output_dir / "figures/comparison.png")
    return comparison


# Ghi tệp manifest.json trạng thái COMPLETE chứa cấu hình, mã băm corpus, phiên bản thư viện và danh mục SHA-256 artifact.
def save_manifest(
    output_dir: Path, *, config, models, corpus_hash, max_documents,
    test_fraction, coherence_documents, train_documents, test_documents,
    source_summary, filter_metrics, embedding_model, seed_study=None,
) -> None:
    """Completion marker chỉ được ghi sau khi mọi nhánh và artifact hoàn tất."""
    manifest = {
        "status": "COMPLETE",
        "study": "semantic",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "config": asdict(config),
        "models": list(models),
        "topic_count_policy": {"lda": "fixed n_topics", "nmf": "fixed n_topics",
                               "bertopic": "natural HDBSCAN clusters; nr_topics=None; no topic reduction"},
        "corpus_sha256": corpus_hash,
        "max_documents": max_documents,
        "test_fraction": test_fraction,
        "coherence_documents_requested": coherence_documents,
        "train_document_count": train_documents,
        "test_document_count": test_documents,
        "input_summary": source_summary,
        "tag_filter": filter_metrics,
        "embedding_model": embedding_model,
        "versions": {
            name: version(name)
            for name in ("numpy", "scipy", "pandas", "scikit-learn", "gensim")
        },
        "bertopic_versions": {
            name: version(name)
            for name in ("bertopic", "sentence-transformers", "umap-learn", "hdbscan", "torch")
        } if "bertopic" in models else {},
        "files": artifact_inventory(output_dir),
    }
    if seed_study is not None:
        manifest["seed_study"] = seed_study
    write_json(output_dir / "manifest.json", manifest)
