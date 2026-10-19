# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — Mảng P05

> **Chuyên đề:** Movie Tag Semantics, User Sentiment & Awards Mining<br>
> **Phụ trách:** Hồ Đoàn Bảo Châu (MSSV: 202400032)<br>
> **Trạng thái:** ✅ Sẵn sàng bàn giao gói `p05-release-01` cho P09/P10; chưa xác nhận tích hợp vào ứng dụng của bên nhận.

P05 gồm ba study độc lập: **semantic** tìm chủ đề từ tags theo phim, **sentiment** phân loại sắc thái tag và **prestige** tính CPI từ bằng chứng giải thưởng. Ablation A1–A3 khảo sát các thành phần của semantic.

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

[Tải gói P05 release-01](../../deliveries/p05/p05-release-01-team.zip): **19.365.865 bytes**, tương đương **19,37 MB / 18,47 MiB**. Hướng dẫn giải nén, kiểm tra inventory và phạm vi sử dụng tại [README delivery](../../deliveries/p05/README.md).

SHA-256 ZIP: `8673b6cd16ee826d6b21a2946cd0c188590e2461543a8a29ae1bf5469a617537`.

Các đường dẫn bên trong gói dưới đây tính từ `p05-release-01/` sau giải nén. Số lượng mô tả **riêng release-01**, không phải số lượng cố định cho các lần chạy sau.

| Sản phẩm | Đường dẫn trong gói | Quy mô release-01 / bên nhận |
| --- | --- | --- |
| Embeddings phim và thứ tự dòng | `semantic/movie_embeddings.npy`, `semantic/embedding_order.parquet` | 5.000 × 384, float32, L2-normalized; P09 |
| Corpus theo phim | `semantic/movie_documents.parquet` | 5.000 document từ canonical tags; P09/P10 |
| Topics và assignments | `semantic/{bertopic,lda,nmf}_topics.csv`, `semantic/{bertopic,lda,nmf}_assignments.parquet` | Seed tham chiếu 42; BERTopic 34 topics, LDA/NMF K=25; P09/P10 |
| Chỉ số uy tín giải thưởng CPI | `prestige/movie_prestige.parquet` | 2.594 record OMDb: 444 có điểm, 2.150 thiếu evidence; P09/P10 |
| Tags chuẩn hóa và liên kết phim–tag | `tags/` | 129.041 canonical keys, variants/policy; 100.281 movie–tag pairs của corpus 5.000 phim; P09/P10 |
| Sentiment đã review và dự đoán kiểm thử | `sentiment/reviewed_tag_labels.csv`, `sentiment/test_predictions.csv` | 480 tag đã review; 2.880 dòng predictions theo dataset/seed/model; P09/P10 |
| Metrics và hình minh họa | `metrics/`, `figures/` | Semantic, ablation, sentiment và prestige; 13 cặp PNG/PDF; P10 |
| Schema, audit và provenance | `schema.json`, `manifest.json`, `audits/`, `provenance/` | Kiểu dữ liệu, null counts, source/config và hash của đầu ra |

Gói bàn giao chứa dữ liệu đã tính, không kèm model checkpoints hoặc encoder weights. Checkpoints và kết quả đầy đủ được runner lưu trong `src/05_nlp_movie_absa/outputs/` ở máy chạy; thư mục này bị Git bỏ qua. Không cần có outputs hoặc Bronze để đọc gói bàn giao.

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

### 2.1. Chuẩn bị và giải nén

Chạy từ **repository root**. Nếu chỉ đọc kết quả, cài `numpy`, `pandas`, `pyarrow`:

```bash
python -m pip install numpy pandas pyarrow
```

Giải nén vào thư mục mới sau khi kiểm checksum:

```python
from pathlib import Path
import hashlib
import zipfile

archive = Path('deliveries/p05/p05-release-01-team.zip')
expected = '8673b6cd16ee826d6b21a2946cd0c188590e2461543a8a29ae1bf5469a617537'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected

destination = Path('src/05_nlp_movie_absa/outputs/team-release-01')
if destination.exists():
    raise FileExistsError('Dùng thư mục đích mới; không giải nén đè.')
with zipfile.ZipFile(archive) as bundle:
    bundle.extractall(destination)
```

