# 🎬 SOICT Movie Intelligence & Decision Platform (IT4930)

**Hệ thống Trí tuệ Dữ liệu Điện ảnh, Khám phá Xu hướng Phòng vé & Gợi ý Phim Đa Nguồn Toàn Diện**  
*(Comprehensive Movie Intelligence, Box Office Dynamics & Multi-Source Recommendation Platform)*

- **Học phần:** Nhập môn Khoa học Dữ liệu (`IT4930`) — Trường Công nghệ Thông tin và Truyền thông (SOICT), Đại học Bách khoa Hà Nội
- **Kỳ học:** 2026.1 · **Nhóm thực hiện:** Nhóm 4 (10 thành viên) · **GVHD:** TS. Nguyễn Văn Sơn
- **Kho dữ liệu Lakehouse (Google Drive):** [Tải thư mục `data/` tại đây](https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi)
- **Tài liệu chính trong repo:** [Báo cáo tổng kết (PDF)](BaoCao_TongKet_IT4930.pdf) · [Slide thuyết trình (PDF)](Slide_ThuyetTrinh_IT4930.pdf) · [Đặc tả kiến trúc luồng hệ thống](PhanTich_Luong_HeThong_SOICT_Movie_DSS.md) · [Cẩm nang vận hành nhóm](HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md)

---

## 1. Tổng Quan & Kiến Trúc Hệ Thống

Dự án xây dựng nền tảng **Pre-Release Greenlight Decision Support System (DSS)** và hệ gợi ý phim đa nguồn theo quy trình 7 bước Khoa học Dữ liệu, tổ chức thành **3 Trụ cột (Lanes)** với **10 phân hệ chuyên môn (`P01`–`P10`)**:

1. **Trụ cột I · Dữ liệu & Quản trị (`P01`–`P02`):** Thu thập 6 nguồn thực tế (*TMDB, OMDb, MovieLens 32M, IMDb, Wikipedia, Kaggle*) vào **Medallion Lakehouse** (`20 Bronze → 20 Silver → 10 Gold Star Schema`, `96.187` phim), kiểm định tại chỗ bằng **20 hợp đồng Pandera + SQL Governance** (`239 checks · 0 FAIL`), giám sát Drift và đóng gói **Feature Store v1.1.0**.
2. **Trụ cột II · Phân tích & Học máy (`P03`–`P08`):** Phân tích Pareto & quy đổi trượt giá `CPI-U` (`P03`), dự báo doanh thu tiền phát hành GBDT `P10–P90` kèm TreeSHAP (`P04`), khai phá 2M nhãn cộng đồng ABSA 5 khía cạnh + BERTopic + chỉ số uy tín `CPI` (`P05`), và 3 kênh tín hiệu gợi ý: **Sentence-BERT 384-d** (`P06`), **Bias-Aware Funk-SVD trên 32M ratings** (`P07`), **FP-Growth & động học 20 vũ trụ điện ảnh** (`P08`).
3. **Trụ cột III · Gợi ý lai, XAI & Ứng dụng Web (`P09`–`P10`):** Xếp hạng lai 2 giai đoạn GBDT (`GradientBoostingRegressor`) + MMR + Dual TreeSHAP (`~50 ms` thực đo live, `P09`), cổng **DuckDB In-Memory Gateway (`17 views`)** tự nhận snapshot mới theo chữ ký `mtime + size`, phục vụ đồng thời **2 giao diện Web**:
   - **SOICT Movie DSS (Streamlit — `src/10_web_dashboard/`):** 4 phân hệ hỗ trợ ra quyết định đầu tư & khám phá phim chạy **100% Offline**.
   - **MyCine Full-Stack Web (`api/` + `frontend/`):** Dịch vụ **FastAPI REST Backend** nối thẳng vào Lakehouse + mô hình `P01–P09`, kết hợp giao diện xem phim & phân tích tương tác **Next.js 16 / React 19**.

