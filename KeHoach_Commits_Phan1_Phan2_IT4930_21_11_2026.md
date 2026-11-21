# KẾ HOẠCH CHI TIẾT CÁC COMMIT TÍCH HỢP & HOÀN THIỆN MẢNG P01 & P02 LÊN WEB DASHBOARD (HỒ DỮ LIỆU & FEATURE STORE)

> **Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) — SOICT, Đại học Bách khoa Hà Nội  
> **Phân hệ liên quan:**  
> - **Phần 1 (P01):** Hồ Dữ Liệu Medallion Lakehouse & Lược Đồ Star Schema (`src/01_data_pipeline/`, `data/02_silver/`, `data/03_gold/`, `docs/01_p01/`)  
> - **Phần 2 (P02):** Quản Trị Chất Lượng Dữ Liệu Pandera, Giám Sát Drift & Feature Store (`src/02_data_quality/`, `deliveries/p02/p02-release-02/`, `docs/02_p02/`)  
> - **Điểm tích hợp trên Web (P10):** `src/10_web_dashboard/data_gateway.py`, `poster_renderer.py`, `app.py`, `storytelling_mode.py`, `run_pipeline.py`, `tests/test_10_web_dashboard/`  
> **Người phụ trách:**  
> - **P01:** Lưu Phúc Bảo (MSSV: 202416131) — Nhánh `feature/p01-lakehouse-star-schema`  
> - **P02:** Nguyễn Tất Lê Huy (MSSV: 20235109) — Nhánh `feature/p02-data-quality-feature-store`  
> **Cơ sở tham chiếu:** Mục 4 — *1️⃣ Mảng P01 & P02 (Hồ Dữ Liệu & Feature Store)* trong [`HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md`](HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md) và hợp đồng bàn giao [`docs/02_p02/03_handoff_contract.md`](docs/02_p02/03_handoff_contract.md)

---

## 1. ĐÁNH GIÁ HIỆN TRẠNG & ĐỐI SOÁT DỮ LIỆU THỰC TẾ (GAP ANALYSIS)

Qua kiểm tra trực tiếp mã nguồn `src/10_web_dashboard/` cùng dữ liệu thật trong `data/02_silver/`, `data/03_gold/` và gói bàn giao `deliveries/p02/p02-release-02/p02-release-02-team.zip`, hiện trạng tích hợp **P01 & P02** trên nền tảng Web có các số liệu xác thực và **06 khoảng trống kỹ thuật (G1–G6)** cần xử lý triệt để:

### 1.1. Số liệu kiểm định thực tế trên Kho Dữ liệu & Gói Bàn giao hiện tại
1. **Hồ dữ liệu P01 (Medallion Lakehouse — kiểm đếm trực tiếp từ Parquet):**
   - **Bronze (`data/01_bronze/`):** 20 bảng Parquet, **49.537.893 bản ghi**.
   - **Silver (`data/02_silver/`):** 20 bảng Parquet, **37.945.183 bản ghi**.
   - **Gold (`data/03_gold/`):** 10 bảng Star Schema, **33.469.883 bản ghi**, trong đó `dim_movie.parquet` gồm **96.187 phim** = **11.757 phim `tmdb_2026`** + **84.430 phim `movielens_archive`** *(lưu ý: tài liệu hướng dẫn đang ghi số cũ `87.423` trước đợt bổ sung TMDB)*.
   - **Độ phủ metadata thực tế trên `dim_movie.parquet`:**
     - Nhóm **`tmdb_2026` (11.757 phim):** `957` phim thiếu `overview` (trong đó **`43` phim khôi phục được ngay từ `silver_movie_enrichment.plot`** của OMDb), `403` phim thiếu `poster_path`, `10.958` phim có thể loại Gold, `11.600` phim có đạo diễn trong `bridge_movie_person`.
     - Nhóm **`movielens_archive` (84.430 phim):** **100% (`84.430/84.430`)** đang bị `overview = NULL`, `poster_path = NULL`, `tagline = NULL`, và `0/84.430` có bản ghi trong `bridge_movie_genre` hay `bridge_movie_person`. **Tuy nhiên, các bảng Silver hiện có đã phủ rất rộng cho nhóm này:**
       - `silver_imdb_title_basics.parquet` khớp **83.783 / 84.430 phim** (99,2%), trong đó **83.441 phim có `genres` thật từ IMDb**.
       - `silver_imdb_title_ratings.parquet` khớp **78.612 / 84.430 phim** (93,1%) với `average_rating` và `num_votes` thật.
       - `silver_tags.parquet` khớp **48.266 / 84.430 phim** (57,2%) với nhãn mô tả từ cộng đồng MovieLens.
   - Bảng `fact_box_office_financials.parquet` có **14.144 bản ghi** (`5.553` có `budget > 0`, `5.523` có `revenue > 0`, `242` có `metascore`, `6.830` có `imdb_rating`, `505` là `is_oscar_winner`).
2. **Gói Bàn giao P02 (`deliveries/p02/p02-release-02/p02-release-02-team.zip`):**
   - Kích thước: **6.564.856 bytes (~6,3 MB)**; SHA-256: `e98aef85b3c4d5f679028704e2db921152b3bb7d09f7672579493c32eb5e259f`; thư mục giải nén bên trong: `delivery-656d7637f5714ca081ff/`.
   - **`features/movie_features_snapshot.parquet`:** **96.187 dòng × 54 cột** (29 đặc trưng cốt lõi + 25 cột metadata/coverage/support), gồm: `star_power_snapshot` (5.573 phim), `director_power_snapshot` (2.626 phim), `rating_bayesian_snapshot` (84.275 phim), `rating_count_snapshot` (87.425 phim), `budget_log1p` (5.525 phim), `runtime_minutes` (90.093 phim — 93,7%), `oscar_prestige_snapshot` (960 phim), `franchise_gross_snapshot_log1p` (74 phim), `franchise_momentum_snapshot` (66 phim), `competition_density_snapshot` (11.757 phim), `budget_per_minute` (5.306 phim), cùng `source_snapshot_id` và `feature_version = "1.1.0"`.
   - **`quality/summary.json`:** **239 checks** (`202 PASS`, `37 WARN`, `0 FAIL`, trạng thái tổng thể `status = "WARN"`).
   - **`features/temporal_audit.json`:** `asof_status = "NOT_AVAILABLE"`, `predictive_status = "NOT_AVAILABLE"`, `approved_p04_allowlist = []`, `candidate_status = "CANDIDATE_UNVERIFIED"`.
   - **`drift/ratings/summary.json`:** Rating drift UTC 2015–2019 (8.267.082 events) vs. 2020–2023 (4.635.230 events) đạt `KS D = 0.00897`, `PSI = 0.00212`, `Wasserstein = 0.02231`, kết luận `PASS` ở mức rating monitor và `WARN` tổng thể.

