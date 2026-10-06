# P02 — Data Quality, Drift & Feature Store

Nguyễn Tất Lê Huy — MSSV **20235109**. Implementation đã có, dùng nguồn P01 được nhóm cung cấp; output riêng, không sửa nguồn.

| File | Trách nhiệm |
| --- | --- |
| `runtime.py` | Config, source/hash registry, memory catalog, publication và completion verification |
| `contracts.py` | 18 Silver schema/grain/domain, bounded Pandera |
| `governance.py` | Full SQL quality, severity, quarantine, gate và reports |
| `features.py`, `sql/movie_features_snapshot.sql` | Canonical finance/ratings/mapping, movie-grain features, support/catalog/audit, physical DB |
| `drift.py` | Actual cohorts, KS/PSI/Wasserstein/BH, missingness, Evidently HTML |
| `run.py` | Quality → features → drift → source verify → publish |
| `consumer.py` | Completed bundle hashes, DB/Parquet/membership checks, P04 refusal |
| `setup/` | Windows environment, manifest/ledger, local catalog, inventory và regression runner |

Từ repository root:

```powershell
.\.venv\Scripts\python.exe -m src.02_data_quality.run
.\.venv\Scripts\python.exe -m src.02_data_quality.consumer --run-dir src/02_data_quality/artifacts/<run_id>
.\.venv\Scripts\python.exe src/02_data_quality/setup/run_checks.py
```

Đổi `<run_id>` thành ID thật; không dùng lại ID hoàn tất. Setup [00](../../docs/02_p02/00_setup.md). Runtime đọc Parquet qua memory catalog, không truy external paths hỏng của DB gốc.

Snapshot **96.187 phim, 29 meaningful/31 implemented features**. P04/as-of **NOT_AVAILABLE** do thiếu historical availability. Trusted P08 mapping xuất riêng; DB physical tables portable. NULL/coverage/support/WARN là phần contract cần giữ.

[Setup](../../docs/02_p02/00_setup.md) hướng dẫn môi trường và chạy pipeline. [Hợp đồng bàn giao](../../docs/02_p02/03_handoff_contract.md) chỉ cách dùng output làm input cho module sau, schema/version và giới hạn. Chưa xác minh integration vào mã của thành viên khác.
