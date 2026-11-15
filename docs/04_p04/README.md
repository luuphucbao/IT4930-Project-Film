# Hướng dẫn bàn giao và sử dụng — P04

**Chuyên đề:** Dự báo doanh thu phòng vé và phân loại phim sinh lời cao.  
**Phụ trách:** Nguyễn Đức Nguyên — MSSV 202416305.

**Trạng thái:** Đã chọn bản GBDT `commit3_classifier_baseline_guard` để bàn giao tại `deliveries/p04/p04-release-01/`; `BoxOfficePredictor()` mặc định dùng bản này. Còn hai yêu cầu F1 chưa đạt. Chưa đánh giá trên dữ liệu độc lập mới; test hồi cứu đã được xem trong thử nghiệm trước.

Kết quả đang bàn giao nằm tại `selected_model`, `commit3_candidate` và các trường `revenue`/`roi` ngoài cùng trong [JSON validation](ket_qua_validation.json). Sáu hình trong `figures/` đã cập nhật theo mô hình này. Kết quả cũ được giữ tại `legacy_pre_commit4`; phần thân [báo cáo cũ](BAO_CAO_P04.md), [tổng quan nghiên cứu](TONG_QUAN_NGHIEN_CUU.md) và [chương LaTeX](chapter_p04.tex) còn là đối chứng lịch sử, cần đồng bộ ở bước báo cáo cuối.

## Tiến độ sửa theo kế hoạch nhóm trưởng

### Commit 5 — kiểm thử dữ liệu và hợp đồng bàn giao

Chạy tại thư mục gốc:

```bash
./.venv/Scripts/python.exe -m pytest tests/test_04_box_office_prediction -q
```

Cấu hình `tests/test_04_box_office_prediction/pytest.ini` tắt cache tùy chọn của pytest để tránh lỗi quyền ghi giữa các phiên Windows và coi warning là lỗi; không cần thêm cờ dòng lệnh. Không tắt hoặc che cảnh báo kiểm thử. Test tạm sử dụng `artifacts/pytest_tmp/` đã được Git bỏ qua.

- **Nguồn và đặc trưng:** kiểm tra tự giải nén P02, đọc lại không sửa ZIP/cache, lịch sử `year < t`, CPI/thể loại và tiền xử lý chỉ học train.
- **Tương thích 11 cột P02 cũ:** `predict()` ánh xạ `competition_density_snapshot` sang `competition_density`; từ chối truyền cả hai tên. Cột mở rộng chưa có vẫn được điền theo train, không tự đoán năm/CPI/lịch sử. Chấp nhận schema cũ không bảo đảm chất lượng bằng dữ liệu đầy đủ.
- **Zero-config:** kiểm tra bản sao tối thiểu chỉ có runtime và ZIP, không có `artifacts/training/` hoặc dữ liệu nguồn, chạy bằng Python `-I`.
- **P09/P10:** kiểm tra số chiều và tính cộng TreeSHAP cho bốn nhiệm vụ; đủ trường doanh thu/P10/P90/ROI và xác suất, thứ tự xác suất, JSON hợp lệ.
- **Bàn giao:** kiểm tra CRC, checksum ZIP/model/runtime, dự đoán sau giải nén; ZIP hoặc model bị sửa phải bị từ chối.

Kiểm tra nội bộ công việc 5: **252 test pass, mã thoát 0**, với warning được coi là lỗi. Chỉ có sửa tương thích tên cột trong runtime; không huấn luyện lại hoặc thay trọng số. ZIP/checksum được cập nhật tương ứng. Kết quả kiểm thử công việc 5 được ghi tại `commit5_verification` trong JSON validation; bằng chứng `pipeline.acceptance_verification` giữ lịch sử chạy công việc 4. Hai tiêu chí F1 chưa đạt vẫn giữ nguyên.

### Commit 4 — pipeline một lệnh và sáu biểu đồ thực nghiệm

Chạy từ thư mục gốc, sau khi cài `requirements-p04.txt`:

```bash
./.venv/Scripts/python.exe -m src.04_box_office_prediction.run_all
```

Lệnh thực hiện đủ sáu bước: tìm/giải nén dữ liệu, kiểm định và kiểm toán lịch sử, temporal CV/Optuna, lưu phương án, xuất hình, đóng gói ZIP và SHA-256. Mặc định cho phép ghi đè. Chạy lại cùng nguồn/cấu hình/code dùng checkpoint có checksum; đổi dữ liệu hoặc code huấn luyện sẽ huấn luyện lại. `--force-retrain` buộc tính lại; `--no-overwrite` từ chối ghi đè.

Các đầu ra để nghiệm thu:

- `src/04_box_office_prediction/artifacts/training/`: `training_plan.joblib`, `model_selection.json`, `validation_predictions.csv`, `roi_predictions.csv` và `pipeline_summary.json` (sinh tại máy, không đưa lên Git).
- `ket_qua_validation.json` → `pipeline`: nguồn và fingerprint, kiểm toán, quá trình tìm tham số, so sánh bảy họ mô hình, bootstrap 95%, gain/permutation và quyết định giữ/thay mô hình.
- `figures/` và `src/04_box_office_prediction/outputs/figures/`: sáu PNG giống nhau, kiểm tra metadata 300 DPI và kích thước pixel.
- `deliveries/p04/p04-release-01/`: ZIP cập nhật cùng checksum; pipeline kiểm tra suy luận và TreeSHAP bốn nhiệm vụ bằng runtime giải nén chạy độc lập.

PR/ROC dùng nhãn ROI thật; ngưỡng lấy từ train. Khoảng benchmark bootstrap theo khối năm validation, không phải các lượt huấn luyện độc lập. What-if và chẩn đoán phần dư không chứng minh tác động nhân quả hoặc lợi ích riêng của CPI/thể loại. Chốt thay thế bảo vệ các chỉ số của bản đã chọn, nhưng sử dụng validation đã xem nhiều lần nên vẫn là kiểm tra hồi cứu. Pipeline không nạp test.

Kiểm tra nội bộ: **244 test pass**, không warning; hai lượt pipeline liên tiếp mã thoát 0. Cả 646 dòng dự đoán validation giữ nguyên so với bản đã chọn trước Commit 4. Xem `pipeline.acceptance_verification` trong JSON; đây là bằng chứng kiểm tra tại môi trường hiện tại, chờ người phụ trách tự nghiệm thu.

Tự nghiệm thu: chạy lệnh trên **hai lần**, kiểm tra cả hai kết thúc `HOAN TAT 6/6`, mã thoát 0; mở sáu ảnh và JSON để đối chiếu. Kiểm thử code chạy riêng:

```bash
./.venv/Scripts/python.exe -m pytest tests/test_04_box_office_prediction -q -p no:cacheprovider
```