```mermaid
flowchart LR
  subgraph L1["Trụ Cột I · Dữ Liệu & Quản Trị (P01–P02)"]
    raw["6 Nguồn Dữ Liệu<br/>(49.54M bản ghi · 20 Bronze)"]
    p01["P01 · Medallion Lakehouse<br/>(20 Silver · 10 Gold · 96.187 phim)"]
    p02_gate["P02 · Pandera & SQL Gate<br/>(239 checks · 0 FAIL)"]
    p02_fs["P02 · Feature Store v1.1.0<br/>(29 feat · 11 P04 · Drift)"]
  end

  subgraph L2["Trụ Cột II · Phân Tích & Học Máy (P03–P08)"]
    p03["P03 · EDA & Pareto<br/>(2.588 phim · Gini 0.670 · CPI-U)"]
    p04["P04 · GBDT Phòng Vé<br/>(Complete/Sparse · P10–P90 · SHAP)"]
    p05["P05 · ABSA & CPI<br/>(2M tags · 34 topics · Oscar CPI)"]
    p06_08["P06–P08 · 3 Tín Hiệu<br/>(SBERT 384d · Funk-SVD · 22.2k FP · 20 Vũ trụ)"]
  end

  subgraph L3["Trụ Cột III · Hybrid XAI & Web (P09–P10)"]
    p09["P09 · Hybrid Ranker<br/>(HR@10 87.5% · GBDT+MMR · ~50ms)"]
    gw["P10 · DuckDB Gateway<br/>(17 In-Memory views · Cache mtime)"]
    st["P10a · Streamlit DSS<br/>(4 Phân hệ · 100% Offline)"]
    mycine["P10b · MyCine Web<br/>(FastAPI + Next.js 16)"]
  end

  raw --> p01 --> p02_gate
  p02_gate ==> p02_fs
  p02_gate --> p03 & p05 & p06_08
  p02_fs ==> p04
  p03 ==> p04
  p05 --> p09
  p05 ==> gw
  p06_08 ==> p09 & gw
  p04 ==> gw
  p09 ==> gw
  gw ==> st & mycine
```

> **Nguyên tắc dữ liệu cốt lõi:**
> - **Tách biệt Batch Snapshot và suy luận động:** Kho dữ liệu `P01–P02` cập nhật theo kỳ để tránh lỗi *Right-Censoring* (phim mới ra rạp chưa đủ vòng đời doanh thu & giải thưởng); tầng suy luận `P04/P09/P10` chạy động cục bộ tức thời.
> - **Trung thực dữ liệu (`NULL ≠ 0`):** Giữ nguyên `NULL` cho `84.430` phim archive thiếu trường tài chính (`P02`) và `2.150` phim thiếu bằng chứng giải thưởng (`P05`).
> - **Phân biệt hai chỉ số `CPI`:** **`CPI-U`** (`P03/P04`) là chỉ số lạm phát BLS để quy đổi USD về giá trị thực; **`CPI`** (`P05`) là *Cultural Prestige Index* (uy tín nghệ thuật từ Oscar/Cannes/BAFTA/Golden Globe) và **tuyệt đối không đưa vào `P04`** để chống rò rỉ hậu phát hành.
> - **Phân biệt ROI mô hình và hòa vốn thực:** `ROI P04 = 100 × (revenue / budget - 1)` chưa trừ chi phí P&A và chia rạp; ngưỡng hòa vốn thực ngành điện ảnh là `revenue ≥ 2.5 × budget` (`P03`: `66.6%` phim không đạt mốc này).

---

## 2. Danh Sách Phân Hệ & Kết Quả Thực Nghiệm (`P01`–`P10`)