> [!IMPORTANT]
> **Nguyên tắc Kiến trúc Bắt buộc (Không phá vỡ Chuỗi Kiểm định SHA-51 của P02):**  
> P02 khóa toàn vẹn 51 tệp Parquet nguồn P01 bằng SHA-256 ledger (`source_snapshot_id = 34dd649c...`). Do đó, trong đợt tích hợp lên Web Dashboard này, **KHÔNG sửa trực tiếp các tệp `.parquet` trong `data/02_silver/` và `data/03_gold/`** (tránh làm lỗi 131 bài test và manifest P02). Toàn bộ việc làm giàu metadata `movielens_archive` (từ `silver_imdb_title_basics`, `silver_imdb_title_ratings`, `silver_movie_enrichment`, `silver_tags`) và ghép Feature Store P02 sẽ thực hiện ở **tầng truy cập dữ liệu Web (`data_gateway.py`) bằng DuckDB In-Memory Views 100% Offline**. Việc nâng cấp `gold_builder.py` (nếu nhóm muốn rebuild toàn bộ Lakehouse sau này) được tách riêng ở Mục 6.

### 1.2. Bảng Tổng Hợp 06 Khoảng Trống Kỹ Thuật (G1–G6)

| Mã Gap | Vị trí tệp liên quan | Hiện trạng trên nhánh `main` | Tác động & Yêu cầu khắc phục |
| :---: | :--- | :--- | :--- |
| **G1** | `src/10_web_dashboard/data_gateway.py` (dòng 34–38, 75–80) | Mới chỉ giải nén `P05_ZIP`, **hoàn toàn chưa có hằng số, cơ chế kiểm checksum/giải nén tự động và hàm nạp gói `deliveries/p02/p02-release-02/p02-release-02-team.zip`**. | Các phân hệ Web (P03, P04, P08, P09, P10) không truy cập được bảng `movie_features_snapshot.parquet` (54 cột), `trusted_franchise_membership.parquet` (74 cặp), hay báo cáo chất lượng/drift JSON của P02. |
| **G2** | `src/10_web_dashboard/data_gateway.py` (dòng 130–233, 101–106) | `_load_core_catalogs()` mới đọc 9 cột từ `dim_movie.parquet`, **chưa join `movie_features_snapshot.parquet` và chưa join `fact_box_office_financials.parquet` vào `self.movie_meta`**; lấy `director`/`top_cast` từ P06 corpus (10.795 phim) thay vì Gold `bridge_movie_person` (11.600 phim); quét lại 32M dòng `fact_movie_ratings` + duyệt `iterrows()` chậm; hàm `query_top_grossing()` (dòng 105) có bug `KeyError: 'bayesian_rating'` ở nhánh fallback. | `self.movie_meta` thiếu `star_power_snapshot`, `director_power_snapshot`, `metascore`, `imdb_rating`, `budget`, `revenue`, `roi`, `oscar_prestige_snapshot`, `availability_status`...; thời gian khởi động Gateway chậm và tiềm ẩn crash khi `df_benchmarks` rỗng. |
| **G3** | `src/10_web_dashboard/data_gateway.py`, `poster_renderer.py` | **84.430 phim `movielens_archive`** bị `overview = NULL`, `poster_path = NULL`, `genres = set()` (rỗng) và `imdb_rating` không có trong `movie_meta`; **957 phim `tmdb_2026`** bị `overview = NULL` (43 phim có sẵn `plot` trong OMDb). | Khi người dùng tra cứu phim kinh điển trước 2026 trên Web, thẻ phim trống thể loại/mô tả và SVG Poster rơi về màu `"Drama"` + điểm mặc định `"7.5"` mặc dù kho Silver đã có 83.441 phim có thể loại IMDb và 78.612 phim có điểm IMDb! |
| **G4** | `src/10_web_dashboard/app.py` (dòng 144–155), `storytelling_mode.py` (dòng 104–116, 201–226), `run_pipeline.py` | Sidebar và Hồi 1 hardcode cứng text tĩnh (`96.187`, `49.5M`, `99.6%`); đặc biệt dòng 221 `storytelling_mode.py` viết *"loại bỏ 100% dữ liệu suy diễn sai"* — **vi phạm trực tiếp Hợp đồng P02** (`docs/02_p02/03_handoff_contract.md` yêu cầu giữ nguyên trạng thái `WARN` / `NOT_AVAILABLE`, không tuyên bố "100% sạch"). | Sai lệch khoa học khi bảo vệ trước giảng viên nếu đối chiếu với `quality/summary.json` (202 PASS / 37 WARN / 0 FAIL) và `temporal_audit.json` (`NOT_AVAILABLE`). |
| **G5** | `tests/test_10_web_dashboard/test_p10_web_dashboard.py` | Chưa có bộ kiểm thử tự động kiểm tra: verify SHA-256 & giải nén P02, ánh xạ 29 đặc trưng P02 & tài chính Gold vào `movie_meta`, bảo toàn ngữ nghĩa `NULL ≠ 0` và cờ `WARN`/`NOT_AVAILABLE`, độ phủ làm giàu `movielens_archive`, và nhánh fallback của `query_top_grossing()`. | Không có hàng rào tự động ngăn hồi quy (regression) khi P04/P05/P08/P09 tiếp tục sửa Web. |
| **G6** | `HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md`, `docs/01_p01/README.md`, `docs/02_p02/03_handoff_contract.md` | Bảng lệnh Mục 5 trong `HUONG_DAN_...md` ghi sai tên lệnh chạy pipeline (`build_all.py` và `src.02_data_quality.build_all` không tồn tại trong repo); Mục 4 ghi số cũ `87.423` phim `movielens_archive` (thực tế `84.430`); chưa ghi nhận trạng thái tích hợp P02 run ID lên Web. | Thành viên chạy lệnh trong tài liệu bị lỗi `No such file` / `No module named`, số liệu báo cáo giữa tài liệu và Web không khớp nhau. |

---

## 2. LỘ TRÌNH 6 COMMIT NGUYÊN TỬ & PHỐI HỢP HAI NHÁNH P01 – P02

Để **Lưu Phúc Bảo (P01)** và **Nguyễn Tất Lê Huy (P02)** phối hợp nhịp nhàng, tuân thủ tuyệt đối Quy trình Git Mục 6 trong `HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md` và **không phát sinh merge conflict** trên `data_gateway.py`, lộ trình gồm **06 commit nguyên tử** thực hiện tuần tự theo 2 pha rõ ràng:

