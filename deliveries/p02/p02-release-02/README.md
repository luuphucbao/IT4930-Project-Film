# P02 release-02 — Output dùng ngay cho nhóm

**Nguyễn Tất Lê Huy — 20235109.** Feature version 1.1.0, artifact contract 2. Không cần chạy lại nguồn 32 triệu ratings.

- [Bundle ZIP](p02-release-02-team.zip): **8.009.306 bytes**, khoảng 8 MB.
- [Checksum và provenance](p02-release-02-team.zip.sha256.json).
- SHA-256 ZIP: `5cf6660a34956331794dda8192fb459734e622a916f71fac30ed594db4a49237`.
- Folder sau giải nén: `delivery-74fb086ac1ec4ce2ab47`.
- Original run `p02-release-02`, source execution HEAD `8e08475`. Derivative manifest giữ SHA original run; không sửa run gốc. File này không chứng minh integration vào P03–P10.

## 1. Dùng từ repository root

Setup dependency theo [hướng dẫn](../../../docs/02_p02/00_setup.md); nếu chỉ consume thì không cần tải source datasets. Trong PowerShell:

```powershell
$p02Archive = 'deliveries/p02/p02-release-02/p02-release-02-team.zip'
$p02Checksum = Get-Content -LiteralPath ($p02Archive + '.sha256.json') -Raw | ConvertFrom-Json
if ((Get-FileHash -LiteralPath $p02Archive -Algorithm SHA256).Hash.ToLowerInvariant() -ne $p02Checksum.sha256) { throw 'ZIP checksum mismatch' }
# Dùng folder mới; không giải nén đè một run đã dùng.
$p02Destination = 'src/02_data_quality/artifacts/team-release-02'
if (Test-Path -LiteralPath $p02Destination) { throw 'Destination exists; use a fresh folder' }
Expand-Archive -LiteralPath $p02Archive -DestinationPath $p02Destination
$p02Run = Join-Path $p02Destination $p02Checksum.delivery_run_id
./.venv/Scripts/python.exe -m src.02_data_quality.consumer --run-dir $p02Run
./.venv/Scripts/python.exe -m src.02_data_quality.consumer --run-dir $p02Run --p04-candidates
```

Consumer thường/candidate phải exit 0. `--require-p04` phải exit 1 vì chưa chứng nhận historical availability. Đọc [contract bàn giao](../../../docs/02_p02/03_handoff_contract.md) trước JOIN/train.

## 2. Input cho từng thành viên

| Thành viên | File/table | Điều kiện sử dụng |
| --- | --- | --- |
| P03 | `features/movie_features_snapshot.parquet`; DB `gold_feature_mart` | 96.187 unique movies; đọc coverage/NULL/source mix |
| P04 | `features/p04_candidate_features.parquet`; DB `p04_candidate_features` | 11 candidates, không target; retrospective opt-in, chưa approved pre-release |
| P08 | `features/trusted_franchise_membership.parquet`; DB cùng tên | 70 trusted movie/franchise pairs, không dùng original dense_rank làm identity |
| P09 | Snapshot mart/catalog | Descriptive display; evaluation cần cutoff audit riêng |
| P10 | `quality/report.html`, `drift/report.html`, `drift/ratings/report.html`, các Evidently HTML | Giữ WARN/NOT_AVAILABLE và phạm vi sampled/full metrics |

DB chứa bảng vật lý, mở `read_only=True`; không trỏ external Parquet. Khi consume cả run, giữ manifest/COMPLETED/catalog/audit đi cùng dữ liệu. Consumer kiểm checksum và đối chiếu candidate values DB/Parquet/mart.

## 3. Kết quả và giới hạn

- Quality: 219 checks, 0 fatal, 36 WARN; feature mart 29 meaningful features.
- Regression cuối 127 passed, 1 deselected trong 27,29 giây; một test P01 nạp 32M Bronze pandas được thay bằng SQL NULL metadata tương đương. 47 file nguồn không đổi. Bundle thực đã kiểm CRC, scan JSON/HTML và consumer sau giải nén: normal/candidate exit0, certified prediction exit1.
- Rating epoch UTC 2015–2019: 8.267.082 events; 2020–2023: 4.635.230 events. Full KS D 0,00896569; PSI 0,00211579; Wasserstein 0,02230924 điểm. Hash sample 10.000 mỗi cohort: nominal p 0,639893; Evidently 0.7.23 PASS. Không kết luận Covid/streaming gây thay đổi; source dừng 13/10/2023, user/phim lặp và cohort khác độ dài.
- Financial release-year comparison quanh 2020 vẫn NOT_RUN; Kaggle comparison 1980s/1990–2001 chạy riêng. Rating event time không thay cho năm phát hành.
- Approved P04 allowlist rỗng; candidate matrix có điều kiện theo từng field. Star/Director Power chỉ StudioSimulator mô tả hồi cứu, không chứng minh forecast/R² +8,5%.

Đây là bundle đã lược bỏ dữ liệu dòng: quality chỉ aggregates, không bounded_examples, quarantine rows, raw ratings/tags, pipeline logs, working-tree paths hay ghi chú riêng. Feature và drift outputs giữ bytes của run gốc; manifest/quality/COMPLETED được tạo riêng và hashes tính lại. Checksum giúp kiểm integrity, không xác thực nhà cung cấp. Original provenance về source unchanged được giữ từ pipeline; exporter không kiểm lại 47 source datasets.

Exporter hiện tại có kiểm CRC ZIP và publish không ghi đè; export thất bại rollback riêng file vừa tạo. Bundle này đã được tạo bằng revision exporter trước cải thiện phục hồi; bản ZIP thực được giải nén và kiểm lại độc lập.
