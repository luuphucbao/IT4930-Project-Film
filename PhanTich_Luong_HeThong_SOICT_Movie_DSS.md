# Đặc Tả & Phân Tích Kiến Trúc Luồng Hệ Thống — SOICT Movie Intelligence & Decision Platform (IT4930)

> **Mục đích tài liệu:** Đặc tả kiến trúc chuẩn hóa, đầy đủ ngữ cảnh kỹ thuật và nghiệp vụ (tối ưu cho cả **thành viên nhóm** lẫn **AI Agent đọc tiếp ngữ cảnh** để hỗ trợ bảo vệ, viết báo cáo hoặc phát triển tiếp).  
> **Sơ đồ tương tác chuẩn (Single Visual Reference):** [soict-movie-dss.html](.archify/workflow-soict-movie-dss-20261203-091313/soict-movie-dss.html) · Đặc tả đồ thị: [candidate.json](.archify/workflow-soict-movie-dss-20261203-091313/candidate.json)  
> **Cập nhật lần cuối:** `2026-12-07` · **Trạng thái kiểm thử tích hợp P09 + P10:** `98/98 tests PASS`

---

## 1. Tổng Quan Kiến Trúc & Nguyên Lý Thiết Kế

**SOICT Movie Intelligence & Decision Platform (P01–P10)** là hệ thống **Pre-Release Greenlight Decision Support System (DSS)** hỗ trợ hãng phim ra quyết định duyệt đầu tư dự án phim trước khi quay (kịch bản mẫu: duyệt dự án *Sci-Fi gốc $150M chiếu tháng 7/2026*).

### 1.1. Kiến trúc 3 Trụ cột (Lanes) & 3 Giai đoạn (Phases)

| Trụ cột (Lane) | Phạm vi phân hệ | Nhiệm vụ cốt lõi |
| :--- | :---: | :--- |
| **Trụ Cột I · Dữ Liệu & Quản Trị** | `P01–P02` | Thu thập 6 nguồn thô theo kỳ (*Periodic Batch Snapshot*), chuẩn hóa Medallion (`Bronze → 20 Silver → 10 Gold`), chạy cổng kiểm định tại chỗ `P02 · Pandera` (239 quy tắc, `0 FAIL`), giám sát Drift và xuất Feature Store. |
| **Trụ Cột II · Phân Tích & Học Máy** | `P03–P08` | Phân tích quy luật phòng vé & lạm phát `CPI-U` (P03), NLP cảm xúc 5 khía cạnh & chỉ số uy tín `CPI` (P05), 3 tín hiệu gợi ý + 20 Vũ trụ (P06–P08) và dự báo doanh thu tiền phát hành GBDT `P10–P90` (P04). |
| **Trụ Cột III · Web & XAI** | `P09–P10` | Xếp hạng gợi ý lai 2 giai đoạn GBDT + MMR + Dual TreeSHAP `~50 ms` (P09), cổng DuckDB In-Memory `17 views` tự nạp Snapshot mới (P10 Gateway) phục vụ song song **Web DSS Streamlit 4 phân hệ 100% Offline** và **MyCíne Full-Stack** (`api/` FastAPI + `frontend/` Next.js 16). |

- **3 Giai đoạn thực thi ngang (`phases`):**
  1. `1. Medallion Batch (P01)` *(cột 0–2)*: Nạp 6 nguồn, làm sạch Silver, dựng Gold Star Schema.
  2. `2. Kiểm Định & Huấn Luyện (P02–P08)` *(cột 3–4)*: Cổng kiểm định Pandera + SQL Governance, Feature Store, huấn luyện EDA/NLP/ML/RecSys.
  3. `3. Web DSS & Chốt Greenlight` *(cột 5)*: Phục vụ suy luận động tức thời và ra quyết định đầu tư.
- **Tuyến xương sống chính (`mainPath`, 8 nút):**
  `raw_sources` → `p01_bronze_silver` → `p01_gold` → `p02_pandera` → `p02_feature_store` → `p04_boxoffice` → `p10_gateway` → `p10_web_dss`.

### 1.2. Mô hình vận hành 2 tầng tách biệt (Batch Snapshot vs. Dynamic Inference)

1. **Tầng Dữ liệu nền — Periodic Batch Snapshot (`P01–P02`):**
   - **Không chạy real-time streaming** vì bài toán *Pre-Release Greenlight DSS* cần tránh lỗi **cắt cụt phải (*Right-Censoring*)**: phim mới ra rạp 1–2 tuần chỉ mới thu `30–40%` doanh thu vòng đời và chưa có kết quả Oscar năm sau; ngoài ra `97.8%` trong `8.764` bản ghi TMDB 2026 khuyết vốn/doanh thu.
   - Khi chạy lại batch `P01 → P02` cuối quý/mùa phim để xuất bộ Parquet mới, **Disk Cache kiểm tra chữ ký nguồn (`mtime + file size`)** trong `data_gateway.py` tự động xả cache cũ và nạp Snapshot mới **không cần sửa code Web**.
