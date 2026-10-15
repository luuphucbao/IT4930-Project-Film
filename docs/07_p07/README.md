\# 📦 Hướng Dẫn Bàn Giao \& Tiêu Thụ Dữ Liệu — P07



> \*\*Chuyên đề:\*\* Collaborative Filtering bằng Funk-SVD trên MovieLens 32M

> \*\*Phụ trách:\*\* \[Nguyễn Hoàng Anh] (MSSV: 202416121)

> \*\*Trạng thái:\*\* Pipeline đã chạy thành công; sẵn sàng hoàn thiện bàn giao



\## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)



| Sản phẩm | Đường dẫn | Chức năng |

|---|---|---|

| Source code | `src/07\_collaborative\_svd/` | Cài đặt mô hình, đọc dữ liệu và huấn luyện |

| Pipeline | `src/07\_collaborative\_svd/run\_all.py` | Điều phối audit, huấn luyện, đánh giá và tạo biểu đồ |

| Unit tests | `tests/test\_07\_collaborative\_svd/` | Kiểm tra các chức năng của P07 |

| Source audit | `src/07\_collaborative\_svd/artifacts/source\_audit.json` | Kết quả kiểm tra ánh xạ dữ liệu |

| Mô hình đã huấn luyện | `src/07\_collaborative\_svd/artifacts/svd\_model.npz` | Lưu tham số mô hình SVD |

| Metrics | `src/07\_collaborative\_svd/artifacts/metrics.json` | Chỉ số và thông tin đánh giá mô hình |

| Baseline comparison | `src/07\_collaborative\_svd/artifacts/baseline\_comparison.json` | So sánh mô hình với baseline |

| Ranking evaluation | `src/07\_collaborative\_svd/artifacts/ranking\_sampled\_negatives.json` | Kết quả đánh giá xếp hạng bằng negative sampling |

| Diagnostic figures | `outputs/figures/` | Biểu đồ chẩn đoán mô hình |



Các file kết quả được sinh ra khi chạy pipeline. Cần kiểm tra sự tồn tại và kích thước thực tế của từng file trước khi bàn giao.



Lưu ý: thư mục `artifacts/` có thể bị Git bỏ qua. Các file cần thiết cho thành viên tiếp theo phải được chia sẻ theo quy trình lưu trữ của nhóm, không mặc định rằng chúng đã được đẩy lên GitHub.



\## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)



\### 2.1. Yêu cầu môi trường



\- Python 3.12.

\- Các thư viện được khai báo trong `requirements.txt`.

\- Dữ liệu đầu vào được chuẩn bị theo cấu trúc thư mục của dự án.

\- Các bảng Gold cần thiết cho việc kiểm tra ánh xạ phim phải tồn tại trong `data/03\_gold/`.



\### 2.2. Cài đặt môi trường



Chạy từ thư mục gốc của repository:



```powershell

py -3.12 -m venv .venv

.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt

```



\### 2.3. Chạy toàn bộ pipeline P07



```powershell

.\\.venv\\Scripts\\python.exe -m src.07\_collaborative\_svd.run\_all

```



Pipeline thực hiện các bước kiểm tra dữ liệu, huấn luyện Funk-SVD, so sánh baseline, đánh giá xếp hạng và tạo biểu đồ. Nếu một bước thất bại, cần xử lý lỗi trước khi sử dụng kết quả đầu ra.



\### 2.4. Chạy kiểm thử



```powershell

.\\.venv\\Scripts\\python.exe -m pytest tests\\test\_07\_collaborative\_svd -q

```



\### 2.5. Sử dụng mô hình trong Python



Mô hình được lưu tại:


`src/07\_collaborative\_svd/artifacts/svd\_model.npz`


Mô hình đã huấn luyện được lưu tại:

`src/07_collaborative_svd/artifacts/svd_model.npz`

### Nạp mô hình và dự đoán điểm phim

Sử dụng phương thức `SVDMovieRecommender.load()` để nạp mô hình đã lưu. Ví dụ dưới đây lấy một người dùng và một phim có trong mô hình để minh họa cách dự đoán điểm:

```python
from pathlib import Path
from importlib import import_module

SVDMovieRecommender = import_module(
    "src.07_collaborative_svd.model"
).SVDMovieRecommender

model_path = Path(
    "src/07_collaborative_svd/artifacts/svd_model.npz"
)

model = SVDMovieRecommender.load(model_path)

# Chọn ID đã xuất hiện trong mô hình đã huấn luyện.
user_id = int(model.user_ids[0])
movie_id = int(model.movie_ids[0])

predicted_rating = model.predict(
    user_id=user_id,
    movie_id=movie_id,
)

print(f"Predicted rating: {predicted_rating:.3f}")
```

`user_id` và `movie_id` phải dùng cùng hệ định danh với dữ liệu mà mô hình đã được huấn luyện. Trong pipeline P07 hiện tại, cần đặc biệt chú ý việc ánh xạ MovieLens movie ID sang khóa phim chuẩn `movie_key` qua bảng Gold.

