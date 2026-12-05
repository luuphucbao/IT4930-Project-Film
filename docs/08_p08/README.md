# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — P08

> **Chuyên đề:** Khai phá luật kết hợp (co-watching), phân tích franchise và phim hoạt hình trên MovieLens 32M
> **Phụ trách:** Hoàng Ngọc Nam (MSSV: 20235172)
> **Trạng thái:** Pipeline đã chạy (`run_all.py`) và có test tự động. Số liệu dưới đây là số **đo thực tế** của lần chạy ghi trong `manifest.json`, không phải số mục tiêu trong kế hoạch.

---

## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables)

Bản dùng ngay nằm trong `src/08_association_franchise/outputs/` (có commit, tên tệp theo cấu trúc chung của nhóm). Nó được chép từ run `p08-20261114T144948Z` bằng `export.publish_outputs()`; bảng luật được thêm `zhang_metric`, `rule_category` và tên phim, các bảng khác chép nguyên.

Mỗi lần chạy `run_all` còn tạo một thư mục `src/08_association_franchise/artifacts/<run_id>/` (`run_id` dạng `p08-YYYYMMDDTHHMMSSZ`). Thư mục `artifacts/` bị loại khỏi Git; bản đóng gói của nó là `deliveries/p08/p08-release-02-team.zip` (run `p08-20261114T144948Z`, kèm `benchmark/` và `recsys_eval/`; cách giải nén xem [deliveries/p08/README.md](../../deliveries/p08/README.md)). Số liệu trong tài liệu này lấy từ đúng run đó. Release-01 (run `p08-20261108T085653Z`) đã cũ, không dùng nữa.

| Sản phẩm | Tệp trong `outputs/` | Tệp gốc trong `artifacts/<run_id>/` | Quy mô | Nơi tiêu thụ |
|---|---|---|---|---|
| Luật kết hợp | `p08_association_rules.parquet`, `.csv` | `association_rules.parquet` | 22.215 luật | P09, P10 |
| Luật 1 ⇒ 1 cho gợi ý | `p08_rules_for_recsys.parquet` | `rules_for_recsys.parquet` | 2.361 luật | **P09 (Recsys)** |
| Tập phổ biến | `p08_frequent_itemsets.parquet` | `frequent_itemsets.parquet` | 10.445 tập | P10, báo cáo |
| Chỉ số franchise | `p08_franchise_metrics.parquet` | `franchise_metrics.parquet` | 20 franchise (15 có hơn 5 phim, tính vào trung bình Sequel Decay) | P10, báo cáo |
| Chỉ số từng phim franchise | `p08_sequel_trajectories.parquet` | `franchise_movie_metrics.parquet` | 217 dòng phim, 126 dòng có `movie_key` (125 phim) | P10, báo cáo |
| Xu hướng phim hoạt hình | `p08_animated_benchmarks.parquet` | `animated_trends.parquet` | 50 phim, 42 khớp MovieLens | P10, báo cáo |
| Số liệu chính | `p08_key_findings.json` | `manifest.json`, `benchmark/benchmark_grid.json`, `recsys_eval/recsys_eval.json` | 6 mục: metadata, luật, benchmark, franchise, hoạt hình, đánh giá gợi ý | P09, P10, báo cáo |
| Đồ thị mạng | `franchise_cowatch_network.html` | `figures/franchise_network.html` | pyvis tương tác, 131 phim, 300 cạnh | P10, báo cáo |
| Biểu đồ tĩnh | `figures/01_…png` đến `08_…png` (cũng có ở `docs/08_p08/figures/`) | `figures/` | 8 hình 300 DPI: 6 hình theo cấu trúc chung (01–06) và 2 hình bổ sung của chương (07–08) | Báo cáo, P10 |
| FP-Tree | không công bố | `fp_tree/header_table.parquet`, `fp_tree/fp_tree_nodes.parquet` | cây cắt ở độ sâu 4 | Minh họa trong báo cáo |
| Kho DuckDB | không công bố | `p08_outputs.duckdb` | mọi bảng trên | Truy vấn SQL nhanh |
| Manifest | không công bố | `manifest.json` | tham số, thời gian, SHA-256 từng file | Kiểm toán, tái lập |
| Benchmark | mục `algorithm_benchmark` của `p08_key_findings.json` | `artifacts/benchmark/benchmark_grid.csv, .json` (và `benchmark.csv` một mức, bản cũ) | FP-Growth vs Apriori ở 4 mức support, kèm thời gian dựng cây | Báo cáo |
| Đánh giá gợi ý | mục `recsys_evaluation` của `p08_key_findings.json` | `artifacts/recsys_eval/recsys_eval.json` | 7 phương pháp trên giao thức của P07, 390 user | **P09**, báo cáo |
| Thử nghiệm TMDB + IMDb (không bàn giao) | không công bố | `artifacts/tmdb_market/`, `artifacts/animation_market/` (`animation_market.json`, `films.parquet`, 2 hình `exp_*.png`) | 2.480 phim TMDB 1995–2025 (mẫu theo vote) và 3.435 phim (mẫu chiếu rạp, `artifacts/tmdb_market_theatrical/`, `artifacts/animation_market_theatrical/`) | Chỉ báo cáo (mục 9.4.5), xem mục 3.3 |
| Mã nguồn | | `src/08_association_franchise/*.py` | | |
| Kiểm thử | | `tests/test_08_association_franchise/` | 82 test (16 cho phần thử nghiệm) | |

