# P08 release-02: kết quả dùng ngay cho nhóm

**Hoàng Ngọc Nam, MSSV 20235172.** Luật kết hợp co-watching, đánh giá luật như bộ gợi ý, chỉ số franchise và phim hoạt hình. Không cần chạy lại trên 32 triệu ratings.

- [Bundle ZIP](p08-release-02-team.zip): 4.722.959 bytes, khoảng 4,5 MB.
- [Checksum](p08-release-02-team.zip.sha256.json).
- SHA-256 ZIP: `976c6b069584fe0abe01d82ef1a1d29d7322991e18def1b4ee0f3c9b9a147b72`.
- Run: `p08-20261114T144948Z`, `min_support = 0.05`.

> **Release-02 thay cho release-01.** Release-01 (run `p08-20261108T085653Z`) dựng trên dữ liệu P01 trước bản sửa trùng `tmdb_id` (commit `24641dc`): mapping franchise chỉ có 74 cặp và Sequel Decay chưa điều chỉnh lạm phát. Luật kết hợp không đổi giữa hai bản. Tệp ZIP bị `.gitignore` bỏ qua (`*.zip`), nên khi đưa lên Git phải dùng `git add -f`.

## 1. Giải nén và kiểm tra

Chạy trong PowerShell từ thư mục gốc repo:

```powershell
$zip = 'deliveries/p08/p08-release-02-team.zip'
$expected = (Get-Content -LiteralPath ($zip + '.sha256.json') -Raw | ConvertFrom-Json).sha256
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expected) { throw 'ZIP checksum mismatch' }
Expand-Archive -LiteralPath $zip -DestinationPath 'src/08_association_franchise/artifacts' -Force
```

Sau khi giải nén sẽ có ba thư mục trong `src/08_association_franchise/artifacts/`: `p08-20261114T144948Z/`, `benchmark/` và `recsys_eval/`. `manifest.json` trong thư mục run ghi SHA-256 của từng bảng.

## 2. Nội dung

| Đường dẫn trong ZIP | Quy mô | Dùng cho |
|---|---|---|
| `p08-20261114T144948Z/rules_for_recsys.parquet` | 2.361 luật 1 phim ⇒ 1 phim | P09 |
| `p08-20261114T144948Z/association_rules.parquet` | 22.215 luật (Lift > 1,5) | P09, P10 |
| `p08-20261114T144948Z/frequent_itemsets.parquet` | 10.445 tập phổ biến | P10 |
| `p08-20261114T144948Z/franchise_metrics.parquet` | 20 franchise (15 có hơn 5 phim, dùng cho kết luận Sequel Decay) | P10 |
| `p08-20261114T144948Z/franchise_movie_metrics.parquet` | 217 dòng phim, 126 dòng có `movie_key` (125 phim) | P10 |
| `p08-20261114T144948Z/animated_trends.parquet` | 50 phim hoạt hình, 42 khớp MovieLens | P10 |
| `p08-20261114T144948Z/fp_tree/` | Header table 335 phim; 78.515 node ở độ sâu ≤ 4 | P10 |
| `p08-20261114T144948Z/figures/franchise_network.html` | Đồ thị tương tác 131 phim, 300 cạnh | P10 |
| `p08-20261114T144948Z/figures/p08_*.png` | 5 biểu đồ dùng trong báo cáo, tên cũ; bản tên mới (`01_…` đến `08_…`) ở `src/08_association_franchise/outputs/figures/` | P10, báo cáo |
| `p08-20261114T144948Z/p08_outputs.duckdb` | Các bảng trên trong DuckDB, mở với `read_only=True` | P09, P10 |
| `p08-20261114T144948Z/manifest.json` | Tham số, số liệu, SHA-256 từng file | Kiểm tra |
| `benchmark/benchmark_grid.csv`, `.json` | FP-Growth so với Apriori ở 4 mức support (0,20; 0,15; 0,10; 0,075) | Báo cáo |
| `benchmark/benchmark.csv`, `.json` | Benchmark một mức (0,10), bản cũ | Tham khảo |
| `recsys_eval/recsys_eval.json` | 7 phương pháp gợi ý trên giao thức của P07, 390 user | P09, báo cáo |

## 3. Lưu ý khi dùng

- Khóa phim là `movie_key`, không phải ID của MovieLens.
- Chỉ phim có ít nhất 1.000 lượt chấm từ 4.0 trở lên mới có trong luật, nên phim ít người xem sẽ không có gợi ý.
- **P09:** trên giao thức của P07, luật thuần đạt HR@10 = 0,177 (SVD 0,685; Popularity 0,823), và thêm luật vào Popularity hoặc SVD + Popularity không đổi kết quả của user nào. Ở support 5%, `rules_for_recsys` hợp để giải thích gợi ý hơn là để tăng độ chính xác xếp hạng.
- `franchise_metrics` chỉ có dữ liệu MovieLens cho 126 trên 217 dòng phim franchise. Middle-earth và Pirates of the Caribbean có các cột MovieLens là `NULL`; Star Wars chỉ có 1 phim được ghép.
- Kết quả chính của Sequel Decay là cột `sequel_decay_slope_log_real` (doanh thu thực, USD 2024). Cột `sequel_decay_pct` không dùng được vì giá trị ngoại lai của Batman.
- `same_franchise` đúng ở rất ít luật (13 trên 22.215), không đủ để kết luận về hành vi xem trong cùng franchise.

Nếu chỉ cần đọc kết quả thì không phải giải nén ZIP: các bảng của run này đã có sẵn trong `src/08_association_franchise/outputs/` với tên `p08_*` (bảng luật có thêm `zhang_metric`, `rule_category` và tên phim).

Từ điển cột, code mẫu và giới hạn của kết quả nằm trong [docs/08_p08/README.md](../../docs/08_p08/README.md).
