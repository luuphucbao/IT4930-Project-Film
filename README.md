# IT4930 - Movie Intelligence Platform (Nhóm 4)

> **Hướng dẫn kỹ thuật nội bộ:** Dành cho các thành viên (từ P02 đến P10) để tải dữ liệu, kết nối CSDL DuckDB và nắm các lưu ý quan trọng khi lập trình module của mình.

---

## 1. Tải Dữ Liệu (Google Drive)

Toàn bộ dữ liệu Bronze, Silver, Gold và file CSDL DuckDB đã được tải sẵn lên Drive của nhóm:

👉 **Link Google Drive:** [https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi](https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi)

**Cách đặt dữ liệu:** Tải về và giải nén trực tiếp vào thư mục `data/` ở gốc dự án:
```text
data/
├── 01_bronze/                  # Dữ liệu thô 5 nguồn (18 tệp Parquet)
├── 02_silver/                  # Dữ liệu đã làm sạch & chuẩn hóa
├── 03_gold/                    # Bảng Fact / Dim mô hình Star Schema
└── movie_lakehouse.duckdb       # CSDL DuckDB chứa sẵn toàn bộ bảng Silver & Gold
```

---

## 2. Cài Đặt Môi Trường

Khuyến nghị Python **3.10 đến 3.12** (hoặc 3.14):
```bash
# 1. Kích hoạt môi trường ảo (nếu có)
# Windows: .\venv\Scripts\Activate.ps1 | Linux/macOS: source venv/bin/activate

# 2. Cài đặt các thư viện cơ bản
pip install -r requirements.txt
```

---

## 3. Cách Kết Nối & Truy Vấn Dữ Liệu

Mọi người **không cần** cài server database phức tạp. DuckDB chạy trực tiếp trên file `data/movie_lakehouse.duckdb`.

### Cách 1: Truy vấn bằng DuckDB SQL (Khuyên dùng - Nhanh nhất)
```python
import duckdb

# Luôn mở với read_only=True để tránh xung đột khóa file (file lock)
con = duckdb.connect("data/movie_lakehouse.duckdb", read_only=True)

# Lấy dữ liệu ra Pandas DataFrame
df = con.execute("""
    SELECT 
        m.movie_key, m.title, m.release_year,
        f.budget, f.revenue, f.roi, f.imdb_rating
    FROM fact_box_office_financials f
    JOIN dim_movie m ON f.movie_key = m.movie_key
    WHERE f.revenue IS NOT NULL
    ORDER BY f.revenue DESC
    LIMIT 10
""").df()

print(df)
con.close()
```

### Cách 2: Đọc trực tiếp file Parquet (bằng Pandas / Polars)
Nếu chỉ cần làm việc với 1 bảng riêng lẻ:
```python
import pandas as pd

# Đọc bảng tài chính phòng vé
df_boxoffice = pd.read_parquet("data/03_gold/fact_box_office_financials.parquet")

# Đọc bảng thông tin phim
df_movie = pd.read_parquet("data/03_gold/dim_movie.parquet")
```

---

## 4. Phân Bổ Dữ Liệu Cho Từng Module (Ai Cần Bảng Nào?)

| Module | Phụ trách / Nhiệm vụ | Các bảng cần dùng trong `data/` |
| :--- | :--- | :--- |
| **P02** | Data Quality, Drift & Feature Store | `silver_movie`, `silver_movie_person`, `silver_ratings` |
| **P03** | Khám phá dữ liệu (EDA Thống kê) | `fact_box_office_financials`, `dim_movie`, `dim_genre` |
| **P04** | Dự báo Doanh thu phòng vé (ML GBDT) | `fact_box_office_financials`, `bridge_movie_person` |
| **P05** | Khai phá nhãn tags & Oscar (NLP) | `silver_tags` (2M tags), `silver_wikipedia_benchmarks` (Oscars) |
| **P06** | Tìm kiếm phim theo ngữ nghĩa (Sentence-BERT)| `dim_movie` (lấy cột `overview`, `title`, `tagline`) |
| **P07** | Gợi ý phim lọc cộng tác (SVD 32M ratings) | `fact_movie_ratings` (32 triệu dòng) hoặc `silver_ratings` |
| **P08** | Khai phá luật kết hợp xem phim (FP-Growth) | `fact_movie_ratings`, `dim_franchise` (20 vũ trụ phim) |
| **P09** | Tích hợp hệ thống gợi ý lai ghép 2 tầng | Kết nối `movie_lakehouse.duckdb` (gọi kết quả P06, P07, P08) |
| **P10** | Web App tương tác (Streamlit Dashboard) | Kết nối `movie_lakehouse.duckdb` để hiển thị UI và demo live |

