# P02 — Setup và chạy pipeline cho thành viên nhóm

## 1. Điều kiện

- Windows PowerShell, Git và Python 3.12 hoặc `uv` trong PATH. Lock P02 dành cho Python 3.12 trên Windows; không bảo đảm nguyên lock trên Linux/macOS.
- Chạy lệnh từ repository root trên branch P02.
- Tải dữ liệu nhóm, đặt đúng paths trong `src/02_data_quality/setup/data_sources.json`: 18 Bronze, 18 Silver, 10 Gold Parquet và `data/movie_lakehouse.duckdb`, tổng 47 files (~1,11 GB).
- [Snapshot nhóm cung cấp](https://drive.google.com/drive/folders/1MYuU2Fk7qcgWVQ2vM-QlYoai5266UZV-). Drive riêng tư cần tài khoản được cấp quyền. Không đổi sharing permissions hoặc chạy lại ingestion P01.

## 2. Môi trường và xác minh nguồn

```powershell
./src/02_data_quality/setup/setup_env.ps1
./.venv/Scripts/python.exe src/02_data_quality/setup/prepare_data.py --verify-only
./.venv/Scripts/python.exe src/02_data_quality/setup/build_local_catalog.py
```

Script tạo `.venv` Python 3.12 nếu chưa có, cài `requirements-p02.lock` với hashes, không sửa global packages. Khi thiếu uv, dùng Python launcher và pip. Venv hiện hữu sai Python/incomplete bị từ chối, không tự xóa. Có thể chọn pip rõ ràng bằng `./src/02_data_quality/setup/setup_env.ps1 -UsePip` (đã chạy thành công trên máy P02).

Cài tiêu chuẩn trong **venv đã tạo**, từ repository root:

```powershell
py -3.12 -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements-p02.in
```

File `.in` là compatibility install, có khoảng phiên bản nên không bảo đảm tái lập chính xác. Bản Windows Python 3.12 nghiệm thu dùng `python -m pip install --require-hashes -r requirements-p02.lock` hoặc setup script. Pip install vào venv hiện hữu không xóa các package ngoài lock; uv sync sẽ đồng bộ đúng tập dependency.

Nếu chỉ cần output, tải và giải nén [bundle đã bàn giao](../../deliveries/p02/p02-release-02/README.md); không cần tải/rerun nguồn 32 triệu ratings. Để chạy consumer vẫn cần DuckDB/PyArrow và các dependency import P02. Evidently chỉ phục vụ dựng báo cáo; khi thiếu package/metadata, metrics lõi vẫn chạy, báo cáo ghi NOT_RUN, test integration riêng được skip có lý do.

Verify-only không tải file thiếu. Sau khi đặt dữ liệu, helper kiểm size/structure và tạo ledger local SHA dưới `src/02_data_quality/artifacts/setup/download_manifest.json`. Ledger đã có thì file thay đổi bị từ chối; đây là local integrity, không ground truth. Có thể chạy helper không có `--verify-only` để tải missing files nếu public Drive cho phép; Drive riêng tư tải bằng tài khoản nhóm rồi verify-only.

DB nguồn có 28 views trỏ ổ D upstream. Không sửa DB nguồn. Helper catalog tạo DB riêng dưới artifacts, cần tạo lại khi đổi checkout; nếu mapping/path khác, dùng `--output` với tên mới thay vì ghi đè. Runner P02 dùng memory views qua Parquet; regression P01 cần catalog local.

## 3. Chạy và kiểm output

```powershell
./.venv/Scripts/python.exe -m src.02_data_quality.run
./.venv/Scripts/python.exe src/02_data_quality/setup/run_checks.py
```

Run in path hoàn tất, ID UTC+random và không ghi đè run cũ. Mặc định DuckDB 2GB/2 threads, Pandera ≤2.000 dòng/bảng, drift ≥100 finite values/cohort. Không nạp32 triệu ratings vào pandas. Memory limit chỉ giới hạn DuckDB, không cả process.

Đổi `RUN_ID_THUC` thành ID vừa in:

```powershell
./.venv/Scripts/python.exe -m src.02_data_quality.consumer --run-dir src/02_data_quality/artifacts/RUN_ID_THUC
```

Run lỗi giữ diagnostics và không có completion marker hợp lệ; thư mục có thể đã mang tên final nếu lỗi xảy ra sau rename. Consumer từ chối run chưa hoàn tất. Xem [hợp đồng bàn giao](03_handoff_contract.md) để dùng output cho module sau.

Regression nghiệm thu: 106 passed, 1 deselected, 10 dependency deprecation warnings. Runner override P01 catalog/utility connection chỉ trong process. Test P01 nạp Bronze vào pandas được thay cùng NULL metadata predicates bằng full SQL trên 18 Bronze, không phải default upstream pytest. Evidence local `src/02_data_quality/artifacts/setup/test_results.json`; lấy kết quả mới từ lần chạy thực.

## 4. Xử lý lỗi và lưu trữ

| Lỗi | Cách xử lý |
| --- | --- |
| Missing source | Đặt đúng file snapshot nhóm, không dựng dữ liệu thay thế |
| SHA/manifest mismatch | Kiểm snapshot/ledger với nhóm; không xóa ledger để bỏ guard |
| DB query lỗi ổ D | Dùng runtime memory views hoặc catalog local |
| Run ID đã tồn tại | Chạy ID mới, không sửa run hoàn tất |
| Gate FAIL | Đọc quality/quarantine/log; không sửa nguồn để ép pass |
| P04 refusal | Thiếu historical availability; đọc temporal audit |

Data, venv, artifacts/reports/binary không commit. Bàn giao cả run cho thành viên được cấp quyền qua kênh dữ liệu nhóm. Không gửi setup catalog chứa paths máy mình; mỗi người tự tạo.
