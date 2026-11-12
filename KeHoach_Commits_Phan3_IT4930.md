# KẾ HOẠCH CHI TIẾT CÁC COMMIT HOÀN THIỆN MẢNG CHUYÊN MÔN 3 (PHẦN 3 — MOVIE EDA & BOX OFFICE POWER-LAW DYNAMICS)

> **Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) — Học kỳ 2024.1  
> **Phân hệ:** Phần 3 (P03) — Khám Phá Dữ Liệu Toàn Diện (EDA), Phân Tích Động Học Doanh Thu Phòng Vé, Kiểm Định Thống Kê & Quy Luật Phân Phối Lệch Nặng (Comprehensive Movie EDA, Box Office Power-Law Dynamics, Hypothesis Testing & Financial Analytics)  
> **Người phụ trách:** Nguyễn Văn Phú Thái (MSSV: 20235214 — Thành viên 3)  
> **Nhánh kiểm tra:** `origin/feature/p03-eda-analytics` (commit `09a8bac`)  
> **Nhánh phát triển đề xuất:** `feature/p03-eda-analytics`

---

## 1. ĐÁNH GIÁ HIỆN TRẠNG & KHOẢNG TRỐNG KỸ THUẬT (GAP ANALYSIS)

Đối chiếu giữa bản đặc tả trong [`KeHoach_BTL_IT4930_Nhom.tex`](KeHoach_BTL_IT4930_Nhom.tex) (Mục 4 dòng 323–340, Mục 5 dòng 342–351, Bảng RACI dòng 454 và Hộp đặc tả Phần 3 dòng 542–560), quy chuẩn kỹ thuật trong [`huong_dan.txt`](huong_dan.txt) (Mục 1 đến Mục 9) và hiện trạng mã nguồn trên nhánh `origin/feature/p03-eda-analytics` tại [`IT4930-Project-Film/src/03_eda_analytics/`](IT4930-Project-Film/src/03_eda_analytics/), tình trạng của **Mảng chuyên môn 3 (P03)** như sau:

### 1.1. Những hạng mục đã làm tốt (Baseline hiện tại trên `feature/p03-eda-analytics`)
1. **Phương pháp luận thống kê & kiểm định giả thuyết nghiêm ngặt (`stats_utils.py`, `01`–`13`):**
   - Đã cài đặt quy trình kiểm định phân phối lũy thừa chuẩn **Clauset, Shalizi & Newman (2009)**: tìm ngưỡng $x_{\min}$ cực tiểu khoảng cách Kolmogorov–Smirnov (KS), ước lượng hợp lý cực đại (MLE) cho số mũ $\hat{\alpha}$, kiểm định độ phù hợp bằng semi-parametric bootstrap (GoF $p$-value) và kiểm định tỷ số hợp lý Vuong (Vuong LR test) đối sánh với phân phối Lognormal và Exponential.
   - Đã cài đặt bộ công cụ suy diễn thống kê hoàn chỉnh trong [`src/03_eda_analytics/stats_utils.py`](IT4930-Project-Film/src/03_eda_analytics/stats_utils.py): Welch $t$-test, Mann–Whitney $U$, Cohen's $d$, rank-biserial, One-way ANOVA + $\eta^2$, Alexander–Govern (bền vững khi phương sai không đồng nhất), Kruskal–Wallis + $\varepsilon^2$, kiểm định phương sai Levene, hậu kiểm thích ứng (Tukey HSD khi phương sai đồng nhất, Pairwise Welch $t$-test kèm hiệu chỉnh FDR Benjamini–Hochberg khi phương sai lệch), hồi quy OLS với sai số chuẩn bền vững phương sai thay đổi HC3 (`se_hc3`), đường cong Lorenz và hệ số bất bình đẳng Gini.
   - Đã phát hiện và xử lý tốt cạm bẫy định nghĩa vòng tròn của cột `is_blockbuster` ($\text{ROI} \ge 2.5$), khôi phục tháng phát hành thật từ tầng Bronze cho bộ phim Kaggle và điều chỉnh lạm phát theo chỉ số CPI-U.
2. **Các phân tích mở rộng & công cụ tương tác (`extra/`, `14_plotly_interactive.py`):**
   - Đã xây dựng thêm 7 kịch bản mở rộng trong [`src/03_eda_analytics/extra/`](IT4930-Project-Film/src/03_eda_analytics/extra/): mô phỏng Monte Carlo 20.000 danh mục đầu tư phim (`e1_portfolio_simulation.py`), kiểm định quyền lực ngôi sao & đạo diễn không rò rỉ tương lai (`e2_star_director_power.py`), phân phối đuôi dài trên 32 triệu lượt đánh giá MovieLens (`e3_movielens_longtail.py`), định lượng khoảng dự báo 80% (`e4_prediction_uncertainty.py`), phân tích độ nhạy qua 6 biến thể dữ liệu (`e5_robustness.py`), pháp y dữ liệu bằng định luật Benford & kiểm toán Entity Resolution (`e6_data_forensics.py`), và trình khám phá HTML tương tác (`e7_build_explorer.py`).
   - Đã bước đầu xây dựng lớp `MovieEDAAnalyzer` trong [`src/03_eda_analytics/analyzer.py`](IT4930-Project-Film/src/03_eda_analytics/analyzer.py), script chạy tổng thể [`run_all.py`](IT4930-Project-Film/src/03_eda_analytics/run_all.py), 3 biểu đồ tương tác Plotly (`14_plotly_interactive.py`) và 9 unit tests cho `stats_utils.py` tại [`tests/test_03_eda/test_stats_utils.py`](IT4930-Project-Film/tests/test_03_eda/test_stats_utils.py).

### 1.2. Các khoảng trống kỹ thuật & vi phạm quy chuẩn cần hoàn thiện (7 Gaps cốt lõi)