2. **Tầng Suy luận & Tương tác — 100% Động, 100% Offline (`P04, P09, P10`):**
   - Mọi thao tác đổi ngân sách/tháng chiếu/thể loại ở Phân hệ 3 (**LightGBM + TreeSHAP** của P04) hay chọn phim mồi Cold-Start ở Phân hệ 1 (**`GradientBoostingRegressor` GBDT + MMR + Dual TreeSHAP** của P09, thực đo live `~50 ms`) đều chạy trực tiếp trên máy cục bộ, tự sinh Poster SVG Offline, không gọi API ngoài.

### 1.3. Sơ Đồ Luồng Quy Trình (Khớp 100% với `soict-movie-dss.html` — 12 Nút, 16 Cạnh)

```mermaid
flowchart LR
  subgraph L1["Trụ Cột I · Dữ Liệu & Quản Trị (P01–P02)"]
    raw_sources["6 Nguồn Dữ Liệu<br/>(49.54M bản ghi · 20 Bronze)"]
    p01_bronze_silver["P01 · Bronze–Silver<br/>(37.95M Silver · 20 bảng)"]
    p01_gold["P01 · Gold Star<br/>(10 bảng · 96.187 phim)"]
    p02_pandera["P02 · Pandera<br/>(20S+7G · 239 checks · 0 FAIL)"]
    p02_feature_store["P02 · Feature Store<br/>(29 feat · 11 P04 · KS 0.009)"]
  end

  subgraph L2["Trụ Cột II · Phân Tích & Học Máy (P03–P08)"]
    p05_nlp["P05 · ABSA & CPI<br/>(2M thẻ · 34 chủ đề · CPI Uy tín)"]
    p06_p08_signals["P06–P08 · 3 Tín Hiệu<br/>(SBERT 384d · SVD · 22.2k FP · 20 Vũ trụ)"]
    p03_eda["P03 · EDA & Pareto<br/>(2.588 phim · Gini 0.670 · CPI-U)"]
    p04_boxoffice["P04 · GBDT Phòng Vé<br/>(Complete/Sparse · CPI-U · P10–P90)"]
  end

  subgraph L3["Trụ Cột III · Web & XAI (P09–P10)"]
    p09_hybrid["P09 · Hybrid Ranker<br/>(HR@10 87.5% · GBDT+MMR · Dual TreeSHAP)"]
    p10_gateway["P10 · DuckDB Gateway<br/>(17 views · Cache mtime)"]
    p10_web_dss["P10 · Web DSS & MyCíne<br/>(Streamlit Offline + FastAPI/Next.js · 98/98 tests)"]
  end

  raw_sources -->|6 nguồn thô| p01_bronze_silver
  p01_bronze_silver -->|20 Silver| p01_gold
  p01_gold -->|20S+7G| p02_pandera
  p02_pandera ==>|0 FAIL| p02_feature_store
  p02_pandera -->|tài chính| p03_eda
  p02_pandera -->|đã duyệt| p06_p08_signals
  p02_pandera -->|thẻ/Oscar| p05_nlp
  p02_feature_store ==>|11 đặc trưng P04| p04_boxoffice
  p03_eda ==>|P03 & CPI-U| p04_boxoffice
  p05_nlp -->|thẻ & CPI P05| p09_hybrid
  p05_nlp ==>|ABSA & Word Cloud| p10_gateway
  p06_p08_signals ==>|3 kênh ứng viên| p09_hybrid
  p06_p08_signals ==>|20 Vũ trụ & Corpus| p10_gateway
  p04_boxoffice ==>|bundle P04 + SHAP| p10_gateway
  p09_hybrid ==>|P09 + XAI| p10_gateway
  p10_gateway ==>|17 views| p10_web_dss
```

---

## 2. Đặc Tả Chi Tiết 12 Nút (Nodes Specification)

### 2.1. Trụ Cột I · Dữ Liệu & Quản Trị (P01–P02)

#### 1. `raw_sources` — **6 Nguồn Dữ Liệu** *(Type: `external` · Col 0)*
- **Mô tả kỹ thuật:** Hợp nhất 6 nguồn thực tế vào **20 tệp Parquet tầng Bronze** (`49.54M` bản ghi thô): **TMDB API**, **OMDb API**, **MovieLens 32M**, **IMDb Non-Commercial (`title.basics`, `title.ratings`)**, **Wikipedia Curated** (Highest-Grossing, Most Expensive, AFI 100, Franchises) và **Kaggle Movies Dataset**.
- **Chính sách bất biến:** Tầng Bronze lưu nguyên bản (immutable checkpointing) để kiểm toán và tái lập mọi chỉ số.
- **Mã nguồn:** `src/01_data_pipeline/ingestion.py:4-22,93-120`; `bronze_to_silver.py:58-79`.

