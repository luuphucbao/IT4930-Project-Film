# 🎬 CẨM NANG HƯỚNG DẪN CÀI ĐẶT, VẬN HÀNH & CHỈNH SỬA HỆ THỐNG WEB TOÀN DIỆN (P01 $\to$ P10)
**Dự án:** Nền tảng Trí tuệ Dữ liệu & Hỗ trợ Ra quyết định Điện ảnh Đa Nguồn (*SOICT Movie Intelligence & Decision Platform*)  
**Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) — SOICT, Đại học Bách khoa Hà Nội  
**Repository GitHub:** [`https://github.com/luuphucbao/IT4930-Project-Film.git`](https://github.com/luuphucbao/IT4930-Project-Film.git)  
**Kho Dữ liệu Google Drive:** [`Kho Dữ Liệu Lakehouse Nhóm 4`](https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi)

---

## 📌 1. Trạng Thái Hiện Tại Của Hệ Thống

Hiện tại, **toàn bộ 10 mảng chuyên môn (`P01` $\to$ `P10`)** đã được đẩy lên các nhánh `feature/p0X-...` tương ứng và **đã hợp nhất (merge) đầy đủ vào nhánh `main`**.

```text
IT4930-Project-Film/
├── data/                               # Kho dữ liệu Medallion Lakehouse (Tải từ Google Drive)
│   ├── 01_bronze/                      # 20 bảng Parquet dữ liệu thô (49.5M bản ghi)
│   ├── 02_silver/                      # 20 bảng Parquet đã làm sạch & chuẩn hóa thực thể
│   ├── 03_gold/                        # 10 bảng Fact / Dimension chuẩn Star Schema
│   └── movie_lakehouse.duckdb          # CSDL DuckDB (30 views)
├── deliveries/                         # Các gói bàn giao đóng gói sẵn trên Git
│   ├── p02/p02-release-02/             # Feature Store 96.187 phim (~6.3 MB)
│   ├── p04/p04-release-01/             # Mô hình dự báo doanh thu & kết quả P04
│   └── p05/p05-release-01-team.zip     # Bộ từ điển cảm xúc, chủ đề BERTopic & CPI giải thưởng
├── src/                                # Mã nguồn 10 phân hệ chuyên môn
│   ├── 01_data_pipeline/               # P01: Ingestion & Medallion Lakehouse
│   ├── 02_data_quality/                # P02: Pandera Contracts (239 checks) & Feature Store
│   ├── 03_eda_analytics/               # P03: Khám phá dữ liệu & Kiểm định lũy thừa Pareto
│   ├── 04_box_office_prediction/       # P04: Dự báo doanh thu phòng vé & Phân loại Bom tấn
│   ├── 05_nlp_movie_absa/              # P05: Khai phá ngữ nghĩa 2M nhãn, cảm xúc & Oscar CPI
│   ├── 06_semantic_search/             # P06: Truy hồi phim ngữ nghĩa Sentence-BERT (384-d)
│   ├── 07_collaborative_svd/           # P07: Lọc cộng tác phân rã ma trận Funk-SVD (32M ratings)
│   ├── 08_association_franchise/       # P08: Luật kết hợp FP-Growth & Động học 20 Vũ trụ điện ảnh
│   ├── 09_hybrid_recommender/          # P09: Hệ gợi ý lai ghép 2 giai đoạn & Giải thích TreeSHAP
│   └── 10_web_dashboard/               # P10: Nền tảng Web Streamlit 4 phân hệ & Storytelling 3 Hồi
├── docs/                               # Tài liệu bàn giao & Đồ họa học thuật (01_p01 -> 10_p10)
└── tests/                              # Hệ thống kiểm thử tự động Pytest cho cả 10 mảng
```

---

## 🚀 2. Hướng Dẫn Cài Đặt Từ Con Số 0 (Dành Cho Mọi Thành Viên)

### Bước 1: Lấy mã nguồn mới nhất từ nhánh `main`
Mở Terminal / PowerShell:
```powershell
# Nếu chưa clone repo về máy:
git clone https://github.com/luuphucbao/IT4930-Project-Film.git
cd IT4930-Project-Film

# Nếu đã có sẵn repo trên máy, chuyển về main và kéo bản mới nhất:
git fetch --all
git checkout main
git pull origin main
```

### Bước 2: Tải và đặt Kho Dữ liệu Lakehouse từ Google Drive
1. Truy cập link Google Drive của nhóm:  
   👉 **[https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi](https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi)**
2. Tải các thư mục dữ liệu về và giải nén trực tiếp vào thư mục `data/` ở gốc dự án sao cho đúng cấu trúc:
   ```text
   IT4930-Project-Film/
   └── data/
       ├── 01_bronze/          (chứa các file bronze_*.parquet)
       ├── 02_silver/          (chứa 20 file silver_*.parquet)
       ├── 03_gold/            (chứa 10 file dim_*.parquet, fact_*.parquet, bridge_*.parquet)
       └── movie_lakehouse.duckdb
   ```
   > **💡 Lưu ý quan trọng:** Chỉ cần có đầy đủ thư mục `data/02_silver/` và `data/03_gold/`, toàn bộ các phân hệ từ `P02` đến `P10` sẽ tự động khởi tạo **In-Memory DuckDB Views** đọc trực tiếp từ các tệp Parquet mà không lo bị lỗi đường dẫn cứng (`D:\...`) trong file `.duckdb` cũ.

### Bước 3: Khởi tạo môi trường ảo Python (Khuyến nghị Python 3.10 – 3.12)
Chạy lần lượt các lệnh sau trên PowerShell tại thư mục gốc `IT4930-Project-Film`:
```powershell
# 1. Tạo và kích hoạt môi trường ảo
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Cài đặt PyTorch bản CPU trước (nhẹ ~150MB, tránh tải nhầm bản CUDA ~2.5GB)
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu

# 3. Cài đặt toàn bộ thư viện chuẩn của dự án + Streamlit & SHAP
python -m pip install -r requirements.txt
python -m pip install streamlit shap
```

### Bước 4: Giải nén gói Feature Store P02 (Nếu cần chạy lại P03, P04)
Gói bàn giao của P02 đã có sẵn trong repo tại `deliveries/p02/p02-release-02/`. Chạy lệnh sau để giải nén:
```powershell
Expand-Archive -LiteralPath 'deliveries/p02/p02-release-02/p02-release-02-team.zip' -DestinationPath 'src/02_data_quality/artifacts/team-release-02' -Force
```

---

## 🖥️ 3. Khởi Chạy Nền Tảng Web Streamlit (P10)

Để mở giao diện Web trung tâm tích hợp toàn bộ kết quả của nhóm:

```powershell
python -m streamlit run src/10_web_dashboard/app.py
```

Sau khi chạy lệnh, trình duyệt sẽ mở tại `http://localhost:8501` gồm **4 Phân hệ điều hành** và **Chế độ Trình chiếu Storytelling 3 Hồi**.

---

## 🧩 4. Bản Đồ Ánh Xạ Mảng Chuyên Môn Lên Web & Các Vấn Đề Cần Từng Thành Viên Chỉnh Sửa

> **⚠️ LƯU Ý QUAN TRỌNG CHO CẢ NHÓM:**  
> Hiện tại khung Web (`src/10_web_dashboard/`) đã chạy lên giao diện đầy đủ, **NHƯNG nhiều bộ phận trên Web đang phải dùng dữ liệu/mô hình dự phòng (fallback/heuristic)** do chưa khớp tên cột hoặc chưa nối trực tiếp vào artifacts thật của từng mảng.  
> Dưới đây là bảng chỉ dẫn chính xác **Mảng của ai $\to$ Nằm ở đâu trên Web $\to$ File nào cần sửa $\to$ Vấn đề cụ thể cần khắc phục**:

### 🔹 Bảng Tổng Hợp Nhanh Vị Trí Trên Web Theo Từng Mảng

| Mảng | Thành Viên Phụ Trách | Vị Trí Hiển Thị Trên Giao Diện Web (`app.py`) | File Mã Nguồn Web Cần Chỉnh Sửa (`src/10_web_dashboard/`) |
| :---: | :--- | :--- | :--- |
| **P01** | Lưu Phúc Bảo | Sidebar (Thông số Lakehouse) & **Chế độ Storytelling — Hồi 1** | `data_gateway.py`, `storytelling_mode.py` |
| **P02** | Nguyễn Tất Lê Huy | Tầng nạp dữ liệu & Feature Store cho toàn bộ 4 Phân hệ + **Storytelling — Hồi 1** | `data_gateway.py` (hàm `_load_core_catalogs`) |
| **P03** | Nguyễn Văn Phú Thái | **Chế độ Storytelling — Hồi 1** (Biểu đồ Lorenz Pareto & 4 Insights) + Đường cong Ngân sách – ROI ở **Phân hệ 3** | `storytelling_mode.py`, `subsystem3_box_office_simulator.py` |
| **P04** | Thành viên P04 | **💰 Phân Hệ 3: Dự Báo Phòng Vé & Studio Simulator** (Live Demo 3) | `data_gateway.py` (`_init_box_office_simulator`, `simulate_box_office`), `subsystem3_box_office_simulator.py` |
| **P05** | Hồ Đoàn Bảo Châu | **📊 Phân Hệ 2: Ngữ Nghĩa Thẻ & Nghịch Lý Danh Giá** (Live Demo 2: Radar 5 trục, Đám mây Tag, Chỉ số CPI/Oscar) | `data_gateway.py` (`_load_p05_artifacts`), `subsystem2_tag_prestige.py` |
| **P06** | Phạm Đức Mạnh | **🎬 Phân Hệ 1: Khám Phá & Gợi Ý Phim** (Tìm kiếm ngữ nghĩa SBERT & Cosine Similarity) | `data_gateway.py` (`_load_p06_artifacts`), `subsystem1_recommender.py` |
| **P07** | Nguyễn Hoàng Anh | **🎬 Phân Hệ 1: Khám Phá & Gợi Ý Phim** (Điểm dự báo Lọc cộng tác Funk-SVD trong bộ xếp hạng lai ghép) | `data_gateway.py`, `subsystem1_recommender.py`, `src/09_hybrid_recommender/candidate_retrieval.py` |
| **P08** | Thành viên P08 | **🏛️ Phân Hệ 4: Bảng Vàng Điện Ảnh & Động Học Franchise** (Tab 3: Bản đồ 20 Vũ trụ, Luật kết hợp & Suy giảm Sequel) | `subsystem4_benchmarks_franchise.py`, `data_gateway.py` |
| **P09** | Thành viên P09 | **🎬 Phân Hệ 1: Khám Phá & Gợi Ý Phim** (Live Demo 1: Two-Stage Hybrid Ranking & Biểu đồ thác nước TreeSHAP) | `subsystem1_recommender.py`, `src/09_hybrid_recommender/api.py` |
| **P10** | Thành viên P10 | Toàn bộ bố cục `app.py`, `theme_config.py`, `poster_renderer.py` & **Chế độ Storytelling — Hồi 3** | Tất cả các file trong `src/10_web_dashboard/` |

---

### 🔍 Chi Tiết Vấn Đề Hiện Tại Trên Web & Việc Cần Làm Của Từng Mảng

#### 1️⃣ Mảng P01 & P02 (Hồ Dữ Liệu & Feature Store) — ✅ ĐÃ HOÀN TẤT TÍCH HỢP LÊN WEB
* **File liên quan trên Web:** `src/10_web_dashboard/data_gateway.py`, `poster_renderer.py`, `app.py`, `storytelling_mode.py`, `run_pipeline.py`.
* **Vấn đề trước khi sửa:**
  * `data_gateway.py` trước đây chỉ đọc `dim_movie.parquet` và `fact_box_office_financials.parquet`, chưa nạp bảng 29 đặc trưng (`54` cột) `movie_features_snapshot.parquet` từ gói `deliveries/p02/p02-release-02/p02-release-02-team.zip` (`delivery-656d7637f5714ca081ff`, `v1.1.0`).
  * Trong `dim_movie.parquet` (`96.187` phim = `11.757` phim `tmdb_2026` + `84.430` phim `movielens_archive`), **84.430 phim `movielens_archive`** bị `overview = NULL`, `poster_path = NULL` và chưa có thể loại trong `bridge_movie_genre`; **957 phim `tmdb_2026`** bị `overview = NULL` (trong đó `43` phim có sẵn `plot` trong `silver_movie_enrichment.parquet`).
* **Giải pháp đã triển khai trên nhánh `feature/p01-lakehouse-star-schema`:**
  * Tự động xác thực SHA-256 + `COMPLETED.json` và giải nén `deliveries/p02/p02-release-02/p02-release-02-team.zip` vào `src/10_web_dashboard/artifacts/p02_cache/`; nạp `movie_features_snapshot.parquet` (`96.187 × 54`) và `trusted_franchise_membership.parquet` (`74` cặp) vào `PlatformDataGateway` bảo toàn nghiêm ngặt `NULL ≠ 0`.
  * Hợp nhất bằng truy vấn DuckDB Arrow 1 lần giữa `dim_movie`, `fact_box_office_financials` (`14.144` bản ghi), `bridge_movie_person` + `dim_person` (`13.902` phim có đạo diễn khi kết hợp OMDb/Kaggle), `silver_imdb_title_basics` (`83.441` phim archive có thể loại IMDb $\to$ nâng độ phủ thể loại toàn hệ thống lên **98,2%**), `silver_imdb_title_ratings` (nâng độ phủ điểm IMDb lên **88,8%**), và khôi phục `43` cốt truyện `tmdb_2026` từ OMDb `plot` kèm `overview_display` minh bạch nguồn (`overview_source`).
  * Đồng bộ số liệu sống và trạng thái quản trị P02 (`239 checks: 202 PASS, 37 WARN, 0 FAIL — Status: WARN`, `as-of: NOT_AVAILABLE`, Rating Drift `KS D = 0.00897`, `PSI = 0.00212`) lên Sidebar (`app.py`) và Chế độ Storytelling Hồi 1 (`storytelling_mode.py`).

#### 2️⃣ Mảng P03 (EDA & Quy Luật Lũy Thừa Pareto)
* **File liên quan trên Web:** `src/10_web_dashboard/storytelling_mode.py` (hàm `build_pareto_lorenz_curve` ở dòng 30–89).
* **Vấn đề hiện tại:**
  * Biểu đồ đường cong Lorenz Pareto ở Hồi 1 đang vẽ bằng hàm toán học giả lập (`alpha = 4.2`) thay vì lấy từ dữ liệu thực tế `src/03_eda_analytics/outputs/p03_analysis_table.parquet`.
* **Hướng dẫn sửa:**
  * Sửa hàm `build_pareto_lorenz_curve()` trong `storytelling_mode.py` để đọc trực tiếp cột doanh thu từ `p03_analysis_table.parquet` và hiển thị chính xác hệ số $\alpha$, $x_{\min}$, $p\text{-value}$ từ `src/03_eda_analytics/outputs/p03_key_findings.json`.

#### 3️⃣ Mảng P04 (Dự Báo Doanh Thu Phòng Vé & Phân Loại Bom Tấn)
* **File liên quan trên Web:**
  * `src/10_web_dashboard/data_gateway.py` (hàm `_init_box_office_simulator` dòng 264–318 và `simulate_box_office` dòng 368–440).
  * `src/10_web_dashboard/subsystem3_box_office_simulator.py` (**Phân Hệ 3 trên Web**).
* **Vấn đề hiện tại:**
  * Hàm `_init_box_office_simulator()` trong `data_gateway.py` đang tự sinh 500 điểm dữ liệu ngẫu nhiên để fit tạm một mô hình `GradientBoostingRegressor` giả lập khi bật Web, **chưa nạp mô hình thật đã huấn luyện của P04** trong `deliveries/p04/p04-release-01/p04-release-01-team.zip` (hoặc `src/04_box_office_prediction/predictor.py`).
* **Hướng dẫn sửa:**
  * Thành viên P04 chỉnh sửa `_init_box_office_simulator()` và `simulate_box_office()` để load đúng pipeline/model từ gói `deliveries/p04/p04-release-01/p04-release-01-team.zip`, nhận đầu vào từ các thanh trượt trên giao diện `subsystem3_box_office_simulator.py` và trả về dự báo doanh thu, ROI cùng giá trị SHAP thực tế của mô hình P04.

#### 4️⃣ Mảng P05 (Khai Phá Nhãn Tag, Cảm Xúc ABSA & Giải Thưởng Oscar/CPI)
* **File liên quan trên Web:**
  * `src/10_web_dashboard/subsystem2_tag_prestige.py` (**Phân Hệ 2 trên Web** — đặc biệt là hàm `get_movie_aspect_sentiment_profile` ở dòng 161–295).
  * `src/10_web_dashboard/data_gateway.py` (hàm `_load_p05_artifacts` ở dòng 234–250).
* **Vấn đề hiện tại:**
  * Dù `data_gateway.py` đã giải nén `deliveries/p05/p05-release-01-team.zip` vào `self.df_prestige` và `self.df_tags`, nhưng hàm `get_movie_aspect_sentiment_profile()` trong `subsystem2_tag_prestige.py` hiện đang **hardcode cứng số liệu cho 4 bộ phim mẫu** (*Inception, Interstellar, The Godfather, Avatar*), còn khi người dùng tìm phim khác thì lại tính nhẩm bằng công thức heuristic (`b_rating * 0.95`)!
* **Hướng dẫn sửa:**
  * Thành viên P05 sửa hàm `get_movie_aspect_sentiment_profile(gw, movie_key)` trong `subsystem2_tag_prestige.py` để truy vấn trực tiếp điểm cảm xúc 5 khía cạnh, danh sách `top_tags`, điểm `cpi_score`, `oscar_wins`, `metascore` từ các bảng Parquet trong `deliveries/p05/p05-release-01-team.zip` (`movie_prestige.parquet`, `canonical_tags.parquet`, v.v.).

#### 5️⃣ Mảng P06 (Sentence-BERT), P07 (Funk-SVD) & P09 (Two-Stage Hybrid RecSys + TreeSHAP)
* **File liên quan trên Web:**
  * `src/10_web_dashboard/subsystem1_recommender.py` (**Phân Hệ 1 trên Web**).
  * `src/10_web_dashboard/data_gateway.py` (`_load_p06_artifacts`, `_init_recommender_bridge`).
  * `src/09_hybrid_recommender/api.py`, `candidate_retrieval.py`, `hybrid_ranker.py`.
* **Vấn đề hiện tại:**
  * **P06:** Corpus nhúng trong `src/06_semantic_search/` hiện chỉ có 7.758 phim TMDB 2026 (do 87.423 phim MovieLens cũ bị thiếu `overview` trong `dim_movie`). Khi tìm các phim kinh điển trước 2026 trên Web, hệ thống không tìm thấy vector SBERT nên phải rơi vào nhánh dự phòng (`compute_fallback_recommendations`).
  * **P07:** Điểm lọc cộng tác SVD (`svd_pred_score`) trên Web đang dùng giá trị xấp xỉ khi chưa có file trọng số `src/07_collaborative_svd/artifacts/svd_model.npz`.
  * **P09:** Khi `gw.p09_api` chưa khởi tạo được đầy đủ artifacts của P06/P07, Phân hệ 1 tự động chạy hàm dự phòng `compute_fallback_recommendations()` (trong `subsystem1_recommender.py` dòng 126–270) với trọng số tuyến tính giả lập thay vì LightGBM Ranker + TreeSHAP thật.
* **Hướng dẫn sửa:**
  * **P06:** Chạy tạo/bổ sung corpus cho các phim phổ biến trước 2026 (hoặc kết hợp title + genres + tags từ `silver_tags` / `silver_imdb_title_basics` như đề xuất trong `docs/06_p06/01_corpus_scope.md`).
  * **P07 & P09:** Đảm bảo pipeline `src/07_collaborative_svd/run_pipeline.py` và `src/09_hybrid_recommender/run_pipeline.py` xuất đầy đủ model artifacts và kết nối trơn tru vào `gw.p09_api` trong `subsystem1_recommender.py`.

#### 6️⃣ Mảng P08 (Luật Kết Hợp FP-Growth & Động Học 20 Vũ Trụ Điện Ảnh)
* **File liên quan trên Web:** `src/10_web_dashboard/subsystem4_benchmarks_franchise.py` (**Phân Hệ 4 trên Web**).
* **Vấn đề hiện tại:**
  * Trong `subsystem4_benchmarks_franchise.py`:
    1. Hàm `build_top_grossing_bar()` (dòng 37–76) kiểm tra cột `"benchmark_name"` và `"worldwide_gross_usd"` trong `gw.df_benchmarks`, nhưng thực tế bảng `silver_wikipedia_benchmarks.parquet` dùng tên cột là `category`, `title_raw`, `metric_value`. Vì lệch tên cột nên biểu đồ luôn rơi vào nhánh `else` (chỉ vẽ 5 bộ phim hardcode tĩnh)!
    2. Hàm `build_franchise_bubbles_figure()` (dòng 79–143) kiểm tra cột `"worldwide_gross_usd"` trong `gw.df_franchises`, nhưng bảng `silver_franchise_movie.parquet` không có cột đó, khiến biểu đồ bong bóng cũng rơi vào nhánh dữ liệu hardcode tĩnh!
    3. Hàm `build_sequel_decay_figure()` (dòng 146–185) đang vẽ mảng tĩnh `[100.0, 114.2, 92.5, 76.1, 62.4]` thay vì đọc từ kết quả thật của P08.
* **Hướng dẫn sửa:**
  * Thành viên P08 sửa `subsystem4_benchmarks_franchise.py` để nạp trực tiếp các bảng kết quả đã xuất sẵn của P08 tại `src/08_association_franchise/outputs/`:
    * `p08_franchise_metrics.parquet` $\to$ truyền vào `build_franchise_bubbles_figure()`.
    * `p08_sequel_trajectories.parquet` $\to$ truyền vào `build_sequel_decay_figure()`.
    * `p08_association_rules.parquet` và `franchise_cowatch_network.html` $\to$ nhúng trực tiếp đồ thị mạng lưới xem kèm vào Tab 3 của Phân hệ 4.
    * Sửa lại tên cột truy vấn `silver_wikipedia_benchmarks.parquet` (`category`, `title_raw`, `metric_value`) ở Tab 1 & Tab 2.

---

## 🛠️ 5. Bảng Tra Cứu Lệnh Chạy Pipeline & Kiểm Thử Từng Mảng (`P01` $\to$ `P10`)

Mỗi thành viên sau khi sửa xong phần của mình có thể chạy lại pipeline và kiểm thử bằng các lệnh dưới đây:

| Mảng | Nhánh Git (`feature/...`) | Lệnh Chạy Pipeline / Xuất Đồ Họa | Lệnh Chạy Kiểm Thử Tự Động (`pytest`) |
| :---: | :--- | :--- | :--- |
| **P01** | `feature/p01-lakehouse-star-schema` | `python src/01_data_pipeline/bronze_to_silver.py; python src/01_data_pipeline/silver_to_gold.py` | `python -m pytest tests/test_01_pipeline tests/test_10_web_dashboard -v` |
| **P02** | `feature/p02-data-quality-feature-store` | `python -m src.02_data_quality.run; python -m src.02_data_quality.consumer --run-dir src/02_data_quality/artifacts/team-release-02/delivery-656d7637f5714ca081ff` | `python -m pytest tests/test_02_quality tests/test_02_features tests/test_10_web_dashboard -v` |
| **P03** | `feature/p03-eda-analytics` | `python src/03_eda_analytics/run_all.py` | `python -m pytest tests/test_03_eda -v` |
| **P04** | `feature/p04-box-office-prediction` | `python -m src.04_box_office_prediction.run_all` | `python -m pytest tests/test_04_box_office_prediction -v` |
| **P05** | `feature/p05-movie-tag-semantics` | `python -m src.05_nlp_movie_absa.run_all` | `python -m pytest tests/test_05_nlp_movie_absa -v` |
| **P06** | `feature/p06-semantic-search` | `python -m src.06_semantic_search.run` | `python -m pytest tests/test_06_semantic_search -v` |
| **P07** | `feature/p07-collaborative-svd` | `python -m src.07_collaborative_svd.run_pipeline` | `python -m pytest tests/test_07_collaborative_svd -v` |
| **P08** | `feature/p08-association-franchise` | `python -m src.08_association_franchise.run_all` | `python -m pytest tests/test_08_association_franchise -v` |
| **P09** | `feature/p09-hybrid-recommender` | `python -m src.09_hybrid_recommender.run_pipeline` | `python -m pytest tests/test_09_hybrid_recommender -v` |
| **P10** | `feature/p10-streamlit-web-platform` | `python -m src.10_web_dashboard.run_pipeline` | `python -m pytest tests/test_10_web_dashboard -v` |

---

## 🔄 6. Quy Trình Git Khi Các Thành Viên Chỉnh Sửa Code & Web

Để tránh xung đột (conflict) khi nhiều người cùng sửa giao diện Web:

1. **Bước 1 — Luôn kéo bản `main` mới nhất về nhánh của mình trước khi code:**
   ```powershell
   git fetch --all
   git checkout feature/p0X-<ten-nhanh-cua-ban>
   git merge origin/main
   ```
2. **Bước 2 — Chỉnh sửa đúng phạm vi tệp của phân hệ mình:**
   * Code thuật toán riêng: sửa trong `src/0X_<ten_mang>/`
   * Code hiển thị lên Web: chỉ sửa file `subsystemX_...py` ứng với mảng của mình (theo Bảng ở Mục 4). Nếu cần sửa `data_gateway.py`, chỉ sửa trong hàm `_load_p0X_...()` của mảng mình.
3. **Bước 3 — Chạy kiểm thử cả mảng của mình LẪN kiểm thử Web P10:**
   ```powershell
   python -m pytest tests/test_0X_<ten_mang> tests/test_10_web_dashboard -v
   python -m streamlit run src/10_web_dashboard/app.py
   ```
4. **Bước 4 — Commit và Push lên nhánh riêng:**
   ```powershell
   git add src/0X_<ten_mang> src/10_web_dashboard docs/0X_p0x tests/
   git commit -m "fix(p0X): ket noi du lieu va mo hinh p0X len web dashboard"
   git push origin feature/p0X-<ten-nhanh-cua-ban>
   ```
   > **⚠️ Tuyệt đối lưu ý:** Không `git add -f` các tệp dữ liệu lớn (`.parquet`, `.duckdb`, `.npz`, `.venv`) trong thư mục `data/` hoặc `artifacts/`.

---

## ❓ 7. Xử Lý Sự Cố Thường Gặp (Troubleshooting)

1. **Lỗi `IOException: Cannot open file "D:\...\data\02_silver\..."` khi mở `movie_lakehouse.duckdb`:**
   * **Nguyên nhân:** File `.duckdb` lưu đường dẫn tuyệt đối của máy người tạo ban đầu.
   * **Cách khắc phục:** Thay vì mở trực tiếp `movie_lakehouse.duckdb`, hãy dùng `duckdb.connect(":memory:")` và tạo view trực tiếp từ `data/02_silver/*.parquet` và `data/03_gold/*.parquet` (tham khảo hàm `_register_lakehouse_views()` trong `src/10_web_dashboard/data_gateway.py`).
2. **Lỗi `SyntaxError: invalid decimal literal` khi viết `from src.08_... import ...`:**
   * **Nguyên nhân:** Tên thư mục bắt đầu bằng chữ số (`01_` đến `10_`) không thể gọi trực tiếp bằng cú pháp `import src.08_...`.
   * **Cách khắc phục:**
     * Trong cùng một phân hệ: Sử dụng relative import (`from .config import ...`) và chạy bằng cờ `-m` (ví dụ `python -m src.08_association_franchise.run_all`).
     * Khi gọi chéo từ phân hệ khác (ví dụ từ Web P10 gọi sang P04, P06, P07, P08, P09): Sử dụng `importlib.import_module("src.08_association_franchise.engine")`.
3. **Lỗi thiếu bộ nhớ khi cài đặt `torch` hoặc `sentence-transformers`:**
   * Luôn cài bản CPU bằng lệnh: `pip install torch --index-url https://download.pytorch.org/whl/cpu` trước khi chạy `pip install -r requirements.txt`.