| Mã Gap | Hạng mục yêu cầu trong `KeHoach_BTL_IT4930_Nhom.tex` & `huong_dan.txt` | Hiện trạng trên nhánh `feature/p03-eda-analytics` | Tác động nếu không xử lý |
|:---:|:---|:---|:---|
| **G1** | **Tương thích Pipeline Tự hành trên Hồ dữ liệu mới nhất & Sửa lỗi phân loại Cohort trong `data_loader.py` / `config.py`** (`huong_dan.txt` Mục 1, Mục 2 & Mục 5) | Trong [`src/03_eda_analytics/data_loader.py`](IT4930-Project-Film/src/03_eda_analytics/data_loader.py) (dòng 57), code đang phân loại cohort bằng biểu thức cứng: `df["cohort"] = np.where(df["catalog_source"] == "movielens_archive", "archive", "recent_2026")`. Trên Hồ dữ liệu hiện tại (sau khi P01/P02 nâng cấp 20 bảng, bổ sung crawl TMDB cho 4.000 phim MovieLens kinh điển từ 1920–2026 và tích hợp IMDb, nâng tổng số phim có đủ `budget >= $100K` & `revenue > 0` lên **4.208 phim**), có **1.312 phim thuộc bộ Kaggle (1980–2001)** và **1.462 phim lịch sử TMDB (1925–2025)** được gắn `catalog_source = 'tmdb_2026'`. Ngoài ra, từ điển `CPI_U` trong [`config.py`](IT4930-Project-Film/src/03_eda_analytics/config.py) chỉ khai báo cứng các năm `1980–2001`, làm cho mọi phim ngoài khoảng năm này bị `budget_real = NaN` và `revenue_real = NaN`. | **Chạy lại `python src/03_eda_analytics/run_all.py` trên Lakehouse hiện tại làm hỏng toàn bộ kết quả**: tập `archive` bị sụt một nửa từ **2.461/2.588 phim xuống còn 1.276 phim**, còn tập `recent_2026` bị trộn lẫn **2.932 phim (1925–2026)**, phá vỡ toàn bộ thống kê, biểu đồ và bảng bàn giao cho P04. |
| **G2** | **Đầy đủ 4 Insight Nghiệp vụ Cốt lõi: Bổ sung Insight 2 (Franchise Fatigue Dynamics & Top 50 Hoạt hình) và Insight 3 (Nghịch lý Phê bình Metascore vs IMDb vs Doanh thu vs Oscar)** (`KeHoach_BTL_IT4930_Nhom.tex` Mục 4.2 dòng 334–339 & Phần 3 dòng 549) | Nhánh `feature/p03-eda-analytics` mới thực hiện Insight 1 (Nghịch lý kinh phí–ROI) và Insight 4 (Mùa vụ phát hành), nhưng **bỏ trống hoàn toàn 2 Insight bắt buộc**: (1) **Insight 2 — Hiện tượng "Mệt mỏi Thương hiệu" (`Franchise Fatigue Dynamics`)** trên 20 thương hiệu điện ảnh lớn nhất (`silver_franchise.parquet`, 217 phim trong `silver_franchise_movie.parquet`, 50 phim hoạt hình doanh thu cao nhất trong `silver_wikipedia_benchmarks.parquet`, và `franchise_key` trong `fact_box_office_financials`); (2) **Insight 3 — Bóc trần Nghịch lý Phê bình (`Metascore vs. IMDb Rating/Votes vs. Revenue vs. Oscar`)**: `05_relationships.py` ghi chú rằng `metascore` chỉ có ở năm 2026 nên bỏ qua, trong khi thực tế `fact_box_office_financials` và `silver_movie_enrichment` hiện có **242 phim có `metascore`**, **6.830 phim có `imdb_rating` & `imdb_votes`** và **1.408 bản ghi Oscar**. | Thiếu 50% số lượng Insight nghiệp vụ cốt lõi được cam kết trong Đề cương Kế hoạch của nhóm (`KeHoach_BTL_IT4930_Nhom.tex` Mục 4.2); bỏ phí nguồn dữ liệu OMDb Metascore, IMDb Ratings và 7 bảng Wikipedia Curated Benchmarks mà P01/P02 đã dày công xây dựng. |
| **G3** | **Sửa lỗi toán học trong `14_plotly_interactive.py`, nâng độ phân giải toàn bộ biểu đồ lên chuẩn 300 DPI & Hoàn thiện lớp OOP `MovieEDAAnalyzer`** (`KeHoach_BTL_IT4930_Nhom.tex` dòng 345, 552; `huong_dan.txt` Mục 2 & 6) | (1) Trong [`14_plotly_interactive.py`](IT4930-Project-Film/src/03_eda_analytics/14_plotly_interactive.py) (dòng 141–179), `plot_genre_roi_box()` lấy `np.log10(dff["roi"].clip(lower=0.01))` trên cột lợi nhuận ròng $\text{ROI} = (\text{revenue}-\text{budget})/\text{budget}$, làm toàn bộ 41,9% phim thua lỗ ($\text{ROI} < 0$) bị dồn về mức sàn giả tạo $-2$, đồng thời vẽ đường `y = 0` ($\text{ROI} = 1$, tức doanh thu gấp đôi kinh phí) nhưng lại chú thích sai là `"Hòa vốn (ROI = 1)"`; (2) Trong [`config.py`](IT4930-Project-Film/src/03_eda_analytics/config.py) và [`extra_config.py`](IT4930-Project-Film/src/03_eda_analytics/extra/extra_config.py), `"figure.dpi"` đang đặt là `150` (kiểm tra file PNG thực tế chỉ đạt `150 DPI` thay vì `300 DPI`); (3) Lớp `MovieEDAAnalyzer` trong [`analyzer.py`](IT4930-Project-Film/src/03_eda_analytics/analyzer.py) chưa có phương thức xuất **ma trận tương quan (Pearson/Spearman) và ma trận hiệp phương sai (Covariance Matrix)** theo đặc tả tại dòng 552 `KeHoach_BTL_IT4930_Nhom.tex`. | Biểu đồ tương tác Plotly thứ 3 bị sai bản chất toán học của điểm hòa vốn; độ phân giải ảnh chỉ đạt một nửa so với cam kết 300 DPI trong `docs/03_p03/README.md`; lớp OOP `MovieEDAAnalyzer` chưa đáp ứng đủ yêu cầu thiết kế trong kế hoạch. |
| **G4** | **Sửa lỗi Crash (`KeyError`, `FileNotFoundError`) trong Code Tiêu thụ Mẫu của `docs/03_p03/README.md` & Đồng bộ số liệu trong `deliveries/p03/README.md`** (`huong_dan.txt` Mục 5.C & Mục 8) | (1) Đoạn code mẫu Cách 2 trong [`docs/03_p03/README.md`](IT4930-Project-Film/docs/03_p03/README.md) (dòng 43–44) gọi `key_findings["11_powerlaw"]["alpha"]` và `key_findings["09_season"]["summer_vs_other"]["cohen_d"]` **bị lỗi `KeyError` ngay khi chạy** vì cấu trúc khóa thật trong `p03_key_findings.json` là `["11_powerlaw"]["revenue_multiple"]["alpha"]` và `["09_season"]["tests_vs_other"][...]`; (2) Code mẫu Cách 1 đọc `src/03_eda_analytics/outputs/p03_analysis_table.parquet`, nhưng tệp này bị chặn bởi `*.parquet` trong `.gitignore` nên không có trên Git (**lỗi `FileNotFoundError`**); (3) Bảng Deliverables ghi đường dẫn không tồn tại `outputs/p03_interactive_explorer.html` (tệp thật là `extra/p03_whatif_explorer.html`) và viết sai công thức $ROI = \text{revenue}/\text{budget}$; (4) [`deliveries/p03/README.md`](IT4930-Project-Film/deliveries/p03/README.md) ghi số liệu cũ sai lệch (`alpha ~ 2.1`, `Top-20% chiếm 86.2%`, `Gini ~ 0.73`) mâu thuẫn với báo cáo (`alpha = 3.47` và `2.74`, `Top-20% = 65%`, `Gini = 0.68`). | Thành viên P04 và P10 copy-paste đoạn code tiêu thụ trong `docs/03_p03/README.md` sẽ bị crash ngay lập tức; số liệu giữa các tài liệu bàn giao tự mâu thuẫn nhau. |
| **G5** | **Dọn dẹp Triệt để Tệp Rác (`.numbers`, CSV dump nguyên bảng Gold, `.claude/launch.json`) vi phạm Quy chuẩn Git** (`huong_dan.txt` Mục 4.4) | Nhánh `feature/p03-eda-analytics` đã commit 13 tệp dữ liệu thô / tệp nhị phân rác vào Git (tổng cộng hơn 130.000 dòng CSV + 2,2 MB binary): `ecommerce_customers_clean.numbers` (879 KB — tệp Apple Numbers của bài tập Thương mại điện tử cũ không liên quan!), `movies_with_financials_full.numbers` (1,3 MB), `dim_movie_full.csv` (96.188 dòng), `fact_box_office_financials_full.csv` (12.512 dòng), `bridge_movie_genre.csv` (14.286 dòng), `bridge_movie_person_sample2000.csv`, `dim_person_sample1000.csv`, `fact_movie_ratings_sample500.csv`, `dim_franchise.csv`, `dim_genre.csv`, `movies_with_financials_full.csv`, `sample_movies_50.csv`, và `.claude/launch.json`. | Làm phình kho mã nguồn Git, vi phạm nghiêm trọng nguyên tắc Mục 4.4 `huong_dan.txt` (*"TUYỆT ĐỐI KHÔNG commit dữ liệu thô, tệp nhị phân lớn vào Git"*) và để lộ tệp môn học khác (`ecommerce_customers_clean.numbers`) trong repo nộp cho Giảng viên. |
| **G6** | **Sửa lỗi Biên dịch XeLaTeX trên Windows (`Helvetica`/`Menlo`), Tách Mô-đun `docs/03_p03/chapter_p03.tex`, Bổ sung Bảng Hồ sơ Sinh viên & Đồng bộ với `main`** (`huong_dan.txt` Mục 9) | (1) [`BaoCao_TongKet_IT4930.tex`](IT4930-Project-Film/BaoCao_TongKet_IT4930.tex) trên nhánh P03 bị chèn thêm `\setsansfont{Helvetica}` và `\setmonofont{Menlo}` (2 font độc quyền của macOS), khiến biên dịch `xelatex` trên Windows **bị treo và báo lỗi `Package fontspec Error: The font "Helvetica"/"Menlo" cannot be found`**; (2) Toàn bộ 430 dòng chương P03 đang viết trực tiếp vào `BaoCao_TongKet_IT4930.tex` thay vì tách ra [`docs/03_p03/chapter_p03.tex`](IT4930-Project-Film/docs/03_p03/chapter_p03.tex) và nhúng qua `\input{docs/03_p03/chapter_p03.tex}` như P05, P06, P07; (3) Chương P03 và Mục 1.3 **thiếu Bảng Hồ sơ Đóng góp Sinh viên chuẩn SOICT**; (4) Chưa đồng bộ với nhánh `main` mới nhất (đang làm mất `\input{docs/06_p06/chapter_p06.tex}`). | Không thể biên dịch quyển báo cáo PDF trên máy Windows của Nhóm trưởng và các thành viên khác; cấu trúc tệp LaTeX thiếu tính mô-đun và làm mất chương P06 khi merge vào `main`. |
| **G7** | **Mở rộng Bộ Kiểm thử Tự động `tests/test_03_eda/` bao phủ `data_loader`, `MovieEDAAnalyzer` và Hợp đồng Bàn giao P04/P10** (`huong_dan.txt` Mục 7) | [`tests/test_03_eda/test_stats_utils.py`](IT4930-Project-Film/tests/test_03_eda/test_stats_utils.py) mới có 9 unit test trên dữ liệu giả lập cho `stats_utils.py`; hoàn toàn chưa có test kiểm tra `data_loader.py` trên dữ liệu thật, chưa có test cho lớp OOP `MovieEDAAnalyzer` (`analyzer.py`), và chưa kiểm tra hợp đồng cấu trúc tệp `p03_analysis_table.parquet` & `p03_key_findings.json` bàn giao cho P04/P10. | Khi dữ liệu Lakehouse thay đổi (như sự cố G1 làm sụt một nửa tập `archive`), bộ test vẫn báo pass giả tạo vì không hề kiểm tra `data_loader` hay đầu ra bàn giao. |

