# 🎬 IT4930 - Movie Intelligence & Analytics Platform (Nhóm 4)

> **Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) — Học kỳ 2024.1 — SOICT, Đại học Bách khoa Hà Nội  
> **Giảng viên hướng dẫn:** TS. Nguyễn Văn Sơn  
> **Kiến trúc dữ liệu:** DuckDB Medallion Lakehouse đa nguồn (Bronze $\to$ Silver $\to$ Gold Star Schema) với **49,532,511 bản ghi** tầng Bronze (~702 MB)

---

## 📌 1. Giới Thiệu Dự Án & Điểm Nổi Bật

Dự án xây dựng một nền tảng trí tuệ dữ liệu điện ảnh toàn diện giải quyết 4 bài toán khoa học dữ liệu cốt lõi: **Dự báo doanh thu phòng vé & phát hiện phim bom tấn**, **Khai phá ngữ nghĩa 2M nhãn tags & sắc thái phê bình**, **Hệ thống gợi ý phim lai ghép hai tầng (Sentence-BERT + SVD)**, và **Khai phá luật kết hợp xem phim (FP-Growth) cùng động học 20 vũ trụ điện ảnh (Franchise)**.

- **6 Nguồn dữ liệu thực tế:** TMDB API (11,757 phim, 727k credits), OMDb API (ratings, Metascore, giải thưởng), MovieLens 32M (32M ratings, 2M tags), IMDb Non-Commercial Datasets (title.basics, title.ratings), 7 bảng Wikipedia Curated Benchmarks (Top doanh thu, kinh phí, AFI 100, Franchise, Oscars, Animated), và Kaggle Movies Dataset.
- **Hồ dữ liệu DuckDB Lakehouse:** Lưu trữ cột Snappy Parquet 3 tầng Medallion, truy vấn phân tích OLAP dưới 25ms, tiết kiệm 95% RAM so với Pandas truyền thống.
- **Quản trị chất lượng & Kho đặc trưng:** 20 Pandera Contracts (239 checks), kiểm tra trôi dạt phân phối (Data Drift via KS-test, PSI, Wasserstein) và Feature Mart 96,187 phim với 29 đặc trưng chuyên sâu.
- **Phân tích động học lũy thừa (Power-Law):** Kiểm định chặt chẽ quy luật đuôi nặng Pareto theo chuẩn Clauset (2009) và hiệu chỉnh Benjamini-Hochberg (FDR).
- **Hệ thống 10 chuyên đề kỹ thuật khép kín (P01 $\to$ P10):** Mỗi thành viên phụ trách độc lập một mắt xích kỹ thuật theo chuẩn Agile/Monorepo.

---

## ⚡ 2. Khởi Động Nhanh (Quick Start)

### Bước 1: Tải kho dữ liệu Lakehouse
Tải toàn bộ dữ liệu đã được nhóm trích xuất và chuẩn hóa sẵn tại:  
👉 **Google Drive:** [Kho Dữ Liệu Lakehouse Nhóm 4](https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi)  
Giải nén trực tiếp vào thư mục `data/` ở gốc repository:
```text
data/
├── 01_bronze/                  # Dữ liệu thô 6 nguồn (20 tệp Parquet - 49.5M dòng)
├── 02_silver/                  # Dữ liệu đã làm sạch & chuẩn hóa (20 tệp Parquet)
├── 03_gold/                    # Bảng Fact / Dim mô hình Star Schema (10 tệp Parquet)
└── movie_lakehouse.duckdb       # CSDL DuckDB chứa sẵn toàn bộ 30 views Silver & Gold
```

### Bước 2: Cài đặt môi trường
Khuyến nghị Python **3.10 – 3.12**:
```bash
pip install -r requirements.txt
```

### Bước 3: Kiểm thử toàn vẹn hệ thống
```bash
pytest tests/test_01_pipeline
```
*(Báo `25 passed` cho tầng pipeline, hoặc chạy `pytest` toàn bộ đạt `131 passed, 2 skipped`).*

### Bước 4: Thu thập OMDb nối tiếp tự động hàng ngày (Daily Automation)
Để bổ sung tối đa 1,000 phim OMDb mới mỗi ngày (tự động bỏ qua phim không tồn tại qua `.omdb_not_found.json`), nhấp đúp tệp launcher tại thư mục gốc:
👉 **`run_daily_omdb.bat`**  
*(Hoặc chạy lệnh: `python src/01_data_pipeline/daily_omdb.py --limit 1000`)*.

---

## 🔌 3. Kết Nối & Tiêu Thụ Dữ Liệu Dành Cho Các Module Tiếp Theo

### Cách 1: Truy vấn qua DuckDB SQL (Khuyên dùng)
```python
import duckdb

# Luôn mở với read_only=True để tránh xung đột file lock
con = duckdb.connect("data/movie_lakehouse.duckdb", read_only=True)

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
con.close()
```