### Commit 3 — cải thiện tiếp, còn hai so sánh F1 chưa đạt

Đã kiểm chứng suy luận raw/numeric, TreeSHAP thật bốn nhiệm vụ và gói ZIP chạy độc lập ngoài repo. Trọng số được chọn nằm trong `src/04_box_office_prediction/artifacts/commit3_classifier_baseline_guard/` và đã đóng vào ZIP bàn giao. **238 test P04 đạt**, không warning với `-p no:cacheprovider`; xem `commit3_candidate.unit_tests` trong JSON.

| Chỉ số validation | ZIP trước Commit 3 | Trước lượt cải thiện | Bản được chọn |
| --- | ---: | ---: | ---: |
| RMSE log doanh thu | 0,9000 | 0,8083 | 0,7875 |
| R² log doanh thu | 0,4753 | 0,5768 | 0,5982 |
| MAE (triệu USD) | 91,04 | 85,87 | 83,43 |
| MdAPE | 48,03% | 43,67% | 45,21% |
| MAPE | 81,61% | 103,63% | 84,91% |
| F1 bom tấn | 0,5724 | 0,6372 | 0,6275 |
| Average precision bom tấn | 0,5745 | 0,6823 | 0,6853 |
| ROC-AUC bom tấn | 0,6559 | 0,7376 | 0,7435 |

LightGBM Huber học phần dư sau `0.75 * log1p(budget)`, rồi cộng lại thành phần ngân sách khi suy luận. CatBoost được thử trọng số thời gian/nguồn. Các hệ số và ngưỡng chọn từ train OOF/forward train, không dùng nhãn validation để chọn; không đổi nhãn, split hoặc loại phim. Prior Ridge/Logistic chỉ học year < t. SHAP giải thích phần dư của cây, không bao gồm xu thế ngân sách và smearing.

**Bảng đối chiếu số đạt 19/21 phép so sánh = 90,48%**, gồm 3 kiểm tra hồi quy và 18 so sánh AP/ROC-AUC/F1 với hai baseline ở ba ngưỡng ROI. Đây không phải độ chính xác dự đoán hay tỷ lệ hoàn thành toàn dự án. Hồi quy vượt Ridge và có p thô OOF=0,03734; kiểm định thăm dò sau nhiều lần chọn, chưa hiệu chỉnh đa so sánh, không xác nhận độc lập.

Hai so sánh chưa đạt: F1 hòa vốn 0,9513 bằng toàn dương; F1 bom tấn 0,6275 dưới Logistic 0,6483. ROI ≥ 1 đạt cả sáu so sánh, F1=0,8267. `performance_passed=false`; bản này được người phụ trách chọn làm default với các giới hạn đã ghi nhận. Chưa hoàn thành toàn bộ nghiệm thu hiệu năng Commit 3. Không kết luận mọi chỉ số tốt hơn: MdAPE/F1 bom tấn kém ứng viên trước, MAPE/precision bom tấn vẫn kém ZIP trước Commit 3.

Không nạp lại test. Validation được xem nhiều lần; phân bố thời gian và tỷ lệ nhãn khác train. Metadata/CPI vẫn mang tính snapshot hồi cứu. Khoảng quantile/CQR giữ từ nguồn, coverage validation 86,38%, không bảo đảm tương lai. Biểu đồ đã đồng bộ ở Commit 4; tích hợp Dashboard/P09 và chương báo cáo còn thuộc các bước sau.

