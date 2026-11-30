# P04 — Dự báo doanh thu phòng vé và phân loại ROI

**Trạng thái:** Bản bàn giao hiện tại là `studio_refinement_train_oof`, đuôi phiên bản `input-repair-v1/studio-blockbuster-90c536f40175`. Đạt 20/21 phép so sánh; F1 hòa vốn chưa vượt baseline luôn dương. `BoxOfficePredictor()` mặc định nạp ZIP được nhóm bàn giao; chưa đánh giá trên dữ liệu độc lập mới.

## Dashboard Phân hệ 3

Đã nối model P04 thật vào `data_gateway.py` và `subsystem3_box_office_simulator.py`. Chạy `./.venv/Scripts/python.exe -m streamlit run src/10_web_dashboard/app.py`, chọn Phân hệ 3 và bấm **Nạp lại model và metadata P04**. Chế độ **Chọn phim có sẵn** nạp metadata thật; chế độ nhập mới dùng profile `sparse` khi thiếu credits. Luồng mới giảm MdAPE của đầu vào cơ bản từ **79,66% xuống 47,22%**; profile đầy đủ giữ **45,21%**. Trọng số cây đầy đủ không đổi, lịch sử franchise được fit lại từ train sạch. Một số AP/ROC thay đổi nhỏ; xem `input_repair` trong JSON, không hiểu kết quả này là mọi chỉ số cùng tăng.

## Commit 6 — tài liệu và chương báo cáo hiện tại

[README bàn giao](../../docs/04_p04/README.md) được chuẩn hóa thành bốn phần: sản phẩm, ví dụ P09/P10, schema và tài liệu nghiên cứu. [Báo cáo P04](../../docs/04_p04/BAO_CAO_P04.md), [tổng quan](../../docs/04_p04/TONG_QUAN_NGHIEN_CUU.md) và [chương LaTeX](../../docs/04_p04/chapter_p04.tex) đã đồng bộ với GBDT đang bàn giao và sáu hình 300 DPI. Còn một tiêu chí F1 hòa vốn chưa đạt. Ngày 30/11/2026, toàn bộ hai thư mục test P04/dashboard đạt **312 passed**, warning được coi là lỗi. Các mục Commit 3–5 và nghiên cứu phía dưới ghi lại lịch sử, không thay thế README bàn giao hiện tại.

## Commit 5 — kiểm thử hợp đồng P04

```bash
./.venv/Scripts/python.exe -m pytest tests/test_04_box_office_prediction -q
```

`tests/test_04_box_office_prediction/pytest.ini` tắt cache tùy chọn của pytest để tránh lỗi quyền ghi giữa các phiên Windows và bật warning thành lỗi; không thay cấu hình các phần khác, không bỏ qua cảnh báo kiểm thử. Bộ test bao gồm giải nén/đọc lại nguồn, chống rò rỉ lịch sử, tiền xử lý, model, suy luận từ ZIP không có thư mục huấn luyện, TreeSHAP bốn nhiệm vụ, đầu ra P10 và checksum/CRC. Các thử nghiệm thiếu model hoặc sửa ZIP thực hiện trên bản sao cô lập.

`BoxOfficePredictor.predict()` với bundle v2 nhận đủ 11 cột P02 cũ: tên `competition_density_snapshot` được ánh xạ sang `competition_density`; truyền đồng thời hai tên sẽ báo lỗi. Các đặc trưng mở rộng chưa cung cấp giữ giá trị thiếu và dùng imputer đã fit trên train. Không suy diễn thêm năm/CPI/thông tin nghệ sĩ; thiếu metadata có thể giảm chất lượng. `predict_raw()` vẫn yêu cầu `year` và `budget_usd` theo hợp đồng hiện tại.

Kiểm tra nội bộ: **252 test pass, mã thoát 0**, warning được coi là lỗi. Runtime trong ZIP đã đồng bộ thay đổi tương thích này; trọng số/model nguồn không đổi. Xem `commit5_verification` trong JSON validation để biết kết quả kiểm thử và checksum hiện tại. Bằng chứng chạy pipeline tại Commit 4 được giữ là lịch sử, không coi đó là lượt chạy lại sau khi đổi runtime.

## Commit 4 — chạy toàn bộ bằng một lệnh

Từ thư mục gốc, dùng Python trong venv đã cài `requirements-p04.txt`:

```bash
./.venv/Scripts/python.exe -m src.04_box_office_prediction.run_all
```

Pipeline tìm/giải nén nguồn → kiểm định và kiểm toán thời gian → temporal CV/Optuna và benchmark → lưu model/JSON → xuất sáu hình 300 DPI → tạo ZIP/checksum. Chạy lại mặc định ghi đè đầu ra, không phát sinh `FileExistsError`. Checkpoint huấn luyện có checksum và fingerprint nguồn/cấu hình/code/phiên bản; thay phần vẽ hình không phải chạy lại Optuna. Dùng `--force-retrain` để chạy lại toàn bộ. `--trials`, `--classifier-trials`, `--bootstrap`, `--permutation-repeats` điều chỉnh khối lượng tính toán; mặc định lần lượt 24, 12, 500, 20.

Đầu ra tại `artifacts/training/`: `training_plan.joblib`, `model_selection.json`, hai CSV dự đoán validation và `pipeline_summary.json`. Đây là file sinh tại máy. Kết quả chia sẻ nằm trong `docs/04_p04/ket_qua_validation.json`, sáu PNG ở cả `docs/04_p04/figures/` lẫn `outputs/figures/`, và ZIP tại `deliveries/p04/p04-release-01/`. Mục `pipeline` trong JSON chứa provenance, kiểm toán, Optuna, benchmark, bootstrap, importance và kiểm tra ảnh. Nguồn mới tự chạy lại; số dòng không bị cố định trong code.

