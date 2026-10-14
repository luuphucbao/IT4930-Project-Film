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

---

## 7. P02 — Data Quality, Drift & Feature Store

**Nguyễn Tất Lê Huy — MSSV 20235109.** Mã nguồn nằm trong
`src/02_data_quality/`, branch `feature/p02-data-quality-feature-store`.
Đã triển khai 18 Pandera contracts Silver, kiểm full SQL, feature mart,
temporal audit, cohort drift và publication/consumer verification.

### ⚡ Dành cho P03, P04, P08, P10: Lấy dữ liệu dùng ngay (Không cần chạy lại nguồn)

Dữ liệu Feature Store và báo cáo chất lượng đã được đóng gói sẵn trong file ZIP (~8MB) ngay trên Git tại [`deliveries/p02/p02-release-02/`](deliveries/p02/p02-release-02/).
Chỉ cần mở PowerShell tại thư mục gốc dự án và chạy:

```powershell
# Giải nén gói dữ liệu bàn giao release-02
Expand-Archive -LiteralPath 'deliveries/p02/p02-release-02/p02-release-02-team.zip' -DestinationPath 'src/02_data_quality/artifacts/team-release-02'
```

Sau khi giải nén, các thành viên tiếp theo có thể nạp dữ liệu trực tiếp bằng Python:

```python
import duckdb
import pandas as pd

# P03 (EDA): Đọc toàn bộ 29 đặc trưng của 96.187 phim
df_features = pd.read_parquet(
    "src/02_data_quality/artifacts/team-release-02/delivery-74fb086ac1ec4ce2ab47/features/movie_features_snapshot.parquet"
)

# P04 (Dự báo phòng vé): Đọc 11 đặc trưng an toàn tiền phát hành
df_candidates = pd.read_parquet(
    "src/02_data_quality/artifacts/team-release-02/delivery-74fb086ac1ec4ce2ab47/features/p04_candidate_features.parquet"
)

# P08 (Franchise Mining): Đọc 70 cặp phim - franchise tin cậy
df_franchise = pd.read_parquet(
    "src/02_data_quality/artifacts/team-release-02/delivery-74fb086ac1ec4ce2ab47/features/trusted_franchise_membership.parquet"
)

# P10 (Streamlit Web Dashboard): Kết nối DuckDB Feature Store
con = duckdb.connect(
    "src/02_data_quality/artifacts/team-release-02/delivery-74fb086ac1ec4ce2ab47/features/feature_store.duckdb",
    read_only=True,
)
print(con.execute("SHOW TABLES").fetchall())
```

### Chạy kiểm thử / tái lập pipeline P02 từ repository root (Tùy chọn)

```powershell
.\src\02_data_quality\setup\setup_env.ps1
.\.venv\Scripts\python.exe src/02_data_quality/setup/prepare_data.py --verify-only
.\.venv\Scripts\python.exe src/02_data_quality/setup/build_local_catalog.py
.\.venv\Scripts\python.exe -m src.02_data_quality.run
.\.venv\Scripts\python.exe src/02_data_quality/setup/run_checks.py
```

