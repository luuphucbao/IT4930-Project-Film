# Outputs, manifest và vòng đời thí nghiệm

Output là artifacts sinh bởi một lần chạy: corpus, topics, predictions, checkpoints, metrics, figures và báo cáo. Tài liệu này mô tả contract; số file/kích thước/điểm đo phải đọc từ run thực tế.

## Bố cục

```text
<outputs-root>/
├── studies_manifest.json
├── semantic_study/
│   ├── manifest.json
│   ├── corpus.parquet
│   ├── tag_filter/
│   ├── models/
│   ├── figures/
│   └── seed_runs/                 # Khi chạy nhiều model seed
├── sentiment_study/
│   ├── manifest.json
│   ├── metrics.csv
│   ├── test_predictions.csv
│   └── figures/
├── prestige_study/
│   ├── manifest.json
│   ├── movie_prestige.parquet
│   └── figures/
├── ablations_pilot/               # Nếu chọn directory này cho run_ablation
│   ├── manifest.json
│   ├── results.csv
│   └── figures/
├── audits/                        # Audit nguồn bổ sung khi có
├── reviews/                       # Ghi chú và kết quả kiểm tra đã lưu
└── environment/                   # Phiên bản môi trường đã lưu khi có
```

Các directory audit/filter độc lập không nhất thiết có study manifest. Đọc contract riêng của công cụ tạo chúng. Không suy ra đây là run topic hoàn chỉnh chỉ vì có canonical tags hoặc một file validation PASS.

`audits/`, `reviews/` và `environment/` là các mục bổ trợ; runner không mặc định tạo đủ cả ba. Bộ kết quả hiện hành được đặt trực tiếp tại `src/05_nlp_movie_absa/outputs/`; xem `README.md` bên trong để tìm artifacts. Toàn bộ thư mục này bị Git bỏ qua. Không đặt annotation nguồn hoặc policy chỉ trong outputs, vì chúng cần được giữ riêng để tái lập.

## Manifest và SHA-256

`RUNNING`, `FAILED`, `COMPLETE` biểu thị trạng thái lần chạy. Manifest ghi cấu hình, nguồn/phiên bản, thống kê và inventory khi pipeline cung cấp. `COMPLETE` không tự chứng nhận annotation đã được review, dữ liệu đúng, kết quả dùng code mới nhất hoặc kết luận khoa học hợp lệ.

SHA-256 là fingerprint nội dung file. Hash khớp giúp phát hiện file bị đổi so với bản ghi, không chứng minh nguồn đáng tin cậy. Inventory không bao gồm chính manifest để tránh tự tham chiếu; seed manifests có hash riêng ở metadata khi pipeline cung cấp. Aggregate manifest lưu hash child manifests.

Kiểm tra inventory của một run từ project root:

```python
import hashlib
import json
from pathlib import Path

run = Path("src/05_nlp_movie_absa/outputs/runs/example/semantic_study")
manifest = json.loads((run / "manifest.json").read_text())
assert manifest["status"] == "COMPLETE"
for name, entry in manifest["files"].items():
    path = run / name
    assert path.stat().st_size == entry["bytes"]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
```

Để xác nhận toàn bộ run, còn cần kiểm tra các hash nguồn, child/nested manifests và protocol theo metadata tương ứng.

Với bộ kết quả có đủ ba study và checkpoints sentiment, có thể chạy kiểm tra đã lưu mà không train lại:

```bash
python src/05_nlp_movie_absa/review_run.py \
  --outputs-root src/05_nlp_movie_absa/outputs
```

Công cụ kiểm tra inventories, hash child manifests, tính lại sentiment metrics từ predictions, đối chiếu checkpoints sentiment và kiểm tra CPI null khi thiếu evidence. Kết quả ghi vào `reviews/acceptance.json`; đây không phải kiểm định ý nghĩa topics hoặc độ đúng của bằng chứng nguồn.

## Chạy lại khi dữ liệu hoặc policy đổi

1. Chọn output root mới, không trộn artifacts giữa các cấu hình.
2. Ghi rõ phiên bản input/policy/model; chạy study và audit cần thiết.
3. Kiểm tra trạng thái, hash, counts, support và hành vi dự đoán khi lưu/tải.
4. Cập nhật bảng/hình trong báo cáo từ run được chọn.
5. Khi run mới được chấp nhận, archive hoặc dọn run không còn sử dụng theo nhu cầu tái lập.

Đừng sửa manifest COMPLETE để làm một run trông như vừa train với policy mới. Figure builder chỉ vẽ lại từ artifacts; không cập nhật kết quả nghiên cứu khi code/nguồn đổi.

## Giữ gì trước khi dọn outputs?

| Nhóm | Cách xử lý |
| --- | --- |
| Raw sources, annotation đã review, review provenance | Giữ trong data/source store; version theo từng lần cập nhật |
| Code, dependencies, tag policy | Giữ trong mã nguồn/config |
| Ghi chú review, quyết định nguồn và nghiệm thu thủ công | Lưu riêng trước khi dọn nếu cần truy vết; runner không sinh lại đầy đủ |
| Model cache | Giữ khi muốn chạy offline hoặc tránh tải lại |
| Models, embeddings, metrics, figures | Có thể tạo lại nếu đủ đầu vào/môi trường; archive nếu cần so trước/sau |
| Manifest và config của run cần tái lập | Giữ cùng gói kết quả hoặc bản archive |

Không tái sử dụng audit PASS của run cũ để nghiệm thu run mới. Cặp CSV/Parquet hoặc PNG/PDF có mục đích khác nhau, không mặc định là thừa. Xóa một phần run có inventory cần cập nhật metadata nếu vẫn muốn coi nó là gói hợp lệ; giữ `.gitkeep` nếu repository dùng file này cho khung thư mục.