Xem [JSON kết quả](ket_qua_validation.json): `commit3_candidate.acceptance_comparisons` liệt kê từng phép so sánh; `weight_study`/`revenue_target_study` ghi lựa chọn và `research_history` giữ đối chứng. Các trường `revenue`/`roi` cấp ngoài cùng vẫn thuộc ZIP bàn giao. [README mã nguồn](../../src/04_box_office_prediction/README.md#commit-3--ứng-viên-hiện-tại-và-nghiệm-thu) có lệnh tái lập/nghiệm thu và cách gọi ứng viên.

### Lượt tối ưu mới nhất của Commit 3

Đã thử ngưỡng sau Platt/PAV, ngưỡng theo nhóm ngân sách và 48 trial phân loại. Hai nhánh ngưỡng làm F1 hòa vốn giảm bị loại. Ứng viên mới chọn LightGBM cho hòa vốn: AP **0,95527 → 0,95644**, ROC-AUC **0,67264 → 0,67692**, Brier **0,09604 → 0,09073**. F1 vẫn bằng bản mốc; hồi quy, khoảng dự báo và đầu ra ROI cao/bom tấn giữ nguyên từng giá trị trên toàn bộ 646 phim validation.

**19/21 phép so sánh vẫn đạt; chưa đạt 100%.** Các tiêu chí chưa đạt không bị đổi baseline hoặc đánh dấu pass. Đã sửa cách diễn giải nguồn: 26/1.604 là nhãn cohort `tmdb_historical` của P03; đối chiếu khóa/tên/năm trong Gold xác minh được **953 phim OOF / 1.617 phim train có catalog TMDB hỗ trợ**. Coverage catalog không chứng nhận thời điểm thông tin được biết. Xem `diagnostics`, `deep_refinement` trong [JSON kết quả](ket_qua_validation.json). Các nhánh kém hơn không được dùng thay bản đã chọn.

Đã thử sâu hơn: prior doanh thu phi tuyến, OOF mở rộng 2.814 phim, stack tài chính, Logistic teacher với cây đơn điệu, trọng số và calibration theo catalog đã xác minh. Nhánh trọng số tăng AP/ROC hòa vốn lên **0,95722 / 0,68638**, nhưng Brier xấu hơn bản mốc (**0,09552 > 0,09073**). Nhánh calibration còn Brier 0,09208 và làm F1 bom tấn giảm còn **0,61761**. Các nhánh không vượt lựa chọn trong train hoặc làm giảm chỉ số được giữ làm đối chứng, không thay ứng viên mốc.

Chốt thay thế mới bảo vệ AP/ROC/F1/Brier/log loss ở cả ba nhiệm vụ, cùng các tiêu chí nghiệm thu đang đạt. Tài chính P03 và Gold trùng giá trị trên 2.912 cặp phim trước cách ly định danh, `year <= 2001`; không có căn cứ sửa nhãn từ các bảng này để tăng F1. Việc trùng nhau không xác nhận độc lập tính đúng của nguồn. [README mã nguồn](../../src/04_box_office_prediction/README.md#nghiên-cứu-sâu-hơn-giữ-bản-mốc-hai-tiêu-chí-f1-vẫn-thiếu) ghi các nhánh và lệnh tái lập. Kết quả giữ lại vẫn là bảng ở trên; còn thiếu hai yêu cầu F1.

### Dùng bản đã chọn sau khi clone

```bash
python -m pip install -r src/04_box_office_prediction/requirements-p04.txt
```

```python
import importlib
import shap

P = importlib.import_module("src.04_box_office_prediction.predictor").BoxOfficePredictor
p = P()
print(p.predict_one_raw({"year": 2009, "budget_usd": 12_000_000,
    "runtime_minutes": 110, "release_month": 6, "genre": "Action", "mpaa": "PG-13"}))
tree, X, names = p.get_tree_explainer_bundle("revenue")
explanation = shap.TreeExplainer(tree)(X)
```

Không cần giải nén hoặc có dữ liệu P01–P03 để suy luận. ZIP và model được kiểm tra checksum. Default ưu tiên ZIP, còn đường dẫn model tường minh chọn đúng file người gọi cung cấp. `year` bắt buộc; năm chưa có CPI trong bundle phải truyền `cpi_multiplier`. `high_roi_score`/`prob_high_roi` ứng với ROI ≥ 1; bom tấn dùng `prob_blockbuster` và `is_blockbuster_pred`.

SHA model nguồn, SHA ZIP, trạng thái nghiệm thu và giới hạn nằm trong `selected_model`, `commit3_candidate` của JSON; manifest trong ZIP có cùng chỉ số và các tiêu chí còn thiếu. Các hướng dẫn và số liệu v1 phía dưới được giữ để tái lập lịch sử, không đại diện bản GBDT mới.

### Commit 1–2

Đã nghiệm thu bước 1 trên Windows/Python 3.12.14 (môi trường và định vị dữ liệu): cài requirements P04 trong venv mới thành công, `pip check` không có xung đột, **174 test đạt**. Khi chặn import Optuna, pytest vẫn thu thập đủ 174 test. Bản sao mô phỏng repo mới với P03 và ZIP P02 tự giải nén, đọc được **4.208 / 96.187 dòng**; các số này chỉ mô tả snapshot hiện tại.

P04 tự tìm bản P02 đã giải nén hoặc giải nén ZIP bàn giao vào cache riêng; không phụ thuộc tên run cố định. Bảng P03 và `er_suspects.csv` có nguồn dự phòng trong cùng snapshot. `open_gold_catalog()` mở sáu bảng Gold P01 trực tiếp từ Parquet qua DuckDB trong bộ nhớ, chuẩn bị cho bước đặc trưng. Nguồn tùy chỉnh bị thiếu sẽ báo lỗi, không thay bằng dữ liệu mặc định. Chưa nghiệm thu Python 3.10/3.11 hoặc hệ điều hành khác. Xem chi tiết trong [README mã nguồn](../../src/04_box_office_prediction/README.md).

Các số liệu nghiên cứu v1 bên dưới giữ làm đối chứng; mục 5 hướng dẫn ZIP v2 hiện tại. `run_all.py` đã thay số liệu minh họa bằng dự đoán và nhãn thật của mô hình đang bàn giao. Predictor đã bỏ khoảng/xác suất suy từ sai số cố định của prototype: bundle cũ trả `None` cho phần này, bundle v2 dùng các mô hình/hiệu chỉnh đã huấn luyện. Dashboard và P09 còn dùng mô hình phòng vé thay thế, chưa nối bundle P04 thật.

Commit 2 đã bổ sung chế độ `experiments --prepare-features`: ghép metadata P03/Gold, mã hóa 19 thể loại cùng nhóm other, MPAA/thị trường, CPI năm gốc 2024 và encoder lịch sử nhân sự/hãng/franchise. Bộ X này đã được dùng trong GBDT được chọn ở Commit 3. Snapshot có 74 cột, train 2.898 phim và validation 646; không đánh giá test. Thiếu thể loại giảm **43,58% → 0%**; mùa vụ còn **2 phim = 0,0690%**, đạt **<0,1%**. Một tháng được bổ sung từ AFI sau đối chiếu IMDb/tên/đạo diễn/năm, đánh dấu rõ là tháng phát hành Mỹ làm proxy cho thị trường Nhật đang thiếu; hai phim lệch năm vẫn giữ thiếu. Xem [bảng bằng chứng nguồn](release_date_evidence.csv) và [README mã nguồn — Commit 2](../../src/04_box_office_prediction/README.md#commit-2--đặc-trưng-đa-nguồn-và-lịch-sử).

Encoder chỉ dùng phim train có `year < t`, kể cả khi biến đổi chính train, và không học từ validation khi transform. Đã chạy kiểm tra trên mọi phim train/từng năm: xóa hoặc thay đổi toàn bộ nhãn doanh thu từ năm t trở đi không làm đổi các thống kê lịch sử (sai khác 0); `acceptance_checks.passed=true` trong báo cáo local `artifacts/commit2_verified/feature_preparation.json`. Tên người trùng nhiều ID không bị ghép tùy ý; phim Silver phải khớp tên/năm để thêm franchise. CPI thực tế, lịch cạnh tranh và các snapshot metadata vẫn mang tính hồi cứu; chưa chứng nhận khả năng dùng trước công chiếu. **187 test P04 đạt**. Lỗi quyền ghi `%TEMP%` khi chạy test đã được xử lý bằng fixture tạm riêng trong artifacts P04. Chưa có chỉ số mô hình mới để kết luận cải thiện dự báo.

## 1. Sản phẩm hiện có

| File | Chức năng |
| --- | --- |
| `src/04_box_office_prediction/config.py` | Đường dẫn đầu vào và mốc chia theo năm. |
| `src/04_box_office_prediction/data.py` | Chọn phim lịch sử, tách đặc trưng và mục tiêu, chia tập. |
| `src/04_box_office_prediction/data_checks.py` | Báo cáo chất lượng, độ thiếu, cảnh báo định danh và kiểm tra đặc trưng P02. |
| `src/04_box_office_prediction/preprocessing.py` | Tạo bộ điền trung vị và cột đánh dấu giá trị thiếu. |
| `src/04_box_office_prediction/predictor.py` | Nạp bundle, chuyển thông tin phim thành đặc trưng P02 và dự đoán. |
| `src/04_box_office_prediction/delivery.py` | Đóng gói mô hình, mã dự đoán, manifest và checksum để bàn giao. |
| `src/04_box_office_prediction/baseline.py` | Huấn luyện Dummy và Ridge, đánh giá trên validation. |
| `src/04_box_office_prediction/classification.py` | Tạo nhãn ROI và đánh giá baseline phân loại. |
| `src/04_box_office_prediction/experiments.py` | So sánh mô hình và chạy phương án huấn luyện hồi cứu theo các fold thời gian. |
| `src/04_box_office_prediction/history_audit.py` | Khảo sát lịch sử Star Power và franchise. |
| `src/04_box_office_prediction/tuning.py` | Thử Optuna cho Huber trên các giai đoạn train. |
| `src/04_box_office_prediction/classification_selection.py` | Chọn ngưỡng và mô hình phân loại theo thời gian. |
| `src/04_box_office_prediction/error_analysis.py`, `feature_importance.py` | Phân tích sai số và đóng góp đặc trưng. |
| `src/04_box_office_prediction/requirements-p04.txt` | Các phiên bản thư viện bổ sung đã dùng. |
| `src/04_box_office_prediction/inspect_data.py` | Chạy kiểm tra và các thử nghiệm hiện tại. |
| `tests/test_04_box_office_prediction/` | Kiểm thử tạo nhãn ROI, chọn ngưỡng, chia dữ liệu và xử lý thiếu. |

## 2. Chạy kiểm tra dữ liệu

Trước tiên chuẩn bị dữ liệu P01, P03 và giải nén gói P02 theo hướng dẫn liên kết ở mục 4. Từ thư mục gốc, dùng môi trường Python đã tạo:

Git Bash trên Windows:

```bash
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe -m pip install -r src/04_box_office_prediction/requirements-p04.txt
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.inspect_data
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q
```

Chương trình kiểm tra bàn giao P02, đọc bảng P03, đối chiếu định danh, chia dữ liệu, xử lý thiếu và đánh giá mô hình hồi quy, phân loại trên validation. Các bảng và mô hình nằm trong bộ nhớ; lệnh chưa lưu mô hình. Đường dẫn P02 và mốc năm mặc định nằm trong `config.py`.

Requirements P04 ghi các phiên bản đã dùng trên máy phát triển; chưa kiểm thử cài đặt mới trên mọi hệ điều hành và phiên bản Python. Gói suy luận đã được thử trong venv Python 3.12.14 mới trên cùng máy Windows, cài offline từ cache; chưa thử tải từ Internet hay cài trên máy khác. Chương trình có 25 lượt thử Optuna và cần thư viện tương ứng. Để chạy thêm so sánh các mô hình qua ba giai đoạn train, thêm `--model-selection` vào lệnh `inspect_data`; mỗi mô hình được tối ưu 10 lượt, ngẫu nhiên được cố định.

Các nghiên cứu cải thiện riêng chỉ nạp train và validation, không đánh giá test:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --feature-study
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --loss-study
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --roi-study
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --history-study
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --franchise-study
```

Chạy `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --paired-revenue-study` để khảo sát LightGBM so với Random Forest và Ridge bằng sai số ghép cặp trong ba fold train. Đây là kiểm định thăm dò, không dùng nhãn validation/test; các giả định và kết quả được trình bày trong [báo cáo P04](BAO_CAO_P04.md).

Các so sánh bổ sung chỉ dùng nhãn train và không đổi bundle:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --regression-robust-study
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.classification_selection --forward-threshold-study
```

Lệnh đầu so sánh Ridge và spline theo RMSE log lẫn MAE USD qua ba fold. Lệnh thứ hai so sánh Logistic thường và cân bằng lớp, chọn ngưỡng từ các dự đoán ngoài mẫu của fold trước. Các fold đã được khảo sát nhiều lần; đây không phải đánh giá độc lập.

Hai lệnh `--history-study` và `--franchise-study` là khảo sát hồi cứu riêng ngoài 11 candidate P02, không thêm đặc trưng vào pipeline chính. Số 0 franchise chỉ là không thấy phim trước trong mapping hiện có; không có mapping được giữ thiếu.

Trên snapshot đã kiểm tra, Huber ban đầu đạt MAE log **0,6732**, RMSE log **0,8822**, R² log **0,4959** trên 646 phim validation. Huber chọn bằng Optuna qua ba giai đoạn train nội bộ đạt RMSE log **0,8972**, R² log **0,4785** trên validation. Đây là kết quả thực nghiệm hồi cứu.

Phân loại dùng ROI = (revenue - budget) / budget ≥ 2,5. Logistic với ngưỡng 0,25 chọn theo F1 trên train nội bộ đạt precision **0,4960**, recall **0,6981**, F1 **0,5799**, average precision **0,5699** trên validation. Mốc dự đoán tất cả phim ROI cao đạt F1 **0,5818**; cần cân nhắc số phim bỏ sót và chọn nhầm. Cột `pr_auc` trong một số đầu ra là `average_precision_score`.

So sánh Optuna 10 lượt/mô hình trên ba giai đoạn train cho RMSE trung bình: Huber ban đầu **1,3449**, Huber tối ưu **1,3225**, LightGBM **1,3401**, CatBoost **1,3194**. CatBoost đứng đầu theo quy tắc chọn trên train, nhưng trên validation đạt RMSE **0,9177**, so với **0,8822** của Huber ban đầu. Phân loại chọn Logistic theo average precision trung bình trên train **0,4052**; validation đạt average precision **0,5696** và F1 **0,5790** ở ngưỡng 0,25. Mô hình và ngưỡng dùng cùng các giai đoạn nội bộ để chọn, nên điểm nội bộ có thể lạc quan.

Phương án Huber ban đầu và Logistic với ngưỡng 0,25 đã được đánh giá trên **492 phim test hồi cứu**: Huber có MAE log **0,7283**, RMSE log **1,0298**, R² log **0,4883**; Logistic đạt precision **0,6263**, recall **0,6331**, F1 **0,6297**, average precision **0,6952** (TN 109, FP 105, FN 102, TP 176). Tỷ lệ ROI cao trên test là 278/492; dự đoán tất cả ROI cao có F1 khoảng **0,7221** nhưng không nhận diện phim ROI thấp. Vì test đã được xem, việc thay đổi mô hình sau đó cần ghi nhận giới hạn khi đánh giá lại; nên tìm dữ liệu độc lập mới cho đánh giá cuối tiếp theo.

### Nghiên cứu cải thiện trên train và validation

- Train có 2.574/2.898 phim archive; validation là 646 phim TMDB lịch sử. Tám đặc trưng cùng thiếu ở khoảng 43,6% train và không thiếu trong validation. Chênh lệch nguồn, thời gian và độ thiếu cùng tồn tại, chưa chứng minh nguyên nhân sai số.
- 15 phim Huber sai lớn trên validation khớp tên, năm, ngân sách và doanh thu giữa P03 và TMDB Silver; không tìm thấy dòng Kaggle/OMDb theo cùng ID. Các nguồn này có liên hệ, nên chưa xác minh độc lập hoặc kết luận phim sai để loại bỏ.
- Thử tương tác bậc hai, bỏ cột cạnh tranh, trọng số thời gian và chỉ huấn luyện phim đủ đặc trưng. Trên ba giai đoạn train, Ridge đủ 11 cột có RMSE trung bình **1,3143**; Huber đủ cột **1,3449**. Validation tương ứng **0,9000** và **0,8822**. Tương tác và trọng số thời gian chưa vượt Ridge gốc theo cách chọn này; lọc train đủ đặc trưng cho kết quả kém hơn trên các fold. Dữ liệu nguồn không bị xóa.
- Logistic bỏ `competition_density_snapshot` đạt average precision trung bình ba fold **0,4140**, validation **0,5781**, F1 **0,5909** tại ngưỡng 0,25 chọn từ dự đoán ngoài mẫu nội bộ. Logistic đủ 11 cột đạt AP trung bình **0,4049** và validation **0,5699** trong thực nghiệm trước. Chênh lệch nhỏ, chưa khẳng định sẽ lặp lại trên dữ liệu độc lập.
- Điểm ROI suy từ doanh thu Huber và ngân sách P02, bỏ cạnh tranh, đạt AP trung bình ba fold **0,4192** và validation **0,5825**; F1 validation **0,5771** tại ngưỡng chọn trên cùng các fold. Đây là điểm xếp hạng **không phải xác suất**; chọn cấu hình và ngưỡng trên cùng dữ liệu nội bộ có thể lạc quan.
- Star Power hồi cứu theo cutoff từng fold: Huber có RMSE validation **0,8953** khi thêm hai cột so với **0,8822** gốc; kết quả fold không nhất quán. Franchise chỉ có mapping cho 15/2.898 phim train và 13/646 validation; Huber thay đổi **0,8822 → 0,8811**, không đủ bằng chứng với độ phủ thấp. Không thêm hai nhóm này vào pipeline chính.
- Với 12 cấu hình thử cho mỗi loss robust, CatBoost Huber, LightGBM Huber và LightGBM L1 chưa vượt Huber tuyến tính trên ba fold hoặc validation. Đây là tìm kiếm hữu hạn, không chứng minh tối ưu toàn cục.

### Phương án huấn luyện hồi cứu đã chốt

Chạy từ thư mục gốc: `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --training-plan`. Lệnh huấn luyện trên train, báo kết quả validation và trả pipeline qua API; mô hình chỉ tồn tại trong bộ nhớ, chưa lưu thành tệp. Các phép điền thiếu và chuẩn hóa được học riêng trong mỗi fold.

Để huấn luyện và lưu một bundle cục bộ, chạy:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --save-training-plan
```

Bundle mặc định là `src/04_box_office_prediction/artifacts/training/training_plan.joblib` và được Git bỏ qua. Nó chứa hai pipeline, đặc trưng, loại điểm và ngưỡng ROI, trung vị ngân sách, chỉ số và các fold, mốc thời gian, phiên bản thư viện, SHA-256 của hai bảng Parquet chính và giới hạn dữ liệu. Dấu vân tay này chưa bao gồm mọi tệp bàn giao và kiểm tra định danh. Quy trình tự nạp lại bundle vừa tạo để kiểm tra dự đoán và không ghi đè file có sẵn; chạy lại với `--output <duong-dan-moi>` để giữ bản trước. Chỉ nạp file joblib từ nguồn tin cậy và dùng môi trường có phiên bản thư viện tương thích.

Lớp `BoxOfficePredictor` nạp bundle này và nhận mapping hoặc DataFrame thông tin phim qua `predict_raw`, hoặc đặc trưng P02 đã tính sẵn qua `predict`. Kết quả gồm doanh thu USD danh nghĩa, điểm và nhãn ROI, ngưỡng, số đặc trưng thiếu và các cờ xử lý; xem ví dụ cùng quy tắc đầu vào trong [README mã nguồn P04](../../src/04_box_office_prediction/README.md#dự-đoán-một-phim). Hai tác vụ dùng hai mô hình riêng và các đặc trưng vẫn chỉ phù hợp khảo sát hồi cứu.

Một lệnh huấn luyện lại hai mô hình và tạo bundle, chỉ số cùng biểu đồ validation:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --run-revenue --output src/04_box_office_prediction/artifacts/revenue_run_moi
```

Thư mục đầu ra gồm `training_plan.joblib`, `validation/` cho doanh thu và `roi_validation/` cho ROI; mỗi báo cáo có JSON, CSV và hình PNG. Không đánh giá test. Lệnh yêu cầu thư mục mới và không ghi đè: đổi tên thư mục cho mỗi lần chạy. Nếu lỗi giữa chừng, kết quả đã tạo được giữ lại để kiểm tra. Dữ liệu hoặc phiên bản thay đổi có thể làm mô hình, ngưỡng và chỉ số thay đổi. Để nạp bundle của lần chạy, truyền đường dẫn bundle vào `BoxOfficePredictor`; không truyền đường dẫn sẽ ưu tiên ZIP bàn giao có checksum, chỉ dùng local default khi không có ZIP.

### Khi nhóm cập nhật dữ liệu

P04 không cố định danh sách phim. Để dùng snapshot mới, chuẩn bị đồng bộ bảng P03, gói P02 đầy đủ và ba nguồn kiểm tra định danh: `src/03_eda_analytics/extra/outputs/er_suspects.csv`, `data/02_silver/silver_kaggle_movie.parquet`, `data/03_gold/dim_movie.parquet`. Ba nguồn này nằm trong cấu trúc tương ứng bên dưới `--input-root`; mốc và đường dẫn tương đối được hiểu từ gốc repository. P02 phải có manifest/catalog hợp lệ, candidate features và `movie_key` khớp P03. Ngân sách P02/P03 khác nhau ở phim chưa cách ly sẽ dừng để đối chiếu, thay vì tự sửa hoặc bỏ qua.

Ví dụ **minh họa** với dữ liệu hiện có, chọn train đến 2002, validation 2003–2004 và test dự kiến 2005–2009. Những mốc này chỉ minh họa cấu hình; tập validation đã xem, không dùng ví dụ này để tuyên bố cải thiện độc lập:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --run-revenue \
  --train-end-year 2002 --validation-end-year 2004 --test-end-year 2009 \
  --fold 1990:1991:1994 --fold 1994:1995:1998 --fold 1998:1999:2002 \
  --output src/04_box_office_prediction/artifacts/run_vi_du_moi \
  --baseline-bundle src/04_box_office_prediction/artifacts/training/training_plan.joblib
```

Khi dùng snapshot khác, thêm **đồng thời** `--input-root <thu-muc-nguon>`, `--p03-path <bang-phan-tich.parquet>` và `--p02-run <thu-muc-release-p02-da-giai-nen>`; có thể thay mốc năm và lặp `--fold FIT_END:CHECK_START:CHECK_END` theo dữ liệu. Có ít nhất hai fold, mỗi fold fit đến năm ngay trước giai đoạn kiểm tra; các fold không chồng lấn và không vượt mốc train. Các fold và validation phải có đủ dữ liệu và hai lớp ROI. Quy trình không tự chọn mốc từ đồng hồ và không đưa test vào train.

Để tạo lại báo cáo của bundle dùng snapshot khác, chạy `python -X utf8 -m src.04_box_office_prediction.error_analysis --bundle <bundle.joblib> --output-dir <thu-muc-moi>` cho doanh thu, hoặc `python -X utf8 -m src.04_box_office_prediction.classification_selection --report --bundle <bundle.joblib> --output-dir <thu-muc-moi>` cho ROI. Thêm cùng các tham số nguồn, mốc năm và `--fold` đã dùng khi huấn luyện; báo cáo kiểm tra lại mốc và fingerprint trước khi chạy.

`--baseline-bundle` là tùy chọn để so sánh bundle cũ với bundle vừa huấn luyện trên **cùng validation**, lưu `comparison_validation.json`. Hai bundle phải có thông tin mốc train trước thời gian validation và đặc trưng tương thích; cần xác nhận ý nghĩa đặc trưng giữa các snapshot. Các cờ `candidate_not_worse_on_this_validation` và `candidate_strictly_better_on_this_validation` chỉ nói về các chỉ số trong JSON trên tập này, không bảo đảm trên phim tương lai. Lệnh không tự thay gói bàn giao; mô hình cũ vẫn được giữ. Nếu dùng gói ZIP P04, giải nén và trỏ `--baseline-bundle` tới `training_plan.joblib` bên trong.

Bundle mới lưu hash SHA-256 của từng `movie_key` BIGINT trong train. Khi so sánh, P04 dừng nếu một phim validation trùng khóa train của một trong hai bundle, kể cả khi năm phim đã thay đổi. Kết quả `training_key_overlap_verification` ghi trạng thái từng bundle; bundle cũ không có chứng cứ vẫn so sánh được nhưng ghi `unavailable`, không thể xác minh phim validation chưa xuất hiện trong train cũ. Phép kiểm tra cần `movie_key` ổn định giữa các snapshot, không phát hiện cùng phim đã bị đổi khóa và không chứng minh validation độc lập; hash khóa số cũng không ẩn danh tuyệt đối. Bundle bàn giao mới giữ các hash này để đối chiếu về sau.

Phép so sánh kiểm tra 14 chỉ số doanh thu và ROI. `candidate_not_worse_on_this_validation` chỉ là `true` nếu mọi chỉ số xác định đều không xấu đi; `candidate_strictly_better_on_this_validation` còn yêu cầu ít nhất một chỉ số tốt hơn. Chỉ số không xác định làm cả hai cờ là `false`. Trong lần chạy ví dụ trên snapshot hiện có, train có 2.989 phim, validation có 175 phim: MAE cũ/mới là **84,86/84,06 triệu USD**, nhưng F1 là **0,5912/0,5897** và AP là **0,6592/0,6570**. Do có chỉ số giảm, cờ không xấu đi là `false` và bản bàn giao được giữ nguyên. Validation này đã xem trước đây, chỉ dùng kiểm tra quy trình.

Bundle mới ghi mốc/fold, version nguồn khi có và SHA-256 của hai parquet cùng ba file định danh. Báo cáo tạo cho bundle mới kiểm tra lại các fingerprint này; bundle cũ thiếu fingerprint định danh vẫn dùng được nhưng bằng chứng truy vết hạn chế hơn. Các fingerprint không bao phủ toàn bộ handoff và không chứng minh các snapshot được thu thập đồng bộ hay sẵn có trước công chiếu.

### Đánh giá doanh thu bằng USD

- Chạy `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --revenue-benchmark` để so sánh một cấu hình mặc định cho mỗi mô hình Ridge, CatBoost, LightGBM và XGBoost trên ba fold train. Các mô hình vẫn được fit trên log doanh thu; tiêu chí chọn ở phép so sánh này là MAE USD trung bình theo fold, không phải loss USD trực tiếp. Với snapshot hiện tại, MAE fold lần lượt là **43,90**, **46,32**, **47,19** và **50,60 triệu USD**. Ridge đứng đầu trong bốn cấu hình đã thử, nên bundle hiện tại được giữ nguyên. USD là danh nghĩa và các fold có năm khác nhau; tìm kiếm này không chứng minh tối ưu toàn cục.
- Trên 646 phim validation, Ridge có MAE **91,04 triệu USD**, trung vị sai lệch tuyệt đối **50,56 triệu USD**, trung vị sai lệch phần trăm **48,03%**; **51,86%** phim lệch không quá 50%. MAE USD có thể bị các phim doanh thu rất lớn chi phối.
- MAPE trung bình là **81,61%**, khác trung vị sai lệch phần trăm và nhạy với phim có doanh thu thực thấp. JSON báo cáo mới ghi `mean_absolute_percentage_error`; các file JSON tạo trước khi bổ sung chỉ số không tự thay đổi.
- Theo kinh phí P02: dưới 10 triệu USD có 95 phim với sai lệch phần trăm trung vị **67,37%**; từ 10 đến dưới 50 triệu có 266 phim, **53,00%**; từ 50 triệu trở lên có 285 phim, **39,54%**. Đây là mô tả validation, không chứng minh quan hệ nhân quả.
- Chạy `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.error_analysis` để tạo bảng `validation_predictions.csv`, `validation_summary.json`, `validation_revenue.png` và `budget_response_example.png` tại `artifacts/revenue_validation/`. Dùng `--output-dir <thu-muc-moi>` nếu thư mục đã tồn tại. Bảng dùng USD danh nghĩa; hình so sánh dùng log1p. Hình ngân sách dùng phim giả định cố định và không chứng minh hiệu ứng nhân quả của kinh phí.

- **Doanh thu:** Ridge `alpha=1` với 11 đặc trưng ứng viên P02; chọn theo RMSE log trung bình trên ba fold train. Trên snapshot hiện tại, RMSE fold **1,3143**; validation MAE log **0,6878**, RMSE log **0,9000**, R² log **0,4753**. Huber mặc định có RMSE validation thấp hơn (**0,8822**), nhưng không dùng validation đã xem nhiều lần để thay đổi quy tắc chọn.
- **ROI:** Logistic `C=1`, bỏ `competition_density_snapshot`, `cast_count`, `director_count` và `lead_cast_count`; chọn bằng average precision trung bình trên cùng ba fold train. Snapshot hiện tại đạt AP fold **0,4220**, ngưỡng xác suất ngoài mẫu **0,2511**; validation AP **0,5745**, precision **0,5119**, recall **0,6491**, F1 **0,5724** (TN 217, FP 164, FN 93, TP 172). Xác suất chưa được chứng minh hiệu chỉnh. Hai tác vụ dùng hai mô hình riêng, vì vậy nhãn ROI không nhất thiết trùng với ROI suy từ doanh thu Ridge.
- PR-AUC tính bằng nội suy hình thang trên đường precision–recall của validation là **0,5726**; chỉ số này khác average precision **0,5745**. JSON báo cáo ROI mới ghi cả hai; PR-AUC là `null` khi không có nhãn dương. Hai giá trị trên không phải kết quả test độc lập.
- **Đánh giá ROI bổ sung:** `python -X utf8 -m src.04_box_office_prediction.experiments --roi-benchmark` so sánh sáu cấu hình Logistic `C` 0,1/1/10, có và không cân bằng lớp. Theo AP trung bình ba fold train, cấu hình `C=1, class_weight=balanced` đạt **0,4229**, so với **0,4220** của bundle; ngưỡng F1 từ cùng fold là **0,4514**. Trên validation, cấu hình khảo sát đạt AP **0,5754**, precision **0,5237**, recall **0,6679**, F1 **0,5871**; bundle hiện đạt AP **0,5745**, F1 **0,5724**. Mốc luôn dự đoán ROI cao đạt AP **0,4102**, F1 **0,5818**, balanced accuracy **0,5000** và không nhận diện ROI không cao; bundle đạt balanced accuracy **0,6093**. Khác biệt nhỏ, validation đã xem nhiều lần và ngưỡng dùng lại cùng fold chọn mô hình; giữ bundle hiện tại, không kết luận phương án khảo sát tốt hơn trên dữ liệu mới.
- Tạo báo cáo **bundle hiện tại** bằng `python -X utf8 -m src.04_box_office_prediction.classification_selection --report`: CSV từng phim gồm nhãn thật, điểm, nhãn dự đoán và TP/FP/FN/TN; JSON chỉ số và so sánh baseline; PNG ma trận phân loại và đường precision–recall. Kết quả mặc định nằm trong `artifacts/roi_validation/`, được Git bỏ qua và không ghi đè; dùng `--output-dir <thu-muc-moi>` nếu cần. Báo cáo chỉ dùng validation, kiểm tra dấu vân tay hai Parquet chính nhưng không bao phủ mọi tệp nhận diện/handoff.
- ROI được định nghĩa là `(revenue - budget) / budget >= 2,5`, tương đương `revenue >= 3,5 * budget`; không phải lợi nhuận ròng hay nhãn doanh thu cao tuyệt đối. Ngưỡng và mô hình được chọn trên cùng các fold nên điểm chọn có thể lạc quan.
- Đã khảo sát thêm bảy mức alpha/C trên bốn tập đặc trưng cho mỗi mô hình Ridge và Logistic. Ridge `alpha=0,001` có RMSE fold **1,314300**, chỉ thấp hơn `alpha=1` khoảng **0,000042**; Logistic `C=1000` đạt AP fold **0,422546**, chỉ cao hơn `C=1` khoảng **0,000545**. Chọn `alpha=1` và `C=1` để giữ điều chuẩn với chênh lệch rất nhỏ; tìm kiếm hữu hạn không chứng minh tối ưu toàn cục.
- Với Ridge đã chọn, 30 lần hoán vị trên validation cho mức tăng RMSE log trung bình: `budget_log1p` **0,3920**, `is_summer_release` **0,0392**, `budget_per_minute` **0,0367**, `release_month_cos` **0,0299**. Các giá trị mô tả sự phụ thuộc của mô hình trên tập này, không chứng minh tác động nhân quả; các cột có thể tương quan.

Các điểm validation trên mang tính thăm dò vì đã sử dụng lặp lại; test cũ đã được xem. Cần nguồn/giai đoạn độc lập mới trước khi tuyên bố cải thiện tổng quát. Mọi đặc trưng P02 và đặc trưng mở rộng nêu trên vẫn chưa có bằng chứng sẵn có trước công chiếu.

### Đề xuất bổ sung dữ liệu cho nhóm

- Đề nghị P01/P02 khảo sát [The Numbers / OpusData](https://www.the-numbers.com/data-services) cho ngân sách, doanh thu phòng vé theo phạm vi địa lý, lịch phát hành và credits; nguồn này cung cấp dữ liệu có cấp phép, cần nhóm xác nhận khả năng tiếp cận, phạm vi và quyền dùng trước khi nhập.
- Với TMDB, có thể khảo sát lưu snapshot theo thời gian và [API thay đổi phim](https://developer.themoviedb.org/reference/movie-changes) để ghi nhận các cập nhật kể từ khi thu thập. Snapshot hoặc truy vấn hiện tại không tự khôi phục được giá trị đã biết trong quá khứ.
- Bản bàn giao mong muốn có ID phim đã đối chiếu, giá trị, nguồn, thời điểm quan sát/cập nhật, phạm vi doanh thu và trạng thái hoàn tất; tách nguồn trước công chiếu khỏi doanh thu dùng làm nhãn, kèm một giai đoạn đánh giá độc lập mới. Không tự thay đổi P01/P02 hoặc nạp nguồn ngoài trong nghiên cứu này.

Permutation importance và thử bỏ nhóm đặc trưng cho thấy mô hình phụ thuộc đáng kể vào ngân sách trong snapshot này; đây không phải bằng chứng quan hệ nhân quả. Validation đã được dùng lặp lại cho các thử nghiệm. Lần kiểm tra gần nhất, **157 bài kiểm thử P04 đạt**, bao gồm nhãn ROI, chia dữ liệu, xử lý thiếu, lưu/nạp mô hình, lớp dự đoán, báo cáo và gói bàn giao trên dữ liệu giả. Nếu pytest không ghi được cache trên máy phát triển, có thể thêm `-p no:cacheprovider` vào lệnh pytest.

## 3. Quy cách dữ liệu và giới hạn

- Ghép bảng phân tích P03 với 11 đặc trưng ứng viên P02 bằng `movie_key`, kiểm tra quan hệ một-một. Giữ `source_snapshot_id` và `feature_version` trong metadata.
- Mục tiêu hồi quy hiện tại là `log1p(revenue)` với doanh thu danh nghĩa; không dùng doanh thu, ROI, đánh giá hay giải thưởng làm đặc trưng đầu vào.
- Snapshot đã kiểm tra có 4.208 phim P03: tạm cách ly 14 phim archive có cảnh báo định danh và tách 158 phim năm 2026 vì doanh thu có thể chưa chốt. Còn 4.036 phim lịch sử ứng viên. Quy tắc này cần được rà soát lại khi nguồn thay đổi.
- Mốc thử nghiệm: train đến 2001, validation 2002–2009, test 2010–2025. Snapshot hiện tại lần lượt có 2.898, 646 và 492 phim. Đây là điều chỉnh so với kế hoạch gốc do dữ liệu 2021–2025 thưa; train và các tập đánh giá cũng khác thành phần nguồn.
- `SimpleImputer` học trung vị và cột đánh dấu thiếu trên train; validation/test chỉ dùng kết quả đã học. Các phép so sánh mô hình sau này cần thực hiện xử lý thiếu bên trong pipeline của từng lượt huấn luyện.
- P02 công bố các đặc trưng ở trạng thái `CANDIDATE_UNVERIFIED`, với `predictive_status=NOT_AVAILABLE`. Thiếu bằng chứng lịch sử quan sát trước thời điểm dự báo; kết quả hiện chỉ phù hợp mô tả thực nghiệm hồi cứu, chưa chứng nhận dự báo trước công chiếu.

## 4. Tài liệu liên quan và việc tiếp theo

- [Bàn giao P01](../01_p01/README.md): hồ dữ liệu và bảng Gold.
- [Bàn giao P02](../02_p02/README.md), [hợp đồng P02](../02_p02/03_handoff_contract.md): candidate features, nguồn và temporal audit.
- [Bàn giao P03](../03_p03/README.md), [các vấn đề dữ liệu P03](../03_p03/P03_DATA_ISSUES.md): bảng phân tích và cảnh báo định danh.

ZIP cũ chưa dùng Star Power/franchise; ứng viên Commit 3 đã dùng encoder lịch sử Commit 2. Chưa chứng minh tác động riêng bằng ablation. Năm phát hành trước chưa chứng minh doanh thu lịch sử hay mapping đã sẵn có trước cutoff; franchise có độ phủ thấp. Vẫn cần đối chiếu hợp đồng P02 và xác minh nguồn trước khi dùng như dự báo tiền phát hành.

Đánh giá trên dữ liệu độc lập mới khi có thể để kiểm tra khả năng tổng quát. Báo cáo cuối và biểu đồ của snapshot hiện tại được lưu trong thư mục tài liệu P04.

## 5. Sử dụng gói bàn giao P04

`deliveries/p04/p04-release-01/` chứa ZIP bundle v2, SHA-256 và README. ZIP gồm LightGBM Huber, ba classifier ROI, bộ tiền xử lý/lịch sử đã fit, mô hình quantile, runtime và manifest. Không cần dữ liệu P01–P03 để suy luận; P04 cung cấp hàm Python, chưa cung cấp HTTP API.

### Nạp từ repo hoặc thư mục giải nén

Trong repo, dùng `BoxOfficePredictor()` theo ví dụ đầu tài liệu. Khi giải nén ZIP vào thư mục mới, cài `requirements-inference.txt`, rồi chạy:

```python
import json
from predictor import BoxOfficePredictor

p = BoxOfficePredictor("training_plan.joblib")
movie = {"year": 2009, "budget_usd": 12_000_000,
         "runtime_minutes": 110, "release_month": 6,
         "genre": "Action", "mpaa": "PG-13"}
print(json.dumps(p.predict_one_raw(movie), ensure_ascii=False, allow_nan=False, indent=2))
```

Kiểm tra SHA-256 ZIP theo file checksum trước khi nạp; manifest còn ghi hash model. Chỉ dùng joblib từ nguồn tin cậy. Đã kiểm tra bản sao chỉ có runtime/ZIP, không có model local hoặc dữ liệu nguồn, trên môi trường Windows hiện tại; chưa xác nhận mọi hệ điều hành hoặc phiên bản thư viện.

### Đầu vào

| Trường | Quy ước |
| --- | --- |
| `year` | Bắt buộc, năm phát hành nguyên. |
| `budget_usd` | Ngân sách USD danh nghĩa, số dương khi biết. |
| `runtime_minutes`, `release_month` | Phút dương; tháng nguyên 1–12 khi biết. |
| `genre`, `mpaa`, `country`, `original_language` | Metadata trước công chiếu; thiếu thì giữ thiếu. |
| `director`, `star`, `company`, `franchise_name` | Thông tin nhân sự/hãng/franchise để encoder đã fit tra lịch sử; thực thể mới dùng fallback đã học. |
| `cpi_multiplier` | Bắt buộc khi năm nằm ngoài bảng CPI trong bundle; không tự giả định CPI mới. |

Các đặc trưng số lượng và cạnh tranh vẫn được hỗ trợ; xem raw contract trong `predictor.py`. Không thay giá trị chưa biết bằng 0. Dữ liệu sai miền, boolean thay cho số hoặc trường không hỗ trợ bị từ chối. Giao diện giữ tên phim/ID ngoài model và hiển thị cảnh báo thiếu đặc trưng.

### Đầu ra và P09/P10

Đầu ra `schema_version=2` có:

- `revenue_usd` / `predicted_revenue_usd`: doanh thu danh nghĩa USD; `revenue_usd_p10`, `revenue_usd_p90`: khoảng dự báo thực nghiệm.
- `prob_breakeven`: ROI ≥ 0; `prob_high_roi` / `high_roi_score`: ROI ≥ 1; `prob_blockbuster`: ROI ≥ 2,5. `is_high_roi` và `is_blockbuster_pred` dùng ngưỡng đã chọn trong train.
- `expected_roi_pct`: ROI tính từ doanh thu dự đoán điểm và ngân sách, chưa phải kỳ vọng lợi nhuận ròng hoặc đầu ra độc lập được kiểm định.
- `missing_features`, `missing_feature_count`, `model_version` và trạng thái `retrospective`; `pre_release_features_verified=false`.

Ba classifier và hồi quy là các mô hình riêng, nên nhãn ROI không bắt buộc khớp ROI tính từ doanh thu điểm. Batch dùng `predict_raw(DataFrame)` và giữ index. Cận dự báo không bảo đảm coverage tương lai. Hai tiêu chí F1 chưa đạt được ghi trong manifest; việc chọn bàn giao không thay trạng thái nghiệm thu.

P09 gọi `tree, X, names = p.get_tree_explainer_bundle("revenue")`, rồi dùng `shap.TreeExplainer(tree)(X)`. Các task khác: `breakeven`, `roi` / `high_roi`, `blockbuster`. SHAP hồi quy giải thích phần dư cây trước smearing, không bao gồm thành phần xu thế ngân sách; SHAP phân loại giải thích raw margin trước calibration/PAV.

Đóng gói model tin cậy bằng `python -m src.04_box_office_prediction.delivery --bundle <model.joblib> --output-dir <thu-muc-moi> --selected`. Chỉ thêm `--overwrite` khi chủ động cập nhật thư mục bàn giao hiện có. Muốn huấn luyện lại cần snapshot P01–P03 đồng bộ theo các mục trên; không tự thay bản được chọn bằng kết quả thử nghiệm.
