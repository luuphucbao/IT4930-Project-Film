# P02 — Hợp đồng bàn giao đã triển khai

**Interface 1.1.0, artifact contract 2; consumer smoke được thực hiện trong P02.** Consumer vẫn đọc legacy contract 1, nhưng legacy không có candidate API. **Tầng Web Dashboard P10 (`src/10_web_dashboard/data_gateway.py`, `app.py`, `storytelling_mode.py`) đã tích hợp chính thức bundle `delivery-656d7637f5714ca081ff` (`feature_version = "1.1.0"`, `source_snapshot_id = "34dd649cd694d71e1e834b17291c1b055ad5e4c7057621af6f0a46736153f7df"`), tự động kiểm chứng SHA-256 + `COMPLETED.json`, ánh xạ 29 đặc trưng (`54` cột) vào `movie_meta`, bảo toàn ngữ nghĩa `NULL ≠ 0` và giữ nguyên nhãn `WARN` (`202 PASS / 37 WARN / 0 FAIL`) cùng `as-of/predictive: NOT_AVAILABLE`.** Lệnh chuẩn bị và chạy pipeline xem [setup](00_setup.md). [Bundle có sẵn và cách giải nén](../../deliveries/p02/p02-release-02/README.md).

## 1. API và phạm vi

- `MovieDataQualityGovernance(connection, output_dir, sample_rows=2000).run()`: registry 20 Silver contracts (239 checks), full SQL, JSON/HTML và quarantine diagnostics.
- `CinematicFeatureStore(connection, output_dir, snapshot_id, feature_version="1.1.0").build()`: canonical features, catalog, temporal audit, Parquet và physical DB riêng.
- `MovieDriftMonitor(connection, output_dir, snapshot_id, min_samples=100).run()`: cần trusted Kaggle TEMP tables do feature builder chuẩn bị trong cùng connection.
- CLI: `python -m src.02_data_quality.run`, rồi `python -m src.02_data_quality.consumer --run-dir <path>`.

Nguồn là Parquet đã verify theo ledger 51 files. DB gốc có 30 external views trỏ ổ D upstream; runtime dùng memory catalog và giữ nguyên nguồn. Output dưới `src/02_data_quality/artifacts/<run_id>/`; staging `.incomplete`, completion marker ghi cuối, không ghi đè run. Binary/source/venv không tracked Git.

## 2. Artifact registry

| Path trong run | Contract |
| --- | --- |
| `manifest.json`, `COMPLETED.json` | Schema_version1, snapshot/version/gates, source/code/lock/config/output hashes; marker gắn manifest SHA |
| `quality/summary.json`, `quality/quarantine.json`, `quality/report.html` | Check ID/table/severity/status/denominator/violation/coverage; bounded examples; không xóa source |
| `features/movie_features_snapshot.parquet` | Một dòng/movie_key/source snapshot; key unique, numeric finite |
| `features/feature_store.duckdb` | Physical tables `gold_feature_mart`, `trusted_franchise_membership`; consumer mở read_only |
| `features/trusted_franchise_membership.parquet` | Unique pair `(movie_key, franchise_name)`, snapshot/version; đã kiểm title/year |
| `features/feature_catalog.json` | Formula/source/grain/type/unit/NULL/support/coverage/temporal/version và support_outputs |
| `features/temporal_audit.json` | Predictive/as-of NOT_AVAILABLE, approved P04 allowlist rỗng |
| `features/p04_candidate_allowlist.json`, `p04_candidate_features.parquet` | 11 candidates + movie_key/snapshot/version; CANDIDATE_UNVERIFIED, điều kiện theo từng field; physical table cùng tên |
| `drift/ratings/summary.json`, `report.html`, `reference_manifest.json`, `current_manifest.json` | Epoch UTC 2015–2019/2020–2023, full 10-bin KS D/PSI/Wasserstein, hash sample ≤10.000 mỗi cohort và nominal p |
| `drift/reference_manifest.json`, `drift/current_manifest.json` | SQL/filter/movie keys/counts/snapshot; dùng đủ eligible rows, không sampling |
| `drift/summary.json`, `drift/report.html` | KS/PSI/Wasserstein/BH, missingness, bins/config; actual cohorts và NOT_RUN2020 |

`drift/evidently_report.html` sinh khi đủ sample; nếu không, summary ghi NOT_RUN và HTML không tạo broken link. Nguồn này đủ sáu biến. Không xuất `movie_features_asof.parquet` vì thiếu historical observation times; snapshot ingest và ngày phát hành không chứng minh availability trước cutoff.

## 3. Grain và semantics

Canonical movie key là Gold movie_key/TMDB ID, không title hay DataFrame index. Snapshot ID/version đi cùng rows và catalog; không JOIN hai run mà bỏ metadata.