---

## 2. LỘ TRÌNH 6 COMMIT NGUYÊN TỬ (ATOMIC COMMITS PLAN)

Mỗi commit dưới đây được thiết kế theo chuẩn **Conventional Commits**, độc lập, rõ ràng và có lệnh kiểm thử xác nhận ngay sau khi thực hiện:

```
Commit 1: chore(p03): don dep tep rac .numbers, csv dump va dong bo .gitignore cho p03_analysis_table.parquet
   │
   ▼
Commit 2: fix(p03): sua loi phan loai cohort trong data_loader.py va mo rong bang lam phat cpi_u (1920-2026)
   │
   ▼
Commit 3: feat(p03): bo sung phan tich franchise fatigue, nghich ly phe binh metascore-imdb-oscar va hoan thien MovieEDAAnalyzer
   │
   ▼
Commit 4: fix(p03): sua loi log roi trong plotly 14, nang cap toan bo bieu do len 300 dpi va cap nhat run_all.py
   │
   ▼
Commit 5: test(p03): mo rong unit test cho data_loader, MovieEDAAnalyzer va hop dong ban giao p04/p10
   │
   ▼
Commit 6: docs(p03): tach chapter_p03.tex, sua loi font xelatex windows, bo sung bang ho so sv va cap nhat readme
```