Hàm `predict()` trả về một giá trị `float` biểu diễn điểm đánh giá dự đoán. Tham số `clip` mặc định là `True`, cho phép áp dụng giới hạn điểm theo cách triển khai của mô hình.

### Tạo danh sách phim đề xuất

Có thể sử dụng `recommend_for_user()` để xếp hạng các phim ứng viên cho người dùng:

```python
candidate_movie_ids = [
    int(movie_id) for movie_id in model.movie_ids
]

recommendations = model.recommend_for_user(
    user_id=user_id,
    candidate_movie_ids=candidate_movie_ids,
    top_k=10,
    exclude_movie_ids=[],
)

for recommendation in recommendations:
    print(recommendation)
```

Trong tích hợp thực tế, `exclude_movie_ids` nên được cung cấp bằng danh sách phim người dùng đã xem hoặc đã đánh giá nếu mục tiêu là tránh gợi ý lại những phim đó. Các ID phim ứng viên phải thuộc hệ định danh mà mô hình sử dụng.

### Lưu ý khi tích hợp vào P09

- Đảm bảo file `svd_model.npz` đã được chuyển giao và tồn tại tại đường dẫn tương ứng.
- Người dùng hoặc phim chưa có trong mô hình huấn luyện có thể gặp hạn chế cold-start.
- Các ví dụ trên minh họa cách gọi API. Trước khi tích hợp, cần chạy thử với model được bàn giao và xác nhận kiểu dữ liệu đầu vào, đầu ra theo phiên bản code thực tế.




\## 3. Quy Cách Lược Đồ \& Ràng Buộc Dữ Liệu (Data Contract \& Notes)



\### 3.1. Nguồn dữ liệu



P07 sử dụng các sự kiện đánh giá MovieLens 32M từ tầng Bronze:



`data/01\_bronze/bronze\_raw\_movielens\_ratings.parquet`



Hai bảng Gold phục vụ kiểm tra ánh xạ là:



\- `data/03\_gold/dim\_movie.parquet`

\- `data/03\_gold/fact\_movie\_ratings.parquet`



Bảng Gold `fact\_movie\_ratings` cung cấp cầu nối từ MovieLens movie ID sang khóa phim chuẩn `movie\_key`. Các sự kiện đánh giá không ánh xạ được phải được ghi nhận, không tự gán khóa phim giả.



Kết quả kiểm tra mới nhất được ghi tại `source\_audit.json`. Khi dữ liệu thay đổi, cần đọc lại file này thay vì giả định số dòng và số ID luôn cố định.



\### 3.2. Mô hình



Funk-SVD dự đoán điểm đánh giá bằng cách kết hợp trung bình toàn cục, độ lệch của người dùng, độ lệch của phim và tích vô hướng giữa các latent factors.



Mô hình sử dụng tối ưu hóa SGD và regularization L2. Quá trình huấn luyện đọc và xử lý dữ liệu theo batch nhằm hạn chế bộ nhớ sử dụng.



\### 3.3. Đánh giá



Các chỉ số dự đoán điểm được lưu trong `metrics.json`. Kết quả so sánh baseline được lưu riêng trong `baseline\_comparison.json`.



Kết quả ranking trong `ranking\_sampled\_negatives.json` sử dụng giao thức lấy mẫu phim âm. Khi diễn giải kết quả phải ghi rõ số lượng phim âm và cách chọn người dùng; không đồng nhất kết quả ranking với RMSE hoặc MAE.



\### 3.4. Các hạn chế



\- Người dùng hoặc phim chưa xuất hiện trong tập train có thể gặp vấn đề cold-start.

\- Các ID phim không ánh xạ được sang `movie\_key` cần được xử lý theo quy tắc của code.

\- Kết quả phụ thuộc vào cách chia train/test, cấu hình huấn luyện và giao thức đánh giá.

\- Mô hình dự đoán điểm đánh giá không đồng nghĩa với việc mọi đề xuất đều phù hợp với sở thích hiện tại của người dùng.



\## 4. Tài Liệu Nghiên Cứu Chi Tiết (Deep-Dive References)



\- `src/07\_collaborative\_svd/model.py`: thuật toán và API của mô hình.

\- `src/07\_collaborative\_svd/data.py`: đọc và xử lý dữ liệu.

\- `src/07\_collaborative\_svd/cli.py`: huấn luyện và đánh giá mô hình.

\- `src/07\_collaborative\_svd/run\_all.py`: pipeline điều phối.

\- `tests/test\_07\_collaborative\_svd/`: bộ kiểm thử tự động.

\- `BaoCao\_TongKet\_IT4930.tex`: báo cáo học thuật tổng hợp, sau khi chương P07 đã được tích hợp và kiểm tra.



Các chỉ số, hình ảnh và kết quả thực nghiệm trong báo cáo phải lấy từ đầu ra thực tế của lần chạy được chọn làm phiên bản bàn giao.
