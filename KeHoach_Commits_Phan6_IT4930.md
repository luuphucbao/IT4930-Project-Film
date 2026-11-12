# KẾ HOẠCH CHI TIẾT CÁC COMMIT HOÀN THIỆN MẢNG CHUYÊN MÔN 6 (PHẦN 6 — CONTENT-BASED SEMANTIC MOVIE RETRIEVAL)

> **Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) — Học kỳ 2024.1  
> **Phân hệ:** Phần 6 (P06) — Bộ Động Cơ Tìm Kiếm Phim Tương Đồng Ngữ Nghĩa Bằng Vector Nhúng Transformer & Không Gian Ẩn Đa Chiều (Content-Based Semantic Movie Retrieval, Sentence-BERT Embeddings & High-Dimensional Dense Similarity Search)  
> **Người phụ trách:** Phạm Đức Mạnh (MSSV: 20235155 — Thành viên 6)  
> **Nhánh kiểm tra:** `origin/feature/p06-semantic-search` (commit `f72f83b`)  
> **Nhánh phát triển đề xuất:** `feature/p06-semantic-search`

---

## 1. ĐÁNH GIÁ HIỆN TRẠNG & KHOẢNG TRỐNG KỸ THUẬT (GAP ANALYSIS)

Đối chiếu giữa bản đặc tả trong [`KeHoach_BTL_IT4930_Nhom.tex`](KeHoach_BTL_IT4930_Nhom.tex) (Mục 1.2 dòng 155, Mục 1.4 dòng 186, Mục 2.3 dòng 234, Mục 6.1–6.2 dòng 373 & 389, Mục 7.2 dòng 419, Bảng RACI dòng 460 và Hộp đặc tả Phần 6 dòng 617–636), quy chuẩn kỹ thuật trong [`huong_dan.txt`](huong_dan.txt) (Mục 1 đến Mục 9) và hiện trạng mã nguồn trên nhánh `origin/feature/p06-semantic-search` tại [`IT4930-Project-Film/src/06_semantic_search/`](IT4930-Project-Film/src/06_semantic_search/), tình trạng của **Mảng chuyên môn 6 (P06)** như sau:

### 1.1. Những hạng mục đã làm tốt (Baseline hiện tại trên `feature/p06-semantic-search`)
1. **Tuân thủ cấu trúc thư mục Monorepo (`huong_dan.txt` Mục 7 & 8):**
   - Mã nguồn đặt đúng tại [`src/06_semantic_search/`](IT4930-Project-Film/src/06_semantic_search/) (`config.py`, `corpus.py`, `embedder.py`, `index.py`, `search.py`, `run.py`, `__init__.py`).
   - Bộ kiểm thử tự động đặt đúng tại [`tests/test_06_semantic_search/`](IT4930-Project-Film/tests/test_06_semantic_search/) (`conftest.py`, `test_corpus.py`, `test_index.py`, `test_search.py` với 28 test cases).
   - Tài liệu bàn giao đặt tại [`docs/06_p06/README.md`](IT4930-Project-Film/docs/06_p06/README.md) có đủ 4 mục chuẩn hóa kèm [`docs/06_p06/01_corpus_scope.md`](IT4930-Project-Film/docs/06_p06/01_corpus_scope.md); đã cập nhật bảng điều hướng tại [`README.md`](IT4930-Project-Film/README.md) gốc và thêm `src/06_semantic_search/artifacts/` vào [`.gitignore`](IT4930-Project-Film/.gitignore) (không commit tệp nhị phân lớn).
   - Chương báo cáo LaTeX đặt tại [`docs/06_p06/chapter_p06.tex`](IT4930-Project-Film/docs/06_p06/chapter_p06.tex) và đã nhúng `\input{docs/06_p06/chapter_p06.tex}` vào [`BaoCao_TongKet_IT4930.tex`](IT4930-Project-Film/BaoCao_TongKet_IT4930.tex) kèm bảng hồ sơ đóng góp cá nhân ở đầu chương.
2. **Động cơ nhúng Sentence-BERT & Chỉ mục Cosine Similarity (`embedder.py`, `index.py`, `search.py`):**
   - Đã cài đặt `Embedder` bọc mô hình `sentence-transformers/all-MiniLM-L6-v2` (384 chiều, chuẩn hóa L2 `normalize_embeddings=True`, kiểu `float32`, lazy-import `torch` để bộ test chạy nhanh khi chưa tải trọng số).
   - Đã cài đặt `SemanticIndex` tính tích vô hướng chính xác $E \hat{\mathbf{q}}$ và rút trích Top-$K$ bằng `np.argpartition` với độ phức tạp $O(N)$, hỗ trợ loại trừ phim gốc (`exclude_movie_key`), lọc ngưỡng `min_score` và lưu/nạp 3 tệp artifact (`movie_corpus.parquet`, `movie_embeddings.npy`, `index_meta.json`).
   - Đã xử lý tốt tương thích đa nền tảng (`pathlib.Path`) và mã hóa UTF-8 trên console Windows (`configure_stdout()`).

### 1.2. Các khoảng trống kỹ thuật & vi phạm quy chuẩn cần hoàn thiện (7 Gaps cốt lõi)

