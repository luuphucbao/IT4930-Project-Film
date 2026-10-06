# P02 — Hợp đồng bàn giao đã triển khai

**Interface 1.0.0 đã triển khai; consumer smoke được thực hiện trong P02.** Chưa xác nhận tích hợp vào mã P03/P04/P08/P09/P10. Lệnh chuẩn bị và chạy pipeline xem [setup](00_setup.md).

## 1. API và phạm vi

- `MovieDataQualityGovernance(connection, output_dir, sample_rows=2000).run()`: registry 18 Silver contracts, full SQL, JSON/HTML và quarantine diagnostics.
- `CinematicFeatureStore(connection, output_dir, snapshot_id, feature_version="1.0.0").build()`: canonical features, catalog, temporal audit, Parquet và physical DB riêng.
- `MovieDriftMonitor(connection, output_dir, snapshot_id, min_samples=100).run()`: cần trusted Kaggle TEMP tables do feature builder chuẩn bị trong cùng connection.
- CLI: `python -m src.02_data_quality.run`, rồi `python -m src.02_data_quality.consumer --run-dir <path>`.

Nguồn là Parquet đã verify theo ledger 47 files. DB gốc có 28 external views trỏ ổ D upstream; runtime dùng memory catalog và giữ nguyên nguồn. Output dưới `src/02_data_quality/artifacts/<run_id>/`; staging `.incomplete`, completion marker ghi cuối, không ghi đè run. Binary/source/venv không tracked Git.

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
| P04 | Temporal audit/refusal API | Snapshot chưa approved; budget/runtime candidates vẫn cần historical evidence; outcome/power/prestige không vào X pre-release |
| P08 | Trusted mapping 70 pairs trên nguồn này | Dùng movie_key + franchise_name; không dùng original ambiguous ranks/IDs |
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
- Quality: **219 checks, 0 fatal, 36 WARN**. 2.783 credit rows ngoài catalog được giữ trong diagnostics.
- Ratings: **32.000.204 = 31.995.478 aggregated + 4.726 unresolved**. Mâu thuẫn Gold/MovieLens identity bị chặn.
- Finance: TMDB trước rồi Kaggle đúng title/year; **3.476 trusted**, 294 mapped rows không đạt policy. Không chứng minh mọi rejected mapping đều sai. Budget có trên 3.786 phim, revenue trên 3.714 phim.
- P08 mapping gồm **70 pairs**; không dùng original franchise ranks làm identity.
- Drift cùng nguồn Kaggle 1980–1989/1990–2001, **1.423/2.053 phim**, sáu metrics đủ sample và Evidently HTML đã sinh. Phép trước/sau 2020 NOT_RUN; không kết luận causal/concept drift.
- P04/as-of **NOT_AVAILABLE** do thiếu historical observation evidence. Không có file as-of được chứng nhận hoặc tuyên bố cải thiện R².

Đây là kết quả nguồn đã nghiệm thu, không cam kết mọi snapshot mới cho cùng số. Consumer đã kiểm integrity/portable DB nhưng chưa tích hợp vào mã P03–P10. Source báo cáo LaTeX có P02; PDF mới chưa compile/xác minh do host lỗi môi trường. Đọc JSON/manifest của run thực, không chỉ dựa tên folder.
