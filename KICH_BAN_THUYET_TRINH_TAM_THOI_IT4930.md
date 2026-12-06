# KỊCH BẢN THUYẾT TRÌNH STORYTELLING WITH DATA & PHẢN BIỆN (IT4930)

> **Học phần:** Nhập môn Khoa học Dữ liệu (IT4930) — SOICT, Đại học Bách khoa Hà Nội  
> **Giảng viên hướng dẫn & Phản biện:** TS. Nguyễn Văn Sơn  
> **Đề tài:** *Nền tảng Trí tuệ Dữ liệu & Hỗ trợ Ra quyết định Điện ảnh Đa Nguồn (SOICT Movie Intelligence & Decision Platform)*  
> **Hình thức trình bày:** Trình chiếu **Slide kể chuyện dữ liệu** xuyên suốt **8 Slides chính** (`Slide 1–8` + Chào kết & Phản biện); **2 Slides hậu trường kỹ thuật** được chuyển xuống cuối cùng làm phần **Phụ lục / Dự phòng Phản biện** (khi Thầy hỏi về dữ liệu tĩnh/động & kiến trúc hệ thống). **Web Dashboard** mở sẵn 100% Offline trên máy làm phần **Demo phụ** khi Thầy muốn kiểm chứng trực tiếp hoặc thử thêm kịch bản ngoài slide.  
> **Cấu trúc buổi bảo vệ:**
> - **Phần I — Thuyết trình Storytelling with Data (8 Slides câu chuyện nghiệp vụ + Chào kết):** Theo chân một người dùng thật (**Robert** — Trưởng bộ phận Duyệt Dự án của một hãng phim) trong đúng 60 phút trước cuộc họp duyệt ngân sách `$150 triệu USD`. Mỗi câu hỏi nảy sinh từ màn hình trước sẽ kéo tự nhiên sang màn hình sau qua trọn vẹn 4 phân hệ Web, chốt bằng 3 quyết định hành động (`CHANGE`) và chào kết.
> - **Phần II — Phản biện Giảng viên (Hỏi – Đáp Kỹ thuật Chuyên sâu):** Bảng phân công bảo vệ cá nhân `P01–P10` và bộ câu hỏi phản biện sát số liệu thực tế trong `IT4930-Project-Film`.
> - **Phụ lục Cuối — Kịch bản 2 Slide Hậu Trường Kỹ Thuật (Dự phòng Phản biện):** Trả lời chuyên sâu câu hỏi *Batch Snapshot vs. Real-Time* (`P01, P02`) và *Suy luận 100% Động (`~50ms`) & Tự Nạp Snapshot Mới* (`P03–P10`).

---

# PHẦN I: KỊCH BẢN THUYẾT TRÌNH STORYTELLING WITH DATA (20 PHÚT)

## Bối Cảnh & Sợi Dây Nhân Quả (*Data + Visualization + Narrative $\rightarrow$ CHANGE*)

* **Nhân vật chính (Persona):** **Robert** — Giám đốc Duyệt Dự án (*Head of Greenlight*) tại một hãng sản xuất và phát hành điện ảnh.
* **Thời điểm mở màn:** **9:00 sáng thứ Hai** — còn đúng 1 tiếng trước cuộc họp Hội đồng Đầu tư lúc 10:00 sáng.
* **Tình huống trung tâm (The Hook):**
  > Trên bàn Robert có một hồ sơ xin duyệt **`$150 triệu USD`** làm một bộ phim **Khoa học Viễn tưởng (Sci-Fi) kịch bản gốc**, dự kiến ra rạp vào **tháng 7 mùa Hè**. Cuộc họp lúc 10 giờ có đủ 4 nhân vật với 4 câu hỏi rất thực tế mà Robert phải trả lời bằng số liệu:
  > 1. **Giám đốc điều hành (CEO):** Ngành phim lỗ nhiều như vậy, sao không mua bản quyền làm phần tiếp theo của một Franchise có sẵn cho an toàn?
  > 2. **Đạo diễn & Đội sáng tạo:** Làm phim Sci-Fi đại chúng thì nên dồn tiền cho kỹ xảo mãn nhãn hay đầu tư kịch bản sâu kiểu phim đi tranh Oscar?
  > 3. **Giám đốc tài chính (CFO):** Rót `$150M` vào tháng 7 thì lời lỗ và kịch bản xấu nhất trông thế nào? Nếu dời lịch sang tháng 9 né đối thủ, hoặc ép ngân sách xuống `$100M–$120M` thì sao?
  > 4. **Trưởng phòng Marketing:** Phim mới tinh chưa từng chiếu, chưa có lượt đánh giá nào — đến lúc ra rạp và đưa lên nền tảng streaming thì biết chạy quảng cáo vào tệp khán giả nào?
* **Nguyên tắc thiết kế Slide & Giọng nói:**
  * **Good Title:** Mỗi tiêu đề slide là một kết luận cụ thể kèm con số, không đặt tiêu đề chung chung kiểu *"Phân hệ 3 — Mô hình P04"*.
  * **Tránh *Slideument*:** Slide tối giản chữ, ưu tiên biểu đồ sạch chụp thẳng từ Web (đã lược bỏ hoàn toàn emoji) để người nghe nhìn vào hình và nghe người nói dẫn chuyện.
  * **Nói tự nhiên như trao đổi trực tiếp:** Tránh liệt kê máy móc kiểu *"thứ nhất, thứ hai, thứ ba"* liên tục; giải thích khái niệm ngắn gọn, có chỗ dừng lại tính nhẩm cùng người nghe, và trung thực với giới hạn của dữ liệu/mô hình.

### Bản Đồ Thời Gian (8 Slides Chính + 2 Slides Hậu Trường Cuối)

| Mốc thời gian | Thời lượng | Slide | Mạch truyện & Mắt xích chuyển tiếp | Phân hệ Web & Mảng lồng ghép |
| :---: | :---: | :---: | :--- | :--- |
| **00:00 – 01:30** | 1.5 phút | **Slide 1** | Mở đầu, 3 trụ cột hệ thống & phân công nhóm | Tổng quan `P01–P10` |
| **01:30 – 03:30** | 2.0 phút | **Slide 2** | **Hồi 1.1:** 9:00 sáng & thực tế phũ phàng của phòng vé (`66.6%` dưới hòa vốn thực) | **Phân hệ 4 (Tab 1)** — Lorenz Pareto (`P01–P03`) |
| **03:30 – 05:45** | 2.25 phút | **Slide 3** | **Hồi 1.2:** Trả lời CEO — Làm Sequel có an toàn? (`11/15` vũ trụ >5 phần giảm `5–8%/phần`, cú rơi Phần 5+) | **Phân hệ 4 (Tab 3)** — 20 Vũ trụ & FP-Growth (`P08`) |
| **05:45 – 08:00** | 2.25 phút | **Slide 4** | **Hồi 2.1:** Trả lời Đội sáng tạo — Kỹ xảo hay Kịch bản? (`Avatar` vs `The Matrix` & Nghịch lý Danh giá) | **Phân hệ 2** — Radar 5 trục, Tag & Oscar/CPI (`P05`, `P03`) |
| **08:00 – 10:30** | 2.5 phút | **Slide 5** | **Hồi 2.2 (Cao trào 1):** Trả lời CFO — Chạy mô phỏng `$150M` tháng 7/2026 (`$162.8M` vs `P10 = $34.8M`) | **Phân hệ 3** — Studio Simulator & TreeSHAP (`P04`) |
| **10:30 – 12:45** | 2.25 phút | **Slide 6** | **Hồi 2.3 (Cao trào 2):** 3 phép thử What-if — dự báo tháng 9 thấp hơn `$73.3M`, so sánh rủi ro P10 theo vốn và phối thể loại | **Phân hệ 3** — Độ nhạy Mùa, Vốn & Thể loại (`P04`) |
| **12:45 – 15:15** | 2.5 phút | **Slide 7** | **Hồi 2.4 (Cao trào 3):** Trả lời Marketing — Phim mới chưa ai xem, soi tệp khán giả từ `Inception` | **Phân hệ 1** — Hybrid RecSys `p07_full` & TreeSHAP (`P06–P09`) |
| **15:15 – 17:00** | 1.75 phút | **Slide 8** | **Hồi 3 (`CHANGE`):** 10:00 sáng — Ba quyết định chốt trên bàn họp Greenlight & Chào kết | Tổng hợp hành động từ 4 phân hệ |
| **Phụ lục cuối** | 1.75 phút | **Slide 9 (Cuối)** | **Hậu trường Kỹ thuật 1 (Dự phòng):** Vì sao dùng *Batch Snapshot* thay vì *Real-Time*? (`49.54M` dòng, `239` cổng Pandera, Right-Censoring & Drift) | `P01`, `P02` |
| **Phụ lục cuối** | 1.25 phút | **Slide 10 (Cuối)** | **Hậu trường Kỹ thuật 2 (Dự phòng):** Dữ liệu theo kỳ, suy luận 100% động (`~50ms`), tự nạp Snapshot mới không sửa code | `P03–P10` |

---

## Slide 1 (00:00 – 01:30 | 1.5 phút): Mở Đầu, Tổng Quan Công Việc & Phân Công Nhóm

### Chỉ dẫn thiết kế Slide
* **Tiêu đề chính:** *SOICT Cinema Intelligence & Decision Platform — Nền Tảng Trí Tuệ Dữ Liệu & Hỗ Trợ Ra Quyết Định Điện Ảnh*
* **Phụ đề:** Học phần Nhập môn Khoa học Dữ liệu (IT4930) — SOICT, Đại học Bách khoa Hà Nội
* **Bố cục 2 cột tối giản:**
  * **Cột trái (3 Trụ cột công việc):**
    1. *Dữ liệu & Quản trị (`P01–P02`):* Hợp nhất **6 nguồn thực tế** (`49.54M` bản ghi Bronze $\to$ `96.187` phim Gold), kiểm định `239` quy tắc Pandera và đóng gói Feature Store `29` đặc trưng.
    2. *Phân tích & Học máy (`P03–P09`):* Kiểm định quy luật phòng vé, dự báo doanh thu kèm biên bất định, khai phá `2M` nhãn cảm xúc, động học `20` vũ trụ và hệ gợi ý lai giải thích bằng TreeSHAP.
    3. *Nền tảng Web DSS (`P10`):* 4 phân hệ tích hợp chạy 100% Offline trên DuckDB In-Memory, hệ gợi ý phản hồi `~50ms`.
  * **Cột phải:** Bảng phân công 10 mảng (`P01` $\to$ `P10`) kèm họ tên từng thành viên.

### Lời thoại thuyết trình (Script)
> "Em xin kính chào Thầy Nguyễn Văn Sơn và các bạn. Hôm nay em xin thay mặt nhóm trình bày bài tập lớn môn Nhập môn Khoa học Dữ liệu với đề tài: **Nền tảng Trí tuệ Dữ liệu và Hỗ trợ Ra quyết định Điện ảnh — SOICT Cinema Platform**.
>
> Trên slide đầu tiên là tổng quan hệ thống và phân công công việc của nhóm. Ở phần thuyết trình, em xin phép không đi quá sâu vào chi tiết kỹ thuật hay phần trăm đóng góp. Những cái đó em sẽ giải đáp ở phần phản biện.
>
> Còn bây giờ, em mời Thầy và các bạn theo chân một người dùng thật, với một yêu cầu nghiệp vụ thật, xem anh ấy dùng hệ thống của nhóm như thế nào ạ."

---

## Slide 2 (01:30 – 03:30 | 2.0 phút): Hồi 1.1 — 9:00 Sáng Thứ Hai & Thực Tế Phũ Phàng Của Phòng Vé *(P01–P03 + Phân hệ 4, Tab 1)*