### Cách 2: Tiêu thụ Feature Store & Báo cáo chất lượng P02 (Không cần chạy lại nguồn)
Gói bàn giao `p02-release-02` đã được commit sẵn trên Git tại [`deliveries/p02/p02-release-02/`](deliveries/p02/p02-release-02/).  
Mở PowerShell tại thư mục gốc và giải nén:
```powershell
Expand-Archive -LiteralPath 'deliveries/p02/p02-release-02/p02-release-02-team.zip' -DestinationPath 'src/02_data_quality/artifacts/team-release-02'
```
Sau đó nạp snapshot 96,187 phim hoặc candidate features trong Python:
```python
import pandas as pd

# P03 (EDA) / P10 (Web): Đọc 29 đặc trưng của 96,187 phim
df_features = pd.read_parquet(
    "src/02_data_quality/artifacts/team-release-02/delivery-656d7637f5714ca081ff/features/movie_features_snapshot.parquet"
)

# P04 (Dự báo phòng vé): Đọc 11 đặc trưng an toàn tiền phát hành
df_candidates = pd.read_parquet(
    "src/02_data_quality/artifacts/team-release-02/delivery-656d7637f5714ca081ff/features/p04_candidate_features.parquet"
)
```

---

## 🧭 4. Bản Đồ Điều Hướng Tài Liệu Chuyên Môn (Documentation Index)
Mỗi mảng chuyên môn được chuẩn hóa với **01 tệp `README.md`** tại thư mục [`docs/`](docs/) đóng vai trò là **Hợp đồng bàn giao & Hướng dẫn tiêu thụ nhanh** (kèm code mẫu nạp dữ liệu cho các mảng sau), cùng các tài liệu phân tích chuyên sâu:

| Mảng | Tên Chuyên Đề & Sinh Viên Phụ Trách | Mã Nguồn (`src/`) | Hướng Dẫn Bàn Giao & Tiêu Thụ (`docs/`) | Sản Phẩm Bàn Giao (`deliveries/` hoặc `outputs/`) |
| :---: | :--- | :--- | :--- | :--- |
| **P01** | **Multi-Source Ingestion & Medallion Lakehouse Engine**<br>👤 *Lưu Phúc Bảo (MSSV: 202416131) — Leader* | [`src/01_data_pipeline/`](src/01_data_pipeline/) | 📖 **[`docs/01_p01/README.md`](docs/01_p01/README.md)**<br>*(Kèm [Phát biểu bài toán](docs/01_p01/01_business_formulation.md), [Star Schema](docs/01_p01/01_star_schema_spec.md))* | Lakehouse 50 Parquet & `movie_lakehouse.duckdb` |
| **P02** | **Data Quality Governance, Pandera & Feature Store**<br>👤 *Nguyễn Tất Lê Huy (MSSV: 20235109)* | [`src/02_data_quality/`](src/02_data_quality/) | 📖 **[`docs/02_p02/README.md`](docs/02_p02/README.md)**<br>*(Kèm [Hợp đồng Handoff](docs/02_p02/03_handoff_contract.md), [Setup env](docs/02_p02/00_setup.md))* | 📦 [`deliveries/p02/p02-release-02/`](deliveries/p02/p02-release-02/) (Zip ~6.3MB) |
| **P03** | **Movie EDA & Box Office Power-Law Dynamics**<br>👤 *Thái Phú* | [`src/03_eda_analytics/`](src/03_eda_analytics/) | 📖 **[`docs/03_p03/README.md`](docs/03_p03/README.md)**<br>*(Kèm [14 Insights](docs/03_p03/P03_insights.md), [Audit](docs/03_p03/P03_AUDIT_REPORT.md), [Data Issues](docs/03_p03/P03_DATA_ISSUES.md))* | `p03_analysis_table.parquet`, `key_findings.json` |
| **P04** | **Box Office Prediction & Blockbuster Modeling**<br>👤 *[Thành viên 4]* | `src/04_box_office_prediction/` | 📖 *[`docs/04_p04/README.md`](docs/)* *(Đang cập nhật)* | Model GBDT, Baseline OLS, Evaluation Metrics |
| **P05** | **Movie Tag Semantics, User Sentiment & Awards**<br>👤 *Hồ Đoàn Bảo Châu (MSSV: 202400032)* | [`src/05_nlp_movie_absa/`](src/05_nlp_movie_absa/) | 📖 [`Hướng dẫn P05`](docs/05_p05/README.md), [`Checklist`](docs/05_p05/CHECKLIST.md) | Canonical tag filter, BERTopic/LDA/NMF; sentiment và CPI giải thưởng |
| **P06** | **Content-Based Semantic Movie Retrieval**<br>👤 *[Thành viên 6]* | `src/06_semantic_search/` | 📖 *[`docs/06_p06/README.md`](docs/)* *(Đang cập nhật)* | Sentence-BERT 384-d Embeddings & Cosine Matrix |
| **P07** | **Collaborative Filtering SVD on MovieLens 32M**<br>👤 *Nguyễn Hoàng Anh (MSSV: 202416121)* | [`src/07_collaborative_svd/`](src/07_collaborative_svd/) | 📖 **[`docs/07_p07/README.md`](docs/07_p07/README.md)**<br>*(Kèm hướng dẫn chạy pipeline, API và bàn giao cho P09)* | Funk-SVD, metrics JSON, đánh giá xếp hạng và biểu đồ chẩn đoán |
| **P08** | **Co-Watching Mining, Animated Trends & Franchises**<br>👤 *[Thành viên 8]* | `src/08_association_franchise/` | 📖 *[`docs/08_p08/README.md`](docs/)* *(Đang cập nhật)* | FP-Tree Association Rules ($X \Rightarrow Y$) & Sequel Decay |
| **P09** | **Two-Stage Hybrid RecSys & Explainable AI (TreeSHAP)**<br>👤 *[Thành viên 9]* | `src/09_hybrid_recommender/` | 📖 *[`docs/09_p09/README.md`](docs/)* *(Đang cập nhật)* | Pipeline Hybrid Recommender & SHAP Explainer |
| **P10** | **Streamlit Web Platform & Storytelling Presentation**<br>👤 *[Thành viên 10]* | `src/10_web_dashboard/` | 📖 *[`docs/10_p10/README.md`](docs/)* *(Đang cập nhật)* | Streamlit Web App (Live Offline) & Slide 3 Hồi |

