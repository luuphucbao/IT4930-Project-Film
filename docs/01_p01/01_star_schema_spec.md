# ĐẶC TẢ LƯỢC ĐỒ HÌNH SAO (STAR SCHEMA) & TỪ ĐIỂN DỮ LIỆU TẦNG GOLD
## Mảng Chuyên Môn 1 (P01): Data Lakehouse & Star Schema Engine
**Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) – Giảng viên hướng dẫn: TS. Nguyễn Văn Sơn  
**Đề tài:** Nền Tảng Trí Tuệ Dữ Liệu Điện Ảnh Đa Nguồn (Movie Intelligence Platform)

---

## 1. Tổng Quan Kiến Trúc Lược Đồ Chiều (Dimensional Architecture)

Hồ dữ liệu được tổ chức theo phương pháp luận thiết kế chiều của Ralph Kimball, tối ưu hóa cho các tác vụ phân tích trực tuyến (OLAP) và trích xuất dữ liệu huấn luyện học máy trên công cụ DuckDB In-Process Engine:
- **Tầng Gold Marts:** Gồm 2 bảng Fact ghi nhận sự kiện đánh giá (32M ratings) và tài chính phòng vé (14,144 phim), 6 bảng Dimension mô tả thực thể theo chuẩn hình sao, và 2 bảng Bridge giải quyết quan hệ Many-to-Many.
- **Mục tiêu thiết kế:** Đảm bảo thời gian phản hồi truy vấn tính toán tổng hợp (Aggregations, Window Functions, Joins) dưới **50ms**, tối ưu hóa I/O bộ nhớ với định dạng cột Apache Parquet (Snappy Compression).

---

## 2. Sơ Đồ Lược Đồ Hình Sao (Star Schema ER Diagram)

```mermaid
erDiagram
    dim_movie ||--o{ fact_box_office_financials : "evaluates"
    dim_date ||--o{ fact_box_office_financials : "released on"
    dim_franchise ||--o{ fact_box_office_financials : "belongs to"

    dim_movie ||--o{ fact_movie_ratings : "receives"
    dim_user ||--o{ fact_movie_ratings : "rates"
    dim_date ||--o{ fact_movie_ratings : "rated on"

    dim_movie ||--o{ bridge_movie_genre : "classified as"
    dim_genre ||--o{ bridge_movie_genre : "contains"

    dim_movie ||--o{ bridge_movie_person : "features"
    dim_person ||--o{ bridge_movie_person : "works on"

    fact_box_office_financials {
        BIGINT financial_key PK
        BIGINT movie_key FK
        INTEGER date_key FK
        BIGINT franchise_key FK
        DOUBLE budget
        DOUBLE revenue
        DOUBLE box_office_omdb
        DOUBLE profit
        DOUBLE roi
        BOOLEAN is_blockbuster
        DOUBLE popularity
        DOUBLE vote_average
        BIGINT vote_count
        DOUBLE metascore
        DOUBLE imdb_rating
        BIGINT imdb_votes
        INTEGER awards_count
        INTEGER nominations_count
        BOOLEAN is_top_grossing
        BOOLEAN is_most_expensive
        BOOLEAN is_afi_100
        BOOLEAN is_oscar_winner
        BOOLEAN is_animated
    }

    fact_movie_ratings {
        BIGINT rating_key PK
        BIGINT user_key FK
        BIGINT movie_key FK
        BIGINT movielens_movie_id
        INTEGER date_key FK
        DOUBLE rating
        BIGINT rating_timestamp
    }

    dim_movie {
        BIGINT movie_key PK
        VARCHAR imdb_id
        VARCHAR wikidata_id
        BIGINT movielens_movie_id
        VARCHAR title
        VARCHAR original_title
        VARCHAR overview
        DATE release_date
        INTEGER release_year
        VARCHAR original_language
        INTEGER runtime
        VARCHAR status
        VARCHAR tagline
        BIGINT collection_id
        VARCHAR collection_name
        VARCHAR poster_path
        VARCHAR backdrop_path
        BOOLEAN is_adult
    }

    dim_person {
        BIGINT person_key PK
        VARCHAR person_name
        VARCHAR primary_role
        INTEGER total_credits
    }

    dim_genre {
        BIGINT genre_key PK
        VARCHAR genre_name
    }

    dim_franchise {
        BIGINT franchise_key PK
        VARCHAR franchise_name
        BIGINT franchise_rank
        DOUBLE total_worldwide_gross_usd
        BIGINT num_films
        VARCHAR average_film_gross
        VARCHAR highest_grossing_film
    }

    dim_user {
        BIGINT user_key PK
        INTEGER total_ratings
        DOUBLE avg_rating
        DOUBLE min_rating
        DOUBLE max_rating
        DATE first_rating_date
        DATE last_rating_date
    }

    dim_date {
        INTEGER date_key PK
        DATE full_date
        INTEGER year
        INTEGER quarter
        INTEGER month
        VARCHAR month_name
        INTEGER day_of_month
        INTEGER day_of_week
        VARCHAR day_name
        BOOLEAN is_weekend
        BOOLEAN is_summer_season
        BOOLEAN is_holiday_season
    }

    bridge_movie_genre {
        BIGINT movie_key FK
        BIGINT genre_key FK
    }

    bridge_movie_person {
        BIGINT movie_key FK
        BIGINT person_key FK
        VARCHAR credit_type
        VARCHAR job
        VARCHAR character
        VARCHAR department
        INTEGER credit_order
    }
```