### Chỉ dẫn thiết kế Slide & Ảnh từ Web (`python -m streamlit run src/10_web_dashboard/app.py`)
* **Good Title:** *"66.6% phim không đạt hòa vốn thực, trong khi Top 10% gom 50.7% doanh thu (72.6% lợi nhuận) — Bơm thêm tiền không tự đẻ ra ROI"*
* **Ảnh giao diện Web cần chụp (hoặc dùng trực tiếp ảnh xuất sẵn trong `slides_figures/` đã nhúng vào `Slide_ThuyetTrinh_IT4930.tex`):**
  1. **Ảnh 2A (phải trên — `slides_figures/s2_top_grossing.png`):**
     * *Thao tác trên Web:* Sidebar chọn **`Phân Hệ 4: Bảng Vàng Điện Ảnh & Động Học Franchise`** $\to$ giữ mặc định Tab 1 **`Top Doanh Thu & Hoạt Hình`** $\to$ chụp biểu đồ cột ngang **Bảng Vàng Doanh Thu Phòng Vé Toàn Cầu Mọi Thời Đại** *(thấy rõ Top đầu chủ yếu là Franchise: `Avatar`, `Avengers: Endgame`, `Spider-Man`, `Avatar 2`, `Ne Zha 2`, `Star Wars`...)*.
  2. **Ảnh 2B (phải dưới — `slides_figures/s2_pareto_lorenz.png`):**
     * *Thao tác trên Web:* Cuộn xuống cuối Tab 1 $\to$ chụp biểu đồ **Quy Luật Lũy Thừa Pareto & Bất Đẳng Doanh Thu Phòng Vé (P03 EDA)** *(hiển thị đúng `Gini = 0.670`, `Top 10% chiếm 50.7%`, `Top 20% chiếm 70.5%`, `α = 3.60`, `n = 2,588`)*.
  3. **Bên trái (~40%, khối chữ/KPI trên Slide — không cần chụp):** Khối bối cảnh `9:00 sáng — Đề xuất $150M Sci-Fi chiếu Tháng 7`, 3 thẻ số lớn (`39.7%` lỗ trên giấy · `66.6%` dưới hòa vốn thực `2.5×` · `Vốn +3.56% vs Thu +1.60%/năm`) và 1 dòng neo đối chiếu `Gini 0.670` *(Mỹ `~0.40`, Nam Phi `~0.54`, Hollywood Economics `~0.80`)*.

### Lời thoại thuyết trình (Script)
> "Hãy đặt mình vào vị trí của **Robert** - Giám đốc đầu tư và chiến lược nội dung của một hãng phim. Đúng 1 tiếng nữa, Robert phải bước vào phòng họp Hội đồng Đầu tư để trả lời một đề xuất rất nặng đô: **có nên duyệt `$150 triệu USD` làm một bộ phim Khoa học Viễn tưởng kịch bản gốc, dự kiến ra rạp vào tháng 7 mùa Hè hay không?**
>
> Trước đây, cứ mỗi lần họp kiểu này là Robert rất vất vả. Muốn kiểm tra mặt bằng thị trường, anh phải tự mở rời rạc **nhiều nguồn khác nhau** — TMDB, IMDB, OMDB, MovieLens, .. phải tự nối dữ liệu về phim, bình luận, tài chính, ... — nên rất dễ xảy ra sai sót. Sáng nay thì khác: Rất nhiều bộ phim từ nhiều nguồn đã được gộp sạch vào một màn hình duy nhất, đã đạt chuẩn các kiểm định chất lượng.
>
> Việc đầu tiên Robert làm là mở **Phân hệ 4** để đối chiếu 'luật chơi thật' của ngành phim trước khi nghe đội sản xuất thuyết trình. Nhìn lên biểu đồ **Bảng Vàng doanh thu mọi thời đại ở góc trên bên phải (Ảnh 2A)** — *Avatar, Avengers: Endgame, Spider-Man: Brand New Day (2026), Avatar 2, Star Wars* — ai cũng dễ bị choáng ngợp bởi những bom tấn 2–3 tỷ đô. Nhưng với một chuyên gia như Robert, anh ấy hiểu đó chỉ là phần nổi của tảng băng.
>
> Khi cuộn xuống **đường cong Lorenz Pareto ngay bên dưới (Ảnh 2B)**, một sự thật cay đắng hiện ra: chỉ **Top 10% phim dẫn đầu đã ôm gọn hơn một nửa tổng doanh thu**, **Top 20% ôm `70.5%`**, nghĩa là 80% số phim phía dưới chỉ chia nhau chưa tới 30% chiếc bánh. Nói ngắn gọn, điện ảnh là cuộc chơi **'kẻ thắng ăn hết'**: một nhóm nhỏ bom tấn trên đỉnh ôm hơn nửa tiền bán vé và gánh tới gần 3/4 tổng tiền lãi toàn ngành để bù cho hàng loạt phim lỗ phía dưới. Chỉ số Gini nhóm đo được là `0.67`, Và `0.67` mới chỉ là mức 'nhẹ tay', còn các nhà nghiên cứu điện ảnh chuyên nghiệp ví dụ như Arthur De Vany khi dùng thêm dữ liệu của rất nhiều phim độc lập nhỏ, chỉ số Gini có thể lên tới **`0.8`** . Để dễ hình dung: hệ số Gini bất bình đẳng thu nhập của **Mỹ** chỉ khoảng **`0.4`**, ngay cả **Nam Phi** — quốc gia có khoảng cách giàu nghèo top đầu thế giới — cũng chỉ khoảng **`0.54`**.
>
> Đối chiếu doanh thu đó với ngân sách sản xuất ở **dải chỉ số P03**, thực tế rất phũ phàng: **gần `40%` phim (`39.7%`) lỗ ngay trên giấy** — tức doanh thu rạp còn không bù nổi tiền quay. Mà đó mới chỉ là lỗ trên giấy — ngoài đời còn phũ hơn nhiều. Thưa thầy và các bạn, ngành nào cũng có rủi ro nhưng ngành điện ảnh đặc biệt nổi bật về sự rủi ro cực đoan của nó. Đây là cái ngành mà chi phí quảng cáo chiếm từ 50% - 100% tổng kinh phí làm phim và nhiều yếu tố nữa. Thành ra theo ước tính của chuyên gia, muốn có lãi thật tại rạp, phim phải thu về khoảng **2.5 lần** vốn sản xuất. Áp đúng ngưỡng này vào dữ liệu, con số phim lỗ vọt lên 2/3. Đáng lo hơn, tiền làm phim tăng thực **`+3.56%` mỗi năm**, nhanh hơn gấp đôi tốc độ tăng doanh thu thực (`+1.60%/năm`). Thực tế hiện nay còn tệ hơn: từ cuộc đua kỹ xảo CGI, cú sốc sau Covid cho đến gần đây là đợt đình công Hollywood 2023 — **cuộc chiến quy mô lớn đầu tiên trên thế giới về AI tạo sinh**, khi biên kịch và diễn viên họ đình công vì mấy hãng phim không trả tiền cho người nữa mà cho AI làm. **Tức là sao, đổ thêm tiền không tự biến phim thành bom tấn**.
>
> Quay lại nhìn kỹ **Ảnh 2A** ở phía trên, Robert thấy ngay một điểm chung rất rõ giữa những cái tên sống sót ở đỉnh bảng: **6 trên 7 bộ phim dẫn đầu đều là phim chuỗi (Franchise)**. Và Robert biết chắc 10 giờ vào họp, câu đầu tiên **CEO** sẽ hỏi là: *'Làm phim gốc mới rủi ro thua lỗ 2/3 thế kia, sao mình không đầu tư làm phần tiếp theo của một Franchise sẵn có cho chắc ăn?'*."

---

## Slide 3 (03:30 – 05:45 | 2.25 phút): Hồi 1.2 — Trả Lời CEO: Làm Phần Tiếp Theo Có Thực Sự An Toàn? *(P08 + Phân hệ 4, Tab 3)*

### Chỉ dẫn thiết kế Slide & Ảnh từ Web
* **Good Title:** *"Phim Franchise có doanh thu trung vị gấp 12 lần phim độc lập (`$536M` vs `$44M`), nhưng 11/15 vũ trụ (>5 phần) giảm 5–8%/phần và Phần 5+ tụt 31.9%"*
* **Ảnh giao diện Web cần chụp (hoặc dùng trực tiếp ảnh xuất sẵn trong `slides_figures/`):**
  1. **Ảnh 3A (trái — `slides_figures/s3_franchise_bubbles.png`):**
     * *Thao tác trên Web:* Giữ nguyên **`Phân Hệ 4`** $\to$ bấm sang Tab 3 **`20 Vũ Trụ Điện Ảnh & Mệt Mỏi Thương Hiệu`** $\to$ chụp biểu đồ bong bóng **Mạng Lưới 20 Vũ Trụ Điện Ảnh Lớn Nhất (P08 Real Gross & Regime)** *(nổi bật `MCU $44.2B / 38 phim`, `007 James Bond 25 phim`, `Star Wars` tụt về `33%` đỉnh, `DC` — *The Flash* `$200M → $271M`, và chấm vàng tách biệt `Avatar $8.6B / 3 phim = $2.87B/phim`)*.
  2. **Ảnh 3B (phải — `slides_figures/s3_sequel_decay.png`):**
     * *Thao tác trên Web:* Cuộn ngay xuống dưới trong Tab 3 $\to$ chụp biểu đồ **Động Học Mệt Mỏi Thương Hiệu (P08 Sequel Trajectories)** *(đường đỏ doanh thu thực TB: Phần 1 `$1.35B` $\to$ Phần 4 `$1.32B` $\to$ Phần 5+ tụt về `$919.1M`, giảm `-31.9%`)*.
  3. **Chú thích nhỏ ở đáy slide (lấy số từ bảng `Top Luật Kết Hợp Xem Kèm Phim` ngay dưới Ảnh 3B trên Tab 3):** `22.215` luật FP-Growth (`198.357` giỏ, `Lift_max = 8.01`, `Zhang = 0.625`).

