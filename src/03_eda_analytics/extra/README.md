# P03 — Phân tích mở rộng (extra)

7 phân tích bổ sung ngoài yêu cầu gốc của P03, chọn theo 2 tiêu chí: **đào sâu chủ đề
"Power-Law Dynamics"** và **có giá trị khi bảo vệ** (trả lời được câu hỏi "thế thì sao?").
Không sửa kết quả của phần chính; dùng chung `data_loader.py`, `stats_utils.py`, `config.py`.

```bash
python src/03_eda_analytics/run_all.py           # phần chính (cần chạy trước 1 lần)
python src/03_eda_analytics/extra/run_extra.py   # phần mở rộng, ~30 giây
```

Mở `extra/p03_whatif_explorer.html` bằng trình duyệt (nhấp đúp) để dùng công cụ tương tác.
Mọi con số dưới đây lấy từ `extra/outputs/extra_findings.json`.

| # | Script | Câu hỏi | Biểu đồ |
|---|---|---|---|
| E1 | `e1_portfolio_simulation.py` | Hãng phim cần bao nhiêu phim để an toàn? | `e1_portfolio_simulation.png` |
| E2 | `e2_star_director_power.py` | Ngôi sao/đạo diễn từng có hit có giảm rủi ro? | `e2_star_director_power.png` |
| E3 | `e3_movielens_longtail.py` | 32 triệu lượt đánh giá: đuôi dài của sự chú ý, phim cult | `e3_movielens_longtail.png` |
| E4 | `e4_prediction_uncertainty.py` | Dự báo trước khi ra rạp rộng đến đâu? | `e4_prediction_uncertainty.png` |
| E5 | `e5_robustness.py` | Kết luận có vững khi đổi giả định? | `e5_robustness.png` |
| E6 | `e6_data_forensics.py` + `er_audit.py` | Số nào là "đo", số nào là "ước"? Ánh xạ nào sai? | `e6_data_forensics.png`, `outputs/er_suspects.csv` |
| E7 | `e7_build_explorer.py` | Công cụ what-if tương tác cho buổi bảo vệ | `p03_whatif_explorer.html` |

---

## E1 — Danh mục phim: vì sao hãng lớn có lợi thế cấu trúc

**Cách làm:** mô phỏng Monte Carlo 20,000 danh mục cho mỗi kích thước N (rút ngẫu nhiên có hoàn lại từ
2,461 phim thật, USD 2001). ROI danh mục = Σ doanh thu / Σ budget − 1.

**Kết quả:**

| Số phim N | P(danh mục lỗ) | ROI danh mục trung vị | P(dưới hòa vốn thật, ROI < 1.5) |
|---|---|---|---|
| 1 | 41.5% | 0.37 | 69% |
| 5 | 14.9% | 0.99 | 64% |
| 10 | **5.1%** | 1.17 | 62% |
| 20 | 0.9% | 1.29 | 61% |
| 50 | ~0% | 1.37 | 60% |

- **ROI điển hình của danh mục tăng theo N** (0.37 → 1.39) và tiến về ROI tổng thể 1.42. Đây là hệ quả trực
  tiếp của đuôi dày: một phim đơn lẻ thường *không* trúng được phần đuôi phải, còn danh mục lớn gần như chắc
  chắn có vài phim trúng. Hãng nhỏ (ít phim) có ROI điển hình thấp hơn hãng lớn **dù chọn phim y như nhau**.
- Đa dạng hóa xóa rủi ro lỗ trên giấy rất nhanh (10 phim → 5%), nhưng **không** đưa danh mục qua ngưỡng hòa
  vốn thật: ROI tổng thể 1.42 nằm ngay dưới ngưỡng 1.5 (doanh thu = 2.5 × budget). Nếu quy tắc kinh nghiệm
  này đúng, doanh thu phòng vé gộp của cả 2,461 phim chỉ quanh mức hòa vốn thật; lợi nhuận của hãng phải đến
  thêm từ các kênh ngoài rạp (không có trong dữ liệu).
