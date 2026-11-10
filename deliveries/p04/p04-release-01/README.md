# Bàn giao mô hình P04

ZIP chứa hai pipeline đã huấn luyện, mã dự đoán và manifest; không chứa dữ liệu phim gốc. Trước khi giải nén, kiểm tra ZIP từ thư mục chứa ZIP và file checksum trong PowerShell:

```powershell
$zip = 'p04-release-01-team.zip'
$checksum = Get-Content -Raw -Encoding utf8 ($zip + '.sha256.json') | ConvertFrom-Json
if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $checksum.sha256) { throw 'ZIP checksum mismatch' }
```

Giải nén vào thư mục mới. Trong thư mục đã giải nén, kiểm tra trước khi import `predictor` hay nạp model:

```powershell
$manifest = Get-Content -Raw -Encoding utf8 'manifest.json' | ConvertFrom-Json
if ((Get-FileHash 'training_plan.joblib' -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.bundle_sha256) { throw 'Model checksum mismatch' }
if ((Get-FileHash 'predictor.py' -Algorithm SHA256).Hash.ToLowerInvariant() -ne $manifest.predictor_sha256) { throw 'Predictor checksum mismatch' }
```

Checksum kiểm tra thay đổi, không xác thực người gửi. Chỉ nạp file joblib từ nguồn tin cậy vì pickle có thể thực thi mã.

Phiên bản Python và thư viện đã dùng được ghi trong `manifest.json`. Cài môi trường trong thư mục đã giải nén bằng `python -m pip install -r requirements-inference.txt`, sau đó chạy Python:

```python
from predictor import BoxOfficePredictor
predictor = BoxOfficePredictor('training_plan.joblib')
movie = {'budget_usd': 12000000, 'runtime_minutes': 110, 'release_month': 6, 'genre_count': 2, 'cast_count': 10, 'director_count': 1, 'lead_cast_count': 5, 'competition_density_snapshot': None}
print(predictor.predict_one_raw(movie))
```

Ngân sách là USD danh nghĩa, thời lượng tính bằng phút, tháng từ 1 đến 12. Các số lượng là số nguyên không âm; diễn viên chính tối đa 5. Giá trị thiếu có thể được điền theo train và được báo trong kết quả. Xem README P04 trong repository để biết đầy đủ định nghĩa đầu vào và báo cáo.

Kết quả là hồi cứu: chưa xác minh đặc trưng P02 sẵn có trước công chiếu. Doanh thu và ROI dùng hai mô hình riêng; điểm ROI không mặc nhiên là xác suất đã hiệu chỉnh. Validation đã được xem nhiều lần; test cũ đã được xem.