| Mã Gap | Hạng mục yêu cầu trong `KeHoach_BTL_IT4930_Nhom.tex` & `huong_dan.txt` | Hiện trạng trên nhánh `feature/p06-semantic-search` | Tác động nếu không xử lý |
|:---:|:---|:---|:---|
| **G1** | **Không hardcode dữ liệu tĩnh & Đồng bộ với Hồ dữ liệu Lakehouse mới nhất** (`huong_dan.txt` Mục 1, Mục 2 & Mục 5) | Thành viên chạy trên bản dữ liệu cũ (chỉ có 7.758 phim năm 2026) và **hardcode** trong `tests/test_06_semantic_search/test_corpus.py` (dòng 44): `assert set(frame["release_year"].unique()) == {2026}`. Trên Lakehouse hiện tại (sau khi P01/P02 nâng cấp 20 bảng, 11.757 phim TMDB từ **1920–2026**), corpus thực tế có **10.751 phim** (và **10.795 phim** khi hợp nhất OMDb `plot`) trải dài trên **100 năm (1920–2026)**, có đầy đủ *Inception (2010)*, *Interstellar (2014)*, *Arrival (2016)*, *Contact (1997)*, *Shutter Island (2010)*, *Memento (2000)*, *The Matrix (1999)*, *The Prestige (2006)*. Ngoài ra `config.py` và `README.md` đang ghi sai rằng `data/movie_lakehouse.duckdb` bị hỏng view ổ `D:` (thực tế file DuckDB hiện tại mở với `read_only=True` hoàn toàn bình thường với 30 bảng). | **Chạy `pytest tests/test_06_semantic_search` trên dữ liệu chuẩn hiện tại bị FAIL ngay tại `test_corpus_is_restricted_to_the_tmdb_slice`**. Báo cáo và README tự nhận hạn chế sai sự thật rằng "hệ thống chỉ có phim năm 2026 và không demo được kịch bản *Interstellar* / *Inception*". |
| **G2** | **Làm giàu văn bản cốt truyện đa nguồn: TMDB `overview` + OMDb `Plot` + `Director` + `Cast` + `Tags`** (`KeHoach_BTL_IT4930_Nhom.tex` Mục 1.2 dòng 155, Mục 6.1 dòng 373, Phần 6 dòng 624) | `corpus.py` mới chỉ đọc `dim_movie`, `bridge_movie_genre`, `dim_genre` để ghép `title + release_year + genres + tagline + overview`. Hoàn toàn **bỏ sót**: (1) trường `plot` và `director_text` từ `data/02_silver/silver_movie_enrichment.parquet` (2.200 phim có OMDb Plot chuẩn hóa, cứu thêm 44 phim có `overview` TMDB ngắn/rỗng, nâng corpus lên **10.795 phim**); (2) tên đạo diễn (`Director`, phủ **10.585/10.795 phim = 98,1%**) và diễn viên chính (`Top-3 Cast`, phủ **10.297 phim**) từ `bridge_movie_person.parquet` + `dim_person.parquet`; (3) từ khóa nhãn cộng đồng (`Top-8 canonical tags`, phủ **2.993 phim**) từ `silver_tags.parquet`. | Thiếu tín hiệu đạo diễn (ví dụ *Christopher Nolan*, *Denis Villeneuve*, *Martin Scorsese*), cốt truyện OMDb và nhãn chủ đề (`dream`, `mindfuck`, `time travel`, `twist ending`), làm giảm chất lượng truy hồi ở các kịch bản trọng tâm (*Inception* $\to$ *Shutter Island*, *Memento*, *The Prestige*) và thiếu trường thông tin để P09 giải thích SHAP. |
| **G3** | **Đối sánh thực nghiệm với Baseline TF-IDF truyền thống & Hệ thống thước đo chuẩn (Agreement@K, Jaccard@K, Collection HitRate@K, Intra-List Diversity ILD@K)** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 389 & 623) | Mã nguồn `src/06_semantic_search/` **không có module đánh giá** và **không cài đặt mô hình đối chứng TF-IDF**. Trong `chapter_p06.tex` (Bảng 6.3), thành viên chỉ so sánh Sentence-BERT với lấy mẫu ngẫu nhiên (Random Baseline) trên 1 chỉ số `Agreement@10` và gõ tay số tĩnh vào LaTeX (không tự động xuất file `artifacts/evaluation_metrics.json` như quy định tại `huong_dan.txt` Mục 2.3). | Chưa hoàn thành yêu cầu Công việc 2 của P06 (*"đối sánh không gian Dense Vector Cosine Similarity với mô hình thưa TF-IDF truyền thống"*); thiếu thước đo `Diversity Score` theo yêu cầu tại dòng 389 `KeHoach_BTL_IT4930_Nhom.tex` và vi phạm nguyên tắc tự động cập nhật file JSON kết quả khi dữ liệu thay đổi. |
| **G4** | **Trực quan hóa Không gian Nhúng Ngữ nghĩa & Biểu đồ Thực nghiệm 300 DPI cho Báo cáo LaTeX** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 630; `huong_dan.txt` Mục 2.3 & Mục 9) | Nhánh `feature/p06-semantic-search` **không có bất kỳ hàm vẽ biểu đồ hay tệp hình ảnh nào** (0 file `.png`/`.pdf`). Trong `docs/06_p06/chapter_p06.tex`, hình duy nhất (`Hình 6.1`) là một khung chữ ASCII `\begin{verbatim}` thay vì `\includegraphics`. | Thiếu sản phẩm bàn giao bắt buộc của P06 (*"Đồ thị không gian nhúng ngữ nghĩa tác phẩm"*); chương báo cáo P06 kém trực quan hơn hẳn so với P03, P05 (13 cặp PNG/PDF) và P07. |
| **G5** | **Chuẩn hóa lớp `SemanticMovieRetriever`, xử lý trùng tên theo năm phát hành & API chấm điểm ứng viên cho P09/P10** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 628–629) | (1) Đặc tả yêu cầu xây dựng lớp `SemanticMovieRetriever`, nhưng code chỉ đặt tên `SemanticSearchEngine` và file `src/06_semantic_search/__init__.py` đang để trống; (2) Trong corpus 10.795 phim có **283 tựa phim trùng tên** (ví dụ `Arrival` có cả bản năm 2016 lẫn 2026; `Contact` có cả bản năm 1997 lẫn 2026), nhưng `resolve_title(title)` chưa hỗ trợ tham số `release_year` hoặc cú pháp `"Arrival (2016)"`; (3) Thiếu phương thức `score_candidates(seed_movie_key, candidate_movie_keys)` để P09 lấy điểm tương đồng ngữ nghĩa cho tập ứng viên bất kỳ khi kết hợp với SVD (P07). | P09/P10 import theo tên chuẩn trong kế hoạch (`SemanticMovieRetriever`) sẽ lỗi; tra cứu theo tên phim dễ lấy nhầm phim trùng tên năm 2026 thay vì bản điện ảnh kinh điển; khó tích hợp mượt vào tầng Ranking của P09. |
| **G6** | **Nâng cấp Pipeline Thực thi Toàn diện `run.py` (`--rebuild`, `--evaluate`, `--plot`) tuân thủ Reproducible Pipeline** (`huong_dan.txt` Mục 2.3) | `src/06_semantic_search/run.py` mới chỉ dựng index và in 4 câu truy vấn ra màn hình; chưa tự động chạy toàn trình: dựng corpus làm giàu $\to$ nhúng Sentence-BERT $\to$ huấn luyện & đối sánh TF-IDF baseline $\to$ xuất `artifacts/evaluation_metrics.json` $\to$ vẽ và lưu bộ biểu đồ 300 DPI vào `docs/06_p06/figures/`. | Khi dữ liệu Lakehouse cập nhật thêm phim OMDb hàng ngày, chạy `run.py` không tự động cập nhật bảng số liệu JSON và biểu đồ báo cáo như yêu cầu bắt buộc của Nhóm trưởng trong `huong_dan.txt`. |
| **G7** | **Đồng bộ Tài liệu Bàn giao (`docs/06_p06/README.md`, `01_corpus_scope.md`, `README.md` gốc) & Chương Báo cáo LaTeX (`chapter_p06.tex`)** | Tài liệu và chương báo cáo đang phản ánh số liệu cũ (`7.758 phim năm 2026`), tự nhận không demo được *Interstellar* / *Inception*, thiếu bảng đối sánh TF-IDF, thiếu phân tích trường làm giàu (`OMDb Plot`, `Director`, `Tags`) và chưa nhúng hình `\includegraphics`. | Số liệu báo cáo mâu thuẫn với CSDL Gold thực tế (10.795 phim, 1920–2026) và đánh mất điểm nhấn kỹ thuật quan trọng nhất của P06 khi bảo vệ trước TS. Nguyễn Văn Sơn. |