Runner in ra path của run mới. ID tự sinh UTC+random, không ghi đè run cũ.
Mặc định DuckDB 2GB/2 threads; không nạp 32 triệu ratings sang pandas.
Snapshot 47 file (~1,11GB) lấy từ [Drive được nhóm giao](https://drive.google.com/drive/folders/1MYuU2Fk7qcgWVQ2vM-QlYoai5266UZV-),
không tạo lại dữ liệu. Source, venv và raw runs không commit. Riêng [bundle P02 đã rà soát](deliveries/p02/p02-release-02/README.md) được bàn giao trên Git để dùng ngay, không cần chạy lại nguồn.
DB nguồn có 28 views trỏ ổ D máy upstream; runner đọc Parquet đã verify qua
memory catalog, giữ nguyên DB/Parquet gốc. Catalog setup cần tạo lại khi đổi checkout.

### Thành viên sau dùng output làm input

Dùng **cả thư mục run** có `COMPLETED.json` và `manifest.json`. Đổi `<run_id>`
thành ID thực trên máy, đọc [hướng dẫn đầy đủ](docs/02_p02/03_handoff_contract.md).

```powershell
.\.venv\Scripts\python.exe -m src.02_data_quality.consumer --run-dir src/02_data_quality/artifacts/<run_id>
```

| Artifact trong run | Dùng thế nào |
| --- | --- |
| `features/feature_store.duckdb` | Mở `read_only=True`; bảng vật lý `gold_feature_mart` và `trusted_franchise_membership` |
| `features/movie_features_snapshot.parquet` | Một dòng/movie_key, snapshot/version cùng catalog |
| `features/trusted_franchise_membership.parquet` | P08 dùng movie_key + franchise_name đã kiểm title/year; không dùng Gold dense_rank làm identity |
| `features/feature_catalog.json` | Công thức, lineage, unit, null/support, coverage và temporal class |
| `features/temporal_audit.json` | **P04 allowlist rỗng, as-of NOT_AVAILABLE**; snapshot không được chứng nhận pre-release |
| `features/p04_candidate_allowlist.json`, `p04_candidate_features.parquet` | Matrix 11 candidates + policy; opt-in retrospective, chưa certified pre-release |
| `quality/summary.json`, `report.html`, `quarantine.json` | P03/P10 đọc issues và phạm vi; quarantine là diagnostics giới hạn, không xóa source |
| `drift/summary.json`, `report.html`, `evidently_report.html` | So sánh cohort hồi cứu; explicit metrics và Evidently preset report tách biệt |
| `drift/ratings/` | Rating event UTC 2015–2019 vs 2020–2023; full histogram + sample/Evidently reports |

P03 dùng mô tả, P08 dùng trusted membership, P09 chỉ snapshot display/fallback,
P10 dùng reports/catalog. Consumer smoke của P02 **chưa chứng minh tích hợp
thực vào mã P03–P10**. `--p04-candidates` mở riêng 11 candidates chưa xác minh thời điểm; `--require-p04` cố ý trả exit1 khi availability chưa xác minh. Star/Director Power chỉ mô tả StudioSimulator hồi cứu; không có kết quả tăng R² 8,5% đã đo.

### Kết quả và giới hạn

- Mart **96.187 unique movies**, **29 meaningful features** (31 implemented entries);
  không đếm ID/title/coverage/support hoặc hai boolean flags vào ngưỡng ≥25.
- Quality run nghiệm thu: **219 checks, 0 fatal, 36 WARN**. Không tuyên bố dữ liệu
  100% sạch; 2.783 orphan credit rows, 4.726 unresolved rating events, missing
  fields và mapping semantic được giữ trong diagnostics/coverage.
- Ratings: **32.000.204 = 31.995.478 aggregated + 4.726 unresolved**.
  Canonical finance: TMDB trước, Kaggle đúng title/year sau; 3.476 trusted Kaggle,
  294 mapped rows bị loại khỏi aggregates, source không đổi.
- Drift tài chính Kaggle **1980–1989 / 1990–2001**, 1.423 / 2.053 phim. Tài chính theo năm phát hành trước/sau2020 vẫn **NOT_RUN** do thiếu coverage. Rating event UTC đã chạy **2015–2019 / 2020–2023**: **8.267.082 / 4.635.230 events**, full KS D **0,00896569**, PSI **0,00211579**, Wasserstein **0,02230924 điểm**. Sample 10.000/cohort có nominal p **0,639893**; Evidently PASS, rating monitor PASS. Không chứng minh concept drift, streaming causality hay R²; 2023 chỉ tới 13/10.
- Regression trước release-02: **123 passed, 1 deselected**, 21,47 giây. Sau bổ sung phục hồi export: **127 passed, 1 deselected**, 27,29 giây.
  Runner kiểm P01 bằng alternate catalog/memory config chỉ trong process.
  Một test nạp 32M Bronze pandas được thay đúng NULL predicates bằng full SQL
  trên 18 Bronze. Đây không phải kết quả default pytest của mục6.
- Source SHA47 files giữ nguyên. Source LaTeX đã thêm hồ sơ/chương P02;
  PDF mới chưa biên dịch/xác minh do compiler host lỗi môi trường.

Không bắt buộc uv: setup tự fallback pip (hoặc `setup_env.ps1 -UsePip`). Trong venv có thể dùng `python -m pip install -r requirements-p02.in`; nghiệm thu tái lập Windows Python 3.12 dùng lock và `--require-hashes`. Chi tiết [setup](docs/02_p02/00_setup.md).

### Tài liệu dùng chung cho nhóm

| Tài liệu | Mục đích |
| --- | --- |
| [Setup P02](docs/02_p02/00_setup.md) | Môi trường Windows, nguồn, lệnh chạy và xử lý lỗi |
| [Hợp đồng bàn giao](docs/02_p02/03_handoff_contract.md) | Schema/path/version, đọc output và giới hạn từng consumer |

---

## 8. P06 — Content-Based Semantic Movie Retrieval

Mã nguồn trong `src/06_semantic_search/`. Nhúng cốt truyện bằng Sentence-BERT
(`all-MiniLM-L6-v2`, 384 chiều), truy hồi Top-K ứng viên bằng Cosine Similarity —
đây là **Tầng 1** của hệ gợi ý lai ghép mà P09 tiêu thụ.

### Cài đặt

```powershell
# torch bản CPU trước, tránh tải nhầm wheel CUDA ~2.5GB
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Chạy demo

```powershell
# Lần đầu: tải model (~90MB) + nhúng 7.758 phim + lưu index, rồi in demo
.\.venv\Scripts\python.exe -m src.06_semantic_search.run

# Các lần sau đọc index có sẵn trong artifacts/ (nhanh, không cần encode lại)
.\.venv\Scripts\python.exe -m src.06_semantic_search.run --query "a heist gone wrong in Tokyo"
.\.venv\Scripts\python.exe -m src.06_semantic_search.run --like "Hoppers" --top-k 20
.\.venv\Scripts\python.exe -m src.06_semantic_search.run --rebuild   # ép nhúng lại từ Parquet
```

Kiểm thử: `python -m pytest tests/test_06_semantic_search` → **27 passed**.

### Đầu ra cho P09 / P10

`src/06_semantic_search/search.py::SemanticSearchEngine` là API chính:

```python
import importlib
engine = importlib.import_module("src.06_semantic_search.search").SemanticSearchEngine.load()

engine.search_text("a lonely astronaut stranded far from home", top_k=50)
engine.search_similar_to_movie(title="Hoppers", top_k=50)
```

Kết quả trả về DataFrame cột `rank, movie_key, title, release_year, genres, score, overview`.
Dùng `movie_key` làm định danh (160 tựa phim bị trùng trong corpus), và loại trùng
với `exclude_movie_key` khi truy vấn theo phim gốc.

### ⚠️ Giới hạn phải đọc trước khi báo cáo

Corpus hiện tại là **7.758 phim TMDB 2026**, không phải 96.187 phim. Lý do: 87.423
phim `movielens_archive` trong `dim_movie` có `overview` NULL 100%, không có gì để
nhúng. Ngoài ra `data/movie_lakehouse.duckdb` chứa 75 VIEW trỏ path tuyệt đối ổ D
máy upstream nên **không truy vấn được** — P06 đọc thẳng Parquet.

Chi tiết số liệu và 3 phương án mở rộng corpus (chờ chốt với nhóm):
[docs/06_p06/01_corpus_scope.md](docs/06_p06/01_corpus_scope.md).
