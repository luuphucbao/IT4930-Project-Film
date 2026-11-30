# 🎬 CẨM NANG HƯỚNG DẪN CÀI ĐẶT, VẬN HÀNH & CHỈNH SỬA HỆ THỐNG WEB TOÀN DIỆN (P01 $\to$ P10)
**Dự án:** Nền tảng Trí tuệ Dữ liệu & Hỗ trợ Ra quyết định Điện ảnh Đa Nguồn (*SOICT Movie Intelligence & Decision Platform*)  
**Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) — SOICT, Đại học Bách khoa Hà Nội  
**Repository GitHub:** [`https://github.com/luuphucbao/IT4930-Project-Film.git`](https://github.com/luuphucbao/IT4930-Project-Film.git)  
**Kho Dữ liệu Google Drive:** [`Kho Dữ Liệu Lakehouse Nhóm 4`](https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi)

---

## 📌 1. Trạng Thái Hiện Tại Của Hệ Thống

Hiện tại (đối chiếu nhánh `main` tại commit `d6be80d`), **toàn bộ 10 mảng chuyên môn (`P01` $\to$ `P10`)** đã được hợp nhất vào `main` và **đã kết nối dữ liệu/mô hình thật lên giao diện Web Streamlit (`src/10_web_dashboard/`)**, loại bỏ các bảng/biểu đồ hardcode mẫu trước đây.

```text
IT4930-Project-Film/
├── data/                               # Kho dữ liệu Medallion Lakehouse (Tải từ Google Drive)
│   ├── 01_bronze/                      # 20 bảng Parquet dữ liệu thô (49.54M bản ghi)
│   ├── 02_silver/                      # 20 bảng Parquet đã làm sạch & chuẩn hóa thực thể
│   ├── 03_gold/                        # 10 bảng Fact / Dimension chuẩn Star Schema
│   ├── p05_sentiment_annotation/       # Nhãn cảm xúc P05 đã rà soát (có sẵn trên Git)
│   └── movie_lakehouse.duckdb          # CSDL DuckDB (30 views)
├── deliveries/                         # Các gói bàn giao đóng gói sẵn trên Git
│   ├── p02/p02-release-02/             # Feature Store 96.187 phim (~6.3 MB, tự giải nén khi bật Web)
│   ├── p03/                            # Tài liệu & checksum gói EDA P03
│   ├── p04/p04-release-01/             # Mô hình dự báo doanh thu & kết quả P04 (bundle v2)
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
│   └── 10_web_dashboard/               # P10: Nền tảng Web Streamlit 4 phân hệ điều hành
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

# 3. Cài đặt toàn bộ thư viện chuẩn của dự án (đã gồm lightgbm/catboost/xgboost/optuna/shap/sentence-transformers) + Streamlit
python -m pip install -r requirements.txt
python -m pip install streamlit
```
> **💡 Lưu ý:** `requirements.txt` đã bao gồm đầy đủ `lightgbm>=4.3.0`, `catboost>=1.2.3`, `xgboost>=2.0.3`, `optuna>=3.6.0`, `seaborn>=0.13.0`, `sentence-transformers>=3.0.0`, `shap>=0.45.0,<1.0.0`. Chỉ cần cài thêm `streamlit` để chạy giao diện Web.

### Bước 4: Khởi tạo các tệp mô hình cục bộ (Dành cho máy mới clone)
Các gói dữ liệu của **P02, P03, P04, P05, P08** đã có sẵn trên Git (Web tự động giải nén và nạp). Riêng các tệp nhị phân dung lượng lớn của **P06, P07, P09** bị loại trừ trong `.gitignore` nên nếu máy mới clone muốn chạy **đầy đủ động cơ thật trên Phân Hệ 1** (không dùng fallback), hãy chạy lần lượt:
```powershell
# 1. Tạo chỉ mục vector Sentence-BERT cho P06 (src/06_semantic_search/artifacts/)
python -m src.06_semantic_search.run

# 2. Huấn luyện mô hình Funk-SVD đầy đủ cho P07 (~61 MB: src/07_collaborative_svd/artifacts/svd_model.npz)
#    (Nếu bỏ qua bước này, P09 sẽ tự sinh bản svd_fallback_model.npz nhẹ từ Gold ratings)
python -m src.07_collaborative_svd.run_all

# 3. Tạo bộ xếp hạng lai ghép GBDT cho P09 (src/09_hybrid_recommender/artifacts/gbdt_meta_ranker.joblib)
python -m src.09_hybrid_recommender.run_pipeline
```
*(Tùy chọn — chỉ cần chạy nếu muốn chạy lại pipeline P03/P04 từ đầu)* Giải nén gói Feature Store P02:
```powershell
Expand-Archive -LiteralPath 'deliveries/p02/p02-release-02/p02-release-02-team.zip' -DestinationPath 'src/02_data_quality/artifacts/team-release-02' -Force
```

---

## 🖥️ 3. Khởi Chạy Nền Tảng Web Streamlit (P10)

Để mở giao diện Web trung tâm tích hợp toàn bộ kết quả của nhóm:

```powershell
python -m streamlit run src/10_web_dashboard/app.py
```

Sau khi chạy lệnh, trình duyệt sẽ mở tại `http://localhost:8501` gồm **4 Phân hệ điều hành** cùng **3 Phím tắt Kịch bản Bảo vệ** trên Sidebar:
1. **Phân Hệ 1:** Khám Phá & Gợi Ý Phim (`P06` + `P07` + `P08` + `P09` Two-Stage Hybrid GBDT & TreeSHAP XAI)
2. **Phân Hệ 2:** Ngữ Nghĩa Thẻ & Nghịch Lý Danh Giá (`P05` Radar 5 trục, Tag Cloud, BERTopic & Oscar/CPI)
3. **Phân Hệ 3:** Dự Báo Phòng Vé & Studio Simulator (`P04` GBDT Bundle v2, khoảng tin cậy P10–P90 & TreeSHAP)
4. **Phân Hệ 4:** Bảng Vàng Điện Ảnh & Động Học Franchise (`P01` Wikipedia Benchmarks, `P03` Pareto Lorenz, `P08` 20 Vũ trụ, Sequel Decay & Luật kết hợp FP-Growth)

> **💡 Ghi chú giao diện:** Từ commit `30d7325`, menu điều hướng đã được tinh gọn (bỏ emoji rườm rà và bỏ tab Storytelling 3 Hồi khỏi thanh điều hướng chính để tập trung demo trực tiếp 4 Phân hệ). Biểu đồ Lorenz Pareto từ `storytelling_mode.py` đã được nhúng vào **Tab 1 của Phân hệ 4**, còn kịch bản thuyết trình 3 Hồi được lưu riêng tại `KichBan_ThuyetTrinh_Storytelling_Nhom8_IT5425.md`.

---

## 🧩 4. Bản Đồ Ánh Xạ Mảng Chuyên Môn Lên Web & Trạng Thái Tích Hợp

> **✅ CẬP NHẬT TRẠNG THÁI (Đối chiếu nhánh `main` tại commit `d6be80d`):**  
> **Cả 10 mảng chuyên môn (`P01` $\to$ `P10`) đã được tích hợp dữ liệu/mô hình thật lên Web (`src/10_web_dashboard/`).**  
> Bảng dưới đây mô tả chính xác **Vị trí hiển thị trên Web**, **Nguồn dữ liệu/mô hình đang nạp**, và **File mã nguồn liên quan** của từng mảng:

### 🔹 Bảng Tổng Hợp Vị Trí Trên Web & Trạng Thái Từng Mảng

| Mảng | Thành Viên Phụ Trách | Trạng Thái Trên `main` | Vị Trí Hiển Thị Trên Giao Diện Web (`app.py`) | File Mã Nguồn Web Liên Quan (`src/10_web_dashboard/`) |
| :---: | :--- | :---: | :--- | :--- |
| **P01** | Lưu Phúc Bảo | ✅ Đã tích hợp | Sidebar (Thông số Lakehouse) & **Phân Hệ 4 — Tab 1, 2** (Wikipedia Benchmarks) | `data_gateway.py`, `subsystem4_benchmarks_franchise.py`, `app.py` |
| **P02** | Nguyễn Tất Lê Huy | ✅ Đã tích hợp | Tầng nạp dữ liệu & Feature Store cho toàn bộ 4 Phân hệ + Sidebar (Pandera 239 checks) | `data_gateway.py` (`_load_p02_feature_store`, `_load_core_catalogs`), `app.py` |
| **P03** | Nguyễn Văn Phú Thái | ✅ Đã tích hợp | **Phân Hệ 4 — Tab 1** (Biểu đồ đường cong Lorenz Pareto thực nghiệm) | `storytelling_mode.py` (`build_pareto_lorenz_curve`), `subsystem4_benchmarks_franchise.py` |
| **P04** | Thành viên P04 | ✅ Đã tích hợp | **Phân Hệ 3: Dự Báo Phòng Vé & Studio Simulator** (Live Demo 3) | `data_gateway.py`, `subsystem3_box_office_simulator.py` |
| **P05** | Hồ Đoàn Bảo Châu | ✅ Đã tích hợp | **Phân Hệ 2: Ngữ Nghĩa Thẻ & Nghịch Lý Danh Giá** (Live Demo 2: Radar 5 trục, Tag Cloud, CPI/Oscar) | `data_gateway.py` (`_load_p05_artifacts`, `get_movie_tags_p05`), `subsystem2_tag_prestige.py` |
| **P06** | Phạm Đức Mạnh | ✅ Đã tích hợp* | **Phân Hệ 1: Khám Phá & Gợi Ý Phim** (Tìm kiếm ngữ nghĩa SBERT 384-d & `query_text`) | `data_gateway.py` (`_load_p06_artifacts`), `subsystem1_recommender.py`, `src/06_semantic_search/corpus.py` |
| **P07** | Nguyễn Hoàng Anh | ✅ Đã tích hợp* | **Phân Hệ 1: Khám Phá & Gợi Ý Phim** (Lọc cộng tác Funk-SVD đầy đủ nối vào P09) | `src/09_hybrid_recommender/corpus_bridge.py`, `cold_start.py`, `hybrid_ranker.py` |
| **P08** | Thành viên P08 | ✅ Đã tích hợp | **Phân Hệ 4 — Tab 3** (Bản đồ 20 Vũ trụ, Sequel Decay, Top 15 Luật FP-Growth & Mạng lưới xem kèm) | `data_gateway.py` (`_load_p08_artifacts`), `subsystem4_benchmarks_franchise.py` |
| **P09** | Thành viên P09 | ✅ Đã tích hợp* | **Phân Hệ 1: Khám Phá & Gợi Ý Phim** (Live Demo 1: Two-Stage Hybrid GBDT + TreeSHAP) | `data_gateway.py` (`_init_recommender_bridge`), `subsystem1_recommender.py`, `src/09_hybrid_recommender/api.py` |
| **P10** | Thành viên P10 | ✅ Đã hoàn thiện | Toàn bộ bố cục `app.py`, `theme_config.py`, `poster_renderer.py`, `run_pipeline.py` | Tất cả các file trong `src/10_web_dashboard/` |

*\*Ghi chú cho P06, P07, P09: Code tích hợp đã có sẵn trên `main`, nhưng các tệp trọng số/embedding lớn nằm trong `.gitignore`; trên máy mới clone cần chạy các lệnh ở **Mục 2 — Bước 4** để kích hoạt đầy đủ động cơ thật.*

---

### 🔍 Chi Tiết Tích Hợp Hiện Tại Của Từng Mảng Trên `main`

#### 1️⃣ Mảng P01 & P02 (Hồ Dữ Liệu & Feature Store) — ✅ ĐÃ TÍCH HỢP
* **File liên quan:** `src/10_web_dashboard/data_gateway.py`, `poster_renderer.py`, `app.py`, `src/01_data_pipeline/ingestion.py`, `src/01_data_pipeline/silver_builder.py`.
* **Những điểm đã hoàn thiện:**
  * Tự động xác thực SHA-256 + `COMPLETED.json` và giải nén `deliveries/p02/p02-release-02/p02-release-02-team.zip` vào `src/10_web_dashboard/artifacts/p02_cache/`; nạp `movie_features_snapshot.parquet` (`96.187 × 54`) và `trusted_franchise_membership.parquet` (`74` cặp) bảo toàn nghiêm ngặt `NULL ≠ 0`.
  * Hợp nhất bằng truy vấn DuckDB Arrow 1 lần giữa `dim_movie` (`96.187` phim = `11.757` `tmdb_2026` + `84.430` `movielens_archive`), `fact_box_office_financials` (`14.144` bản ghi), `bridge_movie_person` + `dim_person`, `silver_imdb_title_basics` (nâng độ phủ thể loại lên **98,2%**), `silver_imdb_title_ratings` (nâng độ phủ điểm IMDb lên **88,8%**), và khôi phục `43` cốt truyện `tmdb_2026` từ OMDb `plot`.
  * Sửa lỗi tách chuỗi tiền tệ Wikipedia có tiền tố ghi chú (ví dụ `F8$1,238,764,765`) trong `ingestion.py` và `silver_builder.py` để dữ liệu Top Doanh thu ở Phân hệ 4 hiển thị chính xác.
  * Đồng bộ telemetry sống và trạng thái quản trị P02 (`239 checks: 202 PASS, 37 WARN, 0 FAIL`, `Feature Store v1.1.0 — 29 đặc trưng`) lên Sidebar (`app.py`).

#### 2️⃣ Mảng P03 (EDA & Quy Luật Lũy Thừa Pareto) — ✅ ĐÃ TÍCH HỢP
* **File liên quan:** `src/10_web_dashboard/storytelling_mode.py` (`build_pareto_lorenz_curve`), `src/10_web_dashboard/subsystem4_benchmarks_franchise.py`.
* **Những điểm đã hoàn thiện:**
  * Hàm `build_pareto_lorenz_curve()` đã loại bỏ đường cong giả lập, chuyển sang đọc trực tiếp `src/03_eda_analytics/outputs/p03_analysis_table.parquet` (cột `revenue_real`, lọc `cohort == "archive"`) và `p03_key_findings.json`.
  * Hiển thị trực tiếp chỉ số `Gini`, hệ số lũy thừa $\alpha$, ngưỡng $x_{\min}$, $p\text{-value}$ kiểm định Goodness-of-Fit và các điểm mốc thực nghiệm Top 10% / Top 20% ngay trong **Tab 1 của Phân hệ 4**.

#### 3️⃣ Mảng P04 (Dự Báo Doanh Thu Phòng Vé & Phân Loại Bom Tấn) — ✅ ĐÃ TÍCH HỢP
* **File liên quan:** `src/10_web_dashboard/data_gateway.py` (`_init_box_office_simulator`, `simulate_box_office`, `get_box_office_catalog`, `simulate_box_office_record`), `src/10_web_dashboard/subsystem3_box_office_simulator.py`, `deliveries/p04/p04-release-01/p04-release-01-team.zip`.
* **Những điểm đã hoàn thiện:**
  * `_init_box_office_simulator()` nạp trực tiếp `src.04_box_office_prediction.predictor.BoxOfficePredictor()` (xác thực SHA-256 và đọc `training_plan.joblib` v2 từ gói bàn giao P04, không tự train mô hình giả lập khi bật Web).
  * Hỗ trợ cả 2 cấu hình đầu vào `complete` và `sparse`, trả về doanh thu dự báo, khoảng bất định P10–P90, `expected_roi_pct`, các xác suất đã hiệu chuẩn (`prob_breakeven`, `high_roi_score`, `prob_blockbuster`) và giá trị TreeSHAP thật kiểm tra cộng tính đúng đầu ra cây.
  * Giao diện Phân hệ 3 hỗ trợ 2 chế độ: *"Chọn phim có sẵn"* (tách biệt hoàn toàn cột target, có tùy chọn đối chiếu doanh thu thực tế sau dự đoán) và *"Nhập phim / kịch bản mới"*, kèm đường cong ngân sách–ROI chạy suy luận hàng loạt trực tiếp từ model P04.

#### 4️⃣ Mảng P05 (Khai Phá Nhãn Tag, Cảm Xúc ABSA & Giải Thưởng Oscar/CPI) — ✅ ĐÃ TÍCH HỢP
* **File liên quan:** `src/10_web_dashboard/data_gateway.py` (`_load_p05_artifacts`, `get_movie_tags_p05`), `src/10_web_dashboard/subsystem2_tag_prestige.py` (`get_movie_aspect_sentiment_profile`).
* **Những điểm đã hoàn thiện:**
  * `data_gateway.py` tự động giải nén `deliveries/p05/p05-release-01-team.zip` vào `src/10_web_dashboard/artifacts/p05_cache/`, nạp `movie_prestige.parquet`, `canonical_tags.parquet`, `movie_tag_counts.parquet`, từ điển cực tính cảm xúc (`reviewed_tag_labels.csv`, `test_predictions.csv`) và ánh xạ chủ đề BERTopic (`bertopic_assignments.parquet`, `bertopic_topics.csv`, `movie_documents.parquet`).
  * `get_movie_aspect_sentiment_profile()` trong `subsystem2_tag_prestige.py` đã xóa hoàn toàn dữ liệu hardcode cho 4 phim mẫu; truy vấn trực tiếp nhãn cộng đồng thực tế (từ P05 hoặc view `silver_tags`), tính điểm cảm xúc 5 khía cạnh, hiển thị chủ đề BERTopic, điểm IMDb/Metascore thật và chỉ số Oscar/CPI.

#### 5️⃣ Mảng P06 (Sentence-BERT), P07 (Funk-SVD) & P09 (Two-Stage Hybrid RecSys + TreeSHAP) — ✅ ĐÃ TÍCH HỢP
* **File liên quan:** `src/10_web_dashboard/subsystem1_recommender.py`, `src/10_web_dashboard/data_gateway.py`, `src/06_semantic_search/corpus.py`, `src/09_hybrid_recommender/` (`api.py`, `corpus_bridge.py`, `cold_start.py`, `hybrid_ranker.py`).
* **Những điểm đã hoàn thiện:**
  * **P06:** `corpus.py` đã bổ sung tùy chọn `include_archive_min_tags` cho phép mở rộng chỉ mục ngữ nghĩa sang các phim `movielens_archive` có nhãn cộng đồng hoặc OMDb plot; `data_gateway.py` nạp ma trận embedding 384 chiều từ `src/06_semantic_search/artifacts/`.
  * **P07 $\to$ P09:** `corpus_bridge.py`, `cold_start.py` và `hybrid_ranker.py` đã nối trực tiếp mô hình Funk-SVD đầy đủ (`src/07_collaborative_svd/artifacts/svd_model.npz`) vào quy trình định tuyến cold-start và trích xuất đặc trưng ẩn (`p07_full_loaded = True`), giữ cơ chế tự động chuyển sang `svd_fallback_model.npz` nếu máy chưa huấn luyện P07.
  * **P09 $\to$ Web:** `subsystem1_recommender.py` gọi trực tiếp `gw.p09_api.recommend()` cho cả hai chế độ nhập tên phim mồi (`seed_title_or_key`) lẫn mô tả ngữ nghĩa tự do (`query_text`), hiển thị rõ nguồn động cơ đang chạy (`P09 Two-Stage Hybrid GBDT + TreeSHAP` kèm `svd_source`), và tự động làm giàu poster/cốt truyện từ `gw.movie_meta`.

#### 6️⃣ Mảng P08 (Luật Kết Hợp FP-Growth & Động Học 20 Vũ Trụ Điện Ảnh) — ✅ ĐÃ TÍCH HỢP
* **File liên quan:** `src/10_web_dashboard/data_gateway.py` (`_load_p08_artifacts`), `src/10_web_dashboard/subsystem4_benchmarks_franchise.py`.
* **Những điểm đã hoàn thiện:**
  * `data_gateway.py` nạp trực tiếp các bảng kết quả thực nghiệm đã có sẵn trên Git trong `src/08_association_franchise/outputs/`: `p08_franchise_metrics.parquet`, `p08_sequel_trajectories.parquet`, `p08_association_rules.parquet` và đồ thị `franchise_cowatch_network.html`.
  * `subsystem4_benchmarks_franchise.py` đã sửa đúng schema `silver_wikipedia_benchmarks.parquet` (`benchmark_type`, `benchmark_metric_usd`, `title_source`) ở Tab 1 & Tab 2; đồng thời Tab 3 hiển thị trực tiếp **Bản đồ 20 Vũ trụ** (tô màu theo `dynamics_regime`), **Động học suy giảm Sequel** thực nghiệm, **Top 15 Luật kết hợp FP-Growth** (theo `lift`) và tùy chọn bật đồ thị mạng lưới xem kèm tương tác `franchise_cowatch_network.html`.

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
| **P07** | `feature/p07-collaborative-svd` | `python -m src.07_collaborative_svd.run_all` | `python -m pytest tests/test_07_collaborative_svd -v` |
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
   git commit -m "fix(p0X): cap nhat mo hinh va giao dien p0X"
   git push origin feature/p0X-<ten-nhanh-cua-ban>
   ```
   > **⚠️ Tuyệt đối lưu ý:** Không `git add -f` các tệp dữ liệu lớn (`.parquet`, `.duckdb`, `.npz`, `.npy`, `.joblib`, `.venv`) nằm trong danh sách bị bỏ qua của `.gitignore`.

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
3. **Phân Hệ 1 hiển thị thông báo *"Đang chạy ở chế độ dự phòng (Fallback Mode)"* hoặc không dùng `svd_model.npz`:**
   * **Nguyên nhân:** Các tệp mô hình lớn của P06 (`movie_embeddings.npy`), P07 (`svd_model.npz`) và P09 (`gbdt_meta_ranker.joblib`) không lưu trên Git (`.gitignore`).
   * **Cách khắc phục:** Chạy lại 3 lệnh khởi tạo ở **Mục 2 — Bước 4**, sau đó khởi động lại Streamlit (`python -m streamlit run src/10_web_dashboard/app.py`).
4. **Lỗi thiếu bộ nhớ khi cài đặt `torch` hoặc `sentence-transformers`:**
   * Luôn cài bản CPU bằng lệnh: `pip install torch --index-url https://download.pytorch.org/whl/cpu` trước khi chạy `pip install -r requirements.txt`.