---

## 2. LỘ TRÌNH 6 COMMIT NGUYÊN TỬ (ATOMIC COMMITS PLAN)

Mỗi commit dưới đây được thiết kế theo chuẩn **Conventional Commits**, độc lập, rõ ràng và có lệnh kiểm thử xác nhận ngay sau khi thực hiện:

```
Commit 1: feat(p06): lam giau corpus 10795 phim (1920-2026) voi omdb plot, dao dien, dien vien va tags
   │
   ▼
Commit 2: feat(p06): chuan hoa api SemanticMovieRetriever, ho tro loc nam phat hanh va cham diem ung vien cho p09
   │
   ▼
Commit 3: feat(p06): bo sung baseline tfidf va module danh gia thuc nghiem (agreement, jaccard, collection hitrate, diversity)
   │
   ▼
Commit 4: feat(p06): bo sung module truc quan hoa khong gian nhung 2d va bieu do danh gia 300 dpi, cap nhat pipeline run.py
   │
   ▼
Commit 5: test(p06): xoa hardcode nam 2026 va mo rong unit test cho corpus da nguon, tfidf baseline va api p09
   │
   ▼
Commit 6: docs(p06): cap nhat readme ban giao, pham vi corpus va chuong bao cao latex voi ket qua 10795 phim va hinh 300 dpi
```

---

## 3. ĐẶC TẢ CHI TIẾT TỪNG COMMIT

### 🔹 Commit 1: Làm giàu Corpus Đa nguồn (`config.py`, `corpus.py`) trên Hồ Dữ Liệu Thực Tế (10.795 Phim, 1920–2026)
- **Commit Message:**
  ```text
  feat(p06): lam giau corpus 10795 phim (1920-2026) voi omdb plot, dao dien, dien vien va tags
  ```
- **Các tệp thay đổi:**
  - [`src/06_semantic_search/config.py`](IT4930-Project-Film/src/06_semantic_search/config.py)
  - [`src/06_semantic_search/corpus.py`](IT4930-Project-Film/src/06_semantic_search/corpus.py)
