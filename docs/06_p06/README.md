# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — Mảng P06

> **Chuyên đề:** Content-Based Semantic Movie Retrieval (Sentence-BERT Embeddings & Cosine Search)  
> **Phụ trách:** Phạm Đức Mạnh (MSSV: 20235155 — Thành viên 6)  
> **Trạng thái:** ✅ Sẵn sàng bàn giao cho P09 (Two-Stage Hybrid RecSys) & P10 (Streamlit Web Platform).  
> **Bộ kiểm thử tự động:** 53/53 tests PASSED (`pytest tests/test_06_semantic_search`). Thực nghiệm mở rộng (bộ đánh giá có đáp án, ablation, so sánh mô hình, fine-tune): [`02_experiments.md`](02_experiments.md). Đề xuất sửa báo cáo tổng kết cho phần P06: [`03_sua_doi_bao_cao.md`](03_sua_doi_bao_cao.md).  
> **Mốc số liệu:** đo ngày 05/12/2026 trên bản Lakehouse 29/11/2026. Corpus tăng dần khi dữ liệu OMDb được nạp thêm; chạy lại `run --rebuild` để cập nhật.

---

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

| Sản phẩm | Đường dẫn | Quy mô & Ghi chú |
|---|---|---|
| **Corpus Builder** | `src/06_semantic_search/corpus.py` | Lọc và ghép văn bản làm giàu đa nguồn (**10.885 phim**, 1920–2026) |
| **Sentence-BERT Encoder** | `src/06_semantic_search/embedder.py` | Bọc mô hình `all-MiniLM-L6-v2`, chuẩn hóa L2, vector 384 chiều |
| **Chỉ mục Tương đồng Cosine** | `src/06_semantic_search/index.py` | Tích ma trận $E\hat{\mathbf{q}}$, Top-$K$ chọn lọc, lọc thể loại & năm |
| **API Truy hồi Phim** | `src/06_semantic_search/search.py` | Lớp `SemanticMovieRetriever` (alias `SemanticSearchEngine`) cho P09/P10 |
| **Module Đối sánh Thực nghiệm** | `src/06_semantic_search/evaluation.py` | Đánh giá đối chứng với `TF-IDF Baseline` & `Random` trên 500 phim |
| **Module Trực quan hóa 300 DPI** | `src/06_semantic_search/visualize.py` | Xuất 3 cặp biểu đồ PNG 300 DPI + PDF vào `docs/06_p06/figures/` |
| **Pipeline Tự hành Toàn diện** | `src/06_semantic_search/run.py` | 1-Click build index, evaluate, plot figures & demo kịch bản |
| **Bộ Kiểm thử Tự động** | `tests/test_06_semantic_search/` | 53 ca kiểm thử bao phủ toàn bộ chức năng, không phụ thuộc cứng vào GPU |
| **Chỉ số Đánh giá JSON** | `src/06_semantic_search/artifacts/evaluation_metrics.json` | Tự động sinh bởi pipeline: Agreement, Jaccard, HitRate, Latency |
| **Tài liệu Phân tích Corpus** | `docs/06_p06/01_corpus_scope.md` | Phạm vi 10.885 phim (dữ liệu 29/11), độ phủ các trường và giải pháp phân giải 284 tựa trùng tên |
| **Thực nghiệm mở rộng** | `docs/06_p06/02_experiments.md` | Bộ đánh giá có đáp án, ablation văn bản, so sánh 5 mô hình, fine-tune |
| **Đề xuất sửa báo cáo** | `docs/06_p06/03_sua_doi_bao_cao.md` | LaTeX thay thế cho mục 1.2 và chương P06, danh sách chỗ cần sửa ngoài báo cáo |
| **Bản thảo chương cũ** | `docs/06_p06/chapter_p06.tex` | Bản thảo theo dữ liệu 28/10, **không** được `BaoCao_TongKet_IT4930.tex` nạp; chỉ giữ để tham khảo |

