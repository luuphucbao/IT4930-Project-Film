# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — P06

> **Chuyên đề:** Content-Based Semantic Movie Retrieval (Sentence-BERT)
> **Phụ trách:** Phạm Đức Mạnh (MSSV: 20235155)
> **Trạng thái:** ✅ Đã kiểm thử tự động (28/28 pytest passed) và chạy được demo.
> Corpus hiện chỉ phủ phim TMDB 2026 — đọc kỹ Mục 3 trước khi tích hợp vào P09.

---

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

| Sản phẩm | Đường dẫn | Chức năng / ghi chú |
|---|---|---|
| Corpus builder | `src/06_semantic_search/corpus.py` | Lọc `dim_movie`, ghép `title + genres + tagline + overview` |
| Encoder | `src/06_semantic_search/embedder.py` | Bọc `all-MiniLM-L6-v2`, chuẩn hóa L2, lazy-import torch |
| Chỉ mục | `src/06_semantic_search/index.py` | Ma trận cosine, Top-K, lưu/đọc artifact |
| API tiêu thụ | `src/06_semantic_search/search.py` | `SemanticSearchEngine` cho P09/P10 |
| CLI demo | `src/06_semantic_search/run.py` | Demo mặc định, `--query`, `--like`, `--top-k`, `--rebuild` |
| Bộ kiểm thử | `tests/test_06_semantic_search/` | 28 test; 21 test chạy được khi chưa cài torch |
| Phạm vi corpus | `docs/06_p06/01_corpus_scope.md` | Số liệu đo được + 3 phương án mở rộng |
| Artifact chỉ mục | `src/06_semantic_search/artifacts/` | **Bị gitignore** — xem Mục 2.3 để sinh lại |

Artifact gồm 3 file do `SemanticIndex.save()` ghi ra:

| File | Nội dung |
|---|---|
| `movie_corpus.parquet` | 7.758 dòng metadata + cột `text` đã nhúng (~3,5 MB) |
| `movie_embeddings.npy` | Ma trận `float32` 7.758 × 384, đã chuẩn hóa L2 (~12 MB) |
| `index_meta.json` | Tên model, số chiều, số phim, thống kê corpus (~0,4 KB) |

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

### 2.1. Yêu cầu môi trường

- Python 3.10–3.12.
- `data/03_gold/dim_movie.parquet`, `bridge_movie_genre.parquet`, `dim_genre.parquet`
  phải có trong workspace.
- Lần chạy đầu cần mạng để tải model (~90MB) từ Hugging Face.
- Chỉ cần CPU; không cần GPU.

### 2.2. Cài đặt môi trường

Chạy từ thư mục gốc repository:

```powershell
# torch bản CPU trước, tránh tải nhầm wheel CUDA ~2.5GB
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2.3. Sinh chỉ mục (bắt buộc một lần)

`src/06_semantic_search/artifacts/` không được commit lên Git, nên sau khi clone
hoặc pull phải tự sinh lại:

```powershell
.\.venv\Scripts\python.exe -m src.06_semantic_search.run --rebuild
```

Lệnh này đọc Gold, nhúng 7.758 phim rồi ghi 3 file artifact. Các lần sau chỉ cần
`.run` (không có `--rebuild`) là đọc lại chỉ mục đã lưu, không encode lại.

### 2.4. Chạy kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_06_semantic_search -q
```

Kỳ vọng **28 passed**. Nhóm test dùng stub embedder nên không phụ thuộc torch cho
21/28 test; 7 test còn lại cần Gold thật trong `data/03_gold/`.

### 2.5. Tìm phim theo mô tả tự do

```python
from importlib import import_module

SemanticSearchEngine = import_module(
    "src.06_semantic_search.search"
).SemanticSearchEngine

engine = SemanticSearchEngine.load()          # đọc artifact đã lưu

results = engine.search_text(
    "a psychological thriller where memory and identity start to unravel",
    top_k=20,
)
print(results[["rank", "movie_key", "title", "score"]])
```

