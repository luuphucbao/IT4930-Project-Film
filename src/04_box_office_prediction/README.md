# P04 — Chuẩn bị dữ liệu dự báo doanh thu

**Trạng thái:** Đã thử mô hình và đánh giá Huber/Logistic trên test hồi cứu; đang kiểm thử và cải thiện. Chưa bàn giao mô hình.

## File hiện có

| File | Nhiệm vụ |
| --- | --- |
| `config.py` | Đường dẫn dữ liệu và mốc năm của thực nghiệm. |
| `data.py` | Chọn phim lịch sử, tách đầu vào và mục tiêu, chia tập theo thời gian. |
| `data_checks.py` | Báo cáo dữ liệu thiếu, đối chiếu ngân sách và cảnh báo định danh. |
| `preprocessing.py` | Tạo bộ điền trung vị kèm cột đánh dấu thiếu. |
| `baseline.py` | Huấn luyện và đánh giá Dummy, Ridge trên tập validation. |
| `classification.py` | Tạo nhãn ROI ≥ 2,5 và đánh giá baseline phân loại. |
| `experiments.py` | So sánh mô hình hồi quy và phân loại. |
| `feature_audit.py` | Kiểm tra đặc trưng P02 và độ phủ franchise. |
| `history_audit.py` | Khảo sát lịch sử Star Power và franchise. |
| `tuning.py` | Thử Optuna cho Huber theo các giai đoạn trong train. |
| `classification_threshold.py`, `classification_selection.py` | Chọn ngưỡng và so sánh phân loại theo thời gian. |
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

Với snapshot đã kiểm tra: 4.036 phim lịch sử ứng viên; train 2.898, validation 646, test 492. Trên validation, Huber ban đầu đạt RMSE log 0,8822 và R² log 0,4959. Trên test hồi cứu, Huber đạt RMSE log 1,0298 và R² log 0,4883; Logistic với ngưỡng 0,25 đạt precision 0,6263, recall 0,6331, F1 0,6297 và average precision 0,6952. Kết quả phụ thuộc dữ liệu và cấu hình; test đã được xem nên cần ghi nhận giới hạn khi cải thiện và đánh giá lại.

## Giới hạn và việc tiếp theo

Các đặc trưng P02 là ứng viên hồi cứu, chưa được chứng nhận có sẵn trước công chiếu. Cần duy trì cảnh báo về định danh, độ thiếu và khác biệt nguồn khi xây dựng mô hình.

Star Power và franchise mới được khảo sát, chưa đưa vào mô hình. Cần rà soát dữ liệu, bổ sung kiểm thử, cải thiện mô hình, tạo lớp dự đoán, pipeline tổng thể và báo cáo; xem chi tiết ở tài liệu bàn giao.
