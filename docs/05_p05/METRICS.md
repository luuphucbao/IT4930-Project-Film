# Metrics theo study

So sánh dưới cùng đơn vị dữ liệu, reference, split và cấu hình preprocessing. Kèm support/NA và provenance; không dùng một metric để khẳng định chất lượng toàn pipeline.

## Semantic và ablation

| Metric | Study dùng | Cách đọc |
| --- | --- | --- |
| c_v coherence | Semantic, A1–A3 | Liên quan giữa keywords theo reference; cùng protocol thì cao hơn thường tốt hơn |
| c_npmi coherence | A1–A3 | Đồng xuất hiện so với độc lập; báo tag/movie reference riêng |
| Keyword diversity | Semantic, A1–A3 | Số keywords phân biệt / tổng keywords xuất ra; không chứng minh topic có nghĩa |
| Keyword reference coverage | Semantic, A1–A3 | Phần keywords có trong reference; khác tỷ lệ document/tag được gán topic |
| Coherence topic support | Semantic, A1–A3 | Số topic đủ từ hỗ trợ, đo được hoặc bị loại; cần ít nhất hai supported words/topic và điểm hữu hạn |
| Noise/unassigned fraction | Semantic | Phần document nhãn −1 trên train/test; nguyên nhân khác theo mô hình |
| Assigned coverage | A1–A3 | 1 trừ tỷ lệ tag noise/OOV; không phải accuracy |
| K non-noise | Semantic, A1–A3 | Số topics; thông tin mô tả cấu trúc, không phải điểm chất lượng |
| Assigned topic count, largest-topic share | Semantic | Số topics có document test; tỷ lệ topic lớn nhất trên toàn test, kể cả mẫu số chứa unassigned |
| Held-out perplexity | Semantic LDA | Thấp hơn tốt hơn khi cùng vocabulary/corpus; bỏ test count vectors rỗng. Không áp dụng cho NMF/BERTopic |
| Silhouette original | A1–A3 | Cosine silhouette trên embedding gốc, bỏ noise; NA khi không đủ cụm |
| Trustworthiness | A1, A2, A3 BERTopic-tag | Bảo toàn lân cận original cosine → projection Euclidean; [0,1], cao hơn tốt hơn; LDA là NA |
| ARI giữa seed | Semantic nhiều seed, A1–A3 | Phân hoạch ổn định, bất biến hoán vị ID nhãn; 1 là giống nhau, gần 0 mức ngẫu nhiên, có thể âm |
| Thời gian | Semantic, A1–A3 | Semantic tách encoder và fit/inference; ablation tách fit/representation/evaluation, ghi chi phí dùng chung |

Semantic dùng held-out movie references. Ablation dùng tag/movie references nội tại trên tập tag cố định; không so trực tiếp hai protocol. `ari_all` coi noise là một nhãn; `ari_common_nonnoise` dùng giao được cả hai seed gán topic, kèm tỷ lệ giao. Hai seed toàn noise có thể cho ARI=1 nên cần coverage/support.

Semantic hiện tính c_v với window 110. Ablation dùng c_v window 110 và c_npmi window 10. Analyzer của vectorizer gồm lowercase, tokenization và bỏ stopwords; hiện dùng unigram cho các topic vectorizers. `CoherenceModel` nhận tokenized references/dictionary/topic words để tính coherence, không phải analyzer.

Các metric không có giá trị hợp lệ được giữ NA, không thay bằng 0. Mean, sample SD và finite count phải đọc cùng nhau; SD từ vài seed không phải confidence interval. Không cộng thời gian của các nhánh dùng lại kết quả thành các lần fit độc lập.

## Sentiment

| Metric | Ý nghĩa |
| --- | --- |
| Accuracy | Số dự đoán đúng / số tag test; có thể bị chi phối bởi lớp đông |
| Macro-F1 | Trung bình F1 ba lớp, trọng số mỗi lớp bằng nhau |
| Balanced accuracy | Trung bình recall các lớp thực sự có trong test |
| MCC đa lớp | Liên hệ từ confusion matrix; thường đọc trong [−1,1], cao hơn tốt hơn; trường hợp suy biến có thể cho 0 |
| Precision/recall/F1 từng lớp | Kiểm tra lỗi riêng negative/neutral/positive; code dùng zero_division=0 |
| Support | Số nhãn thật mỗi lớp; là thông tin hỗ trợ, không phải điểm chất lượng |
| Confusion matrix | Hàng là nhãn thật, cột là dự đoán; thứ tự negative, neutral, positive |

VADER compound là đầu ra polarity trong [−1,1], không phải metric đối chiếu gold. Các phương pháp dùng cùng bộ chỉ số trên từng dataset/split; không gộp các dataset có phần giao thành các test độc lập.

## Prestige

| Chỉ số / thống kê | Ý nghĩa |
| --- | --- |
| CPI | Điểm heuristic từ evidence giải thưởng; null nếu không có evidence sử dụng được, không phải accuracy |
| Spearman CPI–rating | Tương quan thứ hạng với IMDb/Metascore, kèm số cặp hợp lệ sau loại missing CPI/rating; báo toàn bộ và observed-awards-only (hai scope có thể trùng khi mọi record có CPI đều có evidence) |
| Rank Spearman sensitivity | Thứ hạng CPI thay đổi ra sao khi đổi trọng số |
| Top-20 overlap | Giao top lists / kích thước list cấu hình chính (tối đa 20); giữ thứ tự ràng buộc khi có điểm bằng nhau |
| Score/parse/reconciliation status counts | Độ phủ nguồn, thiếu evidence và conflicts; không phải parser accuracy |

Spearman gần 1 và overlap cao mô tả ít thay đổi dưới biến thể đã thử, không xác nhận trọng số đúng. Exact-match từng trường parser là phép đo có nhãn riêng, chỉ có khi được cung cấp annotation phù hợp.

## Tìm số liệu

| Study | Artifact chính |
| --- | --- |
| Semantic | `topic_metrics.json`, `comparison.csv`, `seed_summary.csv`, `seed_stability.csv` khi chạy nhiều seed |
| Ablation | `results.csv`, `summary.csv`, `stability.csv` |
| Sentiment | `metrics.csv`, `summary.csv`, `classification_reports.json` |
| Prestige | `prestige_metrics.json`, `rating_correlations.csv`, `weight_sensitivity.csv` |

Đường dẫn tính từ thư mục run tương ứng. Số dòng/topic/độ phủ và điểm số luôn lấy từ artifacts của run cần báo cáo.