- Theo nhóm budget (cùng N = 10): phim đắt (> $65M) lỗ 0.5%, phim rẻ (< $9M) 2.7%, phim kinh phí trung bình
  7.0%. ROI tổng thể: phim rẻ 2.14, phim đắt 1.44, phim trung bình 1.26 → **chữ U xuất hiện lại ở cấp danh mục**.

**Câu nói khi bảo vệ:** *"Phân phối đuôi dày khiến kích thước danh mục trở thành lợi thế cạnh tranh: cùng một
cách chọn phim, hãng làm 20 phim/năm có ROI điển hình 1.29, hãng làm 1 phim chỉ 0.37."*

---

## E2 — Star & director power (câu hỏi của De Vany & Walls 1999)

**Cách làm không rò rỉ dữ liệu:** với mỗi phim, chỉ xét các phim phát hành **trước đó** của cùng đạo diễn /
diễn viên chính trong toàn bộ 3,831 phim Kaggle có doanh thu. "Hit" = top 10% doanh thu thực (≥ $140M giá 2001).
Chỉ phân tích phim 1986–2001 (n = 2,038) để mỗi người có ≥ 6 năm lịch sử quan sát.

| Nhóm | n | ROI trung vị | % lỗ | % ROI ≥ 5 | Độ phân tán |
|---|---|---|---|---|---|
| Chưa ai có hit | 1,267 | 0.08 | 48% | 9% | 1.59 |
| Chỉ diễn viên từng có hit | 356 | 0.34 | 42% | 9% | 1.29 |
| Chỉ đạo diễn từng có hit | 191 | 0.29 | 45% | 8% | 1.39 |
| **Cả hai từng có hit** | 224 | **1.11** | **25%** | **14%** | **1.09** |

- Có ít nhất một người từng có hit: doanh thu gấp 4.8 lần, hệ số thu hồi gấp 1.46 lần, odds lỗ giảm 35%
  (Fisher p = 3e−6), độ phân tán giảm (Levene p = 5e−7).
- **Giữ nguyên budget, năm, thời lượng, thể loại, mùa, MPAA:** diễn viên từng có hit **+56%** doanh thu
  (95% CI +35% đến +81%), đạo diễn từng có hit **+35%** (+15% đến +60%). **Kinh nghiệm không kèm hit**
  (≥ 2 phim trước đó) **không có tác dụng** (−5%, p = 0.53) → thị trường trả tiền cho *thành tích*, không phải *thâm niên*.
- Thêm thành tích quá khứ vào mô hình chỉ tăng R² ngoài mẫu từ 0.390 lên 0.404. Ngôi sao **giảm** bất định
  nhưng **không xóa** nó: nhóm "cả hai từng có hit" vẫn lỗ 25%. Kết luận này phù hợp với tinh thần của
  De Vany & Walls (1999): ngôi sao gắn với doanh thu cao hơn nhưng bất định vẫn rất lớn.
- Đạo diễn ≥ 5 phim có ROI trung vị cao nhất: Ang Lee, Chris Columbus, Steven Spielberg, James Cameron,
  Robert Zemeckis (chỉ để minh họa, mẫu nhỏ).

*Gợi ý cho P04/P02:* "đạo diễn/diễn viên từng có hit trước ngày phát hành" là đặc trưng tiền phát hành hợp lệ
và có ích, nhưng phải tính theo thời điểm như ở đây để tránh rò rỉ.

---

## E3 — 32 triệu lượt đánh giá MovieLens: đuôi dài của sự chú ý

- **Tập trung cực độ:** 1% phim (844 phim) nhận **55%** toàn bộ lượt đánh giá; chỉ **691 phim (0.8%)** chiếm
  một nửa. 1% người dùng tích cực nhất đóng góp 12.6%.
- **Không phải power-law thuần:** với số lượt đánh giá mỗi phim, GoF bác bỏ power-law (p < 0.01) và lognormal
  phù hợp hơn hẳn (Vuong p ≈ 1e−88). Tương phản với doanh thu/budget ở phần chính (power-law chấp nhận được):
  đuôi dày có nhiều dạng; phải kiểm định chứ không nhìn đồ thị log-log mà kết luận.