#### 2. `p01_bronze_silver` — **P01 · Bronze–Silver** *(Type: `backend` · Col 1)*
- **Mô tả kỹ thuật:** Chạy **Entity Resolution 2 lớp** (khớp chính xác *Exact* kết hợp khớp mờ *Jaro-Winkler*) để đồng nhất thực thể phim giữa 6 nguồn; vá các lỗi dữ liệu thô thực tế như chuỗi tiền tệ Wikipedia `F8$1,238,764,765` (*The Fate of the Furious*, trước đây bị parse nhầm thành `$81.24B`).
- **Đầu ra:** **20 bảng Parquet tầng Silver** (`37.95M` bản ghi, gồm 2 bảng IMDb `silver_imdb_title_basics`, `silver_imdb_title_ratings`), làm giàu offline cho `84.430` phim archive (độ phủ thể loại `98.2%`, điểm IMDb `88.8%`).
- **Mã nguồn:** `src/01_data_pipeline/bronze_to_silver.py:6-15,55-102`.

#### 3. `p01_gold` — **P01 · Gold Star** *(Type: `database` · Col 2)*
- **Mô tả kỹ thuật:** Tổng hợp từ `13/20` bảng Silver bắt buộc thành **Star Schema 10 bảng** (`96.187` phim), đăng ký trong `movie_lakehouse.duckdb`:
  - *6 Dimension:* `dim_movie`, `dim_genre`, `dim_franchise`, `dim_person`, `dim_date`, `dim_user`.
  - *2 Fact:* `fact_box_office_financials`, `fact_movie_ratings`.
  - *2 Bridge:* `bridge_movie_genre`, `bridge_movie_person`.
- **Vai trò lưu trữ:** Là **Single Source of Truth** vật lý; cung cấp Parquet cho toàn bộ hạ nguồn (`P02–P09`) và trực tiếp `15/17` views (`8 Gold + 7 Silver`) cho `P10 · DuckDB Gateway`.
- **Mã nguồn:** `src/01_data_pipeline/silver_to_gold.py:6-14,55-150`.

#### 4. `p02_pandera` — **P02 · Pandera** *(Type: `security` · Col 3)*
- **Mô tả kỹ thuật:** **Cổng kiểm định chất lượng tại chỗ (*read-only control gate*)** với **239 quy tắc** (`202 PASS · 37 WARN · 0 FAIL`):
  - **20 hợp đồng Pandera** chạy trên toàn bộ **20 bảng Silver** (`contracts.py:247-268`).
  - **SQL Domain & FK Governance** chạy trên cả **20 bảng Silver + 7 bảng khóa Gold** (`governance.py:20-100`).
- **Chính sách dữ liệu:** Không nhân bản kho Gold của P01; giữ **Quarantine minh bạch** (không xóa ngầm `84.430` phim archive thiếu trường để tránh *selection bias*); bảo toàn nghiêm ngặt **`NULL ≠ 0`** bằng nullable extension dtypes. Chỉ khi `0 FAIL` mới mở khóa bản Snapshot cho Feature Store và các nhánh phân tích/ML.
- **Mã nguồn:** `src/02_data_quality/contracts.py:14-55,247-285`; `governance.py:20-100`; `run.py:31-38`.

#### 5. `p02_feature_store` — **P02 · Feature Store** *(Type: `database` · Col 4)*
- **Đầu ra chính (v1.1.0, gắn `source_snapshot_id`):**
  1. `movie_features_snapshot.parquet`: **29 đặc trưng cấp độ phim có dữ liệu** (`p04_approved: False` vì chứa 18 biến hậu phát hành/mô tả như `rating_mean_snapshot`, `oscar_prestige_snapshot`, `star_power_snapshot`, `franchise_momentum_snapshot`) — được **P08** và **P10 Gateway** (view `p02_movie_features`) sử dụng.
  2. `trusted_franchise_membership.parquet`: ánh xạ phim–franchise đã xác thực — được **P04**, **P08** và **P10 Gateway** (view `p02_trusted_franchise_membership`) sử dụng.
  3. `p04_candidate_features.parquet`: **11 đặc trưng ứng viên tiền phát hành** (`budget_log1p`, `runtime_minutes`, `release_month_sin/cos`, `is_summer_release`, `genre_count`, `cast_count`, `director_count`, `lead_cast_count`, `competition_density_snapshot`, `budget_per_minute`) — tách riêng cho **P04** để chống rò rỉ hậu phát hành.
- **Kết quả giám sát Drift (2 kiểm định riêng biệt):**
  - *Rating Drift (`32M` MovieLens, `2015–2019` vs `2020–2023`):* **KHÔNG lệch** (`KS D = 0.00897`, `PSI = 0.00212 < 0.1`, `Wasserstein = 0.022` sao, `p = 0.640`; trạng thái `WARN` chỉ do plugin `evidently` không chạy `NOT_RUN`).
  - *Financial Drift (tập Kaggle `1980s` vs `1990–2001`):* **CÓ lệch mạnh** trên tiền danh nghĩa — `budget` (`PSI = 0.765`, `KS D = 0.383`, `p ≈ 4.7e-74`) và lệch nhẹ–trung bình trên `revenue` (`PSI = 0.175`, `KS D = 0.164`), chứng minh bắt buộc phải quy đổi lạm phát `CPI-U` ở P03 & P04.
