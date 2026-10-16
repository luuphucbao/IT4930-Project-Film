# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — P07

> **Chuyên đề:** Collaborative Filtering bằng Funk-SVD trên MovieLens 32M
> **Phụ trách:** Nguyễn Hoàng Anh (MSSV: 202416121)
> **Trạng thái:** Đã triển khai pipeline; xác nhận lại kết quả và artifact trên môi trường nhận bàn giao trước khi tích hợp.

---

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

| Sản phẩm | Đường dẫn | Chức năng / ghi chú |
|---|---|---|
| Mã nguồn mô hình | `src/07_collaborative_svd/model.py` | Bias-aware Funk-SVD, API dự đoán và gợi ý |
| Đọc nguồn dữ liệu | `src/07_collaborative_svd/data.py` | DuckDB read-only, xử lý theo batch và ánh xạ MovieLens ID qua Gold |
| Pipeline | `src/07_collaborative_svd/run_all.py` | Chạy audit, huấn luyện, đánh giá và sinh biểu đồ |
| Bộ kiểm thử | `tests/test_07_collaborative_svd/` | Kiểm tra ánh xạ dữ liệu, mô hình và backend SciPy Sparse |
| Audit dữ liệu | `src/07_collaborative_svd/artifacts/source_audit.json` | Số dòng hợp lệ, mapping thành công và ID chưa ánh xạ; được cập nhật khi chạy pipeline |
| Mô hình đã huấn luyện | `src/07_collaborative_svd/artifacts/svd_model.npz` | File sinh ra bởi pipeline; bị loại khỏi Git vì là artifact nhị phân |
| Metrics dự đoán điểm | `src/07_collaborative_svd/artifacts/metrics.json` | RMSE, MAE, cấu hình và thông tin huấn luyện |
| So sánh baseline | `src/07_collaborative_svd/artifacts/baseline_comparison.json` | Funk-SVD so với global-mean baseline trên cùng tập kiểm thử |
| Ranking evaluation | `src/07_collaborative_svd/artifacts/ranking_sampled_negatives.json` | HitRate@K, NDCG@K và Precision@K theo giao thức negative sampling |
| Biểu đồ chẩn đoán | `outputs/figures/` | RMSE theo epoch, phân phối bias và heatmap latent factors |

**Snapshot dữ liệu của lần audit trước:** 32.000.204 rating nguồn, trong đó 31.995.478 sự kiện ánh xạ được qua cầu nối Gold và 4.726 sự kiện chưa ánh xạ. Đây là số liệu của snapshot đó, không phải hằng số của pipeline; `source_audit.json` sẽ được sinh lại khi chạy pipeline.

### Cách có file mô hình đã huấn luyện

`svd_model.npz` không được commit lên Git.