---

## 3. ĐẶC TẢ CHI TIẾT TỪNG COMMIT

### 🔹 Commit 1: Dọn dẹp Tệp Rác (`.numbers`, CSV Dump, `.claude/`) & Chuẩn hóa `.gitignore`
- **Commit Message:**
  ```text
  chore(p03): don dep tep rac .numbers, csv dump va dong bo .gitignore cho p03_analysis_table.parquet
  ```
- **Các tệp thay đổi / xóa:**
  - Xóa khỏi Git (`git rm`):
    - `.claude/launch.json`
    - `src/03_eda_analytics/outputs/ecommerce_customers_clean.numbers`
    - `src/03_eda_analytics/outputs/movies_with_financials_full.numbers`
    - `src/03_eda_analytics/outputs/dim_movie_full.csv`
    - `src/03_eda_analytics/outputs/fact_box_office_financials_full.csv`
    - `src/03_eda_analytics/outputs/bridge_movie_genre.csv`
    - `src/03_eda_analytics/outputs/bridge_movie_person_sample2000.csv`
    - `src/03_eda_analytics/outputs/dim_person_sample1000.csv`
    - `src/03_eda_analytics/outputs/fact_movie_ratings_sample500.csv`
    - `src/03_eda_analytics/outputs/dim_franchise.csv`
    - `src/03_eda_analytics/outputs/dim_genre.csv`
    - `src/03_eda_analytics/outputs/movies_with_financials_full.csv`
    - `src/03_eda_analytics/outputs/sample_movies_50.csv`
    - `deliveries/p03/README.md`, `deliveries/p03/p03-eda-analytics.zip.sha256.json` *(hoặc cập nhật đồng bộ với tệp bàn giao thật tại `src/03_eda_analytics/outputs/`)*
  - Cập nhật [`.gitignore`](IT4930-Project-Film/.gitignore):
    - Thêm `*.numbers` và `.claude/` vào `.gitignore` để ngăn chặn commit nhầm tệp macOS Numbers hoặc cấu hình IDE cá nhân.
    - Thêm ngoại lệ `!/src/03_eda_analytics/outputs/p03_analysis_table.parquet` vào `.gitignore` (chỉ nặng ~160 KB) để thành viên P04 và P10 khi clone nhánh `main` có sẵn ngay tệp `p03_analysis_table.parquet` đúng như hướng dẫn tại `huong_dan.txt` Mục 5.C (dòng 108) và `docs/03_p03/README.md`.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `git status` xác nhận không còn tệp `.numbers`, `.claude/` hay các bản CSV dump nguyên bảng Gold trong cây thư mục.

---

### 🔹 Commit 2: Sửa lỗi Phân loại Cohort trên Hồ dữ liệu mới nhất & Mở rộng Chuỗi Lạm phát CPI-U (`config.py`, `data_loader.py`)
- **Commit Message:**
  ```text
  fix(p03): sua loi phan loai cohort trong data_loader.py va mo rong bang lam phat cpi_u (1920-2026)
  ```
- **Các tệp thay đổi:**
  - [`src/03_eda_analytics/config.py`](IT4930-Project-Film/src/03_eda_analytics/config.py)
  - [`src/03_eda_analytics/data_loader.py`](IT4930-Project-Film/src/03_eda_analytics/data_loader.py)