- **Mã nguồn:** `src/02_data_quality/features.py:26-65,220-292`; `rating_drift.py:16-89`; `artifacts/team-release-02/.../drift/`.

---

### 2.2. Trụ Cột II · Phân Tích & Học Máy (P03–P08)

#### 6. `p05_nlp` — **P05 · ABSA & CPI** *(Type: `backend` · Col 1)*
- **Mô tả kỹ thuật:** Khai phá **2.000.072 nhãn MovieLens** (`129.041` canonical keys), mô hình chủ đề **BERTopic** (`34` chủ đề, diversity `0.962`), phân tích cảm xúc theo **5 khía cạnh (ABSA)** (Kỹ xảo, Kịch bản, Giải trí, Diễn xuất, Âm thanh/Nhạc phim).
- **Chỉ số Uy tín Nghệ thuật (`CPI` — Cultural Prestige Index):** Đối soát OMDb & Wikipedia Oscar theo trọng số (`Oscar ×10`, `Cannes/Venice/Berlin ×8`, `BAFTA ×7`, `Golden Globe ×6`). Trong `2.594` phim đối soát, `444` phim có bằng chứng giải thưởng được chấm điểm CPI, `2.150` phim thiếu bằng chứng giữ **`NULL`** (`unknown_awards_are_zero = false`).
- **Đầu ra:** Gói `deliveries/p05/p05-release-01-team.zip` cấp song song cho **P09** và **P10 Gateway** (Phân hệ 2: Radar 5 trục, Đám mây bình luận Word Cloud, CPI).
- **Mã nguồn:** `src/05_nlp_movie_absa/studies/prestige/pipeline.py:20-60`; `shared/data_loader.py:62-67`.

#### 7. `p06_p08_signals` — **P06–P08 · 3 Tín Hiệu** *(Type: `backend` · Col 2)*
- **P06 (Semantic Search — Sentence-BERT):** Mô hình `all-MiniLM-L6-v2` nhúng 384 chiều trên `10.885` phim có mô tả (overview TMDB hoặc plot OMDb); độ trễ truy vấn khoảng `17 ms` trên CPU (dao động `12–20 ms`; riêng tìm kiếm `≈1.2 ms`). Cấp ứng viên ngữ nghĩa cho **P09** và `movie_corpus.parquet` / `movie_embeddings.npy` cho **P10 Gateway**.
- **P07 (Collaborative Filtering — Funk-SVD):** `64` latent factors, `scipy.sparse.coo_matrix` theo batch `250k` + Numba trên `31.995.478` đánh giá (`186.629` users, `65.531` movies), chia theo thời gian 90/10 (`RMSE = 0.958`, `MAE = 0.721`, tốt hơn baseline `8.72%`; sampled-negative `HR@10 = 67.7%`). Cấp `svd_model.npz` (`p07_full`) cho **P09**.
- **P08 (FP-Growth & Franchise Dynamics):** `22.215` luật kết hợp xem kèm (`Lift > 1.5`, `15.128` luật `Lift > 2.0`) trên `198.357` giỏ × `2.485` phim (`Lift_max = 8.01`, TB `2.39`, `Zhang = 0.625`, tự cài FP-Tree & kiểm định P07) và động học **20 vũ trụ điện ảnh** (`11/15` franchise `>5` phim có độ dốc doanh thu thực CPI-U âm, giảm `5–8%/phần`; `14/15` thấp hơn đỉnh, trung vị `34%` đỉnh; `82/82` pytest). Cấp cho cả **P09** (`CowatchFranchiseEngine`) và **P10 Gateway** (Phân hệ 4).
- **Mã nguồn:** `src/06_semantic_search/search.py`; `src/07_collaborative_svd/model.py`; `src/08_association_franchise/engine.py`.

#### 8. `p03_eda` — **P03 · EDA & Pareto** *(Type: `backend` · Col 3)*
- **Đầu vào:** Đọc trực tiếp từ kho **P01** (4 bảng Gold, 3 bảng Silver, 1 bảng Bronze Kaggle — **không** đọc từ P02 Feature Store để giữ nguyên USD gốc phục vụ quy đổi lạm phát `CPI-U`).
- **Phát hiện chính (cohort chuẩn `archive`, `n = 2.588` phim, `1980–2001`, quy đổi `CPI-U`):**
  - `39.7%` lỗ trên giấy (`revenue < budget`); **`66.6%`** dưới ngưỡng hòa vốn thực `2.5×`.
  - Bất bình đẳng Pareto: **`Gini = 0.670`**, `α = 3.60`; **Top 10% gom `50.7%` doanh thu** và **`72.6%` lợi nhuận**.
  - Mùa vụ & Tăng trưởng: Phim mùa Hè cao hơn **`+54.8%`**; chi phí SX tăng thực `+3.56%/năm` vs doanh thu `+1.60%/năm`.
  - Nghịch lý Danh giá: `ρ(Metascore, Gross) = 0.05` (`p = 0.62`), trung vị phim Oscar `$155M`.