---

## 5. Những Lưu Ý Quan Trọng Khi Code (Bắt Buộc Đọc)

1. **Khóa File DuckDB (`read_only=True`):**
   * DuckDB không cho phép nhiều tiến trình ghi đồng thời vào 1 file `.duckdb`.
   * Khi code phân tích, huấn luyện mô hình hay chạy Streamlit, **luôn để `read_only=True`** trong `duckdb.connect("data/movie_lakehouse.duckdb", read_only=True)`.
2. **Xử Lý Bộ Nhớ RAM Với 32 Triệu Ratings:**
   * Bảng `fact_movie_ratings` có hơn 32 triệu bản ghi.
   * **Không dùng** `SELECT *` nạp toàn bộ vào RAM cùng lúc nếu máy yếu. Hãy dùng DuckDB lọc trước bằng SQL (ví dụ: `WHERE release_year >= 2015`) hoặc lấy mẫu (`USING SAMPLE 10%`) trước khi xuất ra DataFrame.
3. **Tránh Rò Rỉ Dữ Liệu (Data Leakage) Trong Machine Learning (P04):**
   * Khi làm bài toán dự báo doanh thu phòng vé: **Tuyệt đối không** đưa `metascore`, `imdb_rating`, `imdb_votes`, `awards_count` vào tập đặc trưng huấn luyện (vì các chỉ số này chỉ xuất hiện sau khi phim đã chiếu).
   * Chỉ dùng các biến có trước ngày chiếu: `budget`, `runtime`, thể loại, đạo diễn/diễn viên, franchise, tháng chiếu.
4. **Không Sửa Đổi Trực Tiếp Dữ Liệu Gốc Trong `data/`:**
   * Không tự ý xóa hay ghi đè lên các tệp trong `01_bronze/`, `02_silver/`, `03_gold/`.
   * Nếu module của bạn tạo ra mô hình đã huấn luyện (`.pkl`, `.onnx`), vector embedding hay bảng trung gian, hãy lưu vào thư mục `models/` hoặc thư mục riêng của module đó trong `src/`.
5. **Cấu Trúc Đặt Mã Nguồn:**
   * Mỗi thành viên phát triển mã nguồn trong thư mục riêng của mình bên trong `src/`:
     * P02: `src/02_data_quality/`
     * P03: `src/03_eda/`
     * P04: `src/04_box_office_prediction/`
     * P05: `src/05_nlp_movie_tags/`
     * P06: `src/06_semantic_search/`
     * P07: `src/07_collaborative_svd/`
     * P08: `src/08_association_franchise/`
     * P09: `src/09_hybrid_recommender/`
     * P10: `src/10_web_dashboard/`

---

## 6. Kiểm Thử Hệ Thống (Testing)

Để kiểm tra xem môi trường và CSDL DuckDB có hoạt động bình thường không:
```bash
python -m pytest
```
Nếu màn hình báo `22 passed` là hệ thống dữ liệu đã sẵn sàng 100% để code.

*(Chi tiết về báo cáo lý thuyết, công thức toán và phân tích nghiệp vụ xem tại file `KeHoach_BTL_IT4930_Nhom.tex` và `docs/01_star_schema_spec.md`).*