| Mã | Phân hệ | Thành viên phụ trách (MSSV) | Công nghệ & Kết quả nổi bật |
| :---: | :--- | :--- | :--- |
| **P01** | Data Pipeline & Lakehouse | **Lưu Phúc Bảo** *(202416131 — Nhóm trưởng)* | Thu nạp 6 nguồn → `20 Bronze` (`49.54M` dòng) → `20 Silver` (`37.95M` dòng, ER 2 lớp Exact + Jaro-Winkler) → `10 Gold Star Schema` (`96.187` phim, `0.00%` khóa ngoại mồ côi). |
| **P02** | Data Quality & Feature Store | **Nguyễn Tất Lê Huy** *(20235109)* | `20` hợp đồng Pandera + SQL Governance trên `20 Silver + 7 Gold` (`239 checks`: `202 PASS · 37 WARN · 0 FAIL`); Feature Store v1.1.0 (`29` đặc trưng tổng, tách riêng `11` đặc trưng tiền phát hành cho P04); Drift: Rating không lệch (`KS = 0.00897`, `PSI = 0.00212`), Budget danh nghĩa lệch mạnh (`PSI = 0.765`). |
| **P03** | EDA & Box Office Dynamics | **Nguyễn Văn Phú Thái** *(20235214)* | Cohort chuẩn `2.588` phim (`1980–2001`, quy đổi `CPI-U`): `Gini = 0.670`, `α = 3.60`; Top 10% gom `50.7%` doanh thu & `72.6%` lợi nhuận; `66.6%` dưới ngưỡng `2.5×`; mùa Hè cao hơn `+54.8%`; `ρ(Metascore, Gross) = 0.05`. |
| **P04** | Box Office Prediction & XAI | **Nguyễn Đức Nguyên** *(202416305)* | LightGBM Huber + CQR `P10–P90`, phân loại ROI và TreeSHAP. Kết quả complete đã lưu trước cập nhật sparse: `RMSE log = 0.7875`, `MdAPE = 45.21%`, phủ `86.38%`, F1 bom tấn `0.6577`. Sparse mới với đầu vào basic: `RMSE log = 0.9510`, `MdAPE = 48.15%`, phủ `72.8%`; với đầu vào complete, độ phủ là `76.8%`. Đánh giá hồi cứu, chưa có test độc lập mới. |
| **P05** | NLP Tag Semantics, ABSA & CPI | **Hồ Đoàn Bảo Châu** *(202400032)* | Khai phá `2.000.072` nhãn MovieLens (`129.041` canonical keys), **BERTopic** (`34` chủ đề, diversity `0.962`), cảm xúc **ABSA 5 khía cạnh** & chỉ số uy tín nghệ thuật **CPI** (`444` phim có giải thưởng được chấm điểm, `2.150` phim giữ `NULL`). |
| **P06** | Semantic Search | **Phạm Đức Mạnh** *(20235155)* | Sentence-BERT `all-MiniLM-L6-v2` (384 chiều) trên `10.885` phim có mô tả (overview TMDB hoặc plot OMDb); độ trễ truy vấn khoảng `17 ms` trên CPU (dao động 12–20 ms, riêng tìm kiếm ≈1.2 ms); 53 test. |
| **P07** | Collaborative Filtering | **Nguyễn Hoàng Anh** *(202416121)* | Bias-Aware **Funk-SVD** (`64` latent factors, `scipy.sparse.coo_matrix` + Numba) trên `31.995.478` đánh giá (`186.629` users × `65.531` movies), chia thời gian 90/10: `RMSE = 0.958`, `MAE = 0.721` (vượt baseline `8.72%`, sampled `HR@10 = 67.7%`). |
| **P08** | Association Rules & Franchises | **Hoàng Ngọc Nam** *(20235172)* | Tự cài **FP-Growth** trên `198.357` giỏ × `2.485` phim: `22.215` luật `Lift > 1.5` (`15.128` luật `Lift > 2.0`, `Lift_max = 8.01`, `Zhang = 0.625`); động học **20 vũ trụ điện ảnh** (`11/15` franchise `>5` phim suy giảm doanh thu thực `5–8%/phần`; `82/82` tests PASS). |
| **P09** | Hybrid Recommender & XAI | **Nguyễn Quang Huy** *(20230039)* | Kiến trúc lai 2 giai đoạn (P06 SBERT + P07 Funk-SVD + P08 FP-Growth + P05 Tags/CPI → `GradientBoostingRegressor` + MMR): `HR@10 = 87.5%`, `NDCG@10 = 0.4414`, `MRR@10 = 0.6792` (05/12/2026), mục tiêu `<45 ms` (thực đo live `~50 ms`) kèm **Dual TreeSHAP** 6 nhóm. |
| **P10** | Web DSS & MyCine Platform | **Lê Quang Phúc** *(202416316)* | **DuckDB In-Memory Gateway** (`17 views`, Disk Cache `mtime+size` khởi động lạnh `5.1s`), **Streamlit Web DSS** 4 phân hệ 100% Offline (`98/98` tests P09+P10 PASS), và tích hợp **MyCine Full-Stack** (`api/` FastAPI + `frontend/` Next.js 16). |

---

## 3. Cấu Trúc Thư Mục Dự Án