Mô hình mới chỉ thay bản cùng snapshot khi giữ được các chỉ số hồi quy, AP/ROC/F1/Brier/log loss của ba nhiệm vụ và các tiêu chí đã đạt, đồng thời có cải thiện. Đây là chốt phát hành trên validation đã xem nhiều lần, không phải đánh giá độc lập. Pipeline không nạp test. Benchmark có bảy họ mô hình; Ridge/Huber dùng Logistic cho cột AP và được ghi rõ. CI bootstrap theo năm có số khối nhỏ; permutation không phải trọng số nhân quả. Chẩn đoán phần dư chưa thay thế phép thử ablation CPI/thể loại.

Nghiệm thu: chạy lệnh hai lần, mỗi lần phải mã thoát 0 và `HOAN TAT 6/6`; kiểm tra sáu PNG ở hai nơi cùng checksum/300 DPI. Gói ZIP được chạy bằng Python `-I`, so dự đoán với nguồn và kiểm tra tính cộng TreeSHAP bốn nhiệm vụ. Kiểm thử riêng:

```bash
./.venv/Scripts/python.exe -m pytest tests/test_04_box_office_prediction -q -p no:cacheprovider
```

Kiểm tra nội bộ Commit 4: **244 test pass**, không warning; hai lượt pipeline liên tiếp mã thoát 0; dự đoán 646 phim validation giống bản đã chọn. Bằng chứng ở `pipeline.acceptance_verification` trong JSON validation. Số test 238 tại mục Commit 3 bên dưới là kết quả của thời điểm đó.

## Commit 3 — bản được chọn và nghiệm thu

Checkpoint lịch sử trước bản studio ở `artifacts/commit3_classifier_baseline_guard/`; không dùng checkpoint này để xác định model hiện tại. Phiên bản đang chọn được ghi tại `selected_model` trong JSON; bản dùng khi clone nằm trong `deliveries/p04/p04-release-01/p04-release-01-team.zip`, kèm checksum và runtime. Không cần có artifacts huấn luyện để suy luận. **238 test P04 đạt tại thời điểm Commit 3**, không warning với `-p no:cacheprovider`; xem `commit3_candidate.unit_tests` trong JSON validation.

Bộ X hiện có 74 cột nền và 11 thống kê hiệu quả hãng; cây nền dùng 95 cột sau imputer/prior, cây tinh chỉnh bom tấn dùng 117 cột. Prior chỉ fit nhãn `year < t`, đã kiểm thử thay/xóa nhãn tương lai. Hồi quy dùng LightGBM Huber học phần dư `log1p(revenue) - 0.75 * log1p(budget)`, sau đó cộng lại xu thế ngân sách và sửa bias USD. Hệ số 0,75 chọn từ ba giá trị bằng train OOF, không phải trọng số nhân quả suy từ SHAP. LightGBM phân loại hòa vốn; CatBoost cho ROI ≥ 1 và bom tấn. Trọng số nguồn/thời gian được chọn trên train.

| Chỉ số validation | ZIP trước Commit 3 | Trước lượt cải thiện này | Bản Commit 3 trước studio |
| --- | ---: | ---: | ---: |
| RMSE log | 0,9000 | 0,8083 | 0,7875 |
| R² log | 0,4753 | 0,5768 | 0,5982 |
| MAE (triệu USD) | 91,04 | 85,87 | 83,43 |
| MdAPE | 48,03% | 43,67% | 45,21% |
| MAPE | 81,61% | 103,63% | 84,91% |
| F1 bom tấn ROI ≥ 2,5 | 0,5724 | 0,6372 | 0,6275 |
| Average precision bom tấn | 0,5745 | 0,6823 | 0,6853 |
| ROC-AUC bom tấn | 0,6559 | 0,7376 | 0,7435 |

**Bản studio hiện đạt 20/21 phép so sánh số (95,24%)**: ba kiểm tra hồi quy và 18 so sánh AP/ROC-AUC/F1 của ba nhiệm vụ ROI với hai baseline. Đây không phải độ chính xác hay tỷ lệ hoàn thành toàn dự án. F1 bom tấn tăng từ 0,627503 lên 0,657698, vượt Logistic 0,648318; AP 0,687846 và ROC-AUC 0,745843. Chỉ còn F1 hòa vốn chưa vượt baseline luôn dương; `performance_passed` và `all_commit3_gates_passed` vẫn false. Bảng và các mục thử nghiệm bên dưới ghi lại các bản trước; số liệu hiện tại ở `selected_model` và `studio_refinement_release` trong JSON.

Bản mới giữ nguyên từng giá trị doanh thu, khoảng dự báo và hai nhiệm vụ ROI cha trên 646 phim validation. API số 11 cột thiếu ngữ cảnh hãng dùng nhánh nền; profile `sparse` giữ nguyên. Gói mặc định, sáu hình và báo cáo đã cập nhật; 311 kiểm thử P04/dashboard đạt sau khi bỏ các thử nghiệm không được chọn. TreeSHAP bom tấn giải thích cây thành phần, không phải toàn bộ phép phối hợp/calibration. Chưa có đánh giá độc lập mới.

- Hồi quy vượt Ridge ở RMSE/R²; paired t-test trên sai số log của 1.604 phim train OOF có **p thô = 0,03734**, từ 0,20384 trước đó. Kiểm định thăm dò sau nhiều lần chọn mô hình, chưa hiệu chỉnh toàn bộ phép thử; không phải xác nhận độc lập.
- ROI ≥ 1 vượt cả Logistic/toàn dương ở ba chỉ số; F1 hiện tại 0,8267.
- Hòa vốn vẫn bằng F1 toàn dương: 0,9513. Bom tấn bản studio đã vượt F1 Logistic; các mục nghiên cứu cũ bên dưới không mô tả phiên bản mặc định mới. Không đổi baseline/ngưỡng bằng nhãn validation để đánh dấu pass.
- Không tốt hơn mọi chỉ số: so ứng viên trước, MdAPE và F1 bom tấn giảm chất lượng; so ZIP cũ, MAPE và precision bom tấn vẫn kém hơn (precision 0,4855 so 0,5119).