- **Đầu ra:** `p03_analysis_table.parquet`, `er_suspects.csv` và bảng lạm phát `CPI_U` (`config.py`) cấp cho **P04**; `p03_key_findings.json` được **P10 Web UI** đọc trực tiếp.
- **Mã nguồn:** `src/03_eda_analytics/run_all.py`; `data_loader.py:32-76`; `config.py`.

#### 9. `p04_boxoffice` — **P04 · GBDT Phòng Vé** *(Type: `cloud` · Col 4)*
- **Mô tả kỹ thuật:** LightGBM bundle v2 dự báo doanh thu tiền phát hành (`log1p` quy đổi theo **`CPI-U` từ P03**). Loại bỏ tuyệt đối biến hậu phát hành (`imdb_score`, `votes`, `awards`, `CPI Uy tín P05`); thống kê lịch sử đạo diễn/diễn viên/franchise chỉ fit trên `year < t`.
- **Hai profile:**
  - **Complete, kết quả đã lưu trước cập nhật sparse:** trên 646 phim validation, `RMSE log = 0.7875`, `MdAPE = 45.21%`, độ phủ thực nghiệm `P10–P90 = 86.38%`.
  - **Sparse sạch, phép thử trên cùng validation:** đầu vào *basic* thiếu credits đạt `RMSE log = 0.9510`, `MdAPE = 48.15%`, độ phủ `72.8%`; khi dùng sparse với đầu vào *complete*, độ phủ là `76.8%`. Đây là các phép thử khác nhau; chưa có đánh giá độc lập mới.
- **Lượng hóa bất định & XAI:** Khoảng `P10–P90`, 3 xác suất hiệu chuẩn đơn điệu (`F1 bom tấn = 0.6577`) và giải thích cục bộ TreeSHAP.
- **Định nghĩa ROI P04:** `ROI = 100 × (revenue / budget - 1)` (chưa trừ chi phí P&A và chia sẻ rạp — cần tách bạch với ngưỡng hòa vốn thực `2.5×`).
- **Mã nguồn:** `src/04_box_office_prediction/predictor.py:22-80`; `data.py:38-90,217-232`.

---

### 2.3. Trụ Cột III · Web & XAI (P09–P10)

#### 10. `p09_hybrid` — **P09 · Hybrid Ranker** *(Type: `cloud` · Col 2)*
- **Kiến trúc Lai 2 Giai đoạn:**
  - *Stage 1 (Candidate Retrieval):* Gom ứng viên đa kênh từ **P06 SBERT**, **P07 Funk-SVD thật (`p07_full`)**, **P08 `CowatchFranchiseEngine` thật** (`1.605` cặp luật xem kèm & `198` phim franchise trong `corpus_bridge.py:277-310`), **P05 Tags/BERTopic/CPI** và metadata Gold/Silver.
  - *Stage 2 (`GradientBoostingRegressor` của `scikit-learn` + MMR):* Đạt **`HR@10 = 87.5%`**, **`NDCG@10 = 0.4414`**, **`MRR@10 = 0.6792`** trên bộ benchmark đối sánh nội bộ ngày 05/12/2026 gồm 8 ca (vượt xa `Pure SBERT 50%`, `Pure SVD 25%`; đồng hạng `HR@10 = 87.5%` với `Pure Co-Watch` nhưng vượt trội về `NDCG@10: 0.4414 vs 0.3261` và `MRR@10: 0.6792 vs 0.2896`).
- **Độ trễ & Dual TreeSHAP XAI:** Mục tiêu độ trễ đồ án `<45 ms` (gợi ý) và `<15 ms` (TreeSHAP); thực đo live trên `Inception` `~50 ms`. Kết quả thực đo Top-5 `Inception`:
  - `#1 The Dark Knight`: `31.0%` Nolan/Thể loại · `26.2%` SBERT · `25.0%` Xem kèm (P08) · `14.2%` Funk-SVD (P07).
  - `#2 Total Recall` · `#3 Déjà Vu` · `#4 Interstellar` (`69.4%` SBERT).
  - `#5 Catch Me If You Can`: `75.8%` SBERT + `17.4%` Funk-SVD (fan chung DiCaprio), `Đạo diễn/Thể loại = 0%`.
- **Mã nguồn:** `src/09_hybrid_recommender/corpus_bridge.py:277-310`; `candidate_retrieval.py`; `api.py`; `shap_explainer.py`.

#### 11. `p10_gateway` — **P10 · DuckDB Gateway** *(Type: `messagebus` · Col 4)*
- **Singleton `PlatformDataGateway`:** Khởi tạo DuckDB In-Memory đăng ký chính xác **17 views**:
  - *8 Gold views (P01):* `dim_movie`, `fact_box_office_financials`, `fact_movie_ratings`, `dim_genre`, `dim_franchise`, `dim_person`, `bridge_movie_genre`, `bridge_movie_person`.
  - *7 Silver views (P01):* `silver_wikipedia_benchmarks`, `silver_franchise_movie`, `silver_imdb_title_basics`, `silver_imdb_title_ratings`, `silver_movie_enrichment`, `silver_kaggle_movie`, `silver_tags`.
  - *2 Feature Store views (P02):* `p02_movie_features`, `p02_trusted_franchise_membership`.
