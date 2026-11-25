# Bàn giao P04 — mô hình được chọn, bundle v2

Kiểm tra SHA-256 ZIP rồi giải nén toàn bộ vào thư mục mới. Chỉ nạp joblib từ nguồn tin cậy.

```bash
python -m pip install -r requirements-inference.txt
```

```python
from predictor import BoxOfficePredictor
p = BoxOfficePredictor('training_plan.joblib')
movie = {'year': 2001, 'budget_usd': 12000000, 'runtime_minutes': 110, 'release_month': 6, 'genre': 'Action', 'mpaa': 'PG-13', 'country': 'United States', 'original_language': 'en'}
print(p.predict_one_raw(movie))
tree, X, names = p.get_tree_explainer_bundle('revenue')
# import shap; explanation = shap.TreeExplainer(tree)(X)
```

Các namespace src/ trong ZIP là runtime đi kèm, không cần P01/P02/P03 hay dữ liệu gốc. Ngân sách/doanh thu là USD danh nghĩa. year bắt buộc; năm chưa có CPI cần cpi_multiplier. high_roi_score dùng ROI >= 1; prob_blockbuster dùng ROI >= 2.5. expected_roi_pct là ROI suy ra từ doanh thu điểm, không phải mô hình lợi nhuận ròng. Khoảng P10/P90 được đánh giá coverage thực nghiệm; không bảo đảm 80% cho tương lai. SHAP giải thích raw output của cây, trước hiệu chỉnh. Đây là mô hình hồi cứu. Việc chọn bàn giao không đồng nghĩa đạt toàn bộ tiêu chí hiệu năng; xem performance_acceptance, validation_metrics và remaining_performance_checks trong manifest. Các chỉ số và tiêu chí còn thiếu trong manifest được lấy từ báo cáo của chính bundle, không gán sẵn theo một bộ dữ liệu.
