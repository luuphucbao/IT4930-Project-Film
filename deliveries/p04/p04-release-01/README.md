# Gói bàn giao P04

**Nguyễn Đức Nguyên - 202416305.** GBDT hồi cứu được nhóm chọn để bàn giao, không phải bản đã đạt toàn bộ tiêu chí hiệu năng. ZIP và file `.sha256.json` đi cùng nhau; không sửa trực tiếp nội dung ZIP.

## Dùng từ repository

Từ thư mục gốc sau khi cài `src/04_box_office_prediction/requirements-p04.txt`:

```python
import importlib
Predictor = importlib.import_module("src.04_box_office_prediction.predictor").BoxOfficePredictor
p = Predictor().for_input_profile("sparse")  # Ví dụ nhập tay thiếu credits.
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

252 test P04 đạt tại công việc 5; lượt tích hợp trước có 288 test, lượt sửa đầu vào có 293 test P04/dashboard đạt. Dashboard là mã trong repository, không nằm trong runtime tối thiểu của ZIP này. Xem [README P04](../../../docs/04_p04/README.md), [báo cáo](../../../docs/04_p04/BAO_CAO_P04.md) và [JSON](../../../docs/04_p04/ket_qua_validation.json) để biết bằng chứng mới nhất.

## Hai profile sau khi sửa đầu vào

- `BoxOfficePredictor()` dùng `complete` cho bộ đặc trưng đầy đủ. Dashboard có chế độ chọn phim theo tên/năm để nạp metadata P01–P03; doanh thu thật chỉ đọc riêng sau dự đoán để đối chiếu.
- `BoxOfficePredictor().for_input_profile("sparse")` dùng model học riêng cho đầu vào thiếu credits. Profile này không sử dụng lịch sử nhân sự/franchise hoặc số đếm credits. Không tự gán số diễn viên để làm tăng doanh thu dự đoán.
- Cả hai profile có đầu ra doanh thu, khoảng dự báo và ba xác suất, cùng TreeSHAP giải thích đúng cây. ZIP chạy được không cần dữ liệu nguồn; catalog cần nguồn tại máy.

Trên 646 phim, đầu vào cơ bản có RMSE log giảm 1,7242 → 0,8920; MdAPE 79,66% → 47,22%; MAE 156,06 → 90,10 triệu USD. Profile đầy đủ giữ RMSE log 0,7875, MdAPE 45,21%. Đã chặn franchise fact chưa đối chiếu và fit lại lịch sử trên train sạch; trọng số cây đầy đủ không đổi. Một số AP/ROC/Brier đầy đủ thay đổi nhỏ; vài AP của profile thiếu giảm nhẹ dù F1/Brier tốt hơn. Không cam kết mọi chỉ số tăng, đạt mục tiêu đề xuất hay dự báo chính xác một phim mới.

Model version hiện tại có hậu tố `/input-repair-v1`; profile thiếu có hậu tố `/sparse`. Xem `input_repair` trong JSON cho bảng so sánh, augmentation cùng fold, hiệu chỉnh train/OOF và coverage thực nghiệm. Không đưa doanh thu thật, ROI hoặc rating vào mapping đầu vào.