### Các tệp Artifacts sinh bởi `SemanticIndex.save()` (nằm trong `artifacts/`, đã gitignore):

| Tệp artifact | Quy mô bản ghi | Dung lượng | Nội dung |
|---|---|---|---|
| `movie_corpus.parquet` | 10.885 dòng × 18 cột | ~8.2 MB | Siêu dữ liệu phim + cột `text` đã ghép làm giàu đa nguồn |
| `movie_embeddings.npy` | 10.885 × 384 (`float32`) | ~16.7 MB | Ma trận vector nhúng đã chuẩn hóa chuẩn L2 |
| `index_meta.json` | JSON format | ~0.6 KB | Tên mô hình, số chiều, tổng số phim, thống kê phân phối |

---

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

### 2.1. Yêu cầu môi trường & Cài đặt
Chạy từ thư mục gốc repository:
```powershell
# Cài đặt PyTorch CPU và thư viện
py -3.12 -m pip install torch --index-url https://download.pytorch.org/whl/cpu
py -3.12 -m pip install -r requirements.txt
```

### 2.2. Khởi tạo/Cập nhật toàn bộ Pipeline (1-Click)
```powershell
py -3.12 -m src.06_semantic_search.run --rebuild
```
Lệnh này tự động:
1. Đọc Lakehouse Gold & Silver, trích xuất 10.885 phim và mã hóa bằng Sentence-BERT.
2. Lưu 3 tệp artifact vào `src/06_semantic_search/artifacts/`.
3. Chạy thực nghiệm đối sánh với TF-IDF baseline và ghi `evaluation_metrics.json`.
4. Xuất 3 bộ biểu đồ PNG 300 DPI và vector PDF vào `docs/06_p06/figures/`.
5. In kết quả demo cho 4 truy vấn ngôn ngữ tự nhiên và 2 kịch bản kinh điển (*Inception*, *Interstellar*).

### 2.3. Chạy kiểm thử tự động
```powershell
py -3.12 -m pytest tests/test_06_semantic_search -v
```
Kỳ vọng: **36 passed** trong khoảng 10–20 giây.

### 2.4. Tìm phim theo mô tả ngôn ngữ tự do (Dành cho P10 Streamlit)
```python
from importlib import import_module

SemanticMovieRetriever = import_module(
    "src.06_semantic_search"
).SemanticMovieRetriever

retriever = SemanticMovieRetriever.load()

# Truy vấn ngôn ngữ tự do
results = retriever.search_text(
    "a complex psychological thriller with memory loss and mind games",
    top_k=20,
)
print(results[["rank", "movie_key", "title", "release_year", "genres", "score"]])
```

### 2.5. Tìm phim tương tự phim gốc (Hỗ trợ phân giải năm phát hành)
```python
# Phân giải chính xác bản phim kinh điển 2010
results = retriever.search_similar_to_movie(title="Inception", release_year=2010, top_k=10)

# Hoặc dùng cú pháp có năm trong ngoặc đơn
results_arrival = retriever.search_similar_to_movie(title="Arrival (2016)", top_k=10)
```
Kết quả trả về tự động loại trừ phim gốc khỏi danh sách ứng viên (`exclude_movie_key`).

### 2.6. Chấm điểm ứng viên cho Phân hệ Gợi ý Lai ghép (Dành riêng cho P09)
P09 có thể truyền một tập ứng viên rút trích sơ bộ (`candidate_movie_keys`) để nhận trực tiếp vector điểm Cosine Similarity phục vụ phối hợp điểm SVD (P07) và giải thích TreeSHAP:
```python
query_vec = retriever.embedder.encode_query("mind bending sci-fi about dreams and reality")
candidate_keys = [27205, 11324, 77, 1124, 603] # Inception, Shutter Island, Memento, The Prestige, The Matrix

scores_df = retriever.index.score_candidates(query_vec, candidate_keys)
print(scores_df) # Trả về DataFrame gồm [movie_key, score] sắp xếp giảm dần
```

---

## 3. Quy Cách Lược Đồ & Ràng Buộc Dữ Liệu (Data Contract & Notes)

