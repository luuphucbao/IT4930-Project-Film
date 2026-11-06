# Hướng dẫn bàn giao và sử dụng — P04

**Chuyên đề:** Dự báo doanh thu phòng vé và phân loại phim sinh lời cao.  
**Trạng thái:** Đã thử mô hình, tối ưu và đánh giá phương án Huber/Logistic trên test hồi cứu; chưa bàn giao mô hình.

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
| `src/04_box_office_prediction/history_audit.py` | Khảo sát lịch sử Star Power và franchise. |
| `src/04_box_office_prediction/tuning.py` | Thử Optuna cho Huber trên các giai đoạn train. |
| `src/04_box_office_prediction/classification_threshold.py`, `classification_selection.py` | Chọn ngưỡng và mô hình phân loại theo thời gian. |
| `src/04_box_office_prediction/error_analysis.py`, `feature_importance.py` | Phân tích sai số và đóng góp đặc trưng. |
| `src/04_box_office_prediction/requirements-p04.txt` | Các phiên bản thư viện bổ sung đã dùng. |
| `src/04_box_office_prediction/inspect_data.py` | Chạy kiểm tra và các thử nghiệm hiện tại. |
| `tests/test_04_box_office_prediction/` | Kiểm thử tạo nhãn ROI, chọn ngưỡng, chia dữ liệu và xử lý thiếu. |

## 2. Chạy kiểm tra dữ liệu

Trước tiên chuẩn bị dữ liệu P01, P03 và giải nén gói P02 theo hướng dẫn liên kết ở mục 4. Từ thư mục gốc, dùng môi trường Python đã tạo:

Git Bash trên Windows:

```bash
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe -m pip install -r src/04_box_office_prediction/requirements-p04.txt
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.inspect_data
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q
```

Chương trình kiểm tra bàn giao P02, đọc bảng P03, đối chiếu định danh, chia dữ liệu, xử lý thiếu và đánh giá mô hình hồi quy, phân loại trên validation. Các bảng và mô hình nằm trong bộ nhớ; lệnh chưa lưu mô hình. Đường dẫn P02 và mốc năm mặc định nằm trong `config.py`.

Requirements P04 ghi các phiên bản đã dùng trên máy phát triển; chưa kiểm thử cài đặt mới trên mọi hệ điều hành và phiên bản Python. Chương trình có 25 lượt thử Optuna và cần thư viện tương ứng. Để chạy thêm so sánh các mô hình qua ba giai đoạn train, thêm `--model-selection` vào lệnh `inspect_data`; mỗi mô hình được tối ưu 10 lượt, ngẫu nhiên được cố định.

Trên snapshot đã kiểm tra, Huber ban đầu đạt MAE log **0,6732**, RMSE log **0,8822**, R² log **0,4959** trên 646 phim validation. Huber chọn bằng Optuna qua ba giai đoạn train nội bộ đạt RMSE log **0,8972**, R² log **0,4785** trên validation. Đây là kết quả thực nghiệm hồi cứu.

Phân loại dùng ROI = (revenue - budget) / budget ≥ 2,5. Logistic với ngưỡng 0,25 chọn theo F1 trên train nội bộ đạt precision **0,4960**, recall **0,6981**, F1 **0,5799**, average precision **0,5699** trên validation. Mốc dự đoán tất cả phim ROI cao đạt F1 **0,5818**; cần cân nhắc số phim bỏ sót và chọn nhầm. Cột `pr_auc` trong một số đầu ra là `average_precision_score`.

So sánh Optuna 10 lượt/mô hình trên ba giai đoạn train cho RMSE trung bình: Huber ban đầu **1,3449**, Huber tối ưu **1,3225**, LightGBM **1,3401**, CatBoost **1,3194**. CatBoost đứng đầu theo quy tắc chọn trên train, nhưng trên validation đạt RMSE **0,9177**, so với **0,8822** của Huber ban đầu. Phân loại chọn Logistic theo average precision trung bình trên train **0,4052**; validation đạt average precision **0,5696** và F1 **0,5790** ở ngưỡng 0,25. Mô hình và ngưỡng dùng cùng các giai đoạn nội bộ để chọn, nên điểm nội bộ có thể lạc quan.

Phương án Huber ban đầu và Logistic với ngưỡng 0,25 đã được đánh giá trên **492 phim test hồi cứu**: Huber có MAE log **0,7283**, RMSE log **1,0298**, R² log **0,4883**; Logistic đạt precision **0,6263**, recall **0,6331**, F1 **0,6297**, average precision **0,6952** (TN 109, FP 105, FN 102, TP 176). Tỷ lệ ROI cao trên test là 278/492; dự đoán tất cả ROI cao có F1 khoảng **0,7221** nhưng không nhận diện phim ROI thấp. Vì test đã được xem, việc thay đổi mô hình sau đó cần ghi nhận giới hạn khi đánh giá lại; nên tìm dữ liệu độc lập mới cho đánh giá cuối tiếp theo.

Permutation importance và thử bỏ nhóm đặc trưng cho thấy mô hình phụ thuộc đáng kể vào ngân sách trong snapshot này; đây không phải bằng chứng quan hệ nhân quả. Validation đã được dùng lặp lại cho các thử nghiệm. Mười lăm trường hợp kiểm thử về nhãn ROI, chọn ngưỡng, chia dữ liệu, xử lý thiếu và luồng so sánh bằng dữ liệu giả đã đạt. Nếu pytest không ghi được cache trên máy phát triển, có thể thêm `-p no:cacheprovider` vào lệnh pytest.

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

Star Power và franchise mới được khảo sát, chưa đưa vào mô hình. Năm phát hành trước chưa chứng minh doanh thu lịch sử hay mapping đã sẵn có trước cutoff; franchise có độ phủ thấp. Cần đối chiếu hợp đồng P02 và làm việc với nhóm trước khi thêm đặc trưng.

Các mục cần bổ sung: rà soát dữ liệu và sai số, kiểm thử thêm, cải thiện mô hình với quy trình đánh giá phù hợp, lưu mô hình, `BoxOfficePredictor`, đầu ra P09/P10, biểu đồ, pipeline tái lập và báo cáo.
