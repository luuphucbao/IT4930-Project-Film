# Sentiment và prestige studies

Hai study chạy độc lập, không yêu cầu topic models hoặc mapping MovieLens–OMDb trước khi chạy.

## Sentiment: dữ liệu và nhãn

Annotation directory chứa:

| File | Vai trò |
| --- | --- |
| `sentiment_random_sample.csv` | Mẫu tag được lấy ngẫu nhiên theo thiết kế lấy mẫu |
| `sentiment_curated_balanced.csv` | Mẫu tuyển chọn có chủ đích để tăng hỗ trợ các lớp |
| `annotation_review.json` | Ghi nhận review/hash khi được cung cấp |
| `annotation_changes.csv`, `review_queue.csv` | Hồ sơ thay đổi/review khi có |

CSV dùng cho runner cần các cột `tag`, `tag_key`, `label`, `annotation_source`, `review_status`; khi validation, key được tính lại bằng hard normalization nền từ tag. Nhãn hợp lệ là `negative`, `neutral`, `positive`, mô tả ý kiến khen/chê tác phẩm. Mood hoặc chủ đề tiêu cực không tự mang nhãn negative. Bảo toàn provenance qua `annotation_source`, `review_status` và nhãn gốc khi chỉnh annotation.

Hai tập phải không giao hard key; `merged_samples` là tập ghép, không phải test độc lập với hai tập thành phần. Người vận hành cần kiểm tra annotation khi đổi nguồn/định nghĩa nhãn. Trạng thái USER_REVIEWED được suy từ review của các dòng, không suy từ manifest COMPLETE.

Candidate selection có thể được hỗ trợ bởi model/keywords, nhưng phải ghi lại sampling bias và không coi prediction là gold label. Balanced selection khác phân bố tag tự nhiên; lớp ít mẫu khiến metric biến động mạnh.

## Sentiment: mô hình và chạy

```bash
python src/05_nlp_movie_absa/run_baseline.py --studies sentiment \
  --annotation-dir data/p05_sentiment_annotation \
  --sentiment-seeds 11 42 73 \
  --outputs-root src/05_nlp_movie_absa/outputs/runs/sentiment_example
```

| Phương pháp | Cách hoạt động |
| --- | --- |
| VADER | Compound ≥ 0.05 là positive, ≤ −0.05 là negative, còn lại neutral |
| `most_frequent` | Chọn lớp phổ biến nhất trên train |
| `tfidf_logreg` | Word TF-IDF unigram/bigram + balanced logistic regression |
| `minilm_logreg` | Frozen encoder + balanced logistic regression; không fine-tune encoder |

Mặc định mỗi tập được chia stratified 75/25 theo hard key cho từng seed. Nếu cung cấp cột `split` hợp lệ (`train`/`test`), code dùng split đó và kiểm tra leakage. Renderer confusion hiện dùng seed 42; giữ seed này trong `--sentiment-seeds` khi chạy pipeline đầy đủ. TF-IDF/head chỉ học train. Frozen embeddings dùng chung, không học từ nhãn test. Báo accuracy, Macro-F1, balanced accuracy, MCC, chỉ số từng lớp, support và confusion matrix.

Đọc `metrics.csv`, `summary.csv`, `classification_reports.json`, `test_predictions.csv`, `errors_for_review.csv` cùng split CSV/checkpoints. Review lỗi và kiểm tra leakage trước khi kết luận. Các ghi chú review hay audit nghiệm thu bổ sung không tự được tái tạo đầy đủ bởi runner.

## Prestige: công thức và nguồn

```bash
python src/05_nlp_movie_absa/run_baseline.py --studies prestige \
  --bronze-dir data/01_bronze \
  --outputs-root src/05_nlp_movie_absa/outputs/runs/prestige_example
```

Đọc OMDb title/year/Awards/IMDb/TMDB ID; Wikipedia Oscar title/year/wins/nominations; TMDB title/original_title/release_date để bổ sung alias cùng năm.

Cinematic Prestige Index là điểm heuristic. Công thức sau **chỉ áp dụng khi có evidence sử dụng được**; nếu không, `prestige_index` là null/NaN:

