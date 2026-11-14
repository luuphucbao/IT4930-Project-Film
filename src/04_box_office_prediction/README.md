# P04 — Chuẩn bị dữ liệu dự báo doanh thu

**Trạng thái:** Đã tạo gói bàn giao mô hình hồi cứu P04; chưa đánh giá trên dữ liệu độc lập mới.

## File hiện có

| File | Nhiệm vụ |
| --- | --- |
| `config.py` | Đường dẫn dữ liệu và mốc năm của thực nghiệm. |
| `data.py` | Chọn phim lịch sử, tách đầu vào và mục tiêu, chia tập theo thời gian. |
| `data_checks.py` | Báo cáo dữ liệu thiếu, đối chiếu ngân sách, cảnh báo định danh và kiểm tra đặc trưng P02. |
| `preprocessing.py` | Tạo bộ điền trung vị kèm cột đánh dấu thiếu. |
| `predictor.py` | Nạp bundle, chuyển thông tin phim và dự đoán doanh thu/ROI. |
| `delivery.py` | Tạo gói bàn giao mô hình, mã dự đoán, manifest và checksum. |
| `baseline.py` | Huấn luyện và đánh giá Dummy, Ridge trên tập validation. |
| `classification.py` | Tạo nhãn ROI ≥ 2,5 và đánh giá baseline phân loại. |
| `experiments.py` | So sánh mô hình và chạy các nghiên cứu đặc trưng train/validation. |
| `history_audit.py` | Khảo sát lịch sử Star Power và franchise. |
| `tuning.py` | Thử Optuna cho Huber theo các giai đoạn trong train. |
| `classification_selection.py` | Chọn ngưỡng và so sánh phân loại theo thời gian. |
| `error_analysis.py`, `feature_importance.py` | Phân tích sai số và đặc trưng trên validation. |
| `requirements-p04.txt` | Thư viện bổ sung đã dùng trong môi trường P04. |
| `inspect_data.py` | Chạy các bước khảo sát và thử nghiệm hiện tại. |

