# P05 — Ngữ nghĩa tags, sentiment và giải thưởng phim

P05 gồm ba study độc lập: **semantic** tìm chủ đề từ tags theo phim, **sentiment** phân loại sắc thái tag và **prestige** xây dựng chỉ số từ bằng chứng giải thưởng. Ablation khảo sát các thành phần của nhánh semantic.

## Bắt đầu

Chạy các lệnh từ thư mục gốc repository. Cần Python 3.9 trở lên và môi trường riêng cho dependencies:

```bash
python -m pip install -r requirements-p05-bertopic.in
python src/05_nlp_movie_absa/run_baseline.py --check-inputs
python src/05_nlp_movie_absa/run_baseline.py \
  --studies semantic sentiment prestige \
  --outputs-root src/05_nlp_movie_absa/outputs/runs/example
```

Mỗi thư mục study đích phải rỗng. Đổi `example` thành tên run mới khi chạy lại. Encoder mặc định là `sentence-transformers/all-MiniLM-L6-v2`; lần dùng đầu cần truy cập model hoặc truyền `--embedding-model` bằng một thư mục model local có sẵn.

## Hướng dẫn theo nhu cầu

| Tài liệu | Nội dung |
| --- | --- |
| [STUDIES.md](STUDIES.md) | Đầu vào, CLI và cách chạy ba study |
| [TAG_FILTER.md](TAG_FILTER.md) | Normalization, chọn đại diện, ngoại lệ và audit |
| [SEMANTIC_STUDY.md](SEMANTIC_STUDY.md) | BERTopic/LDA/NMF, train/test và nhiều seed |
| [SEMANTIC_ABLATIONS.md](SEMANTIC_ABLATIONS.md) | A1–A3: thiết kế, đối chứng và cách chạy |
| [SENTIMENT_PRESTIGE.md](SENTIMENT_PRESTIGE.md) | Phân loại sentiment và tính CPI |
| [METRICS.md](METRICS.md) | Chỉ số đánh giá, study sử dụng và giới hạn |
| [FIGURES.md](FIGURES.md) | Vẽ lại từ artifacts, tên hình và cách dùng cho báo cáo |
| [OUTPUT_STATUS.md](OUTPUT_STATUS.md) | Output contract, manifest, hash và vòng đời kết quả |
| [INTEGRATION.md](INTEGRATION.md) | Khóa dữ liệu và nối các nguồn khi cần |
| [CODE_MAP.md](CODE_MAP.md) | Cấu trúc mã và trách nhiệm từng module |
| [CHECKLIST.md](CHECKLIST.md) | Kiểm tra chuẩn bị, chạy và nghiệm thu một thí nghiệm |
| [chapter_p05.tex](chapter_p05.tex) | Chương LaTeX mô tả phương pháp và protocol |

## Đầu vào và kết quả

| Study | Đầu vào mặc định | Output bên trong output root |
| --- | --- | --- |
| Semantic | `data/01_bronze/bronze_raw_movielens_tags.parquet` | `semantic_study/` |
| Sentiment | `data/p05_sentiment_annotation/` | `sentiment_study/` |
| Prestige | OMDb, TMDB và Wikipedia Oscar Parquet trong `data/01_bronze/` | `prestige_study/` |

Nguồn có thể thay đổi theo thời gian. Mỗi run cần ghi cấu hình, phiên bản nguồn và số liệu thực tế trong manifest/artifacts. Không suy ra điểm đo hoặc độ phủ của run mới từ tên thư mục hay ví dụ trong tài liệu.

## Bàn giao P09 và P10

[Tải delivery P05 release-01](../../deliveries/p05/p05-release-01-team.zip) (khoảng 18,5 MiB). Giải nén và đọc `p05-release-01/README.md` để dùng topic assignments/embeddings, CPI, sentiment, metrics và figures; schema, provenance và manifest kiểm tra hash nằm trong gói. Không cần chạy lại pipeline hoặc có thư mục outputs. Sentiment chỉ gồm các tag đã review và predictions đánh giá, chưa có sentiment cấp phim.

SHA-256 ZIP: `8673b6cd16ee826d6b21a2946cd0c188590e2461543a8a29ae1bf5469a617537`.

## Kiểm tra mã

```bash
python -m pytest tests/test_05_nlp_movie_absa
```

Kết quả kiểm thử xác nhận hành vi mã trong phạm vi được kiểm tra; đánh giá nội dung topics, chất lượng annotation và bằng chứng giải thưởng vẫn cần đọc artifacts tương ứng.