Đã thử chín cấu hình trọng số cho từng nhiệm vụ và sáu cấu hình phần dư ngân sách cùng điều khiển nguồn; chọn bằng train OOF. Không sửa nhãn, xóa phim hay đổi split; không nạp test. Validation được xem nhiều lần nên chỉ là đánh giá thăm dò. Train có 2.574 archive/324 TMDB, validation 646 TMDB. Metadata/CPI/lịch cạnh tranh chưa được chứng nhận có sẵn trước công chiếu.

Raw/numeric, TreeSHAP bốn nhiệm vụ và ZIP chạy ngoài repo đã được kiểm chứng. Quantile/CQR giữ từ nguồn, coverage validation 86,38%, không bảo đảm cho tương lai. TreeSHAP hồi quy giải thích **phần dư của cây**, thành phần `0.75 * log1p(budget)` và smearing nằm ngoài tổng SHAP.

```bash
# Nghiệm thu ứng viên đã có; không chạy lại Optuna.
./.venv/Scripts/python.exe -u -X utf8 -m src.04_box_office_prediction.models --verify-bundle src/04_box_office_prediction/artifacts/commit3_classifier_baseline_guard/training_plan.joblib
./.venv/Scripts/python.exe -m pytest tests/test_04_box_office_prediction -q -p no:cacheprovider

# Tái lập từ dữ liệu, mỗi lần chọn thư mục đầu ra mới.
./.venv/Scripts/python.exe -u -X utf8 -m src.04_box_office_prediction.models --linear-prior --class-priors --robust-selection --robust-thresholds --trials 24 --classifier-trials 12 --output src/04_box_office_prediction/artifacts/reproduce_base
./.venv/Scripts/python.exe -u -X utf8 -m src.04_box_office_prediction.models --refine-weights src/04_box_office_prediction/artifacts/reproduce_base/training_plan.joblib --output src/04_box_office_prediction/artifacts/reproduce_weighted
./.venv/Scripts/python.exe -u -X utf8 -m src.04_box_office_prediction.models --refine-revenue-target src/04_box_office_prediction/artifacts/reproduce_weighted/training_plan.joblib --output src/04_box_office_prediction/artifacts/reproduce_residual
```

`model_selection.json` ghi cấu hình, chỉ số và từng phép so sánh trong `acceptance_comparisons`. Xem [JSON validation](../../docs/04_p04/ket_qua_validation.json), mục `selected_model`, `commit3_candidate`, `pipeline` và `research_history` bên trong report. Hai trường `revenue`/`roi` ngoài cùng cùng sáu biểu đồ đã đồng bộ với bản đang bàn giao. Kết quả cũ ở `legacy_pre_commit4`; báo cáo/chương LaTeX đã cập nhật tại Commit 6.

### Lượt tối ưu bảo vệ kết quả đã đạt

Đã kiểm tra năm chính sách ngưỡng sau Platt/PAV, bốn biến thể ngưỡng theo nhóm ngân sách và 48 trial cho hai họ cây/hai nhiệm vụ còn thiếu. Ngưỡng theo nhóm không vượt được bản mốc; nhánh làm giảm F1 hòa vốn từ 0,9513 xuống 0,9504 bị loại. Trial được tái sử dụng để so đúng AP/ROC OOF với Logistic/toàn dương; không chạy lại 48 trial và không chọn cấu hình bằng nhãn validation.

Bộ hòa vốn mới tăng AP **0,95527 → 0,95644**, ROC-AUC **0,67264 → 0,67692**, giảm Brier **0,09604 → 0,09073**. F1 hòa vốn vẫn 0,9513; F1 bom tấn vẫn 0,6275. Đã đối chiếu toàn bộ 646 phim validation: doanh thu, khoảng dự báo, xác suất/nhãn ROI ≥ 1 và bom tấn giữ nguyên từng giá trị so bản nghiên cứu nguồn. Cả 19 phép so sánh đang đạt được giữ nguyên. Bản này từng được chọn làm default trước bổ sung studio; chưa đạt toàn bộ nghiệm thu hiệu năng.

OOF có 1.578 `archive` và 26 `tmdb_historical` **theo nhãn cohort P03**, không phải số phim có dữ liệu TMDB trong Gold. Đối chiếu khóa duy nhất, tên chuẩn hóa và năm xác minh **1.617 phim train / 953 phim OOF được catalog TMDB hỗ trợ**. Phim lệch tên/năm vẫn được giữ, nhưng không được gán là đã xác minh. Coverage catalog là proxy metadata hồi cứu, không chứng nhận thông tin đã có trước công chiếu.

### Lịch sử trước bản studio: hai tiêu chí F1 còn thiếu tại thời điểm đó

Đã thử prior doanh thu phi tuyến theo từng năm, mở rộng bank OOF lên 2.814 phim trong train, cây tầng hai trên dự báo OOF tài chính, Logistic teacher OOF có ràng buộc đơn điệu, trọng số và calibration theo catalog đã xác minh. Mọi tầng chỉ học nhãn trước cutoff; không thêm phim từ validation/test vào train.

| Nhánh | Kết quả | Quyết định |
| --- | --- | --- |
| Prior phi tuyến và Logistic teacher | Không vượt bản mốc theo tiêu chí chọn trong train | Giữ model nguồn |
| Cân bằng cohort P03 và stack tài chính | Mất hai so sánh AP/ROC bom tấn với Logistic | Loại |
| Ngưỡng theo catalog đã xác minh | Không cải thiện F1 forward train | Giữ ngưỡng nguồn |
| Trọng số catalog | Hòa vốn AP 0,95722; ROC 0,68638; nhưng Brier 0,09552 > 0,09073 của bản mốc | Chỉ lưu nghiên cứu |
| Calibration catalog | Brier hòa vốn còn 0,09208; F1 bom tấn giảm 0,62750 → 0,61761 | Loại |