Các file so sánh phục vụ thực nghiệm và tái lập. Gói bàn giao cục bộ ở `deliveries/p04/p04-release-01/` gồm ZIP, checksum và hướng dẫn; xem [cách sử dụng gói](../../docs/04_p04/README.md#5-sử-dụng-gói-bàn-giao-p04).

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

Các bước tiếp theo: tích hợp đặc trưng đa nguồn vào huấn luyện; đánh giá mô hình và xác suất; nối P09/P10 với bundle thật; sửa biểu đồ và đồng bộ báo cáo. Hiện `run_all.py` còn biểu đồ dùng số ghi sẵn và đường PR/ROC dùng nhãn dự đoán; chưa dùng lệnh này để tái xuất báo cáo hoặc ghi đè gói bàn giao trước khi sửa các điểm đó.

Huấn luyện hai mô hình, lưu bundle và tạo bảng/biểu đồ validation cho doanh thu và ROI trong một lệnh:

```bash
./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --run-revenue
```

Lệnh tạo `artifacts/revenue_run/` và không ghi đè thư mục đã có. Khi chạy lại, thêm `--output src/04_box_office_prediction/artifacts/revenue_run_moi` hoặc chọn một thư mục mới khác. Kết quả doanh thu nằm trong `validation/`, ROI trong `roi_validation/`. Báo cáo không đánh giá test.

Khi P01–P03 cập nhật, có thể chỉ định snapshot, mốc chia và từng fold qua CLI; dùng `--baseline-bundle` để so sánh hai phương án trên cùng validation mà không tự thay mô hình đã bàn giao. Xem [cách chạy với dữ liệu cập nhật](../../docs/04_p04/README.md#khi-nhóm-cập-nhật-dữ-liệu). Cần nguồn định danh đồng bộ và P02 hợp lệ; không thể bảo đảm chỉ số trên dữ liệu chưa biết sẽ tăng.

Bundle mới lưu hash từng khóa phim train để phát hiện trùng với validation khi so sánh. Bundle cũ thiếu bằng chứng này vẫn dùng được nhưng không xác minh được trùng phim; thay đổi `movie_key` giữa snapshot cũng cần nhóm đối chiếu riêng.

Thêm `--model-selection` vào lệnh `inspect_data` để tối ưu và so sánh các mô hình trên ba giai đoạn trong train; không dùng test trong bước này.

Chạy các nghiên cứu riêng bằng `python -m src.04_box_office_prediction.experiments` với một trong các cờ `--feature-study`, `--loss-study`, `--roi-study`, `--history-study`, `--franchise-study`. Hai cờ lịch sử chỉ là thí nghiệm hồi cứu ngoài danh sách P02; xem kết quả và giới hạn trong [tài liệu P04](../../docs/04_p04/README.md).

Chạy phương án đã chốt bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --training-plan`. Lệnh fit Ridge cho doanh thu và chọn phương án ROI theo các fold thời gian; snapshot hiện tại chọn Logistic. Lệnh chỉ báo validation, không chạy test. Pipeline tồn tại trong bộ nhớ, chưa lưu. Phương án ROI, ngưỡng và chỉ số được tính lại khi chạy; xem cấu hình và hạn chế trong tài liệu P04.

Dùng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --save-training-plan` để huấn luyện và lưu hai pipeline cùng cấu hình vào một bundle `artifacts/training/training_plan.joblib`. Bundle được Git bỏ qua và không bị ghi đè; chạy lại với `--output <duong-dan-moi>` nếu cần bản khác. Chỉ nạp file joblib từ nguồn tin cậy; xem chi tiết trong tài liệu P04.

So sánh Ridge và các mô hình cây theo MAE USD qua ba giai đoạn train: `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --revenue-benchmark`. Lệnh chọn theo train, chỉ báo validation của mô hình được chọn và không thay bundle.

Tạo bảng và biểu đồ validation bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.error_analysis`. Báo cáo mặc định được lưu ở `artifacts/revenue_validation/` và không ghi đè; dùng `--output-dir <thu-muc-moi>` để chạy lại. Biểu đồ ngân sách là kịch bản giả định, không chứng minh tăng kinh phí làm tăng doanh thu.

## Dự đoán một phim

Lớp có thể nhận thông tin phim ở dạng gốc. Ví dụ trong Python tại thư mục gốc dự án:

```python
import importlib

BoxOfficePredictor = importlib.import_module(
    "src.04_box_office_prediction.predictor"
).BoxOfficePredictor

predictor = BoxOfficePredictor(
    "src/04_box_office_prediction/artifacts/revenue_run/training_plan.joblib"
)
movie = {
    "budget_usd": 12_000_000,  # USD danh nghĩa; số minh họa
    "runtime_minutes": 110,
    "release_month": 6,
    "genre_count": 2,
    "cast_count": 10,
    "director_count": 1,
    "lead_cast_count": 5,
    "competition_density_snapshot": None,
}
print(predictor.predict_raw(movie).to_string(index=False))
```

`predict_raw` tính các đặc trưng ngân sách và tháng theo P02; không tự suy đoán tháng, cạnh tranh hoặc nhân sự chưa biết. Nó nhận một mapping hoặc `DataFrame`, giữ index và trả bảng kết quả. `predict` vẫn nhận các đặc trưng P02 đã tính sẵn. Cột thiếu được xử lý bởi pipeline đã lưu; `missing_feature_count` cho biết số cột thiếu và `budget_imputed` đánh dấu ngân sách thiếu. Cột lạ, dữ liệu sai miền và dòng thiếu toàn bộ đặc trưng bị từ chối. Dự đoán có nhiều đặc trưng thiếu cần được đọc thận trọng. Để giao diện nhận JSON, có thể dùng `predictor.predict_raw(movie).to_dict(orient="records")[0]`; tên và ID phim cần được phía gọi giữ riêng.

Với một phim, gọi `predictor.predict_one_raw(movie)` để nhận dict có `schema_version`, kết quả, danh sách đặc trưng thiếu và trạng thái hồi cứu; dict chuyển được thành JSON. Xem [đầu vào, đầu ra và cách chuẩn bị gói](../../docs/04_p04/README.md#5-sử-dụng-gói-bàn-giao-p04).

Nếu không truyền đường dẫn, `BoxOfficePredictor()` dùng bundle mặc định ở `artifacts/training/training_plan.joblib`. Để dùng mô hình từ lần `--run-revenue` khác, truyền đường dẫn bundle của lần chạy đó như ví dụ trên.

Kết quả gồm doanh thu danh nghĩa USD (`predicted_revenue_usd`), điểm ROI, loại điểm, ngưỡng và nhãn `roi_high`. Điểm Logistic chưa được chứng minh hiệu chỉnh; điểm từ mô hình hồi quy không phải xác suất. Hai tác vụ dùng hai mô hình riêng. Nếu doanh thu trên thang log dự đoán âm, doanh thu USD được đặt về 0 và `revenue_clipped_at_zero` bật; giá trị log gốc vẫn được trả về. Các đặc trưng P02 chưa được chứng nhận có sẵn trước công chiếu, nên kết quả chỉ dùng trong phạm vi hồi cứu.

Với snapshot đã kiểm tra: 4.036 phim lịch sử ứng viên; train 2.898, validation 646, test 492. Ridge trên validation có MAE **91,04 triệu USD**, trung vị sai lệch tuyệt đối **50,56 triệu USD**, trung vị sai lệch phần trăm **48,03%** và RMSE log **0,9000**. Logistic có F1 **0,5724**. Trước đó, phương án Huber/Logistic cũ đã được đánh giá trên test hồi cứu; các kết quả test đó không phải kết quả test của phương án hiện tại. Validation đã được dùng lặp lại và test đã được xem; xem chi tiết trong tài liệu P04.

## Đánh giá phân loại ROI

Chạy `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --roi-benchmark` để so sánh sáu cấu hình Logistic theo AP trên ba fold train. Ngưỡng được chọn theo F1 trên các dự đoán ngoài mẫu của cùng fold, rồi chỉ báo validation; lệnh không đổi bundle và không đánh giá test. Vì đã thử nhiều phương án và chọn ngưỡng trên cùng fold, kết quả lựa chọn có thể lạc quan.

Phép thử bổ sung chỉ dùng train: `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.experiments --regression-robust-study` so sánh Ridge/spline, còn `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.classification_selection --forward-threshold-study` chọn ngưỡng từ fold trước. Cả hai không thay bundle và không phải đánh giá độc lập.

Tạo báo cáo của **bundle hiện tại** bằng `./.venv/Scripts/python.exe -X utf8 -m src.04_box_office_prediction.classification_selection --report`. Kết quả gồm `validation_predictions.csv`, `validation_summary.json` và `validation_roi.png` trong `artifacts/roi_validation/`. Báo cáo chỉ đánh giá validation, kiểm tra hai dấu vân tay nguồn chính và không ghi đè; thêm `--output-dir <thu-muc-moi>` khi chạy lại. Trong CSV, TP là dự đoán đúng ROI cao, TN là đúng ROI không cao, FP là dự đoán nhầm cao và FN là bỏ sót ROI cao.

Trên snapshot hiện tại, bundle đạt precision **0,5119**, recall **0,6491**, F1 **0,5724**, AP **0,5745**, balanced accuracy **0,6093**. Mốc dự đoán tất cả ROI cao có F1 **0,5818**, AP **0,4102** và balanced accuracy **0,5000**; mốc này không nhận diện ROI không cao. Cấu hình Logistic cân bằng lớp đạt AP trung bình fold **0,4229** so với **0,4220** hiện tại; validation F1 **0,5871** và AP **0,5754**. Khác biệt nhỏ và validation đã được xem nhiều lần; cấu hình này mới là khảo sát, chưa thay bundle.

Trên cùng validation, MAPE doanh thu là **81,61%**, còn PR-AUC ROI tính theo hình thang là **0,5726**. MAPE là trung bình, khác trung vị sai lệch phần trăm 48,03%; PR-AUC hình thang cũng khác average precision. Các JSON được tạo lại bằng mã mới có thêm hai chỉ số này; báo cáo cũ không bị ghi đè.

Lần kiểm tra gần nhất: **157 bài kiểm thử P04 đạt**.

## Giới hạn và việc tiếp theo

Các đặc trưng P02 là ứng viên hồi cứu, chưa được chứng nhận có sẵn trước công chiếu. Cần duy trì cảnh báo về định danh, độ thiếu và khác biệt nguồn khi xây dựng mô hình.

Star Power và franchise mới được khảo sát, chưa đưa vào mô hình. Cần đánh giá độc lập khi có dữ liệu phù hợp; xem [báo cáo kết quả P04](../../docs/04_p04/BAO_CAO_P04.md), [JSON kết quả validation](../../docs/04_p04/ket_qua_validation.json) và tài liệu bàn giao.