Sáu hình theo cấu trúc chung: `01_fpgrowth_vs_apriori_benchmark`, `02_association_rules_support_conf_lift`, `03_franchise_cowatch_network`, `04_franchise_sequel_decay_trajectories`, `05_top20_franchises_efficiency_matrix`, `06_animated_box_office_dynamics`. Hình bổ sung: `07_top_rules_by_lift`, `08_animated_sequels` và `09_franchise_trajectories` (hình 09 dùng trong chương, có ở `docs/08_p08/figures/`; lần `publish_outputs` tới sẽ chép vào `outputs/figures/`). Hình thử nghiệm `exp_h1_animation_advantage.png` và `exp_yearly_profit_animation_vs_live_action.png` do `animation_market` vẽ.

### Từ điển cột chính

**`association_rules`**: `rule_id`, `antecedent_keys` (list `movie_key`), `consequent_keys`, `antecedent_support`, `consequent_support`, `support`, `confidence`, `lift`, `leverage`, `conviction`, `rule_len`, `same_franchise`. Bản trong `outputs/` có thêm `zhang_metric` (Zhang's metric, trong [−1; 1]), `rule_category` (`intra_franchise` nếu `same_franchise` đúng, còn lại `cross_franchise`), `antecedent_titles`, `consequent_titles` (list tên phim; trong CSV các list được nối thành chuỗi).

**`rules_for_recsys`**: `rule_id`, `antecedent_key`, `consequent_key`, `rank_within_x` (1 = Lift cao nhất trong cùng phim X), `support`, `confidence`, `lift`, `leverage`, `conviction`, `same_franchise`. Bản trong `outputs/` có thêm `zhang_metric`, `rule_category`, `antecedent_title`, `consequent_title`.

**`franchise_metrics`**: `franchise_name`, `total_worldwide_gross_usd`, `num_films`, `sequel_decay_pct`, `sequel_decay_slope_log` (doanh thu danh nghĩa, để đối chiếu), `sequel_decay_pct_real`, `sequel_decay_slope_log_real` (doanh thu thực USD 2024 theo CPI-U, **dùng làm kết quả chính**), `n_trusted_movies`, `ml_n_ratings`, `ml_avg_rating`, `ml_high_rating_share`, `intra_rules_count`, `intra_max_lift`.

---

## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Consumption Code)

### 2.1. Yêu cầu

- Chỉ đọc kết quả (P09, P10): không cần dữ liệu gốc, chỉ cần `pandas`, `pyarrow`, `duckdb` và thư mục `src/08_association_franchise/outputs/` có sẵn sau khi clone.
- Chạy lại pipeline: Python 3.12 và các thư viện trong `src/08_association_franchise/requirements-p08.txt`: `python -m pip install -r src/08_association_franchise/requirements-p08.txt`.
- Dữ liệu để chạy lại: `data/03_gold/fact_movie_ratings.parquet`, `dim_movie.parquet`, các bảng Silver franchise/animated.
- Mapping tin cậy của P02 tại `src/02_data_quality/artifacts/20261111T015356Z-bd0422d302/features/trusted_franchise_membership.parquet` (126 cặp; đường dẫn đặt ở `P02_RUN_ID` trong `config.py`).
- Kiểm tra đầu vào: `python -m src.08_association_franchise.check_inputs` (mong đợi 0 FAIL).

### 2.2. Chạy pipeline

Mọi lệnh chạy từ thư mục gốc repo, dạng `python -m` (các file trong thư mục import nhau theo kiểu package).

```powershell
# Bản nhanh (support 0.10), vài phút, dùng để thử. Không ghi đè outputs/.
python -m src.08_association_franchise.run_all --quick

# Bản chính thức (support 0.05), khoảng 6-7 phút: khai phá, vẽ hình, rồi chép sang outputs/
python -m src.08_association_franchise.run_all

# Vẽ lại đồ thị mạng (HTML) và các biểu đồ PNG từ một run có sẵn
python -m src.08_association_franchise.visualizations --run p08-20261114T144948Z

# Chép lại một run có sẵn sang outputs/
python -m src.08_association_franchise.export --run p08-20261114T144948Z

# Benchmark FP-Growth vs Apriori ở 4 mức support (khoảng 25 phút)
python -m src.08_association_franchise.miner --benchmark-grid

# Đánh giá luật như một bộ gợi ý trên giao thức của P07 (khoảng 4 phút).
# Cần src/07_collaborative_svd/artifacts/svd_model.npz (tải theo docs/07_p07/README.md).
python -m src.08_association_franchise.evaluate_recsys

# Phân loại các cặp phim trong luật 1 => 1: cùng loạt (collection TMDB), cùng đạo diễn, hay cặp "ẩn" (vài giây)
python -m src.08_association_franchise.pair_relations

# Kiểm tra phụ của Sequel Decay (vài giây): kết quả khi không tính ba phim Batman chiếu giới hạn
python -m src.08_association_franchise.decay_sensitivity

# THỬ NGHIỆM (không thuộc bàn giao): mẫu chiếu rạp 1995-2025 từ TMDB, dùng trong chương (mục 9.4.5).
# Cần tệp .env ở gốc repo có TMDB_API_TOKEN=<API Read Access Token v4>. Có checkpoint, chạy lại được.
# Nếu lỗi "connection refused": DNS của mạng có thể trả api.themoviedb.org về 127.0.0.1; đổi DNS hoặc bật VPN.
python -m src.08_association_franchise.fetch_tmdb --theatrical        # phim chiếu rạp, doanh thu >= 1 triệu USD (~25 phút)
python -m src.08_association_franchise.fetch_tmdb --release-info      # chứng nhận độ tuổi + số nước chiếu rạp (~13 phút)
python -m src.08_association_franchise.animation_market               # phân tích + 2 hình exp_* dùng trong chương

# Mẫu thăm dò cũ (40 phim nhiều vote nhất mỗi năm), không dùng trong chương:
python -m src.08_association_franchise.fetch_tmdb
python -m src.08_association_franchise.animation_market --sample votes
```

Tham số nằm ở `src/08_association_franchise/config.py` (`MIN_SUPPORT=0.05`, `MAX_LEN=3`, `MIN_CONFIDENCE=0.4`, `MIN_LIFT=1.5`, `SEED=42`).

### 2.3. Chạy kiểm thử

```powershell
python -m pytest tests/test_08_association_franchise -q
```

### 2.4. Đọc kết quả (dành cho P09 / P10)

Đoạn code dưới đây được test tự động chạy nguyên văn (`test_readme_quick_consumption_code_runs`).

```python
import importlib

import duckdb

OUT = "src/08_association_franchise/outputs"

# P09, cách 1: đọc thẳng bảng luật 1 phim => 1 phim. Top-5 phim hay được thích cùng phim 155 (The Dark Knight)
top = duckdb.sql(f"""
    SELECT consequent_key, consequent_title, confidence, lift, zhang_metric
    FROM read_parquet('{OUT}/p08_rules_for_recsys.parquet')
    WHERE antecedent_key = 155 AND rank_within_x <= 5
    ORDER BY rank_within_x
""").df()
print(top)

# P09, cách 2: qua lớp CowatchFranchiseEngine (dùng cả luật có 2 phim ở vế trái).
# Tên thư mục bắt đầu bằng chữ số nên phải nạp bằng importlib.
engine = importlib.import_module("src.08_association_franchise.engine").CowatchFranchiseEngine.load()
print(engine.recommend_cowatched([155, 272], top_k=5))                     # gợi ý từ các phim đã thích
print(engine.score_candidate_pairs_for_p09([155, 272], [49026, 671]))      # chấm điểm từng phim ứng viên

# P10: franchise nào có luật kết hợp nội bộ mạnh nhất
loyal = duckdb.sql(f"""
    SELECT franchise_name, intra_rules_count, intra_max_lift, sequel_decay_slope_log_real
    FROM read_parquet('{OUT}/p08_franchise_metrics.parquet')
    ORDER BY intra_max_lift DESC NULLS LAST
""").df()
print(loyal)
```

Các cột `CowatchFranchiseEngine` trả về:

- `recommend_cowatched(seed_movie_keys, top_k, include_intra_franchise)`: `movie_key`, `title`, `cowatch_score` (= `max_lift`, Lift lớn nhất của các luật có vế trái nằm trọn trong các phim đã thích; đây là điểm đã được đánh giá ở mục 3.1), `mean_confidence`, `zhang_metric`, `is_same_franchise`, `n_rules`.
- `score_candidate_pairs_for_p09(user_history_keys, candidate_movie_keys)`: mỗi ứng viên một dòng, đúng thứ tự đưa vào: `movie_key`, `cowatch_lift_max`, `cowatch_conf_mean`, `same_franchise_bonus` (1.0 nếu cùng franchise với một phim trong lịch sử theo mapping P02), `p08_cowatch_score` (Confidence lớn nhất, trong [0; 1]). Phim không có luật áp dụng được nhận 0.
- `get_franchise_summary_for_p10()`: bảng `p08_franchise_metrics` (20 dòng). `get_association_rules()`: toàn bộ luật. `get_movie_franchise(movie_key)`: tên franchise hoặc `None`.

---

## 3. Quy Cách Dữ Liệu & Lưu Ý Khi Dùng (Data Contract & Notes)

- **Giao dịch:** 1 user = 1 giao dịch; phần tử là phim user chấm ≥ 4.0. Chỉ giữ phim có ≥ 1000 lượt chấm cao và user có ≥ 5 phim như vậy.
- **Khóa:** mọi cột phim dùng `movie_key` (canonical, kiểu `int`), không phải ID ngoài của MovieLens.
- **Join franchise:** `tmdb_id` trong Silver bị trùng giữa nhiều phim, nên **bắt buộc join thêm `release_year`**. Chỉ dùng cặp đã tin cậy từ P02 (126 cặp, 125 phim vì *The Avengers* thuộc cả MCU và Avengers); phim ngoài danh sách này không có `movie_key`.
- **Join animated:** join theo `movie_key` **và** `release_year`; ngày `01/01` là ngày giả nên `release_month` để `NULL` (chỉ ~35 phim có tháng dùng được).
- **Phim chưa chiếu xong:** `release_year > 2025` đánh dấu `is_final = False`, không đưa vào Sequel Decay (bảng Wikipedia thu thập ngày 26/09/2026, nên phim năm 2025 đã chiếu ít nhất ~9 tháng). Doanh thu 2025 quy đổi bằng CPI 2025 = 322,0 (cùng giá trị P03 dùng).
- **Franchise chồng lấn:** danh sách nguồn tách Avengers (4 phim) khỏi MCU dù cả 4 phim đều thuộc MCU; MCU còn dùng chung 4 phim với Spider-Man và 1 phim với X-Men. P08 giữ nguyên cách chia của nguồn.
- **Tái lập:** `SEED=42`; chạy lại cùng dữ liệu phải cho cùng số luật và cùng chỉ số. Đã kiểm tra: hai lần chạy liên tiếp trước bản bàn giao cho SHA-256 giống hệt nhau ở cả 8 file Parquet. `run.py` không ghi đè `run_id` đã tồn tại.
- Cặp (user, phim) trong dữ liệu gốc có 128 dòng trùng (13.641.161 so với 13.641.289 trong hướng dẫn); đây là đặc điểm của nguồn, không phải lỗi pipeline.

### 3.1. Kết quả thực đo và giới hạn khi diễn giải

Nguồn: `manifest.json` của lần chạy `p08-20261114T144948Z` (support 0.05), `artifacts/benchmark/benchmark_grid.csv` và `artifacts/recsys_eval/recsys_eval.json`.

| Chỉ số | Kế hoạch | Thực đo |
|---|---|---|
| Số giao dịch × số phim | | 198.357 × 2.485 (13.641.161 cặp user–phim) |
| Tập phổ biến (support 0.05, tối đa 3 phim) | | 10.445 |
| Luật (Lift > 1.5) | | 22.215 (15.128 luật có Lift > 2.0); 2.361 luật 1 ⇒ 1 cho Recsys |
| FP-Tree | | 5.585.732 node, 335 phim, độ sâu 312, tỉ lệ nén 0,811 |
| FP-Growth nhanh hơn Apriori | 12x | Chỉ đúng trên ma trận đặc: 1,2–1,5x ở cả 4 mức support (0,10: 56 s so với 69 s). Trên ma trận thưa Apriori nhanh hơn 15–21x (0,10: 2,2 s so với 39 s). Lý do: `mlxtend` dựng FP-Tree bằng vòng lặp Python (chiếm khoảng 60–80% thời gian ở support ≥ 0,10), còn Apriori thưa dùng phép toán cột đã véc-tơ hóa. Trung vị 3 lần đo; mức 0,075 đo 1 lần |
| Luật như bộ gợi ý, HR@10 trên giao thức P07 (390 user) | | Luật thuần 0,177; Random 0,105; SVD của P07 0,685; Popularity 0,823; SVD + Popularity (RRF) 0,767 |
| Đóng góp riêng của luật so với Popularity | | 0: thêm luật không đổi kết quả của user nào (đứng riêng hay gộp với SVD) |
| Độ phủ của luật khi gợi ý | | 109 phim có luật ở vế phải (danh mục 65.566 phim); 49/39.390 ứng viên có luật áp dụng được, 30 trong số đó (61%) là đúng phim liên quan |
| Sequel Decay (`slope_log_real`, doanh thu thực USD 2024, trung bình 15 franchise) | −18,4% | **−0,082** (≈ −7,9%/phần), khoảng tin cậy bootstrap 95% [−0,141; −0,026]; 11/15 franchise âm. Không tính ba phim hoạt hình Batman 2016–2017 chỉ chiếu giới hạn: −0,051 (≈ −5,0%/phần) [−0,105; 0,002], vừa chứa 0 (`decay_sensitivity`). Nhạy với ngưỡng: từ 4 phim trở lên (19 franchise) là −0,040 [−0,101; 0,022] |
| Sequel Decay (`slope_log`, danh nghĩa, để đối chiếu) | | −0,008, khoảng tin cậy [−0,065; 0,048] cắt 0; 7/15 franchise âm |
| Sequel Decay (`pct`, trung bình 15 franchise) | −18,4% | không dùng được: Batman = 2.305 kéo trung bình lên 153,9 (riêng bước *Batman and Harley Quinn* → *Joker* đóng góp 2.290) |
| Tỉ lệ phim hoạt hình ra mắt vào mùa cao điểm | 58,3% | 77,5% (n = 35) |
| Điểm trung bình phim hoạt hình | 3,54 | 3,51 (40 phim có rating; toàn MovieLens 3,54) |
| Tương quan log doanh thu – điểm (phim hoạt hình) | | r = −0,30 (p = 0,06), chưa có ý nghĩa ở mức 5% |
| Phần muộn hơn so với phần sớm hơn (8 collection hoạt hình) | | điểm thấp hơn ở 8/8; doanh thu tăng ở 6, ngang ở 1, giảm ở 1 |
| Luật cùng franchise | | 13 trên 22.215 luật (Batman 10, MCU 2, Toy Story 1); thấp vì danh sách ghép của P02 không ghép được phim Harry Potter nào |
| Quan hệ của 2.097 cặp phim trong luật 1 ⇒ 1 (`pair_relations`) | | 27 cùng loạt (collection TMDB), 74 cùng đạo diễn, 1.996 cặp "ẩn" (95%); lift trung vị 3,77 / 2,76 / 1,98. Top 12 cặp lift cao nhất: 9 cùng loạt, 2 cùng đạo diễn, 1 cùng vũ trụ Marvel |
| Đồ thị mạng (Lift > 2.0) | | 131 phim, 300 cạnh, 5 cạnh cùng franchise |

Giới hạn cần nêu trong báo cáo:
- Sequel Decay: trên doanh thu thực, franchise lớn giảm khoảng 5–8%/phần; mức −18,4% của kế hoạch **không được ủng hộ** (nằm ngoài mọi khoảng tin cậy). Kết quả chính (−0,082) giữ đủ mọi phim để không chọn phim theo doanh thu, nhưng bị ba phim hoạt hình Batman 2016–2017 kéo xuống: không tính chúng, hệ số của Batman đổi từ −0,313 thành +0,146 và khoảng tin cậy của trung bình vừa chứa 0. Kết luận **phụ thuộc vào điều chỉnh lạm phát**: trên doanh thu danh nghĩa không thấy suy giảm. CPI-U của Mỹ chỉ là xấp xỉ cho doanh thu toàn cầu. `pct` không dùng được (Batman = 2.305 kéo trung bình lên 153,9).
- Chỉ 15 franchise và có **thiên lệch sống sót**: danh sách Wikipedia xếp theo tổng doanh thu nên chỉ gồm loạt đã thành công qua nhiều phần. Kết luận mô tả cách franchise lớn suy giảm, không khái quát cho mọi phim tiếp nối.
- Luật cùng franchise rất hiếm (13/22.215) vì chỉ 126/217 dòng phim franchise có `movie_key`; Middle-earth và Pirates không có phim nào khớp, Star Wars chỉ có 1 phim (10 lượt chấm) nên số liệu ML của chúng không đáng tin. Vì vậy `intra_rules_count` và `intra_max_lift` chỉ có giá trị khác 0 với Batman (10 luật), Marvel Cinematic Universe (2 luật) và Toy Story (1 luật).
- Độ phủ 126/217 là do P02 chỉ nhận cặp có tên chuẩn hóa và năm khớp đúng, không ghép mờ (xem hợp đồng P02, mục 3). Một số phim thật bị loại vì lệch năm hoặc khác tên (ví dụ *The Lost World* 1997/1998, *Mission: Impossible 2* / *II*).
- **Dành cho P09:** ở support 5%, `rules_for_recsys` chỉ phủ các phim phổ biến nhất nên không làm tăng HR@10 so với xếp theo độ phổ biến; nó hợp để giải thích gợi ý ("vì bạn thích X") hơn là để tăng độ chính xác. Trên giao thức mẫu âm của P07, Popularity cao hơn SVD (0,823 so với 0,685) vì 100 phim âm lấy đều từ danh mục phần lớn là phim rất ít người xem; nên có Popularity làm mốc so sánh khi đánh giá P09.
- **Giao thức P07 không hoàn toàn xác định:** 5/390 user có hai phim liên quan trở lên cùng timestamp mới nhất (2 đến 26 phim), phim được chọn tùy thứ tự DuckDB trả về, nên HR@10 của SVD nằm trong khoảng 0,672–0,685 tùy lần chạy (P07 công bố 0,685, sau lần chạy lại trên `main` ngày 28/11 là 0,677). `evaluate_recsys.py` cố định phim có `movie_id` nhỏ nhất và ghi khoảng này vào mục `gate` của JSON.
- FP-Tree ở support 0.05 có độ sâu 312 và 5,6 triệu node; bảng xuất ra chỉ giữ độ sâu ≤ 4.
- Mùa cao điểm tính trên 35 phim có tháng hợp lệ, mẫu nhỏ.
- Nhận xét phim hoạt hình chỉ mang tính mô tả: danh sách chọn theo doanh thu nên mọi phim đều có doanh thu cao theo cách chọn mẫu; doanh thu là danh nghĩa; phần sau có ít lượt chấm hơn nhiều.

### 3.2. Chỗ khác với bản kế hoạch chung (`KeHoach_Commits_Phan8_IT4930.md`)

Cấu trúc thư mục, tên tệp đầu ra, tên 6 hình và lớp `CowatchFranchiseEngine` theo bản kế hoạch. Những điểm sau giữ theo số đo thật thay vì chỉ tiêu của kế hoạch:

- **Tốc độ FP-Growth so với Apriori:** kế hoạch đặt chỉ tiêu nhanh hơn 10–15 lần. `speedup_ratio_*` trong `p08_key_findings.json` là thời gian Apriori chia thời gian FP-Growth đã đo, không nhân hệ số: 1,2–1,5 lần trên ma trận đặc, 0,05–0,07 lần trên ma trận thưa (tức Apriori nhanh hơn). Test `test_benchmark_speedup_is_the_measured_ratio` khóa điều này; test "FP-Growth nhanh hơn Apriori" của kế hoạch được thay bằng test hai thuật toán cho cùng tập phổ biến.
- **Ghép franchise:** kế hoạch đề xuất thêm tầng ghép theo tên chuẩn hóa và lệch năm ≤ 1 để đạt ≥ 192/217 phim. P08 chỉ dùng 126 cặp tin cậy của P02, không ghép mờ, nên không có nhãn nguồn `p08_normalized_title_year`, `tmdb_collection` cho franchise.
- **Dữ liệu khai phá:** toàn bộ 198.357 giao dịch, không lấy mẫu user và không cắt số luật.
- **Nhãn luật:** `rule_category` chỉ có `intra_franchise` và `cross_franchise`. Các nhãn `cross_franchise_animation`, `cross_genre_cult` của kế hoạch cần dữ liệu thể loại, chưa làm.
- **Chỉ số franchise:** không có `dynamics_regime` (phân nhóm chế độ động học) và `fatigue_slope_beta`. Chỉ số gần nhất là `sequel_decay_slope_log_real`: hệ số góc của log tự nhiên doanh thu thực theo thứ tự phần phim (kế hoạch dùng log cơ số 10). Cột thứ tự phần phim tên là `installment_order` (xếp theo năm rồi ngày phát hành), không dùng `movie_rank_in_franchise` của nguồn.
- **Hình 06:** kế hoạch mô tả một hình hai khung; ở đây là hai hình riêng (`06_animated_box_office_dynamics`, `08_animated_sequels`).
- **Chạy pipeline:** `run_all` không chạy benchmark (khoảng 25 phút) và đánh giá gợi ý (khoảng 4 phút); hai bước này chạy riêng và kết quả được đọc lại khi xuất `p08_key_findings.json`.

### 3.3. Thử nghiệm: thị trường phim hoạt hình 1995–2025 (TMDB + IMDb)

**Không thuộc hợp đồng bàn giao.** `p08_animated_benchmarks`, `p08_franchise_metrics` và `p08_key_findings.json` vẫn dùng điểm MovieLens, không có cột IMDb; P09/P10 không phải đổi gì. Kết quả thử nghiệm chỉ dùng trong chương báo cáo (mục 9.4.5: câu hỏi iv, COVID, phần tiếp theo, ROI–điểm, kiểm định H1; hai hình `exp_yearly_profit_animation_vs_live_action.png` và `exp_h1_animation_advantage.png`).

**Chương chỉ dùng mẫu chiếu rạp** (mục "Mẫu chiếu rạp" và "Kiểm định H1" bên dưới). Mẫu theo số vote là bản thăm dò đầu tiên, giữ lại để đối chiếu: kết luận "hoạt hình sinh lời kém hơn" của mẫu đó không vững vì 40 phim người đóng nhiều vote nhất mỗi năm toàn là phim ăn khách.

Mẫu thăm dò (theo số vote):

- **Dữ liệu:** `fetch_tmdb.py` lấy, mỗi năm 1995–2025, 40 phim hoạt hình (`with_genres=16`) và 40 phim người đóng (`without_genres=16,99`) nhiều vote nhất trên TMDB (lấy ngày 15/11/2026), kèm kinh phí, doanh thu, hãng, collection, `imdb_id`. Không ghi vào `data/01_bronze` của P01. Điểm IMDb lấy từ `silver_imdb_title_ratings` (≥ 1.000 vote).
- **Độ phủ:** 422/1.240 phim hoạt hình có cả kinh phí và doanh thu (10–52% tùy năm, thấp nhất 1995–2005), phim người đóng 1.200/1.240. Phần thiếu là phim ngắn (243 phim, không phim nào có số tiền), phim phát thẳng video/trực tuyến và anime không công bố kinh phí.
- **Kết quả chính** (`artifacts/animation_market/animation_market.json`):
  - hãng sản xuất: Kruskal–Wallis ε² = 0,20 cho điểm IMDb, 0,17 cho tỉ số doanh thu/kinh phí (p < 0,001); Ghibli, Pixar, anime Nhật khác cao hơn nhóm "Khác" 1,2–1,3 điểm; Illumination có tỉ số trung vị 8,5 nhưng điểm trung vị 6,5;
  - phần tiếp theo (cùng hãng, cùng kinh phí): doanh thu +59% [25; 100], điểm −0,29 [−0,49; −0,09];
  - ROI–điểm IMDb: Spearman 0,28 (hoạt hình, n = 419), 0,23 (người đóng, n = 1.200), đều p < 0,001;
  - theo thời kỳ: tỉ số trung vị của phim hoạt hình thấp hơn phim người đóng ở mọi thời kỳ từ 2000 (có ý nghĩa ở 2000–2014); không có xu hướng theo năm (ρ = 0,05, p = 0,35). **Kết quả này không vững**, xem mẫu chiếu rạp bên dưới;
  - COVID (mục `covid`): so với 2015–2019, tỉ số 2020–2021 giảm từ 3,47 xuống 1,08 (hoạt hình) và 4,28 xuống 2,02 (người đóng); 2022–2025 phục hồi 0,72 [0,41; 1,21] và 0,61 [0,55; 0,78] lần; tương tác "hoạt hình × 2022–2025" +0,07 [−0,16; 0,28]. Tỉ lệ phim người đóng có kinh phí nhưng không có doanh thu phòng vé: 0,5% / 7,5% / 5,6% (2015–2019 / 2020–2021 / 2022–2025).
- **Mẫu chiếu rạp** (`fetch_tmdb --theatrical`, lấy ngày 15/11/2026; `artifacts/animation_market_theatrical/animation_market.json`): phim chiếu rạp (`with_release_type=2|3`) có doanh thu ≥ 1 triệu USD; hoạt hình lấy hết, người đóng chọn ngẫu nhiên 80 phim mỗi năm (seed 42 + năm). 3.435 phim, trong đó 529 phim hoạt hình và 1.740 phim người đóng có đủ kinh phí và doanh thu.
  - Giữ chiều: hãng (Ghibli, Pixar, Laika điểm cao; Illumination doanh thu/kinh phí cao), phần tiếp theo +65% doanh thu (điểm −0,19, khoảng tin cậy chứa 0), ROI–điểm ρ = 0,35 / 0,30, COVID giảm ở cả hai nhóm.
  - **Đảo chiều:** chỉ xét phim kinh phí thực ≥ 20 triệu USD (mục `robustness`), phim hoạt hình có tỉ số trung vị gấp 1,46 [1,18; 1,82] (1995–2014) và 1,49 [1,13; 2,42] (2015–2019) lần phim người đóng. Khoảng cách ở mẫu theo vote nhiều khả năng do 40 phim người đóng nhiều vote nhất mỗi năm toàn là phim ăn khách.
  - Theo giai đoạn (mục `covid`, số dùng trong chương): tỉ số trung vị hoạt hình / người đóng là 2,18 / 1,88 (1995–2014), 2,73 / 1,94 (2015–2019), 1,04 / 1,14 (2020–2021), 1,46 / 1,55 (2022–2025); 2022–2025 bằng 0,53 [0,32; 1,03] và 0,80 [0,58; 1,04] lần mức 2015–2019.
  - Phục hồi nhanh hơn: tương tác "hoạt hình × 2022–2025" có khoảng tin cậy chứa 0 ở mọi phiên bản (−0,07 trên toàn mẫu, +0,17 trên phim kinh phí lớn).
  - Thành phần mẫu đổi theo thời gian: từ 2015 chỉ 38–44% phim hoạt hình và 56–66% phim người đóng có kinh phí; tỉ lệ phim tiếng Anh giảm (người đóng 68% → 43%).
  - Hình theo năm (không dùng trong chương): `artifacts/animation_market*/figures/exp_yearly_ratio_revenue.png`.
- **Kiểm định H1** (mục `h1` của JSON mẫu chiếu rạp; `fetch_tmdb --release-info` lấy chứng nhận MPA của Mỹ và số nước có ngày chiếu rạp từ `/movie/{id}/release_dates`, ngày 15/11/2026): 1.781/2.269 phim có đủ hai thông tin (79% có chứng nhận; phim người đóng gần đây chỉ 62–68% vì nhiều phim không phát hành ở Mỹ).
  - Phim hoạt hình: 87% G/PG, 4% R, trung vị 25 nước; phim người đóng: 12% G/PG, 50% R, trung vị 15 nước.
  - Hệ số "hoạt hình" (log10 doanh thu thực theo log10 kinh phí + giai đoạn): M0 +37% [20; 58] → thêm độ tuổi +27% [5; 56] → thêm số nước +23% [10; 39] → thêm cả hai −11% [−24; 6]. Nhãn R −33% (M1); G/PG không khác PG-13. Chỉ phim G/PG: hoạt hình +19% [−5; 48].
  - Kết luận: phù hợp với H1, nhưng lợi thế đến từ việc tránh nhãn R và phát hành rộng, không phải nhãn gia đình. Số nước chiếu rạp vừa là nguyên nhân vừa là hệ quả của doanh thu kỳ vọng nên chỉ là quan hệ mô tả. Lồng tiếng và thời gian khai thác không đo được.
- Giả thuyết H2–H3 đã bỏ; ý về AI (H4) chuyển vào "Hướng phát triển" của chương.
- **Khác với lần thăm dò trước** (trên doanh thu trong Gold): ROI–điểm của phim hoạt hình khi đó là ρ = 0,11 (p = 0,17), nay 0,28; khi đó hãng không liên quan tới doanh thu sau khi tính kinh phí, nay có. Báo cáo dùng số của lần chạy này.
- **Giới hạn:** mẫu chọn theo số vote (thiên về phim được biết đến); kinh phí/doanh thu TMDB không gồm chi phí quảng bá và bỏ các giá trị < 10.000 USD (nhập sai đơn vị); "phần tiếp theo" = không phải phim sớm nhất của collection trong mẫu; vài phim TMDB gắn thể loại hoạt hình là phim lai người đóng; tương quan và hệ số hồi quy không phải nhân quả. `artifacts/` không commit nên người khác muốn xem lại phải tự chạy với token của họ (TMDB có thể đã cập nhật số liệu).

---

## 4. Tài Liệu Kỹ Thuật Chi Tiết (Deep-Dive References)

- `src/08_association_franchise/data_loader.py`: SQL dựng giao dịch và ma trận thưa; tra tên phim.
- `src/08_association_franchise/miner.py`: FP-Growth/Apriori, sinh luật, benchmark.
- `src/08_association_franchise/association_metrics.py`: Zhang's metric và nhãn `rule_category`.
- `src/08_association_franchise/fptree.py`: FP-Tree tự cài (header table, bảng node, tỉ lệ nén).
- `src/08_association_franchise/verify_rules.py`: đối chiếu 5 luật ngẫu nhiên bằng SQL trên DuckDB.
- `src/08_association_franchise/franchise_dynamics.py`, `animated_trends.py`: phân tích franchise và phim hoạt hình.
- `src/08_association_franchise/pair_relations.py`: phân loại cặp phim của luật 1 ⇒ 1, ghi `artifacts/pair_relations/pair_relations.json` (số dùng ở mục 9.4.1 của chương). Hình 07 tô màu theo collection TMDB, không theo danh sách ghép của P02.
- `src/08_association_franchise/decay_sensitivity.py`: kiểm tra phụ của Sequel Decay, ghi `artifacts/decay_sensitivity/decay_sensitivity.json`.
- `src/08_association_franchise/fetch_tmdb.py`, `animation_market.py`: phần thử nghiệm TMDB + IMDb (mục 3.3); hình `exp_*.png` do `animation_market.py` tự vẽ vào `artifacts/<mẫu>/figures/`, riêng hình lợi nhuận theo năm và hình H1 của mẫu chiếu rạp được chép sang `docs/08_p08/figures/`.
- `src/08_association_franchise/visualizations.py`: đồ thị mạng pyvis và 8 biểu đồ PNG (matplotlib); hàm vẽ benchmark một mức vẫn còn, gọi riêng khi cần.
- `src/08_association_franchise/export.py`: ghi thư mục run, manifest; chép bản công bố sang `outputs/`.
- `src/08_association_franchise/run_all.py`: điều phối toàn bộ.
- `src/08_association_franchise/engine.py`: lớp `CowatchFranchiseEngine` cho P09/P10.
- `src/08_association_franchise/evaluate_recsys.py`: đánh giá luật như bộ gợi ý trên giao thức và tập ứng viên của P07.
- `src/08_association_franchise/check_inputs.py`: kiểm tra dữ liệu đầu vào.
- `tests/test_08_association_franchise/`: bộ kiểm thử tự động.
- `docs/08_p08/chapter_p08.tex`: chương báo cáo.