```text
[PHA A — Nhánh: feature/p02-data-quality-feature-store (Nguyễn Tất Lê Huy)]
  Commit 1: feat(p02): tu dong giai nen va xac thuc goi feature store p02-release-02 trong data_gateway
     │
     ▼
  Commit 2: feat(p02): anh xa 29 dac trung feature store va bao toan hop dong null/warn vao movie_meta
     │
     └──► Merge PR P02 vào `main` (P01 chạy `git merge origin/main` trước khi bắt đầu Pha B)
             │
[PHA B — Nhánh: feature/p01-lakehouse-star-schema (Lưu Phúc Bảo)]
             ▼
  Commit 3: feat(p01): bo sung gold financials-credits va lam giau metadata movielens_archive offline
     │
     ▼
  Commit 4: feat(p01,p02): dong bo thong so lakehouse thuc va bao cao pandera-drift len sidebar va hoi 1
     │
     ▼
  Commit 5: test(p01,p02): bo sung kiem thu tich hop p01 lakehouse enrichment va p02 feature store tren web
     │
     ▼
  Commit 6: docs(p01,p02): cap nhat huong dan su dung, dinh chinh so lieu dim_movie va lenh pipeline p01-p02
     │
     └──► Merge PR P01 vào `main` (Hoàn tất nền tảng dữ liệu P01+P02 cho toàn bộ P03–P10 trên Web)
```

> **Quy tắc kiểm soát phạm vi tệp:**  
> - Trong **Commit 1 & 2**, chỉ tác động vùng hằng số P02, hàm `_ensure_p02_delivery_dir()`, `_load_p02_artifacts()` và ánh xạ cột P02 trong `src/10_web_dashboard/data_gateway.py`.  
> - Trong **Commit 3 & 4**, P01 làm việc trên nền code đã merge của P02 để bổ sung join Gold/Silver (`fact_box_office_financials`, `bridge_movie_person`, `silver_imdb_*`, `silver_movie_enrichment`, `silver_tags`), nâng cấp `poster_renderer.py`, đồng bộ Sidebar (`app.py`), Hồi 1 (`storytelling_mode.py`) và `run_pipeline.py`.

---

## 3. ĐẶC TẢ CHI TIẾT TỪNG COMMIT

### 🔹 COMMIT 1 (P02): Tự động Giải nén & Xác thực Toàn vẹn Gói Bàn giao `p02-release-02-team.zip` trong `data_gateway.py`
- **Nhánh thực hiện:** `feature/p02-data-quality-feature-store` (sau khi `git merge origin/main`)
- **Commit Message:**
  ```text
  feat(p02): tu dong giai nen va xac thuc goi feature store p02-release-02 trong data_gateway
  ```
- **Tệp chỉnh sửa:**
  - `src/10_web_dashboard/data_gateway.py`
  - `.gitignore` *(bổ sung `src/10_web_dashboard/artifacts/p02_cache/` ngay dưới dòng `p05_cache/` tại dòng 103 để không để lọt các tệp `.json`/`.html` giải nén vào `git status`)*
- **Nội dung kỹ thuật chi tiết:**
  1. **Khai báo đường dẫn chuẩn hóa ở đầu `data_gateway.py` (ngay sau khối `P05_ZIP` dòng 34–38):**
     - `P02_DELIVERY_DIR = DELIVERIES_DIR / "p02" / "p02-release-02"`
     - `P02_ZIP = P02_DELIVERY_DIR / "p02-release-02-team.zip"`
     - `P02_CHECKSUM_FILE = P02_DELIVERY_DIR / "p02-release-02-team.zip.sha256.json"`
     - `P02_TEAM_EXTRACTED_DIR = PROJECT_ROOT / "src" / "02_data_quality" / "artifacts" / "team-release-02"`
     - `P02_CACHE_DIR = P10_ARTIFACTS / "p02_cache"`
  2. **Khởi tạo các thuộc tính P02 trong `PlatformDataGateway.__init__()`:**
     - `self.p02_run_dir: Optional[Path] = None`
     - `self.df_features: pd.DataFrame = pd.DataFrame()` (bảng `movie_features_snapshot.parquet` — 96.187 × 54)
     - `self.df_trusted_franchises: pd.DataFrame = pd.DataFrame()` (bảng `trusted_franchise_membership.parquet` — 74 cặp)
     - `self.p02_manifest: Dict[str, Any] = {}`
     - `self.p02_quality_summary: Dict[str, Any] = {}`
     - `self.p02_feature_catalog: Dict[str, Any] = {}`
     - `self.p02_temporal_audit: Dict[str, Any] = {}`
     - `self.p02_drift_summary: Dict[str, Any] = {}`
     - `self.p02_rating_drift_summary: Dict[str, Any] = {}`
     - Bổ sung property alias `features_df` $\to$ `self.df_features` và `trusted_franchise_df` $\to$ `self.df_trusted_franchises`.
  3. **Xây dựng hàm `_ensure_p02_delivery_dir(self) -> Optional[Path]` (an toàn, idempotent, 100% offline):**
     - Đọc `delivery_run_id` (`delivery-656d7637f5714ca081ff`) và `sha256` kỳ vọng từ `P02_CHECKSUM_FILE` (fallback tìm thư mục có `COMPLETED.json` nếu thiếu JSON).
     - Thứ tự ưu tiên tìm thư mục run hợp lệ (đã có `COMPLETED.json` + `features/movie_features_snapshot.parquet`):
       1. `P02_CACHE_DIR / delivery_run_id`
       2. `P02_TEAM_EXTRACTED_DIR / delivery_run_id`
     - Nếu chưa tồn tại và `P02_ZIP.exists()`:
       - Xác thực SHA-256 của `P02_ZIP` khớp với `P02_CHECKSUM_FILE` (báo lỗi rõ ràng nếu mismatch, tránh nạp bundle hỏng).
       - Giải nén nguyên tử vào thư mục tạm rồi đổi tên (atomic extract) vào `P02_CACHE_DIR` để không bao giờ để lại thư mục giải nén dở dang nếu bị ngắt giữa chừng.
       - Kiểm tra sự tồn tại của `COMPLETED.json` và đối chiếu `manifest_sha256` (có thể gọi nhẹ `src.02_data_quality.runtime.load_completed_run` qua `importlib` nếu khả dụng).
  4. **Xây dựng hàm `_load_p02_artifacts(self) -> None` (gọi trước `_load_core_catalogs()`):**
     - Đọc `features/movie_features_snapshot.parquet` vào `self.df_features` và đăng ký DuckDB View `p02_movie_features`.
     - Đọc `features/trusted_franchise_membership.parquet` vào `self.df_trusted_franchises` và đăng ký DuckDB View `p02_trusted_franchise_membership`.
     - Đọc các tệp JSON quản trị: `manifest.json`, `quality/summary.json`, `features/feature_catalog.json`, `features/temporal_audit.json`, `drift/summary.json`, `drift/ratings/summary.json`.