Chốt bảo vệ mới kiểm tra **AP, ROC-AUC, F1, Brier và log loss ở cả ba nhiệm vụ**, ngoài các baseline nghiệm thu. Chỉ vượt baseline nhưng giảm chất lượng so bản mốc chưa đủ điều kiện thay. Không nhánh mới nào cải thiện mà giữ toàn bộ các chỉ số này, nên tại thời điểm đó bundle mốc và kết quả 19/21 không đổi. Bản studio bổ sung sau đó đã đạt 20/21 như mục đầu.

Đối chiếu tài chính P03 với `fact_box_office_financials.parquet` có 2.912 cặp phim `year <= 2001` có ngân sách/doanh thu dương, trước cách ly định danh: các giá trị bằng nhau hoàn toàn. Đây là sự thống nhất giữa các bảng có chung nguồn thượng nguồn, không phải xác nhận độc lập nhãn đúng. Không có căn cứ sửa nhãn để tăng F1.

Xem `commit3_candidate.deep_refinement` và `diagnostics` trong JSON validation. Các nhánh nghiên cứu bị loại nằm trong `artifacts/`, không được dùng thay bản đã chọn. Ví dụ tái lập, luôn dùng thư mục đầu ra mới:

```bash
./.venv/Scripts/python.exe -u -m src.04_box_office_prediction.models --refine-catalog-decisions src/04_box_office_prediction/artifacts/commit3_classifier_baseline_guard/training_plan.joblib --catalog-reweight --output src/04_box_office_prediction/artifacts/new_catalog_weights
./.venv/Scripts/python.exe -u -m src.04_box_office_prediction.models --refine-catalog-decisions src/04_box_office_prediction/artifacts/new_catalog_weights/training_plan.joblib --catalog-calibrate --output src/04_box_office_prediction/artifacts/new_catalog_calibration
./.venv/Scripts/python.exe -u -m src.04_box_office_prediction.models --refine-financial-stack src/04_box_office_prediction/artifacts/new_catalog_weights/training_plan.joblib --native-teacher --output src/04_box_office_prediction/artifacts/new_teacher
```

```bash
# Tạo score OOF có checksum, không nạp test.
./.venv/Scripts/python.exe -u -X utf8 -m src.04_box_office_prediction.models --refine-decision-rules src/04_box_office_prediction/artifacts/commit3_residual/training_plan.joblib --output src/04_box_office_prediction/artifacts/new_decisions
# Tối ưu hai classifier trên train; từng đầu ra mới phải qua kiểm tra không suy giảm.
./.venv/Scripts/python.exe -u -X utf8 -m src.04_box_office_prediction.models --refine-classifiers src/04_box_office_prediction/artifacts/commit3_residual/training_plan.joblib --decision-evidence src/04_box_office_prediction/artifacts/new_decisions/train_oof_decisions.parquet --classifier-trials 12 --output src/04_box_office_prediction/artifacts/new_classifiers
```

Ngưỡng/phân loại mới là các nhánh nghiên cứu có kiểm tra bảo vệ, không tự ghi đè gói bàn giao. Khi đã có report trial cùng checksum bundle nguồn, có thể thêm `--reuse-classifier-trials <model_selection.json>` để bỏ qua Optuna. Bộ chọn dùng đúng baseline của kế hoạch; validation chỉ kiểm tra chấp nhận và được ghi rõ là đã xem nhiều lần.

### Gọi bản bàn giao và TreeSHAP

```python
import importlib
import shap
P = importlib.import_module("src.04_box_office_prediction.predictor").BoxOfficePredictor
p = P()
print(p.predict_one_raw({"year": 2009, "budget_usd": 12_000_000,
    "runtime_minutes": 110, "release_month": 6, "genre": "Action", "mpaa": "PG-13"}))
tree, X, names = p.get_tree_explainer_bundle(task="revenue")
explanation = shap.TreeExplainer(tree)(X)
```

Bundle v2 có schema_version=2. Ba xác suất: prob_breakeven (ROI ≥ 0), prob_high_roi/high_roi_score (ROI ≥ 1), prob_blockbuster (ROI ≥ 2,5). year bắt buộc; năm chưa có CPI cần cpi_multiplier rõ ràng. `features=` của hàm SHAP nhận ma trận số từ builder, mặc định dùng mẫu train; task roi là ROI ≥ 1, có thêm breakeven/blockbuster.

SHAP giải thích cây thật trên đặc trưng có prior dẫn xuất; target cụ thể nằm tại `revenue.tree_target`. Cây hồi quy trả phần dư sau xu thế ngân sách, trước smearing hoặc Platt/chiếu xác suất; không phải tác động nhân quả của từng thuộc tính gốc. Bundle v1 vẫn nạp được qua đường dẫn tường minh, nhưng không hỗ trợ TreeSHAP hoặc khoảng/xác suất chưa huấn luyện. Default ưu tiên ZIP có checksum kể cả khi model thử cũ còn trên máy; chỉ dùng local default khi không có ZIP. Đường dẫn tùy chỉnh thiếu vẫn báo lỗi.

Các hướng dẫn thực nghiệm v1 bên dưới được giữ để tái lập lịch sử. Khi sử dụng bản mới, dùng ví dụ `P()` ở trên, truyền `year`, đọc `prob_high_roi` cho ROI ≥ 1 và `prob_blockbuster` cho ROI ≥ 2,5.

## File hiện có