- **Nội dung công việc chi tiết:**
  1. **Trong `src/06_semantic_search/config.py`**:
     - Bổ sung đường dẫn tới các bảng làm giàu ngữ cảnh chuẩn trong Lakehouse:
       - `LAKEHOUSE_DB = REPO_ROOT / "data" / "movie_lakehouse.duckdb"`
       - `BRIDGE_MOVIE_PERSON = GOLD_DIR / "bridge_movie_person.parquet"`
       - `DIM_PERSON = GOLD_DIR / "dim_person.parquet"`
       - `SILVER_MOVIE_ENRICHMENT = SILVER_DIR / "silver_movie_enrichment.parquet"`
       - `SILVER_TAGS = SILVER_DIR / "silver_tags.parquet"`
       - `EVAL_METRICS_FILE = ARTIFACT_DIR / "evaluation_metrics.json"`
       - `FIGURES_DIR = REPO_ROOT / "docs" / "06_p06" / "figures"`
     - Cập nhật docstring của `config.py`: hỗ trợ mở `movie_lakehouse.duckdb` với `read_only=True` hoặc đọc trực tiếp từ các tệp Parquet tầng Gold/Silver thông qua `read_parquet(...)`.
  2. **Trong `src/06_semantic_search/corpus.py`**:
     - Mở rộng truy vấn `CORPUS_SQL` kết hợp 5 nguồn thông tin ngữ nghĩa cho mỗi bộ phim thuộc phân mảnh có văn bản cốt truyện (`catalog_source = 'tmdb_2026'` có `length(trim(overview)) >= 30` **hoặc** có `length(trim(omdb_plot)) >= 30`):
       - **Thể loại (`genres`):** Từ `bridge_movie_genre` + `dim_genre` (10.141 phim).
       - **Đạo diễn (`directors`):** Từ `bridge_movie_person` + `dim_person` (`credit_type = 'crew' AND job = 'Director'`), kết hợp dự phòng `director_text` từ `silver_movie_enrichment` (đạt độ phủ **10.585/10.795 phim = 98,1%**).
       - **Diễn viên chính (`top_cast`):** Top-3 diễn viên theo `credit_order` từ `bridge_movie_person` (`credit_type = 'cast'`, đạt độ phủ **10.297 phim**).
       - **Cốt truyện hợp nhất (`overview` + `omdb_plot`):** Kết hợp `overview` từ TMDB và `plot` từ `silver_movie_enrichment` (2.197 phim có thêm `omdb_plot`; nếu `omdb_plot` khác biệt và bổ sung chi tiết mới cho `overview`, ghép nối tiếp để làm giàu ngữ cảnh; đồng thời cứu thêm 44 phim có `overview` TMDB ngắn nhưng có `omdb_plot` đầy đủ, nâng tổng số phim trong corpus từ 10.751 lên **10.795 phim**, trải dài từ năm **1920 đến 2026**).
       - **Từ khóa nhãn cộng đồng (`user_tags`):** Trích xuất tối đa Top-8 nhãn phổ biến nhất (`count(*) DESC`) từ `silver_tags.parquet` cho từng phim (2.993 phim có nhãn).
     - Nâng cấp hàm `compose_text(...)`:
       ```python
       def compose_text(
           title: str,
           release_year: object,
           genres: str,
           directors: str = "",
           top_cast: str = "",
           tagline: str = "",
           overview: str = "",
           omdb_plot: str = "",
           user_tags: str = "",
       ) -> str:
       ```
       Ghép văn bản theo cấu trúc giàu ngữ nghĩa nhưng ngắn gọn (trung bình ~410 ký tự $\approx 85$ tokens, nằm gọn trong giới hạn 256 WordPiece tokens của `all-MiniLM-L6-v2` mà không bị cắt cụt):
       `"{title} ({release_year}) Genres: {genres}. Directed by: {directors}. Cast: {top_cast}. Keywords: {user_tags}. {tagline}. {overview} {omdb_plot_if_distinct}"`
       *(Vẫn tương thích ngược 100% khi gọi `compose_text(title, year, genres, tagline=..., overview=...)` với 5 tham số vị trí như bộ test hiện tại).*
     - Mở rộng `corpus_stats(frame)` báo cáo đầy đủ: `movies` (10.795), `with_genres` (10.141), `with_directors` (10.585), `with_top_cast` (10.297), `with_tagline` (5.418), `with_omdb_plot` (2.197), `with_user_tags` (2.993), `release_year_min` (1920), `release_year_max` (2026), `distinct_years` (100), `duplicate_titles` (283).
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy kiểm tra `load_corpus()` trả về đúng **10.795 phim** (năm 1920–2026), có mặt đầy đủ *Inception (2010)*, *Interstellar (2014)*, *Arrival (2016)*, *Contact (1997)*, *Shutter Island (2010)*, *Memento (2000)*, *The Matrix (1999)*, *The Prestige (2006)*.

---

### 🔹 Commit 2: Chuẩn hóa Lớp `SemanticMovieRetriever`, Hỗ trợ Phân giải Trùng tên Theo Năm & API Cho P09/P10 (`index.py`, `search.py`, `__init__.py`)
- **Commit Message:**
  ```text
  feat(p06): chuan hoa api SemanticMovieRetriever, ho tro loc nam phat hanh va cham diem ung vien cho p09
  ```
- **Các tệp thay đổi:**
  - [`src/06_semantic_search/index.py`](IT4930-Project-Film/src/06_semantic_search/index.py)
  - [`src/06_semantic_search/search.py`](IT4930-Project-Film/src/06_semantic_search/search.py)
  - [`src/06_semantic_search/__init__.py`](IT4930-Project-Film/src/06_semantic_search/__init__.py)
