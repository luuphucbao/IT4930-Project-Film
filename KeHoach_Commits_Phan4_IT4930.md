# KẾ HOẠCH TRIỂN KHAI & SỬA CHỮA PHẦN 4 (P04): BOX OFFICE PREDICTION & BLOCKBUSTER MODELING
**Học phần:** IT4930 — Nhập môn Khoa học Dữ liệu  
**Phân hệ:** Phần 4 (`src/04_box_office_prediction` & `docs/04_p04`)  
**Người phụ trách:** Nguyễn Đức Nguyên (MSSV: 202416305)  
**Nhánh kiểm tra:** `origin/feature/p04-box-office-prediction` (commit `ae94888`)  
**Nhánh phát triển đề xuất:** `feature/p04-box-office-remediation` (tách từ `feature/p04-box-office-prediction` hoặc `main`)

---

## 1. ĐÁNH GIÁ HIỆN TRẠNG & KHOẢNG TRỐNG KỸ THUẬT (GAP ANALYSIS)

### 1.1. Những hạng mục đã làm tốt (Baseline hiện tại trên `feature/p04-box-office-prediction`)
Qua kiểm tra toàn bộ 16 commits và 43 tệp tin trên nhánh `origin/feature/p04-box-office-prediction`, thành viên phụ trách Phần 4 đã xây dựng được một nền tảng thực nghiệm kỷ luật và có nhiều điểm sáng kỹ thuật:
1. **Kỷ luật chống rò rỉ dữ liệu hậu phát hành (Strict Pre-Release Anti-Leakage):** Tệp `src/04_box_office_prediction/data.py` và `preprocessing.py` đã loại bỏ triệt để các biến hậu phát hành (`imdb_rating`, `imdb_votes`, `metascore`, `vote_average`, `awards_count`, `nominations_count`, `revenue`, `roi`, `is_blockbuster`) khỏi ma trận đặc trưng $X$, đồng thời chỉ `fit` bộ biến đổi (`SimpleImputer(strategy="median", add_indicator=True)`, `StandardScaler()`) bên trong từng lát cắt thời gian (`train <= 2001`, các fold nội bộ `(1990, 1991, 1994)`, `(1994, 1995, 1998)`, `(1998, 1999, 2001)`).
2. **Kiểm định vệ sinh dữ liệu đầu vào (`data_checks.py`, `inspect_data.py`):** Đã kiểm chứng khớp nối 1-1 giữa nhãn tài chính P03 (`4,208` phim) và bảng đặc trưng P02 (`96,187` phim), loại trừ 14 phim nghi vấn sai lệch thực thể (`er_suspects.csv`) và tách riêng 158 phim năm 2026 bị kiểm duyệt phải (*right-censoring*), giữ lại tập lịch sử sạch gồm `4,036` phim (`train = 2,898`, `val = 646`, `test = 492`).
3. **Hệ thống thực nghiệm & kiểm định thống kê đa dạng (`experiments.py`, `tuning.py`, `history_audit.py`):** Đã thử nghiệm nhiều họ mô hình (Dummy, Ridge, Lasso, HuberRegressor, LightGBM, CatBoost, XGBoost), tinh chỉnh siêu tham số bằng Optuna trên các fold thời gian lăn (*rolling temporal folds*), kiểm định thống kê *paired t-test* trên sai số tuyệt đối của 1.604 phim out-of-fold, và thực hiện hậu kiểm lịch sử (*retrospective temporal audit*) cho *Star Power* và *Franchise history*.
4. **Đóng gói lớp suy luận & bộ kiểm thử đơn vị (`predictor.py`, `delivery.py`, `tests/test_04_box_office_prediction/`):** Đã xây dựng lớp `BoxOfficePredictor` hỗ trợ dự báo từ bảng đặc trưng P02 (`predict`) hoặc dữ liệu thô cấp xưởng phim (`predict_raw`, `predict_one_raw`), đóng gói gói bàn giao `deliveries/p04/p04-release-01/p04-release-01-team.zip` kèm mã băm SHA-256 và 10 tệp unit test.

---

### 1.2. Các khoảng trống kỹ thuật & vi phạm quy chuẩn cần hoàn thiện
Đối chiếu chi tiết giữa nhánh `origin/feature/p04-box-office-prediction` với **Kế hoạch BTL (`KeHoach_BTL_IT4930_Nhom.tex` — Mục 1.2 Bài toán 1, Mục 6, Bảng RACI và Hộp đặc tả P04)** cùng **Quy chuẩn kỹ thuật nhóm (`huong_dan.txt` — Mục 1 đến Mục 9)** cho thấy **07 khoảng trống cốt lõi (Gaps)** cần khắc phục triệt để:

| Mã Gap | Hạng mục yêu cầu (Theo `KeHoach_BTL_IT4930_Nhom.tex` & `huong_dan.txt`) | Hiện trạng trên `feature/p04-box-office-prediction` | Tác động đến dự án & các phân hệ hạ nguồn (P09, P10) |
| :--- | :--- | :--- | :--- |
| **G1** | **Thiết kế ma trận đặc trưng tiền phát hành đầy đủ & khắc phục đứt gãy dữ liệu giữa 2 cohort (`archive` vs. `tmdb_historical`)** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 139, 366–375, 572–575; `huong_dan.txt` Mục 3). | P04 chỉ lấy nguyên vẹn 11 cột số từ `p04_candidate_features.parquet`, dẫn đến 3 lỗi nghiêm trọng:<br>1. **43,58% dòng tập `train <= 2001` (`1.263/2.898` phim thuộc `archive`) bị `NaN` ở 8/11 đặc trưng** (`release_month_sin/cos`, `is_summer_release`, `genre_count`, `cast_count`, `director_count`, `lead_cast_count`, `competition_density_snapshot`) do P02 chỉ trích xuất từ bảng TMDB, trong khi bảng `p03_analysis_table.parquet` (mà P04 đã đọc vào) có sẵn **99,9% `release_month`**, **100% `genre`/`primary_genre_tmdb`**, **100% `runtime_min`**, `mpaa`, `country`, `director`, `star`.<br>2. **Thiếu hoàn toàn định danh thể loại (One-hot 19 thể loại chuẩn / Primary Genre)**, phân loại độ tuổi (`mpaa`) và quốc gia sản xuất (`country`).<br>3. **Trượt giá danh nghĩa (Nominal USD Drift) xuyên 100 năm (1925–2025):** Huấn luyện trên `budget` và `revenue` danh nghĩa của giai đoạn $\le 2001$ nhưng dự báo cho giai đoạn $2002\text{--}2025$ mà không chuẩn hóa theo CPI (`budget_real`, `revenue_real` đã có sẵn 100% trong P03) hoặc đặc trưng xu thế thời gian, đồng thời cầu nối `Star Power` trong `history_audit.py` chỉ khớp qua `bridge_movie_person` (bỏ sót 43,8% phim `archive` chỉ có tên đạo diễn/diễn viên dạng chuỗi trong `p03_analysis_table`). | Khiến các mô hình cây (LightGBM, CatBoost, XGBoost) bị suy biến trên tập train (phải điền hằng số median cho 43,6% mẫu huấn luyện) và thua mô hình tuyến tính đơn giản `Ridge(alpha=1.0)` ($R^2_{\log} = 0.4753$, $\text{RMSE}_{\log} = 0.9000$, MAPE $= 81.61\%$) và `LogisticRegression(C=1.0)` (F1 $= 0.5724$, **thấp hơn cả baseline ngây thơ đoán toàn bộ lớp dương** với F1 $= 0.5818$). |
| **G2** | **Mô hình bàn giao phải là GBDT (LightGBM / CatBoost) kết hợp hàm mất mát kháng nhiễu Huber & đáp ứng hợp đồng đầu ra cho P09 (SHAP) và P10 (What-If Simulator)** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 240, 368–393, 409–421, 567, 694). | Do hệ quả của **G1**, P04 đã đóng gói `Ridge(alpha=1.0)` (hồi quy doanh thu) và `LogisticRegression(C=1.0)` (phân loại `roi >= 1.0`) làm mô hình chính thức trong `training_plan.joblib`. Ngoài ra:<br>- Nhãn phân loại đang đặt ở ngưỡng `roi >= 1.0` ($\text{doanh thu} \ge 2 \times \text{kinh phí}$, tỷ lệ dương tới 41,02%), chưa cung cấp xác suất hòa vốn $P(\text{ROI} \ge 0)$ và xác suất bom tấn chuẩn kế hoạch $P(\text{ROI} \ge 2.5)$ ($\text{doanh thu} \ge 3.5 \times \text{kinh phí}$, hoặc đa ngưỡng thực tiễn) cùng $\mathbb{E}[\text{ROI}\%]$ cho kịch bản 3 của P10 (`docs/04_p04/README.md` dòng 246 tự thừa nhận thiếu sót này). | **Phá vỡ hợp đồng tích hợp với P09 và P10:**<br>- **P09 (Model Explainability)** yêu cầu mô hình cây GBDT từ P04 để khởi tạo `shap.TreeExplainer` tạo đồ thị *SHAP Beeswarm* và *SHAP Waterfall* (`KeHoach_BTL_IT4930_Nhom.tex` dòng 240, 407, 694). Truyền `Ridge`/`LogisticRegression` vào `shap.TreeExplainer` sẽ gây lỗi `InvalidModelError` ngay lập tức.<br>- **P10 (Executive Dashboard)** thiếu các trường xác suất hòa vốn $P(\text{ROI} \ge 0)$, xác suất bom tấn $P(\text{ROI} \ge 2.5)$ và khoảng dự báo tin cậy (Prediction Intervals / Quantile Regression) cho *Pre-Release Greenlight Simulator*. |
| **G3** | **Khả năng tái lập Out-of-the-Box (Zero-Config Clone & Run) và Kịch bản thực thi 1 lệnh duy nhất `run_all.py`** (`huong_dan.txt` Mục 2 dòng 47–54 & Mục 5.B). | 1. **Đường dẫn dữ liệu đầu vào bị hardcode vào thư mục cục bộ không tồn tại trên Git:** `src/04_box_office_prediction/config.py` trỏ cứng `P02_RUN = PROJECT_ROOT / "src/02_data_quality/artifacts/team-release-02/delivery-656d7637f5714ca081ff"` và `P03_RELEASE = PROJECT_ROOT / "deliveries/p03/p03-release-01/data"`. Cả hai đường dẫn này đều **không tồn tại trên kho Git** (trên Git, dữ liệu P02 nằm tại `deliveries/p02/p02-release-02/p02-release-02-team.zip` hoặc `src/02_data_quality/artifacts/p02-release-02/features/`, còn P03 nằm tại `src/03_eda_analytics/outputs/p03_analysis_table.parquet` và `src/03_eda_analytics/extra/outputs/er_suspects.csv`).<br>2. **Khởi tạo `BoxOfficePredictor()` mặc định bị lỗi `FileNotFoundError`** trên máy mới clone vì `DEFAULT_BUNDLE` trỏ tới `src/04_box_office_prediction/artifacts/training/training_plan.joblib` (đã bị `.gitignore`) mà không tự động fallback sang gói zip `deliveries/p04/p04-release-01/p04-release-01-team.zip`.<br>3. **Thiếu `run_all.py` và cơ chế ghi đè (idempotent overwrite):** Không có `src/04_box_office_prediction/run_all.py`; các hàm `save_retrospective_training_plan`, `write_revenue_validation_report`, `build_delivery` đều ném lỗi `FileExistsError` khi chạy lại và không tự động cập nhật `docs/04_p04/ket_qua_validation.json` hay `docs/04_p04/figures/`. | Bất kỳ thành viên nào trong nhóm (P09, P10, nhóm tích hợp) hoặc giảng viên chấm bài clone nhánh này về và chạy `python -m src.04_box_office_prediction.experiments` hoặc `BoxOfficePredictor()` đều gặp lỗi `FileNotFoundError` ngay lập tức. |
| **G4** | **Tương thích môi trường Python & Quản lý thư viện phụ thuộc (`requirements.txt`, `requirements-p04.txt`, `pytest`)** (`huong_dan.txt` Mục 5). | 1. Tệp `src/04_box_office_prediction/requirements-p04.txt` và `requirements-inference.txt` (trong gói zip) ghim cứng các **phiên bản thư viện không tồn tại trên PyPI chính thức** (`numpy==2.5.4`, `pandas==3.1.0`, `scikit-learn==1.9.1`, `joblib==1.6.0`, `lightgbm==4.7.0`, `xgboost==3.4.1`, `optuna==5.0.0`), khiến lệnh `pip install -r src/04_box_office_prediction/requirements-p04.txt` thất bại 100% trên mọi máy chuẩn và CI/CD.<br>2. Tệp `tuning.py` import cứng `import optuna` ở đầu tệp mà không có cơ chế fallback hoặc khai báo đồng bộ trong `requirements.txt` gốc, làm lệnh `pytest tests/test_04_box_office_prediction` bị gãy ngay bước collection (`ModuleNotFoundError: No module named 'optuna'`). | Không thể cài đặt môi trường bằng `pip install` từ tệp requirements đã giao và làm gãy bộ kiểm thử tự động `pytest` của toàn dự án. |
| **G5** | **Đồ họa học thuật chuẩn xuất bản 300 DPI & Hệ thống biểu đồ chẩn đoán toàn diện** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 385–392, 709–713; `huong_dan.txt` Mục 6 & Mục 9). | 1. Cả 3 hình trong `docs/04_p04/figures/` (`validation_revenue.png`, `validation_roi.png`, `budget_response_example.png`) đang xuất ở độ phân giải thấp **150 DPI** (`dpi=150` tại `error_analysis.py` dòng 431, 444 và `classification_selection.py` dòng 685), vi phạm quy chuẩn tối thiểu **300 DPI**.<br>2. Số lượng và chiều sâu biểu đồ quá sơ sài (chỉ có 3 hình cơ bản), thiếu các biểu đồ chẩn đoán quan trọng theo đặc tả Mục 6 (`KeHoach_BTL_IT4930_Nhom.tex`): biểu đồ so sánh hiệu năng đa mô hình trên thang $\log$ và USD thực, biểu đồ hiệu chỉnh ngưỡng tối ưu hóa lợi nhuận kỳ vọng & đường cong Precision-Recall / ROC đa ngưỡng (Break-even vs. Blockbuster), biểu đồ tầm quan trọng đặc trưng (GBDT Feature Importance & Permutation Importance), và phân tích sai số phần dư theo phân vị kinh phí / thể loại. | Giảm chất lượng trực quan của chương P04 trong báo cáo tổng kết LaTeX khi in ấn hoặc phóng lớn, thiếu minh chứng trực quan cho lập luận lựa chọn mô hình GBDT và ngưỡng quyết định kinh doanh. |
| **G6** | **Tính toàn vẹn của Báo cáo Tổng kết `BaoCao_TongKet_IT4930.tex` & Chuẩn hóa `docs/04_p04/chapter_p04.tex`** (`KeHoach_BTL_IT4930_Nhom.tex` & `huong_dan.txt` Mục 9). | 1. **Sửa đổi trái phép nội dung Chương 1 (của P01) trong `BaoCao_TongKet_IT4930.tex`:** Commit `b2f6c78` của P04 đã tự ý sửa bài toán kinh doanh chung ở Chương 1 (dòng 158, 185–189, 211, 299, 335) để hạ mục tiêu toàn dự án xuống theo kết quả `Ridge`/`LogisticRegression` của riêng P04, đồng thời **bỏ quên** việc bổ sung tiểu mục `\subsection{Hồ sơ chuyên đề Phần 4: ...}` vào Mục 1.2 (nơi P01, P02, P03, P05, P06 đều có hồ sơ chuyên đề đồng nhất).<br>2. Trong `docs/04_p04/chapter_p04.tex`, bảng hồ sơ đầu chương chưa tuân thủ mẫu hộp tiêu đề đỏ SOICT (`\multicolumn{2}{|>{\columncolor{soictred!10}}p{...}|}{HỒ SƠ ĐÓNG GÓP: PHẦN 4 ...}`) thống nhất với các chương khác; tệp `BaoCao_TongKet_IT4930.pdf` chưa được biên dịch cập nhật. | Gây xung đột merge (merge conflict) và làm sai lệch định hướng học thuật chung của toàn nhóm ở Chương 1; mất tính đồng nhất về hình thức trình bày giữa Chương P04 và các chương P01–P06 trong báo cáo tổng kết. |
| **G7** | **Vệ sinh kho mã nguồn (`AGENTS.md` chứa đường dẫn cá nhân) & Quy chuẩn tài liệu bàn giao `docs/04_p04/README.md`** (`huong_dan.txt` Mục 8). | 1. Tệp `AGENTS.md` ở thư mục gốc chứa đường dẫn máy cá nhân cứng (`C:\Users\nguye\.cache\codex-runtimes\codex-primary-runtime\...`) được commit thẳng vào nhánh dự án.<br>2. `docs/04_p04/README.md` chưa tuân thủ cấu trúc 4 mục chuẩn của `huong_dan.txt` Mục 8 (`# 📦 Hướng Dẫn Bàn Giao & Tiêu Thụ Dữ Liệu — Mảng P04`: 1. Danh mục sản phẩm bàn giao, 2. Hướng dẫn tiêu thụ nhanh chạy trực tiếp từ repo, 3. Quy cách lược đồ & ràng buộc dữ liệu, 4. Tài liệu nghiên cứu chi tiết). | Làm bẩn lịch sử Git của kho mã nguồn chung và gây khó khăn cho thành viên P09/P10 khi tra cứu hợp đồng giao diện mô hình. |