```text
IT4930-Project-Film/
├── api/                                # MyCine FastAPI Backend (nối DuckDB Gateway & P01–P09)
│   ├── main.py                         # Khởi tạo FastAPI & các endpoint /api/v1/*
│   ├── services.py                     # Nghiệp vụ Next-Up, Semantic Search, Cinema DNA, Franchise
│   ├── crosswalk.py                    # Đối khớp thực thể phim (TMDB / IMDb / Title+Year)
│   └── schemas.py                      # Pydantic request/response schemas
├── frontend/                           # MyCine Next.js 16 + React 19 + Tailwind CSS v4 Frontend
│   ├── app/                            # App Router pages & Next.js API routes (/api/intelligence/*)
│   ├── components/intelligence/        # AspectRadarSvg, NextUpRecommendations, UserTasteProfileCard
│   ├── database/                       # MySQL migrations & seed scripts
│   ├── docker-compose.yml              # Container MySQL 8.4 cho MyCine
│   └── package.json
├── src/                                # Mã nguồn 10 phân hệ Khoa học Dữ liệu (P01 -> P10)
│   ├── 01_data_pipeline/               # P01: Ingestion, Bronze->Silver ER, Silver->Gold Star Schema
│   ├── 02_data_quality/                # P02: Pandera Contracts, SQL Governance, Drift & Feature Store
│   ├── 03_eda_analytics/               # P03: CPI-U, Pareto/Lorenz, Seasonality, Prestige Paradox
│   ├── 04_box_office_prediction/       # P04: LightGBM/CatBoost v2, CQR P10–P90, TreeSHAP
│   ├── 05_nlp_movie_absa/              # P05: Tag Filtering, BERTopic, ABSA 5 khía cạnh & Oscar CPI
│   ├── 06_semantic_search/             # P06: Sentence-BERT 384-d Corpus & Vector Index
│   ├── 07_collaborative_svd/           # P07: Bias-Aware Funk-SVD (Numba + SciPy COO)
│   ├── 08_association_franchise/       # P08: FP-Growth Engine & 20 Franchises Dynamics
│   ├── 09_hybrid_recommender/          # P09: Two-Stage Hybrid GBDT + MMR + Dual TreeSHAP
│   └── 10_web_dashboard/               # P10: DuckDB Gateway (17 views) & Streamlit DSS (4 phân hệ)
├── data/                               # Medallion Lakehouse (Tải từ Google Drive, bị ignore trên Git)
│   ├── 01_bronze/                      # 20 tệp Parquet thô (49.54M bản ghi)
│   ├── 02_silver/                      # 20 tệp Parquet đã làm sạch (37.95M bản ghi)
│   ├── 03_gold/                        # 10 tệp Parquet Star Schema (96.187 phim)
│   └── p05_sentiment_annotation/       # Dữ liệu nhãn cảm xúc P05 đã rà soát
├── deliveries/                         # Gói bàn giao đóng gói sẵn có SHA-256 (p02, p03, p04, p05, p08)
├── docs/                               # Tài liệu kỹ thuật, chương báo cáo & đồ họa (01_p01 -> 10_p10)
├── tests/                              # Bộ kiểm thử tự động Pytest cho toàn bộ P01–P10
├── .archify/                           # Sơ đồ kiến trúc HTML tương tác (soict-movie-dss.html)
├── run_api.py                          # Trình khởi chạy MyCine FastAPI Backend (port 8000)
├── requirements.txt                    # Thư viện Python chuẩn (Data, ML, NLP, XAI, FastAPI)
├── BaoCao_TongKet_IT4930.pdf           # Báo cáo tổng kết học phần
└── Slide_ThuyetTrinh_IT4930.pdf        # Slide thuyết trình bảo vệ
```

---

## 4. Hướng Dẫn Cài Đặt & Khởi Chạy