---

## 📂 5. Cấu Trúc Repository Tổng Thể

```text
IT4930-Project-Film/
├── data/                               # Dữ liệu phân tầng Lakehouse (git ignored)
│   ├── 01_bronze/                      # 20 tệp Parquet thô (49.5M bản ghi)
│   ├── 02_silver/                      # Bảng quan hệ đã làm sạch & Entity Resolution (20 tệp)
│   ├── 03_gold/                        # Fact / Dimension chuẩn Star Schema (10 tệp)
│   └── movie_lakehouse.duckdb          # File CSDL DuckDB (30 views)
├── docs/                               # CẨM NANG TÀI LIỆU CHI TIẾT TỪNG MẢNG
│   ├── 01_p01/                         # README.md (bàn giao Lakehouse), Star Schema, Bài toán DS
│   ├── 02_p02/                         # README.md (bàn giao Feature Store), Pandera, Drift, Setup
│   ├── 03_p03/                         # README.md (bàn giao EDA & Power-Law), 14 Insights, Audit
│   └── 07_p07/                         # README.md hướng dẫn dùng pipeline, model API và bàn giao P09
├── deliveries/                         # CÁC GÓI BÀN GIAO ARTIFACTS ĐÓNG GÓI
│   └── p02/p02-release-02/             # Bundle zip Feature Store ~6.3MB + checksums
├── src/                                # MÃ NGUỒN CÁC PHÂN HỆ CHUYÊN MÔN
│   ├── 01_data_pipeline/               # Ingestion, Cleaning, Entity Resolution, Lakehouse
│   ├── 02_data_quality/                # Pandera Contracts, Drift Monitoring, Feature Store
│   ├── 03_eda_analytics/               # 13 script EDA + 7 phân tích mở rộng + HTML Explorer
│   └── 07_collaborative_svd/          # Funk-SVD, DuckDB batch I/O, đánh giá và artifacts P07
├── tests/                              # KIỂM THỬ TỰ ĐỘNG PYTEST
│   ├── test_01_pipeline/               # Unit test tầng Bronze, Silver, Gold, DuckDB
│   ├── test_02_*/                      # Unit test hợp đồng Pandera, Feature store, Drift
│   ├── test_03_eda/                    # Unit test các hàm thống kê Clauset, BH, Welch
│   └── test_07_collaborative_svd/     # Test ánh xạ Bronze/Gold, mô hình và SciPy Sparse
├── run_daily_omdb.bat                  # Launcher nạp OMDb tự động hàng ngày 1-Click
├── requirements.txt                    # Thư viện dùng chung toàn dự án
├── requirements-p02.in / .lock         # Khóa phụ thuộc tái lập môi trường chuẩn P02
├── BaoCao_TongKet_IT4930.tex           # Mã nguồn LaTeX Quyển báo cáo tổng kết BTL
└── BaoCao_TongKet_IT4930.pdf           # Quyển báo cáo học thuật hoàn chỉnh (PDF)
```

---

## 📑 6. Quyển Báo Cáo Tổng Kết Học Thuật (Academic Report)

Toàn bộ cơ sở lý thuyết toán học, các bước chứng minh thuật toán, kiểm định thống kê và tổng hợp kết quả thực nghiệm được biên soạn chuẩn mực tại:
👉 **`BaoCao_TongKet_IT4930.pdf`** *(biên dịch trực tiếp từ `BaoCao_TongKet_IT4930.tex`)*.

- **Chương 1:** Tổng quan hệ thống và phân tích nghiệp vụ chuỗi giá trị điện ảnh
- **Chương 2:** Chi tiết kỹ nghệ Hồ dữ liệu Lakehouse, làm sạch, khử trùng lặp và đối khớp Jaro-Winkler (P01)
- **Chương 3:** Quản trị chất lượng dữ liệu, hợp đồng Pandera và kho đặc trưng điện ảnh (P02)
- **Chương 4:** Khám phá dữ liệu phim và động học lũy thừa của doanh thu phòng vé (P03)
- *(Các chương tiếp theo tương ứng từ P04 đến P10)*.
