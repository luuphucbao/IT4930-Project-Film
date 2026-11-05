# Hướng dẫn bàn giao và sử dụng — P04

**Chuyên đề:** Dự báo doanh thu phòng vé và phân loại phim sinh lời cao.  
**Trạng thái:** Đã chạy thử hồi quy và phân loại trên validation; chưa tối ưu hoặc bàn giao mô hình.

## 1. Sản phẩm hiện có

| File | Chức năng |
| --- | --- |
| `src/04_box_office_prediction/config.py` | Đường dẫn đầu vào và mốc chia theo năm. |
| `src/04_box_office_prediction/data.py` | Chọn phim lịch sử, tách đặc trưng và mục tiêu, chia tập. |
| `src/04_box_office_prediction/data_checks.py` | Báo cáo chất lượng, độ thiếu và cảnh báo định danh. |
| `src/04_box_office_prediction/preprocessing.py` | Tạo bộ điền trung vị và cột đánh dấu giá trị thiếu. |
| `src/04_box_office_prediction/baseline.py` | Huấn luyện Dummy và Ridge, đánh giá trên validation. |
| `src/04_box_office_prediction/classification.py` | Tạo nhãn ROI và đánh giá baseline phân loại. |
| `src/04_box_office_prediction/experiments.py` | So sánh mô hình hồi quy và phân loại trên validation. |
| `src/04_box_office_prediction/feature_audit.py` | Kiểm tra điều kiện đặc trưng và độ phủ franchise P02. |
| `src/04_box_office_prediction/inspect_data.py` | Chạy các bước kiểm tra và xem kết quả chuẩn bị dữ liệu. |

## 2. Chạy kiểm tra dữ liệu

Từ thư mục gốc, với Python 3.10–3.12 và các phụ thuộc trong `requirements.txt`. Trước tiên chuẩn bị dữ liệu P01, P03 và giải nén gói P02 theo hướng dẫn liên kết ở mục 4.

Git Bash trên Windows:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.inspect_data
```

Chương trình kiểm tra bàn giao P02, đọc bảng P03, đối chiếu định danh, chia dữ liệu, xử lý thiếu và đánh giá mô hình hồi quy, phân loại trên validation. Các bảng và mô hình nằm trong bộ nhớ; lệnh chưa lưu mô hình. Đường dẫn P02 và mốc năm mặc định nằm trong `config.py`.

Để chạy thêm ba mô hình GBDT, cài `lightgbm`, `catboost`, `xgboost` vào venv. Lần chạy được kiểm tra dùng lần lượt 4.7.0, 1.2.10, 3.4.1; nếu thiếu thư viện, chương trình báo tên và bỏ qua mô hình tương ứng.

Trên snapshot đã kiểm tra, Ridge đạt MAE log 0,6878, RMSE log 0,9000 và R² log 0,4753 trên 646 phim validation; Dummy đạt lần lượt 1,8909, 2,1286 và -1,9348. Đây là kết quả thực nghiệm hồi cứu, không phải đánh giá trên test; chạy lại để lấy số liệu theo dữ liệu hiện tại.

Phân loại dùng nhãn ROI ≥ 2,5. Trên cùng validation, Logistic Regression đạt precision 0,6562, recall 0,1585, F1 0,2553 và average precision 0,5699. Cột `pr_auc` trong đầu ra hiện được tính bằng `average_precision_score`. Các mô hình GBDT đã chạy với cấu hình ban đầu, chưa tối ưu.

## 3. Quy cách dữ liệu và giới hạn

- Ghép bảng phân tích P03 với 11 đặc trưng ứng viên P02 bằng `movie_key`, kiểm tra quan hệ một-một. Giữ `source_snapshot_id` và `feature_version` trong metadata.
- Mục tiêu hồi quy hiện tại là `log1p(revenue)` với doanh thu danh nghĩa; không dùng doanh thu, ROI, đánh giá hay giải thưởng làm đặc trưng đầu vào.
- Snapshot đã kiểm tra có 4.208 phim P03: tạm cách ly 14 phim archive có cảnh báo định danh và tách 158 phim năm 2026 vì doanh thu có thể chưa chốt. Còn 4.036 phim lịch sử ứng viên. Quy tắc này cần được rà soát lại khi nguồn thay đổi.
- Mốc thử nghiệm: train đến 2001, validation 2002–2009, test 2010–2025. Snapshot hiện tại lần lượt có 2.898, 646 và 492 phim. Đây là điều chỉnh so với kế hoạch gốc do dữ liệu 2021–2025 thưa; train và các tập đánh giá cũng khác thành phần nguồn.
- `SimpleImputer` học trung vị và cột đánh dấu thiếu trên train; validation/test chỉ dùng kết quả đã học. Các phép so sánh mô hình sau này cần thực hiện xử lý thiếu bên trong pipeline của từng lượt huấn luyện.
- P02 công bố các đặc trưng ở trạng thái `CANDIDATE_UNVERIFIED`, với `predictive_status=NOT_AVAILABLE`. Thiếu bằng chứng lịch sử quan sát trước thời điểm dự báo; kết quả hiện chỉ phù hợp mô tả thực nghiệm hồi cứu, chưa chứng nhận dự báo trước công chiếu.

## 4. Tài liệu liên quan và việc tiếp theo

- [Bàn giao P01](../01_p01/README.md): hồ dữ liệu và bảng Gold.
- [Bàn giao P02](../02_p02/README.md), [hợp đồng P02](../02_p02/03_handoff_contract.md): candidate features, nguồn và temporal audit.
- [Bàn giao P03](../03_p03/README.md), [các vấn đề dữ liệu P03](../03_p03/P03_DATA_ISSUES.md): bảng phân tích và cảnh báo định danh.

Các mục cần bổ sung: phân tích sai số, tối ưu mô hình, đặc trưng Star Power và franchise được kiểm tra theo thời gian, API bàn giao P09/P10, kiểm thử, biểu đồ và báo cáo. Cập nhật mục 1–3 khi các sản phẩm này được hoàn thành.