**Cách 1 — Tải mô hình đã huấn luyện:**  
Tải file `svd_model.npz` từ [Google Drive của nhóm](https://drive.google.com/file/d/1h153rJmKP2dClJT2-OoMalzqeO5f-S1q/view?usp=drive_link), sau đó đặt tại `src/07_collaborative_svd/artifacts/svd_model.npz` trong thư mục gốc repository. Cách này giúp P09 sử dụng đúng mô hình đã được bàn giao.

**Cách 2 — Tự huấn luyện lại:**  
Nếu không có file mô hình, hãy chuẩn bị dữ liệu nhóm theo đúng cấu trúc repository và chạy pipeline tại Mục 2.3 để tạo mô hình mới.

Khi bàn giao mô hình qua Google Drive, cần ghi kèm phiên bản dữ liệu, cấu hình huấn luyện và các file JSON metrics tương ứng.

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

### 2.1. Yêu cầu môi trường

- Python 3.12.
- Cài các thư viện trong `requirements.txt`; Numba được dùng để tăng tốc huấn luyện dữ liệu lớn.
- Dữ liệu nhóm cần có tại `data/01_bronze/bronze_raw_movielens_ratings.parquet`, `data/03_gold/dim_movie.parquet` và `data/03_gold/fact_movie_ratings.parquet`.

### 2.2. Cài đặt môi trường

Chạy từ thư mục gốc repository:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2.3. Tạo/cập nhật mô hình và toàn bộ đầu ra

```powershell
.\.venv\Scripts\python.exe -m src.07_collaborative_svd.run_all
```

Lệnh này chạy audit, huấn luyện Funk-SVD, đánh giá baseline, đánh giá ranking và tạo lại các biểu đồ. Pipeline dừng nếu thiếu dữ liệu đầu vào hoặc một bước không thành công. Thời gian chạy phụ thuộc phần cứng, dữ liệu và cấu hình; không coi một thời lượng cố định là bảo đảm.

### 2.4. Chạy kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_07_collaborative_svd -q
```

Có thể dùng `pytest tests/test_07_collaborative_svd -q` sau khi đã kích hoạt đúng môi trường và đảm bảo gốc repository được thêm vào `sys.path` như thiết lập ở đầu các file test.

### 2.5. Nạp mô hình và dự đoán điểm phim

**Chạy pipeline ở Mục 2.3 trước**, vì file mô hình bị loại khỏi Git và không có sẵn chỉ bằng thao tác clone/pull.

```python
from importlib import import_module
from pathlib import Path

SVDMovieRecommender = import_module(
    "src.07_collaborative_svd.model"
).SVDMovieRecommender

model_path = Path("src/07_collaborative_svd/artifacts/svd_model.npz")
model = SVDMovieRecommender.load(model_path)

# Minh họa bằng ID đã có trong model; dùng ID canonical movie_key của pipeline.
user_id = int(model.user_ids[0])
movie_id = int(model.movie_ids[0])
predicted_rating = model.predict(user_id=user_id, movie_id=movie_id)
print(f"Predicted rating: {predicted_rating:.3f}")
```

`predict()` trả về một giá trị `float`. Người dùng/phim chưa có trong train có hạn chế cold-start. Khi tích hợp P09, cần thống nhất hệ định danh: `movie_id` mà mô hình nhận là khóa phim canonical `movie_key`, không mặc nhiên là MovieLens external movie ID.

### 2.6. Tạo danh sách phim đề xuất

```python
candidate_movie_ids = [int(movie_id) for movie_id in model.movie_ids]
recommendations = model.recommend_for_user(
    user_id=user_id,
    candidate_movie_ids=candidate_movie_ids,
    top_k=10,
    exclude_movie_ids=[],
)
for recommendation in recommendations:
    print(recommendation)
```

Trong tích hợp thực tế, hãy truyền các phim đã xem/đánh giá vào `exclude_movie_ids` nếu không muốn đề xuất lại. Candidate IDs phải cùng hệ định danh với mô hình.

## 3. Quy Cách Lược Đồ & Ràng Buộc Dữ Liệu (Data Contract & Notes)

- Nguồn ratings mặc định: `data/01_bronze/bronze_raw_movielens_ratings.parquet`.
- Cầu nối ánh xạ đã được xác nhận bởi P01: `data/03_gold/fact_movie_ratings.parquet`; `data/03_gold/dim_movie.parquet` được dùng trong audit. Không tự tạo `movie_key` cho sự kiện chưa ánh xạ.
- DuckDB được mở ở chế độ `read_only=True` khi dùng file cơ sở dữ liệu. Với Parquet, DuckDB in-memory đọc file nguồn theo batch.
- Code dùng `scipy.sparse.coo_matrix` theo batch để biểu diễn các tương tác quan sát được, không materialize ma trận user-item dày toàn phần. Các sự kiện trùng tọa độ phải được giữ như các rating event riêng biệt.
- Funk-SVD gồm global mean, user bias, item bias và 64 latent factors theo cấu hình mặc định; SGD có regularization L2.
- `metrics.json` chứa kết quả dự đoán điểm; ranking metrics ở `ranking_sampled_negatives.json` dùng negative sampling. Khi so sánh, phải giữ cùng giao thức và cùng số lượng negative samples.
- Các số liệu, JSON và biểu đồ được tạo lại bởi pipeline. Không giả định số dòng, kích thước file hoặc metrics không đổi khi nguồn dữ liệu được cập nhật.
- Nếu một rating không ánh xạ được sang `movie_key`, hãy xem thống kê trong `source_audit.json`; không gán khóa giả để tăng coverage.

## 4. Tài Liệu Nghiên Cứu Chi Tiết (Deep-Dive References)

- `src/07_collaborative_svd/model.py`: thuật toán Funk-SVD, bias và API mô hình.
- `src/07_collaborative_svd/data.py`: mở nguồn dữ liệu, chuẩn hóa lược đồ và chia batch.
- `src/07_collaborative_svd/cli.py`: huấn luyện và ghi metrics.
- `src/07_collaborative_svd/run_all.py`: pipeline điều phối tổng thể.
- `src/07_collaborative_svd/evaluate_baseline.py`: đánh giá so sánh baseline.
- `src/07_collaborative_svd/evaluate_sampled_ranking.py`: đánh giá Top-K theo sampled negatives.
- `tests/test_07_collaborative_svd/`: bộ kiểm thử tự động.
- `docs/07_p07_report_section.tex` và `BaoCao_TongKet_IT4930.tex`: chương P07 trong báo cáo học thuật tổng hợp.