- **Q7 trên tập chính (2,437 phim):** điểm IMDb (Kaggle) và điểm MovieLens × 2 tương quan Spearman **0.93**,
  lệch trung bình −0.17, giới hạn đồng thuận 95% [−0.96; 0.62]. Hai nguồn này gần như thay thế được cho nhau —
  tốt hơn nhiều so với cặp TMDB–IMDb của cohort 2026 (lệch +0.58, giới hạn [−1.04; 2.20]).
- **Phim cult** (được xem/nhắc nhiều hơn hẳn mức doanh thu): *The Shawshank Redemption* (doanh thu rạp
  $34M nhưng là phim được đánh giá nhiều nhất MovieLens: 102,929 lượt), *Reservoir Dogs*, *Blade Runner*,
  *This Is Spinal Tap*, *The Boondock Saints*, *Heathers*, *The Evil Dead* — đúng các phim cult nổi tiếng →
  phương pháp hoạt động.
- **"Hit bị lãng quên"** (doanh thu ≥ $100M nhưng ít người dùng MovieLens đánh giá) gần như toàn phim thiếu nhi:
  *Rugrats*, *Pokémon*, *102 Dalmatians*, *Dinosaur*, *Dr. Dolittle 2*, *Jimmy Neutron*. Người dùng MovieLens
  không đại diện cho khán giả rạp → **lưu ý cho P07**: hệ gợi ý học từ MovieLens sẽ đánh giá thấp phim gia đình.
- Doanh thu rạp và mức độ được xem lâu dài tương quan Spearman 0.69.

---

## E4 — "Nobody knows anything" thành con số cụ thể

Dùng đúng mô hình tiền phát hành của phần chính; sai số lấy **ngoài mẫu** (5-fold) và **theo budget**
(phim rẻ phân tán hơn). Khoảng 80% kiểm tra lại đạt độ phủ 79% → hiệu chuẩn tốt.

- Khoảng dự báo 80% rộng khoảng **30 lần** (phim budget thấp ~57 lần, budget cao ~16 lần).
- Một số kịch bản (USD 2001):

| Kịch bản | Dự báo trung vị | Khoảng 80% | P(lỗ) | P(lãi thật) | P(ROI ≥ 5) |
|---|---|---|---|---|---|
| Horror $10M, R, tháng 10 | $15M | $1.9M – $66M | 41% | 33% | 11% |
| Comedy $30M, PG-13, hè | $43M | $8.7M – $198M | 37% | 32% | 11% |
| Action $80M, PG-13, hè | $219M | $53M – $553M | **19%** | **55%** | 13% |
| Drama $25M, R, mùa lễ | $20M | $3.8M – $99M | 57% | 18% | 5% |
| Animation $60M, G, hè | $178M | $37M – $503M | **19%** | **56%** | **22%** |
| Crime $35M, R, tháng 9 | $21M | $4.3M – $90M | **67%** | 11% | 2% |

**Câu nói khi bảo vệ:** *"Với phim hài $30M ra mùa hè, mô hình tốt nhất chỉ nói được doanh thu nằm đâu đó từ
$9M đến $198M với xác suất 80%. Đó là lý do ngành phim được quản trị như danh mục đầu tư, không phải từng dự án."*

---

## E5 — Độ nhạy: kết luận có đứng vững?

Tính lại các chỉ số chính dưới 6 biến thể: gốc · budget ≥ $1M · bỏ 23 phim nối nhầm · cắt 1% ROI hai đầu ·
mùa hè = T5–8 · chỉ phim phát hành tại Mỹ.

- % lỗ 40.7–42.4%; ROI trung vị 0.33–0.43; ρ(budget, ROI) luôn ≈ 0; odds ratio vùng giữa 1.68–2.11;
  η² thể loại 0.042–0.049; hiệu ứng hè ×1.57–1.76; Oscar ×4.09–4.72; Gini 0.67–0.68 → **mọi kết luận giữ nguyên**.
- Ngoại lệ đáng nói: α của hệ số thu hồi tăng từ 2.74 lên 3.24 khi cắt 1% ROI cao nhất — đúng kỳ vọng vì đó
  chính là phần đuôi. Kết luận "phương sai vô hạn" phụ thuộc vào ~25 phim cực đoan; nên trình bày nó như
  "đuôi rất dày, sát ngưỡng phương sai vô hạn" thay vì một khẳng định tuyệt đối.