- Ratings/people/genres/franchise aggregate về movie grain trước LEFT JOIN. Kiểm base count và distinct keys để tránh fan-out.
- Ratings có Gold canonical key được giữ. Nếu MovieLens identity đã có nhưng Gold key NULL hoặc khác mapped movie thì build FAIL. Unresolved không có identity được exclude kèm counts; events phải reconcile.
- Finance finite và dương: Silver TMDB trước, strict unique Kaggle title/year fallback. Không chọn MAX chỉ vì FK tồn tại; xuất budget/revenue source labels.
- Title dùng NFKC/casefold/chữ-số, đồng thời đúng năm; không fuzzy remap. Gold franchise rank không phải identity.
- NULL là chưa quan sát/thiếu evidence, không bằng 0. Count zero chỉ khi nhóm/cohort đã quan sát. Đọc support và coverage cùng feature.
- Archive year-only không dùng ngày 01/01 dựng sẵn để tính month/summer/competition; language mặc định của archive không coi là quan sát thật.

## 4. Consumer responsibilities

| Consumer | Input đã xuất | Giới hạn |
| --- | --- | --- |
| P03 | Mart/catalog/quality/drift | Mô tả; kiểm source mix, NULL và coverage |
| P04 | Matrix 11 candidates, candidate policy và temporal audit | Opt-in retrospective; mọi field cần cutoff/history audit để dùng pre-release; outcome/power/prestige không trong candidate X |
| P08 | Trusted mapping 74 pairs trên nguồn này | Dùng movie_key + franchise_name; không dùng original ambiguous ranks/IDs |
| P09 | Snapshot display/fallback | Evaluation cần audit cutoff event/user/item riêng |
| P10 | Reports/catalog/audit/mart | Giữ WARN/NOT_AVAILABLE, không biến thành “100% sạch” |

`inspect_handoff` kiểm hashes, DB/Parquet movie count/key/metadata, membership pair count/FK/metadata. Đây là readability/integrity smoke P02, không sửa module người khác. `predictive_feature_names` từ chối audit chưa VERIFIED hoặc allowlist rỗng.

## 5. Version, errors và phối hợp

Thay grain/formula/type/unit/NULL/temporal policy là breaking change: tăng version và thông báo consumer. Đọc đúng schema/catalog. SHA ledger là local integrity evidence, không signed provider authentication.

Publication chấp nhận quality/features PASS hoặc WARN, đủ registry, source unchanged. Consumer từ chối incomplete, superseded, hash/path mismatch, gate thiếu/unknown/FAIL. WARN cho phép snapshot với diagnostics/exclusions; chưa có availability thì không cho predictive mode.

Bàn giao cả bundle trong nhóm; thành viên consumer tích hợp và ghi run/version vào module của họ. P04 bổ sung history hoặc công khai đổi bài toán/cutoff; không bỏ audit. Xác nhận integration thực và cập nhật báo cáo; smoke P02 không thay bước này. Formula, lineage, support và coverage nằm trong feature catalog; implementation và fixtures nằm trong code/tests P02.


## 6. Consumer dùng output trong Python

Nhận **cả thư mục run**, không bỏ manifest/catalog/audit. Đổi `RUN_ID_THUC` thành ID thực:

```python
import importlib
from pathlib import Path
import duckdb

consumer = importlib.import_module("src.02_data_quality.consumer")
run = Path("src/02_data_quality/artifacts/RUN_ID_THUC")
handoff = consumer.inspect_handoff(run)
print(handoff["rows"], handoff["trusted_franchise_memberships"])
with duckdb.connect(str(run / "features/feature_store.duckdb"), read_only=True) as con:
    print(con.execute("DESCRIBE gold_feature_mart").fetchall())
    frame = con.execute("SELECT movie_key,title,star_power_snapshot,star_power_support_film_person_count FROM gold_feature_mart WHERE star_power_snapshot IS NOT NULL ORDER BY movie_key LIMIT 5").df()
    membership = con.execute("SELECT * FROM trusted_franchise_membership").df()
```

Module bắt đầu bằng số nên dùng importlib. Title không là join key. JOIN nguồn P01 cần catalog local trên máy và snapshot/version đúng; aggregate bridge/ratings trước JOIN để tránh nhân dòng. CLI `consumer --run-dir ... --require-p04` trả exit1 trên snapshot này đúng kỳ vọng, API `predictive_feature_names(run)` cũng từ chối; không đổi candidate thành approved khi chưa có evidence.

## 7. Kết quả nghiệm thu và giới hạn consumer cần giữ

