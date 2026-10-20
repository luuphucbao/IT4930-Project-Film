# Chạy các study

## Cài đặt và dữ liệu

Dùng Python 3.9 trở lên. Từ project root:

```bash
python -m pip install -r requirements-p05-bertopic.in
python src/05_nlp_movie_absa/run_baseline.py --help
```

`requirements-p05.in` cung cấp dependencies cơ sở; `requirements-p05-bertopic.in` bổ sung dependencies cho toàn bộ study, gồm encoder và clustering. Tên môi trường Python tùy người vận hành; không cần cấu trúc thư mục môi trường cụ thể.

| Study | File bắt buộc theo cấu hình mặc định |
| --- | --- |
| `semantic` | `bronze_raw_movielens_tags.parquet` |
| `sentiment` | `sentiment_random_sample.csv`, `sentiment_curated_balanced.csv` trong annotation directory |
| `prestige` | `bronze_raw_omdb_movies.parquet`, `bronze_raw_wikipedia_oscars.parquet`, `bronze_raw_tmdb_movies.parquet` |

Ba study đọc Bronze/annotation trực tiếp; Lakehouse không phải dependency của runner này. Loader read-only ở `shared/data_loader.py` phục vụ kiểm tra nguồn riêng khi cần.

## Kiểm tra và chọn study

```bash
python src/05_nlp_movie_absa/run_baseline.py \
  --studies semantic prestige --check-inputs

python src/05_nlp_movie_absa/run_baseline.py \
  --studies sentiment \
  --annotation-dir data/p05_sentiment_annotation \
  --outputs-root src/05_nlp_movie_absa/outputs/runs/sentiment_example
```

`--check-inputs` chỉ kiểm tra file tồn tại và kích thước của đầu vào study được chọn; không train, không tạo output và không kiểm tra đầy đủ schema/nội dung. Không truyền `--studies` thì chạy cả ba study.

## Các tham số dùng chung

| Tham số | Công dụng |
| --- | --- |
| `--outputs-root` / `--output-dir` | Thư mục cha; mỗi study tạo `<study>_study/` bên trong |
| `--bronze-dir` | Thư mục Bronze cho semantic/prestige |
| `--tag-parquet` | Ghi đè nguồn tags cho semantic |
| `--annotation-dir` | Thư mục annotation sentiment |
| `--embedding-model` | Model ID hoặc thư mục model local cho semantic/sentiment |
| `--device` | Thiết bị encoder, mặc định `cpu` |

Mỗi study được chọn phải có thư mục đích rỗng; runner kiểm tra điều này trước khi chạy. Study chỉ import và chạy module cần thiết. Một study lỗi được ghi riêng và các study còn lại tiếp tục; trạng thái tổng hợp là `FAILED` nếu có bất kỳ study nào lỗi.

Các tham số semantic ở [SEMANTIC_STUDY.md](SEMANTIC_STUDY.md); tham số sentiment và prestige ở [SENTIMENT_PRESTIGE.md](SENTIMENT_PRESTIGE.md). Ablation có entry point riêng tại [SEMANTIC_ABLATIONS.md](SEMANTIC_ABLATIONS.md).

## Encoder và chạy offline

Lần tải model đầu cần kết nối đến nguồn model. Để chạy offline, chuẩn bị thư mục model đầy đủ trước và truyền qua `--embedding-model`. Ghi model/version hoặc revision cụ thể cùng run. Không coi hai model cùng tên nhưng khác revision là cùng một encoder.

Giới hạn thread và cache có thể đặt theo môi trường triển khai. Không cần thay đổi nguồn dữ liệu hoặc mã tính điểm để thích nghi đường dẫn máy khác.