Nếu chưa có artifact, dùng `SemanticSearchEngine.build()` để vừa nhúng vừa lưu.
`load()` sẽ báo lỗi rõ ràng nếu thiếu file.

### 2.6. Tìm phim tương tự một phim gốc

```python
results = engine.search_similar_to_movie(title="Hoppers", top_k=20)
```

`search_similar_to_movie` tự loại phim gốc khỏi kết quả. Nếu tự truyền vector vào
`index.search(...)`, phải đặt `exclude_movie_key=<movie_key>` — nếu không phim gốc
sẽ xuất hiện ở hạng 1 với `score` xấp xỉ 1.0.

### 2.7. Truy vấn nâng cao

```python
seed_key, seed_vector = engine.seed_vector(movie_key=12345)

# Chỉ lấy ứng viên đủ mạnh
engine.index.search(seed_vector, top_k=50, exclude_movie_key=seed_key, min_score=0.45)
```

Kết quả luôn có đủ 7 cột theo thứ tự:
`rank, movie_key, title, release_year, genres, score, overview`.
Cột `overview` bị cắt còn 160 ký tự cho nhẹ payload hiển thị.

## 3. Quy Cách Lược Đồ & Ràng Buộc Dữ Liệu (Data Contract & Notes)

- **Nguồn:** `dim_movie` lọc `catalog_source = 'tmdb_2026'` và
  `length(trim(overview)) >= 30`. Đọc thẳng Parquet qua `read_parquet(...)`.
- **Không truy vấn `data/movie_lakehouse.duckdb`.** Bản trong workspace hiện tại
  (snapshot 2026-09-26) có 28 VIEW trỏ path tuyệt đối ổ `D:` của máy upstream, nên
  mọi truy vấn qua file này đều lỗi trên máy khác.
- **`movie_key` là định danh chính, không phải `title`.** Có 160 tựa phim bị trùng
  trong corpus. `resolve_title` khớp chính xác trước, rồi mới khớp chuỗi con, và
  trả về dòng đầu tiên — không đảm bảo duy nhất.
- **`score` là Cosine Similarity** trong khoảng [-1, 1], thực tế 0.0–0.8 với corpus
  này. Không phải xác suất; đừng đặt ngưỡng hiển thị mà chưa đo phân bố.
- **Vector đã chuẩn hóa L2**, nên `score = embeddings @ query_vector` chính là cosine.
  Nếu thay model, phải giữ `normalize_embeddings=True`, nếu không điểm sẽ sai.
- **Số chiều cố định 384.** `embedder.py` raise `ValueError` nếu model trả về số
  chiều khác, để không âm thầm ghi đè chỉ mục cũ.
- **Phạm vi corpus là 7.758 phim TMDB 2026**, không phải 96.187. 87.423 dòng
  `movielens_archive` có `overview` và `tagline` NULL 100%. Hệ quả: không truy hồi
  được phim trước 2026.
- **Chỉ mục phải khớp model.** `index_meta.json` ghi `model_name`; nạp chỉ mục được
  nhúng bằng model khác sẽ cho điểm vô nghĩa mà không báo lỗi.

## 4. Tài Liệu Nghiên Cứu Chi Tiết (Deep-Dive References)

- `src/06_semantic_search/config.py`: đường dẫn, phạm vi corpus, tên model.
- `src/06_semantic_search/corpus.py`: câu SQL và `compose_text` ghép văn bản nhúng.
- `src/06_semantic_search/embedder.py`: bọc Sentence-BERT và kiểm tra số chiều.
- `src/06_semantic_search/index.py`: `SemanticIndex.search`, lưu/đọc artifact.
- `src/06_semantic_search/search.py`: facade `SemanticSearchEngine` cho P09/P10.
- `tests/test_06_semantic_search/`: bộ kiểm thử corpus, index và API.
- `docs/06_p06/01_corpus_scope.md`: số liệu đo được và 3 phương án mở rộng corpus.