---

## 2. LỘ TRÌNH CÁC COMMIT NGUYÊN TỬ (ATOMIC COMMITS PLAN)

Để xử lý triệt để 07 khoảng trống trên một cách có kiểm soát, dễ review và đảm bảo mọi bài kiểm thử (`pytest`) luôn xanh qua từng bước, quá trình sửa chữa được chia thành **06 Commits nguyên tử (Atomic Commits)** tuần tự theo chuẩn *Conventional Commits*:

```text
[Commit 1: build(p04) & config] ──► Khôi phục vệ sinh repo, chuẩn hóa requirements tương thích PyPI & tự động hóa giải nén/định vị dữ liệu P02-P03
       │
       ▼
[Commit 2: feat(p04-features)]  ──► Hợp nhất đặc trưng đa nguồn (P02 + P03 + Gold), chuẩn hóa CPI (Real USD), One-Hot Genre & cầu nối Star Power xuyên cohort
       │
       ▼
[Commit 3: feat(p04-models)]    ──► Huấn luyện GBDT (LightGBM/CatBoost Huber & Classifier đa ngưỡng), kalib xác suất & đóng gói bundle tương thích TreeSHAP (P09/P10)
       │
       ▼
[Commit 4: feat(p04-pipeline)]  ──► Xây dựng kịch bản 1 lệnh `run_all.py` (Idempotent Overwrite) & bộ 6 biểu đồ học thuật chuẩn 300 DPI
       │
       ▼
[Commit 5: test(p04)]           ──► Mở rộng & đồng bộ bộ kiểm thử `tests/test_04_box_office_prediction/` (100% pass out-of-the-box)
       │
       ▼
[Commit 6: docs(p04) & report]  ──► Chuẩn hóa `docs/04_p04/README.md`, cập nhật `chapter_p04.tex`, khôi phục Chương 1 & biên dịch `BaoCao_TongKet_IT4930.tex`
```

---

## 3. ĐẶC TẢ CHI TIẾT TỪNG COMMIT

### 🔹 COMMIT 1: Chuẩn hóa Môi trường, Vệ sinh Repo & Tự động hóa Định vị Dữ liệu Đầu vào (Zero-Config Data Resolution)
* **Commit Message:**
  ```text
  build(p04): fix dependency versions, remove personal AGENTS.md and add zero-config data resolution
  ```
* **Giải quyết Gap:** `G3` (một phần), `G4`, `G7` (một phần).
* **Các tệp thay đổi / xóa:**
  - [DELETE] `AGENTS.md` (xóa tệp cấu hình cá nhân chứa đường dẫn `C:\Users\nguye\...`)
  - [MODIFY] `.gitignore`
  - [MODIFY] `requirements.txt`
  - [MODIFY] `src/04_box_office_prediction/requirements-p04.txt`
  - [MODIFY] `src/04_box_office_prediction/config.py`
  - [MODIFY] `src/04_box_office_prediction/data.py`
  - [MODIFY] `src/04_box_office_prediction/tuning.py`