```text
CPI = base + sum_a weight_a × [ln(1 + wins_a) + nomination_weight × ln(1 + nonwinning_nominations_a)]
```

| Tham số | Giá trị cấu hình mặc định |
| --- | ---: |
| Base | 10 |
| Nomination weight | 0.25 |
| Oscar | 10 |
| Palme d'Or, Golden Lion, Golden Bear | 8 |
| BAFTA | 7 |
| Golden Globe | 6 |
| Emmy | 4 |
| Giải không xác định danh tính | 1 |

Config thuộc `AwardsConfig`; danh mục giải ở `scoring.py`. Trọng số không phải chuẩn chính thức hoặc tham số đã được hiệu chuẩn từ gold ranking.

Regex tách giải có tên khỏi tổng generic. Counts không biết giữ null. Wikipedia nominations được coi là tổng có gồm wins nên trừ wins để lấy nonwinning nominations. Không cộng Oscar từ hai nguồn. Generic totals được trừ counts đã biết khi là inclusive total; `Another` được xem là additional. Dữ liệu mâu thuẫn được gắn cờ thay vì âm thầm cộng.

## Đối soát và review nguồn

Chỉ ghép exact normalized title/year hoặc alias TMDB cùng năm. Candidate mơ hồ, duplicate xung đột, counts không hợp lệ và source conflicts được audit. Năm ceremony không tự thay thế năm phim. Khi hai nguồn bất đồng, pipeline giữ OMDb evidence và quarantine Wikipedia counts tương ứng.

```bash
python -m src.05_nlp_movie_absa.studies.prestige.source_audit \
  --bronze-dir data/01_bronze \
  --output-dir src/05_nlp_movie_absa/outputs/runs/source_audit_example
```

Audit tự tính phạm vi năm, dòng không có title/year, match/conflict và lý do không match. Chỉ kết luận trên phiên bản nguồn đã kiểm tra; tỷ lệ match thấp có thể do thiếu giao nguồn, alias hoặc năm khác nhau. Không coi mọi unmatched là lỗi, cũng không coi chúng đều đã được xác minh đúng.

Khi cần kiểm tra nguồn công khai, lưu URL, thời điểm, căn cứ nhận diện và quyết định gắn với snapshot. Không ghi hard-code tên/ID phim để cưỡng chế kết quả cho các nguồn tương lai. Bổ sung nguồn mới vào scoring cần version/provenance và kiểm tra đếm trùng.

## Diễn giải CPI

`missing_award_evidence` có `prestige_index=null/NaN` và `has_award_evidence=False`, không chứng minh không có giải. Base 10 chỉ áp dụng cho record có số đếm dùng được; số 0 được nêu rõ khác với chưa biết. Evidence một phần có xung đột giữ điểm và `needs_review_partial_evidence`; không gộp nhóm này với missing. Ranking/histogram loại CPI thiếu; correlation loại cặp thiếu CPI hoặc rating và báo số mẫu còn lại. Hiển thị missing là “Chưa có dữ liệu giải thưởng”; không tự điền 0, -1 hay 10. Scoring version lưu trong bảng và manifest để phân biệt các run khác quy tắc missing. CPI là điểm trên evidence đã khai báo, không phải accuracy hoặc thước đo nghệ thuật đã được xác nhận. Correlation rating là mô tả, không phải quan hệ nhân quả. Độ nhạy trọng số phải đọc cùng coverage; ít evidence thuộc một award tier có thể làm ranking ít đổi dù trọng số thay nhiều.

Đọc `movie_prestige.csv`/Parquet, `prestige_ranking.csv`, `prestige_metrics.json`, `oscar_reconciliation_audit.csv`, `rating_correlations.csv` và `weight_sensitivity.csv`. Exact-match chất lượng parser chỉ đo khi có annotation số đếm được kiểm tra; runner CPI hiện tại không tự chạy phép đo này. Sentiment và Awards là dữ liệu hậu phát hành; không dùng làm đặc trưng tiền phát hành mà không xét thời điểm khả dụng.