---

## 3. Từ Điển Dữ Liệu Chi Tiết (Data Dictionary)

### 3.1. Bảng Sự Kiện 1: `fact_box_office_financials` (14,144 bản ghi)
- **Mô tả:** Hợp nhất các chỉ số tài chính, doanh thu phòng vé, điểm số và cờ kỷ lục đa nguồn từ TMDB (2026), Kaggle Movies Dataset (1980-2020), OMDb, IMDb Ratings và Wikipedia Benchmarks (Oscars, AFI 100, Animated, Most Expensive, Highest Grossing). Đã được làm giàu độ phủ điểm `imdb_rating` và `imdb_votes` từ IMDb Title Ratings tăng gấp 6.2 lần (đạt 6,830 phim có điểm đánh giá chính thức).
- **Hạt dữ liệu (Grain):** Một dòng đại diện cho một bộ phim chiếu rạp có chỉ số tài chính/đánh giá.

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Dữ Liệu Mẫu |
| :--- | :--- | :--- | :--- | :--- |
| `financial_key` | `BIGINT` | **PK** | Khóa định danh sự kiện tài chính | `4` |
| `movie_key` | `BIGINT` | **FK** | Mã tham chiếu tới phim (`dim_movie.movie_key`) | `1368337` |
| `date_key` | `INTEGER` | **FK** | Khóa ngày phát hành (`dim_date.date_key`) | `20260715` |
| `franchise_key` | `BIGINT` | **FK** | Khóa vũ trụ điện ảnh (`dim_franchise.franchise_key`) | `NULL` |
| `budget` | `DOUBLE` | | Chi phí sản xuất USD (sạch, NULL nếu thiếu) | `250000000.0` |
| `revenue` | `DOUBLE` | | Doanh thu phòng vé toàn cầu USD | `1723918419.0` |
| `box_office_omdb`| `DOUBLE` | | Doanh thu phòng vé kiểm chứng từ OMDb | `588976965.0` |
| `profit` | `DOUBLE` | | Lợi nhuận ròng ($Revenue - Budget$) | `1473918419.0` |
| `roi` | `DOUBLE` | | Tỷ suất hoàn vốn ($\frac{Revenue - Budget}{Budget}$) | `5.8956` |
| `is_blockbuster` | `BOOLEAN` | | Cờ phân loại bom tấn ($ROI \ge 2.5$) | `TRUE` |
| `popularity` | `DOUBLE` | | Chỉ số độ phổ biến thời gian thực TMDB | `329.039` |
| `vote_average` | `DOUBLE` | | Điểm trung bình đại chúng TMDB (thang 10) | `8.0` |
| `vote_count` | `BIGINT` | | Số lượt bình chọn TMDB | `3904` |
| `metascore` | `DOUBLE` | | Điểm phê bình chuyên môn hàn lâm Metacritic | `88.0` |
| `imdb_rating` | `DOUBLE` | | Điểm số khán giả IMDb (thang 10) | `8.4` |
| `imdb_votes` | `BIGINT` | | Số lượt bình chọn IMDb | `477953` |
| `awards_count` | `INTEGER` | | Tổng số giải thưởng điện ảnh đã thắng | `3` |
| `nominations_count`| `INTEGER` | | Tổng số đề cử giải thưởng nhận được | `0` |
| `is_top_grossing`| `BOOLEAN` | | Phim thuộc Top 50 doanh thu cao nhất mọi thời đại | `FALSE` |
| `is_most_expensive`| `BOOLEAN` | | Phim thuộc Top 72 chi phí đắt đỏ nhất lịch sử | `FALSE` |
| `is_afi_100` | `BOOLEAN` | | Phim thuộc Top 100 tác phẩm vĩ đại nhất của AFI | `FALSE` |
| `is_oscar_winner`| `BOOLEAN` | | Phim từng đoạt tượng vàng Oscar | `FALSE` |
| `is_animated` | `BOOLEAN` | | Phim thuộc Top 50 hoạt hình kỷ lục thế giới | `FALSE` |

---

### 3.2. Bảng Sự Kiện 2: `fact_movie_ratings` (32,000,204 bản ghi)
- **Mô tả:** Lưu vết 32 triệu lượt đánh giá sao của người dùng thực tế từ MovieLens 32M.
- **Hạt dữ liệu (Grain):** Một dòng đại diện cho một lượt chấm điểm của 1 người dùng cho 1 bộ phim tại 1 thời điểm.