- **Quy mô danh mục:** **10.885 tác phẩm (1920–2026)**. Đọc trực tiếp từ `data/03_gold/` và `data/02_silver/` thông qua `read_parquet(...)` hoặc kết nối CSDL `movie_lakehouse.duckdb` chế độ `read_only=True`.
- **Định danh chính:** Luôn sử dụng `movie_key` (`BIGINT`) làm khóa chính kết nối với các mảng khác. Có 284 tựa phim trùng tên trong lịch sử điện ảnh; khi gọi theo `title`, nên kết hợp `release_year`.
- **Cấu trúc trường kết quả:** Kết quả trả về luôn đảm bảo đủ 7 cột chuẩn: `rank, movie_key, title, release_year, genres, score, overview`. Cột `overview` được cắt ngắn tối đa 160 ký tự cho nhẹ payload hiển thị giao diện Web.
- **Ý nghĩa chỉ số `score`:** Là độ tương đồng Cosine Similarity trong đoạn $[-1.0, 1.0]$. Do đặc thù vector văn bản dày, điểm số giữa 2 phim ngẫu nhiên dao động trung bình $\approx 0,24$; điểm các ứng viên tương đồng thực thụ thường $\ge 0,45$. Không coi đây là xác suất.
- **Tính chuẩn hóa L2:** Vector trong `movie_embeddings.npy` đã được chuẩn hóa $\|v\|_2 = 1.0$. Phép tính tương đồng quy về tích vô hướng $E \hat{\mathbf{q}}$. Khi thay đổi mô hình mã hóa, bắt buộc phải duy trì tham số `normalize_embeddings=True`.
- **Độc lập bộ nhớ:** Kích thước ma trận nhúng chỉ $\approx 16.7$ MB RAM, cho phép thực thi phép nhân ma trận toàn phần chỉ trong khoảng 1 ms trên CPU thông thường mà không cần thư viện tìm kiếm lân cận xấp xỉ cồng kềnh (FAISS/ANN).

---

## 4. Tài Liệu Nghiên Cứu Chi Tiết (Deep-Dive References)

- `src/06_semantic_search/config.py`: Định nghĩa các hằng số, đường dẫn Parquet và cấu hình mô hình.
- `src/06_semantic_search/corpus.py`: Logic trích xuất SQL hợp nhất 5 nguồn và hàm tạo văn bản `compose_text`.
- `src/06_semantic_search/embedder.py`: Lớp bọc mô hình Sentence-BERT và kiểm tra số chiều.
- `src/06_semantic_search/index.py`: Cài đặt `SemanticIndex`, tính tích ma trận, lưu/nạp artifacts.
- `src/06_semantic_search/search.py`: Giao diện truy vấn `SemanticMovieRetriever` cho P09/P10.
- `src/06_semantic_search/evaluation.py`: Thuật toán baseline TF-IDF và hệ thống thước đo định lượng.
- `src/06_semantic_search/visualize.py`: Mã nguồn vẽ và xuất biểu đồ học thuật PNG (300 DPI) + PDF.
- `docs/06_p06/01_corpus_scope.md`: Nghiên cứu chuyên sâu về phân bố phân mảnh và kỹ thuật làm giàu văn bản.
- `src/06_semantic_search/experiments.py`, `finetune.py`, `freetext_queries.py`: Bộ thực nghiệm (3 bài có đáp án, ablation, so sánh mô hình, fine-tune).
- `docs/06_p06/02_experiments.md`: Phương pháp, kết quả và đề xuất của các thực nghiệm.
- `docs/06_p06/03_sua_doi_bao_cao.md`: Đề xuất sửa báo cáo tổng kết cho phần P06 và các tài liệu liên quan.
- `docs/06_p06/chapter_p06.tex`: Bản thảo chương cũ (dữ liệu 28/10), không được báo cáo tổng kết nạp; số liệu hiện hành nằm trong chương P06 của `BaoCao_TongKet_IT4930.tex`.