- **Nội dung công việc chi tiết:**
  1. **Trong `src/06_semantic_search/index.py`**:
     - Mở rộng phương thức `SemanticIndex.search(...)` hỗ trợ thêm bộ lọc tuỳ chọn `genres_filter: list[str] | None = None` và `year_range: tuple[int, int] | None = None` (mặc định `None` để giữ nguyên hành vi cũ) phục vụ P09/P10 khi người dùng lọc theo thể loại hoặc khoảng năm trên giao diện Streamlit.
     - Bổ sung phương thức `SemanticIndex.score_candidates(query_vector: np.ndarray, candidate_movie_keys: list[int] | np.ndarray) -> pd.DataFrame`:
       - Tính trực tiếp điểm Cosine Similarity cho một danh sách `candidate_movie_keys` cụ thể (trả về `movie_key`, `semantic_score`), giúp P09 kết hợp mượt mà điểm ngữ nghĩa của P06 với điểm dự đoán SVD của P07 và tính đóng góp đặc trưng TreeSHAP.
  2. **Trong `src/06_semantic_search/search.py`**:
     - Nâng cấp `resolve_title(self, title: str, release_year: int | None = None) -> pd.Series`:
       - Tự động bóc tách năm phát hành nếu người dùng truyền chuỗi dạng `"Arrival (2016)"` hoặc `"Contact (1997)"`, hoặc nhận trực tiếp tham số `release_year=2016`.
       - Khi có nhiều phim trùng tên (283 trường hợp trong corpus) mà không truyền `release_year`, ưu tiên bản phim có đầy đủ thông tin làm giàu (`omdb_plot`, `user_tags`, `directors`) hoặc `movie_key` nhỏ hơn thay vì lấy ngẫu nhiên dòng đầu tiên.
     - Nâng cấp `search_similar_to_movie(self, title: str | None = None, movie_key: int | None = None, release_year: int | None = None, top_k: int = DEFAULT_TOP_K, min_score: float | None = None) -> pd.DataFrame`.
     - Cung cấp alias chính thức `SemanticMovieRetriever = SemanticSearchEngine` theo đúng tên module quy định tại dòng 628 `KeHoach_BTL_IT4930_Nhom.tex`.
  3. **Trong `src/06_semantic_search/__init__.py`**:
     - Export đầy đủ các lớp và hàm cốt lõi: `SemanticMovieRetriever`, `SemanticSearchEngine`, `SemanticIndex`, `Embedder`, `load_corpus`, `compose_text`, `corpus_stats`, `DEFAULT_TOP_K`, `EMBEDDING_DIM`, `EMBEDDING_MODEL`.
- **Tiêu chí nghiệm thu (Verification):**
  - Gọi `engine.resolve_title("Arrival", release_year=2016)` và `engine.resolve_title("Arrival (2016)")` đều trả về đúng `movie_key = 329865` (*Arrival* 2016 của Denis Villeneuve).
  - Gọi `engine.search_similar_to_movie(title="Inception", top_k=10)` trả về các phim cùng chiều sâu tâm lý / thực tại ảo ảnh và đạo diễn Christopher Nolan (*The Prestige*, *Memento*, *Shutter Island*, *Interstellar*, *The Matrix*).

---

### 🔹 Commit 3: Bổ sung Baseline TF-IDF & Module Đánh giá Thực nghiệm Định lượng (`evaluation.py`)
- **Commit Message:**
  ```text
  feat(p06): bo sung baseline tfidf va module danh gia thuc nghiem (agreement, jaccard, collection hitrate, diversity)
  ```
- **Các tệp thay đổi:**
  - [`src/06_semantic_search/evaluation.py`](IT4930-Project-Film/src/06_semantic_search/evaluation.py) *(tệp mới)*