- **Nội dung công việc chi tiết:**
  1. **Trong `src/03_eda_analytics/config.py`**:
     - Nâng `"figure.dpi": 300` và `"savefig.dpi": 300` trong `apply_style()` và `save_fig()` (cùng `extra_config.py`) để toàn bộ biểu đồ xuất ra đạt đúng chuẩn **300 DPI**.
     - Mở rộng bảng chỉ số giá tiêu dùng Mỹ `CPI_U` (BLS CPI-U annual average, 1982–84 = 100) bao phủ toàn bộ giai đoạn **1920–2026** (thay vì chỉ `1980–2001`), giúp tính toán chính xác `budget_real` và `revenue_real` cho mọi bộ phim lịch sử và hiện đại trong Lakehouse mà không sinh `NaN`.
  2. **Trong `src/03_eda_analytics/data_loader.py`**:
     - **Sửa lỗi phân loại `cohort` do P01 cập nhật `catalog_source`**:
       - Thay vì kiểm tra `df["catalog_source"] == "movielens_archive"` (vốn bị sai cho 1.312 phim Kaggle và 1.462 phim lịch sử TMDB sau khi P01 crawl bổ sung), thực hiện `merge(_kaggle_metadata())` trước và xác định chính xác:
         - **`cohort == "archive"`**: Các bộ phim thuộc tập chuẩn **Kaggle Movie Industry (1980–2001)** có đầy đủ tài chính gốc từ Kaggle (`kaggle_has_financials == True`, giữ nguyên bản chất cohort 1980–2001 đồng nhất về nguồn đo gồm đầy đủ `genre`, `mpaa`, `release_month`, `director`, `star`, `runtime_min` với **2.477 phim** — hoặc **2.588 phim** khi gộp thêm phim Kaggle được TMDB bổ sung tài chính).
         - **`cohort == "tmdb_historical"`**: **1.462 bộ phim lịch sử & hiện đại (1925–2025)** từ TMDB (ngoài tập Kaggle) có đầy đủ `budget >= $100K` và `revenue > 0`, được làm giàu thể loại chính từ `bridge_movie_genre` + `dim_genre`.
         - **`cohort == "recent_2026"`**: Đúng **158 bộ phim phát hành năm 2026** (`release_year == 2026`), giữ nguyên tính nhất quán cho `13_cross_source.py` khi kiểm định cắt cụt doanh thu (right-censoring) của phim mới ra rạp năm 2026.
     - Làm giàu thêm cho bảng `p03_analysis_table.parquet`:
       - Điền thể loại chính (`primary_genre_tmdb`) từ `bridge_movie_genre.parquet` + `dim_genre.parquet` cho các phim thuộc `tmdb_historical` và `recent_2026` (nâng độ phủ thể loại trên toàn bộ **4.208 phim** lên **99,8%**).
       - Giữ hàm `load_main()` trả về tập chuẩn `archive` (1980–2001) để mọi phân tích suy diễn có kiểm soát (`MPAA`, `season`, `Kaggle genre`) hoàn toàn đồng nhất nguồn đo, đồng thời bổ sung hàm `load_historical_all()` trả về toàn bộ **4.050 phim lịch sử (1925–2025)** phục vụ kiểm tra mở rộng đa thời kỳ và cho P04/P10.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `python src/03_eda_analytics/data_loader.py` trên Hồ dữ liệu hiện tại tạo ra `p03_analysis_table.parquet` (4.208 phim, 0 giá trị `NaN` ở `budget_real`/`revenue_real`), trong đó `recent_2026` có đúng **158 phim năm 2026** và `archive` giữ trọn vẹn toàn bộ phim Kaggle 1980–2001 (không còn bị mất 1.185 phim sang `recent_2026`).

---

### 🔹 Commit 3: Bổ sung Phân tích Franchise Fatigue (Insight 2), Nghịch lý Phê bình Metascore–IMDb–Oscar (Insight 3) & Hoàn thiện `MovieEDAAnalyzer`
- **Commit Message:**
  ```text
  feat(p03): bo sung phan tich franchise fatigue, nghich ly phe binh metascore-imdb-oscar va hoan thien MovieEDAAnalyzer
  ```
- **Các tệp thay đổi / bổ sung:**
  - [`src/03_eda_analytics/13_cross_source.py`](IT4930-Project-Film/src/03_eda_analytics/13_cross_source.py)
  - [`src/03_eda_analytics/15_franchise_and_critics.py`](IT4930-Project-Film/src/03_eda_analytics/15_franchise_and_critics.py) *(tệp mới)*
  - [`src/03_eda_analytics/analyzer.py`](IT4930-Project-Film/src/03_eda_analytics/analyzer.py)