* **Nội dung công việc chi tiết:**
  1. **Vệ sinh Repo:** Xóa `AGENTS.md` khỏi Git tracking và thêm `AGENTS.md` vào `.gitignore` để tránh đẩy các tệp cấu hình trợ lý cá nhân lên nhánh chung.
  2. **Chuẩn hóa phiên bản thư viện (`requirements-p04.txt` & `requirements.txt`):**
     - Thay thế các phiên bản giả định/không tồn tại trên PyPI (`numpy==2.5.4`, `pandas==3.1.0`, `scikit-learn==1.9.1`, `optuna==5.0.0`, ...) bằng dải phiên bản ổn định, tương thích hoàn toàn với Python 3.10–3.12 và PyPI chuẩn:
       ```text
       numpy>=1.26.0,<3.0.0
       pandas>=2.2.0,<3.0.0
       pyarrow>=15.0.0
       scikit-learn>=1.4.0,<2.0.0
       scipy>=1.12.0
       joblib>=1.3.2
       lightgbm>=4.3.0
       catboost>=1.2.3
       xgboost>=2.0.3
       optuna>=3.6.0
       matplotlib>=3.8.0
       seaborn>=0.13.0
       pytest>=8.0.0
       ```
     - Bổ sung các thư viện học máy cốt lõi (`scikit-learn`, `lightgbm`, `catboost`, `xgboost`, `optuna`, `joblib`) vào `requirements.txt` gốc của dự án để `pytest` toàn repo chạy thông suốt.
     - Trong `src/04_box_office_prediction/tuning.py`, bọc `import optuna` bằng kiểm tra an toàn hoặc lazy-import để không làm gãy quá trình thu thập test (`pytest --collect-only`) nếu môi trường tối giản chỉ chạy inference.
  3. **Tự động định vị và giải nén dữ liệu đầu vào (`config.py` & `data.py`):**
     - Sửa `config.py` để hỗ trợ cơ chế tìm kiếm đa tầng (*fallback chain*) hoàn toàn tự động khi mới clone repo:
       - **Với dữ liệu P02:** Ưu tiên tìm tại `src/02_data_quality/artifacts/p02-release-02/features/` $\rightarrow$ nếu chưa có, tự động đọc trực tiếp hoặc giải nén từ gói lưu trữ đã commit trên Git `deliveries/p02/p02-release-02/p02-release-02-team.zip` vào thư mục đệm `src/04_box_office_prediction/artifacts/cache/p02-release-02/`.
       - **Với dữ liệu P03:** Ưu tiên tìm tại `src/03_eda_analytics/outputs/p03_analysis_table.parquet` và `src/03_eda_analytics/extra/outputs/er_suspects.csv` (các đường dẫn chuẩn đang được Git theo dõi trên nhánh `main`) $\rightarrow$ fallback sang `deliveries/p03/p03-release-01/data/` nếu có.
       - **Với dữ liệu Gold Lakehouse (P01):** Kết nối trực tiếp tới `data/03_gold/` (`dim_movie.parquet`, `bridge_movie_genre.parquet`, `dim_genre.parquet`, `bridge_movie_person.parquet`, `dim_person.parquet`, `dim_franchise.parquet`) để làm giàu đặc trưng ở Commit 2.
* **Tiêu chí nghiệm thu (Verification):**
  - Chạy `pip install -r src/04_box_office_prediction/requirements-p04.txt` thành công 100% không lỗi phiên bản.
  - Chạy `python -c "from src.04_box_office_prediction.data import load_raw_data; df3, df2 = load_raw_data(); print(len(df3), len(df2))"` ngay trên repo mới clone (không cần giải nén thủ công) trả về đúng `4208 96187`.

---

### 🔹 COMMIT 2: Tái cấu trúc Ma trận Đặc trưng Tiền phát hành Đa nguồn, Chuẩn hóa Lạm phát (CPI) & Cầu nối Star Power Xuyên Cohort
* **Commit Message:**
  ```text
  feat(p04-features): unify pre-release features across cohorts, add genre/MPAA encodings, CPI adjustment and cross-cohort star power
  ```
* **Giải quyết Gap:** `G1`.
* **Các tệp thay đổi / bổ sung:**
  - [MODIFY] `src/04_box_office_prediction/data.py`
  - [MODIFY] `src/04_box_office_prediction/preprocessing.py`
  - [MODIFY] `src/04_box_office_prediction/history_audit.py`
  - [MODIFY] `src/04_box_office_prediction/data_checks.py`