- **Tích hợp & Tối ưu:** Giải nén trực tiếp `p05-release-01-team.zip`, nạp trực tiếp bảng P06/P08, **Lazy Load** cho `BoxOfficePredictor` (P04) và `HybridMovieRecommenderAPI` (P09); Disk Cache kiểm tra chữ ký nguồn (`mtime + size`) giúp khởi động lạnh giảm `3.3×` (`16.9s → 5.1s`) và tự động nhận Snapshot mới.
- **Mã nguồn:** `src/10_web_dashboard/data_gateway.py:98-120,284-354,988-1295`.

#### 12. `p10_web_dss` — **P10 · Web DSS & MyCíne Platform** *(Type: `frontend` · Col 5)*
- **Giao diện 1 — Web DSS Streamlit 4 Phân hệ 100% Offline (hành trình 60 phút của Robert):**
  - *Phân hệ 4 (`subsystem4_benchmarks_franchise.py`):* Bảng Vàng Doanh thu (biểu đồ chấm điểm *Cleveland dot plot*), đường cong Lorenz Pareto (P03), AFI 100 & 20 Vũ trụ (P08) → trả lời **CEO**.
  - *Phân hệ 2:* Radar cảm xúc 5 trục, Đám mây bình luận Word Cloud & CPI (P05) → trả lời **Đội Sáng tạo**.
  - *Phân hệ 3 (`subsystem3_box_office_simulator.py`):* Studio Simulator What-if (`$150M → $120M`, đổi tháng 7/9, phối `Action+Adventure`, Blumhouse Kinh dị `$15M`) & TreeSHAP (P04) → trả lời **CFO**.
  - *Phân hệ 1 (`subsystem1_recommender.py`):* Gợi ý Cold-Start `~50 ms` & Dual TreeSHAP 6 nhóm (P09) → trả lời **Marketing**.
- **Giao diện 2 — MyCíne Full-Stack (`api/` FastAPI + `frontend/` Next.js 16):** Dùng chung `PlatformDataGateway` để cung cấp REST API (`/api/v1/recommend/next-up`, `/api/v1/search/semantic`, `/api/v1/movies/{movie_key}/intelligence`, `/api/v1/user/cinema-dna`, `/api/v1/benchmarks/franchise`) kết hợp `EntityCrosswalk` 4 tầng và CSDL MySQL 8.4 cho ứng dụng xem phim tương tác.
- **Kiểm chứng:** Poster SVG tự sinh 100% Offline; **`98/98` kiểm thử tích hợp `pytest` P09 + P10 PASS**.
- **Mã nguồn:** `src/10_web_dashboard/app.py`, `subsystem1..4_*.py`; `api/main.py`, `api/services.py`, `api/crosswalk.py`; `frontend/`.

---

## 3. Đặc Tả Liên Kết: Sơ Đồ Quy Trình vs. Đường Đọc Vật Lý

> **Lưu ý quan trọng cho AI Agent đọc tài liệu này:** Cần phân biệt rõ **16 liên kết trên sơ đồ Workflow (`soict-movie-dss.html`)** (biểu diễn *luồng kiểm soát & dòng dữ liệu cốt lõi*) với **các đường đọc file vật lý phụ trợ trong `src/`** (không vẽ thành nét riêng trên HTML để giữ sơ đồ 0 giao cắt).

### 3.1. Toàn bộ 16 liên kết trên sơ đồ `soict-movie-dss.html`