- **96.187 unique movies**, 31 implemented entries/29 meaningful features. Coverage khác nhau; đọc non_null_count và support.
- Quality: **239 checks, 0 fatal, 36 WARN**. 2.783 credit rows ngoài catalog được giữ trong diagnostics.
- Ratings: **32.000.204 = 31.995.478 aggregated + 4.726 unresolved**. Mâu thuẫn Gold/MovieLens identity bị chặn.
- Finance: TMDB trước rồi Kaggle đúng title/year; **3.674 trusted**, 120 mapped rows không đạt policy. Không chứng minh mọi rejected mapping đều sai. Budget có trên 5.525 phim, revenue trên 5.466 phim.
- P08 mapping gồm **74 pairs**; không dùng original franchise ranks làm identity.
- Drift cùng nguồn Kaggle 1980–1989/1990–2001, **1.423/2.053 phim**, sáu metrics đủ sample và Evidently HTML đã sinh. Phép tài chính theo năm phát hành trước/sau 2020 vẫn NOT_RUN vì thiếu coverage; phép rating theo thời điểm đánh giá UTC đã bổ sung riêng. Không kết luận causal/concept drift.
- P04/as-of **NOT_AVAILABLE** do thiếu historical observation evidence. Không có file as-of được chứng nhận hoặc tuyên bố cải thiện R².

Đây là kết quả nguồn đã nghiệm thu, không cam kết mọi snapshot mới cho cùng số. Consumer đã kiểm integrity/portable DB nhưng chưa tích hợp vào mã P03–P10. Source báo cáo LaTeX có P02; bản PDF đã được biên dịch và đối soát chất lượng hoàn chỉnh bằng XeLaTeX. Đọc JSON/manifest của run thực, không chỉ dựa tên folder.

## 8. P04: nhận candidates mà không bỏ temporal audit

11 tên cột: `budget_log1p`, `runtime_minutes`, `release_month_sin`, `release_month_cos`, `is_summer_release`, `genre_count`, `cast_count`, `director_count`, `lead_cast_count`, `competition_density_snapshot`, `budget_per_minute`.

```python
names = consumer.candidate_feature_names(run)  # explicit retrospective opt-in
with duckdb.connect(str(run / "features/feature_store.duckdb"), read_only=True) as con:
    candidates = con.execute("SELECT * FROM p04_candidate_features").df()
X = candidates[names]
keys = candidates[["movie_key", "source_snapshot_id", "feature_version"]]
```

CLI `consumer --run-dir <run> --p04-candidates` kiểm policy/schema/grain/metadata và đối chiếu toàn bộ giá trị candidate Parquet với DB/mart. Không có target trong matrix. Join target riêng bằng movie_key với nguồn và snapshot được audit; ghi rõ số phim có budget/runtime/credits, không dùng 96.187 như số mẫu train đủ dữ liệu. Chia tập thời gian trước khi fit imputer/encoder; giữ NULL. Archive năm-only không được suy ra tháng từ 01/01.

Competition density là lịch hồi cứu, thiếu lịch công bố trước cutoff; budget/runtime/credits cũng thiếu lịch sử quan sát. Vì vậy **candidate không đồng nghĩa approved**: `predictive_feature_names` và `--require-p04` vẫn từ chối. Star/Director Power loại phim mục tiêu bằng leave-one-out nhưng có thể dùng doanh thu phim tương lai, chỉ dùng StudioSimulator như mô tả snapshot phi nhân quả với support/coverage; không tuyên bố tăng R² 8,5% nếu chưa đo trên holdout hợp lệ.

## 9. Rating drift và bản bàn giao đã lược bỏ dữ liệu dòng

Release-02: reference **8.267.082**, current **4.635.230** valid events; KS D full **0,00896569**, PSI **0,00211579**, Wasserstein **0,02230924 điểm**. Sample 10.000 mỗi cohort có nominal p **0,639893**, Evidently PASS, rating monitor PASS theo policy. Pipeline tổng thể WARN do financial/quality diagnostics. Regression cuối **131 passed, 2 skipped**; SHA51 nguồn không đổi. Bundle giải nén độc lập đã cho normal/candidate exit0 và certified prediction exit1.

`rating_timestamp` epoch UTC là trục thời gian, không phải `release_year` hay `rating_date` nguồn. Reference `[2015-01-01,2020-01-01)`, current `[2020-01-01,2024-01-01)`. Bao gồm event chưa ánh xạ TMDB; đếm missing/invalid riêng. KS D, Wasserstein (đơn vị điểm rating, bước 0,5) và PSI dùng histogram đầy đủ 10 mức; PSI pseudocount 0,5 cho cả bin rỗng. SciPy KS p-value và Evidently dùng hash sample tối đa 10.000/cohort. User/phim lặp làm vi phạm độc lập; p chỉ nominal, không chứng minh Covid/streaming gây thay đổi. Dữ liệu dừng tháng 10/2023 nên current không đủ toàn năm.

Bundle Git là derivative đã kiểm integrity, có run_id/manifest/COMPLETED mới và SHA liên kết original run. Feature/DB/report drift giữ nguyên; quality chỉ aggregate, không row examples; không pipeline logs, raw source hoặc ghi chú riêng. Source run gốc không bị sửa. Consumer kiểm hash/size/DB/Parquet trước dùng; checksum không thay thế xác thực nguồn cung cấp.
