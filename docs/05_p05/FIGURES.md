# Tạo hình từ kết quả đã lưu

`build_figures.py` chỉ đọc artifacts để vẽ lại; không train model, không đọc lại Bronze hoặc tính lại metrics. Mỗi study có module `figures.py` với `build_from_saved(input_dir, output_dir)`; pipelines cũng dùng các hàm vẽ trong module đó khi tạo run.

## Chọn run

```bash
python src/05_nlp_movie_absa/build_figures.py \
  --outputs-root src/05_nlp_movie_absa/outputs/runs/example \
  --runs semantic_study sentiment_study prestige_study
```

Nếu root có ablation tương ứng, thêm `ablations_pilot`. Không truyền `--runs` thì builder yêu cầu cả bốn loại run. Tên `ablations_pilot` là tên lựa chọn được code hỗ trợ; vị trí output của ablation phải tương ứng hoặc gọi Python API `build_run(directory, kind)` để chỉ rõ directory.

## Các hình xuất ra

Đường dẫn dưới đây tính từ thư mục run, mỗi hình có PNG và PDF cùng tên.

| Run | File trong figures/ | Nội dung |
| --- | --- | --- |
| Semantic | `comparison` | Metrics chính giữa các mô hình |
| Semantic | `bertopic_projection` | Projection train khi có BERTopic |
| Semantic | `seed_comparison` | Mean/SD khi có tổng hợp nhiều seed |
| Ablation | `reduction`, `weighting`, `model` | A1, A2, A3 |
| Sentiment | `label_distribution` | Phân bố nhãn theo dataset |
| Sentiment | `sentiment_comparison` | So sánh sentiment metrics |
| Sentiment | `curated_balanced_confusion_seed42` | Confusion matrices cho seed 42; renderer yêu cầu các dòng tương ứng |
| Prestige | `prestige_distribution`, `prestige_top20` | Coverage, phân phối và ranking CPI |
| Prestige | `prestige_ratings`, `prestige_sensitivity` | Liên hệ rating và độ nhạy trọng số |

Với sentiment, giữ seed 42 trong cấu hình chạy vì renderer confusion hiện chọn seed này.

Không giả định số hình luôn cố định: tùy mô hình/seed và artifacts có sẵn. Projection 2D là minh họa, không thay metric trong không gian gốc. Error bars theo seed là sample SD, không phải confidence interval.

## Trạng thái và publish

Builder đọc `manifest.json` và chỉ nhận `status=COMPLETE`. Đây là kiểm tra trạng thái, không phải tự kiểm tra toàn bộ hash hay xác nhận policy hiện hành giống policy của run. Kiểm tra provenance trước khi dùng hình cho báo cáo.

Mỗi run dựng hình trong staging rồi publish; lỗi renderer trước publish giữ hình/manifest cũ. Các run chạy tuần tự, không phải một giao dịch chung: run trước đã publish vẫn được giữ nếu run sau lỗi. Sau publish, inventory/hash của run và aggregate manifest liên quan được cập nhật. Metrics/labels gốc không được tính lại.

## Đưa vào báo cáo

Ưu tiên PDF cho LaTeX và PNG cho slide/tài liệu cần raster. Dùng đường dẫn tương đối với root build báo cáo, ví dụ:

```tex
\begin{figure}[htbp]
  \centering
  \includegraphics[width=\textwidth]{src/05_nlp_movie_absa/outputs/runs/example/semantic_study/figures/comparison.pdf}
  \caption{So sánh mô hình trên cùng corpus và protocol đã ghi trong manifest.}
\end{figure}
```

Caption cần nêu dataset/split, seed aggregation và ý nghĩa coverage. Không đổi tên hình hoặc caption để trình bày kết quả một run như kết quả của run khác.
