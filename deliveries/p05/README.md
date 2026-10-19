# P05 release-01 — Bàn giao cho P09 và P10

[Tải bundle ZIP](p05-release-01-team.zip): **19.365.865 bytes**, khoảng **18,5 MiB**. Gói chứa kết quả đã tính; bên nhận không cần chạy lại P05 hoặc có Bronze/outputs gốc.

- SHA-256 ZIP: `8673b6cd16ee826d6b21a2946cd0c188590e2461543a8a29ae1bf5469a617537`.
- Thư mục sau giải nén: `p05-release-01/`.
- Hướng dẫn chi tiết nằm trong `p05-release-01/README.md`; schema ở `schema.json`, inventory và hashes ở `manifest.json`, cấu hình/nguồn ở `provenance/`.

## Giải nén và kiểm tra

Chạy từ repository root bằng Python, không cần dependencies để kiểm tra ZIP và hashes. Dùng thư mục đích mới:

```python
from pathlib import Path
import hashlib
import json
import zipfile

archive = Path('deliveries/p05/p05-release-01-team.zip')
expected = '8673b6cd16ee826d6b21a2946cd0c188590e2461543a8a29ae1bf5469a617537'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == expected

destination = Path('src/05_nlp_movie_absa/outputs/imported_release_01')
if destination.exists():
    raise FileExistsError('Chọn thư mục đích mới, không giải nén đè.')
with zipfile.ZipFile(archive) as bundle:
    assert bundle.testzip() is None
    bundle.extractall(destination)

root = destination / 'p05-release-01'
manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
assert manifest['status'] == 'COMPLETE'
for name, entry in manifest['files'].items():
    path = root / name
    assert path.stat().st_size == entry['bytes']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
print('Bundle integrity: PASS')
```

Đọc Parquet bằng `pandas` và `pyarrow`, embeddings bằng `numpy`. CSV/JSON và figures có thể dùng trực tiếp. Gói không kèm checkpoints hoặc encoder weights để suy luận cho phim mới.

## File dành cho từng phần

Các đường dẫn dưới đây tính từ `p05-release-01/` sau giải nén.

| Bên nhận | File/thư mục | Cách sử dụng |
| --- | --- | --- |
| P09 | `semantic/movie_embeddings.npy`, `semantic/embedding_order.parquet` | Embeddings float32 **5.000 × 384**, L2-normalized; nối dòng vector bằng `embedding_row` |
| P09 | `semantic/movie_documents.parquet`, `semantic/*_assignments.parquet`, `semantic/*_topics.csv` | Corpus, topic ID và keywords của BERTopic/LDA/NMF, primary seed 42 |
| P09/P10 | `prestige/movie_prestige.parquet` | CPI và evidence/status của **2.594** record OMDb, khóa TMDB/IMDb |
| P09/P10 | `tags/` | Canonical tags, variants, policy và **100.281** movie–tag pairs của corpus 5.000 phim |
| P09/P10 | `sentiment/` | **480** tag đã review, predictions đánh giá và annotation provenance |
| P10 | `figures/` | **13 cặp PNG/PDF** của semantic, sentiment, prestige và ablation |
| P10 | `metrics/` | Metrics từng study, tổng hợp nhiều seed và ablation A1–A3 |
| P09/P10 | `audits/`, `schema.json`, `provenance/` | Đối soát nguồn, grain/schema, phiên bản và lineage |

## Khóa nối và cách diễn giải

- Semantic dùng `document_id` là **MovieLens movie ID**. Prestige dùng `tmdb_id`, `imdb_id`; `movie_key` cùng hệ TMDB. Khi nối khác hệ ID, dùng bảng links đã kiểm tra; không đổi tên ID hoặc chỉ đối chiếu tên phim để giả làm mapping. Hai study không mặc định cùng cohort.
- Giữ thứ tự `embedding_order.parquet`: dòng i của ma trận ứng với `embedding_row=i`. Topic ID là categorical trong từng model/run; `-1` là chưa gán/noise. BERTopic có 34 topics tự nhiên; LDA/NMF cấu hình K=25.
- CPI có **444** điểm và **2.150 null do thiếu evidence**. Hiển thị null là “Thiếu bằng chứng giải thưởng”; không điền 0 hoặc 10. Giữ các cờ evidence/conflict khi hiển thị hoặc dùng làm feature. CPI là heuristic, chưa phải gold ranking nghệ thuật.
- Sentiment chưa có dự đoán toàn bộ dictionary hoặc feature cấp phim. Predictions là dữ liệu đánh giá, không phải gold. Semantic có key ngoại lệ policy, sentiment dùng hard key nền; cần đối chiếu variants trước khi nối tag keys.
- Figures/metrics là kết quả snapshot này. Curated sentiment có selection bias; merged là hợp hai tập, không phải test độc lập. Coherence/noise không phải accuracy. Ablation pilot không đại diện toàn Bronze.

## Phạm vi xác nhận

Bundle đã được kiểm tra source inventory hashes, CRC ZIP, hashes sau giải nén, tính duy nhất của khóa, thứ tự/kích thước embeddings và CPI null. Manifest bàn giao được tạo riêng cho tập file đã chọn; nguồn và provenance được ghi trong gói.

Chưa xác nhận tích hợp thực tế vào P09/P10. Các feature là snapshot mô tả hồi cứu; P09 cần kiểm tra availability/cutoff và leakage theo protocol recommender riêng. Split P05 không thay thế split của P09. Khi dữ liệu thay đổi, tạo delivery phiên bản mới.