| STT | Mã cạnh (`id`) | Từ nút → Đến nút | Nhãn trên sơ đồ | Kiểu | Ngữ nghĩa quy trình & dữ liệu |
| :-: | :--- | :--- | :--- | :---: | :--- |
| 1 | `e-src-etl` | `raw_sources` → `p01_bronze_silver` | `6 nguồn thô` | `default` | Nạp 49.54M bản ghi (20 tệp Bronze) vào ETL làm sạch & ER 2 lớp. |
| 2 | `e-etl-gold` | `p01_bronze_silver` → `p01_gold` | `20 Silver` | `default` | Xây dựng Star Schema 10 bảng Gold từ 13/20 bảng Silver bắt buộc. |
| 3 | `e-gold-p02` | `p01_gold` → `p02_pandera` | `20S+7G` | `security` | Kiểm định tại chỗ 20 bảng Silver (Pandera) + 7 bảng khóa Gold (SQL). |
| 4 | `e-p02-fs` | `p02_pandera` → `p02_feature_store` | `0 FAIL` | `emphasis` | Đạt `0 FAIL` thì cho phép xuất Feature Store v1.1.0 & báo cáo Drift. |
| 5 | `e-p02-p03` | `p02_pandera` → `p03_eda` | `tài chính` | `default` | *Control Gate:* Mở khóa Snapshot P01 đã duyệt cho P03 phân tích tài chính. |
| 6 | `e-p02-sig` | `p02_pandera` → `p06_p08_signals` | `đã duyệt` | `default` | *Control Gate:* Mở khóa Snapshot P01 đã duyệt cho P06, P07, P08. |
| 7 | `e-p02-p05` | `p02_pandera` → `p05_nlp` | `thẻ/Oscar` | `default` | *Control Gate:* Mở khóa dữ liệu thẻ & giải thưởng đã duyệt cho P05. |
| 8 | `e-fs-p04` | `p02_feature_store` → `p04_boxoffice` | `11 đặc trưng P04` | `emphasis` | Cấp 11 đặc trưng tiền phát hành + `trusted_franchise_membership` cho P04. |
| 9 | `e-p03-p04` | `p03_eda` → `p04_boxoffice` | `P03 & CPI-U` | `emphasis` | Cấp `p03_analysis_table.parquet`, `er_suspects.csv` & bảng lạm phát `CPI-U`. |
| 10 | `e-p05-p09` | `p05_nlp` → `p09_hybrid` | `thẻ & CPI (P05)` | `default` | Giải nén `p05-release-01-team.zip` bổ sung tín hiệu thẻ/chủ đề/CPI cho P09. |
| 11 | `e-p05-gw` | `p05_nlp` → `p10_gateway` | `ABSA & Word Cloud` | `emphasis` | Cấp trực tiếp Radar ABSA, Word Cloud & CPI (P05) qua kênh đáy cho Phân hệ 2. |
| 12 | `e-sig-p09` | `p06_p08_signals` → `p09_hybrid` | `3 kênh ứng viên` | `emphasis` | Đổ ứng viên từ SBERT (P06) + Funk-SVD (P07) + FP-Growth thật (P08) vào P09. |
| 13 | `e-sig-gw` | `p06_p08_signals` → `p10_gateway` | `20 Vũ trụ & Corpus` | `emphasis` | Cấp trực tiếp bảng Franchise/Sequel/Rules (P08) & Corpus/Embeddings (P06) cho Web. |
| 14 | `e-p04-gw` | `p04_boxoffice` → `p10_gateway` | `bundle P04 + SHAP` | `emphasis` | Lazy-load `BoxOfficePredictor` + `TreeExplainer` cho Phân hệ 3. |
| 15 | `e-p09-gw` | `p09_hybrid` → `p10_gateway` | `P09 + XAI` | `emphasis` | Lazy-load `HybridMovieRecommenderAPI` + Dual TreeSHAP cho Phân hệ 1. |
| 16 | `e-gw-web` | `p10_gateway` → `p10_web_dss` | `17 views` | `emphasis` | Cấp 17 DuckDB views In-Memory & API suy luận động cho 4 phân hệ Web Offline. |

### 3.2. Các đường đọc file vật lý phụ trợ trong `src/` (đã ghi chú trong nút, rút gọn nét trên HTML)

| Đường đọc vật lý trong `src/` | Tệp / Bảng cụ thể | Nơi tiêu thụ & Bằng chứng |
| :--- | :--- | :--- |
| `P01 (Gold/Silver)` → `P10 Gateway` | `8 Gold + 7 Silver` Parquet (15/17 DuckDB views) | `src/10_web_dashboard/data_gateway.py:284-304` |
| `P02 Feature Store` → `P10 Gateway` | `movie_features_snapshot` (29 đặc trưng) + `trusted_franchise_membership` (2/17 views) + 6 báo cáo governance/drift | `src/10_web_dashboard/data_gateway.py:988-1022` |
| `P02 Feature Store` → `P08` | `movie_features_snapshot.parquet` (29 đặc trưng) + `trusted_franchise_membership.parquet` | `src/08_association_franchise/config.py:59-96` |
| `P03 EDA` → `P10 Web UI` *(trực tiếp)* | `p03_key_findings.json` & `p03_analysis_table.parquet` | `subsystem4_benchmarks_franchise.py:440-446`; `storytelling_mode.py:45-59` |
| `P01 (Gold/Silver)` → `P03, P04, P05, P06, P07, P08, P09` | Đọc trực tiếp file Parquet từ kho P01 sau khi qua cổng duyệt `P02 · Pandera` (không nhân bản file) | `03/04/05/06/07/08/09` `config.py` / `data_loader.py` |

---

## 4. Các Quy Ước Bất Biến & Điểm Cần Lưu Ý (Guardrails cho Thành Viên & AI Agent)

1. **Tuyệt đối không nhầm lẫn hai khái niệm `CPI`:**
   - **`CPI-U` (P03 & P04):** *Consumer Price Index* (chỉ số lạm phát BLS) dùng để quy đổi ngân sách/doanh thu về giá trị thực.
   - **`CPI` (P05):** *Cultural Prestige Index* (chỉ số uy tín nghệ thuật từ Oscar/Cannes/BAFTA/Golden Globe). **P04 tuyệt đối không dùng `CPI` của P05** để tránh rò rỉ hậu phát hành.