- **Nội dung công việc chi tiết:**
  1. **Xây dựng lớp đối chứng `TfidfBaselineRetriever` trong `src/06_semantic_search/evaluation.py`** (đáp ứng yêu cầu Công việc 2 của P06 tại dòng 623 `KeHoach_BTL_IT4930_Nhom.tex`):
     - Sử dụng `sklearn.feature_extraction.text.TfidfVectorizer(max_features=25000, ngram_range=(1, 2), stop_words="english", sublinear_tf=True)` chuẩn hóa L2 trên cùng cột văn bản `corpus["text"]`.
     - Thực hiện truy hồi Top-$K$ bằng phép nhân ma trận thưa Cosine Similarity `tfidf_matrix @ query_vec.T`.
  2. **Thiết lập bộ 5 thước đo đánh giá định lượng chuẩn mực (`evaluate_retrievers`)** so sánh 3 phương pháp (**Sentence-BERT Dense Enriched**, **Sentence-BERT Plot-Only**, **TF-IDF Sparse Baseline**, và **Random Baseline**) trên $M = 500$ phim gốc ngẫu nhiên (`seed=42`) tại $K \in \{10, 50\}$:
     - **`Genre Agreement@K`**: Tỷ lệ ứng viên trong Top-$K$ chia sẻ ít nhất 1 thể loại với phim gốc:
       $$\mathrm{Agreement@}K = \frac{1}{K} \sum_{d \in \mathcal{T}_K(d_0)} \mathbb{1}\big[G(d_0) \cap G(d) \neq \varnothing\big]$$
     - **`Genre Jaccard@K`**: Độ tương đồng tập thể loại Jaccard trung bình giữa phim gốc và Top-$K$ ứng viên:
       $$\mathrm{Jaccard@}K = \frac{1}{K} \sum_{d \in \mathcal{T}_K(d_0)} \frac{|G(d_0) \cap G(d)|}{|G(d_0) \cup G(d)|}$$
     - **`Collection/Franchise HitRate@K` & `NDCG@K` (Ground-Truth Relevance Evaluation)**: Trên tập các phim thuộc một chuỗi phim/vũ trụ điện ảnh (`collection_name IS NOT NULL`, có ít nhất 2 phim trong corpus, với văn bản nhúng không chứa `collection_name`), đo tỷ lệ tìm lại đúng các phần phim khác trong cùng `collection_name` ở Top-$K$ (`HitRate@10`, `Recall@10`, `NDCG@10`). Đây là thước đo khách quan chứng minh khả năng liên kết cốt truyện thực sự vượt lên trên thể loại.
     - **`Director Consistency@10`**: Tỷ lệ ứng viên cùng đạo diễn hoặc cùng phong cách tác giả.
     - **`Intra-List Diversity (ILD@K)`** (đáp ứng yêu cầu `Diversity Score` tại dòng 389 `KeHoach_BTL_IT4930_Nhom.tex`): Độ đa dạng nội bộ của danh sách Top-$K$ ứng viên dựa trên khoảng cách bất đồng thể loại Jaccard trung bình giữa mọi cặp ứng viên $(d_i, d_j)$ trong Top-$K$:
       $$\mathrm{ILD@}K = \frac{2}{K(K-1)} \sum_{1 \le i < j \le K} \left(1 - \frac{|G(d_i) \cap G(d_j)|}{|G(d_i) \cup G(d_j)|}\right)$$
  3. **Benchmark độ trễ (`benchmark_latency`) & Phân phối điểm Cosine (`score_distribution_summary`)**:
     - Tự động đo thời gian mã hóa truy vấn, thời gian nhân ma trận $E \hat{\mathbf{q}}$, thời gian `argpartition` và xuất toàn bộ kết quả cùng các truy vấn mẫu kinh điển (*Inception*, *Interstellar*, 4 câu truy vấn tự do) ra tệp JSON `src/06_semantic_search/artifacts/evaluation_metrics.json`.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `evaluation.py` sinh tệp `src/06_semantic_search/artifacts/evaluation_metrics.json` chứa đầy đủ số liệu so sánh Sentence-BERT vs TF-IDF vs Random, chứng minh Sentence-BERT vượt trội có ý nghĩa thống kê.

---

### 🔹 Commit 4: Bổ sung Module Trực quan hóa Không gian Nhúng 2D & Biểu đồ Đánh giá 300 DPI (`visualize.py`) & Nâng cấp `run.py`
- **Commit Message:**
  ```text
  feat(p06): bo sung module truc quan hoa khong gian nhung 2d va bieu do danh gia 300 dpi, cap nhat pipeline run.py
  ```
- **Các tệp thay đổi:**
  - [`src/06_semantic_search/visualize.py`](IT4930-Project-Film/src/06_semantic_search/visualize.py) *(tệp mới)*
  - [`src/06_semantic_search/run.py`](IT4930-Project-Film/src/06_semantic_search/run.py)
- **Nội dung công việc chi tiết:**
  1. **Xây dựng `src/06_semantic_search/visualize.py`** tuân thủ quy chuẩn thiết kế đồ họa khoa học của dự án (Mục 5.1 `KeHoach_BTL_IT4930_Nhom.tex`: bảng màu Xanh Navy SOICT `#102C57`, Vàng Gold `#D4AF37`, Đỏ Rượu `#B42828`, tối đa hóa Data-Ink Ratio, xuất đồng thời PNG 300 DPI và PDF vector vào `docs/06_p06/figures/`):
     - **Hình 1 (`p06_embedding_space_2d.png` / `.pdf`) — Bản đồ Không gian Nhúng Ngữ nghĩa Tác phẩm 2D (SVD/PCA/UMAP Projection):** Chiếu ma trận vector nhúng 384 chiều của 10.795 tác phẩm xuống không gian 2 chiều, tô màu theo nhóm thể loại chính (Sci-Fi, Horror, Animation, Crime/Thriller, Romance, Documentary) và đánh dấu trực tiếp quỹ đạo lân cận của 2 cụm tác phẩm tiêu biểu: cụm **Inception (2010)** (*Shutter Island*, *Memento*, *The Prestige*, *The Matrix*) và cụm **Interstellar (2014)** (*Arrival*, *Contact*).
     - **Hình 2 (`p06_model_comparison.png` / `.pdf`) — Đối sánh Thực nghiệm Sentence-BERT (Enriched vs Plot-Only) vs TF-IDF Baseline vs Random:** Biểu đồ cột nhóm hiển thị `Genre Agreement@10`, `Genre Jaccard@10`, `Collection HitRate@10` và `NDCG@10` kèm nhãn giá trị chính xác.
     - **Hình 3 (`p06_cosine_distribution_and_latency.png` / `.pdf`) — Phân phối Điểm Tương đồng Cosine Toàn Cục vs Lân cận Top-50 & Phân rã Độ trễ Truy vấn:** Panel trái biểu diễn mật độ phân phối Cosine Similarity của các cặp phim ngẫu nhiên (trung bình $\approx 0,24$) so với nhóm ứng viên Top-50 ($\ge 0,48$) để minh chứng căn cứ chọn ngưỡng `min_score`; Panel phải biểu diễn độ trễ truy vấn (< 18 ms) và tốc độ nhân ma trận (< 1 ms).
  2. **Nâng cấp `src/06_semantic_search/run.py` thành Pipeline Tự hành Toàn diện (`huong_dan.txt` Mục 2.3)**:
     - Khi chạy `python -m src.06_semantic_search.run` (hoặc `--rebuild`), hệ thống tự động:
       1. Dựng corpus làm giàu từ tầng Gold & Silver (10.795 phim, 1920–2026) và nhúng Sentence-BERT 384 chiều.
       2. Chạy đánh giá đối sánh Sentence-BERT vs TF-IDF vs Random và ghi tệp `src/06_semantic_search/artifacts/evaluation_metrics.json`.
       3. Vẽ và lưu tự động 3 cặp biểu đồ PNG (300 DPI) + PDF vào `docs/06_p06/figures/`.
       4. Chạy demo trực tiếp cả 4 câu truy vấn văn bản tự do **và** 2 kịch bản tìm phim tương đồng kinh điển trong kế hoạch (*"Inception"* 2010 và *"Interstellar"* 2014).
     - Bổ sung tuỳ chọn `--skip-eval` và `--skip-plots` khi người dùng chỉ muốn truy vấn nhanh bằng `--query` hoặc `--like`.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `python -m src.06_semantic_search.run --rebuild` sinh đủ 3 tệp trong `src/06_semantic_search/artifacts/` (`movie_corpus.parquet`, `movie_embeddings.npy`, `index_meta.json`), tệp `evaluation_metrics.json` và 6 tệp biểu đồ (`.png` + `.pdf`) trong `docs/06_p06/figures/`.