### Lời thoại thuyết trình (Script)
> "Để trả lời câu hỏi của CEO, Robert mở **Tab 3 của Phân hệ 4**, nơi gom dữ liệu của **20 vũ trụ điện ảnh lớn nhất** với `217` bộ phim và tổng doanh thu thực hơn **`241 tỷ USD`**.
>
> Nhìn qua thì đúng là CEO có lý. Nếu so mặt bằng chung, doanh thu thực trung vị của phim thuộc Franchise đạt **`536 triệu USD`**, gấp hơn **12 lần** phim độc lập (`44 triệu USD`).
>
> Tuy nhiên, khi Robert soi kỹ lại, sự thật không đơn giản như vậy:
> - Trong **15 vũ trụ dài hơi (>5 phần)**, có tới **11 vũ trụ có độ dốc doanh thu thực âm** — trung bình mỗi phần sau giảm khoảng **5–8%** doanh thu thực, và **14/15 vũ trụ** có phần gần nhất tụt thấp hơn đỉnh (trung vị chỉ còn **34% đỉnh**). Rõ nhất là **vũ trụ DC** (*Superman, Batman*): hãng liên tục bỏ dở mạch chuyện cũ để vẽ ra cái mới — thế là khán giả càng ngày càng thêm ức chế. Điển hình là bom tấn *The Flash*: vốn hơn `$200 triệu` — theo luật `2.5×` lúc nãy phải thu **`$500 triệu`** mới hòa vốn — nhưng cuối cùng chỉ thu được `$271 triệu`, lỗ nặng. Còn **Star Wars** lại gặp bài học ngược lại — **Hãng ra phim quá dồn dập khiến khán giả bị 'ngán'**, theo đúng từ ngữ chuyên ngành điện ảnh là vắt sữa quá đà: đang từ đỉnh cao hơn `$2 tỷ`, hãng tung liên tiếp 4 phần rạp chỉ trong chưa đầy 3 năm. Kết quả là người xem bão hòa, doanh thu các phần sau **tụt xuống chỉ còn `33%` so với đỉnh**, buộc hãng phải tạm ngừng làm phim rạp suốt nhiều năm.
> - Chuyển mắt sang biểu đồ đường màu đỏ ở bên phải: từ **Phần 1 đến Phần 4**, doanh thu thực trung bình mỗi phim còn giữ được quanh mốc **`$1.23 tỷ – $1.35 tỷ`**. Nhưng hễ cố kéo dài sang **Phần 5 trở đi**, con số này tụt thẳng xuống **`$919.1 triệu`** — tức bay mất gần **32%** sức hút!
> - Còn số ít cái tên trụ vững như **Marvel** (`38` phim, `$44.2 tỷ`) hay **007 James Bond** (`25` phim suốt 60 năm) không phải vì họ kể đi kể lại một câu chuyện, họ luôn **khép lại trọn vẹn một kỷ nguyên rồi mới 'thay máu' có lộ trình** sang thế hệ diễn viên và tuyến truyện mới.
>
> Tới đây Robert có đủ bằng chứng để nói với CEO: cố kéo dài một thương hiệu mà không có đột phá thì rủi ro chẳng kém gì phim mới. Nhưng ngay lúc đang nhìn bản đồ bong bóng bên trái, mắt Robert dừng lại ở một chấm vàng tách hẳn lên góc trên cùng: **`Avatar`** — mới làm vỏn vẹn **3 phần**, mà tổng doanh thu đã đạt **`$8.6 tỷ`** (vượt cả *Batman* 13 phim), còn trung bình mỗi phim thu tới **`$2.87 tỷ USD`** — gấp gần 2.5 lần một phim Marvel! Tại sao *Avatar* thắng lớn như vậy? Vì họ đi ngược hoàn toàn với *Star Wars*: **chờ hẳn 13 năm** ra phim để khán giả thấy hiếm, rồi bán đúng thứ mà màn hình điện thoại ở nhà không thể có — **trải nghiệm kỹ xảo hình ảnh 3D và IMAX** với giá vé cao hơn hẳn bình thường.
>
> Nhìn trường hợp của Avatar, Robert nhớ ngay đến cuộc tranh cãi đang chia hai phe trong **Đội sáng tạo** trước buổi họp: một bên bảo *'Thấy Avatar chưa, cứ làm Sci-Fi kỹ xảo choáng ngợp là thắng, kịch bản đơn giản cũng được'*; bên kia lại đòi cắt bớt tiền kỹ xảo để dồn cho kịch bản sâu sắc hơn. Để có bằng chứng phân xử dứt điểm cho cả hai phe lúc 10 giờ, Robert bấm sang **Phân hệ 2**."

---

## Slide 4 (05:45 – 08:00 | 2.25 phút): Hồi 2.1 — Trả Lời Đội Sáng Tạo: Khán Giả Ra Rạp Vì Kỹ Xảo Hay Kịch Bản? *(P05 + P03 + Phân hệ 2)*

### Chỉ dẫn thiết kế Slide & Ảnh từ Web
* **Good Title:** *"Điểm phê bình Metascore gần như không kéo doanh thu ($\rho = 0.05$): `Avatar` thắng nhờ Kỹ xảo (`84%`) dù bị chê 'dễ đoán' (`74%`), nhưng `The Matrix` chứng minh cân bằng được cả hai và thu gấp `7.4×` vốn"*
* **Ảnh giao diện Web cần chụp (hoặc dùng trực tiếp ảnh xuất sẵn trong `slides_figures/`):**
  1. **Ảnh 4A (trái — `slides_figures/s4_radar_avatar.png`):**
     * *Thao tác trên Web:* Sidebar chọn **`Phân Hệ 2: Ngữ Nghĩa Thẻ & Nghịch Lý Danh Giá`** $\to$ bấm nút nhanh **`Avatar (2009) [Kỹ xảo vs Kịch bản]`** $\to$ chụp **Biểu đồ Radar 5 trục** ở bên trái *(đọc thêm chỉ số từ dải Metric & mục `Đám Mây Nhãn Ngữ Nghĩa Cộng Đồng` phía dưới để đưa vào khung tóm tắt dưới ảnh: `Kỹ xảo 84.0% vs Kịch bản 62.9%`, `beautiful scenery 88%`, `visually stunning 86%` vs `predictable 74%`, `IMDb 7.9`, `Metascore 83/100`, `CPI 99`)*.
  2. **Ảnh 4B (phải — `slides_figures/s4_radar_matrix.png`):**
     * *Thao tác trên Web:* Giữ nguyên **`Phân Hệ 2`** $\to$ gõ **`The Matrix (1999)`** vào ô tìm kiếm $\to$ chụp **Biểu đồ Radar 5 trục** ở bên trái *(kèm khung tóm tắt bên dưới: `Kỹ xảo 83.5% & Kịch bản 77.3%`, `Giải trí 77.3%`, `virtual reality 86%`, `thought-provoking 83%`, `philosophy 81%`, `artificial intelligence 76%`, `IMDb 8.7`, `Metascore 73/100`, `4` giải Oscar / `46` giải, `CPI 97.3`, vốn `$63M` $\to$ thu `$464M` = `7.4×`; tùy chọn chèn GIF 3–5 giây cảnh né đạn Bullet Time khi nói)*.
  3. **Dải đối chứng ở đáy slide (không cần chụp):** *Transformers: Age of Extinction* (`Metascore 32/100`, thu `$1.10B`) & *Venom* (`35/100`, `$856M`) | Kiểm định toàn thị trường `P03`: $\rho(\text{Metascore}, \text{Gross}) = 0.05$ (`p = 0.62`), phim đoạt Oscar trung vị `$155M` (chưa bằng nửa mốc hòa vốn `$375M`).

### Lời thoại thuyết trình (Script)
> "Mở **Phân hệ 2**, hệ thống tổng hợp cảm nhận của khán giả từ **2 triệu nhãn nhận xét cộng đồng trên MovieLens** và đối chiếu với lịch sử giải thưởng Oscar. Robert bấm ngay vào **`Avatar (2009)`** ở ảnh bên trái.
>
> Nhìn Radar chart 5 trục của `Avatar`, câu chuyện lệch pha hiện ra rất rõ: trục **Kỹ xảo & Hình ảnh** vọt lên tới **`84.0%`**, nhưng trục **Kịch bản & Chiều sâu** lại tụt xuống chỉ còn **`62.9%`** — chênh nhau rất nhiều. Liếc xuống đám mây từ khóa cộng đồng phía dưới, khán giả khen tới tấp `beautiful scenery` (`88%`), `visually stunning` (`86%`), nhưng ngay bên cạnh lại lòi ra một nhãn đỏ rất thẳng thắn: **`predictable` — dễ đoán (`74%`)**. Điều này phản ánh đúng thực tế ngoài đời: giới phê bình khen kỹ xảo *Avatar* đi trước thời đại, nhưng chê kịch bản đi đúng mô-típ cũ — **xem 20 phút đầu là đoán được cái kết**. Vậy mà nhờ trải nghiệm hình ảnh quá choáng ngợp, `Avatar` vẫn được chấm tới **Metascore `83/100`**, gom **`96` giải thưởng** (trong đó có `3` tượng vàng Oscar đều thuộc mảng kỹ thuật, chỉ số uy tín giải thưởng đạt **`99/100`**) và lập kỷ lục doanh thu **`$2.92 tỷ`**.
>
> Tiện thể, ở đây nhóm thấy một quy luật nghe tưởng ngược đời gọi là **Nghịch lý Danh giá**: điểm phê bình hàn lâm **Metascore gần như không tương quan gì với doanh thu ($\rho = 0.05$)**. Ngay trong dữ liệu của nhóm, ***Transformers: Age of Extinction*** bị giới phê bình chấm vỏn vẹn **`32/100`** nhưng vẫn thu tới **`$1.1 tỷ USD`** (hay ***Venom*** chỉ `35/100` vẫn thu `$856 triệu`); ngược lại, ngay cả những bộ phim đạt đỉnh cao chất lượng như **phim đoạt giải Oscar** thì doanh thu thực trung vị cũng chỉ quanh **`$155 triệu`**. Đặt cạnh dự án vốn `$150 triệu` của Robert (cần **`$375 triệu`** mới hòa vốn rạp), dữ liệu chứng minh **chỉ trông chờ vào kịch bản sâu hay lời khen của giới phê bình thôi là không đủ kéo doanh thu lên để gánh một bom tấn trăm triệu đô**.
>
> Nhưng *Transformers* hay *Venom* bị chê vẫn bán được vé là nhờ có sẵn thương hiệu cũ kéo fan, còn *Avatar* là ngoại lệ hiếm có nhờ cú nổ công nghệ 3D của James Cameron. Dự án của Robert là **kịch bản gốc mới tinh** — không có thương hiệu sẵn chống lưng. Vì vậy Robert tìm một **hình mẫu Sci-Fi kịch bản gốc đúng nghĩa**, xem họ giải bài toán vừa bán được vé vừa giữ chân khán giả thế nào — anh gõ ngay **`The Matrix (1999)`** trên cùng màn hình. Kết quả ở ảnh bên phải cho thấy sự cân bằng gần như hoàn hảo: **Kỹ xảo đạt `83.5%`** (ngang ngửa *Avatar*), mà **Kịch bản vẫn đạt tới `77.3%`** (hơn *Avatar* hơn `14` điểm), **Tính giải trí cũng giữ vững `77.3%`**! Cộng đồng gắn cho phim loạt nhãn đầy chiều sâu như `virtual reality` (`86%`), `thought-provoking` (`83%`), `artificial intelligence` (`76%`) — hoàn toàn ngược so với `predictable` như `Avatar`. Vốn **`$63 triệu`** nhưng thu tới **`$464 triệu USD`** — **gấp `7.4` lần vốn**, lãi cực đậm! Điều khiến *The Matrix* trở thành huyền thoại suốt hơn 25 năm là vì hàm lượng triết học tương đối tạo nên ý tưởng kịch bản ám ảnh: **thế giới ta đang sống là thế giới thật hay chỉ là một phần mềm mô phỏng?**. Từ đó dẫn tới lựa chọn biểu tượng giữa **'viên thuốc xanh'** sống yên trong ảo giác hay **'viên thuốc đỏ'** đối mặt với sự thật. Từ đó giúp Khán giả vừa đã mắt ngoài rạp, vừa bàn tán suốt nhiều năm.
>
> Đến lúc này, Robert đã có câu trả lời dứt khoát cho đội sáng tạo: **dự án Sci-Fi mới sẽ lấy sự cân bằng của `The Matrix` làm tiêu chuẩn**.
>
> Xong CEO và Đội sáng tạo rồi. Đồng hồ điểm **9:30 sáng**. Giờ đến người khó tính nhất phòng họp — **Giám đốc Tài chính (CFO)**, người luôn chọn **'viên thuốc đỏ'** để nhìn thẳng vào con số thực tế. Ông ấy không quan tâm gì cả; chỉ hỏi đúng một câu: *'Rót `$150 triệu USD` thì thu được bao nhiêu, xác suất lỗ thế nào?'* Robert mở **Phân hệ 3**."

---

## Slide 5 (08:00 – 10:30 | 2.5 phút): Hồi 2.2 (Cao Trào 1) — Trả Lời CFO: Doanh Thu Kỳ Vọng `$162.8M` (`+8.5%`) Nhưng Đừng Quên Mốc Xấu `P10` *(P04 + Phân hệ 3)*