- **Tiêu chí nghiệm thu (Verification):**
  ```powershell
  python -c "import importlib; gw = importlib.import_module('src.10_web_dashboard.data_gateway').get_gateway(); print(gw.df_features.shape, gw.p02_quality_summary.get('status'), len(gw.p02_quality_summary.get('checks', [])))"
  ```
  - Kỳ vọng: `(96187, 54) WARN 239`, hoạt động ngay cả khi thư mục `src/02_data_quality/artifacts/team-release-02` chưa được giải nén thủ công trước đó.

---

### 🔹 COMMIT 2 (P02): Ánh xạ 29 Đặc trưng Feature Store & Bảo toàn Hợp đồng `NULL ≠ 0` / `WARN` vào `self.movie_meta`
- **Nhánh thực hiện:** `feature/p02-data-quality-feature-store`
- **Commit Message:**
  ```text
  feat(p02): anh xa 29 dac trung feature store va bao toan hop dong null/warn vao movie_meta
  ```
- **Tệp chỉnh sửa:**
  - `src/10_web_dashboard/data_gateway.py`
- **Nội dung kỹ thuật chi tiết:**
  1. **Ghép (LEFT JOIN) bảng `self.df_features` theo `movie_key` vào `self.movie_meta` trong `_load_core_catalogs()`:**
     - Tạo từ điển tra cứu nhanh `features_by_movie` bằng duyệt vector hóa / `itertuples()` (tuyệt đối không dùng `df.iterrows()` cho 96.187 dòng).
     - Ánh xạ đầy đủ các nhóm đặc trưng P02 đã tính sẵn vào từng bản ghi `self.movie_meta[mk]`:
       - **Quyền lực Nhân sự (có kèm support):** `star_power_snapshot`, `director_power_snapshot`, `star_power_support_film_person_count`, `director_power_support_film_person_count`, `director_prior_film_count`, `lead_cast_prior_film_count_mean`.
       - **Đánh giá & Quy mô:** `rating_bayesian_snapshot`, `rating_count_snapshot`, `rating_mean_snapshot`, `rating_stddev_snapshot`.
       - **Kinh tế, Thời vụ & Mật độ Cạnh tranh:** `budget_log1p`, `budget_per_minute`, `runtime_minutes`, `release_month`, `is_summer_release`, `competition_density_snapshot`, `spoken_language_count`, `production_country_count`.
       - **Thương hiệu & Uy tín:** `has_collection`, `franchise_membership_count`, `franchise_gross_snapshot_log1p`, `franchise_prior_film_count`, `franchise_momentum_snapshot`, `oscar_prestige_snapshot`.
       - **Siêu dữ liệu Quản trị & Độ phủ (Coverage / Provenance):** `availability_status`, `finance_covered`, `budget_source`, `revenue_source`, `credits_covered`, `genres_covered`, `franchise_covered`, `ratings_covered`, `source_snapshot_id`, `feature_version`.
  2. **Tuân thủ tuyệt đối Data Contract của P02 (`docs/02_p02/03_handoff_contract.md`):**
     - **Quy tắc `NULL ≠ 0`:** Xây dựng helper `_to_optional_float(val)` / `_to_optional_int(val)` / `_to_optional_bool(val)` chuyển `NaN`/`pd.NA` thành `None` (KHÔNG tự ý ép `0.0` cho `star_power_snapshot`, `director_power_snapshot`, `franchise_momentum_snapshot` hay `oscar_prestige_snapshot` khi phim chưa được quan sát!).
     - **Tối ưu khởi tạo Gateway:** Khi `self.df_features` có sẵn `rating_bayesian_snapshot` và `rating_count_snapshot`, dùng trực tiếp giá trị chuẩn hóa của P02 để gán `bayesian_rating` và `rating_count` thay vì chạy câu SQL `GROUP BY` trên 32 triệu dòng `fact_movie_ratings.parquet` ở mỗi lần khởi động (chỉ giữ truy vấn `fact_movie_ratings` làm fallback khi thiếu P02 bundle). Đồng thời thay vòng lặp `for _, r in self.df_movies.iterrows():` bằng `itertuples(index=False)` để rút thời gian dựng 96.187 `movie_meta` xuống dưới 1 giây.
  3. **Bổ sung phương thức truy xuất Quản trị P02 (`get_p02_governance_summary(self) -> Dict[str, Any]`):**
     - Trả về cấu trúc chuẩn hóa cho UI & các phân hệ: `run_id`, `feature_version`, `source_snapshot_id`, `meaningful_feature_count` (`29`), `total_columns` (`54`), `quality_status` (`"WARN"`), `total_checks` (`239`), `passed_checks` (`202`), `warning_checks` (`37`), `fatal_failures` (`0`), `asof_status` (`"NOT_AVAILABLE"`), `predictive_status` (`"NOT_AVAILABLE"`), `candidate_status` (`"CANDIDATE_UNVERIFIED"`), `rating_drift_status`, `rating_drift_ks_d`, `rating_drift_psi`.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `python -m pytest tests/test_02_quality tests/test_02_features tests/test_10_web_dashboard -v` đạt 100% PASSED.
  - Kiểm tra mẫu `gw.movie_meta[gw.resolve_movie("Inception")]` có giá trị thật ở `star_power_snapshot`, `director_power_snapshot`, `rating_bayesian_snapshot`, `feature_version == "1.1.0"`; đồng thời kiểm tra một phim thiếu dữ liệu tín dụng giữ nguyên `director_power_snapshot is None` (không bị ép thành `0.0`).
- **Thao tác đồng bộ sau Pha A:**
  - Push nhánh `feature/p02-data-quality-feature-store` và merge vào `main` trước khi P01 bắt đầu Pha B.

---

### 🔹 COMMIT 3 (P01): Bổ sung Ánh xạ Gold Financials/Credits & Làm giàu Metadata `movielens_archive` 100% Offline
- **Nhánh thực hiện:** `feature/p01-lakehouse-star-schema` (chạy `git merge origin/main` để nhận Commit 1 & 2 trước khi sửa)
- **Commit Message:**
  ```text
  feat(p01): bo sung gold financials-credits va lam giau metadata movielens_archive offline
  ```
- **Tệp chỉnh sửa:**
  - `src/10_web_dashboard/data_gateway.py`
  - `src/10_web_dashboard/poster_renderer.py`