* **Nội dung công việc chi tiết:**
  1. **Khắc phục triệt để 43,58% giá trị khuyết (`NaN`) nhân tạo trên tập huấn luyện (`year <= 2001`):**
     - Trong `data.py` và `preprocessing.py`, hợp nhất thông tin tiền phát hành sẵn có từ `p03_analysis_table.parquet` và `data/03_gold/` để lấp đầy các trường bị khuyết trong `p04_candidate_features.parquet` đối với 1.263 phim `archive`:
       - **Tính mùa vụ phát hành (`release_month_sin`, `release_month_cos`, `is_summer_release`, `is_holiday_release`):** Khi `release_month_sin` trong P02 bị `NaN`, tính trực tiếp từ cột `release_month` của P03 (độ phủ **99,90%** trên tập train và **100%** trên tập val/test):
         $$\text{release\_month\_sin} = \sin\left(\frac{2\pi \cdot \text{month}}{12}\right), \quad \text{release\_month\_cos} = \cos\left(\frac{2\pi \cdot \text{month}}{12}\right)$$
         Đồng thời bổ sung cờ mùa phim bom tấn Hè (`month in {5, 6, 7}`) và mùa Lễ Tạ ơn / Giáng sinh (`month in {11, 12}`).
       - **Thời lượng phim (`runtime_minutes`) và Mật độ đầu tư (`budget_per_minute`):** Backfill từ `runtime_min` của P03 (độ phủ **100%**), cập nhật lại `budget_per_minute = budget_real / max(runtime_minutes, 1.0)`.
       - **Mật độ cạnh tranh cùng tháng phát hành (`competition_density`):** Tính lại số lượng phim phát hành trong cùng `(year, release_month)` trên toàn bộ tập phim lịch sử đã biết lịch phát hành (độ phủ 99,9% thay vì bị khuyết 43,6%).
  2. **Bổ sung mã hóa Thể loại phim (19 TMDB Genres + Primary Genre), Phân loại độ tuổi (`mpaa`) và Quốc gia/Hãng phim lớn (`country`, `is_major_studio`) theo đúng `KeHoach_BTL_IT4930_Nhom.tex` (Mục 1.2 & Mục 6.1):**
     - Kết hợp `bridge_movie_genre.parquet` + `dim_genre.parquet` (cho phim có liên kết cầu nối) và cột `genre` / `primary_genre_tmdb` trong `p03_analysis_table.parquet` (độ phủ **100%** trên cả 3 tập train/val/test) để tạo các đặc trưng nhị phân One-Hot cho các thể loại chính (`Action`, `Adventure`, `Animation`, `Comedy`, `Crime`, `Drama`, `Family`, `Fantasy`, `Horror`, `Mystery`, `Romance`, `Science Fiction`, `Thriller`, ...) và cập nhật lại `genre_count` thực tế.
     - Mã hóa phân loại độ tuổi tiền phát hành (`mpaa`: `G/PG`, `PG-13`, `R`, `Unrated/Other`) và cờ quốc gia/thị trường gốc (`is_us_production`, `is_english_primary`) chỉ dựa trên siêu dữ liệu kịch bản/sản xuất trước ngày công chiếu.
  3. **Xử lý trượt giá tiền tệ xuyên thế kỷ (CPI Inflation Normalization):**
     - Bổ sung chế độ chuẩn hóa kinh phí và doanh thu theo USD thực năm gốc 2024 (`budget_real`, `revenue_real` hoặc chỉ số hệ số lạm phát `cpi_multiplier = budget_real / budget` chỉ phụ thuộc vào `year` công chiếu — một thông tin hoàn toàn biết trước khi phát hành).
     - Khi huấn luyện mô hình dự báo trên thang $\log(1 + \text{revenue\_real})$ (hoặc cung cấp đồng thời `budget_real_log1p`, `cpi_deflator_log` và `release_decade_trend`), khoảng cách phân phối giữa tập huấn luyện ($\le 2001$) và tập kiểm định/kiểm tra ($2002\text{--}2025$) được thu hẹp căn bản; khi suy luận ra doanh thu danh nghĩa $\hat{y}_{\text{nominal}}$, chuyển đổi ngược chính xác theo hệ số CPI của năm phát hành tương ứng để vẫn so sánh trực tiếp trên cùng đơn vị với báo cáo cũ.
  4. **Xây dựng Cầu nối Star Power & Franchise Momentum Xuyên Cohort (`history_audit.py` & `preprocessing.py`):**
     - Trong `history_audit.py`, khắc phục việc 43,8% phim `archive` không có bản ghi trong `bridge_movie_person` bằng cách kết hợp danh sách đạo diễn/ngôi sao từ cả `bridge_movie_person` + `dim_person` (chuẩn hóa tên thực thể) **và** cột `director`, `star`, `company` trong `p03_analysis_table.parquet` (độ phủ 88,8%–100%).
     - Với mỗi phim tại năm phát hành $t$, chỉ sử dụng các phim phát hành nghiêm ngặt trước năm $t$ ($\text{year} < t$) để tính:
       - `director_prior_mean_rev_log1p` (có làm trơn Empirical Bayes / James-Stein shrinkage về trung bình toàn cục theo số lượng phim trước đó `director_prior_films_count` để tránh nhiễu khi đạo diễn mới chỉ có 1 phim).
       - `star_prior_mean_rev_log1p` và `star_prior_hit_rate` (tỷ lệ phim có $\text{ROI} \ge 1.0$ trước năm $t$).
       - `studio_prior_mean_rev_log1p` (năng lực lịch sử của hãng sản xuất `company` trước năm $t$) và `is_franchise_film` / `franchise_prior_rev_log1p` (từ `franchise_key` và bảng `silver_franchise_movie`).
     - Toàn bộ bộ tạo đặc trưng lịch sử được đóng gói thành một `HistoricalEntityEncoder` chuẩn `scikit-learn` (`fit(X_train, y_train)` chỉ lưu từ điển thống kê đến hết tập huấn luyện / từng thời điểm cắt, hỗ trợ `transform(X_new)` cho cả phim mới trong `BoxOfficePredictor.predict_raw()`).
* **Tiêu chí nghiệm thu (Verification):**
  - Tỷ lệ khuyết của nhóm đặc trưng mùa vụ và thể loại trên tập `train <= 2001` giảm từ **43,58% xuống < 0,1%**.
  - Kiểm thử chống rò rỉ tương lai (*temporal leakage check*): mọi thống kê `director_prior_*`, `star_prior_*`, `studio_prior_*` của phim năm $t$ không thay đổi khi xóa hoặc thay đổi nhãn doanh thu của toàn bộ các phim có $\text{year} \ge t$.

---

### 🔹 COMMIT 3: Huấn luyện Mô hình GBDT Chủ lực (LightGBM / CatBoost), Hiệu chỉnh Đa ngưỡng ROI & Đóng gói Bundle Tương thích TreeSHAP (P09/P10)
* **Commit Message:**
  ```text
  feat(p04-models): promote tuned GBDT as primary model, add multi-threshold ROI calibration and TreeSHAP support for P09/P10
  ```
* **Giải quyết Gap:** `G2`, `G3` (phần `BoxOfficePredictor` fallback).
* **Các tệp thay đổi / bổ sung:**
  - [MODIFY] `src/04_box_office_prediction/experiments.py`
  - [MODIFY] `src/04_box_office_prediction/tuning.py`
  - [MODIFY] `src/04_box_office_prediction/classification.py`
  - [MODIFY] `src/04_box_office_prediction/classification_selection.py`
  - [MODIFY] `src/04_box_office_prediction/model_comparison.py`
  - [MODIFY] `src/04_box_office_prediction/predictor.py`
  - [MODIFY] `src/04_box_office_prediction/delivery.py`