### Chỉ dẫn thiết kế Slide & Ảnh từ Web
* **Good Title:** *"Mô phỏng `Sci-Fi $150M · Tháng 7/2026`: Dự báo `$162.8M` (`ROI +8.5%`), nhưng mốc xấu `P10` tụt về `$34.8M` và xác suất bom tấn chỉ `13.6%`"*
* **Ảnh giao diện Web cần chụp (hoặc dùng trực tiếp ảnh xuất sẵn trong `slides_figures/`):**
  * *Thao tác trên Web:* Sidebar chọn **`Phân Hệ 3: Dự Báo Phòng Vé & Studio Simulator`** $\to$ chọn radio **`Nhập phim / kịch bản mới`** $\to$ bấm nút preset **`Khoa học viễn tưởng · $150M · tháng 7`** *(năm mặc định **`2026`**)* $\to$ cuộn xuống bấm **`Dự đoán bằng model P04`**.
  1. **Hàng trên (4 thẻ KPI vẽ trực tiếp trên Slide, hoặc chụp dải 4 thẻ Metric từ Web):** `Doanh thu dự báo: $162.8M`, `ROI dự báo: +8.5%`, `P(Thu ≥ Vốn SX): 65.7%`, `Biên rủi ro P10–P90: $34.8M – $278.1M`.
  2. **Ảnh 5A (dưới trái — `slides_figures/s5_p04_gauge.png`):** Chụp **Đồng hồ đo xác suất bom tấn (`13.6%`)** ở cột trái.
  3. **Ảnh 5B (dưới phải — `slides_figures/s5_p04_waterfall.png`):** Chụp **Biểu đồ TreeSHAP Waterfall** ngay bên dưới *(thấy rõ `Mùa phát hành (chu kỳ tháng cos): +0.264` là **thanh xanh duy nhất** kéo lên, còn `Quy mô ngân sách (log): -0.150` cùng **4 thanh thể loại màu đỏ** kéo phần dư xuống)*.

### Lời thoại thuyết trình (Script)
> "Mở **Phân hệ 3 — Bộ Mô Phỏng Phòng Vé Studio**, Robert chọn chế độ nhập kịch bản mới và điền đúng thông số trên tờ trình: thể loại **Khoa học Viễn tưởng**, ngân sách **`$150 triệu USD`**, phát hành **tháng 7**. Vì đây là dự án mới, chưa chốt danh sách diễn viên hay đạo diễn đầy đủ, mô hình tự động chuyển sang cấu hình chuyên xử lý đầu vào thiếu để không bị nhiễu.
>
> Bấm chạy dự đoán, bốn con số lớn hiện ra ở hàng trên:
> - **Doanh thu dự báo là `$162.8 triệu USD`**, tương ứng **ROI dự báo `+8.5%`** và **xác suất doanh thu vượt ngân sách sản xuất đạt `65.7%`**.
> - ROI này **chưa tính tiền chia cho rạp và quảng cáo**, nên doanh thu vượt ngân sách sản xuất chưa chứng minh phim có lợi nhuận ròng.
> - Mô hình ước tính xác suất đạt ngưỡng bom tấn (`ROI ≥ 2.5`, tức doanh thu ít nhất 3,5 lần ngân sách) là `13.6%`. Biên dưới dự báo P10 là `$34.8M`; nếu doanh thu bằng đúng mức này, chênh lệch so với ngân sách sản xuất là `-$115.2M`. Khoảng P10–P90 chỉ có độ phủ thực nghiệm, không bảo đảm chính xác cho phim mới.
>
> Robert tiếp tục nhìn xuống **biểu đồ thác nước TreeSHAP** để hiểu tại sao mô hình lại ra mức dự báo này. Hai tín hiệu bật lên rõ nhất ngay đầu biểu đồ:
> - **Cửa sổ phát hành tháng 7 (`release_month_cos: +0.264`)** là yếu tố đóng góp dương mạnh nhất và duy nhất trên toàn biểu đồ, kéo kỳ vọng doanh thu đi lên (tương đương cộng thêm khoảng `30%`). Điều này hoàn toàn hợp lý với thực tế Hollywood: tháng 7 là cao điểm vàng của mùa phim Hè khi học sinh, sinh viên nghỉ hè toàn cầu kết hợp kỳ nghỉ Quốc khánh Mỹ 4/7, giúp lượng khách ra rạp đạt đỉnh trong năm.
> - Ngược lại, chính **quy mô ngân sách lớn (`budget_log1p: -0.150`)** cùng **4 thanh thể loại màu đỏ phía dưới** (do phim chỉ nhập đơn lẻ 1 thể loại *Sci-Fi*, chưa có những thể loại khán giả đại chúng thích như hành động, phiêu lưu, hài hước) đang kéo phần dư của cây quyết định đi xuống mạnh nhất.
>
> Chính cấu trúc xanh – đỏ trên biểu đồ TreeSHAP này lập tức gợi cho Robert **ba câu hỏi 'What-if' cực kỳ thực tế** để chuẩn bị trước khi CFO hỏi vặn: *Một là, nếu mất trụ đỡ tháng 7 mà dời sang tháng 9 thì thiệt bao nhiêu? Hai là, nếu ngân sách quá to đang kéo hiệu suất xuống, vậy hạ vốn về `$120M` hay `$100M` thì chuyện gì xảy ra? Và ba là, nếu không làm Sci-Fi đơn điệu mà phối thêm yếu tố Hành động – Phiêu lưu để xóa vùng đỏ thể loại thì doanh thu đổi ra sao?*"

---

## Slide 6 (10:30 – 12:45 | 2.25 phút): Hồi 2.3 — Ba phép thử What-if: so sánh dự báo theo tháng, ngân sách và thể loại *(P04 + Phân hệ 3)*

**Cách đọc:** Các số dưới đây là đầu ra của mô hình cho các kịch bản giả định, không phải tác động nhân quả, khoản lỗ chắc chắn hay bằng chứng để đưa ra quyết định đầu tư. P10 là phân vị dự báo, không phải mức lỗ tối đa. Kết quả cần chạy lại với cùng phiên bản gói và đầu vào trước khi demo.

### Chỉ dẫn thiết kế Slide & Ảnh từ Web
* **Good Title:** *"What-if: dự báo tháng 9 thấp hơn `$73.3M`; so sánh ngân sách và phối thể loại"*
* **Ảnh giao diện Web cần chụp (hoặc dùng trực tiếp ảnh xuất sẵn trong `slides_figures/`):**
  1. **Ảnh 6A (trái, ~50% — `slides_figures/s6_p04_budget_curve.png`):**
     * *Thao tác trên Web:* Giữ nguyên kết quả dự đoán `Sci-Fi $150M · tháng 7 · năm 2026` ở **`Phân Hệ 3`** $\to$ chụp **Đường cong Độ nhạy Ngân sách – ROI** nằm ở cột bên phải *(chỉ rõ khi bơm thêm `$50M` từ `$100M` lên `$150M`, ROI không cải thiện — nhích giảm `+10.9% → +8.5%` — trong khi mốc xấu P10 đứng im quanh `$32.7M–$34.8M`)*.
  2. **Bên phải (~48%), 2 bảng đối chiếu trực tiếp trên Slide (lấy số từ việc đổi `Tháng phát hành` sang `9`, đổi `Ngân sách` sang `$120M`/`$100M`, thêm thể loại `Action, Adventure` và bấm preset `Kinh dị · $15M · tháng 10` ở năm `2026`):**
     * *Bảng 1 — Đổi tháng chiếu (`Sci-Fi $150M · 2026`):* **Tháng 7:** `$162.8M` (`ROI +8.5%`, `P(BB) 13.6%`) so với **tháng 9:** `$89.5M` (dự báo thấp hơn `$73.3M`, `ROI -40.3%`, `P(BB) 6.6%`).
     * *Bảng 2 — So sánh mức vốn, phối thể loại & Danh mục Blumhouse (`2026`):* `Sci-Fi $150M (T7)` (`$162.8M`, `ROI +8.5%`, **lỗ P10 `-$115.2M`**) vs. `Sci-Fi $120M (T7)` (`$130.2M`, **`ROI +8.5%`**, **lỗ P10 `-$87.3M`** — cắt `$27.9M`) | `Sci-Fi $100M (T7)` (`$110.9M`, **`ROI +10.9%`**) | `Kinh dị $15M (T10)` (`$29.4M`, **`ROI +96.3%`**, `P(vượt vốn) 84.2%`, `P(BB) 18.1%`) | `Sci-Fi + Action + Adventure $150M (T7)` (**`$394.3M`**, **`ROI +162.8%`**, `P(BB) 31.3%`).

### Lời thoại thuyết trình (Script)
> "Ngay trên màn hình Phân hệ 3, Robert chạy ba phép thử chỉ mất chưa tới một phút — và kết quả thực sự làm thay đổi hoàn toàn phương án trình lên CFO.
>
> **Phép thử thứ nhất là đổi tháng phát hành**, giữ nguyên mọi thông số `Sci-Fi $150M` năm `2026`. Nhìn bảng trên bên phải:
> - Nếu ra rạp **tháng 7**, doanh thu dự báo là **`$162.8M`**, ROI **`+8.5%`**.
> - Khi thay tháng chiếu sang **tháng 9** và giữ các đầu vào khác, mô hình dự báo **`$89.5M`**, thấp hơn kịch bản tháng 7 **`$73.3M`**; ROI dự báo là **`-40.3%`** và xác suất bom tấn **`6.6%`**. Đây là chênh lệch giữa hai đầu ra của mô hình, không chứng minh thay lịch sẽ gây ra mức chênh lệch đó ngoài thực tế.
>
> **Phép thử thứ hai** giữ nguyên metadata và tháng chiếu, chỉ thay đổi ngân sách. Trong các kịch bản mô hình, ROI dự báo chuyển từ `+10.9%` tại `$100M` sang `+8.5%` tại `$150M`, còn P10 nằm quanh `$32.7M–$34.8M`. Đường cong cho thấy phản ứng của mô hình theo đầu vào, không chứng minh lợi suất biên hay số lượng khán giả thực tế.
>
> Thử làm một phép tính nhẩm rất đơn giản cùng CFO:
> - Với ngân sách `$150M`, lấy doanh thu bằng P10 `$34.8M` thì doanh thu trừ ngân sách sản xuất là `-$115.2M`.
> - Với kịch bản `$120M`, chênh lệch tương ứng tại P10 là `-$87.3M`, khác `$27.9M` so với kịch bản trên. Đây không phải mức lỗ tối đa và chưa tính các chi phí khác.
> - Preset kinh dị `$15M` cho doanh thu dự báo `$29.4M` và ROI dự báo `+96.3%`; hai kịch bản chỉ hỗ trợ so sánh, chưa đủ để quyết định phân bổ vốn.
>
> **Phép thử thứ ba:** Giữ `$150M` và tháng 7, rồi thêm `Action + Adventure` vào đầu vào; mô hình đưa ra dự báo `$394.3M`, ROI `+162.8%` và xác suất bom tấn `31.3%`. Không thể suy ra rằng thêm thể loại sẽ làm doanh thu thực tế tăng tương ứng.
>
> Sau khi ghi lại các kịch bản để nhóm sản xuất xem xét, Robert quay sang câu hỏi của **Trưởng phòng Marketing**: với kịch bản gốc mới, khi ra rạp và lên nền tảng số thì nhắm quảng cáo vào ai?

---

## Slide 7 (12:45 – 15:15 | 2.5 phút): Hồi 2.4 (Cao Trào 3) — Trả Lời Marketing: Bản Đồ Khán Giả Từ `Inception` & Cú Lọt Top Bất Ngờ Của `Catch Me If You Can` *(P06–P09 + Phân hệ 1)*

