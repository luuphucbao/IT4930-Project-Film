# P04 — Chuẩn bị dữ liệu dự báo doanh thu

**Trạng thái:** Đã chốt phương án huấn luyện hồi cứu Ridge/Logistic và lưu bundle cục bộ; chưa bàn giao mô hình.

## File hiện có

| File | Nhiệm vụ |
| --- | --- |
| `config.py` | Đường dẫn dữ liệu và mốc năm của thực nghiệm. |
| `data.py` | Chọn phim lịch sử, tách đầu vào và mục tiêu, chia tập theo thời gian. |
| `data_checks.py` | Báo cáo dữ liệu thiếu, đối chiếu ngân sách, cảnh báo định danh và kiểm tra đặc trưng P02. |
| `preprocessing.py` | Tạo bộ điền trung vị kèm cột đánh dấu thiếu. |
| `baseline.py` | Huấn luyện và đánh giá Dummy, Ridge trên tập validation. |
| `classification.py` | Tạo nhãn ROI ≥ 2,5 và đánh giá baseline phân loại. |
| `experiments.py` | So sánh mô hình và chạy các nghiên cứu đặc trưng train/validation. |
| `history_audit.py` | Khảo sát lịch sử Star Power và franchise. |
| `tuning.py` | Thử Optuna cho Huber theo các giai đoạn trong train. |
| `classification_selection.py` | Chọn ngưỡng và so sánh phân loại theo thời gian. |
| `error_analysis.py`, `feature_importance.py` | Phân tích sai số và đặc trưng trên validation. |
| `requirements-p04.txt` | Thư viện bổ sung đã dùng trong môi trường P04. |
| `inspect_data.py` | Chạy các bước khảo sát và thử nghiệm hiện tại. |

Các file so sánh phục vụ thực nghiệm và tái lập; giao diện dự đoán bàn giao chưa được xây dựng.

## Chạy kiểm tra

Tại thư mục gốc repository, sau khi chuẩn bị môi trường và dữ liệu theo [hướng dẫn bàn giao P04](../../docs/04_p04/README.md):

```bash
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe -m pip install -r src/04_box_office_prediction/requirements-p04.txt
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.inspect_data
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q
```

Requirements P04 ghi các phiên bản đã dùng trên máy phát triển; chưa kiểm thử cài đặt mới trên mọi hệ điều hành và phiên bản Python.

Thêm `--model-selection` vào lệnh `inspect_data` để tối ưu và so sánh các mô hình trên ba giai đoạn trong train; không dùng test trong bước này.

Chạy các nghiên cứu riêng bằng `python -m src.04_box_office_prediction.experiments` với một trong các cờ `--feature-study`, `--loss-study`, `--roi-study`, `--history-study`, `--franchise-study`. Hai cờ lịch sử chỉ là thí nghiệm hồi cứu ngoài danh sách P02; xem kết quả và giới hạn trong [tài liệu P04](../../docs/04_p04/README.md).

Chạy phương án đã chốt bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --training-plan`. Lệnh fit Ridge cho doanh thu và chọn phương án ROI theo các fold thời gian; snapshot hiện tại chọn Logistic. Lệnh chỉ báo validation, không chạy test. Pipeline tồn tại trong bộ nhớ, chưa lưu. Phương án ROI, ngưỡng và chỉ số được tính lại khi chạy; xem cấu hình và hạn chế trong tài liệu P04.

Dùng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --save-training-plan` để huấn luyện và lưu hai pipeline cùng cấu hình vào một bundle `artifacts/training/training_plan.joblib`. Bundle được Git bỏ qua và không bị ghi đè; chạy lại với `--output <duong-dan-moi>` nếu cần bản khác. Chỉ nạp file joblib từ nguồn tin cậy; xem chi tiết trong tài liệu P04.

Với snapshot đã kiểm tra: 4.036 phim lịch sử ứng viên; train 2.898, validation 646, test 492. Phương án hiện tại đạt RMSE log **0,9000** cho Ridge và F1 **0,5724** cho Logistic trên validation. Trước đó, phương án Huber/Logistic cũ đã được đánh giá trên test hồi cứu; các kết quả test đó không phải kết quả test của phương án hiện tại. Validation đã được dùng lặp lại và test đã được xem; xem chi tiết trong tài liệu P04.

Lần kiểm tra gần nhất: **20 bài kiểm thử P04 đạt**.

## Giới hạn và việc tiếp theo

Các đặc trưng P02 là ứng viên hồi cứu, chưa được chứng nhận có sẵn trước công chiếu. Cần duy trì cảnh báo về định danh, độ thiếu và khác biệt nguồn khi xây dựng mô hình.

Star Power và franchise mới được khảo sát, chưa đưa vào mô hình. Bước tiếp theo là tạo lớp dự đoán từ bundle, pipeline tổng thể, kiểm thử bàn giao và báo cáo; xem chi tiết ở tài liệu bàn giao.