* **Nội dung công việc chi tiết:**
  1. **Huấn luyện & Lựa chọn Mô hình Hồi quy Doanh thu GBDT (`LightGBM` / `CatBoost` với Huber Loss):**
     - Trên ma trận đặc trưng đã làm giàu và chuẩn hóa CPI ở Commit 2, huấn luyện và so sánh có hệ thống trên các fold thời gian:
       1. `DummyRegressor` (Baseline trung vị).
       2. `Ridge` / `Lasso` / `HuberRegressor` (Baseline tuyến tính kháng nhiễu).
       3. `RandomForestRegressor` (Bagging cây quyết định).
       4. `LGBMRegressor(objective="huber", ...)` và `CatBoostRegressor(loss_function="Huber:delta=...", ...)` tinh chỉnh qua `Optuna` (cùng biến thể Ensembling / Stacking nhẹ giữa GBDT và Ridge trên đặc trưng $\log(\text{budget\_real})$ hoặc hỗ trợ tham số `linear_tree=True` của LightGBM để vừa nắm bắt xu hướng tuyến tính ngoại suy theo ngân sách, vừa khai thác tương tác phi tuyến giữa Thể loại $\times$ Mùa phát hành $\times$ Star Power).
     - Áp dụng hiệu chỉnh phần dư Smearing / Duan's Smearing Estimator ($\hat{Y} = \exp(\hat{z}) \cdot \frac{1}{n}\sum \exp(e_i) - 1$) hoặc hiệu chỉnh phương sai phần dư khi biến đổi ngược từ $\log(1+Y)$ về USD thực để giảm thiên chệch dưới (*downward bias*) trên các phim doanh thu lớn.
     - Bổ sung mô hình ước lượng khoảng dự báo (**Prediction Intervals 10%–90%** bằng `LGBMRegressor(objective="quantile", alpha=0.1/0.9)` hoặc Conformal Prediction trên tập validation) để cung cấp cận dưới kịch bản xấu (`revenue_usd_p10`) và cận trên kịch bản khả quan (`revenue_usd_p90`) cho P10.
  2. **Phân loại Bom tấn & Xác suất Hòa vốn Đa ngưỡng (`classification.py`, `classification_selection.py`):**
     - Bổ sung đầy đủ 3 đầu ra xác suất được hiệu chỉnh (*Platt Scaling / Isotonic Calibration* trên các fold thời gian) phục vụ trực tiếp bài toán thẩm định dự án của P10 (`KeHoach_BTL_IT4930_Nhom.tex` Mục 1.2, Mục 6 & Mục 7.1):
       - `prob_breakeven`: Xác suất phim hòa vốn trở lên $P(\text{ROI} \ge 0.0 \iff \text{Revenue} \ge \text{Budget})$.
       - `prob_high_roi` (`high_roi_score` tương thích ngược): Xác suất sinh lời gấp đôi kinh phí sản xuất $P(\text{ROI} \ge 1.0 \iff \text{Revenue} \ge 2.0 \times \text{Budget}$ — chuẩn quy ước *theatrical break-even* khi tính cả chi phí marketing P&A).
       - `prob_blockbuster`: Xác suất trở thành phim Bom tấn $P(\text{ROI} \ge 2.5 \iff \text{Revenue} \ge 3.5 \times \text{Budget})$ theo đúng công thức định nghĩa tại Mục 1.2 `KeHoach_BTL_IT4930_Nhom.tex`.
     - Tối ưu hóa ngưỡng quyết định $\tau^*$ trên đường cong Precision-Recall / F1 / Expected Utility thay vì dùng ngưỡng mặc định $\tau=0.5$ gây tụt F1 dưới baseline ngây thơ.
  3. **Đảm bảo Tương thích 100% với `shap.TreeExplainer` cho P09 & Mở rộng `BoxOfficePredictor` cho P10 (`predictor.py`):**
     - Lưu trữ tường minh mô hình cây GBDT (`lgbm_revenue_model`, `lgbm_roi_model`) cùng bộ tiền xử lý (`preprocessor`) bên trong `training_plan.joblib`, đồng thời cung cấp phương thức tiện ích `predictor.get_tree_explainer_bundle(task="revenue" | "roi")` trả về `(tree_model, transformed_X_df, feature_names)` để P09 gọi trực tiếp `shap.TreeExplainer(tree_model).shap_values(transformed_X_df)` không cần viết lại bước tiền xử lý.
     - Giữ nguyên toàn bộ các cột đầu ra hiện có của `BoxOfficePredictor.predict()` và `predict_raw()` (`revenue_log1p`, `revenue_usd`, `high_roi_score`, `is_high_roi`, `model_version`) để **không làm gãy bất kỳ unit test cũ nào**, đồng thời bổ sung các cột giàu thông tin cho P10: `expected_roi_pct`, `revenue_usd_p10`, `revenue_usd_p90`, `prob_breakeven`, `prob_blockbuster`, `is_blockbuster_pred`.
     - Sửa `DEFAULT_BUNDLE` trong `predictor.py`: nếu `src/04_box_office_prediction/artifacts/training/training_plan.joblib` chưa tồn tại trên đĩa, tự động nạp trực tiếp `training_plan.joblib` từ gói `deliveries/p04/p04-release-01/p04-release-01-team.zip` (hoặc giải nén tự động vào cache) để `BoxOfficePredictor()` chạy thành công ngay sau khi `git clone`.
* **Tiêu chí nghiệm thu (Verification):**
  - Mô hình GBDT (LightGBM/CatBoost) vượt qua baseline tuyến tính `Ridge` trên cả $\text{RMSE}_{\log}$, $R^2_{\log}$ và kiểm định thống kê *paired t-test* ($p < 0.05$); mô hình phân loại vượt qua cả baseline đoán toàn dương và `LogisticRegression` về PR-AUC, ROC-AUC và F1-score.
  - Chạy `BoxOfficePredictor()` không truyền tham số trên máy sạch hoạt động trơn tru; gọi `predictor.get_tree_explainer_bundle()` tương thích trực tiếp với `shap.TreeExplainer`.

---

### 🔹 COMMIT 4: Xây dựng Kịch bản Thực thi 1 Lệnh `run_all.py` (Idempotent Overwrite) & Bộ Biểu đồ Học thuật 300 DPI
* **Commit Message:**
  ```text
  feat(p04-pipeline): add single-command run_all.py orchestrator and 300-DPI publication figures
  ```
* **Giải quyết Gap:** `G3` (phần pipeline & overwrite), `G5`.
* **Các tệp thay đổi / bổ sung:**
  - [ADD] `src/04_box_office_prediction/run_all.py`
  - [MODIFY] `src/04_box_office_prediction/error_analysis.py`
  - [MODIFY] `src/04_box_office_prediction/feature_importance.py`
  - [MODIFY] `src/04_box_office_prediction/classification_selection.py`
  - [MODIFY] `src/04_box_office_prediction/delivery.py`
  - [MODIFY/ADD] `docs/04_p04/figures/*.png` & `docs/04_p04/ket_qua_validation.json`