### Chỉ dẫn thiết kế Slide & Ảnh từ Web
* **Good Title:** *"Không còn gợi ý 'hộp đen': Từ `Inception`, hệ thống tìm ra tệp khán giả giao thoa trong `~52ms` và bóc tách 6 nhóm lý do bằng TreeSHAP"*
* **Ảnh giao diện Web cần chụp (hoặc dùng trực tiếp ảnh xuất sẵn trong `slides_figures/`):**
  * *Thao tác trên Web:* Sidebar chọn **`Phân Hệ 1: Khám Phá & Gợi Ý Phim (TreeSHAP XAI)`** $\to$ bấm nút nhanh **`Inception (2010)`** *(xác nhận dòng caption ghi `P09 Two-Stage Hybrid GBDT + TreeSHAP (p07_full)` và Top-5 gồm `#1 The Dark Knight`, `#2 Total Recall`, `#3 Déjà Vu`, `#4 Interstellar`, `#5 Catch Me If You Can`)*.
  1. **Hàng trên (Dải tóm tắt Top-5 trên Slide, hoặc chụp hàng 5 thẻ Poster SVG từ Web):** Liệt kê Top-5 phim gợi ý kèm điểm dự báo *(nêu gọn neo ACM Netflix: `~80%` giờ xem & `>$1B/năm`)*.
  2. **Ảnh 7A (dưới trái — `slides_figures/s7_p09_waterfall_dk.png`):** Giữ mặc định `#1 The Dark Knight` $\to$ chụp **Biểu đồ Thác nước TreeSHAP** *(bố cục full-width mới: `31.0%` Nolan/Thể loại, `26.2%` Cốt truyện, `25.0%` Xem kèm, `14.2%` SVD)* .
  3. **Ảnh 7B (dưới phải — `slides_figures/s7_p09_groups_cmiyc.png`):** Bấm nút **`Xem XAI #5`** dưới thẻ `Catch Me If You Can` $\to$ chụp **Biểu đồ 6 nhóm lý do** *(bố cục full-width mới: **`75.8%` Cốt truyện & Ngữ nghĩa SBERT** + **`17.4%` Khán giả Tương đồng Funk-SVD**, trong khi `Đạo diễn/Thể loại = 0%` — kèm hộp chốt: TreeSHAP tách rạch ròi lực kéo **Nội dung** khỏi **Hào quang Nolan/DiCaprio**)*.

### Lời thoại thuyết trình (Script)
> "Bước sang **Phân hệ 1**, Robert giải bài toán cuối cùng cho đội Marketing. Trong kỷ nguyên streaming ngày nay, bài toán này sống còn không kém gì doanh thu rạp: theo công bố của chính Netflix trên tạp chí khoa học ACM, **khoảng `80%` giờ xem trên nền tảng đến từ hệ thống gợi ý** chứ không phải do người dùng tự gõ tìm kiếm, tạo ra giá trị giữ chân khách hàng ước tính **hơn `$1 tỷ USD` mỗi năm**. Nhưng vì bộ phim mới của Robert chưa có lịch sử đánh giá, Robert chọn một phim tham chiếu cùng phân khúc Sci-Fi hành động `$160M` chiếu tháng 7 là **`Inception (2010)`** làm phim mồi thả vào hệ thống.
>
> Chỉ trong khoảng **`52 mili-giây`**, hệ gợi ý lai hai giai đoạn trả về **Top 5 bộ phim có tệp khán giả giao thoa sát nhất**: `#1 The Dark Knight`, `#2 Total Recall`, `#3 Déjà Vu`, `#4 Interstellar` và `#5 Catch Me If You Can`.
>
> Ở đây có một chi tiết cực kỳ thú vị: bốn phim đầu đều có màu sắc hành động hoặc khoa học viễn tưởng nên dễ hiểu. **Nhưng tại sao `#5 Catch Me If You Can` — một phim hình sự pha hài, không hề dính dáng gì tới Sci-Fi — lại lọt vào Top 5 của `Inception`?**
>
> Nếu hệ thống chỉ lọc theo nhãn thể loại cứng hay so khớp từ khóa bề mặt thì không bao giờ tìm ra được mối liên kết này. Câu trả lời nằm ngay trong **biểu đồ TreeSHAP ở nửa dưới màn hình**:
> - Hệ gợi ý của nhóm kết hợp đồng thời nhiều nguồn tín hiệu — nói một cách dễ hiểu, hệ thống cùng lúc hỏi 4 'chuyên gia': một người đọc hiểu nội dung và nhãn cộng đồng, một người soi gu chấm điểm của khán giả, một người soi thói quen xem kèm theo luật kết hợp, và một người rà đạo diễn, thể loại — rồi nhờ **mô hình GBDT** làm trọng tài tổng hợp kèm bước **đa dạng hóa MMR** để chọn ra Top 5.
> - Nhờ **TreeSHAP**, mọi con số đều được bóc tách minh bạch. Với **`#1 The Dark Knight`**, `31.0%` điểm đến từ cùng đạo diễn Christopher Nolan và nhóm thể loại, `26.2%` từ phong cách tự sự, `25.0%` từ lịch sử khán giả hay xem kèm hai phim này với nhau, và `14.2%` từ lọc cộng tác SVD.
> - Còn riêng **`#5 Catch Me If You Can`**, dù cột `Đạo diễn/Thể loại` bằng **`0%`**, nhìn vào biểu đồ 6 nhóm sẽ thấy ngay hai lực kéo chủ lực: thứ nhất là **`75.8%` từ ngữ nghĩa cốt truyện của Sentence-BERT (P06)** — tuy một bên là siêu đạo chích trong giấc mơ còn một bên là chuyên gia lừa đảo tài chính, mô hình ngôn ngữ sâu vẫn bắt được cùng mô-típ **'siêu lừa đảo thiên tài trong cuộc rượt đuổi mèo vờn chuột'**; và thứ hai là **`17.4%` từ lọc cộng tác Funk-SVD (P07)** trên 32 triệu đánh giá — hàng trăm nghìn khán giả thích `Inception` cũng chấm rất cao phim này nhờ **tệp fan chung của nam chính Leonardo DiCaprio** và gu phim đấu trí!
>
> Và đây chính là bài học thực tế nhất mà **TreeSHAP** mang lại cho đội Marketing: phim mới của Robert  **không thể có có Christopher Nolan**, nên nếu chỉ nhìn Top 5 rồi chạy quảng cáo mù vào tệp fan của *The Dark Knight* thì rất dễ đốt tiền oan. Nhờ TreeSHAP tách rạch ròi các yếu tố, đội Marketing biết ngay: **nhóm khán giả tương đồng vì cốt truyện** (như fan của *Catch Me If You Can*) chính là **tệp mục tiêu ưu tiên để dồn ngân sách quảng cáo**, vì họ thích đúng chất phim đấu trí mèo vờn chuột; còn **phần sức hút đến từ tên tuổi đạo diễn hay ngôi sao** thì **không nên mặc định chạy quảng cáo theo**, mà chuyển cho đội sản xuất cân nhắc ở khâu **chọn casting** để chọn đạo diễn có chất tương đồng với Nolan nếu muốn kéo thêm fan hâm mộ của đạo diễn này."

---

## Slide 8 (15:15 – 17:00 | 1.75 phút): Hồi 3 (`CHANGE`) — 10:00 Sáng: Ba Quyết Định Chốt Trong Phòng Họp Greenlight

### Chỉ dẫn thiết kế Slide (Không dùng ảnh chụp — 3 Thẻ Hành Động Rõ Ràng)
* **Good Title:** *"10:00 sáng: Không duyệt phim theo cảm tính — Ba quyết định cụ thể cắt ngay `$27.9M` rủi ro lỗ P10 mà vẫn giữ trọn hiệu suất vốn"*
* **Bố cục 3 cột song song (*Call to Action*), mỗi cột neo bằng số liệu vừa phân tích:**
  1. **Với CFO — Thu gọn vốn về `$120M` & ghép 2 phim kinh dị `$15M`** *(Neo: Lỗ P10 giảm `$27.9M`, từ `$115.2M` $\to$ `$87.3M` | ROI giữ vững `+8.5%` / `+10.9%` ở `$100M`)*: Không duyệt cứng `$150M`; dùng khoản **`$30M` ngân sách giải phóng được** đầu tư thêm 2 dự án *Kinh dị `$15M` tháng 10* (`ROI +96.3%`, `P(vượt vốn) 84.2%`) để chia rủi ro danh mục.
  2. **Với CEO & Đội sáng tạo — So sánh kịch bản tháng 7 và tháng 9:** Mô hình dự báo chênh `$73.3M` trong ví dụ; cân nhắc thêm thông tin phát hành và nội dung trước khi quyết định.
  3. **Với Marketing & Casting — Nhắm đúng tệp theo TreeSHAP** *(Neo: Phản hồi `~52ms` | Tách Nội dung vs. Ngôi sao)*: Nhắm chiến dịch vào tệp **fan nội dung cốt truyện** và **nhóm xem nối tiếp** xuyên suốt từ rạp đến streaming, đồng thời dùng **tín hiệu đạo diễn/ngôi sao** làm căn cứ tư vấn khâu casting.
* **Câu kết ở đáy slide:** *"Dữ liệu cho ta sự thật (`Explain`). Trực quan cho ta góc nhìn (`Enlighten`). Câu chuyện kết nối cả hai để tạo ra **Hành Động (`CHANGE`)**."*

### Lời thoại thuyết trình (Script)
> "Đồng hồ điểm **10:00 sáng**. Chỉ sau đúng một tiếng đi qua 4 phân hệ của hệ thống, Robert bước vào phòng họp Hội đồng Đầu tư. Thay vì cãi nhau cảm tính giữa bốn bộ phận, Robert chốt gọn **ba quyết định hành động** kèm đủ số liệu bảo vệ cho từng người:
>
> - **Thứ nhất, với CFO:** So sánh các kịch bản vốn `$150M`, `$120M` và `$100M`: ROI dự báo lần lượt là `+8.5%`, `+8.5%` và `+10.9%`. Chênh lệch doanh thu trừ vốn tại P10 giữa hai kịch bản đầu là `$27.9M`; đây không phải mức lỗ tối đa hay cam kết lợi nhuận.
> - **Thứ hai, với CEO và Đội sáng tạo:** Xem xét các kịch bản lịch chiếu và thể loại; trong ví dụ, dự báo tháng 9 thấp hơn tháng 7 `$73.3M`. Kết quả mô phỏng là tín hiệu để khảo sát thêm, không chứng minh tác động thực tế hay quyết định thay cho đội sản xuất.
> - **Thứ ba, với đội Marketing:** Triển khai chiến dịch nhắm thẳng vào tệp fan nội dung cốt truyện và nhóm khán giả xem nối tiếp mà TreeSHAP đã bóc tách, đồng thời dựa vào tín hiệu hào quang đạo diễn/ngôi sao để tư vấn cho khâu casting — áp dụng xuyên suốt từ lúc chiếu rạp đến khi lên nền tảng streaming.
>
> Thưa Thầy, đó là trọn vẹn hành trình người dùng của hệ thống: dữ liệu giải thích sự thật, trực quan mở ra góc nhìn, và câu chuyện biến hai thứ đó thành thay đổi cụ thể trong quyết định.
>
> Bài thuyết trình của nhóm em đến đây là hết. Em và các thành viên xin chân thành cảm ơn Thầy và các bạn đã lắng nghe, và xin sẵn sàng tiếp nhận câu hỏi phản biện cũng như mở Demo trực tiếp từ Thầy ạ!"

---
---

# PHẦN II: TÀI LIỆU PHẢN BIỆN GIẢNG VIÊN (HỎI – ĐÁP KỸ THUẬT CHUYÊN SÂU)

> **Hướng dẫn sử dụng:** Khi TS. Nguyễn Văn Sơn đặt câu hỏi phản biện chuyên sâu và chấm điểm từng cá nhân, thành viên phụ trách mảng nào sẽ trực tiếp đứng lên trả lời dựa trên bằng chứng từ mã nguồn `src/` và tài liệu nghiệm thu mới nhất.

## 1. Bảng Phạm Vi Bảo Vệ Cá Nhân (`P01` $\to$ `P10`)

