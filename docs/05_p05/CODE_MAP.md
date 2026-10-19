# Bản đồ mã P05

Đường dẫn dưới đây tính từ `src/05_nlp_movie_absa/`.

```text
run_baseline.py                   Điều phối ba study độc lập
run_ablation.py                   Điều phối ablation semantic
build_figures.py                  Vẽ lại từ artifacts
review_run.py                     Nghiệm thu inventory/metrics/checkpoints đã lưu
audit_movie_mapping.py           Audit mapping local theo nhu cầu tích hợp
shared/
  normalization.py                Soft/hard normalization nền, token pattern
  embeddings.py                   Frozen encoder, chunk pooling
  artifacts.py                    JSON, inventory/hash, aggregate manifest
  contracts.py                    Kiểm tra cột bắt buộc
  data_loader.py                  Audit read-only nguồn Lakehouse/Bronze
studies/
  semantic/
    pipeline.py                   Filter → corpus/split → fit → evaluate → publish
    tag_filter.py                 Support, đại diện, aggregate và audit
    tag_policy.py, tag_policy.csv  Ngoại lệ normalization đã duyệt
    corpus.py                     Movie documents, sampling, split, digest
    topic_models.py               Vectorizer, LDA/NMF, BERTopic
    evaluation.py                 Metrics topic trên reference test
    seed_study.py                 Tổng hợp model seeds trên dữ liệu cố định
    reporting.py                  Xuất artifacts và manifest
    figures.py                    Hình semantic
    ablations/
      config.py                   Tham số và validation
      experiment.py               Tập dữ liệu cố định, A1–A3
      reducers.py                 Projection và clustering
      representations.py          Các cách weighting keywords
      metrics.py                  Coherence/geometry/stability
      reporting.py, figures.py    Báo cáo và hình ablation
  sentiment/
    pipeline.py                   Annotation → split → model → metrics/artifacts
    models.py                     Validation, baselines, fitted heads
    figures.py                    Hình sentiment
  prestige/
    pipeline.py                   Reconcile → CPI → correlations/sensitivity
    awards_knowledge.py           AwardsConfig và facade
    awards_regex.py               Regex và đánh giá có nhãn khi được cung cấp
    scoring.py                    Parse, exact reconciliation, điểm thành phần
    evaluation.py                 Correlation mô tả
    contracts.py                  Cấu trúc kết quả
    source_audit.py               Audit coverage và conflict từ nguồn hiện tại
    figures.py                    Hình prestige
```

## Trách nhiệm từng tầng

- Runner xử lý CLI, chọn study, output root và trạng thái tổng hợp; không chứa thuật toán mô hình.
- Pipeline điều phối quy trình và lifecycle của một study. Thuật toán/metrics ở module chuyên trách.
- Shared modules chứa quy tắc/hàm dùng chung; tag policy ngoại lệ nằm riêng trong semantic filter.
- Reporting lưu artifacts; figures chỉ vẽ từ dữ liệu được truyền vào hoặc đọc từ run đã lưu.

`build_figures.py` gọi `build_from_saved(input_dir, output_dir)` của module figures tương ứng, kiểm tra COMPLETE và cập nhật manifests sau publish. Nó không gọi lại pipelines hoặc fit models.

## API và cách đọc

Bắt đầu ở `run_baseline.main()` và `_execute_study()`, rồi sang pipeline study cần tìm hiểu. Đọc `run_ablation.py` cùng `experiment.py` để hiểu đối chứng; đọc `tag_filter.py` cùng `tag_policy.py` để hiểu key/display khác nhau.

Package `05_nlp_movie_absa` bắt đầu bằng số. Có thể chạy entry scripts trực tiếp theo hướng dẫn; khi import trong Python dùng `importlib.import_module("src.05_nlp_movie_absa...")` thay cho câu import có identifier bắt đầu bằng số.

Unit/integration tests nằm trong `tests/test_05_nlp_movie_absa/`. Không dùng số tests hoặc kết quả chạy máy cụ thể làm contract cố định của module.