- **Nội dung công việc chi tiết:**
  1. **Xây dựng `src/03_eda_analytics/15_franchise_and_critics.py` giải quyết trọn vẹn Insight 2 & Insight 3 trong `KeHoach_BTL_IT4930_Nhom.tex` (Mục 4.2 dòng 336–338 & dòng 549)**:
     - **Phần A — Động học Vũ trụ Điện ảnh & Hiện tượng "Mệt mỏi Thương hiệu" (Franchise Dynamics & Fatigue — Insight 2)**:
       - Khai thác trực tiếp `data/02_silver/silver_franchise.parquet` (20 thương hiệu lớn nhất), `data/02_silver/silver_franchise_movie.parquet` (217 phim thuộc 20 franchise), `data/02_silver/silver_wikipedia_benchmarks.parquet` (50 phim hoạt hình doanh thu cao nhất & 50 phim doanh thu kỷ lục) và `fact_box_office_financials.parquet`.
       - Sắp xếp các phần phim trong từng thương hiệu theo thứ tự thời gian phát hành ($k = 1, 2, 3, \dots, K$) và phân tích quỹ đạo doanh thu / ROI thực (quy đổi CPI-U) từ Phần 1 $\to$ Phần 2 $\to$ Phần 3–4 $\to$ Phần $\ge 5$, kết hợp so sánh nhóm phim thuộc **Franchise** vs **Standalone** (kiểm định Welch $t$-test, Mann–Whitney $U$ trên doanh thu thực, ROI trung vị và tỷ lệ thua lỗ).
       - Xuất biểu đồ 300 DPI `15_franchise_dynamics.png`: Panel trái biểu diễn phân phối doanh thu & rủi ro lỗ của Phim Thương hiệu (Franchise) vs Phim Độc lập (Standalone) vs Top 50 Hoạt hình; Panel phải biểu diễn quỹ đạo doanh thu/ROI theo số thứ tự phần phim ($k=1 \to k \ge 5$) minh họa sự phân hóa giữa các vũ trụ điện ảnh giữ phong độ và các chuỗi phim suy giảm sức hút (Franchise Fatigue).
     - **Phần B — Bóc trần Nghịch lý Phê bình: Hàn lâm Metascore vs. Đại chúng IMDb Rating/Votes vs. Doanh thu vs. Tượng vàng Oscar (Insight 3)**:
       - Khai thác toàn bộ các bộ phim có điểm phê bình hàn lâm `metascore` (242 phim từ `silver_movie_enrichment.parquet`), điểm đại chúng `imdb_rating` & `imdb_votes` (6.830 phim từ `fact_box_office_financials.parquet` / `silver_imdb_title_ratings.parquet`) và danh mục `is_oscar_winner` / `nominations_count`.
       - Định lượng sự lệch pha giữa giới phê bình hàn lâm và thị trường đại chúng:
         - Tương quan Spearman & Pearson giữa **Metascore $\leftrightarrow$ Doanh thu** (rất yếu) so với **Số lượng bình chọn đại chúng `imdb_votes` $\leftrightarrow$ Doanh thu** (rất mạnh, $\rho > 0.70$).
         - Kiểm định sự khác biệt điểm **Metascore** và **IMDb Rating** giữa nhóm phim đoạt giải Oscar / AFI Top 100 so với nhóm phim bom tấn thương mại thuần túy (`is_top_grossing`).
       - Xuất biểu đồ 300 DPI `15_critic_vs_audience_paradox.png` và ghi toàn bộ số liệu kiểm định vào mục `"15_franchise_and_critics"` trong `p03_key_findings.json`.
  2. **Nâng cấp [`src/03_eda_analytics/analyzer.py`](IT4930-Project-Film/src/03_eda_analytics/analyzer.py) (`MovieEDAAnalyzer`)**:
     - Bổ sung phương thức `compute_correlation_and_covariance()` trích xuất tự động **ma trận tương quan (Pearson & Spearman)** và **ma trận hiệp phương sai (Covariance Matrix)** giữa `budget_real`, `revenue_real`, `log_budget`, `log_revenue`, `roi`, `runtime_min`, `imdb_score`, `imdb_votes_k` (đúng yêu cầu đặc tả tại dòng 552 `KeHoach_BTL_IT4930_Nhom.tex`).
     - Bổ sung các phương thức `analyze_budget_paradox()`, `test_oscar_hypothesis()`, `analyze_revenue_drivers()`, `analyze_franchise_and_critics()` vào `MovieEDAAnalyzer.run_full_pipeline()`.
     - Đồng bộ cấu trúc khóa JSON giữa `p03_key_findings.json` và `p03_analyzer_findings.json` (bổ sung các khóa tắt tiện lợi ở cấp cao như ` key_findings["11_powerlaw"]["alpha"] = fit_mul["alpha"]` và `key_findings["09_season"]["summer_vs_other"]` bên cạnh cấu trúc chi tiết hiện có) để mọi cách truy cập từ P04/P10 đều hoạt động an toàn 100%.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `python src/03_eda_analytics/15_franchise_and_critics.py` và `python src/03_eda_analytics/analyzer.py` sinh đầy đủ biểu đồ 300 DPI và cập nhật `p03_key_findings.json` + `p03_analyzer_findings.json`.

---

### 🔹 Commit 4: Sửa lỗi Toán học `log_roi` trong `14_plotly_interactive.py` & Cập nhật Pipeline `run_all.py` Xuất Toàn bộ Biểu đồ 300 DPI
- **Commit Message:**
  ```text
  fix(p03): sua loi log roi trong plotly 14, nang cap toan bo bieu do len 300 dpi va cap nhat run_all.py
  ```
- **Các tệp thay đổi:**
  - [`src/03_eda_analytics/14_plotly_interactive.py`](IT4930-Project-Film/src/03_eda_analytics/14_plotly_interactive.py)
  - [`src/03_eda_analytics/run_all.py`](IT4930-Project-Film/src/03_eda_analytics/run_all.py)
  - [`src/03_eda_analytics/extra/extra_config.py`](IT4930-Project-Film/src/03_eda_analytics/extra/extra_config.py)
  - Toàn bộ biểu đồ PNG trong [`src/03_eda_analytics/outputs/figures/`](IT4930-Project-Film/src/03_eda_analytics/outputs/figures/) và [`src/03_eda_analytics/extra/outputs/figures/`](IT4930-Project-Film/src/03_eda_analytics/extra/outputs/figures/) (tái xuất ở độ phân giải 300 DPI).