---

### 🔹 Commit 5: Xóa Hardcode Năm 2026 & Mở rộng Bộ Kiểm thử Tự động (`tests/test_06_semantic_search/`)
- **Commit Message:**
  ```text
  test(p06): xoa hardcode nam 2026 va mo rong unit test cho corpus da nguon, tfidf baseline va api p09
  ```
- **Các tệp thay đổi:**
  - [`tests/test_06_semantic_search/test_corpus.py`](IT4930-Project-Film/tests/test_06_semantic_search/test_corpus.py)
  - [`tests/test_06_semantic_search/test_index.py`](IT4930-Project-Film/tests/test_06_semantic_search/test_index.py)
  - [`tests/test_06_semantic_search/test_search.py`](IT4930-Project-Film/tests/test_06_semantic_search/test_search.py)
- **Nội dung công việc chi tiết:**
  1. **Trong `tests/test_06_semantic_search/test_corpus.py`**:
     - **Sửa lỗi hardcode vi phạm quy chuẩn tại `test_corpus_is_restricted_to_the_tmdb_slice`**: Thay `assert set(frame["release_year"].unique()) == {2026}` bằng kiểm tra động chuẩn mực:
       - `assert len(frame) >= 10000`
       - `assert frame["release_year"].min() <= 1950 and frame["release_year"].max() >= 2026`
       - Kiểm tra các cột làm giàu mới (`directors`, `top_cast`, `omdb_plot`, `user_tags`) tồn tại và không có giá trị `NULL` (đã được `coalesce` thành chuỗi rỗng `""`).
       - Kiểm tra các bộ phim kinh điển phục vụ kịch bản thuyết trình (*Inception*, *Interstellar*, *Arrival*, *Contact*, *Shutter Island*, *Memento*, *The Matrix*, *The Prestige*) đều nằm trong corpus.
     - Bổ sung unit test kiểm tra `compose_text` khi có thêm `directors`, `top_cast`, `omdb_plot` (tránh lặp nếu `omdb_plot` trùng `overview`) và `user_tags`.
  2. **Trong `tests/test_06_semantic_search/test_index.py`**:
     - Bổ sung test cho `SemanticIndex.score_candidates(query_vector, candidate_movie_keys)` phục vụ tích hợp P09.
     - Bổ sung test cho bộ lọc `genres_filter` và `year_range` trong `SemanticIndex.search(...)`.
  3. **Trong `tests/test_06_semantic_search/test_search.py`**:
     - Bổ sung test kiểm tra alias `SemanticMovieRetriever` được export từ `src.06_semantic_search`.
     - Bổ sung test `test_resolve_title_with_release_year_and_parentheses`: Kiểm chứng khi có 2 phim trùng tên (ví dụ `Arrival` 2016 và `Arrival` 2026), gọi `resolve_title("Arrival", release_year=2016)` hoặc `resolve_title("Arrival (2016)")` trả về chính xác bản năm 2016.
     - Bổ sung test cho `TfidfBaselineRetriever` và các hàm tính `Genre Agreement@K`, `Jaccard@K`, `ILD@K` trong `evaluation.py`.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `python -m pytest tests/test_06_semantic_search -v` đạt **100% PASSED** trên dữ liệu Lakehouse hiện tại.

---

### 🔹 Commit 6: Cập nhật Tài liệu Bàn giao (`docs/06_p06/`), `README.md` Gốc & Chương Báo cáo Học thuật (`chapter_p06.tex`)
- **Commit Message:**
  ```text
  docs(p06): cap nhat readme ban giao, pham vi corpus va chuong bao cao latex voi ket qua 10795 phim va hinh 300 dpi
  ```
- **Các tệp thay đổi:**
  - [`docs/06_p06/README.md`](IT4930-Project-Film/docs/06_p06/README.md)
  - [`docs/06_p06/01_corpus_scope.md`](IT4930-Project-Film/docs/06_p06/01_corpus_scope.md)
  - [`docs/06_p06/chapter_p06.tex`](IT4930-Project-Film/docs/06_p06/chapter_p06.tex)
  - [`README.md`](IT4930-Project-Film/README.md)
