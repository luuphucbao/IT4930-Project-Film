# P04 — Chuẩn bị dữ liệu dự báo doanh thu

**Trạng thái:** Đã xây dựng bước kiểm tra và chuẩn bị dữ liệu cho thực nghiệm hồi quy. Chưa huấn luyện mô hình hoặc hoàn thành bài toán phân loại.

## File hiện có

| File | Nhiệm vụ |
| --- | --- |
| `config.py` | Đường dẫn dữ liệu và mốc năm của thực nghiệm. |
| `data.py` | Chọn phim lịch sử, tách đầu vào và mục tiêu, chia tập theo thời gian. |
| `data_checks.py` | Báo cáo dữ liệu thiếu, đối chiếu ngân sách và cảnh báo định danh. |
| `preprocessing.py` | Tạo bộ điền trung vị kèm cột đánh dấu thiếu. |
| `inspect_data.py` | Gọi các bước kiểm tra, chuẩn bị và thử tiền xử lý. |

## Chạy kiểm tra

Tại thư mục gốc repository, sau khi chuẩn bị môi trường và dữ liệu theo [hướng dẫn bàn giao P04](../../docs/04_p04/README.md):

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.inspect_data
```

Với snapshot đã kiểm tra: 4.036 phim lịch sử ứng viên; train 2.898, validation 646, test 492. Bộ xử lý thiếu được fit trên train. Kết quả phụ thuộc dữ liệu đầu vào và cấu hình, không cố định khi snapshot thay đổi.

## Giới hạn và việc tiếp theo

Các đặc trưng P02 là ứng viên hồi cứu, chưa được chứng nhận có sẵn trước công chiếu. Cần duy trì cảnh báo về định danh, độ thiếu và khác biệt nguồn khi xây dựng mô hình.

Bước tiếp theo: tổ chức pipeline tiền xử lý và huấn luyện baseline hồi quy; sau đó bổ sung phân loại, mô hình nâng cao, kiểm thử và đánh giá. Cập nhật file này khi từng phần hoàn thành.
