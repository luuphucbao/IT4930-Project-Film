# P02 — Setup và chạy pipeline cho thành viên nhóm

## 1. Điều kiện

- Windows PowerShell, Git và `uv` trong PATH. Lock P02 dành cho Python 3.12 trên Windows; không bảo đảm nguyên lock trên Linux/macOS.
- Chạy lệnh từ repository root trên branch P02.
- Tải dữ liệu nhóm, đặt đúng paths trong `src/02_data_quality/setup/data_sources.json`: 18 Bronze,18 Silver,10 Gold Parquet và `data/movie_lakehouse.duckdb`, tổng47files (~1,11GB).
- [Snapshot nhóm cung cấp](https://drive.google.com/drive/folders/1MYuU2Fk7qcgWVQ2vM-QlYoai5266UZV-). Drive riêng tư cần tài khoản được cấp quyền. Không đổi sharing permissions hoặc chạy lại ingestion P01.

## 2. Môi trường và xác minh nguồn

```powershell
./src/02_data_quality/setup/setup_env.ps1
./.venv/Scripts/python.exe src/02_data_quality/setup/prepare_data.py --verify-only
./.venv/Scripts/python.exe src/02_data_quality/setup/build_local_catalog.py
```

Script tạo `.venv` Python3.12 nếu chưa có, sync `requirements-p02.lock` với hashes, không sửa global packages. Cần có `uv` trước khi chạy; venv hiện hữu sai Python bị từ chối, không tự xóa.

Verify-only không tải file thiếu. Sau khi đặt dữ liệu, helper kiểm size/structure và tạo ledger local SHA dưới `src/02_data_quality/artifacts/setup/download_manifest.json`. Ledger đã có thì file thay đổi bị từ chối; đây là local integrity, không ground truth. Có thể chạy helper không có `--verify-only` để tải missing files nếu public Drive cho phép; Drive riêng tư tải bằng tài khoản nhóm rồi verify-only.

DB nguồn có28views trỏ ổD upstream. Không sửa DB nguồn. Helper catalog tạo DB riêng dưới artifacts, cần tạo lại khi đổi checkout; nếu mapping/path khác, dùng `--output` với tên mới thay vì ghi đè. RunnerP02 dùng memory views qua Parquet; regressionP01 cần catalog local.

## 3. Chạy và kiểm output

```powershell
./.venv/Scripts/python.exe -m src.02_data_quality.run
./.venv/Scripts/python.exe src/02_data_quality/setup/run_checks.py
```

Run in path hoàn tất, ID UTC+random và không ghi đè run cũ. Mặc định DuckDB2GB/2threads, Pandera≤2.000dòng/bảng, drift≥100finitevalues/cohort. Không nạp32Mrating vào pandas. Memory limit chỉ giới hạn DuckDB, không cả process.

Đổi `RUN_ID_THUC` thành ID vừa in:

```powershell
./.venv/Scripts/python.exe -m src.02_data_quality.consumer --run-dir src/02_data_quality/artifacts/RUN_ID_THUC
```

Run lỗi giữ `.incomplete` và diagnostics; consumer từ chối thiếu marker hợp lệ. Xem [hợp đồng bàn giao](03_handoff_contract.md) để dùng output cho module sau.

Regression nghiệm thu106passed,1deselected,10dependencydeprecationwarnings. Runner overrideP01 catalog/utilityconnection chỉ trongprocess. TestP01 nạpBronzepandas được thay cùng NULLmetadata predicates bằng fullSQL18Bronze, không phải defaultupstreampytest. Evidence local `artifacts/setup/test_results.json`; lấy kết quả mới từ lần chạy thực.

## 4. Xử lý lỗi và lưu trữ

| Lỗi | Cách xử lý |
| --- | --- |
| Missing source | Đặt đúng file snapshot nhóm, không dựng dữ liệu thay thế |
| SHA/manifest mismatch | Kiểm snapshot/ledger với nhóm; không xóa ledger để bỏ guard |
| DB query lỗi ổD | Dùng runtime memory views hoặc catalog local |
| Run ID đã tồn tại | Chạy ID mới, không sửa run hoàn tất |
| Gate FAIL | Đọc quality/quarantine/log; không sửa nguồn để ép pass |
| P04 refusal | Thiếu historical availability; đọc temporal audit |

Data,venv,artifacts/reports/binary không commit. Bàn giao cả run cho thành viên được cấp quyền qua kênh dữ liệu nhóm. Không gửi setupcatalog chứa paths máy mình; mỗi người tự tạo.