- **Nội dung kỹ thuật chi tiết:**
  1. **Mở rộng đăng ký View DuckDB trong `_register_lakehouse_views()` (`data_gateway.py`):**
     - Bổ sung đăng ký các bảng Gold/Silver hiện có nhưng chưa được khai báo View:
       - `dim_person` (`data/03_gold/dim_person.parquet`)
       - `bridge_movie_person` (`data/03_gold/bridge_movie_person.parquet`)
       - `silver_imdb_title_basics` (`data/02_silver/silver_imdb_title_basics.parquet`)
       - `silver_imdb_title_ratings` (`data/02_silver/silver_imdb_title_ratings.parquet`)
       - `silver_movie_enrichment` (`data/02_silver/silver_movie_enrichment.parquet`)
       - `silver_tags` (`data/02_silver/silver_tags.parquet`)
  2. **Ánh xạ đầy đủ bảng Gold `fact_box_office_financials.parquet` & `bridge_movie_person.parquet` vào `self.movie_meta`:**
     - **Tài chính & Phê bình Gold (`fact_box_office_financials`, 14.144 phim):** Ánh xạ vào `self.movie_meta[mk]` các trường `budget`, `revenue`, `box_office_omdb`, `profit`, `roi`, `is_blockbuster`, `popularity`, `vote_average`, `vote_count`, `metascore` (242 phim), `imdb_rating` (6.830 phim Gold), `imdb_votes`, `awards_count`, `nominations_count`, `is_oscar_winner` (505 phim), `is_afi_100`, `is_top_grossing`, `is_animated` — tất cả bảo toàn `None` khi khuyết.
     - **Đạo diễn & Diễn viên từ Gold (`bridge_movie_person` + `dim_person`):** Truy vấn DuckDB tổng hợp 1 lần lấy đạo diễn đầu tiên (`11.600` phim) và top 5 diễn viên theo `credit_order` (`11.273` phim) làm nguồn chính, chỉ bổ khuyết từ `p06_corpus` hoặc `silver_movie_enrichment` (`director_text`, `actors_text`) nếu Gold chưa có.
  3. **Giải quyết triệt để điểm mù `movielens_archive` (84.430 phim) & 957 phim `tmdb_2026` thiếu `overview` (100% Offline, không sửa file Parquet gốc):**
     - **Làm giàu Thể loại (`genres`):** Giữ `bridge_movie_genre` + `dim_genre` (10.958 phim) làm nguồn ưu tiên 1; với **83.441 phim `movielens_archive`** chưa có thể loại trong Gold, truy vấn `silver_imdb_title_basics.genres` theo `imdb_id` (tách dấu `,`, bỏ `\N`, chuẩn hóa tên `"Sci-Fi"` $\to$ `"Science Fiction"` nếu cần khớp `GENRE_COLOR_MAP`). Nâng độ phủ `genres` toàn hệ thống từ **11,4% lên >98,1% (~94.400 phim)**.
     - **Làm giàu Điểm IMDb (`imdb_rating`, `imdb_votes`):** Với phim chưa có `imdb_rating` trong `fact_box_office_financials`, bổ sung từ `silver_imdb_title_ratings` theo `imdb_id` (phủ thêm **78.612 phim `movielens_archive`**, nâng độ phủ IMDb lên **>88,8%**).
     - **Bồi đắp Mô tả Phim minh bạch (`overview`, `overview_display`, `overview_source`):**
       - Giữ trường `overview` phản ánh đúng văn bản gốc (khôi phục thêm **43 phim `tmdb_2026`** bị NULL từ `silver_movie_enrichment.plot` khi `plot != 'N/A'`).
       - Với nhóm `movielens_archive` có `overview = NULL`: trích xuất top 5 thẻ phổ biến nhất theo tần suất từ `silver_tags` (phủ **48.266 phim**), kết hợp `(title, release_year, genres, imdb_rating, top_tags)` để tạo chuỗi tóm tắt ngữ cảnh `overview_display` (ví dụ: *"Hồ sơ lưu trữ MovieLens/IMDb (1994) • Thể loại: Drama, Crime • Thẻ cộng đồng nổi bật: classic, prison, twist ending"*), đồng thời gắn cờ minh bạch `overview_source ∈ {"tmdb", "omdb", "archive_context_summary", "missing"}` và `has_real_overview: bool`.
     - **Tối ưu hóa hiển thị Poster Offline (`poster_path` NULL trên 84.833 phim):**
       - Bổ sung trường `has_tmdb_poster: bool` và `display_rating_10` (ưu tiên `imdb_rating` thang 10, nếu không có thì quy đổi `bayesian_rating * 2.0`, cuối cùng mới fallback `None`) vào `movie_meta`.
       - Trong `poster_renderer.py`, đảm bảo `GENRE_COLOR_MAP` nhận diện được cả nhãn thể loại IMDb (`"Sci-Fi"`, `"Biography"`, `"Film-Noir"`, `"Musical"`, `"Sport"`, `"Short"`) và khi `rating is None` hiển thị `"N/A"` thay vì bịa cứng `"7.5"`.
  4. **Sửa lỗi tiềm ẩn `KeyError` tại `query_top_grossing()` (`data_gateway.py` dòng 101–106):**
     - Khi `self.df_benchmarks` rỗng, fallback sắp xếp theo `self.df_financials` (cột `revenue` giảm dần) hoặc danh sách `self.movie_meta` theo `bayesian_rating` thay vì `self.df_movies.sort_values(by="bayesian_rating")` (cột không tồn tại trong `self.df_movies`).
- **Tiêu chí nghiệm thu (Verification):**
  - Đo độ phủ trên 96.187 phim trong `gateway.movie_meta`: `genres` đạt `> 95%`, `imdb_rating` đạt `> 85%`, `metascore` đạt `242` phim, `director != "Unknown"` đạt `>= 11.600` phim, và thời gian khởi tạo `PlatformDataGateway()` giữ ở mức nhanh (không vượt quá SLA).

---

### 🔹 COMMIT 4 (P01 & P02): Đồng bộ Thông số Lakehouse Thực & Báo cáo Chất lượng Pandera/Drift lên Sidebar (`app.py`) và Storytelling Hồi 1 (`storytelling_mode.py`)
- **Nhánh thực hiện:** `feature/p01-lakehouse-star-schema` (phối hợp review bởi P02)
- **Commit Message:**
  ```text
  feat(p01,p02): dong bo thong so lakehouse thuc va bao cao pandera-drift len sidebar va hoi 1
  ```
- **Tệp chỉnh sửa:**
  - `src/10_web_dashboard/data_gateway.py`
  - `src/10_web_dashboard/app.py`
  - `src/10_web_dashboard/storytelling_mode.py`
  - `src/10_web_dashboard/run_pipeline.py`
