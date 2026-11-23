# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — Mảng P01

> **Chuyên đề:** Multi-Source Ingestion & Medallion Lakehouse Engine  
> **Phụ trách:** Lưu Phúc Bảo (MSSV: 202416131) — Nhóm trưởng  
> **Trạng thái:** ✅ Đã hoàn thành & Đã kiểm thử tự động (25/25 pytest passed mảng P01, 131/131 passed toàn dự án, 2 skipped)

---

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

Mảng P01 chịu trách nhiệm thu thập, làm sạch và chuẩn hóa toàn bộ dữ liệu nền tảng của dự án theo kiến trúc Medallion Lakehouse đa nguồn:

| Tầng Dữ Liệu | Định Dạng & Vị Trí Lưu Trữ | Quy Mô Bản Ghi | Mô Tả & Nội Dung Bàn Giao |
| :--- | :--- | :--- | :--- |
| **Bronze** | `data/01_bronze/*.parquet` | **49,537,893** | 20 tệp Parquet thô từ 6 nguồn (TMDB, OMDb, MovieLens 32M, IMDb Non-Commercial Datasets, 7 bảng Wikipedia, Kaggle Movies). |
| **Silver** | `data/02_silver/*.parquet` | **37,945,183** | 20 bảng dữ liệu quan hệ đã khử trùng lặp, chuẩn hóa kiểu dữ liệu, đối khớp định danh (Entity Resolution Jaro-Winkler 95,331 matches). |
| **Gold (Star Schema)** | `data/03_gold/*.parquet` & `data/movie_lakehouse.duckdb` | **33,469,883** (2 Fact, 6 Dim, 2 Bridge) | Lược đồ hình sao 10 bảng Star Schema tối ưu hóa phân tích OLAP và Feature Store cho P02 $\to$ P10 (`96,187` phim gồm `11,757` `tmdb_2026` + `84,430` `movielens_archive`). |
| **Web Gateway Enrichment** | `src/10_web_dashboard/data_gateway.py` | **96,187 phim (100% Offline)** | Kết nối DuckDB In-Memory trực tiếp trên Parquet (tránh lỗi đường dẫn cứng `.duckdb`), làm giàu `movielens_archive` từ Silver IMDb/OMDb/Kaggle đạt độ phủ **98,2% thể loại**, **88,8% điểm IMDb** và **13,902 đạo diễn** mà không làm thay đổi SHA-51 ledger nguồn của P02. |
| **Automation Tool** | `run_daily_omdb.bat` & `src/01_data_pipeline/daily_omdb.py` | CLI / Batch 1-Click | Công cụ nạp bổ sung tự động OMDb hàng ngày (1,000 phim/ngày) có bộ nhớ đệm cache `.omdb_not_found.json`. |

---

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

Các thành viên phụ trách mảng phân tích (P03), học máy (P04 $\to$ P09) và Web (P10) có thể tiêu thụ dữ liệu theo 2 cách:

### Cách 1: Truy vấn trực tiếp qua DuckDB SQL (Khuyên dùng)
Luôn mở kết nối với tham số `read_only=True` để tránh xung đột khóa tệp (file lock):

```python
import duckdb

# Kết nối CSDL DuckDB Lakehouse
con = duckdb.connect("data/movie_lakehouse.duckdb", read_only=True)

# Lấy top 10 phim có doanh thu cao nhất kèm thông tin tài chính
df_top_revenue = con.execute("""
    SELECT 
        m.movie_key,
        m.title,
        m.release_year,
        f.budget,
        f.revenue,
        f.roi,
        f.imdb_rating
    FROM fact_box_office_financials f
    JOIN dim_movie m ON f.movie_key = m.movie_key
    WHERE f.revenue IS NOT NULL AND f.budget > 100000
    ORDER BY f.revenue DESC
    LIMIT 10
""").df()

print(df_top_revenue)
con.close()
```

### Cách 2: Đọc trực tiếp tệp cột Parquet bằng Pandas hoặc Polars
Nếu không muốn phụ thuộc DuckDB, có thể nạp thẳng tệp Parquet từ `data/03_gold/`:

```python
import pandas as pd

# Đọc bảng chiều phim
dim_movie = pd.read_parquet("data/03_gold/dim_movie.parquet")

# Đọc bảng sự kiện tài chính phòng vé
fact_box_office = pd.read_parquet("data/03_gold/fact_box_office_financials.parquet")

# Kết nối dữ liệu phân tích
df_analysis = fact_box_office.merge(dim_movie, on="movie_key", how="inner")
```

---

## 3. Quy Cách Lược Đồ & Ràng Buộc Dữ Liệu (Data Contract & Notes)

### 3.1. Các bảng chính trong DuckDB Lakehouse
- **`dim_movie`:** Thực thể phim chuẩn hóa. Khóa chính surrogate: `movie_key`. Khóa định danh nghiệp vụ: `tmdb_id`, `imdb_id`.
- **`fact_box_office_financials`:** Dữ liệu tài chính, doanh thu, kinh phí, ratings từ TMDB/OMDb/Kaggle. Khóa ngoại: `movie_key`.
- **`fact_movie_ratings`:** Sự kiện 32 triệu lượt đánh giá từ MovieLens. Khóa: `rating_key`, `movie_key`, `user_key`.
- **`dim_person`, `dim_genre`, `dim_franchise`, `dim_date`:** Các chiều phân tích thuộc tính diễn viên/đạo diễn, thể loại, vũ trụ điện ảnh và thời gian.
- **`bridge_movie_person`, `bridge_movie_genre`:** Bảng cầu nối giải quyết quan hệ nhiều-nhiều giữa phim với nhân sự và thể loại.

### 3.2. Lưu ý quan trọng cho các mảng tiêu thụ tiếp theo
1. **Giá trị khuyết (Missing Values):** Trong `fact_box_office_financials`, không phải tất cả phim đều có `budget` và `revenue`. Hãy luôn lọc `WHERE revenue IS NOT NULL AND budget > 0` trước khi tính toán ROI hoặc mô hình hóa hồi quy (P03, P04).
2. **Khóa liên kết thống nhất:** Luôn dùng `movie_key` làm khóa định danh duy nhất xuyên suốt tất cả các bảng. Tránh dùng `title` thuần túy do có nhiều phim trùng tên nhưng khác năm sản xuất.
3. **Phân tích thời gian:** Ngày phát hành trong `dim_movie.release_date` được chuẩn hóa theo định dạng ISO `YYYY-MM-DD`. Đối với các phim archive chỉ có năm phát hành, giá trị ngày mặc định là `01/01/YYYY`.

---

## 4. Tài Liệu Kỹ Thuật Chi Tiết (Deep-Dive References)

Để tìm hiểu sâu hơn về kiến trúc kỹ thuật và lý thuyết thiết kế, xem các tài liệu chuyên đề nằm cùng thư mục này:

- 📄 [01_business_formulation.md](01_business_formulation.md): Phát biểu 4 bài toán Khoa học Dữ liệu cốt lõi & Phân tích chuỗi giá trị điện ảnh.
- 📄 [01_star_schema_spec.md](01_star_schema_spec.md): Đặc tả chi tiết lược đồ hình sao Star Schema, từ điển dữ liệu (Data Dictionary) và cấu trúc 10 bảng Fact/Dim tầng Gold.