| Mảng | Thành viên phụ trách | Trọng tâm kỹ thuật chịu trách nhiệm bảo vệ |
| :---: | :--- | :--- |
| **P01** | **Lưu Phúc Bảo** (`202416131`) | Medallion Lakehouse **6 nguồn** (`49.54M` Bronze $\to$ `96.187` phim Gold, 10 bảng Star Schema), hợp nhất đa nguồn (TMDB, OMDb, MovieLens, IMDb, Wikipedia, Kaggle), DuckDB In-Memory Views, làm giàu offline cho `84.430` phim archive (độ phủ thể loại `98.2%`, IMDb `88.8%`). |
| **P02** | **Nguyễn Tất Lê Huy** (`20235109`) | `239` quy tắc kiểm định **Pandera** (`202 PASS, 37 WARN, 0 FAIL`), cơ chế quarantine không xóa ngầm, Feature Store `29` đặc trưng (`NULL ≠ 0`, `v1.1.0`), giám sát Rating Drift (`KS D = 0.00897`, `PSI = 0.00212`). |
| **P03** | **Nguyễn Văn Phú Thái** (`20235214`) | Phân tích EDA trên `2.588` phim tài chính, điều chỉnh lạm phát thực, kiểm định Pareto/Power-law Clauset 2009 (`Gini = 0.670`, `α = 3.60`, `Top 10% = 50.7%` doanh thu, `72.6%` lợi nhuận), hiệu ứng mùa Hè (`+54.8%`), tỷ lệ lỗ thực (`66.6%`), co giãn ngân sách (`0.80` đa biến). |
| **P04** | **Nguyễn Đức Nguyên** (`202416305`) | Dự báo doanh thu phòng vé GBDT (`LightGBM` bundle v2, tránh rò rỉ hậu phát hành, `20/21` tiêu chí hiệu năng), điều chỉnh CPI, hai profile `complete` (`RMSE log = 0.7875`, `MdAPE = 45.21%`) & `sparse` sạch đã vá *missingness bias* (`RMSE log = 0.9510`, `MdAPE = 48.15%`, độ phủ `P10–P90 = 72.8%` trên *basic* / `76.8%` trên *complete*, giảm lệch `PG-13` từ `-64.3%` về `-8.9%`), hiệu chuẩn đơn điệu 3 xác suất (`F1 bom tấn = 0.6577`) & TreeSHAP cộng tính. |
| **P05** | **Hồ Đoàn Bảo Châu** (`202400032`) | Khai phá `2.000.072` nhãn MovieLens (`129.041` canonical keys), mô hình chủ đề **BERTopic (`34` chủ đề, diversity `0.962`)** / LDA / NMF, cảm xúc 5 khía cạnh, chỉ số uy tín **CPI** (`444/2.594` phim có bằng chứng giải thưởng, `2.150` phim giữ `NULL` theo chính sách `unknown_awards_are_zero = false`). |
| **P06** | **Phạm Đức Mạnh** (`20235155`) | Truy hồi ngữ nghĩa bằng **Sentence-BERT** (`all-MiniLM-L6-v2`, `384` chiều, `10.885` phim), truy vấn Cosine Similarity khoảng **`17 ms`** trên CPU (dao động `12–20 ms`; riêng tìm kiếm `≈1.2 ms`), đối chiếu TF-IDF, thực nghiệm ablation/fine-tune & `53/53` pytest. |
| **P07** | **Nguyễn Hoàng Anh** (`202416121`) | Lọc cộng tác phân rã ma trận **Funk-SVD** (`64` latent factors, `scipy.sparse.coo_matrix` theo batch + Numba) trên `31.995.478` lượt đánh giá ánh xạ từ MovieLens 32M (`186.629` users, `65.531` movies), chia theo thời gian (`RMSE = 0.958`, `MAE = 0.721`, tốt hơn baseline `8.72%`; sampled-negative `HitRate@10 = 67.7%`, `NDCG@10 = 0.404`). |
| **P08** | **Hoàng Ngọc Nam** (`20235172`) | Khai phá **`22.215` luật kết hợp FP-Growth** (`Lift > 1.5`, `15.128` luật `Lift > 2.0`) trên `198.357` giỏ × `2.485` phim (`Lift_max = 8.01`, TB `2.39`, `Zhang = 0.625`), tự cài FP-Tree so sánh Apriori (ma trận thưa vs đặc), kiểm định gợi ý theo đúng giao thức P07, Sequel Decay `15` franchise `>5` phim giảm `5–8%/phần` (CPI-U + bootstrap CI 95%), hồi quy phim hoạt hình `1.781` phim & `82/82` pytest. |
| **P09** | **Nguyễn Quang Huy** (`20230039`) | Kiến trúc gợi ý lai **Two-Stage Hybrid** tích hợp trực tiếp `SVDMovieRecommender` thật của P07 (`p07_full`), GBDT Reranker (`GradientBoostingRegressor` + MMR; `HR@10 = 87.5%`, `NDCG@10 = 0.4414`, `MRR@10 = 0.6792` trên bộ benchmark 8 ca ngày 05/12/2026), mục tiêu độ trễ `<45 ms` & giải thích **TreeSHAP** 6 nhóm nhân tố (mục tiêu `<15 ms`). |
| **P10** | **Lê Quang Phúc** (`202416316`) | Thiết kế Web Streamlit 4 phân hệ gọn sạch không emoji (ẩn trang thuyết trình khỏi UI để tập trung vào sản phẩm DSS), kiến trúc **100% Offline Ready** (`17` DuckDB In-Memory views, Poster SVG Offline), tích hợp `PlatformDataGateway` & `98/98` kiểm thử tích hợp P09 + P10 PASS. |

---

## 2. Bộ Câu Hỏi Phản Biện Trọng Tâm (Chuẩn Bị Trước)

1. **P01 & P02 — Tại sao không xóa các bản ghi thiếu trong `84.430` phim `movielens_archive` mà vẫn giữ lại và báo trạng thái `WARN`? Trong quá trình thu thập dữ liệu, nhóm gặp lỗi dữ liệu thô thực tế nào tiêu biểu?**
   * *Trả lời:* Xóa ngầm sẽ gây thiên lệch chọn mẫu (*selection bias*) và làm đứt gãy cầu nối với `32M` lượt đánh giá MovieLens. P01 làm giàu offline từ IMDb/OMDb để đẩy độ phủ thể loại lên `98.2%` và điểm IMDb lên `88.8%`; P02 giữ nguyên bản ghi nguồn kèm báo cáo quarantine và bảo toàn nghiêm ngặt `NULL ≠ 0` để các mô hình hạ nguồn tự xử lý thiếu dữ liệu một cách minh bạch.
   * *Ví dụ lỗi dữ liệu thô thực tế đã phát hiện & xử lý:* Trên bảng Wikipedia Highest-Grossing, ô doanh thu của *The Fate of the Furious (2017)* có ký hiệu chú thích `F8$1,238,764,765`; bộ parse cũ lọc ký tự không phải số đã ghép nhầm số `8` vào trước thành `$81.24 tỷ USD`. Nhóm giữ nguyên bản ghi Bronze bất biến và sửa bộ tách tiền tệ tại tầng Ingestion & Silver (`regexp_extract` sau dấu `$`) để trả về đúng `$1.239 tỷ USD` (hạng 31).
2. **P03 & P04 — Dự báo doanh thu phòng vé có bị rò rỉ dữ liệu (*Data Leakage*) từ các biến sau khi phim chiếu không? Và tại sao P04 cần 2 profile `complete` & `sparse`?**
   * *Trả lời:* P04 loại bỏ hoàn toàn các biến hậu phát hành (`imdb_score`, `votes`, `awards`, `revenue`, `roi`) khỏi đặc trưng đầu vào, và thống kê lịch sử đạo diễn/diễn viên/hãng/franchise chỉ fit trên các phim có năm nhỏ hơn (`year < t`). Khi người dùng trên Web nhập kịch bản phim mới bị thiếu số đếm credits, nếu dùng thẳng model `complete` thì sai số bị kéo vọt (`RMSE log = 1.7158`); nhờ tách riêng profile `sparse` đã vá thiên lệch dữ liệu thiếu (`enrich_mpaa_from_omdb`, gỡ `mpaa_missing` và `missingindicator_*`), `RMSE log` giảm mạnh về **`0.9510`** (`MdAPE = 48.15%`) và độ lệch nhạy cảm `PG-13` giảm từ `-64.3%` xuống chỉ `-8.9%`.
3. **P04 — Tại sao hiển thị khoảng `P10–P90`, định nghĩa ROI ra sao, và tại sao ghi chú đường cong ngân sách không phải quan hệ nhân quả?**
   * *Trả lời:* Doanh thu có phân phối đuôi dày nên dự báo điểm cần đi kèm khoảng bất định. Phép thử **profile sparse mới** cho độ phủ validation `72.8%` trên đầu vào *basic* và `76.8%` trên đầu vào *complete*; không ghép các số này với độ phủ `86.38%` của kết quả complete đã lưu trước cập nhật sparse. Đây là độ phủ thực nghiệm, không bảo đảm cho phim tương lai. ROI là `(revenue - budget) / budget`, chưa trừ marketing và chia sẻ rạp; đường cong What-if thể hiện phản ứng của mô hình, không chứng minh nhân quả.
4. **P05 — Tại sao xây dựng chỉ số uy tín nghệ thuật CPI? Phim chưa có bằng chứng giải thưởng và phim thiếu Metascore được xử lý thế nào?**
   * *Trả lời:* CPI là chỉ số heuristic có trọng số kết hợp giải thắng và đề cử từ các giải thưởng uy tín (Oscar trọng số `10`, Cannes/Venice/Berlin `8`, BAFTA `7`, Golden Globe `6`...). Quan trọng nhất là chính sách trung thực dữ liệu (`unknown_awards_are_zero = false`): trong `2.594` dòng đối soát, chỉ `444` phim có bằng chứng giải thưởng mới có điểm CPI, còn `2.150` phim thiếu bằng chứng được giữ `NULL` và cảnh báo minh bạch trên Web thay vì gán bằng `0`. Tương tự, khi phim chưa có Metascore trong snapshot OMDb, Web hiển thị `N/A` chứ không điền giá trị giả.
5. **P06 — Tại sao dùng Sentence-BERT (`384` chiều) thay vì lọc theo thể loại hoặc TF-IDF? Giới hạn hiện tại của corpus P06 là gì?**
   * *Trả lời:* Lọc thể loại quá thô, còn TF-IDF chỉ khớp từ khóa bề mặt. Sentence-BERT (`all-MiniLM-L6-v2`) nắm bắt ngữ nghĩa tự sự trong không gian `384` chiều với độ trễ truy vấn khoảng `17 ms` trên CPU (dao động `12–20 ms`; riêng phép tìm kiếm `≈1.2 ms`). Trung thực về giới hạn: corpus hiện bao phủ `10.885` phim có văn bản mô tả (overview TMDB hoặc plot OMDb `≥ 30` ký tự), chưa nhúng hết `84.430` phim archive vốn khuyết `overview`.
6. **P07 — Với ma trận `32` triệu lượt đánh giá rất thưa, Funk-SVD tránh tràn RAM và tránh overfitting thế nào?**
   * *Trả lời:* P07 đọc theo từng batch `250.000` dòng qua DuckDB in-memory và biểu diễn bằng ma trận thưa `scipy.sparse.coo_matrix` (tuyệt đối không materialize ma trận dày `186.629 × 65.531`), tăng tốc SGD bằng **Numba** kết hợp điều chuẩn $L_2$ (`reg = 0.01`, `64` latent factors). Đánh giá chia theo mốc thời gian (*chronological split* 90/10) đạt `RMSE = 0.958`, `MAE = 0.721` trên `3.21M` lượt test (giảm `8.72%` RMSE so với global-mean baseline `1.049`), và `HitRate@10 = 67.7%` theo giao thức sampled-negative.