- Bootstrap 95% CI: % lỗ [40.1; 43.7], ROI trung vị [0.27; 0.47], Gini [0.66; 0.69], tỷ trọng lợi nhuận của
  top 10% phim [72.5%; 79.6%].
- % phim chưa hòa vốn thật theo ngưỡng: 2.0× → 62%, 2.5× → 69%, 3.0× → 75%.

---

## E6 — Pháp y dữ liệu

- **Budget là số ước, revenue là số đếm:** 86% budget là bội số tròn $1M (39% tròn $5M), so với 0.5% của
  revenue. Sai số của ROI vì vậy đến chủ yếu từ budget; ROI của phim budget rất nhỏ kém tin cậy nhất.
- **Benford (chữ số đầu):** cả budget (MAD 0.008) và revenue (MAD 0.011) đều ở mức "chấp nhận được" theo
  ngưỡng của Nigrini → không có dấu hiệu số liệu bịa; budget tròn số là do làm tròn khi công bố.
- **P01 nối nhầm 23 phim (0.9%) sang tmdb_id của phim khác.** Ví dụ: *Harry Potter and the Sorcerer's Stone*
  → *Chamber of Secrets*; *Ghostbusters* → *Ghost*; *Dracula* (1992) → *Dracula Rising*; *The X Files* →
  *The Fixer*; *Romeo + Juliet* → *Tromeo and Juliet*; *Friday the 13th Part III* → *Part 2*.
  Tài chính vẫn đúng (lấy từ dòng Kaggle), nhưng mọi thứ nối qua tmdb_id (tiêu đề, cờ Oscar, ratings
  MovieLens, franchise) sai với các phim này. Dấu vết đầu tiên là bất thường ở E3 ("doanh thu > $100M nhưng
  chỉ 1–5 lượt đánh giá MovieLens"); sau đó `er_audit.py` so tên Kaggle với tên TMDB được nối. Loại 23 phim này làm tương quan IMDb–MovieLens tăng từ
  0.922 lên 0.930 — bằng chứng độc lập rằng chúng là lỗi thật. Danh sách đầy đủ: `outputs/er_suspects.csv`
  (gửi P01).

---

## E7 — Công cụ What-if (cho buổi bảo vệ)

`p03_whatif_explorer.html` — một file, chạy offline, không cần cài đặt. Chọn budget, thể loại, mùa, MPAA,
thời lượng (hoặc bấm 6 kịch bản mẫu) → trang hiện dự báo trung vị, khoảng 80%, P(lỗ), P(lãi thật), P(ROI ≥ 5)
và biểu đồ phân phối kết cục (rê chuột lên cột để xem tỷ lệ). Kết quả khớp đúng từng con số với `e4`
(đã kiểm tra trong trình duyệt), có chế độ sáng/tối và giao diện điện thoại.

Gợi ý demo: bắt đầu với "Crime $35M, R, tháng 9" (P(lỗ) 67%) → đổi sang mùa hè, rating PG-13, thể loại
Action → xem P(lỗ) giảm thế nào; sau đó kéo budget xuống $5M để thấy khoảng dự báo nở rộng (phim rẻ = vé số).

---

## Giới hạn riêng của phần mở rộng

- E1 rút phim độc lập; thực tế các phim cùng hãng/cùng năm có thể tương quan (ví dụ cùng chịu một mùa phim yếu).
- E2: "hit" định nghĩa bằng doanh thu; sự nghiệp trước 1980 không quan sát được; các phim cùng ngày phát hành
  không được tính là "trước đó" của nhau.
- E3: số lượt đánh giá MovieLens phản ánh người dùng MovieLens (1995–2023), không phải toàn bộ khán giả.
- E4: mô hình tuyến tính trên log; dữ liệu thưa ở budget dưới $1M và trên $150M nên dự báo ở đó kém tin cậy.
- E6: luật kiểm tra tên có thể bỏ sót các ánh xạ sai giữa hai phim cùng tên khác năm.