| File | Nhiệm vụ |
| --- | --- |
| `config.py` | Đường dẫn dữ liệu và mốc năm của thực nghiệm. |
| `data.py` | Chọn phim lịch sử, tách đầu vào và mục tiêu, chia tập theo thời gian. |
| `data_checks.py` | Báo cáo dữ liệu thiếu, đối chiếu ngân sách, cảnh báo định danh và kiểm tra đặc trưng P02. |
| `preprocessing.py` | Tạo đặc trưng đa nguồn, CPI, thể loại và bộ tiền xử lý fit trong từng fold. |
| `run_all.py` | Điều phối sáu bước từ định vị dữ liệu đến xuất hình và đóng gói. |
| `predictor.py` | Nạp bundle, chuyển thông tin phim và dự đoán doanh thu/ROI. |
| `delivery.py` | Tạo gói bàn giao mô hình, mã dự đoán, manifest và checksum. |
| `baseline.py` | Huấn luyện và đánh giá Dummy, Ridge trên tập validation. |
| `classification.py` | Tạo nhãn ROI ≥ 2,5 và đánh giá baseline phân loại. |
| `experiments.py` | So sánh mô hình và chạy các nghiên cứu đặc trưng train/validation. |
| `models.py` | Huấn luyện, hiệu chỉnh, xuất và nghiệm thu bundle ứng viên Commit 3. |
| `history_audit.py` | Encoder lịch sử đạo diễn/ngôi sao/hãng phim/franchise và kiểm toán `year < t`. |
| `tuning.py` | Thử Optuna cho Huber theo các giai đoạn trong train. |
| `classification_selection.py` | Chọn ngưỡng và so sánh phân loại theo thời gian. |
| `error_analysis.py`, `feature_importance.py` | Phân tích sai số và đặc trưng trên validation. |
| `requirements-p04.txt` | Thư viện bổ sung đã dùng trong môi trường P04. |
| `inspect_data.py` | Chạy các bước khảo sát và thử nghiệm hiện tại. |

Các file so sánh phục vụ thực nghiệm và tái lập. Gói bàn giao ở `deliveries/p04/p04-release-01/` gồm ZIP, checksum và hướng dẫn; xem [README bàn giao](../../docs/04_p04/README.md).

## Chạy kiểm tra

Tại thư mục gốc repository, sau khi chuẩn bị môi trường và dữ liệu theo [hướng dẫn bàn giao P04](../../docs/04_p04/README.md):

```bash
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe -m pip install -r src/04_box_office_prediction/requirements-p04.txt
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.inspect_data
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q
```

Requirements P04 khai báo dải phiên bản cho Python 3.10–3.12 và gồm phụ thuộc đọc Parquet, học máy, vẽ biểu đồ, kiểm thử. Môi trường đã huấn luyện bundle cũ được ghi riêng trong manifest bàn giao; dải phiên bản không bảo đảm tương thích mọi bundle pickle cũ.

### Tiến độ sửa theo kế hoạch nhóm trưởng

Bước 1: bỏ phụ thuộc vào tên run P02 cố định. Khi chạy mặc định, chương trình tìm bản P02 đã giải nén tại `src/02_data_quality/artifacts/p02-release-02/`, rồi `team-release-02/`; nếu chưa có thì giải nén ZIP bàn giao vào `artifacts/cache/p02-release-02/` của P04. Chỉ tự chọn khi tìm được một run. P03 ưu tiên `src/03_eda_analytics/outputs/p03_analysis_table.parquet`, dự phòng tại `deliveries/p03/p03-release-01/data/`.

Đường dẫn tùy chỉnh qua `--p02-run` và `--p03-path` phải tồn tại; thiếu dữ liệu sẽ báo lỗi thay vì đổi sang snapshot mặc định. Consumer P02 và fingerprint dùng cùng đường dẫn đã định vị. Cơ chế này không thay đổi dữ liệu P01–P03 hay chứng nhận đặc trưng trước công chiếu.

Danh sách `er_suspects.csv` ưu tiên `src/03_eda_analytics/extra/outputs/`, dự phòng `deliveries/p03/p03-release-01/data/` trong cùng snapshot. Cách ly định danh và fingerprint chọn cùng tệp. `data.open_gold_catalog()` tạo DuckDB trong bộ nhớ với sáu views đọc trực tiếp `data/03_gold/`: `dim_movie`, `bridge_movie_genre`, `dim_genre`, `bridge_movie_person`, `dim_person`, `dim_franchise`. Dùng context manager để đóng kết nối; thiếu bảng được báo rõ. Việc tạo đặc trưng từ các views thuộc bước 2.

Nghiệm thu bước 1 trên Windows/Python 3.12.14: cài riêng `requirements-p04.txt` vào venv mới thành công, `pip check` không có xung đột, **174 test P04 đạt**. Mô phỏng chưa cài Optuna vẫn thu thập đủ 174 test. Bản sao mã nguồn cùng P03 và ZIP P02 (không có P02 giải nén sẵn) tự giải nén và đọc được **4.208 / 96.187 dòng**; đây là số của snapshot kiểm chứng, không phải điều kiện cố định trong mã nạp dữ liệu. Đã mở đọc cả sáu bảng Gold thật. Chưa chạy nghiệm thu trên Python 3.10/3.11 hay hệ điều hành khác.

Lệnh kiểm tra dữ liệu đúng cú pháp, vì tên thư mục `04_box_office_prediction` bắt đầu bằng số:

```bash
./.venv/Scripts/python.exe -X utf8 -c "import importlib; d=importlib.import_module('src.04_box_office_prediction.data'); a,b=d.load_raw_data(); print(len(a),len(b))"
```

### Commit 2 — đặc trưng đa nguồn và lịch sử

Đã có chế độ `experiments --prepare-features` dùng P03, Gold và membership P02, đọc P03 chỉ đến cuối validation. Bộ đặc trưng phiên bản mới gồm 74 cột trên snapshot hiện tại; không cố định số phim khi dữ liệu thay đổi. Các cột doanh thu, lợi nhuận, ROI, rating và tổng doanh thu franchise không được đưa vào X.

