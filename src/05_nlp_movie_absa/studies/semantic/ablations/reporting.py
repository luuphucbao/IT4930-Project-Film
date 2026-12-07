# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/ablations/reporting.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Tổng hợp bảng độ ổn định đa seed, dựng biểu đồ và xuất báo cáo Markdown REPORT.md kèm giới hạn diễn giải cho thí nghiệm A1–A3.
# ==============================================================================
"""Bảng tổng hợp nhiều seed, hình Matplotlib và giới hạn diễn giải."""
from pathlib import Path
import pandas as pd
from .figures import GROUP_LABELS, make_figures


# Đọc summary.csv và stability.csv để xuất stability_summary.csv, vẽ biểu đồ các nhóm ablation và tạo tệp REPORT.md.
def save_report(output_dir):
    output_dir = Path(output_dir)
    summary = pd.read_csv(output_dir / "summary.csv")
    stability = pd.read_csv(output_dir / "stability.csv")
    stability.groupby(["group", "variant"])[
        ["ari_all", "ari_common_nonnoise", "common_nonnoise_fraction"]
    ].agg(["mean", "std", "count"]).to_csv(output_dir / "stability_summary.csv")
    make_figures(summary, output_dir)

    lines = [
        "# Ablation A1–A3", "",
        "Protocol: transductive: reducer/clustering fit và đánh giá trên cùng tag universe; "
        "giữ cùng ordered canonical tag universe giữa mọi seed. "
        "Đây là đánh giá nội tại, không phải held-out accuracy.", "",
        "- A1 — Giảm chiều (reduction): cùng embeddings/HDBSCAN/ctfidf_sqrt; UMAP-2d kiểm soát số chiều khi so t-SNE-2d.",
        "- A2 — Trọng số từ khóa (weighting): cùng nhãn UMAP-5d và raw class counts; fit_seconds=0 vì tái sử dụng cụm; "
        "shared_cluster_fit_seconds lưu chi phí cụm chung.",
        "- A3 — So sánh mô hình (model): LDA-tag và LDA-movie cùng vocabulary, match_k bằng K non-noise UMAP-5d từng seed. "
        "BERTopic-tag tái sử dụng run reduction nhưng ghi lại thời gian fit/representation gốc.",
        "- BERTopic-tag: từng tag → frozen embeddings → UMAP-5d → HDBSCAN → c-TF-IDF sqrt; "
        "không gọi toàn bộ API BERTopic và không merge về K cố định.",
        "- LDA-tag fit counts của từng tag; LDA-movie fit counts của chuỗi unique tags/phim. "
        "Cả hai transform cùng tag universe để lấy nhãn đánh giá; không fit bằng embeddings.",
        "- Embedding chỉ chạy một lần; thời gian chung nằm trong manifest, không cộng nhiều lần.",
        "- Silhouette dùng cosine trên original embeddings, bỏ noise, cùng mẫu chỉ số. "
        "LDA được gán nhãn trên tag universe chung; trustworthiness của LDA là NA.",
        "- ARI_all tính cả noise; ARI_common_nonnoise chỉ trên tag không noise ở cả hai seed. "
        "ARI_all=1 khi cả hai đều toàn noise không chứng minh chất lượng tốt.",
        "- Mean/SD là mô tả độ biến động giữa seed, không phải confidence interval hay kiểm định ý nghĩa.",
        "- **A3 — giới hạn đánh giá:** LDA-movie học cùng loại corpus dùng đo c_v_movie nên có lợi thế in-sample. "
        "Báo thêm c_v_tag/c_npmi_tag và word_reference_coverage cùng số topics đánh giá được. "
        "LDA-tag cũng có lợi thế cùng loại corpus đối với tag coherence; tag ngắn ít đồng xuất hiện.",
        "- Từ không xuất hiện trong reference được loại khi tính coherence; support khác nhau có thể "
        "ảnh hưởng so sánh. Không thay missing/undefined bằng 0; xem metrics.json từng run.",
        "- Mỗi run lưu topics, labels; summary.csv có mean/std/count; stability.csv lưu từng cặp seed.",
        "", "| Group | Variant | c_v_movie mean | c_v_tag mean | Coverage mean |", "| --- | --- | ---: | ---: | ---: |",
    ]
    # Định dạng giá trị số thực đến 4 chữ số thập phân hoặc trả về chuỗi NA nếu bị thiếu.
    def number(value):
        return f"{value:.4f}" if pd.notna(value) else "NA"
    for _, row in summary.iterrows():
        lines.append(f"| {GROUP_LABELS[row.group]} ({row.group}) | {row.variant} | {number(row.c_v_movie_mean)} | "
                     f"{number(row.c_v_tag_mean)} | {number(row.coverage_mean)} |")
    (output_dir / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
