# Semantic study — BERTopic, LDA và NMF

## Đơn vị dữ liệu và protocol

Một document là chuỗi **unique canonical tags của một phim**; `document_id` là MovieLens movie ID. Tag filter xử lý toàn bộ nguồn trước bước lấy mẫu phim. `--max-documents` giới hạn tổng số movie documents trước khi chia train/test; `0` dùng tất cả phim khả dụng. Số document thực tế phụ thuộc nguồn và giới hạn.

Ba mô hình dùng chung corpus, split và coherence reference. Vocabulary của LDA/NMF chỉ fit train; NMF còn fit IDF trên train. BERTopic fit UMAP/HDBSCAN và c-TF-IDF trên train. Test chỉ được transform/gán topic và đánh giá theo protocol.

Dictionary tag dùng user support của toàn snapshot trước split; scope này không tự biến topic model thành mô hình transductive. Kết quả đánh giá mô hình dưới dictionary chung. Nếu muốn đo toàn pipeline trên dữ liệu tương lai chưa tham gia chọn dictionary, cần thiết kế split trước dictionary riêng và công bố protocol đó.

## Chạy comparison

```bash
python src/05_nlp_movie_absa/run_baseline.py --studies semantic \
  --bronze-dir data/01_bronze --models bertopic lda nmf \
  --n-topics 25 --max-documents 5000 --test-fraction 0.2 \
  --outputs-root src/05_nlp_movie_absa/outputs/runs/semantic_example
```

Các con số trong lệnh là cấu hình ví dụ, không phải điều kiện về số dòng dữ liệu hoặc số topic đo được. Dùng `--models lda`, `--models nmf` hoặc tập con khác để chọn phương pháp. Đầu ra ở `<outputs-root>/semantic_study/`.

## Thuật toán

| Mô hình | Đầu vào và cách học | Số topics |
| --- | --- | --- |
| LDA | Word counts; batch variational inference | `--n-topics`, mặc định 25 |
| NMF | TF-IDF; coordinate descent, Frobenius loss, khởi tạo `nndsvdar` | `--n-topics`, mặc định 25 |
| BERTopic | Frozen MiniLM embeddings → UMAP → HDBSCAN → c-TF-IDF sqrt | Số cụm non-noise do HDBSCAN tìm được; `nr_topics=None`, không reduction về K cố định |

Encoder xử lý toàn bộ token chunks của document dài, mean pooling có trọng số số token rồi chuẩn hóa L2. Embedding frozen không được fine-tune theo nhãn topic. Tag/phim không được gán topic giữ nhãn `-1`; BERTopic noise và vector rỗng/không kích hoạt của LDA/NMF có nguyên nhân khác nhau.

## Tham số chính

| Tham số | Mặc định | Ý nghĩa |
| --- | ---: | --- |
| `--max-documents` | 5000 | Giới hạn số phim; 0 là tất cả |
| `--test-fraction` | 0.2 | Tỷ lệ test |
| `--corpus-seed` | 42 | Lấy mẫu phim, split và coherence reference |
| `--seed` | 42 | Seed mô hình; seed tham chiếu khi thuộc danh sách nhiều seed |
| `--coherence-documents` | 1000 | Tối đa reference documents lấy từ test |
| `--min-df` | 3 | Ngưỡng tần suất document cho vocabulary LDA/NMF |
| `--lda-iterations` | 15 | Số vòng LDA |
| `--nmf-iterations` | 300 | Tối đa vòng NMF |
| `--min-cluster-size` | 30 | Kích thước cụm HDBSCAN tối thiểu |
| `--min-samples` | 5 | Mức bảo thủ mật độ HDBSCAN |
| `--cluster-selection-method` | `eom` | Cách chọn cụm: `eom` hoặc `leaf` |
| `--n-neighbors` | 15 | Lân cận UMAP; giá trị thực có thể bị chặn bởi kích thước train |
| `--umap-components` | 5 | Số chiều UMAP dùng clustering |
| `--umap-min-dist` | 0.0 | Khoảng cách tối thiểu UMAP |

UMAP dùng cosine; HDBSCAN dùng Euclidean trên projection. Thay tham số có thể làm K/noise thay đổi; không có đảm bảo K đơn điệu theo từng tham số. LDA/NMF cần đủ documents/từ hoạt động cho K yêu cầu, không âm thầm giảm K.

## Nhiều seed, cùng dữ liệu

```bash
python src/05_nlp_movie_absa/run_baseline.py --studies semantic \
  --semantic-seeds 11 42 73 --corpus-seed 42 \
  --outputs-root src/05_nlp_movie_absa/outputs/runs/semantic_seeds_example
```

Cần ít nhất hai seed khác nhau. Corpus/split/reference/vocabulary được giữ nguyên; encoder chỉ tính một lần để dùng chung. Primary seed là `--seed` nếu nằm trong danh sách, nếu không là seed đầu tiên. Kết quả primary ở root study; seed khác dưới `seed_runs/`.

Đọc `seed_metrics.csv`, `seed_summary.csv`, `seed_stability.csv`, `seed_protocol.json` cùng manifest. Mean và sample SD là mô tả biến động theo model seed trên cùng split; không phải confidence interval hoặc kiểm định trên các test độc lập. Không chọn seed theo điểm test.

## Đọc kết quả

`comparison.csv` và `topic_metrics.json` là bảng tổng hợp; `*_topics.csv`, `*_assignments.parquet`, `corpus.parquet` và `models/` cho phép kiểm tra chi tiết. Xem [METRICS.md](METRICS.md) để phân biệt keyword reference coverage với assigned coverage. Không xếp hạng chỉ theo coherence hoặc tỷ lệ noise; đọc topics, ví dụ phim và support của phép đo.