- **Nội dung công việc chi tiết:**
  1. **Trong `src/03_eda_analytics/14_plotly_interactive.py`**:
     - Sửa hàm `plot_genre_roi_box(df)`:
       - Thay `dff["log_roi"] = np.log10(dff["roi"].clip(lower=0.01))` bằng hệ số thu hồi vốn chuẩn toán học:
         $$\text{log}_{10}(\text{Revenue Multiple}) = \log_{10}\left(\frac{\text{Revenue}}{\text{Budget}}\right) = \log_{10}(1 + \text{ROI})$$
       - Khi đó, điểm hòa vốn trên giấy ($\text{Revenue} = \text{Budget} \iff \text{ROI} = 0 \iff \text{Multiple} = 1\times$) nằm chính xác tại đường tham chiếu `y = 0` (`"Hòa vốn trên giấy (Revenue = Budget, ROI = 0)"`); ngưỡng hòa vốn thực tế ($\text{Revenue} = 2.5 \times \text{Budget} \iff \text{ROI} = 1.5$) nằm tại `y = np.log10(2.5)`; và ngưỡng Blockbuster ($\text{ROI} \ge 2.5 \iff \text{Revenue} \ge 3.5 \times \text{Budget}$) nằm tại `y = np.log10(3.5)`. Không còn hiện tượng cắt cụt sai lệch 41,9% phim thua lỗ.
  2. **Trong `src/03_eda_analytics/run_all.py`**:
     - Thêm `"15_franchise_and_critics"` vào danh sách `SCRIPTS`.
     - Sau khi chạy xong 15 script chính, tự động gọi `MovieEDAAnalyzer(rebuild=False).run_full_pipeline()` để đồng bộ `p03_analyzer_findings.json` và hỗ trợ cờ `--with-extra` để chạy luôn `extra/run_extra.py` khi cần tái tạo toàn bộ trong 1 lệnh duy nhất.
  3. **Chạy lại toàn bộ `run_all.py` và `extra/run_extra.py`**:
     - Cập nhật toàn bộ 32+ biểu đồ PNG ở độ phân giải chuẩn **300 DPI**, tệp `p03_analysis_table.parquet`, `p03_analysis_table.csv`, `p03_key_findings.json`, `p03_analyzer_findings.json` và `extra_findings.json`.
- **Tiêu chí nghiệm thu (Verification):**
  - Kiểm tra kích thước và metadata DPI của toàn bộ tệp `.png` trong `outputs/figures/` đạt chuẩn `(300, 300)` DPI; chạy `python src/03_eda_analytics/run_all.py` hoàn tất 100% không lỗi.

---

### 🔹 Commit 5: Mở rộng Bộ Kiểm thử Tự động `tests/test_03_eda/`
- **Commit Message:**
  ```text
  test(p03): mo rong unit test cho data_loader, MovieEDAAnalyzer va hop dong ban giao p04/p10
  ```
- **Các tệp thay đổi / bổ sung:**
  - [`tests/test_03_eda/test_stats_utils.py`](IT4930-Project-Film/tests/test_03_eda/test_stats_utils.py)
  - [`tests/test_03_eda/test_pipeline_and_handoff.py`](IT4930-Project-Film/tests/test_03_eda/test_pipeline_and_handoff.py) *(tệp mới)*
- **Nội dung công việc chi tiết:**
  1. **Xây dựng `tests/test_03_eda/test_pipeline_and_handoff.py`** bổ sung tối thiểu 12 bài kiểm thử tích hợp & hợp đồng dữ liệu:
     - `test_build_analysis_table_cohorts_and_no_nan_real_financials`: Kiểm chứng `load_all()` trả về đủ 3 cohort (`archive`, `tmdb_historical`, `recent_2026`), trong đó `archive` có $\ge 2.460$ phim (năm 1980–2001), `recent_2026` chỉ chứa phim năm 2026 (`set(rec["year"]) == {2026}`), và mọi dòng đều có `budget_real > 0`, `revenue_real > 0` (không có `NaN` do thiếu năm trong `CPI_U`).
     - `test_archive_cohort_metadata_completeness`: Kiểm chứng độ phủ `genre`, `release_month`, `season`, `mpaa`, `runtime_min` trên tập `load_main()` đạt $\ge 99\%$.
     - `test_movie_eda_analyzer_full_pipeline_and_covariance`: Kiểm chứng `MovieEDAAnalyzer` chạy thành công tất cả các phương thức (`load_data`, `compute_financial_distributions`, `compute_correlation_and_covariance`, `test_powerlaw`, `run_genre_anova`, `analyze_seasonality`, `analyze_budget_paradox`, `test_oscar_hypothesis`, `analyze_revenue_drivers`, `analyze_franchise_and_critics`) và trả về ma trận tương quan + hiệp phương sai hợp lệ.
     - `test_readme_quick_consumption_snippets_work`: Thực thi nguyên văn 2 đoạn code mẫu trong `docs/03_p03/README.md` (đọc `p03_analysis_table.parquet` và truy xuất `key_findings["11_powerlaw"]["alpha"]`, `key_findings["09_season"]["summer_vs_other"]["cohen_d"]`) để bảo đảm P04 và P10 không bao giờ gặp lỗi `FileNotFoundError` hay `KeyError`.
     - `test_figures_exist_and_are_300_dpi`: Kiểm tra các biểu đồ cốt lõi trong `outputs/figures/` tồn tại và đạt độ phân giải $\ge 300$ DPI.
- **Tiêu chí nghiệm thu (Verification):**
  - Chạy `py -3.12 -m pytest tests/test_03_eda -v` đạt **100% PASSED** ($\ge 21$ test cases).

---

### 🔹 Commit 6: Tách Mô-đun `docs/03_p03/chapter_p03.tex`, Sửa lỗi Font XeLaTeX Windows, Bổ sung Bảng Hồ sơ Sinh viên & Đồng bộ Tài liệu
- **Commit Message:**
  ```text
  docs(p03): tach chapter_p03.tex, sua loi font xelatex windows, bo sung bang ho so sv va cap nhat readme
  ```
- **Các tệp thay đổi / bổ sung:**
  - [`docs/03_p03/chapter_p03.tex`](IT4930-Project-Film/docs/03_p03/chapter_p03.tex) *(tệp mới — tách từ `BaoCao_TongKet_IT4930.tex`)*
  - [`BaoCao_TongKet_IT4930.tex`](IT4930-Project-Film/BaoCao_TongKet_IT4930.tex)
  - [`BaoCao_TongKet_IT4930.pdf`](IT4930-Project-Film/BaoCao_TongKet_IT4930.pdf)
  - [`docs/03_p03/README.md`](IT4930-Project-Film/docs/03_p03/README.md)
  - [`README.md`](IT4930-Project-Film/README.md)