- **Nội dung công việc chi tiết:**
  1. **Cập nhật [`docs/06_p06/01_corpus_scope.md`](IT4930-Project-Film/docs/06_p06/01_corpus_scope.md) và [`docs/06_p06/README.md`](IT4930-Project-Film/docs/06_p06/README.md)**:
     - Cập nhật thống kê thực tế trên Hồ dữ liệu mới nhất: **10.795 bộ phim (1920–2026)** từ phân mảnh `tmdb_2026` kết hợp `silver_movie_enrichment` (2.197 OMDb Plots), `bridge_movie_person` (10.585 phim có đạo diễn, 10.297 phim có diễn viên chính) và `silver_tags` (2.993 phim có nhãn cộng đồng).
     - Xóa bỏ nhận định lỗi thời rằng "chỉ có phim năm 2026 và không demo được kịch bản *Interstellar* / *Inception*"; đồng thời giải thích chính xác phạm vi giữa nhóm **10.795 phim giàu văn bản cốt truyện (1920–2026)** và nhóm **84.430 phim `movielens_archive`** (chỉ có tên phim và đánh giá cộng tác, do P07/P05 đảm nhiệm trong kiến trúc Hybrid 2 tầng của P09).
     - Bổ sung hướng dẫn gọi `SemanticMovieRetriever`, `resolve_title(..., release_year=...)` và `score_candidates(...)` cho P09/P10.
  2. **Cập nhật [`docs/06_p06/chapter_p06.tex`](IT4930-Project-Film/docs/06_p06/chapter_p06.tex)**:
     - Cập nhật Bảng Hồ sơ đóng góp chuyên đề P06 và Bảng thống kê Corpus P06 (10.795 phim, 1920–2026, đầy đủ tỷ lệ phủ `genres`, `directors`, `top_cast`, `tagline`, `omdb_plot`, `user_tags`).
     - Bổ sung mục **Làm giàu văn bản cốt truyện đa nguồn (Multi-Source Text Enrichment)** và mục **Đối sánh thực nghiệm với mô hình thưa TF-IDF truyền thống**.
     - Cập nhật Bảng kết quả đánh giá định lượng (`Genre Agreement@10`, `Jaccard@10`, `Collection HitRate@10`, `NDCG@10`, `Intra-List Diversity ILD@10`) giữa **Sentence-BERT (Enriched)**, **Sentence-BERT (Plot-Only)**, **TF-IDF Baseline** và **Random Baseline**.
     - Bổ sung Bảng kết quả truy vấn thực tế cho 2 kịch bản trọng tâm trong kế hoạch: **Kịch bản 1 — Tìm phim tương đồng với *"Inception (2010)"*** và **Kịch bản 2 — Tìm phim tương đồng với *"Interstellar (2014)"***.
     - Nhúng 3 biểu đồ 300 DPI (`\includegraphics`) vào chương báo cáo thay cho hình vẽ ASCII thô.
  3. **Cập nhật Mục 7 của [`README.md`](IT4930-Project-Film/README.md) gốc**:
     - Đồng bộ số liệu 10.795 phim (1920–2026) và ví dụ truy vấn mẫu *Inception* / *Interstellar*.
- **Tiêu chí nghiệm thu (Verification):**
  - Biên dịch `xelatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex` thành công (0 lỗi cú pháp, 0 lỗi `Overfull \hbox` ở chương P06) và toàn bộ test suite đạt 100% pass.

---

## 4. BẢNG TỔNG HỢP LỘ TRÌNH THỰC THI NHANH

| Thứ tự | Mã Commit (Chuẩn Conventional Commits) | Tệp tác động chính | Lệnh kiểm tra nhanh (Verification Command) |
|:---:|:---|:---|:---|
| **1** | `feat(p06): lam giau corpus 10795 phim (1920-2026) voi omdb plot, dao dien, dien vien va tags` | `src/06_semantic_search/config.py`, `src/06_semantic_search/corpus.py` | `python -c "import importlib; c = importlib.import_module('src.06_semantic_search.corpus'); df = c.load_corpus(); print(c.corpus_stats(df))"` |
| **2** | `feat(p06): chuan hoa api SemanticMovieRetriever, ho tro loc nam phat hanh va cham diem ung vien cho p09` | `src/06_semantic_search/index.py`, `src/06_semantic_search/search.py`, `src/06_semantic_search/__init__.py` | `python -m pytest tests/test_06_semantic_search/test_index.py tests/test_06_semantic_search/test_search.py -q` |
| **3** | `feat(p06): bo sung baseline tfidf va module danh gia thuc nghiem (agreement, jaccard, collection hitrate, diversity)` | `src/06_semantic_search/evaluation.py` | `python -c "import importlib; importlib.import_module('src.06_semantic_search.evaluation')"` |
| **4** | `feat(p06): bo sung module truc quan hoa khong gian nhung 2d va bieu do danh gia 300 dpi, cap nhat pipeline run.py` | `src/06_semantic_search/visualize.py`, `src/06_semantic_search/run.py` | `python -m src.06_semantic_search.run --rebuild` |
| **5** | `test(p06): xoa hardcode nam 2026 va mo rong unit test cho corpus da nguon, tfidf baseline va api p09` | `tests/test_06_semantic_search/test_*.py` | `python -m pytest tests/test_06_semantic_search -v` |
| **6** | `docs(p06): cap nhat readme ban giao, pham vi corpus va chuong bao cao latex voi ket qua 10795 phim va hinh 300 dpi` | `docs/06_p06/README.md`, `docs/06_p06/01_corpus_scope.md`, `docs/06_p06/chapter_p06.tex`, `README.md` | `python -m pytest -q` |