### 2.2. Nạp embeddings và CPI cho P09/P10

Chạy sau bước giải nén; không cần tải encoder hoặc huấn luyện lại:

```python
from pathlib import Path
import numpy as np
import pandas as pd

bundle = Path('src/05_nlp_movie_absa/outputs/team-release-01/p05-release-01')
order = pd.read_parquet(bundle / 'semantic/embedding_order.parquet')
embeddings = np.load(bundle / 'semantic/movie_embeddings.npy', allow_pickle=False)
assert len(order) == len(embeddings)
assert np.array_equal(order.embedding_row.to_numpy(), np.arange(len(embeddings)))

# ID của vector đầu tiên là MovieLens ID, không phải TMDB ID.
movielens_id = int(order.iloc[0].document_id)
movie_vector = embeddings[int(order.iloc[0].embedding_row)]

cpi = pd.read_parquet(bundle / 'prestige/movie_prestige.parquet')
cpi = cpi[['tmdb_id', 'imdb_id', 'movie_key', 'prestige_index',
           'has_award_evidence', 'score_status', 'oscar_source_conflict']]
print('Embeddings:', embeddings.shape, '| CPI records:', len(cpi))
print(cpi.head())  # Giữ nguyên CPI thiếu; không fillna(0) hoặc fillna(10).
```

P09 dùng embeddings theo `document_id` MovieLens; khi catalog dùng TMDB/IMDb, cần bảng links đã kiểm tra. Với catalog có `tmdb_id` duy nhất, có thể nối CPI bằng `catalog.merge(cpi, on='tmdb_id', how='left', validate='one_to_one')`. Không nối trực tiếp MovieLens ID với TMDB ID. P10 có thể đọc các bảng này và dùng PNG trong `figures/` để hiển thị.

### 2.3. Chạy lại pipeline khi nguồn thay đổi

Chuẩn bị Bronze của nhóm và các file sentiment được phân phối riêng vào `data/p05_sentiment_annotation/` (Git chỉ giữ `.gitkeep`). Tên file/schema đầu vào và lệnh ablation xem [STUDIES.md](STUDIES.md) và [SEMANTIC_ABLATIONS.md](SEMANTIC_ABLATIONS.md).

```bash
python -m pip install -r requirements-p05-bertopic.in
python src/05_nlp_movie_absa/run_baseline.py --check-inputs
python src/05_nlp_movie_absa/run_baseline.py \
  --studies semantic sentiment prestige \
  --outputs-root src/05_nlp_movie_absa/outputs/runs/example
python -m pytest tests/test_05_nlp_movie_absa
```

Dùng output root mới hoặc các thư mục study đích rỗng. Encoder mặc định là `sentence-transformers/all-MiniLM-L6-v2`; lần đầu cần truy cập model hoặc truyền `--embedding-model` trỏ thư mục model local. Pipeline cập nhật metrics/figures cho run mới; ZIP bàn giao cũ không tự cập nhật.

## 3. Quy Cách Lược Đồ & Ràng Buộc Dữ Liệu (Data Contract & Notes)

| Đầu ra / trường | Kiểu / khóa | Ràng buộc sử dụng |
| --- | --- | --- |
| `embedding_order.document_id` | int64, MovieLens movie ID duy nhất | Khóa phim semantic; không tương đương TMDB/IMDb |
| `embedding_order.embedding_row` | int64, chỉ số dòng từ 0 | Dòng i ánh xạ tới `embeddings[i]`; không sort lại order rồi ghép vector theo vị trí mới |
| `movie_embeddings.npy` | float32, N × 384 | Frozen MiniLM, L2-normalized; model revision/pooling ở `provenance/config.json` |
| Assignments: `document_id`, `topic_id`, `split` | int64, int64, string | Một dòng/phim/model; `topic_id=-1` là chưa gán/noise; topic IDs là categorical riêng theo model/run |
| CPI: `tmdb_id`, `imdb_id`, `movie_key` | int64, string `tt…`, nullable integer | `movie_key` cùng hệ TMDB; kiểm tra uniqueness/cardinality trước join |
| CPI: `prestige_index` | float64, nullable | Heuristic từ evidence; thiếu evidence giữ null, không thay bằng 0, -1 hoặc base 10 |
| CPI: evidence/status/conflict | bool / string | Giữ `has_award_evidence`, `score_status` và `oscar_source_conflict` cùng điểm khi dùng/hiển thị |
| Canonical tags / sentiment | `tag_key` và văn bản tag | Semantic có key ngoại lệ policy; sentiment dùng hard key nền, cần đối chiếu variants trước khi nối |