2. **`P02 · Pandera` là cổng kiểm định tại chỗ (*read-only gate*):**
   - Không có lỗi kiến trúc khi `P03, P05, P06–P08` đọc trực tiếp Parquet từ P01 — theo chuẩn Data Engineering, cổng kiểm định chỉ xác nhận `0 FAIL` và gắn `source_snapshot_id`, không sao chép nhân bản dữ liệu.
3. **Phân tách `29` vs `11` đặc trưng ở `P02 · Feature Store`:**
   - P04 chỉ nhận **11 đặc trưng tiền phát hành** (`p04_candidate_features.parquet`) để tránh data leakage; **18 đặc trưng còn lại** (điểm đánh giá, Oscar, sức hút sao/đạo diễn, franchise momentum) vẫn được dùng bởi **P08** và **P10 Gateway (`p02_movie_features`)**.
4. **Chính sách trung thực dữ liệu (`NULL ≠ 0`):**
   - Không điền 0 cho `84.430` phim archive thiếu trường (P02), `2.150` phim thiếu bằng chứng giải thưởng (P05 `unknown_awards_are_zero = false`), hay phim thiếu Metascore (hiển thị `N/A`).
5. **Diễn giải đúng kết quả Drift (P02):**
   - **Điểm đánh giá (`32M` ratings):** **Không lệch** (`KS = 0.00897`, `PSI = 0.00212`).
   - **Tài chính danh nghĩa (`1980s` vs `1990–2001`):** **Có lệch mạnh** ở `budget` (`PSI = 0.765`) và lệch nhẹ ở `revenue` (`PSI = 0.175`) → là căn cứ bắt buộc quy đổi lạm phát `CPI-U`.
6. **Phân biệt ROI P04 với hòa vốn thực:**
   - `ROI P04 = 100 × (revenue / budget - 1)` chưa trừ chi phí marketing (P&A) và phần chia rạp; ngưỡng hòa vốn thực ngành điện ảnh là `revenue ≥ 2.5 × budget` (P03: `66.6%` phim không đạt mốc này).

---

## 5. Nhật Ký Thực Hiện Đồng Bộ `.archify/` Với Đặc Tả Mới Nhất

> **Trạng thái:** ✅ **Đã hoàn tất đồng bộ** lúc **`2026-12-07 01:05 (+07:00)`** (chưa commit) · **Bản kiểm chứng:** `.archify/workflow-soict-movie-dss-20261203-091313/review-6/` (`validate`, `deliver`, `check`, `browser-check` đều **PASS**, xác thực `26/26` dẫn chiếu mã nguồn tại `revision e8c601f`).

Toàn bộ 5 hạng mục cập nhật đã được áp dụng vào `candidate.json` và tái xuất `soict-movie-dss.html` giữ nguyên bố cục **12 nút – 16 cạnh (0 giao cắt)**:

| STT | Vị trí trong `candidate.json` | Nội dung cũ | Nội dung đã cập nhật (`2026-12-07 01:05`) |
| :-: | :--- | :--- | :--- |
| 1 | `meta.repository.revision` *(L13)* | `1323fa1bb9b8978e8f33646a5e184a6f3041d7cc` | `e8c601fb42312ebb788d063566185ee94094f8b6` (`main` hiện tại). |
| 2 | Nút `p06_p08_signals` *(L157)* | `10.795 phim (9.33ms)` | **`10.885 phim (~17 ms CPU; riêng tìm kiếm ~1.2 ms)`** và P07 **`186.629` users** (`RMSE=0.958`, `HR@10=67.7%`). |
| 3 | Nút `p09_hybrid` *(L184–186)* | `Two-Stage LightGBM · XAI`; `Stage 2 LightGBM Reranker: HR@10=87.5%, MRR@10=0.6845`; `Dual TreeSHAP XAI (~10ms)` | `sublabel`: **`Two-Stage GBDT + MMR · XAI`**; `explanation`: **`GradientBoostingRegressor (scikit-learn) + MMR: HR@10=87.5%, NDCG@10=0.4414, MRR@10=0.6792 (05/12/2026)`**; mục tiêu `<45 ms / TreeSHAP <15 ms` (thực đo live `~50 ms`). |
| 4 | Nút `p10_web_dss` *(L212–219)* | `100% Offline · 99/99 tests`; chỉ mô tả Streamlit | `label`: **`P10 · Web DSS & MyCíne`**, `tag`: **`100% Offline · 98/98 tests`**, bổ sung mô tả **MyCíne Full-Stack (`api/` FastAPI + `frontend/` Next.js 16)** dùng chung `PlatformDataGateway` và dẫn chiếu `api/main.py:69-187`. |
| 5 | `cards[1]` *(L253–254)* | `(~48ms)` và `99/99 tests P09+P10 PASS` | **`(~50ms)`**, bổ sung **`+ MyCíne FastAPI/Next.js`** và **`98/98 tests P09+P10 PASS`**. |
