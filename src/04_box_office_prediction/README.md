# P04 — Chuẩn bị dữ liệu dự báo doanh thu

**Trạng thái:** Đã chạy thử mô hình hồi quy và phân loại trên validation; chưa tối ưu hoặc đánh giá cuối trên test.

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
| `inspect_data.py` | Gọi các bước kiểm tra, chuẩn bị và thử tiền xử lý. |

## Chạy kiểm tra

Tại thư mục gốc repository, sau khi chuẩn bị môi trường và dữ liệu theo [hướng dẫn bàn giao P04](../../docs/04_p04/README.md):

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.inspect_data
```

Với snapshot đã kiểm tra: 4.036 phim lịch sử ứng viên; train 2.898, validation 646, test 492. Bộ xử lý thiếu được fit trên train. Ridge đạt R² log 0,4753 và RMSE log 0,9000; Logistic Regression đạt average precision 0,5699 trên validation. Test chưa được đánh giá. Kết quả phụ thuộc dữ liệu đầu vào và cấu hình.

## Giới hạn và việc tiếp theo

Các đặc trưng P02 là ứng viên hồi cứu, chưa được chứng nhận có sẵn trước công chiếu. Cần duy trì cảnh báo về định danh, độ thiếu và khác biệt nguồn khi xây dựng mô hình.

Bước tiếp theo: phân tích sai số và tối ưu mô hình; tiếp tục kiểm tra đặc trưng theo thời gian, viết kiểm thử và đánh giá cuối. Cập nhật file này khi từng phần hoàn thành.