| Tên Cột | Kiểu Dữ Liệu | Khóa | Diễn Giải Nghiệp Vụ | Dữ Liệu Mẫu |
| :--- | :--- | :--- | :--- | :--- |
| `rating_key` | `BIGINT` | **PK** | Khóa định danh sự kiện rating | `1` |
| `user_key` | `BIGINT` | **FK** | Mã người dùng (`dim_user.user_key`) | `1` |
| `movie_key` | `BIGINT` | **FK** | Mã phim chuẩn (`dim_movie.movie_key`) | `862` (Toy Story) |
| `movielens_movie_id`| `BIGINT` | | Mã phim nội bộ MovieLens | `1` |
| `date_key` | `INTEGER` | **FK** | Khóa ngày tháng đánh giá (`dim_date.date_key`) | `20150309` |
| `rating` | `DOUBLE` | | Điểm số đánh giá (thang 0.5 đến 5.0) | `4.0` |
| `rating_timestamp`| `BIGINT` | | Thời điểm đánh giá (UNIX epoch seconds) | `1425941529` |

---

### 3.3. Các Bảng Chiều (Dimension Tables)

1. **`dim_movie` (96,187 dòng):**
   - Danh mục phim chuẩn hóa hợp nhất từ TMDB (11,757 phim gồm cohort 2026 và 2,996 phim lịch sử MovieLens-TMDB) và Kho lưu trữ lịch sử MovieLens supplemental (84,430 phim 1874-2023, tổng cộng đúng 96,187 phim duy nhất), giúp liên kết thành công 99.99% tập đánh giá 32 triệu ratings (`fact_movie_ratings`).
   - Đã được làm giàu từ IMDb `title.basics`: độ phủ thời lượng (`runtime`) đạt 95.40% (91,766 phim), độ phủ `release_year` đạt 99.99% (96,174 phim, khôi phục 595 phim khuyết năm).
   - Các trường chính: `movie_key` (PK), `imdb_id`, `wikidata_id`, `movielens_movie_id`, `title`, `original_title`, `overview`, `release_date`, `release_year`, `original_language`, `runtime`, `status`, `tagline`, `collection_name`, `poster_path`, `catalog_source`.

2. **`dim_person` (361,233 dòng):**
   - Danh mục diễn viên, đạo diễn, nhà sản xuất, biên kịch.
   - Các trường chính: `person_key` (PK), `person_name`, `primary_role` (`Actor`, `Director`, `Producer`, `Writer`, `Crew`), `total_credits`.

3. **`dim_genre` (19 dòng):**
   - 19 thể loại phim chuẩn hóa quốc tế của TMDB.
   - Các trường chính: `genre_key` (PK), `genre_name`.

4. **`dim_franchise` (20 dòng):**
   - 20 thương hiệu điện ảnh lớn nhất thế giới (MCU, Star Wars, Harry Potter, James Bond...).
   - Các trường chính: `franchise_key` (PK), `franchise_name`, `franchise_rank`, `total_worldwide_gross_usd`, `num_films`, `average_film_gross`, `highest_grossing_film`.

5. **`dim_user` (200,948 dòng):**
   - Hồ sơ người dùng MovieLens tổng hợp từ 32 triệu lượt đánh giá.
   - Các trường chính: `user_key` (PK), `total_ratings`, `avg_rating`, `min_rating`, `max_rating`, `first_rating_date`, `last_rating_date`.

6. **`dim_date` (47,847 dòng):**
   - Chiều thời gian liên tục từ ngày 01/01/1900 đến 31/12/2030.
   - Các trường chính: `date_key` (PK dạng YYYYMMDD), `full_date`, `year`, `quarter`, `month`, `month_name`, `day_of_month`, `day_of_week`, `day_name`, `is_weekend`, `is_summer_season`, `is_holiday_season`.

---

## 4. Các Bảng Cầu Nối (Bridge Tables)

1. **`bridge_movie_genre` (22,209 dòng):**
   - Cầu nối quan hệ Many-to-Many giữa phim và thể loại: `movie_key` $\leftrightarrow$ `genre_key`.

2. **`bridge_movie_person` (727,072 dòng):**
   - Cầu nối quan hệ Many-to-Many giữa phim và đoàn làm phim: `movie_key` $\leftrightarrow$ `person_key`, `credit_type`, `job`, `character`, `credit_order`.

---

## 5. Ràng Buộc Toàn Vẹn Tham Chiếu (Referential Integrity Guarantee)

Tầng Gold được kiểm định tự động 100% không có khóa ngoại mồ côi (Zero Orphan Foreign Keys):
$$\forall \text{fk} \in \text{Fact/Bridge} \implies \text{fk} \in \text{Dimension}$$
- `fact_box_office_financials.movie_key` $\to$ `dim_movie.movie_key`: **0 orphan keys**
- `bridge_movie_genre.genre_key` $\to$ `dim_genre.genre_key`: **0 orphan keys**
- `bridge_movie_person.person_key` $\to$ `dim_person.person_key`: **0 orphan keys**