* **Nội dung công việc chi tiết:**
  1. **Xây dựng kịch bản điều phối đầu-cuối `src/04_box_office_prediction/run_all.py` (tuân thủ `huong_dan.txt` Mục 2):**
     - Cho phép chạy toàn bộ quy trình P04 chỉ bằng **01 lệnh duy nhất**:
       ```bash
       python -m src.04_box_office_prediction.run_all
       ```
     - Quy trình tự động thực thi tuần tự 6 bước:
       1. Định vị/giải nén dữ liệu đầu vào P01–P02–P03 và chạy kiểm định vệ sinh dữ liệu (`data_checks.py`).
       2. Xây dựng ma trận đặc trưng tiền phát hành & kiểm toán lịch sử Star Power / Franchise (`preprocessing.py`, `history_audit.py`).
       3. Huấn luyện, tinh chỉnh siêu tham số và so sánh các họ mô hình hồi quy & phân loại trên các lát cắt thời gian (`experiments.py`, `classification_selection.py`).
       4. Lưu kế hoạch huấn luyện tối ưu vào `src/04_box_office_prediction/artifacts/training/training_plan.joblib` và xuất toàn bộ số liệu thực nghiệm thực tế vào `docs/04_p04/ket_qua_validation.json` (hỗ trợ cờ `overwrite=True` mặc định để không bị văng `FileExistsError` khi chạy lại).
       5. Xuất trọn bộ biểu đồ chất lượng xuất bản **300 DPI** vào `docs/04_p04/figures/` (và bản sao tại `src/04_box_office_prediction/outputs/figures/`).
       6. Đóng gói lại gói bàn giao chuẩn `deliveries/p04/p04-release-01/p04-release-01-team.zip` và cập nhật mã băm `p04-release-01-team.zip.sha256.json`.
  2. **Nâng cấp Bộ 06 Biểu đồ Học thuật lên chuẩn 300 DPI (`dpi=300`, bảng màu SOICT / Okabe-Ito, bỏ viền thừa top/right spines):**
     - `docs/04_p04/figures/validation_revenue.png` (300 DPI): Đối chiếu giá trị dự báo vs. thực tế trên thang $\log_{10}(\text{USD})$ kèm dải khoảng tin cậy 10%–90% và phân phối sai số tuyệt đối theo phân vị kinh phí.
     - `docs/04_p04/figures/validation_roi.png` (300 DPI): Đường cong Precision-Recall & ROC đa nhiệm vụ ($P(\text{ROI} \ge 0)$, $P(\text{ROI} \ge 1.0)$, $P(\text{ROI} \ge 2.5)$) kèm điểm cắt ngưỡng tối ưu $\tau^*$.
     - `docs/04_p04/figures/budget_response_example.png` (300 DPI): Đường cong độ nhạy doanh thu & xác suất sinh lời theo kinh phí đầu tư (*What-If Budget Response Curve*) có dải bất định 10%–90% giữa kịch bản phim thương mại mùa Hè vs. phim chính kịch độc lập.
     - `docs/04_p04/figures/model_comparison_benchmark.png` (300 DPI — Mới): Biểu đồ Forest / Bar-Dot so sánh $\text{RMSE}_{\log}$, $R^2_{\log}$, MdAPE và PR-AUC giữa các họ mô hình (Dummy, Ridge, Huber, Random Forest, XGBoost, CatBoost, LightGBM) kèm khoảng tin cậy Bootstrap 95%.
     - `docs/04_p04/figures/feature_importance_drivers.png` (300 DPI — Mới): Biểu đồ tầm quan trọng đặc trưng tiền phát hành (GBDT Gain & Permutation Importance trên tập kiểm định) làm rõ vai trò của Ngân sách thực, Star Power, Franchise, Mùa phát hành và Thể loại.
     - `docs/04_p04/figures/residual_cohort_diagnostics.png` (300 DPI — Mới): Chẩn đoán phần dư theo thập kỷ phát hành và theo thể loại chính để chứng minh hiệu quả của bước chuẩn hóa lạm phát CPI và mã hóa thể loại.
* **Tiêu chí nghiệm thu (Verification):**
  - Chạy `python -m src.04_box_office_prediction.run_all` hai lần liên tiếp đều hoàn tất với mã thoát `0` (idempotent, không lỗi `FileExistsError`).
  - Kiểm tra kích thước pixel và metadata của toàn bộ ảnh trong `docs/04_p04/figures/*.png` đạt chuẩn `300 DPI`.

---

### 🔹 COMMIT 5: Mở rộng & Đồng bộ Bộ Kiểm thử Tự động (`tests/test_04_box_office_prediction/`)
* **Commit Message:**
  ```text
  test(p04): update unit tests for enriched pre-release features, GBDT bundle and TreeSHAP contract
  ```
* **Giải quyết Gap:** `G2`, `G3`, `G4`.
* **Các tệp thay đổi / bổ sung:**
  - [MODIFY] `tests/test_04_box_office_prediction/test_data_pipeline.py`
  - [MODIFY] `tests/test_04_box_office_prediction/test_predictor.py`
  - [MODIFY] `tests/test_04_box_office_prediction/test_training_plan.py`
  - [MODIFY] `tests/test_04_box_office_prediction/test_delivery.py`
  - [MODIFY] `tests/test_04_box_office_prediction/test_model_comparison.py`
  - [MODIFY] `tests/test_04_box_office_prediction/test_revenue_errors.py`
  - [MODIFY] `tests/test_04_box_office_prediction/test_roi_benchmark.py`
* **Nội dung công việc chi tiết:**
  1. Cập nhật các bài kiểm thử hiện có để tương thích với cơ chế tự động định vị dữ liệu (`config.py`) và lược đồ đặc trưng mở rộng (vẫn giữ khả năng tương thích ngược khi người dùng chỉ truyền 11 cột P02 cũ vào `BoxOfficePredictor.predict()`).
  2. Bổ sung các bài kiểm thử mới:
     - `test_zero_config_default_predictor()`: Kiểm chứng `BoxOfficePredictor()` khởi tạo không tham số hoạt động ngay cả khi xóa thư mục `artifacts/training/` (tự động đọc từ `deliveries/p04/p04-release-01/p04-release-01-team.zip`).
     - `test_HistoricalEntityEncoder_no_future_leakage()`: Kiểm chứng bộ mã hóa lịch sử `Star Power` và `Franchise` không bao giờ sử dụng dữ liệu của năm $\ge t$ khi tính đặc trưng cho phim năm $t$.
     - `test_p09_treeshap_contract()`: Kiểm chứng `predictor.get_tree_explainer_bundle()` trả về mô hình cây hợp lệ và ma trận đặc trưng khớp số chiều để cung cấp cho P09.
     - `test_p10_whatif_simulator_fields()`: Kiểm chứng đầu ra của `predict_one_raw()` có đầy đủ `revenue_usd`, `revenue_usd_p10`, `revenue_usd_p90`, `expected_roi_pct`, `prob_breakeven`, `high_roi_score`, `prob_blockbuster`.
     - `test_sha256_delivery_integrity()`: Kiểm chứng mã băm SHA-256 trong `p04-release-01-team.zip.sha256.json` khớp tuyệt đối với tệp `p04-release-01-team.zip`.
* **Tiêu chí nghiệm thu (Verification):**
  - Chạy `pytest tests/test_04_box_office_prediction -q` đạt **100% PASSED** không có warning rò rỉ dữ liệu hay lỗi thiếu thư viện.

---

### 🔹 COMMIT 6: Chuẩn hóa Tài liệu Bàn giao `docs/04_p04/`, Khôi phục Chương 1 & Biên dịch Báo cáo Tổng kết LaTeX
* **Commit Message:**
  ```text
  docs(p04): standardize handoff README, restore shared Chapter 1 in master report and update chapter_p04.tex
  ```
* **Giải quyết Gap:** `G6`, `G7`.
* **Các tệp thay đổi:**
  - [MODIFY] `docs/04_p04/README.md`
  - [MODIFY] `docs/04_p04/BAO_CAO_P04.md`
  - [MODIFY] `docs/04_p04/TONG_QUAN_NGHIEN_CUU.md`
  - [MODIFY] `deliveries/p04/p04-release-01/README.md`
  - [MODIFY] `docs/04_p04/chapter_p04.tex`
  - [MODIFY] `BaoCao_TongKet_IT4930.tex`
  - [MODIFY] `BaoCao_TongKet_IT4930.pdf`