7. **P08 — Tại sao chọn FP-Growth thay vì Apriori? Thực đo hiệu năng ra sao và làm sao tránh luật bị "rác"?**
   * *Trả lời:* Nhóm tự cài đặt **FP-Tree** và benchmark thực nghiệm trên **`198.357` giỏ × `2.485` phim** ở 4 mức support: hai thuật toán cho tập phổ biến giống hệt 100%, nhưng **trên ma trận thưa SciPy, Apriori của `mlxtend` nhanh hơn FP-Growth `15–21` lần** vì giao dịch dài và đa dạng khiến FP-Tree chỉ nén được `0.811` (FP-Growth chỉ nhanh hơn `1.2–1.5` lần trên ma trận đặc). Về lọc nhiễu, nhóm kết hợp **Lift (`> 1.5`, tối đa `8.01`)** và **Zhang's Metric** (trung bình `0.625`) thu được **`22.215` luật**, đồng thời kiểm định không rò rỉ trên đúng giao thức P07 (`HR@10 = 0.177`, không vượt Popularity) nên P09 dùng luật làm tín hiệu giải thích & bổ trợ thay vì đứng độc lập.
8. **P09 — Tại sao cần kiến trúc Lai Hai Giai đoạn (Two-Stage)? Con số `HR@10 = 87.5%` được đánh giá theo giao thức nào?**
   * *Trả lời:* Giai đoạn 1 lọc nhanh ứng viên từ đa nguồn (SBERT + SVD thật `p07_full` + Co-Watch + nhãn/metadata) hướng tới mục tiêu độ trễ `<45 ms` (thực đo live trên `Inception` `~50 ms`), Giai đoạn 2 dùng GBDT Reranker (`GradientBoostingRegressor` của `scikit-learn`) tối ưu thứ hạng cuối cùng kèm đa dạng hóa MMR và tính TreeSHAP 6 nhóm (mục tiêu `<15 ms`). Nhờ kết nối trực tiếp nhân tố ẩn của P07 thật, hệ thống phát hiện được cả những phim ngoài thể loại nhưng chung tệp khán giả (như `Catch Me If You Can` lọt Top 5 của `Inception` với `75.8%` SBERT và `17.4%` đóng góp SVD). Trên bộ benchmark đối sánh nội bộ ngày 05/12/2026 gồm `8` ca chuẩn, mô hình lai đạt `HR@10 = 87.5%` (`NDCG@10 = 0.4414`, `MRR@10 = 0.6792`), vượt xa `Pure SBERT (50%)`, `Pure SVD (25%)` và dù đồng hạng `HR@10 = 87.5%` với `Pure Co-Watch (P08)` nhưng vượt trội về chất lượng thứ hạng (`NDCG@10: 0.4414 vs 0.3261`, `MRR@10: 0.6792 vs 0.2896`) *(nhóm ghi nhận trung thực cỡ mẫu benchmark 8 ca còn nhỏ, có trùng tập tạo cặp huấn luyện và cần mở rộng khi triển khai thực tế)*.
9. **P10 — Tại sao nhóm ẩn tab Storytelling 3 Hồi và bỏ toàn bộ emoji trên giao diện Web?**
   * *Trả lời:* Vì bài thuyết trình đã có Slide thiết kế riêng chuẩn Storytelling, việc giữ Web tập trung đúng **4 phân hệ nghiệp vụ** (đưa biểu đồ Lorenz P03 vào Tab 1 Phân hệ 4) và loại bỏ toàn bộ emoji giúp giao diện chuẩn mực như một sản phẩm DSS học thuật/doanh nghiệp thực thụ, sẵn sàng mở Demo trực tiếp bất kỳ lúc nào (vượt qua `98/98` kiểm thử tích hợp P09 + P10).
10. **P01, P02 & P10 — *(Câu hỏi xoáy trọng tâm — nhiều vòng)* Tại sao Web Dashboard dùng dữ liệu Snapshot cố định thay vì tự cập nhật theo thời gian thực?**
    * **Vòng 1 — Thầy hỏi:** *"Web của nhóm nhìn như dữ liệu tĩnh, không tự cập nhật theo thời gian thực. Tại sao không làm Dashboard cập nhật tự động theo thời gian?"*
      * *Trả lời tổng quan:* Thưa Thầy, cần tách rõ 2 tầng của hệ thống: tầng **tương tác và suy luận mô hình là 100% động** (nhập kịch bản mới ở Phân hệ 3 hay mô tả bất kỳ ở Phân hệ 1 đều chạy trực tiếp GBDT, SBERT, Funk-SVD và TreeSHAP tức thời), còn tầng **dữ liệu nền nhóm chủ đích dùng kiến trúc *Periodic Batch Snapshot* (cập nhật theo kỳ)** thay vì *real-time streaming*. Trong ngành phim có hai bài toán hoàn toàn khác nhau: hệ thống *theo dõi vận hành phim đang chiếu* (như bán vé CGV hay Box Office Mojo) cần cập nhật hằng ngày/tuần; còn hệ thống của nhóm là ***Pre-Release Greenlight DSS*** — hỗ trợ duyệt dự án *trước khi sản xuất* và phân tích quy luật dài hạn, nên cập nhật theo kỳ (quý/mùa phát hành) mới đúng bản chất nghiệp vụ.
    * **Vòng 2 — Thầy hỏi xoáy:** *"Nói vậy có phải đang bao biện vì không muốn làm pipeline cập nhật không? Ngoài thực tế phim mới và doanh thu vẫn phát sinh hằng ngày, tại sao không đổ thẳng vào hệ thống?"*
      * *Trả lời bằng 3 bằng chứng nghiệp vụ & thống kê:*
        1. **Tránh lỗi cắt cụt phải (*Right-Censoring*) do độ trễ công bố (*Reporting Lag*):** Ngay cả hệ thống chuẩn Hollywood (**Comscore**, **Box Office Mojo**) cũng chốt số thực theo tuần vào thứ Hai (do thị trường quốc tế chiếm `55–70%` doanh thu đối soát chậm), còn ngân sách sản xuất (*budget*) thường chỉ rõ sau khi phim kết thúc chiếu rạp nhiều tháng. Nếu đổ phim mới chiếu 1 tuần (mới thu `30–40%` tổng doanh thu vòng đời và chưa đến mùa trao giải Oscar tháng 3 năm sau) vào `fact_box_office_financials` để tính ROI (P03) hay huấn luyện P04, mô hình sẽ **gắn nhãn sai phim bom tấn thành "phim lỗ"** và **"không có Oscar"**. Vì vậy dữ liệu tài chính bắt buộc phải đợi phim kết thúc vòng đời chiếu rạp rồi mới chốt theo từng kỳ.
        2. **Bằng chứng định lượng từ chính dữ liệu của nhóm (phân phối biến đổi rất chậm):** Một phim bom tấn mất `2–4 năm` từ lúc duyệt kịch bản đến khi ra rạp, nên quyết định đầu tư dựa vào quy luật cấu trúc dài hạn (Pareto `Gini = 0.670`, co giãn ngân sách `ε = 0.80`, suy giảm franchise từ Phần 5+ tích lũy qua 40+ năm). Kiểm định **Rating Drift ở P02** trên `32M` lượt đánh giá cũng cho thấy độ trôi phân phối cực nhỏ (`KS D = 0.00897`, `PSI = 0.00212 < 0.1`) $\to$ biến động vài ngày chỉ là nhiễu. Ngoài đời, các nền tảng thương mại cùng bài toán (**Cinelytic**, **Largo.ai**) cũng huấn luyện batch định kỳ và chỉ chạy mô phỏng What-if động trên Web.
        3. **Bắt buộc qua cổng kiểm định & đảm bảo kiểm toán quyết định (*Model Risk Management*):** Mọi dữ liệu mới phải đi qua **239 quy tắc Pandera ở P02** (`202 PASS, 37 WARN, 0 FAIL`) để chặn rác schema (như lỗi ký tự `F8$` của Wikipedia ở P01 — nếu kéo API trực tiếp lên Web sẽ làm sập hoặc lệch toàn bộ biểu đồ), đồng thời đóng băng kèm `source_snapshot_id`, `feature_version (1.1.0)` và `model_version` để cùng một tờ trình `$150M` mở ở hai thời điểm trong kỳ họp luôn cho kết quả nhất quán, tái lập và kiểm toán được.
    * **Vòng 3 — Thầy hỏi chốt:** *"Vậy nếu sau 1 quý hoặc sau mùa phim Hè có thêm hàng trăm phim đã kết thúc chiếu rạp, hệ thống có cập nhật được không hay phải sửa lại code?"*
      * *Trả lời trung thực:* Nhóm thừa nhận thẳng trong phạm vi bài tập lớn, nhóm chốt **1 bản Snapshot cố định đã kiểm định đầy đủ ở P02** để số liệu giữa báo cáo, bộ kiểm thử (`98/98 tests`) và Web nhất quán tuyệt đối. Tuy nhiên về kiến trúc, hệ thống **không cần sửa code Web**: chỉ cần chạy lại luồng batch định kỳ `P01 (ingestion -> silver -> gold) -> P02 (239 kiểm định Pandera)` để xuất bộ Parquet mới; lớp **Disk Cache tự kiểm tra chữ ký nguồn (`mtime` + kích thước file)** trong `data_gateway.py` và `corpus_bridge.py` sẽ tự động phát hiện dữ liệu mới, vô hiệu hóa cache cũ và nạp bản Snapshot mới ngay lập tức.
11. **P03 — Tập `2.588` phim có đủ lớn và đại diện không? Tại sao Gini `0.670` lại thấp hơn mức `0.75–0.85` trong các nghiên cứu điện ảnh?**
    * *Trả lời trung thực:* Trong `4.208` phim có đủ `budget` & `revenue` ở `p03_analysis_table.parquet`, P03 tách riêng `cohort = archive` (`2.588` phim, `1980–2001`, Kaggle/IMDb Archive) làm tập chính vì nhánh `tmdb_historical` (`1.462` phim) chỉ có `7.6%` lỗ do thiên lệch sống sót (*survivorship bias* trên TMDB), rồi đối chứng chéo với `recent_2026` (`158` phim, `44.9%` lỗ — khớp sát `39.7%`). Về cỡ mẫu, `n = 2.588` đủ ổn định (sai số 95% CI chỉ `±1.9%`). Về lý do Gini `0.670` "nhẹ" hơn mức `0.75–0.85+` (theo kinh tế học điện ảnh *De Vany & Walls, 1999/2004*): vì tập `2.588` phim chỉ giữ các phim thương mại có công bố đủ cả `budget` và `revenue`, đã tự động loại nhóm phim indie nhỏ ở đuôi dưới — tức bất đẳng thức thực tế ngoài đời còn gắt hơn. Nhóm cũng ghi nhận rõ 2 giới hạn: thiên lệch thị trường Mỹ (`81.8%` US) và khoảng trống `2002–2025` (hướng khắc phục: bổ sung nguồn The Numbers/Box Office Mojo/khu vực và hiệu chỉnh chọn mẫu bằng IPW/Heckman).

---

## Checklist Nhỏ Trước Khi Bảo Vệ
- [x] Đã điền tên thật 3 thành viên **P08 (Hoàng Ngọc Nam – 20235172)**, **P09 (Nguyễn Quang Huy – 20230039)**, **P10 (Lê Quang Phúc – 202416316)** vào Bảng Phần II và đổi nhân vật chính sang **Robert** *(nhớ đồng bộ vào Slide 1 của file Slide trình chiếu)*.
- [x] Đã huấn luyện và kết nối thành công `svd_model.npz` (P07 thật) vào Phân hệ 1 (`svd_source = p07_full`), pass `98/98` tests P09 + P10.
- [x] Đã sửa triệt để lỗi parse tiền tệ `F8$1,238,764,765` (`The Fate of the Furious`) ở `ingestion.py` & `silver_builder.py` và tái tạo `silver_wikipedia_benchmarks.parquet`.
- [x] Đã xuất sẵn toàn bộ **11 biểu đồ độ phân giải cao** (`slides_figures/s2_*.png` $\to$ `s7_*.png`) trực tiếp từ mã nguồn Web Dashboard và nhúng hoàn chỉnh vào `Slide_ThuyetTrinh_IT4930.pdf` (0 lỗi, 0 cảnh báo tràn khung). Nếu muốn dùng bản chụp nguyên giao diện Streamlit (có cả thẻ Poster / Đám mây Tag), chỉ cần làm theo mục `Thao tác trên Web` ở từng slide rồi thay file ảnh tương ứng trong `slides_figures/`.