| Nhóm | Quy tắc |
| --- | --- |
| Mùa vụ | `sin/cos(2*pi*month/12)`, Hè 5–7, Lễ 11–12; tính nhất quán lại cho toàn bộ dữ liệu mới. Bundle cũ giữ quy ước P02 `month-1`, Hè 5–8. Không dùng ngày 01/01 placeholder của MovieLens làm tháng thật. |
| Thể loại | Hợp nhất Gold bridge với P03, 19 cờ TMDB và primary genre. Có cờ `other` cho Biography/nhãn ngoài TMDB, không tự đổi Biography thành Drama. `genre_count` đếm các thể loại được quan sát, không bảo đảm danh sách nguồn đầy đủ. |
| Metadata | MPAA G/PG, PG-13, R, Other và missing; cờ Mỹ, tiếng Anh, hãng lớn dựa trên taxonomy tên đã khai báo. Không biết ngôn ngữ/hãng thì giữ thiếu. |
| CPI | P03 dùng năm gốc **2001**, P04 mới dùng **2024** từ bảng CPI của P03. Giữ mục tiêu log doanh thu danh nghĩa; thêm `budget_real_log1p`, `cpi_deflator_log`, `release_decade_trend`. `budget_per_minute` dùng USD thực 2024/phút. Có hàm chuyển tiền thực/danh nghĩa hai chiều; năm ngoài bảng cần hệ số CPI rõ ràng. |
| Cạnh tranh | Đếm các phim khác cùng năm/tháng trong lịch P03/Gold có tháng thực, loại chính phim đó. Đây là mật độ catalog hồi cứu, không phải bằng chứng lịch phát hành đã được công bố trước dự báo. |
| Lịch sử | `HistoricalEntityEncoder.fit(X_train, y_reg_log)` lưu thống kê theo năm; `transform` chỉ tra năm `< t`, không cập nhật từ validation. Sức hút nhân sự/hãng dùng trung bình log doanh thu có làm trơn về trung bình lịch sử trước t; star hit rate dùng ROI ≥ 1. Số phim lịch sử được lấy trung bình theo các thực thể có mặt trong một phim. |
| Định danh | Tên nhân sự chuẩn hóa chỉ nối với person_key nếu duy nhất; tên trùng nhiều khóa bị loại khỏi fallback. Tên chưa có ID vẫn là liên kết ứng viên. Franchise lấy membership P02, khóa P03, collection Gold và Silver khớp duy nhất tên phim + năm; không tin trực tiếp tmdb_id của Silver. Không tìm thấy liên kết không chứng minh phim độc lập. |

`PreReleaseFeatureBuilder` là transformer sklearn, dùng được trong `make_enriched_pipeline()` để fit lại lịch sử/imputer/scaler trong mỗi fold hồi quy. Với phân loại, phải fit builder trên **log doanh thu train**, sau đó fit classifier trên nhãn ROI; không truyền nhãn 0/1 cho encoder doanh thu. `load_retrospective_study_data(enriched=True)` trả raw X và context ở cuối tuple; context chứa tham số builder và thông tin nguồn. Bộ nạp mặc định vẫn phục vụ baseline cũ để so sánh ở Commit 3.

Bundle mới có thể lưu builder train tại khóa `feature_builder`; khi đó `BoxOfficePredictor.predict_raw()` dùng cùng builder, nhận thêm `year`, thể loại, MPAA, tên nhân sự/hãng/franchise hoặc khóa thực thể đã phân giải. `year` và `budget_usd` là bắt buộc trong chế độ mới. Bundle cũ vẫn dùng hợp đồng raw cũ. Cột nhãn như `revenue` bị từ chối.

Nghiệm thu snapshot: train 2.898, validation 646. Tất cả các cột mùa vụ còn **2/2.898 = 0,0690%** thiếu, đạt **<0,1%**; tất cả cột thể loại/primary genre **0% thiếu**, thời lượng và ngân sách trên phút **0% thiếu**. Không xóa ba phim từng thiếu tháng và không đổi năm/nhãn/chia tập để đạt ngưỡng.