* **Nội dung công việc chi tiết:**
  1. **Chuẩn hóa `docs/04_p04/README.md` theo đúng khung 4 phần của `huong_dan.txt` (Mục 8):**
     - `## 1. Danh Mục Sản Phẩm Bàn Giao (Deliverables Manifest)`: Bảng kê đầy đủ đường dẫn gói mô hình, bộ mã nguồn `run_all.py`, bảng kết quả kiểm định JSON và bộ 6 biểu đồ 300 DPI.
     - `## 2. Hướng Dẫn Tiêu Thụ Nhanh (Quick Start cho P09 & P10)`: Đoạn mã Python mẫu chạy trực tiếp từ thư mục gốc dự án cho cả 3 kịch bản: (a) Dự báo hàng loạt từ bảng đặc trưng P02, (b) Mô phỏng kịch bản *What-If* cấp xưởng phim cho P10 (`predict_one_raw`), và (c) Trích xuất mô hình cây GBDT cho `shap.TreeExplainer` của P09 (`get_tree_explainer_bundle`).
     - `## 3. Quy Cách Lược Đồ & Ràng Buộc Dữ Liệu (Schema & Data Contracts)`: Bảng đặc tả chi tiết các trường đầu vào tiền phát hành, các trường cấm hậu phát hành (anti-leakage contract) và lược đồ các trường đầu ra dự báo.
     - `## 4. Tài Liệu Nghiên Cứu Chi Tiết (Deep-Dive Documentation)`: Liên kết tới `BAO_CAO_P04.md`, `TONG_QUAN_NGHIEN_CUU.md`, `ket_qua_validation.json` và `chapter_p04.tex`.
  2. **Khôi phục Chương 1 dùng chung & Bổ sung Hồ sơ Chuyên đề Phần 4 trong `BaoCao_TongKet_IT4930.tex`:**
     - Hoàn trả (revert) các dòng sửa đổi trái phép trong Chương 1 (dòng 158, 185–189, 211, 299, 335) về đúng nguyên bản của nhánh `main` để bảo toàn định hướng bài toán chung của P01 và toàn nhóm.
     - Bổ sung tiểu mục `\subsection{Hồ sơ chuyên đề Phần 4: Dự báo Doanh thu Phòng vé \& Phân loại Phim Bom tấn (P04)}` vào đúng vị trí trong Mục 1.2 (ngay sau Hồ sơ chuyên đề Phần 3 và trước Phần 5) theo đúng cấu trúc của các phân hệ khác.
  3. **Nâng cấp `docs/04_p04/chapter_p04.tex` & Biên dịch PDF:**
     - Chuẩn hóa bảng `HỒ SƠ ĐÓNG GÓP: PHẦN 4 — DỰ BÁO DOANH THU PHÒNG VÉ & PHÂN LOẠI BOM TẤN` ở đầu chương theo đúng mẫu hộp tiêu đề màu `soictred!10` của các chương P01–P06.
     - Cập nhật toàn bộ bảng số liệu thực nghiệm, kiểm định thống kê *paired t-test*, phân tích tầm quan trọng đặc trưng, phân tích lỗi phần dư và nhúng 6 biểu đồ 300 DPI từ `docs/04_p04/figures/` khớp 100% với `docs/04_p04/ket_qua_validation.json` (tuân thủ nghiêm ngặt quy tắc **Zero Fabrication**).
     - Biên dịch `pdflatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex` (2 lượt) và rà soát log để đảm bảo **0 lỗi LaTeX, 0 tham chiếu đứt gãy (`??`) và 0 cảnh báo tràn lề (`Overfull \hbox`)**.
* **Tiêu chí nghiệm thu (Verification):**
  - `git diff main -- BaoCao_TongKet_IT4930.tex` chỉ chứa đúng các phần bổ sung hợp lệ của P04 (Hồ sơ chuyên đề Phần 4 ở Mục 1.2, lời gọi `\input{docs/04_p04/chapter_p04.tex}` và đoạn tổng kết P04 ở Chương Kết luận), không xâm phạm nội dung của P01, P02, P03, P05, P06.
  - Tệp `BaoCao_TongKet_IT4930.pdf` biên dịch sạch, hiển thị sắc nét toàn bộ bảng biểu và 6 hình vẽ 300 DPI của Chương P04.

---

## 4. BẢNG TỔNG HỢP LỘ TRÌNH THỰC THI NHANH

| Thứ tự | Nhãn Commit | Mục tiêu cốt lõi | Tệp trọng tâm | Lệnh kiểm tra nghiệm thu |
| :---: | :--- | :--- | :--- | :--- |
| **1** | `build(p04)` | Xóa `AGENTS.md`, sửa phiên bản PyPI trong `requirements-p04.txt`, tự động định vị dữ liệu P02/P03/Gold | `config.py`, `data.py`, `requirements-p04.txt`, `.gitignore` | `pip install -r src/04_box_office_prediction/requirements-p04.txt` |
| **2** | `feat(p04-features)` | Xóa bỏ 43,6% `NaN` nhân tạo tập train, thêm One-Hot 19 Genres, MPAA, chuẩn hóa CPI & cầu nối Star Power xuyên cohort | `data.py`, `preprocessing.py`, `history_audit.py` | `pytest tests/test_04_box_office_prediction/test_data_pipeline.py -q` |
| **3** | `feat(p04-models)` | Huấn luyện GBDT (LightGBM/CatBoost Huber), hiệu chỉnh đa ngưỡng ROI ($P(\text{ROI}\ge 0)$, $P(\text{ROI}\ge 1)$, $P(\text{ROI}\ge 2.5)$) & hỗ trợ TreeSHAP | `experiments.py`, `classification_selection.py`, `predictor.py`, `delivery.py` | `pytest tests/test_04_box_office_prediction/test_predictor.py -q` |
| **4** | `feat(p04-pipeline)` | Tạo `run_all.py` chạy 1 lệnh (idempotent overwrite) & xuất 6 biểu đồ chuẩn 300 DPI + `ket_qua_validation.json` | `run_all.py`, `error_analysis.py`, `feature_importance.py`, `docs/04_p04/figures/*` | `python -m src.04_box_office_prediction.run_all` |
| **5** | `test(p04)` | Đồng bộ và mở rộng toàn bộ unit tests cho pipeline mới, kiểm tra hợp đồng tích hợp P09/P10 & SHA-256 | `tests/test_04_box_office_prediction/*.py` | `pytest tests/test_04_box_office_prediction -q` |
| **6** | `docs(p04)` | Chuẩn hóa `docs/04_p04/README.md`, khôi phục Chương 1, cập nhật `chapter_p04.tex` & biên dịch `BaoCao_TongKet_IT4930.pdf` | `docs/04_p04/README.md`, `chapter_p04.tex`, `BaoCao_TongKet_IT4930.tex` | `pdflatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex` |