- **Phạm vi:** embeddings chỉ phủ corpus trong gói. Movie–tag counts đã lọc theo corpus này; dictionary/variants và filter metrics vẫn mô tả toàn snapshot Bronze. Các nguồn semantic và OMDb không mặc định cùng cohort.
- **Sentiment:** nhãn là `negative`, `neutral`, `positive`; chưa xuất sentiment cấp phim hoặc predictions cho toàn canonical dictionary. Predictions kiểm thử không phải gold; cần lọc đủ dataset/seed/model. Curated sample có selection bias, merged sample giao với các tập thành phần.
- **CPI:** null biểu thị thiếu bằng chứng, không chứng minh không có giải. Conflict nguồn vẫn giữ cờ riêng. Nếu cần imputation downstream, xử lý riêng trên train và giữ missing indicator; không sửa CPI gốc.
- **Metrics:** phân biệt primary seed với mean/SD nhiều seed, coherence với accuracy và keyword coverage với assigned coverage. Ablation là protocol nội tại trên mẫu tag cố định; không so trực tiếp với held-out test của comparison chính.
- **Data leakage:** tags/awards có thể xuất hiện sau phát hành hoặc sau tương tác. P09 cần kiểm thời điểm khả dụng và split riêng; split P05 không chứng nhận feature an toàn cho recommender hoặc dự báo tiền phát hành.
- **Dữ liệu động và integrity:** counts/metrics của release-01 không phải hằng số cho nguồn tương lai. Khi nguồn/policy/encoder đổi, tạo run mới và ghi provenance. `COMPLETE` và checksum xác nhận trạng thái/integrity theo phạm vi đã kiểm, không tự chứng nhận nội dung khoa học hoặc tích hợp P09/P10 thành công.

## 4. Tài Liệu Nghiên Cứu Chi Tiết (Deep-Dive References)

| Tài liệu | Nội dung |
| --- | --- |
| [STUDIES.md](STUDIES.md) | Đầu vào, CLI và cách chạy ba study |
| [TAG_FILTER.md](TAG_FILTER.md) | Normalization, chọn đại diện, ngoại lệ và audit |
| [SEMANTIC_STUDY.md](SEMANTIC_STUDY.md) | BERTopic/LDA/NMF, train/test và nhiều seed |
| [SEMANTIC_ABLATIONS.md](SEMANTIC_ABLATIONS.md) | A1–A3: thiết kế, đối chứng và cách chạy |
| [SENTIMENT_PRESTIGE.md](SENTIMENT_PRESTIGE.md) | Phân loại sentiment và tính CPI |
| [METRICS.md](METRICS.md) | Chỉ số đánh giá, study sử dụng và giới hạn |
| [FIGURES.md](FIGURES.md) | Vẽ lại từ đầu ra, tên hình và cách dùng cho báo cáo |
| [OUTPUT_STATUS.md](OUTPUT_STATUS.md) | Output contract, manifest, hash và vòng đời kết quả |
| [INTEGRATION.md](INTEGRATION.md) | Khóa dữ liệu và nối các nguồn khi cần |
| [CODE_MAP.md](CODE_MAP.md) | Cấu trúc mã và trách nhiệm từng module |
| [CHECKLIST.md](CHECKLIST.md) | Chuẩn bị, chạy và nghiệm thu một thí nghiệm |
| [chapter_p05.tex](chapter_p05.tex) | Chương LaTeX mô tả phương pháp và protocol |
| [README delivery](../../deliveries/p05/README.md) | Kiểm hash toàn gói và hướng dẫn sử dụng cho P09/P10 |