- **Nội dung công việc chi tiết:**
  1. **Tách chương P03 sang [`docs/03_p03/chapter_p03.tex`](IT4930-Project-Film/docs/03_p03/chapter_p03.tex) và hoàn thiện nội dung học thuật**:
     - Thêm **Bảng Hồ sơ Đóng góp Chuyên đề P03** ở ngay đầu chương (Họ tên: Nguyễn Văn Phú Thái, MSSV: 20235214, Nhiệm vụ chính, Đầu vào & Bàn giao, Giải pháp kỹ thuật, Khó khăn & Cách xử lý, Kết quả đạt được) đồng bộ với chuẩn của P01, P05, P06.
     - Bổ sung mục phân tích **Động học Vũ trụ Điện ảnh & Hiện tượng Mệt mỏi Thương hiệu (Insight 2)** và **Nghịch lý Phê bình Hàn lâm Metascore vs. Đại chúng IMDb vs. Oscar (Insight 3)** kèm bảng số liệu và hình `\includegraphics` 300 DPI (`15_franchise_dynamics.png`, `15_critic_vs_audience_paradox.png`).
     - Rà soát và xử lý triệt để mọi cảnh báo `Overfull \hbox` trong chương P03.
  2. **Đồng bộ [`BaoCao_TongKet_IT4930.tex`](IT4930-Project-Film/BaoCao_TongKet_IT4930.tex) với nhánh `main`**:
     - **Xóa 2 dòng font độc quyền macOS** (`\setsansfont{Helvetica}` và `\setmonofont{Menlo}`) ở đầu file để XeLaTeX biên dịch trơn tru trên cả Windows, Linux và macOS.
     - Bổ sung tiểu mục `\subsection{Hồ sơ chuyên đề Phần 3: Khám phá Dữ liệu Phim và Động học Lũy thừa Phòng vé (P03)}` tại Chương 1 (Mục 1.3).
     - Thay 430 dòng nội dung P03 cứng trong file tổng bằng lệnh `\input{docs/03_p03/chapter_p03.tex}` đặt đúng thứ tự chương: P01 $\to$ P02 $\to$ `\input{docs/03_p03/chapter_p03.tex}` $\to$ `\input{docs/05_p05/chapter_p05.tex}` $\to$ `\input{docs/06_p06/chapter_p06.tex}` $\to$ `\input{docs/07_p07_report_section.tex}`.
  3. **Cập nhật [`docs/03_p03/README.md`](IT4930-Project-Film/docs/03_p03/README.md) và [`README.md`](IT4930-Project-Film/README.md) gốc**:
     - Sửa đường dẫn trình khám phá tương tác thành `src/03_eda_analytics/extra/p03_whatif_explorer.html` và liệt kê thêm 3 biểu đồ Plotly tương tác (`14_plotly_*.html`).
     - Sửa công thức $\text{ROI} = (\text{revenue} - \text{budget}) / \text{budget}$ và hệ số thu hồi vốn $\text{Multiple} = \text{revenue} / \text{budget} = 1 + \text{ROI}$ chính xác, nhất quán.
     - Đảm bảo toàn bộ đoạn code mẫu trong Mục 2 chạy thành công 100% khi copy-paste.
- **Tiêu chí nghiệm thu (Verification):**
  - Biên dịch `xelatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex` hai lần liên tiếp đạt `Exit code 0`, **0 lỗi font**, **0 lỗi `Overfull \hbox` tại chương P03**, xuất bản `BaoCao_TongKet_IT4930.pdf` đầy đủ cả P01, P02, P03, P05, P06, P07.

---

## 4. BẢNG TỔNG HỢP LỘ TRÌNH THỰC THI NHANH

| Thứ tự | Mã Commit (Chuẩn Conventional Commits) | Tệp tác động chính | Lệnh kiểm tra nhanh (Verification Command) |
|:---:|:---|:---|:---|
| **1** | `chore(p03): don dep tep rac .numbers, csv dump va dong bo .gitignore cho p03_analysis_table.parquet` | `.gitignore`, xóa `.claude/launch.json` và 12 tệp `.numbers`/`.csv` dump trong `src/03_eda_analytics/outputs/` | `git status -s` |
| **2** | `fix(p03): sua loi phan loai cohort trong data_loader.py va mo rong bang lam phat cpi_u (1920-2026)` | `src/03_eda_analytics/config.py`, `src/03_eda_analytics/data_loader.py` | `py -3.12 src/03_eda_analytics/data_loader.py` |
| **3** | `feat(p03): bo sung phan tich franchise fatigue, nghich ly phe binh metascore-imdb-oscar va hoan thien MovieEDAAnalyzer` | `src/03_eda_analytics/15_franchise_and_critics.py`, `src/03_eda_analytics/analyzer.py` | `py -3.12 src/03_eda_analytics/15_franchise_and_critics.py` |
| **4** | `fix(p03): sua loi log roi trong plotly 14, nang cap toan bo bieu do len 300 dpi va cap nhat run_all.py` | `src/03_eda_analytics/14_plotly_interactive.py`, `src/03_eda_analytics/run_all.py`, `outputs/figures/*.png` | `py -3.12 src/03_eda_analytics/run_all.py` |
| **5** | `test(p03): mo rong unit test cho data_loader, MovieEDAAnalyzer va hop dong ban giao p04/p10` | `tests/test_03_eda/test_pipeline_and_handoff.py` | `py -3.12 -m pytest tests/test_03_eda -v` |
| **6** | `docs(p03): tach chapter_p03.tex, sua loi font xelatex windows, bo sung bang ho so sv va cap nhat readme` | `docs/03_p03/chapter_p03.tex`, `BaoCao_TongKet_IT4930.tex`, `docs/03_p03/README.md`, `README.md` | `xelatex -interaction=nonstopmode BaoCao_TongKet_IT4930.tex` |
