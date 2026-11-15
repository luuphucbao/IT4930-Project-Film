# Gói bàn giao P04

**Nguyễn Đức Nguyên - 202416305.** GBDT hồi cứu được nhóm chọn để bàn giao, không phải bản đã đạt toàn bộ tiêu chí hiệu năng. ZIP và file `.sha256.json` đi cùng nhau; không sửa trực tiếp nội dung ZIP.

## Dùng từ repository

Từ thư mục gốc sau khi cài `src/04_box_office_prediction/requirements-p04.txt`:

```python
import importlib
Predictor = importlib.import_module("src.04_box_office_prediction.predictor").BoxOfficePredictor
p = Predictor()
result = p.predict_one_raw({"year": 2009, "budget_usd": 25_000_000,
                           "runtime_minutes": 115, "release_month": 7})
print(result["prediction"])
```

Predictor tự kiểm tra checksum và đọc ZIP, không cần artifacts huấn luyện hay dữ liệu P01-P03 để suy luận. Raw bắt buộc năm và ngân sách; năm không có CPI cần hệ số có nguồn rõ ràng. API số nhận 11 cột P02 cũ bằng ánh xạ tên mật độ cạnh tranh, các cột mở rộng thiếu dùng imputer train.

## Dùng độc lập

Kiểm tra SHA-256 ZIP với file JSON, sau đó giải nén vào thư mục mới. Manifest chứa hash model/predictor và phiên bản thư viện. Cài `requirements-inference.txt`; trong thư mục giải nén, import `BoxOfficePredictor` từ `predictor` và truyền đường dẫn `training_plan.joblib`. Chỉ nạp pickle/joblib từ nguồn tin cậy; hash không xác thực người gửi.

Đầu ra doanh thu là USD danh nghĩa; khoảng P10/P90 có coverage thực nghiệm. `high_roi_score` ứng với ROI ≥ 1, `prob_blockbuster` ứng với ROI ≥ 2,5; ROI chưa phải lợi nhuận ròng. TreeSHAP trả cây thật và ma trận phù hợp cho bốn nhiệm vụ, giải thích raw output trước hiệu chỉnh, không phải toàn bộ USD/xác suất cuối.

## Kết quả và giới hạn

Validation 646 phim: RMSE log 0,7875; R² log 0,5982; MAE 83,43 triệu USD; MdAPE 45,21%; F1 bom tấn 0,6275. Hai so sánh F1 chưa đạt: hòa vốn bằng baseline luôn dương, bom tấn thấp hơn Logistic. 19/21 là số phép so sánh đạt, không phải độ chính xác. Validation đã xem nhiều lần, test cũ từng được xem; chưa có đánh giá độc lập mới hay chứng nhận tiền phát hành.

252 test P04 đạt tại công việc 5; lượt tích hợp mới có 288 test P04/dashboard đạt. Phân hệ 3 trong repository đã nối model P04 thật, nhận năm và metadata, trả doanh thu/khoảng dự báo/ROI/ba xác suất; TreeSHAP giải thích cây phần dư log của phim được nhập. Đường cong ngân sách chạy model thật, không dùng công thức giả lập. Model và runtime trong ZIP không thay trọng số khi tích hợp web. Xem [README P04](../../../docs/04_p04/README.md), [báo cáo](../../../docs/04_p04/BAO_CAO_P04.md) và [JSON](../../../docs/04_p04/ket_qua_validation.json) để biết hợp đồng và bằng chứng. Dashboard là mã trong repository, không nằm trong runtime tối thiểu của ZIP này.