Phần bổ sung nguồn nằm trong [`release_date_evidence.csv`](../../docs/04_p04/release_date_evidence.csv). AFI ghi ngày phát hành Mỹ của *Five Days One Summer* là [7/11/1982](https://catalog.afi.com/Film/56780-FIVE-DAYS-ONE-SUMMER). Chương trình chỉ bổ sung khi khớp IMDb từ Gold, tên, đạo diễn và năm P03. P03 đang thiếu tháng ở thị trường Nhật; tháng Mỹ được dùng **như proxy khác thị trường**, được đánh dấu `release_month_market_proxy=1`, không khẳng định đó là tháng phát hành tại Nhật. Hai bản ghi AFI còn lại cho *O.C. and Stiggs* (1987 so với P03 1985) và *The House on Carroll Street* (1988 so với P03 1987) bị từ chối vì khác năm, tiếp tục giữ thiếu. Bảng bằng chứng có ngày đối chiếu, thị trường, URL nguồn và được lưu hash trong báo cáo; không có movie_key cố định trong mã nạp.

Kiểm tra chống rò rỉ được chạy trên **toàn bộ 2.898 phim train, tại từng năm t**: thay đổi toàn bộ nhãn năm ≥ t hoặc xóa các nhãn đó (NaN), fit lại encoder rồi đối chiếu từng thống kê lịch sử. Mọi kết quả bất biến, sai khác bằng 0. Unit test kiểm tra thêm trường hợp xóa cả dòng tương lai và không còn nhãn quá khứ nào. Encoder bỏ qua nhãn không quan sát được khi fit, không coi nhãn mất là doanh thu bằng 0. Các cột lịch sử vẫn thiếu khi không có phim trước hoặc chưa phân giải được thực thể; imputer học trong fold xử lý những trường hợp này. Chưa có kết luận mô hình tốt hơn trước Commit 3.

Chạy nghiệm thu (thư mục output phải mới):

```bash
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction/test_data_pipeline.py tests/test_04_box_office_prediction/test_predictor.py -q -p no:cacheprovider
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --prepare-features --output src/04_box_office_prediction/artifacts/commit2_check
./.venv/Scripts/python.exe -X utf8 -m pytest tests/test_04_box_office_prediction -q -p no:cacheprovider
```

Output gồm đúng hai file local: `feature_preparation.json` (độ thiếu theo tập/cohort, các fold, kiểm tra nghiệm thu, SHA-256 nguồn), `feature_preparation.joblib` (builder và ma trận phục vụ Commit 3). Báo cáo ghi `acceptance_checks.passed=true` khi đạt cả hai tiêu chí; nếu không đạt thì chương trình báo lỗi sau khi lưu báo cáo để đối chiếu. Thư mục `commit2_verified/` lưu lần kiểm chứng Commit 2. Chỉ nạp joblib tin cậy. Lệnh chuẩn bị này không sửa ZIP, mô hình, hình hoặc số liệu validation. **Tại Commit 2 có 187 test đạt**; tại Commit 5 có 252 test đạt. Lượt mới nhất ngày 30/11/2026 đạt 312 test P04/dashboard, xem phần đầu tài liệu.

Trên Windows từng gặp `PermissionError [WinError 5]` trong thư mục `%TEMP%/pytest-of-*` do quyền sở hữu thư mục tạm. Fixture `tests/test_04_box_office_prediction/conftest.py` chỉ chuyển `tmp_path` của test P04 vào `artifacts/pytest_tmp/` có quyền ghi, tạo thư mục riêng cho mỗi case và dọn sau test. Không thay vị trí tạm của các bộ test khác.

Dashboard Phân hệ 3 đã nối bundle thật. Tiếp theo cần nhóm phối hợp demo, kiểm tra các bên tiêu thụ P09, đánh giá độc lập khi có dữ liệu phù hợp và xử lý tiêu chí F1 hòa vốn còn thiếu. Chương báo cáo đã đồng bộ tại Commit 6 và cập nhật bản studio. `run_all.py` dùng số liệu thực nghiệm, nhãn ROI thật, ghi đè khi chạy lại và xuất sáu biểu đồ như mục Commit 4 phía trên. Không đổi tiêu chí chưa đạt thành pass khi đóng gói.

Huấn luyện hai mô hình, lưu bundle và tạo bảng/biểu đồ validation cho doanh thu và ROI trong một lệnh:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --run-revenue
```

Lệnh tạo `artifacts/revenue_run/` và không ghi đè thư mục đã có. Khi chạy lại, thêm `--output src/04_box_office_prediction/artifacts/revenue_run_moi` hoặc chọn một thư mục mới khác. Kết quả doanh thu nằm trong `validation/`, ROI trong `roi_validation/`. Báo cáo không đánh giá test.

Khi P01–P03 cập nhật, có thể chỉ định snapshot, mốc chia và từng fold qua CLI; dùng `--baseline-bundle` để so sánh hai phương án trên cùng validation mà không tự thay mô hình đã bàn giao. Xem [cách chạy với dữ liệu cập nhật](../../docs/04_p04/README.md#khi-nhóm-cập-nhật-dữ-liệu). Cần nguồn định danh đồng bộ và P02 hợp lệ; không thể bảo đảm chỉ số trên dữ liệu chưa biết sẽ tăng.

Bundle mới lưu hash từng khóa phim train để phát hiện trùng với validation khi so sánh. Bundle cũ thiếu bằng chứng này vẫn dùng được nhưng không xác minh được trùng phim; thay đổi `movie_key` giữa snapshot cũng cần nhóm đối chiếu riêng.

Thêm `--model-selection` vào lệnh `inspect_data` để tối ưu và so sánh các mô hình trên ba giai đoạn trong train; không dùng test trong bước này.

Chạy các nghiên cứu riêng bằng `python -m src.04_box_office_prediction.experiments` với một trong các cờ `--feature-study`, `--loss-study`, `--roi-study`, `--history-study`, `--franchise-study`. Hai cờ lịch sử chỉ là thí nghiệm hồi cứu ngoài danh sách P02; xem kết quả và giới hạn trong [tài liệu P04](../../docs/04_p04/README.md).

Các lệnh `experiments --training-plan` và `--save-training-plan` dưới đây thuộc **baseline Ridge/Logistic cũ**, không phải cách tái tạo GBDT đang bàn giao. Để chạy phương án hiện tại, dùng `python -m src.04_box_office_prediction.run_all`; không ghi baseline cũ vào đường dẫn model hiện tại.

Lệnh `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --training-plan` fit Ridge cho doanh thu và chọn phương án ROI theo các fold thời gian. Lệnh chỉ báo validation, không chạy test; pipeline tồn tại trong bộ nhớ, chưa lưu.

Dùng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --save-training-plan --output src/04_box_office_prediction/artifacts/legacy_baseline/training_plan.joblib` nếu cần tái lập baseline cũ. Chọn đường dẫn riêng chưa tồn tại để giữ model hiện tại. Chỉ nạp file joblib từ nguồn tin cậy.

So sánh Ridge và các mô hình cây theo MAE USD qua ba giai đoạn train: `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --revenue-benchmark`. Lệnh chọn theo train, chỉ báo validation của mô hình được chọn và không thay bundle.

Tạo bảng và biểu đồ validation bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.error_analysis`. Báo cáo mặc định được lưu ở `artifacts/revenue_validation/` và không ghi đè; dùng `--output-dir <thu-muc-moi>` để chạy lại. Biểu đồ ngân sách là kịch bản giả định, không chứng minh tăng kinh phí làm tăng doanh thu.

## Dự đoán một phim

Ví dụ dùng GBDT hiện tại từ ZIP bàn giao, chạy tại thư mục gốc dự án:

```python
import importlib

BoxOfficePredictor = importlib.import_module(
    "src.04_box_office_prediction.predictor"
).BoxOfficePredictor

predictor = BoxOfficePredictor().for_input_profile("sparse")
movie = {
    "year": 2009,
    "budget_usd": 12_000_000,  # USD danh nghĩa; số minh họa
    "runtime_minutes": 110,
    "release_month": 6,
    "genre": "Action, Adventure",
    "mpaa": "PG-13",
    "country": "United States",
    "original_language": "en",
}
print(predictor.predict_one_raw(movie)["prediction"])
```

`predict_raw` tính các đặc trưng ngân sách và tháng theo P02; không tự suy đoán tháng, cạnh tranh hoặc nhân sự chưa biết. Nó nhận một mapping hoặc `DataFrame`, giữ index và trả bảng kết quả. `predict` vẫn nhận các đặc trưng P02 đã tính sẵn. Cột thiếu được xử lý bởi pipeline đã lưu; `missing_feature_count` cho biết số cột thiếu và `budget_imputed` đánh dấu ngân sách thiếu. Cột lạ, dữ liệu sai miền và dòng thiếu toàn bộ đặc trưng bị từ chối. Dự đoán có nhiều đặc trưng thiếu cần được đọc thận trọng. Để giao diện nhận JSON, có thể dùng `predictor.predict_raw(movie).to_dict(orient="records")[0]`; tên và ID phim cần được phía gọi giữ riêng.

Với một phim, gọi `predictor.predict_one_raw(movie)` để nhận dict có `schema_version`, kết quả tại `prediction`, danh sách đặc trưng thiếu và trạng thái hồi cứu; dict chuyển được thành JSON. Xem [đầu vào, đầu ra và cách chuẩn bị gói](../../docs/04_p04/README.md).

Nếu không truyền đường dẫn, `BoxOfficePredictor()` ưu tiên ZIP bàn giao có checksum; chỉ dùng `artifacts/training/training_plan.joblib` khi không có ZIP. Muốn nạp bundle từ một lần nghiên cứu riêng, truyền đường dẫn tường minh; không coi đó là model bàn giao mặc định.

Kết quả gồm doanh thu USD danh nghĩa, khoảng `revenue_usd_p10/p90`, `expected_roi_pct` và ba xác suất đã hiệu chỉnh: `prob_breakeven` (ROI ≥ 0), `high_roi_score`/`prob_high_roi` (ROI ≥ 1), `prob_blockbuster` (ROI ≥ 2,5). Mỗi tác vụ dùng model riêng; xác suất phân loại không suy ra bằng công thức từ doanh thu điểm. Metadata vẫn chưa được chứng nhận tiền phát hành, nên giữ phạm vi hồi cứu. Năm không có CPI trong bundle cần hệ số `cpi_multiplier` có nguồn rõ ràng.

Snapshot đã kiểm tra có 4.036 phim lịch sử ứng viên: train 2.898, validation 646, test cũ 492. **GBDT trước bổ sung studio** trên validation có RMSE log **0,7875**, R² log **0,5982**, MAE **83,43 triệu USD**, MdAPE **45,21%** và F1 bom tấn **0,6275**. Không đánh giá lại test trong lượt này; validation đã được xem lặp và test cũ từng được xem. Số dòng chỉ mô tả snapshot, không cố định trong loader.

## Nghiên cứu phân loại ROI cũ

Các lệnh và số liệu dưới đây thuộc baseline v1, giữ để tra cứu lịch sử. Không chạy chúng để thay báo cáo GBDT hiện tại; dùng `run_all.py` và `ket_qua_validation.json` cho bản hiện tại.

Chạy `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --roi-benchmark` để so sánh sáu cấu hình Logistic theo AP trên ba fold train. Ngưỡng được chọn theo F1 trên các dự đoán ngoài mẫu của cùng fold, rồi chỉ báo validation; lệnh không đổi bundle và không đánh giá test. Vì đã thử nhiều phương án và chọn ngưỡng trên cùng fold, kết quả lựa chọn có thể lạc quan.

Phép thử bổ sung chỉ dùng train: `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --regression-robust-study` so sánh Ridge/spline, còn `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.classification_selection --forward-threshold-study` chọn ngưỡng từ fold trước. Cả hai không thay bundle và không phải đánh giá độc lập.

Tạo báo cáo của **bundle hiện tại** bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.classification_selection --report`. Kết quả gồm `validation_predictions.csv`, `validation_summary.json` và `validation_roi.png` trong `artifacts/roi_validation/`. Báo cáo chỉ đánh giá validation, kiểm tra hai dấu vân tay nguồn chính và không ghi đè; thêm `--output-dir <thu-muc-moi>` khi chạy lại. Trong CSV, TP là dự đoán đúng ROI cao, TN là đúng ROI không cao, FP là dự đoán nhầm cao và FN là bỏ sót ROI cao.

Bundle v1 từng đạt precision **0,5119**, recall **0,6491**, F1 **0,5724**, AP **0,5745**, balanced accuracy **0,6093**. Mốc dự đoán tất cả ROI cao có F1 **0,5818**, AP **0,4102** và balanced accuracy **0,5000**. Cấu hình Logistic cân bằng lớp từng đạt AP trung bình fold **0,4229** so với **0,4220** của v1; validation F1 **0,5871**, AP **0,5754**. Những kết quả này không mô tả model mặc định hiện nay.

Trên validation của v1, MAPE doanh thu từng là **81,61%**, PR-AUC ROI hình thang **0,5726**. Đây là lịch sử, không thay cho MAPE **84,91%** và AP bom tấn **0,6878** của GBDT studio hiện tại. MAPE khác MdAPE; PR-AUC hình thang khác average precision.

Lần kiểm tra bản bàn giao cũ: **157 bài kiểm thử P04 đạt**; nghiệm thu Commit 3 xem phần đầu tài liệu.

## Giới hạn và việc tiếp theo

Các đặc trưng P02 là ứng viên hồi cứu, chưa được chứng nhận có sẵn trước công chiếu. Cần duy trì cảnh báo về định danh, độ thiếu và khác biệt nguồn khi xây dựng mô hình.

ZIP hiện tại đã dùng encoder lịch sử Star Power/franchise của Commit 2; chưa chứng minh tác động riêng bằng ablation hay xác minh thời điểm sẵn có theo ngày. Dashboard Phân hệ 3 đã nối `BoxOfficePredictor` thật tại `src/10_web_dashboard/data_gateway.py`, không còn mô hình giả lập 500 mẫu. Form nhận năm/metadata thực, trả USD/khoảng dự báo/ba xác suất và giải thích cây phần dư log trên đúng phim nhập. Đường cong ngân sách chạy batch inference, không phải quy luật nhân quả. Xem [báo cáo P04](../../docs/04_p04/BAO_CAO_P04.md) và `dashboard_integration` trong [JSON validation](../../docs/04_p04/ket_qua_validation.json).