### Bước 1: Clone mã nguồn & tải dữ liệu Lakehouse
```powershell
git clone https://github.com/luuphucbao/IT4930-Project-Film.git
cd IT4930-Project-Film
```
Tải thư mục dữ liệu từ **[Google Drive Nhóm 4](https://drive.google.com/drive/folders/154ww2C4unKhcLqtcGQxbsAmIpPUaQxLn?hl=vi)** và giải nén vào `data/` sao cho có đủ `data/02_silver/` (`20` tệp `.parquet`) và `data/03_gold/` (`10` tệp `.parquet`).

> **Lưu ý:** Toàn bộ hệ thống `P02`–`P10` sử dụng **DuckDB In-Memory Views** đọc trực tiếp từ các tệp Parquet trong `data/02_silver/` và `data/03_gold/`, không phụ thuộc vào đường dẫn tuyệt đối trong file `movie_lakehouse.duckdb`.

### Bước 2: Cài đặt môi trường Python (khuyến nghị Python 3.10–3.12)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Cài PyTorch CPU trước (~150 MB, tránh tải nhầm CUDA ~2.5 GB)
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu

# Cài toàn bộ thư viện của dự án + Streamlit
python -m pip install -r requirements.txt
python -m pip install streamlit
```

### Bước 3: Khởi tạo các tệp mô hình dung lượng lớn *(dành cho máy mới clone)*
Các gói `P02, P03, P04, P05, P08` đã có sẵn trong `deliveries/` và `src/*/outputs/`. Riêng các tệp nhị phân lớn của `P06, P07, P09` nằm trong `.gitignore`; chạy 3 lệnh sau để kích hoạt đầy đủ động cơ thật trên Phân hệ 1 và FastAPI:
```powershell
# 1. Tạo chỉ mục vector Sentence-BERT (P06)
python -m src.06_semantic_search.run

# 2. Huấn luyện mô hình Funk-SVD trên 32M đánh giá (P07)
#    (Nếu bỏ qua, P09 sẽ tự dùng svd_fallback_model.npz nhẹ từ Gold ratings)
python -m src.07_collaborative_svd.run_all

# 3. Huấn luyện bộ xếp hạng lai ghép GBDT + TreeSHAP (P09)
python -m src.09_hybrid_recommender.run_pipeline
```

---

### Chế độ A — Khởi chạy SOICT Movie DSS (Streamlit · 4 Phân hệ · 100% Offline)
```powershell
python -m streamlit run src/10_web_dashboard/app.py
```
Truy cập **`http://localhost:8501`** để sử dụng 4 phân hệ điều hành:
1. **Phân Hệ 1 — Khám Phá & Gợi Ý Phim:** Truy hồi ngữ nghĩa SBERT (`P06`), lọc cộng tác Funk-SVD (`P07`), luật xem kèm FP-Growth (`P08`) và xếp hạng lai GBDT + Dual TreeSHAP (`P09`).
2. **Phân Hệ 2 — Ngữ Nghĩa Thẻ & Nghịch Lý Danh Giá:** Radar cảm xúc ABSA 5 trục, Đám mây bình luận Word Cloud, chủ đề BERTopic và chỉ số uy tín nghệ thuật Oscar/CPI (`P05`).
3. **Phân Hệ 3 — Dự Báo Phòng Vé & Studio Simulator:** Giả lập kịch bản What-if tiền phát hành (ngân sách, tháng chiếu, thể loại, độ tuổi) với khoảng dự báo `P10–P90`, xác suất hòa vốn/bom tấn và thác nước TreeSHAP (`P04`).
4. **Phân Hệ 4 — Bảng Vàng Điện Ảnh & Động Học Franchise:** Wikipedia Benchmarks (`P01`), đường cong Lorenz Pareto thực nghiệm (`P03`), bản đồ 20 vũ trụ điện ảnh, đường cong suy giảm sequel và mạng lưới xem kèm FP-Growth (`P08`).

---

### Chế độ B — Khởi chạy MyCine Full-Stack (FastAPI Backend + Next.js Frontend)

**1. Khởi chạy FastAPI Backend (`api/`):**
```powershell
python run_api.py
```
API chạy mặc định tại **`http://localhost:8000`** (tài liệu Swagger tại `http://localhost:8000/docs`, đổi cổng qua biến môi trường `MYCINE_API_PORT`).

**2. Khởi chạy MySQL & Next.js Frontend (`frontend/`):**
```powershell
cd frontend
Copy-Item .env.example .env

# Khởi động MySQL 8.4 bằng Docker (hoặc dùng MySQL cục bộ trên port 3306)
docker compose up -d

# Cài đặt thư viện Node.js, tạo schema & nạp dữ liệu mẫu
npm install
npm run db:migrate
npm run db:seed

# Khởi động giao diện Next.js
npm run dev
```
Truy cập **`http://localhost:3000`**.

#### Các Endpoint chính của MyCine FastAPI Backend
| Method | Endpoint | Chức năng |
| :---: | :--- | :--- |
| `GET` | `/health` | Kiểm tra trạng thái Lakehouse, số phim đã lập chỉ mục, trạng thái `P09` & `P08`. |
| `POST` | `/api/v1/resolve-entity` | Đối khớp phim ngoài (`tmdb_id`, `imdb_id`, `title + year`) sang `movie_key` nội bộ. |
| `GET` | `/api/v1/movies/search-lakehouse` | Tìm kiếm nhanh danh mục phim trong DuckDB Lakehouse. |
| `POST` | `/api/v1/recommend/next-up` | Gợi ý phim tiếp theo từ lịch sử xem / phim mồi (kèm giải thích tín hiệu `P09`). |
| `GET` | `/api/v1/search/semantic` | Tìm kiếm ngữ nghĩa theo mô tả tự do bằng Sentence-BERT (`P06`), hỗ trợ lọc thể loại/năm. |
| `GET` | `/api/v1/movies/{movie_key}/intelligence` | Trả về hồ sơ thông minh của phim: ABSA 5 khía cạnh, CPI (`P05`) & lộ trình Franchise (`P08`). |
| `POST` | `/api/v1/user/cinema-dna` | Phân tích hồ sơ gu điện ảnh (*Cinema DNA*) từ danh sách phim đã xem/yêu thích. |
| `GET` | `/api/v1/benchmarks/franchise` | Truy xuất lộ trình vũ trụ điện ảnh & thống kê phần tiếp theo (`P08`). |

---

## 5. Chạy Pipeline & Kiểm Thử Tự Động (`pytest`)

| Phân hệ | Lệnh chạy lại Pipeline | Lệnh chạy kiểm thử (`pytest`) |
| :---: | :--- | :--- |
| **P01** | `python src/01_data_pipeline/bronze_to_silver.py; python src/01_data_pipeline/silver_to_gold.py` | `python -m pytest tests/test_01_pipeline -v` |
| **P02** | `python -m src.02_data_quality.run` | `python -m pytest tests/test_02_quality tests/test_02_features tests/test_02_drift tests/test_02_delivery -v` |
| **P03** | `python src/03_eda_analytics/run_all.py` | `python -m pytest tests/test_03_eda -v` |
| **P04** | `python -m src.04_box_office_prediction.run_all` | `python -m pytest tests/test_04_box_office_prediction -v` |
| **P05** | `python -m src.05_nlp_movie_absa.run_all` | `python -m pytest tests/test_05_nlp_movie_absa -v` |
| **P06** | `python -m src.06_semantic_search.run` | `python -m pytest tests/test_06_semantic_search -v` |
| **P07** | `python -m src.07_collaborative_svd.run_all` | `python -m pytest tests/test_07_collaborative_svd -v` |
| **P08** | `python -m src.08_association_franchise.run_all` | `python -m pytest tests/test_08_association_franchise -v` |
| **P09** | `python -m src.09_hybrid_recommender.run_pipeline` | `python -m pytest tests/test_09_hybrid_recommender -v` |
| **P10** | `python -m src.10_web_dashboard.run_pipeline` | `python -m pytest tests/test_10_web_dashboard -v` |

Chạy kiểm thử tích hợp nhanh cho toàn bộ tầng gợi ý & Web (`P09` + `P10`):
```powershell
python -m pytest tests/test_09_hybrid_recommender tests/test_10_web_dashboard -v
```

---

## 6. Tài Liệu Chi Tiết Theo Phân Hệ

- **Báo cáo & Thuyết trình:** [BaoCao_TongKet_IT4930.pdf](BaoCao_TongKet_IT4930.pdf) · [Slide_ThuyetTrinh_IT4930.pdf](Slide_ThuyetTrinh_IT4930.pdf) · [KICH_BAN_THUYET_TRINH_TAM_THOI_IT4930.md](KICH_BAN_THUYET_TRINH_TAM_THOI_IT4930.md)
- **Kiến trúc & Vận hành:** [PhanTich_Luong_HeThong_SOICT_Movie_DSS.md](PhanTich_Luong_HeThong_SOICT_Movie_DSS.md) · [HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md](HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md) · [Sơ đồ kiến trúc tương tác (.archify)](.archify/workflow-soict-movie-dss-20261203-091313/soict-movie-dss.html)
- **Tài liệu từng mảng:** [P01](docs/01_p01/README.md) · [P02](docs/02_p02/README.md) · [P03](docs/03_p03/README.md) · [P04](docs/04_p04/README.md) · [P05](docs/05_p05/README.md) · [P06](docs/06_p06/README.md) · [P07](docs/07_p07/README.md) · [P08](docs/08_p08/README.md) · [P09](docs/09_p09/chapter_p09.tex) · [P10](docs/10_p10/chapter_p10.tex)
- **MyCine Frontend & DB Docs:** [frontend/docs/repository_structure.md](frontend/docs/repository_structure.md) · [frontend/docs/database.md](frontend/docs/database.md)