---
---

# PHỤ LỤC CUỐI: KỊCH BẢN 2 SLIDE HẬU TRƯỜNG KỸ THUẬT (DỰ PHÒNG PHẢN BIỆN)

> **Vị trí trên Slide:** Đặt ở **2 slide cuối cùng** của file `Slide_ThuyetTrinh_IT4930.tex` (sau slide *Cảm ơn* và slide *Lướt nhanh Kiến trúc Hệ thống Tương tác*), dùng để trình bày bổ sung hoặc trả lời trực tiếp khi Thầy hỏi về dữ liệu tĩnh/động, kiến trúc *Batch Snapshot* và suy luận thời gian thực.

---

## Slide 9 (17:00 – 18:45 | 1.75 phút — Đặt cuối cùng): Hậu Trường Kỹ Thuật 1 — Vì Sao Không Chạy Real-Time? Kiến Trúc *Periodic Batch Snapshot* & `239` Cổng Kiểm Định *(P01, P02)*

### Chỉ dẫn thiết kế Slide (Gọn sạch — Sơ đồ Medallion + 3 Bằng Chứng Chọn Batch Snapshot)
* **Good Title:** *"Vì sao tầng dữ liệu nền là *Periodic Batch Snapshot* (không *Real-Time*)? Ba bằng chứng nghiệp vụ của bài toán duyệt đầu tư trước khi quay"*
* **Bố cục 2 khối ngang:**
  * **Khối trái (`P01–P02` — Đường ống Dữ liệu & Tách 2 Bài toán):** Đối chiếu nhanh *Theo dõi bán vé theo giây* vs. ***Pre-Release Greenlight DSS*** | Luồng Medallion 3 tầng: `6 nguồn thô` (`49.54M` Bronze) $\to$ Silver (`37.95M`) $\to$ **Gold Star Schema (`10` bảng, `96.187` phim)** qua **`239` quy tắc kiểm định Pandera** (`202 PASS • 37 WARN • 0 FAIL`, `NULL ≠ 0`).
  * **Khối phải — 3 Bằng Chứng Nghiệp Vụ & Kỹ Thuật Dùng *Periodic Batch Snapshot*:**
    1. **Chống cắt cụt phải (*Right-Censoring*):** Bom tấn `$150M` mới chiếu 1–2 tuần chỉ mới thu `30–40%` doanh thu vòng đời (quốc tế đối soát chậm; Oscar trao tháng 3 năm sau) $\to$ đổ *real-time* sẽ **dán nhãn nhầm bom tấn thành "phim lỗ" & "không giải thưởng"**.
    2. **Chu kỳ dài & dữ liệu mới cực thưa:** Một phim mất `1–3 năm` sản xuất; trong **`8.764` bản ghi TMDB `2026`**, tới **`97,8%` khuyết ngân sách/doanh thu** (chỉ `195` phim đủ số). Rating Drift trên `32M` đánh giá gần như bằng `0` (`KS = 0.00897`, `PSI = 0.00212`).
    3. **Nhịp ra quyết định & chuẩn ngành theo kỳ:** Hãng phim họp Greenlight theo quý/mùa phát hành; nguồn chuẩn ngành (*Comscore, Box Office Mojo*) chốt theo tuần và nền tảng thương mại cùng bài toán (*Cinelytic, Largo.ai*) đều vận hành **batch định kỳ** — vừa tối ưu chi phí hạ tầng, vừa đủ thời gian chạy trọn bộ kiểm định chất lượng.

### Lời thoại thuyết trình (Script)
> "Ở buổi báo cáo tiến độ lần trước, Thầy có đặt một câu hỏi: **dữ liệu của nhóm đang lấy tĩnh hay lấy động?** Hôm nay, em xin trả lời thẳng thắn và đầy đủ ngay tại đây: **tầng dữ liệu nền của nhóm được thiết kế là *tĩnh theo kỳ* (*Periodic Batch Snapshot*)** vì đó mới là kiến trúc đúng cho bài toán này. Trong ngành điện ảnh có **hai loại hệ thống hoàn toàn khác nhau**: một bên là hệ thống theo dõi bán vé ngoài rạp cần chạy liên tục theo giây, còn hệ thống của nhóm là **hệ thống hỗ trợ duyệt đầu tư trước khi quay (*Pre-Release Greenlight DSS*)** đòi hỏi dữ liệu sạch, đủ vòng đời và nhất quán. Có ba bằng chứng nghiệp vụ rất cụ thể:
> - **Thứ nhất, đổ dữ liệu *real-time* sẽ trực tiếp làm sai lệch mô hình do lỗi cắt cụt phải (*Right-Censoring*):** Dữ liệu phòng vé cần thời gian để "chín". Một bom tấn `$150M` mới ra rạp 1–2 tuần thường chỉ mới thu khoảng `30–40%` tổng doanh thu vòng đời (vì thị trường quốc tế đối soát chậm) và phải đợi tới mùa Oscar tháng 3 năm sau mới có kết quả giải thưởng. Nếu kéo *real-time* đổ thẳng vào hệ thống, **mô hình sẽ dán nhãn nhầm chính những bom tấn đang ăn khách thành 'phim lỗ' và 'không có giải thưởng'** — làm hỏng hoàn toàn cả bảng ROI lẫn bộ dự báo.
> - **Thứ hai, chu kỳ làm phim dài và quy luật dịch chuyển cực chậm:** Một bộ phim mất `1–3 năm` từ lúc duyệt dự án đến khi ra rạp. Thực tế lúc nhóm kéo dữ liệu TMDB năm `2026`, trong **`8.764` bản ghi** có tới **`97,8%` khuyết ngân sách hoặc doanh thu** (chỉ `195` phim đủ số liệu) — chứng tỏ dữ liệu mới phát sinh hầu như là dữ liệu rác, mà giá trị thật nằm ở chuỗi dữ liệu lịch sử đã chốt. Ngay cả trên **`49,54 triệu` bản ghi từ 6 nguồn** (`96.187` phim ở Gold Star Schema), kiểm định độ trôi phân phối (*Rating Drift*) trên `32 triệu` lượt đánh giá cũng gần như bằng không (`KS = 0.00897`, `PSI = 0.00212`).
> - **Thứ ba, nhịp ra quyết định của hãng phim diễn ra theo quý và mùa phát hành:** Một hãng phim không duyệt dự án trăm triệu đô theo từng giờ, mà họp Hội đồng Greenlight theo từng kỳ (mùa Hè, mùa Lễ, mùa Oscar). Ngay cả các nguồn chuẩn ngành Hollywood như **Box Office Mojo** hay **Comscore** cũng chỉ chốt doanh thu chính thức theo tuần, và các nền tảng thương mại cùng bài toán như **Cinelytic** hay **Largo.ai** đều cập nhật **batch định kỳ** — vừa tránh tốn chi phí hạ tầng streaming không tạo ra giá trị, vừa có đủ thời gian chạy trọn bộ **những quy tắc kiểm định**."

---

## Slide 10 (18:45 – 20:00 | 1.25 phút — Đặt cuối cùng): Hậu Trường Kỹ Thuật 2 — Dữ Liệu Theo Kỳ, Suy Luận 100% Động (`~50ms`) & Tự Nạp Snapshot Mới *(P03–P10)*

### Chỉ dẫn thiết kế Slide (Sơ đồ 2 Tầng: Dynamic Inference Layer vs. Periodic Snapshot Update)
* **Good Title:** *"Tách rạch ròi 2 tầng: Suy luận `P04 & P09` 100% động, 100% Offline (hệ gợi ý `~50ms`) — và dữ liệu tự nạp Snapshot mới theo kỳ không sửa code Web"*
* **Bố cục 2 tầng rõ nét chảy vào Web (`P10`):**
  * **Tầng 1 — Tương Tác & Suy Luận Mô Hình 100% Động, 100% Offline (`P04, P06–P10`):**
    * **Phân hệ 3 (`P04`):** Đổi ngân sách/tháng/thể loại $\to$ chạy trực tiếp **LightGBM điều chỉnh CPI** (`complete`/`sparse`), khoảng `P10–P90` & **TreeSHAP** tức thời.
    * **Phân hệ 1 (`P06, P07, P08, P09`):** Chọn phim mồi $\to$ tra cứu **Sentence-BERT `384-d`** + **Funk-SVD (`32M` ratings)** + luật **FP-Growth** $\to$ GBDT Reranker (`HR@10 = 87.5%`, `MRR@10 = 0.6792`) & **TreeSHAP**, phản hồi chỉ **`~50ms`**.
    * **Tầng Web (`P10`):** **DuckDB In-Memory (`17` views)**, Poster SVG tự sinh **100% Offline**, **`98/98` kiểm thử tích hợp P09 + P10 PASS**.
  * **Tầng 2 — Cập Nhật Dữ Liệu Theo Kỳ (Không sửa code Web):** Chạy lại luồng batch `P01 (Ingestion → Silver → Gold)` $\to$ `P02 (239 cổng Pandera)` sau mỗi quý/mùa phim để xuất bộ Parquet mới $\to$ Lớp **Disk Cache kiểm tra chữ ký nguồn (`mtime` + kích thước file)** trong `data_gateway.py` tự động xả cache cũ và nạp bản Snapshot mới ngay lập tức.

### Lời thoại thuyết trình (Script)
> "Tuy nhiên, dùng Snapshot theo kỳ **hoàn toàn không có nghĩa là hệ thống tĩnh hay cứng nhắc** — vì nhóm tách rạch ròi thành hai tầng:
> - **Ở tầng tương tác và suy luận mô hình (trọng tâm là `P04` và `P09`), mọi thứ là 100% động:** Mỗi khi Robert đổi ngân sách, đổi tháng chiếu, phối thể loại ở Phân hệ 3 hay chọn phim mồi ở Phân hệ 1, hệ thống đều chạy trực tiếp **LightGBM điều chỉnh CPI**, tra cứu vector **Sentence-BERT 384 chiều**, nhân tố ẩn **Funk-SVD trên 32 triệu đánh giá**, luật **FP-Growth** và tính **TreeSHAP** tức thời trên **DuckDB In-Memory**. Toàn bộ chạy **100% Offline** với Poster SVG tự sinh, riêng hệ gợi ý phản hồi chỉ khoảng **50 mili-giây**, và đã qua trọn vẹn **98/98 bài kiểm thử tích hợp** của P09 và P10.
> - **Còn ở tầng cập nhật dữ liệu sau mỗi quý hay sau mùa phim Hè:** Trong phạm vi bài tập lớn, nhóm chốt 1 bản Snapshot đã kiểm định toàn diện để đồng bộ tuyệt đối giữa báo cáo, bộ test và Web. Nhưng khi cần cập nhật hàng trăm phim mới đã kết thúc chiếu rạp, đội vận hành **không cần sửa một dòng code Web nào** — chỉ cần chạy lại luồng batch `P01 → P02` để xuất bộ Parquet mới. Lớp **Disk Cache tự kiểm tra chữ ký nguồn (`mtime` và kích thước file)** trong `data_gateway.py` sẽ tự động phát hiện dữ liệu mới, xả cache cũ và nạp bản Snapshot mới ngay lập tức."