- **Nội dung kỹ thuật chi tiết:**
  1. **Thêm hàm `get_lakehouse_telemetry(self) -> Dict[str, Any]` trong `data_gateway.py`:**
     - Tổng hợp số liệu sống từ Lakehouse + P02 Governance:
       - `total_movies` (`len(self.df_movies)` = `96.187`), `tmdb_movies` (`11.757`), `archive_movies` (`84.430`), `financial_records` (`14.144`), `registered_views_count`.
       - Tỷ lệ phủ metadata sau khi làm giàu (`genres_coverage_pct`, `imdb_rating_coverage_pct`, `p02_feature_coverage_pct`, `poster_tmdb_count`, `poster_svg_fallback_count`).
       - Toàn bộ khối `p02_governance` từ `get_p02_governance_summary()` (`239 checks`, `202 PASS`, `37 WARN`, `0 FAIL`, `status = "WARN"`, `asof_status = "NOT_AVAILABLE"`, `rating_drift_ks_d`, `rating_drift_psi`).
       - `gateway_init_ms` (đo thời gian khởi tạo thực tế).
  2. **Cập nhật Sidebar trong `src/10_web_dashboard/app.py` (dòng 142–156):**
     - Thay toàn bộ con số tĩnh hardcode bằng dữ liệu động từ `telemetry = gateway.get_lakehouse_telemetry()`:
       - Số phim chỉ mục thực tế (`96.187` gồm `11.757` TMDB + `84.430` Archive), độ phủ thể loại/IMDb sau làm giàu.
       - Trạng thái **P02 Feature Store (`v1.1.0` — 29 đặc trưng)** & **Pandera (`239 checks • 0 FAIL • 37 WARN`)**.
       - Động cơ xử lý (`DuckDB In-Memory` + thời gian khởi tạo thực tế).
  3. **Cập nhật Storytelling Mode — Hồi 1 trong `src/10_web_dashboard/storytelling_mode.py` (dòng 101–149 và 197–227):**
     - **Khắc phục vi phạm Hợp đồng P02 tại dòng 221:** Bỏ câu *"loại bỏ 100% dữ liệu suy diễn sai"* $\to$ thay bằng trình bày trung thực, đọc động từ `gateway.get_lakehouse_telemetry()`:
       - **Bronze Layer (P01):** `49,54M` bản ghi thô từ 6 nguồn (20 bảng Parquet Snappy).
       - **Silver Layer (P01):** `37,95M` bản ghi quan hệ chuẩn hóa & đối khớp thực thể (`Entity Resolution`).
       - **Gold Star Schema (P01) + P02 Governance:** `33,47M` bản ghi (10 bảng Star Schema, `96.187` phim); **239 quy tắc kiểm định Pandera (`202 PASS`, `37 WARN`, `0 FAIL` — giữ nguyên bản ghi nguồn, gắn cờ chẩn đoán thay vì xóa ngầm)**; **Feature Store 29 đặc trưng** (`v1.1.0`, trạng thái `as-of/pre-release: NOT_AVAILABLE` được bảo toàn minh bạch) và **Rating Drift Monitor (`KS D = 0.00897`, `PSI = 0.00212` — PASS)**.
     - Bổ sung một **khối thẻ KPI gọn (4 metrics)** ở Hồi 1 hiển thị trực tiếp: *Tổng phim Lakehouse*, *Pandera Quality Gate (`0 FAIL / 37 WARN`)*, *Feature Store (`29 đặc trưng`)*, và *Độ phủ Thể loại / IMDb trên Web*.
     - Cập nhật nhãn module P01 & P02 trong `build_pipeline_dag_performance_chart(gateway=None)` (giữ tham số mặc định `gateway=None` để không phá vỡ chữ ký test hiện có!) cho khớp số liệu thực.
  4. **Cập nhật báo cáo kiểm định `src/10_web_dashboard/run_pipeline.py`:**
     - Bổ sung mục `p01_p02_data_foundation` trong `p10_platform_audit.json` ghi nhận `p02_run_id`, `p02_feature_version`, `p02_quality_checks`, `p02_quality_status`, `genres_coverage_pct`, `imdb_rating_coverage_pct`, và `gateway_init_ms`.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `python -m src.10_web_dashboard.run_pipeline` hoàn tất không lỗi, xuất `src/10_web_dashboard/artifacts/p10_platform_audit.json` có đầy đủ trường `p01_p02_data_foundation`, `sla_passed == True`.
  - Mở `python -m streamlit run src/10_web_dashboard/app.py`, kiểm tra trực quan Sidebar và Chế độ Storytelling Hồi 1 hiển thị đúng trạng thái `WARN` / `NOT_AVAILABLE` và số liệu thực.

---

### 🔹 COMMIT 5 (P01 & P02): Bộ Kiểm thử Tự động Tích hợp P01 Lakehouse Enrichment & P02 Feature Store trên Web Gateway
- **Nhánh thực hiện:** `feature/p01-lakehouse-star-schema` (hoặc chia sẻ kiểm thử ở cả 2 nhánh)
- **Commit Message:**
  ```text
  test(p01,p02): bo sung kiem thu tich hop p01 lakehouse enrichment va p02 feature store tren web
  ```
- **Tệp tạo mới / cập nhật:**
  - `tests/test_10_web_dashboard/test_p01_p02_gateway_integration.py` *(tệp mới)*
  - `tests/test_10_web_dashboard/test_p10_web_dashboard.py` *(chỉ bổ sung assertion tương thích nếu cần, không xóa test cũ)*
- **Nội dung kỹ thuật chi tiết ($\ge 15$ ca kiểm thử tự động):**
  1. **Nhóm Kiểm thử Tích hợp P02 Feature Store & Data Contracts (6 tests):**
     - `test_p02_delivery_auto_extraction_and_checksum_validation`: Xác minh `PlatformDataGateway` tự tìm/giải nén `p02-release-02-team.zip`, kiểm chứng `COMPLETED.json` và tải đủ `96.187 × 54` dòng/cột vào `gateway.df_features`.
     - `test_p02_checksum_mismatch_raises_error`: Dùng `tmp_path` & `monkeypatch` giả lập file ZIP hỏng $\to$ đảm bảo hàm xác thực phát hiện và từ chối (không âm thầm nạp dữ liệu lỗi).
     - `test_p02_features_mapped_into_movie_meta_for_known_film`: Kiểm tra phim chuẩn (*Inception (2010)*) có đầy đủ `star_power_snapshot`, `director_power_snapshot`, `rating_bayesian_snapshot`, `budget_log1p`, `feature_version == "1.1.0"`, `source_snapshot_id`.
     - `test_p02_null_semantics_preserved_not_coerced_to_zero`: Kiểm tra trên các phim không có dữ liệu `star_power_snapshot` / `director_power_snapshot` / `metascore` $\to$ giá trị trong `movie_meta` phải là `None`, tuyệt đối không bị điền `0.0`.
     - `test_p02_governance_preserves_warn_and_not_available`: Kiểm tra `gateway.get_p02_governance_summary()` trả về `total_checks == 239`, `fatal_failures == 0`, `warning_checks == 37`, `quality_status == "WARN"`, `asof_status == "NOT_AVAILABLE"`, `predictive_status == "NOT_AVAILABLE"`.
     - `test_p02_trusted_franchise_membership_registered`: Kiểm tra `gateway.trusted_franchise_df` có đúng `74` cặp `(movie_key, franchise_name)` duy nhất và View `p02_trusted_franchise_membership` truy vấn được trên DuckDB.
  2. **Nhóm Kiểm thử Tích hợp P01 Lakehouse & Làm giàu `movielens_archive` (6 tests):**
     - `test_p01_gold_financials_mapped_into_movie_meta`: Kiểm tra *Avatar (2009)* / *Inception (2010)* có `budget > 0`, `revenue > 0`, `imdb_rating`, `awards_count`, `is_oscar_winner` đúng từ `fact_box_office_financials.parquet`.
     - `test_p01_gold_directors_and_cast_coverage`: Kiểm tra số phim có `director != "Unknown"` đạt `>= 11.500` (từ `bridge_movie_person` + `dim_person`, vượt mức 10.795 của P06 corpus).
     - `test_p01_movielens_archive_enriched_with_imdb_genres_and_ratings`: Kiểm tra tổng độ phủ `genres` (khác rỗng) trên toàn bộ 96.187 phim đạt `>= 95%`, và `imdb_rating` đạt `>= 85%` (so với chỉ ~11,4% trước đây).
     - `test_p01_movielens_archive_overview_display_and_source_transparency`: Chọn mẫu các phim `catalog_source == "movielens_archive"` $\to$ xác nhận `overview == ""` (không giả mạo văn bản TMDB), `has_real_overview is False`, nhưng `overview_display` không rỗng và `overview_source == "archive_context_summary"`.
     - `test_p01_tmdb_missing_overview_recovered_from_omdb_plot`: Kiểm tra các phim `tmdb_2026` thiếu `overview` nhưng có `silver_movie_enrichment.plot` được khôi phục với `overview_source == "omdb"`.
     - `test_query_top_grossing_fallback_without_benchmarks_no_keyerror`: Giả lập `df_benchmarks` rỗng $\to$ xác nhận `gateway.query_top_grossing(10)` trả về DataFrame hợp lệ gồm 10 dòng mà không phát sinh `KeyError: 'bayesian_rating'`.
  3. **Nhóm Kiểm thử Poster SVG, Telemetry & SLA (3 tests):**
     - `test_poster_renderer_handles_imdb_genres_and_missing_rating`: Kiểm tra `generate_svg_poster_base64(..., genres={"Sci-Fi"}, rating=None)` sinh SVG hợp lệ chứa `"N/A"` (không bịa `"7.5"`).
     - `test_lakehouse_telemetry_contract_and_storytelling_honesty`: Kiểm tra `gateway.get_lakehouse_telemetry()` khớp số lượng `tmdb_movies + archive_movies == total_movies == 96187`.
     - `test_gateway_lookup_latency_under_sla`: Xác minh `resolve_movie` và `search_movies` phản hồi `< 100 ms`.
- **Tiêu chí nghiệm thu (Verification):**
  ```powershell
  python -m pytest tests/test_01_pipeline tests/test_02_quality tests/test_02_features tests/test_10_web_dashboard -v
  ```
  - Kỳ vọng: **100% PASSED** trên cả bộ test gốc của P01, P02 và toàn bộ bộ test Web P10 (kể cả $\ge 15$ test mới).

---

### 🔹 COMMIT 6 (P01 & P02): Cập nhật Tài liệu Hướng dẫn, Đính chính Số liệu `dim_movie` & Lệnh Pipeline P01–P02
- **Nhánh thực hiện:** `feature/p01-lakehouse-star-schema` (hoặc merge về `main` rồi cập nhật đồng bộ)
- **Commit Message:**
  ```text
  docs(p01,p02): cap nhat huong dan su dung, dinh chinh so lieu dim_movie va lenh pipeline p01-p02
  ```
- **Tệp cập nhật:**
  - `HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md`
  - `docs/01_p01/README.md`
  - `docs/02_p02/03_handoff_contract.md`
- **Nội dung kỹ thuật chi tiết:**
  1. **Cập nhật `HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md`:**
     - **Mục 4 (`1️⃣ Mảng P01 & P02`):**
       - Đính chính số lượng phim `movielens_archive` từ `87.423` $\to$ **`84.430` phim** (+ `11.757` phim `tmdb_2026` = `96.187` phim).
       - Cập nhật trạng thái từ *chưa nạp* sang **đã tích hợp hoàn chỉnh**: tự động giải nén & xác thực SHA-256 cho `p02-release-02-team.zip`, ánh xạ 29 đặc trưng Feature Store + `fact_box_office_financials` + `bridge_movie_person` + làm giàu `genres`/`imdb_rating`/`overview_display` cho `movielens_archive` 100% Offline, đồng bộ Sidebar và Hồi 1 theo đúng hợp đồng `WARN`/`NOT_AVAILABLE`.
     - **Mục 5 (Bảng Tra Cứu Lệnh Chạy Pipeline):**
       - Sửa lệnh **P01** từ `python src/01_data_pipeline/build_all.py` (không tồn tại) $\to$ `python src/01_data_pipeline/bronze_to_silver.py; python src/01_data_pipeline/silver_to_gold.py`.
       - Sửa lệnh **P02** từ `python -m src.02_data_quality.build_all` (không tồn tại) $\to$ `python -m src.02_data_quality.run` và lệnh kiểm định consumer `python -m src.02_data_quality.consumer --run-dir src/02_data_quality/artifacts/team-release-02/delivery-656d7637f5714ca081ff`.
  2. **Cập nhật `docs/02_p02/03_handoff_contract.md` & `docs/01_p01/README.md`:**
     - Ghi nhận minh bạch việc **P10 Web (`data_gateway.py`, `app.py`, `storytelling_mode.py`) đã tích hợp chính thức** bản bàn giao `delivery-656d7637f5714ca081ff` (`feature_version = 1.1.0`, `source_snapshot_id = 34dd649c...`) và tuân thủ nguyên tắc `NULL ≠ 0` + giữ nguyên nhãn `WARN`/`NOT_AVAILABLE`.
     - Ghi rõ trong `docs/01_p01/README.md` khuyến nghị sử dụng `duckdb.connect(":memory:")` + đọc trực tiếp Parquet (tham chiếu `data_gateway.py`) để tránh lỗi đường dẫn tuyệt đối của `movie_lakehouse.duckdb` khi chạy trên máy thành viên khác.
- **Tiêu chí nghiệm thu (Verification):**
  - Thực thi kiểm chứng toàn bộ các lệnh CLI mới ghi trong `HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md` (kiểm tra `--help` hoặc chạy test) để bảo đảm không còn bất kỳ tên tệp/module nào không tồn tại.

---

## 4. BẢNG TỔNG HỢP LỘ TRÌNH THỰC THI NHANH

| Thứ tự | Mảng / Phụ trách | Nhánh Git | Commit Message (Conventional Commits) | Tệp tác động chính | Lệnh Kiểm thử Xác nhận (Verification) |
| :---: | :---: | :--- | :--- | :--- | :--- |
| **1** | **P02** (Lê Huy) | `feature/p02-data-quality-feature-store` | `feat(p02): tu dong giai nen va xac thuc goi feature store p02-release-02 trong data_gateway` | `src/10_web_dashboard/data_gateway.py`, `.gitignore` | `python -c "import importlib; gw=importlib.import_module('src.10_web_dashboard.data_gateway').get_gateway(); assert gw.df_features.shape==(96187,54)"` |
| **2** | **P02** (Lê Huy) | `feature/p02-data-quality-feature-store` | `feat(p02): anh xa 29 dac trung feature store va bao toan hop dong null/warn vao movie_meta` | `src/10_web_dashboard/data_gateway.py` | `python -m pytest tests/test_02_quality tests/test_02_features tests/test_10_web_dashboard -v` |
| **3** | **P01** (Phúc Bảo) | `feature/p01-lakehouse-star-schema` *(sau khi merge P02)* | `feat(p01): bo sung gold financials-credits va lam giau metadata movielens_archive offline` | `src/10_web_dashboard/data_gateway.py`, `src/10_web_dashboard/poster_renderer.py` | `python -m pytest tests/test_01_pipeline tests/test_10_web_dashboard -v` |
| **4** | **P01 + P02** | `feature/p01-lakehouse-star-schema` | `feat(p01,p02): dong bo thong so lakehouse thuc va bao cao pandera-drift len sidebar va hoi 1` | `data_gateway.py`, `app.py`, `storytelling_mode.py`, `run_pipeline.py` | `python -m src.10_web_dashboard.run_pipeline` |
| **5** | **P01 + P02** | `feature/p01-lakehouse-star-schema` | `test(p01,p02): bo sung kiem thu tich hop p01 lakehouse enrichment va p02 feature store tren web` | `tests/test_10_web_dashboard/test_p01_p02_gateway_integration.py` | `python -m pytest tests/test_01_pipeline tests/test_02_quality tests/test_02_features tests/test_10_web_dashboard -v` |
| **6** | **P01 + P02** | `feature/p01-lakehouse-star-schema` | `docs(p01,p02): cap nhat huong dan su dung, dinh chinh so lieu dim_movie va lenh pipeline p01-p02` | `HUONG_DAN_SU_DUNG_HE_THONG_NHOM_IT4930.md`, `docs/01_p01/README.md`, `docs/02_p02/03_handoff_contract.md` | `git diff --stat` & chạy thử `python -m streamlit run src/10_web_dashboard/app.py` |

---

## 5. CHECKLIST AN TOÀN GIT & TRÁNH XUNG ĐỘT (ANTI-CONFLICT PROTOCOL)

1. **Không commit tệp dữ liệu lớn hoặc cache giải nén vào Git:**
   - Commit 1 phải bổ sung dòng `src/10_web_dashboard/artifacts/p02_cache/` vào `.gitignore` (hiện `.gitignore` dòng 103 mới chặn `p05_cache/`, chưa chặn `p02_cache/`). Các thư mục `src/02_data_quality/artifacts/`, `*.parquet`, `*.duckdb` đã được chặn sẵn.
   - Tuyệt đối không dùng `git add -f` cho thư mục `p02_cache/` hay các file `.parquet`/`.duckdb`.
2. **Thứ tự Merge bắt buộc:**
   - **Bước 1:** P02 hoàn tất Commit 1–2 trên `feature/p02-data-quality-feature-store` $\to$ chạy test $\to$ mở PR & merge vào `main`.
   - **Bước 2:** P01 chạy `git fetch --all && git checkout feature/p01-lakehouse-star-schema && git merge origin/main` rồi thực hiện Commit 3–6 $\to$ chạy full test P01 + P02 + P10 $\to$ mở PR & merge vào `main`.
   - **Bước 3:** Sau khi P01 & P02 merge xong, các mảng hạ nguồn (**P03, P04, P05, P06, P07, P08, P09**) chỉ cần `git merge origin/main` là có sẵn ngay toàn bộ `gateway.df_features`, `gateway.trusted_franchise_df`, `gateway.movie_meta` đầy đủ 29 đặc trưng P02 + tài chính/phê bình Gold + thể loại/IMDb của 96.187 phim.

---

## 6. MỞ RỘNG TÙY CHỌN SAU ĐỢT VÁ WEB (KHÔNG CHẶN RELEASE HIỆN TẠI)

Nếu sau khi hoàn tất bảo vệ/tích hợp Web, nhóm muốn **nâng cấp tận gốc tệp `data/03_gold/dim_movie.parquet` và `bridge_movie_genre.parquet`** trong P01 (thay vì chỉ làm giàu ở tầng `data_gateway.py`), cần thực hiện theo quy trình **Snapshot Release mới (`p02-release-03`)** gồm 3 bước đồng bộ:
1. **P01 (`src/01_data_pipeline/gold_builder.py`):** Bổ sung backfill `overview` từ `silver_movie_enrichment.plot` (43 phim `tmdb_2026`), crawl bổ sung TMDB batch cho top phim `movielens_archive` phổ biến (nếu muốn có `overview` + `poster_path` thật), và mở rộng `build_bridge_movie_genre()` từ `silver_imdb_title_basics.genres` cho 83.441 phim archive.
2. **P02 (`src/02_data_quality/run.py` & `export_delivery.py`):** Chạy lại toàn bộ pipeline P02 để cập nhật SHA-51 ledger, sinh `source_snapshot_id` mới và đóng gói `deliveries/p02/p02-release-03/p02-release-03-team.zip`.
3. **Đồng bộ hạ nguồn (`P03`–`P10`):** Kiểm tra lại toàn bộ kiểm thử tích hợp của P03, P04, P06 (tái tạo corpus SBERT cho phim trước 2026), P08 và P10 trên snapshot mới.
