# KỊCH BẢN THUYẾT TRÌNH & PHẢN BIỆN BÀI TẬP LỚN (IT5425 — NHÓM 8)

> **Học phần:** Quản trị Dữ liệu và Trực quan hóa (IT5425) — SOICT, Đại học Bách khoa Hà Nội  
> **Giảng viên hướng dẫn & Phản biện:** TS. Nguyễn Văn Sơn  
> **Đề tài:** *Hệ Thống Quản Trị Hồ Dữ Liệu Đa Tầng & Trực Quan Hóa Chuỗi Thời Gian: Phân Tích Kinh Tế Lượng Đa Biến & Mô Phỏng Lan Truyền Cú Sốc Vĩ Mô – Tài Chính*  
> **Người thuyết trình chính (Đại diện nhóm):** **Lưu Phúc Bảo** (Nhóm trưởng — MSSV: `202416131`) *(trình bày xuyên suốt từ đầu đến cuối; các thành viên đọc kỹ phần có gắn tên mình dưới từng slide để sẵn sàng trả lời khi Thầy hỏi phản biện)*.  
> **Cấu trúc buổi bảo vệ:**
> - **Phần I — Thuyết trình Storytelling with Data (20 phút | 10 Slides chính + 3 Slides Hậu trường Kỹ thuật tùy chọn + Thao tác Web trực tiếp):** Kể một câu chuyện dữ liệu cuốn hút từ góc nhìn người dùng nghiệp vụ (**anh Minh**) để giải đáp một nghịch lý thị trường nóng hổi; **nếu còn thời gian (~2.5–3 phút trước khi chào kết)**, mở thêm góc nhìn hậu trường của người quản trị kỹ thuật (**anh Hiếu**) để lý giải vì sao hệ thống chạy mượt, cập nhật dữ liệu mới và kiểm sạch tự động.
> - **Phần II — Phản biện Giảng viên (Hỏi – Đáp Kỹ thuật Chuyên sâu):** Tập hợp toàn bộ kiến trúc hệ thống, giải pháp kỹ thuật, bằng chứng thực nghiệm và hồ sơ đóng góp chi tiết của từng thành viên để cả 7 bạn sẵn sàng bảo vệ khi Thầy chất vấn.

---

# PHẦN I: KỊCH BẢN THUYẾT TRÌNH STORYTELLING WITH DATA (20 PHÚT)

## 🎯 Bối Cảnh & Sợi Dây Kể Chuyện (Chuẩn L17 — *Data + Visualization + Narrative $\rightarrow$ CHANGE*)

* **Nhân vật chính (Persona):** **Anh Minh** — Giám đốc Quản lý Rủi ro Danh mục tại một Quỹ Đầu tư ở Hà Nội *(kèm góc nhìn phụ trợ hậu trường nếu còn thời gian: **Anh Hiếu** — Kỹ sư Quản trị Dữ liệu & Hệ thống)*.
* **Thời điểm mở màn:** **8:30 sáng thứ Ba, ngày 24/11/2026** — chỉ còn 30 phút nữa là đến giờ mở cửa sàn HOSE (9:00) và cuộc họp Ủy ban Đầu tư đầu ngày.
* **Câu hỏi trung tâm (The Dramatic Hook):**
  > *"Trên bề mặt, **VN-Index chốt phiên qua ở `1,697.14` điểm** (`+0.49%`), còn **S&P 500 vừa tăng sốc `+4.73%` lên `7,237.17` điểm rạng sáng nay** nhờ tin bất ngờ Jensen Huang trở lại ghế CEO Nvidia. Nhưng tại sao giữa cú bật bất thường đó, 'con cưng công nghệ' **FPT lại bốc hơi gần 60% từ đỉnh xuống `46,850`đ**, **VCB mất `-17.3%` trong 90 phiên**, trong khi **VIC lại tăng hơn 12 lần lên `245,700`đ**? Khi **tỷ giá USD/VND neo trên `25,700`đ**, **giá dầu WTI giật về `79.86` USD (`-4.91%`)** và Wall Street đảo chiều cực đoan (`-3.70%` rồi `+4.73%`), danh mục của Quỹ đang thực sự khỏe mạnh hay đang rạn nứt ngầm — và anh Minh phải quyết định thế nào trước 9:00 sáng?"*
* **Nhịp điệu & Nguyên tắc trình bày (theo Bài giảng L17):**
  * **Chuyển từ Exploratory sang Explanatory:** Khán giả (Thầy và lớp) không cần xem 10 bảng số liệu; mỗi slide chỉ truyền tải **1 thông điệp sắc bén**.
  * **Good Title:** Mọi tiêu đề slide là **một kết luận trực diện**, tuyệt đối không đặt tiêu đề thụ động kiểu *"Biểu đồ 5 cổ phiếu"*.
  * **Gray + 1 Accent Color:** Đẩy bối cảnh về màu xám trung tính để thông điệp chính tự bật sáng (*Pop-out*).
  * **Tránh *Slideument*:** Slide tối giản chữ, ưu tiên con số khổng lồ (*Simple Text*), biểu đồ sạch nhiễu và chuyển mượt sang màn hình Web Dashboard trực tiếp.

### ⏱️ Bản Đồ Thời Gian 20 Phút (10 Slides chính + 3 Slides Hậu trường Kỹ thuật tùy chọn)

| Mốc thời gian | Thời lượng | Slide | Hồi truyện | Điểm nhấn chuyên môn lồng ghép |
| :---: | :---: | :---: | :--- | :--- |
| **00:00 – 01:30** | 1.5 phút | **Slide 1** | Mở đầu & Phân công | Tổng quan đề tài & `%` đóng góp (`34%` + `6 × 11%`) |
| **01:30 – 03:30** | 2.0 phút | **Slide 2** | **Hồi 1 (Beginning)** | Cú sốc sáng 24/11/2026 & Giá trị dữ liệu hợp nhất đa nguồn *(Nhấn Phần 1)* |
| **03:30 – 04:45** | 1.25 phút | **Slide 3** | Hồi 1 | Giải mã cú sập `FPT`: Điều chỉnh nhẹ hay bán tháo thật? *(Phần 2)* |
| **04:45 – 06:15** | 1.5 phút | **Slide 4** | Hồi 1 | Cuộc đảo ngôi `FPT` vs. `VIC` & Cái bẫy điểm neo *(Nhấn Phần 6)* |
| **06:15 – 07:00** | 0.75 phút | **Slide 4B** | *Nói thêm* | Giải mã riêng cú lội ngược dòng của `VIC` (Vingroup) *(Nhấn Phần 6)* |
| **07:00 – 09:00** | 2.0 phút | **Slide 5** | Hồi 1 | ADN rủi ro 5 ngành & Ảo tưởng bình quân *(Nhấn Phần 6)* |
| **09:00 – 11:30** | 2.5 phút | **Slide 6** | **Hồi 2 (Middle)** | Xu thế thực vs. Mùa vụ & Điểm gãy cấu trúc tỷ giá *(Phần 4)* |
| **11:30 – 14:30** | 3.0 phút | **Slide 7** | Hồi 2 | Bản đồ quyền lực: ~39% rủi ro từ quốc tế (~42% vĩ mô) *(Phần 5)* |
| **14:30 – 18:00** | 3.5 phút | **Slide 8** | **Hồi 3 (End / Climax)** | Phòng thí nghiệm khủng hoảng What-if & Mạng lưới rủi ro *(Phần 7 + Demo Web)* |
| **18:00 – 20:00** | 2.0 phút | **Slide 9** | Kết bài (**CHANGE**) | Quyết định 9:00 sáng & Đạo đức dữ liệu *(L17)* |
| *Tùy chọn (+2.5–3p)* | ~1.0 phút | **Slide 10** | *Hậu trường (Anh Hiếu)* | Để anh Minh chạy mượt: Dual-Mode UX, Caching & Kiến trúc Lambda *(Phần 8 + Phần 1)* |
| *Tùy chọn* | ~1.0 phút | **Slide 11** | *Hậu trường (Anh Hiếu)* | Kéo dữ liệu mới, đồng bộ lịch & kiểm sạch Pandera / Hampel / Retrain *(Phần 1 + Phần 2)* |
| *Tùy chọn* | ~0.75 phút | **Slide 12** | *Hậu trường (Anh Hiếu)* | Chốt cửa chống "tương quan giả mạo" ADF/KPSS (`Tab 6`) & Lời kết *(Phần 3)* |

---

## Slide 1 (00:00 – 01:30 | 1.5 phút): Mở Đầu, Tổng Quan Công Việc & Phân Công Nhóm
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Lưu Phúc Bảo** *(Điều phối chung, tổng quan 3 trụ cột)* — **Cả nhóm** nắm rõ phạm vi & `%` đóng góp của mình.

### 🖥️ Thông tin hiển thị trên Slide 1
* **Tiêu đề chính:** *Hệ Thống Phân Tích Kinh Tế Lượng Đa Biến & Mô Phỏng Lan Truyền Cú Sốc Vĩ Mô – Tài Chính (2015–2026)*
* **Phụ đề:** Nhóm 8 — Học phần IT5425: Quản trị Dữ liệu và Trực quan hóa
* **Bố cục 2 cột tối giản:**
  * **Cột trái (Sơ đồ 3 Trụ cột công việc tổng quan):**
    1. *Trụ cột Dữ liệu & Chất lượng:* Thu thập đa nguồn (11 chỉ số vĩ mô–thị trường + 5 cổ phiếu trụ cột HOSE), đồng bộ lịch sử 10 năm & luồng thời gian thực, kiểm toán dữ liệu sạch.
    2. *Trụ cột Phân tích & Mô hình:* Chuẩn hóa toán học, bóc tách xu thế–mùa vụ & điểm gãy lịch sử, xây dựng mô hình kinh tế lượng đa biến & dự báo bất định.
    3. *Trụ cột Trực quan hóa & Ra quyết định:* Giám sát thị trường–ngành, phòng giả lập kịch bản *What-if* và Web Dashboard kể chuyện dữ liệu.
  * **Cột phải (Bảng phân công & Tỷ trọng đóng góp — Thanh ngang chuẩn Zero-baseline):**
    * **Lưu Phúc Bảo (Nhóm trưởng — Phần 1, Phần 6, Master Slide & Điều phối):** **`34%`** *(tô màu Navy đậm nổi bật)*
    * **Nguyễn Thành Long (Phần 2 — Quản trị Chất lượng Dữ liệu):** **`11%`**
    * **Vũ Hoàng Dương (Phần 3 — Biến đổi & Chẩn đoán Tính dừng):** **`11%`**
    * **Nguyễn Minh Tuấn (Phần 4 — Phân rã Xu thế, Mùa vụ & Điểm gãy):** **`11%`**
    * **Đỗ Hồng Đức (Phần 5 — Mô hình Đa biến & Dự báo Bất định):** **`11%`**
    * **Trần Quang Huy (Phần 7 — Giả lập What-if & Mạng lưới Rủi ro):** **`11%`**
    * **Nguyễn Hữu Dũng (Phần 8 — Thiết kế & Xây dựng Web Dashboard):** **`11%`**

### 🎙️ Lời thoại thuyết trình (Script)
> "Em xin kính chào Thầy Nguyễn Văn Sơn và các bạn. Em là **Lưu Phúc Bảo**, nhóm trưởng Nhóm 8. Hôm nay em xin thay mặt nhóm trình bày sản phẩm bài tập lớn môn Quản trị Dữ liệu và Trực quan hóa của nhóm em.
>
> Trên slide đầu tiên là bức tranh tổng quan công việc của Nhóm 8 gồm 7 thành viên: em đảm nhận điều phối chung cùng mảng Dữ liệu nguồn (Phần 1) và Giám sát Thị trường – Ngành (Phần 6) với tỷ trọng đóng góp **34%**; sáu thành viên còn lại — Long, Dương, Tuấn, Đức, Huy và Dũng — mỗi bạn phụ trách trọn vẹn một phân hệ từ kiểm toán chất lượng, xử lý thống kê, mô hình hóa đến giả lập kịch bản và thiết kế giao diện web, chiếm **11%** mỗi người.
>
> Bài thuyết trình của nhóm em sẽ không đi sâu vào kỹ thuật — toàn bộ chi tiết kiến trúc hệ thống và đóng góp của từng thành viên bọn em xin phép dành trọn cho phần phản biện cùng Thầy phía sau. Trong phần thuyết trình, em mời Thầy và các bạn theo chân **một người dùng thật**, vào **một buổi sáng đầy sóng gió của thị trường**, để xem hệ thống web của Nhóm 8 giúp anh ấy biến hàng chục nghìn con số rời rạc thành quyết định hành động như thế nào."

---

## Slide 2 (01:30 – 03:30 | 2.0 phút): Hồi 1.1 — Cú Sốc 8:30 Sáng & Sức Mạnh Dữ Liệu Hợp Nhất Đa Nguồn *(Nhấn mạnh Phần 1)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Lưu Phúc Bảo** *(Phần 1 — Hợp nhất đa nguồn, chuẩn hóa múi giờ & SQL KPI)* + **Nguyễn Hữu Dũng** *(Phần 8 — Giao diện 4 thẻ Executive KPI Header)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"S&P 500 bất ngờ tăng sốc `+4.73%` nhờ tin Nvidia, nhưng `FPT` vẫn mất `-16.8%` — Hồi phục thật hay nhiễu sự kiện?"*
* **Ảnh cần chụp từ Web Dashboard (`streamlit run src/08_web_dashboard/app.py`, giữ nguyên chế độ mặc định `Phân tích Nghiệp vụ`):**
  1. **Ảnh 2A — Dải 4 thẻ KPI Header sáng `24/11/2026`:**
     * *Thao tác trên Web:* Mở thẳng trang chủ ở `Phân tích Nghiệp vụ` $\to$ **Chụp trọn dải 4 thẻ KPI Header ở đỉnh trang** *(hiển thị đồng thời: `VN-Index: 1,697.14 (+0.49%)`, `Tỷ Giá USD/VND: 25,705 (+20.26% tích lũy)`, thẻ viền đỏ **`Cảnh Báo Cú Sốc Bluechip: FPT -16.79% (30 phiên)`**, và `Chỉ Số S&P 500: 7,237.17 (+4.73%)`)*.
* **Cách dàn lên Slide:** Đặt **Ảnh 2A** lớn ở nửa trên (khoanh nổi bật sự đối lập bất thường: `S&P 500 7,237.17 (+4.73%)` tăng sốc sau chuỗi giảm vs. thẻ viền đỏ `FPT -16.79%` và `USD/VND 25,705`). Nửa dưới chia 2 cột: bên trái tóm tắt bối cảnh 8:30 sáng, bên phải đặt sơ đồ 4 nguồn rời rạc (*VN-Index & 5 Ngành – Wall Street – Tỷ giá USD/VND – Dầu WTI & Vĩ mô*) hội tụ về Hồ Dữ Liệu Đa Tầng $\to$ 4 Thẻ KPI kèm hộp câu hỏi Hook.

### 🎙️ Lời thoại thuyết trình (Script)
> "Hãy đặt mình vào vị trí của **anh Minh** — Giám đốc Quản lý Rủi ro của một Quỹ đầu tư tại Hà Nội. Đồng hồ điểm **8:30 sáng thứ Ba, ngày 24/11/2026**. Chỉ còn 30 phút nữa là cuộc họp Ủy ban Đầu tư đầu ngày bắt đầu.
>
> Có hai khái niệm ở đây mình xin phép giải thích ngắn: **VN-Index** là chỉ số đại diện cho toàn bộ thị trường chứng khoán Việt Nam, còn **S&P 500** là chỉ số đại diện cho 500 tập đoàn lớn nhất của thị trường chứng khoán Mỹ.
>
> Trước đây, để nắm nhịp thị trường đầu ngày, anh Minh phải mở rời rạc 4 trang web khác nhau: một trang xem VN-Index và cổ phiếu Việt Nam chốt phiên chiều qua, một trang xem chứng khoán Mỹ vừa đóng cửa rạng sáng nay theo giờ New York, một trang dò tỷ giá, và tự ngồi đối chiếu chéo múi giờ lẫn ngày nghỉ lễ giữa các sàn. Nhưng sáng nay, anh Minh chỉ cần mở **một màn hình duy nhất** — và dải **4 thẻ thông tin đầu trang** chụp từ Web của nhóm em lập tức phát ra tín hiệu **bất thường**:
> - Nhìn vào thẻ đầu tiên, **VN-Index chốt phiên hôm qua (23/11) ở mức `1,697.14` điểm (`+0.49%`)** — bề mặt trông khá yên ả.
> - Thế nhưng ở thẻ thứ tư, **S&P 500 vừa tăng dựng đứng `+4.73%` (`+326.78` điểm) lên `7,237.17` điểm** rạng sáng nay! Đây là một **cú giật cực kỳ bất thường**: chỉ mới cuối tuần trước S&P 500 còn lao dốc trong chuỗi 7 phiên giảm liên tiếp, tự dưng đêm qua bật vọt mạnh nhất kể từ đầu năm, lý do là vì 1 tin tức gây sốc: Nvidia tái bổ nhiệm Jensen Huang làm CEO chỉ sau hơn 1 tuần từ chức.
> - Trong khi đó ở thẻ thứ ba, nội tại danh mục Việt Nam vẫn bật **viền đỏ rực cảnh báo cú sốc `FPT`**: cổ phiếu từng là 'con cưng công nghệ' đã bốc hơi **`-16.79%` chỉ trong 30 phiên**, còn **tỷ giá USD/VND vẫn neo cao ở `25,705` đồng**.
>
> *(Dừng 2 giây — Pause for impact)*
>
> Giá trị đầu tiên mà **nền tảng dữ liệu hợp nhất đa nguồn** mang lại cho anh Minh nằm ngay ở bức ảnh này: mọi biến số từ Việt Nam (`UTC+7`) đến Mỹ (`EST`) đều được chuẩn hóa múi giờ và đặt lên cùng một mặt bằng so sánh. Giữa những tín hiệu trái chiều này, câu hỏi anh Minh phải giải mã ngay trước 9 giờ sáng là: **Mốc `1,697` điểm kia là sức khỏe thật của thị trường Việt Nam — hay chỉ là một 'ảo ảnh chỉ số' đang che giấu rạn nứt cả từ bên trong lẫn bên ngoài?**"

---

## Slide 3 (03:30 – 04:45 | 1.25 phút): Hồi 1.2 — Giải Mã Cú Sập `FPT`: Điều Chỉnh Nhẹ Hay Bán Tháo Thật? *(Điểm nhấn Phần 2)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Nguyễn Thành Long** *(Phần 2 — Chất lượng dữ liệu nền sạch & trung thực)* + **Lưu Phúc Bảo** *(Phần 6 — Biểu đồ nến tuần OHLCV & Volume trên Tab 1)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Không phải nhịp điều chỉnh nhẹ: `FPT` xuyên thủng dải biên dưới về `45,000`đ với khối lượng bán đột biến `+83.2%` (`67.3 triệu` cp)"*
* **Ảnh cần chụp từ Web Dashboard (giữ nguyên `Phân tích Nghiệp vụ` $\to$ `Tab 1: Thị Trường & 5 Ngành`):**
  1. **Ảnh 3A — Nến Tuần `FPT` & Hộp nhận định kỹ thuật:**
     * *Thao tác trên Web:* Sidebar chọn `5 Năm (5Y)` $\to$ `Tab 1` $\to$ sub-tab `Diễn Biến Giá & Nến Kỹ Thuật OHLCV` $\to$ `Chọn tài sản khảo sát: FPT`, `Độ phân giải nến: Tuần (W)` $\to$ tick chọn `SMA`, `Bollinger` và `Sự kiện` $\to$ **Chụp biểu đồ nến + Volume kèm hộp `Nhận định Diễn biến Kỹ thuật` bên dưới** *(hiển thị tuần chốt `20/11/2026` đóng cửa tại `45,000.00 VND (-10.18%)`, khối lượng đột biến `67.3 triệu cp (+83.2% so với TB 20 phiên)`, thị giá lùi dưới dải dưới Bollinger Bands `47,493.51` và biến động `65.72%`)*.
* **Cách dàn lên Slide:** Đặt duy nhất **Ảnh 3A** chiếm trọn toàn bộ chiều ngang và không gian chính của Slide (không thêm chữ thừa) để khán giả tập trung hoàn toàn vào đường giá xuyên thủng dải dưới Bollinger và cột khối lượng đột biến.

### 🎙️ Lời thoại thuyết trình (Script)
> "Thấy thẻ cảnh báo đỏ **`FPT -16.79%`** trên đầu trang, câu hỏi đầu tiên một người quản lý danh mục đặt ra là: **'Cú giảm này chỉ là nhịp điều chỉnh kỹ thuật nhẹ với thanh khoản cạn dần để rũ bỏ, hay thực sự là một đợt bán tháo quyết liệt của dòng tiền lớn?'**
>
> Ngay tại **Tab 1**, anh Minh mở biểu đồ nến tuần của **FPT** lên kiểm chứng. Câu trả lời hiện ra rành mạch ngay trên đồ thị và hộp nhận định bên dưới: đường giá không chỉ rơi xuống dưới cả hai đường trung bình dài hạn mà còn **xuyên thủng dải biên dưới về mức `45,000` đồng (`-10.18%` chỉ trong 1 tuần)** — và đáng báo động nhất, cột thanh khoản đi kèm **bùng nổ lên `67.3 triệu` cổ phiếu, tăng vọt `+83.2%` so với trung bình 20 phiên**! Đó là dấu hiệu rõ ràng của lực bán chủ động từ dòng tiền lớn, chứ không phải một nhịp rung lắc thông thường.
>
> Nếu tìm hiểu, nguyên nhân khiến FPT bị xả mạnh cũng khá rõ: thực tế công ty vẫn làm ăn có lãi và tăng trưởng, nhưng vì FPT phụ thuộc nhiều vào mảng gia công phần mềm (outsource), nên khi AI làm code ngày càng mạnh, nhà đầu tư lo ngại đơn hàng tương lai bị ảnh hưởng nên ồ ạt bán ra.
>
> Xác nhận xong 'báo động đỏ là bán tháo thật' và hiểu rõ nguyên nhân phía sau, anh Minh bấm sang sub-tab tiếp theo để xem vì sao VN-Index vẫn chưa sập theo FPT."

---

## Slide 4 (04:45 – 06:15 | 1.5 phút): Hồi 1.3 — Cuộc Đảo Ngôi `FPT` vs. `VIC` & "Cái Bẫy Điểm Neo" *(Nhấn mạnh Phần 6)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Lưu Phúc Bảo** *(Phần 6 — Phân hóa 5 ngành, Base-100 / Excess Return & Cái bẫy điểm neo trên Tab 1)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"VN-Index đi ngang gần `1,700` điểm trong 1 năm qua che giấu sự phân hóa cực đoan: 4/5 mã đầu ngành đều tụt lại, riêng `VIC` bứt phá `+103.4%`"*
* **Ảnh cần chụp từ Web Dashboard (giữ nguyên `Phân tích Nghiệp vụ` $\to$ `Tab 1: Thị Trường & 5 Ngành`):**
  1. **Ảnh 4A — Bức tranh 1 năm gần nhất (`1 Năm (1Y)`):**
     * *Thao tác trên Web:* Sidebar $\to$ `Khoảng Thời Gian Khảo Sát` bấm chọn **`1 Năm (1Y)`** $\to$ tại Tab 1 chọn sub-tab `Phân Hóa Sức Mạnh & Độ Nhạy Beta 5 Ngành` $\to$ radio `Lợi suất vượt trội lũy kế vs VN-Index (Excess Return %)` $\to$ `Tiêu điểm phân tích (Focus)` chọn `Tất cả` $\to$ **Chụp biểu đồ đường kèm hộp nhận định bên dưới** *(thấy rõ chỉ có **`VIC` vượt trội `+103.4%`**, trong khi cả 4 mã còn lại đều âm: **`FPT -49.1%`**, **`HPG -17.4%`**, **`VCB -15.5%`**, **`MWG -9.7%`**)*.
  2. **Ảnh 4B — Đối chiếu dài hạn 10 năm (`Toàn Bộ Dữ Liệu (2015–Hiện tại)`):**
     * *Thao tác trên Web:* Sidebar $\to$ bấm chọn **`Toàn Bộ Dữ Liệu (2015–Hiện tại)`** $\to$ giữ nguyên sub-tab và chế độ `Excess Return %` $\to$ **Chụp biểu đồ đường** *(thấy rõ thứ tự đảo lộn hoàn toàn: **`FPT` vẫn dương `+412.2%`**, **`MWG +440.4%`**, **`HPG +361.1%`**, **`VCB +211.9%`** và **`VIC +2,087.1%`**)*.
* **Cách dàn lên Slide:** Đặt **Ảnh 4A** (bên trái, nhãn *"1 năm qua: 4/5 mã đầu ngành tụt lại, riêng VIC bứt phá +103.4%"*) và **Ảnh 4B** (bên phải, nhãn *"Nhìn 10 năm: Thứ hạng đảo chiều khi đổi điểm neo"*) song song thật thoáng mắt — chỉ giữ đúng 2 biểu đồ đối lập để tạo hiệu ứng thị giác mạnh nhất.

### 🎙️ Lời thoại thuyết trình (Script)
> "Bước sang biểu đồ **Sức mạnh Tương đối 5 Ngành (Phần 6)**, câu hỏi của anh Minh là: **'FPT bị bán tháo mạnh như vậy, nhưng tại sao VN-Index vẫn đứng vững quanh `1,700` điểm?'**
>
> Năm cổ phiếu trên màn hình là **5 mã đầu ngành tiêu biểu cho 5 nhóm ngành lớn** trên sàn: Ngân hàng (`VCB`), Công nghệ (`FPT`), Thép (`HPG`), Bất động sản (`VIC`) và Bán lẻ (`MWG`). Để nhìn rõ nhóm nào đang thắng thị trường, biểu đồ kéo phẳng VN-Index thành trục chuẩn `0%` ở giữa: đường nào nằm trên là vượt trội thị trường, đường nào nằm dưới là tụt hậu.
>
> Và trên **ảnh bên trái — khung thời gian `1 năm gần nhất`** — sự phân hóa hiện ra rất gắt:
> - Suốt 1 năm qua, VN-Index chỉ nhích nhẹ `+1.75%`. Nhưng trong 5 mã đầu ngành này, **chỉ duy nhất `VIC` bứt phá hơn gấp đôi (`+103.4%` vượt trội chỉ số)** — đóng vai trò đầu tàu giữ nhịp cho chỉ số chung.
> - Trong khi đó, **cả 4 mã đại diện còn lại đều tụt lại phía sau thị trường** — nặng nhất là **`FPT` giảm tới `-49.1%`**, theo sau là Thép (`HPG -17.4%`), Ngân hàng (`VCB -15.5%`) và Bán lẻ (`MWG -9.7%`).
>
> Thế nhưng khi anh Minh bấm chuyển bộ lọc sang **khung 10 năm ở ảnh bên phải**, toàn bộ thứ hạng lập tức đảo chiều: `FPT` từ kẻ đội sổ lại hiện lên ở nhóm tăng `+412%`! Đó chính là **'Cái bẫy điểm neo'**: chỉ cần chọn ngày bắt đầu khác đi, bức tranh thắng – thua thay đổi hoàn toàn!"

---

## Slide 4B — Phần Nói Thêm Trước Khi Tiếp Tục (06:15 – 07:00 | 0.75 phút): Giải Mã Cú Lội Ngược Dòng Của `VIC` (Vingroup)
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Lưu Phúc Bảo** *(Phần 6 — Nến tuần `VIC` & kỹ thuật Focus + Context trên Tab 1)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Sau nhiều năm đi ngang vì gánh vốn cho VinFast, `VIC` bứt tốc nhờ các đại dự án bất động sản và xe điện khởi sắc"*
* **Ảnh cần chụp từ Web Dashboard (ngay tại `Phân tích Nghiệp vụ` $\to$ `Tab 1: Thị Trường & 5 Ngành`):**
  1. **Ảnh 4B-1 — Nến Tuần `VIC` trong 5 năm (`Diễn Biến Giá & Nến Kỹ Thuật OHLCV`):**
     * *Thao tác trên Web:* Sidebar chọn `5 Năm (5Y)` $\to$ `Tab 1` $\to$ sub-tab `Diễn Biến Giá & Nến Kỹ Thuật OHLCV` $\to$ `Chọn tài sản khảo sát: VIC`, `Độ phân giải nến: Tuần (W)` $\to$ tick chọn `SMA` $\to$ **Chụp biểu đồ nến + Volume** *(thấy rõ giai đoạn trũng thấp kéo dài trước đây và nhịp bứt phá dựng đứng giai đoạn 2025–2026)*.
  2. **Ảnh 4B-2 — Đường `VIC` nổi bật trên nền xám (`Focus + Context`):**
     * *Thao tác trên Web:* Giữ khung `5 Năm (5Y)` $\to$ vào sub-tab `Phân Hóa Sức Mạnh & Độ Nhạy Beta 5 Ngành` $\to$ tại `Tiêu điểm phân tích (Focus)` bấm chọn **`VIC`** $\to$ **Chụp nhanh biểu đồ** *(các mã còn lại tự động chuyển xám, chỉ duy nhất đường `VIC` bật đỏ nổi bật)*.
* **Cách dàn lên Slide:** Đặt **Ảnh 4B-1** (bên trái) và **Ảnh 4B-2** (bên phải) song song ngang nhau với kích thước lớn (~49% mỗi bên, không chèn thêm chữ thừa trên slide); phần giải thích nguyên nhân (giai đoạn trũng gánh vốn VinFast và nhịp bứt phá nhờ xe điện + đại dự án BĐS) được truyền đạt trực tiếp qua lời thoại.

### 🎙️ Lời thoại thuyết trình (Script)
> "Trước khi đi tiếp sang phần phân tích rủi ro, có một điểm khá thú vị mình muốn nói thêm về **`VIC`** — tại sao cổ phiếu này lại lội ngược dòng mạnh như vậy trong khi nhiều mã lớn khác đi xuống?
>
> Nhìn lên biểu đồ 5 năm của `VIC`, anh Minh thấy ngay hai giai đoạn trái ngược hẳn nhau. Mấy năm trước, `VIC` từng đi ngang và chịu áp lực rất nặng ở vùng đáy vì cả tập đoàn phải dồn vốn gánh lỗ cho mảng xe điện VinFast trong giai đoạn đầu tốn kém. Nhưng bước sang giai đoạn gần đây, mọi thứ đảo chiều nhờ hai động lực: doanh số xe điện VinFast bán tốt hơn giúp thị trường bớt lo gánh nặng vốn cho công ty mẹ, đồng thời các đại dự án bất động sản như Ocean Park 2, Ocean Park 3, Global Gate bàn giao mang về lãi lớn."

---

## Slide Phụ (Nói thêm ~30 giây sau Slide 4B): Góc Nhìn Kinh Tế — Vì Sao Vingroup Dồn Toàn Lực Cho VinFast?
> 👤 **Thành viên phụ trách chuyên môn:** **Lưu Phúc Bảo** *(Storytelling mở rộng ngoài lề)*.

### 🖥️ Chỉ dẫn thiết kế Slide (Slide minh họa ngoài lề — không cần chụp từ Web)
* **Good Title (đặt trên đỉnh Slide):** *"Không có nền kinh tế nào đi xa nếu chỉ dựa vào đất đai: Cú đặt cược vào sản xuất công nghệ cao"*
* **Bố cục 2 cột tối giản:**
  * **Cột trái (3 ý chính ngắn gọn):**
    * Rút khỏi mảng bán lẻ (`VinMart`), dừng sản xuất điện thoại (`VinSmart`) để dồn toàn bộ nguồn lực cho **`VinFast`**.
    * Chấp nhận giai đoạn cổ phiếu `VIC` chịu áp lực nặng trong ngắn hạn để theo đuổi công nghiệp sản xuất.
    * Tín hiệu tích cực cho nền kinh tế thực, thay vì chỉ xoay quanh bất động sản thuần túy.
  * **Cột phải (QR Code + Link Clip tham khảo):**
    * *Video:* **"Vì Sao Vingroup Trở Thành Thế Lực Kinh Tế Số 1 Việt Nam?"** (*CD Media - Why?*)
    * *Link:* `https://www.youtube.com/watch?v=sUwAxH-1jFk`

### 🎙️ Lời thoại thuyết trình (Script)
> "Em có gắn ở đây một clip phân tích rất hay về việc tại sao Vingroup dồn toàn lực cho VinFast. Thực sự mình thấy góc nhìn này rất ý nghĩa: không có nền kinh tế nào phát triển bền vững nếu chỉ dựa vào đất đai hay phân lô bán nền, nên việc một doanh nghiệp lớn dám đánh đổi ngắn hạn để làm công nghiệp công nghệ cao là điều rất tích cực cho Việt Nam. Liệu chúng ta có thể chuyển dịch từ thâm dụng tài nguyên đất đai sang thâm dụng công nghệ? Thế giới đã nhìn thấy SamSung làm được, nhưng cũng chứng kiến Evergrande sụp đổ vì đòn bẩy quá lớn. Vingroup đang đứng ngay giữa lằn ranh đó. Trong canh bạc này, không chỉ ông Vượng mà cả nền kinh tế Việt Nam đang dõi theo từng bước lăn bánh của VinFast. Thầy và các bạn có thể xem thêm qua link trên slide sau buổi hôm nay ạ.
>
> Giờ mình quay lại mạch chính."

---

## Slide 5 (07:00 – 09:00 | 2.0 phút): Hồi 1.4 — "ADN Rủi Ro" 5 Ngành & Ảo Tưởng Bình Quân *(Nhấn mạnh Phần 6)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Lưu Phúc Bảo** *(Phần 6 — Market/FX Beta 5 ngành, Tương quan lăn 60 phiên & Phân phối Violin đuôi béo trên Tab 1)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Bất kể chọn mốc ngày nào, HPG & MWG nhạy tỷ giá nhất, còn phân phối lợi suất đang ẩn chứa 'đuôi béo' cực đoan"*
* **Ảnh cần chụp từ Web Dashboard (ở `Phân tích Nghiệp vụ` $\to$ `Tab 1: Thị Trường & 5 Ngành`, Sidebar chọn `5 Năm (5Y)` hoặc `Toàn Bộ Dữ Liệu (2015–Hiện tại)`):**
  1. **Ảnh 5A — Cột Beta Kép (`Market Beta` & `FX Beta` 5 Ngành):**
     * *Thao tác trên Web:* Giữ khung `5 Năm (5Y)` trên Sidebar, tại sub-tab `Phân Hóa Sức Mạnh & Độ Nhạy Beta 5 Ngành` cuộn xuống mục `Ma trận Độ nhạy Vĩ mô & Hệ số Beta Thị trường (5 Nhóm Ngành)` $\to$ **Chụp riêng biểu đồ cột kép `1. Độ nhạy Market Beta (VNI) & FX Beta (USD/VND)` ở bên trái** *(không lấy Heatmap tương quan vĩ mô bên phải)*.
  2. **Ảnh 5B — Tương quan lăn `VNINDEX vs SP500`:**
     * *Thao tác trên Web:* Giữ khung `5 Năm (5Y)` trên Sidebar, cuộn xuống khu vực `Phân tích Chuyên sâu`, cột trái `Tương Quan Đa Tài Sản` $\to$ chọn `Cửa sổ lăn tương quan (W): 60` $\to$ mở sub-tab `Tương quan Lăn`, chọn `Tài sản 1: VNINDEX`, `Tài sản 2: SP500` $\to$ **Chụp biểu đồ đường** *(chỉ rõ 2 nhịp tụt âm mạnh vào cuối năm 2022 và cuối năm 2025)*.
  3. **Ảnh 5C — Phân phối đuôi dày (`Violin Chu kỳ`):**
     * *Thao tác trên Web:* Tại cột phải `Phân Phối & Rủi Ro Đuôi` (chọn `Toàn Bộ Dữ Liệu (2015–Hiện tại)` trên Sidebar để thấy đủ 4 chu kỳ, tài sản `VNINDEX`), mở sub-tab `Violin Chu kỳ` $\to$ **Chụp biểu đồ Violin 4 chu kỳ** *(kèm xem nhanh số ở sub-tab `Bảng Thống kê Bậc cao` để ghi nhớ ý chính: `CVaR 95% Covid: -4.04% | Độ nhọn Kurtosis giai đoạn gần đây tăng vọt lên 7.87`)*.
* **Cách dàn lên Slide:** Bố cục 3 ảnh sạch chữ (bỏ khối tóm tắt chữ để nhường không gian cho biểu đồ): nửa trên đặt **Ảnh 5A** căn giữa; nửa dưới đặt **Ảnh 5B** (trái) và **Ảnh 5C** (phải) song song cùng chiều cao.

### 🎙️ Lời thoại thuyết trình (Script)
> "Để thoát khỏi 'cái bẫy chọn mốc ngày', anh Minh mở **bảng đo mức độ nhạy của 5 ngành trong suốt 5 năm qua** ở nửa trên slide — tức xem **khi thị trường chung rung lắc hoặc tỷ giá tăng nóng, từng ngành phản ứng mạnh hay yếu đến đâu**:
> - **Thép (`HPG`) và Bán lẻ (`MWG`)** là hai nhóm **nhạy hơn thị trường chung** (hệ số thị trường trên `1.0`: thị trường lên thì bứt mạnh, nhưng khi thị trường xấu cũng rơi sâu hơn). Đáng ngại hơn, cột tỷ giá của hai nhóm này lại **âm sâu nhất (`-0.39` và `-0.38`)** — **cứ mỗi lần USD tăng nóng thì hai nhóm này dễ hụt hơi nhất**, do áp lực chi phí nhập khẩu ở Thép và sức mua suy yếu ở Bán lẻ.
> - Ngược lại, **FPT** bình thường thuộc nhóm **'điềm tĩnh' hơn thị trường**. Vì vậy, việc một cổ phiếu vốn ít biến động như FPT lại sập tới `-49%` trong năm qua cho thấy đây là cú sốc bất thường, không thể xem nhẹ.
> - Tương tự, **VCB** là mã ít biến động theo thị trường nhất (`0.69`) vì là ngân hàng đầu ngành có 75% vốn Nhà nước, nên ít bị bán tháo hơn.
>
> Nhìn xuống hai biểu đồ phía dưới của Tab 1, anh Minh bóc trần thêm hai 'ảo tưởng' nguy hiểm:
> - **Ảnh dưới bên trái (Tương quan lăn 60 phiên):** đập tan suy nghĩ 'Mỹ xanh là Việt Nam xanh'! Hai lần đường này cắm sâu xuống vùng âm — **cuối 2022** vì ở Việt Nam thì cú sốc trái phiếu nội địa (bà Trương Mỹ Lan) và ở Mỹ tăng do lạm phát dollar giảm, và **cuối 2025 (`-0.30`)** quanh sự kiện **FTSE nâng hạng chứng khoán Việt Nam từ Thị trường Cận biên lên Thị trường Mới nổi Thứ cấp**. Ngược lại, biểu đồ còn lộ rõ **hai cột nhọn giữa năm 2025**: **đầu tháng 4/2025** tương quan vọt thẳng lên **`+0.49`** rồi giật xuống còn **đầu tháng 7/2025** chạm đáy **`-0.30`** rồi sau đó lại giật lên, lý do là vì 2 mốc này gắn với gã đàn ông có thể nói là nguy hiểm và khó lường nhất thế giới hiện đại - Donald Trump - đây chính là hai mốc thời gian mà ông Trump áp thuế quan lên hàng hóa Việt Nam.
> - **Ảnh dưới bên phải (Biểu đồ phân phối 4 chu kỳ):** bóc trần một sự thật đáng ngại của giai đoạn **`2024–2026`**. Nhìn trung bình mỗi ngày VN-Index chỉ nhích quanh **`+0.045%`** rất hiền, nhưng chiếc 'đàn violin' ở chu kỳ gần nhất lại có thân hẹp và **hai đầu kéo dài cực đoan nhất trong cả 10 năm qua** (độ nhọn vượt cả thời Covid). Điều đó cảnh báo anh Minh: thị trường bây giờ có thể bình lặng nhiều ngày quanh `1,697` điểm, nhưng sẵn sàng tung ra những phiên giật sốc bất ngờ khiến danh mục trở tay không kịp.
>
> Để không bị đánh lừa bởi những nhịp tăng giảm thất thường đó, anh Minh bấm sang **Tab 2** để kiểm tra hai quy luật: **Tháng 11–12 thường có sóng mùa vụ kéo thị trường lên hay không — và mỗi khi vĩ mô xoay trục, biến số nào thực sự bị 'bẻ gãy' đầu tiên?**"

---

## Slide 6 (09:00 – 11:30 | 2.5 phút): Hồi 2.1 — Cơn Sóng Ngầm: Xu Thế Thực & Điểm Gãy Tỷ Giá *(Điểm nhấn Phần 4)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Nguyễn Minh Tuấn** *(Phần 4 — Phân rã Robust STL 4 tầng & Kiểm định gãy cấu trúc Chow Test trên Tab 2)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Khi Fed tăng lãi suất và khủng hoảng trái phiếu nổ ra, Tỷ giá USD/VND mới là biến số bị 'bẻ gãy cấu trúc' dữ dội nhất"*
* **Ảnh cần chụp từ Web Dashboard (ở `Phân tích Nghiệp vụ` $\to$ `Tab 2: Phân Rã STL & Cú Sốc Lịch Sử`):**
  1. **Ảnh 6A — Biểu đồ Phân rã 4 tầng:**
     * *Thao tác trên Web:* `Chọn chỉ số chuỗi thời gian khảo sát: VNINDEX`, `Chọn loại biểu đồ chuyên sâu: 1. Biểu đồ 4 panels Phân rã Robust STL (Observed, Trend, Seasonal, Residual)` $\to$ **Chụp biểu đồ 4 tầng**.
  2. **Ảnh 6B — Bảng Kiểm định Điểm gãy Cấu trúc (Chow Test):**
     * *Thao tác trên Web:* Cuộn xuống đáy Tab 2, bấm mở expander `Xem Bảng Tổng Hợp Kiểm Định Điểm Gãy Cấu Trúc Chow Test (3 Sự Kiện Lịch Sử)` $\to$ **bấm vào tiêu đề cột `F-Statistic` để sắp xếp giảm dần** *(đưa các dòng điểm gãy mạnh nhất lên đầu: `USDVND 25.53`, `USDVND 24.29`, `SP500 9.59`, `VN_RATE 6.03`)* $\to$ **Chụp phần đầu bảng (Top 6–8 dòng)**.
* **Cách dàn lên Slide:** Đặt **Ảnh 6A** bên trái (chiếm ~55% chiều ngang), **Ảnh 6B** bên phải (khoanh khung đỏ quanh 2 dòng đầu `USDVND` `F = 25.53` và `24.29`).

### 🎙️ Lời thoại thuyết trình (Script)
> "Mở **Tab 2 (Phần 4)** — soi **bức ảnh bên trái**, câu hỏi đầu tiên có ngay lời giải: khi bóc tách `VN-Index` làm 4 lớp, **đường xu thế dài hạn vẫn hướng lên**; thậm chí tính trung bình 10 năm, **yếu tố mùa vụ tháng 11–12 còn thấp hơn đường xu thế khoảng `40–57` điểm** chứ không hề đẩy giá lên ảo. Thế nhưng nhìn xuống tầng đáy, phần nhiễu lại bật lên **những gai giật cực mạnh (tới `±389` điểm)** đúng vào các giai đoạn biến động lớn.
>
> Vậy câu hỏi thứ hai là: **những gai giật đó bắt nguồn từ biến số nào đầu tiên — và mức tỷ giá `25,705` đồng sáng nay có đáng lo không?** Anh Minh nhìn sang **bảng bên phải**, soi lại 'hồ sơ' 3 biến cố lớn nhất 10 năm qua (*Covid-19 tháng 3/2020*, *Fed tăng lãi suất tháng 3/2022* và *Khủng hoảng trái phiếu tháng 10/2022*):
> - Khi sắp xếp từ cao xuống thấp, hai dòng đầu bảng đều gọi tên **Tỷ giá `USD/VND`** với điểm gãy vọt lên **`25.53`** và **`24.29`** — cao áp đảo phần còn lại — xếp trên cả cú gãy của **S&P 500 (`9.59`)** và **lãi suất điều hành Việt Nam (`6.03`)**!
>
> Thông điệp rút ra rất dễ hiểu: **Đừng chỉ nhìn mỗi `VN-Index` — chính tỷ giá `USD/VND` mới là chỗ 'phát tín hiệu báo động' sớm và mạnh nhất mỗi khi Mỹ đổi lãi suất hay thị trường có bão.** Và sáng nay 24/11/2026, tỷ giá vẫn đang đứng cao ở mức `25,705` đồng! Vậy mức tỷ giá này cùng những biến động từ Mỹ sẽ kéo `VN-Index` đi đâu trong thời gian tới? Anh Minh mở ngay **Tab 3** để tìm lời giải!"

---

## Slide 7 (11:30 – 14:30 | 3.0 phút): Hồi 2.2 — Bản Đồ Quyền Lực: ~42% Biến Động Đến Từ Vĩ Mô & Quốc Tế *(Điểm nhấn Phần 5)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Đỗ Hồng Đức** *(Phần 5 — Hệ VAR Ngày/Tháng, Fan Chart bất định, Ma trận Granger & Phân rã rủi ro FEVD trên Tab 3)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Ngắn hạn chịu sóng từ Wall Street ở phiên kế tiếp; trung hạn ~39% rủi ro đến từ quốc tế (`~42%` ngoài nội tại)"*
* **Ảnh cần chụp từ Web Dashboard (ở `Phân tích Nghiệp vụ` $\to$ `Tab 3: Mô Hình VAR & Fan Chart`, chế độ `Lambda Live 2025–2026`):**
  1. **Ảnh 7A — `1. Fan Chart Dự Báo Đa Biến` ngắn hạn hiện tại (12 phiên tới từ `23/11/2026`):**
     * *Thao tác trên Web:* Chọn `Tần suất mô hình VAR/VARX: Mô hình Thị trường Ngày (6 biến - Daily Market VAR)`, `Biến đích dự báo: VNINDEX` $\to$ **Chụp riêng biểu đồ Fan Chart** *(hiển thị hành lang tin cậy 80% / 95% mở rộng từ `1,585` đến `1,880` điểm, dự báo trung tâm `1,726`)*.
  2. **Ảnh 7B — `3. Ma Trận Nhân Quả Granger` (`Daily Market VAR`):**
     * *Thao tác trên Web:* Giữ nguyên `Mô hình Thị trường Ngày (6 biến - Daily Market VAR)`, cuộn xuống mục `3. Ma Trận Nhân Quả Granger` $\to$ **Chụp riêng Heatmap Granger** *(làm nổi bật **ô màu vàng sáng ghi `0` ($p < 0.001$) tại hàng `SP500` – cột `VNINDEX`**)*.
  3. **Ảnh 7C — `2. Phân Rã Phương Sai Sai Số Dự Báo (FEVD)` trung hạn 12 tháng (`2015–09/2026`):**
     * *Thao tác trên Web:* Đổi `Tần suất mô hình VAR/VARX` sang `Mô hình Vĩ mô Tháng (11 biến - Monthly Macro VARX)`, `Biến đích dự báo: VNINDEX` $\to$ cuộn xuống mục `2. Phân Rã Phương Sai Sai Số Dự Báo (FEVD)` $\to$ **Chụp biểu đồ vùng xếp chồng 100%** *(làm nổi bật 3 dải màu đóng góp lớn nhất từ quốc tế: `S&P 500: 20.7%`, `DXY: 8.5%`, `OIL_WTI: 5.3%`)*.
* **Cách dàn lên Slide:** Hàng trên đặt **Ảnh 7A** (Fan Chart ngang rộng) căn giữa; hàng dưới đặt **Ảnh 7B** (Granger ngắn hạn, trái) và **Ảnh 7C** (FEVD 12 tháng, phải) song song cùng kích thước, kèm 1 dòng tóm tắt ngắn dưới mỗi cột.

### 🎙️ Lời thoại thuyết trình (Script)
> "Mở **Tab 3 — Mô hình Đa biến & Dự báo Bất định (Phần 5)**, anh Minh lập tức có hai bức ảnh cốt lõi cho cuộc họp lúc 9:00 giờ:
>
> **Thứ nhất, ở hàng trên là Biểu đồ Quạt Bất định (Fan Chart) cho 12 phiên sắp tới:** Thay vì đoán bừa một con số duy nhất kiểu *'ngày mai tăng hay giảm bao nhiêu điểm'*, hệ thống vẽ cả một vùng xác suất mở rộng từ **`1,585` đến `1,880` điểm**. Chỉ cần nhìn vào **mép dưới `1,585` điểm**, anh Minh biết ngay trong kịch bản xấu nhất 2 tuần tới thị trường có thể rơi thêm khoảng `6.6%` — từ đó tính trước xem cần giữ cổ phiếu hay bán cổ phiếu lấy tiền mặt để quỹ không lỗ quá giới hạn. Ví dụ rất đơn giản để hình dung: giả sử Quỹ đang cầm **`100 tỷ`** gồm `80%` cổ phiếu và `20%` tiền mặt, với **mức lỗ tối đa cho phép trong 2 tuần là `4 tỷ` (`4%`)**. Nếu giữ nguyên `80 tỷ` cổ phiếu mà thị trường rơi `-6.6%`, quỹ sẽ mất `80 × 6.6% ≈ 5.3 tỷ` — **vượt trần cho phép**. Nhờ thấy trước mép dưới `1,585`, anh Minh tính ngay `4 / 6.6% ≈ 60 tỷ`, tức cần **hạ tỷ trọng cổ phiếu từ `80%` xuống `60%`** (chốt bớt `20 tỷ` sang tiền mặt) để dù kịch bản xấu nhất xảy ra, mức lỗ vẫn nằm gọn trong giới hạn `4 tỷ`. Và nhìn xuống **Ma trận Nhân quả Granger ở ảnh dưới bên trái**: tại ô giao giữa hàng **`SP500`** và cột **`VNINDEX`**, hệ thống tô **màu vàng sáng nhất ghi `0`** (`p < 0.001`) — bằng chứng cho thấy mỗi cú giật của Wall Street đều tạo sóng truyền thẳng sang sàn HOSE ngay trong những phiên kế tiếp!
>
> **Thứ hai, ở ảnh dưới bên phải là Biểu đồ Phân rã Rủi ro trung hạn 12 tháng:** Đây là con số đắt giá nhất sáng nay. Riêng bộ ba toàn cầu gồm **S&P 500 (`20.7%`)**, **Đồng USD (`8.5%`)** và **Giá dầu thô (`5.3%`)** đã giải thích tới **hơn 34%** biến động của VN-Index; tính chung các biến quốc tế chiếm **`~39%`** (và toàn bộ yếu tố vĩ mô ngoài nội tại thị trường chiếm gần **`42%`**). Nói cách khác, dù doanh nghiệp Việt làm ăn tốt đến đâu, gần **4 phần 10 nhịp lên xuống trong một năm tới vẫn do sóng gió bên ngoài biên giới quyết định**. Điều này phản ánh đúng đặc trưng của một **thị trường mới nổi có độ mở kinh tế cao** như Việt Nam: nếu trong vài phiên đầu thị trường vẫn vận động phần lớn theo dòng tiền nội, thì càng kéo dài ra chân trời 12 tháng, **chu kỳ tài chính toàn cầu càng ngấm sâu và chi phối gần một nửa phương sai rủi ro danh mục** — buộc người quản lý quỹ phải quản trị từ tầng vĩ mô thay vì chỉ soi báo cáo từng doanh nghiệp.
>
> Vậy câu hỏi cuối cùng và quan trọng nhất với anh Minh là: **Nếu những cú sốc bên ngoài này tiếp tục cộng hưởng trong những tháng tới, danh mục của Quỹ sẽ chịu sát thương bao nhiêu?**"

---

## Slide 8 (14:30 – 18:00 | 3.5 phút): Hồi 3.1 — Phòng Thí Nghiệm Khủng Hoảng *What-if* & Mạng Lưới Rủi Ro *(Điểm nhấn Phần 7 + Demo Web)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Trần Quang Huy** *(Phần 7 — Mạng lưới PyVis, Động cơ What-if `<35ms` & Phanh cảnh báo `>3x` trên Tab 4)* + **Nguyễn Hữu Dũng** *(Phần 8 — Hỗ trợ vận hành demo Web)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Từ 16 đường dẫn rủi ro thực, cú sốc Fed + tỷ giá khả thi làm VN-Index giảm `-7.36%` sau 12 tháng; vượt ngưỡng chuẩn, hệ thống tự bật phanh cảnh báo"*
* *(Khuyến nghị: Dán sẵn 2 ảnh chính + 1 ảnh cắt đối chứng nhỏ bên dưới lên Slide 8 để đảm bảo an toàn, đồng thời mở sẵn Tab 4 trên trình duyệt nếu muốn demo kéo thanh trượt LIVE!)*
* **Ảnh cần chụp từ Web Dashboard (ở `Phân tích Nghiệp vụ` $\to$ `Tab 4: Giả Lập What-if & PyVis Network`):**
  1. **Ảnh 8A — Mạng lưới Lan truyền Rủi ro (`Mạng lưới rủi ro`):**
     * *Thao tác trên Web:* Mở sub-tab `Mạng lưới rủi ro`, giữ thanh lọc `p <= 0.05 (Chuẩn)` $\to$ kéo nhẹ các nút cho thoáng nếu cần $\to$ **Chụp đồ thị mạng lưới PyVis** *(nổi bật `16/110` đường dẫn có ý nghĩa thống kê, nút phát tán lớn như `OIL_WTI`, `VN_RATE`, `FEDFUNDS` và mũi tên dẫn truyền trực tiếp rõ nét nhất vào `VNINDEX` ở ngưỡng chuẩn là `FEDFUNDS` với `p = 0.022`)*. *(Ghi chú cạnh hình: "Lọc 16/110 đường dẫn thực sự có ý nghĩa | Trực tiếp vào VN-Index (p <= 0.05): FEDFUNDS (`p = 0.022`)").*
  2. **Ảnh 8B — Kịch bản Khả thi 2026 trên `What-if & Fan Chart` (`-7.36%`, không vượt ngưỡng):**
     * *Thao tác trên Web:* Tại hộp điều khiển trên cùng, giữ `Kịch bản mẫu` ở **`Đường Cơ Sở (Baseline / Policy Neutral)`**, `Tài sản quan sát: VN-Index`, `Kỳ hạn mô phỏng: 12`. Đảm bảo chưa bấm `Nạp Cú Sốc Thực Tế` (nếu trước đó đã bấm thì nhấn `F5` tải lại trang để mọi thanh trượt về `0.0`), rồi kéo đúng **3 thanh trượt** theo bước chỉnh sẵn trên UI: `Lãi suất điều hành Fed (FEDFUNDS) = +0.25` điểm %, `Tỷ giá Hối đoái USD/VND = +1.5%`, `Chỉ số Sức mạnh Đồng USD (DXY) = +2.0%` *(giữ `VN_RATE = 0.00`, `OIL_WTI = 0.0`)* $\to$ **Chụp trọn cụm gồm: 4 thẻ KPI kết quả** (`-7.36%`, `9 tháng`, từ `2,007` xuống `1,859 điểm`) **và biểu đồ `What-if & Fan Chart` sạch sẽ (không có hộp cảnh báo vàng)**.
  3. **Ảnh 8C (Ảnh cắt nhỏ đối chứng ở góc dưới) — Phanh an toàn khi thử kịch bản cực đoan (`Fed Diều Hâu`):**
     * *Thao tác trên Web:* Chọn `Kịch bản mẫu` $\to$ **`Kịch bản Fed Diều Hâu Quyết Liệt (Hawkish Fed 2022)`** $\to$ **Chụp cắt gọn phần Hộp cảnh báo màu vàng** (*"Cú sốc vượt xa mức bất ngờ thường gặp trong một tháng: Lãi suất điều hành Fed (FEDFUNDS) (gấp 10.9 lần)..."*) kèm thẻ KPI `-27.10%` để gắn thành ô đối chứng nhỏ ngay dưới Ảnh 8B.
* **Cách dàn lên Slide:** **Ảnh 8A** bên trái (chiếm ~42% chiều ngang, nhãn *"Bước 1: Truy tìm đường truyền rủi ro"*); **Ảnh 8B** bên phải (chiếm ~58% chiều ngang, nhãn *"Bước 2: Định lượng kịch bản khả thi (-7.36%)"*) và gắn **Ảnh 8C** ở góc phải bên dưới kèm chú thích *"Giới hạn tuyến tính: kéo quá ngưỡng (>3x), hệ thống tự bật thẻ vàng cảnh báo"*.

### 🎙️ Lời thoại thuyết trình (Script)
> "Để trả lời câu hỏi đó trong 15 phút chuẩn bị buổi sáng, anh Minh bước sang hồi kết trên **Tab 4 — Phòng thí nghiệm Giả lập Kịch bản & Mạng lưới Rủi ro (Phần 7)**!
>
> Trước hết, nhìn vào **Mạng lưới Rủi ro ở ảnh bên trái** để truy tìm gốc rễ ngoại sinh đằng sau `S&P 500` và `~42%` rủi ro vĩ mô ở Slide 7. Nếu `S&P 500` giống như con sóng đập ngay vào HOSE trong vài phiên hoặc ngay trong tháng đó, thì khi soi xem **biến số ngoại sinh nào từ tháng trước vẫn còn dư âm ngấm sang tháng sau**, hệ thống lọc từ `110` cặp xuống đúng **`16` đường dẫn có ý nghĩa (`p <= 0.05`)**. Qua đó thấy rõ trong nhóm yếu tố bên ngoài: **Giá dầu (`OIL_WTI`)** chủ yếu truyền qua kênh lạm phát và sản xuất — điều này hoàn toàn khớp với thực tế vì xăng dầu là chi phí đầu vào trực tiếp của vận tải, nhà máy và rổ giá tiêu dùng trước khi lan tới chính sách tiền tệ — còn **`Lãi suất Fed` là tín hiệu vĩ mô dẫn truyền trực tiếp rõ nét nhất vào `VN-Index` (`p = 0.022`)** *(ngay sát sau đó ở ngưỡng `p = 0.068` là sức mạnh đồng USD `DXY`)*.
>
> **Kết luận thực tế rất rõ:** bên cạnh `~58%` động lực nội tại trong nước, nếu muốn dự phòng phần rủi ro từ bên ngoài cho 6–12 tháng tới — ngắn hạn canh `S&P 500`, còn trung hạn anh Minh phải kiểm tra từ **"van đầu nguồn" là Lãi suất Fed và đồng USD**. Vì vậy, anh Minh kéo 3 thanh trượt ở **ảnh bên phải** để thử một **kịch bản căng thẳng** nhưng hoàn toàn khả thi trên mặt bằng tỷ giá `25,705` đồng sáng nay: giả sử **Fed nhích hoặc giữ diều hâu `+0.25` điểm %**, **đồng USD (`DXY`) tăng `+2.0%`** và **tỷ giá `USD/VND` chịu áp lực tăng thêm `+1.5%`**.
> - Chỉ trong tích tắc, đường dự báo màu đỏ tách xuống dưới đường cơ sở màu xám: **4 thẻ tóm tắt cho ngay con số định lượng đáng tin cậy để mang vào phòng họp — `VN-Index` chiết khấu `-7.36%` sau 12 tháng** (từ vùng `2,007` về `1,859` điểm) và thị trường cần **`9 tháng`** để hấp thụ hết cú sốc.
>
> Và để Hội đồng thấy ranh giới trung thực của mô hình, mời Thầy nhìn vào **ô đối chứng nhỏ ở góc dưới**: nếu người dùng thử bấm kịch bản quá khứ cực đoan như **`Fed Diều Hâu 2022`** (`+1%` lãi suất dồn vào một tháng — gấp **`10.9 lần`** độ bất ngờ bình thường, kéo chỉ số xuống `-27.10%`), hệ thống **không mù quáng đưa con số đó ra dọa**, mà lập tức bật **hộp cảnh báo màu vàng** nhắc mô hình tuyến tính không còn đủ tin cậy ở vùng sốc quá lớn. Ranh giới rành mạch giữa **mức rủi ro khả thi (`-7.36%`)** và **cảnh báo quá giới hạn (`-27.10%`)** chính là cơ sở định lượng vững vàng nhất để anh Minh bước vào phòng họp lúc 9:00 giờ!"

---

## Slide 9 (18:00 – 20:00 | 2.0 phút): Hồi 3.2 — Quyết Định 9:00 Sáng (`CHANGE`) & Lời Kết
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Lưu Phúc Bảo** *(Tổng hợp Storytelling `CHANGE` & điều phối kết nối)* — **Đỗ Hồng Đức (P5)**, **Trần Quang Huy (P7)** nắm lại các ngưỡng số liệu hành động (`1,585`đ, `-7.36%`, `Beta`).

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"9:00 sáng: Không mua đuổi nhịp bật từ Wall Street — Ba quyết định tái cơ cấu và phòng thủ ở vùng rủi ro `~7%`"*
* **Thành phần hiển thị trên Slide (không dùng ảnh chụp):**
  * Bố cục **3 cột song song**, mỗi cột gồm 1 nhãn số liệu neo ở đỉnh (`FPT -16.79% (30 phiên)`, `Tỷ giá 25,705đ`, `What-if -7.36% (9 tháng)`) đặt ngay trên **3 Thẻ Hành Động Rõ Ràng (*Call to Action*)**:
    1. **Không FOMO theo `S&P 500 +4.73%` & cơ cấu mã gãy nền:** Tuyệt đối không giải ngân đuổi khi HOSE mở cửa theo tin Nvidia vì nền `1,697` điểm đang lệch vào `VIC (+103.4%)`; **tận dụng nhịp hồi kỹ thuật để hạ tỷ trọng `FPT`** *(sau cú bán tháo bất thường `-16.79%` trong 30 phiên, kém thị trường `-49.1%` 1 năm dù vốn ít biến động)* nếu chưa có dòng tiền xác nhận đáy.
    2. **Giảm tỷ trọng nhóm nhạy Tỷ giá (`HPG`, `MWG`) & siết hạn mức cổ phiếu:** Bán bớt nhóm có FX Beta âm sâu (`HPG -0.39`, `MWG -0.38`) khi `USD/VND` neo `25,705`đ; **giữ tỷ trọng thận trọng với `VCB`** (`Beta 0.69`, phòng thủ tương đối tốt hơn mặt bằng chung) và **không đẩy tỷ trọng cổ phiếu quá cao** trước phân phối đuôi béo dễ giật sốc.
    3. **Nâng tỷ trọng tiền mặt, đề phòng kịch bản giảm `~7%` theo "3 đèn cảm biến":** Giữ lượng tiền mặt ở mức an toàn để vừa hạn chế thiệt hại nếu thị trường lùi **`~6.6% – 7.4%`** *(mép dưới Fan Chart `1,585` điểm & kịch bản What-if `-7.36%`)*, vừa có sẵn sức mua chủ động; kiểm tra bộ ba **`S&P 500`**, **`FEDFUNDS`** và **`USD/VND`** trên Dashboard trước mọi lệnh giải ngân mới.
* **Dòng kết ngắn ở đáy slide:** *"Dữ liệu cho ta sự thật (`Explain`). Trực quan cho ta góc nhìn (`Enlighten`). Câu chuyện kết nối cả hai để tạo ra **Hành Động (`CHANGE`)**."*

### 🎙️ Lời thoại thuyết trình (Script)
> "Với bức tranh đầy đủ chỉ sau **15 phút** nhìn xuyên suốt từ Dashboard, đúng **9:00 sáng**, anh Minh bước vào phòng họp Ủy ban Đầu tư — không còn mơ hồ trước bảng điện xanh đỏ, mà chốt **ba quyết định hành động dứt khoát (`CHANGE`)**:
> 1. **Không mua đuổi nếu sáng nay HOSE bật xanh theo cú giật `+4.73%` của S&P 500:** Nền `1,697` điểm đang được giữ chủ yếu bởi đầu tàu `VIC`, trong khi nội tại phân hóa mạnh. Thay vì giải ngân theo tin, tận dụng nhịp hồi kỹ thuật để **hạ bớt tỷ trọng `FPT`** sau cú bán tháo bất thường `-16.8%` vừa qua nếu chưa thấy lực cầu tạo đáy.
> 2. **Hạ tỷ trọng nhóm nhạy tỷ giá (`HPG`, `MWG`) và giữ hạn mức cổ phiếu an toàn:** Khi `USD/VND` vẫn neo ở `25,705` đồng và thị trường đang có phân phối 'đuôi béo' dễ giật sốc, chủ động **bán bớt nhóm Thép – Bán lẻ**, không nâng tỷ trọng cổ phiếu quá cao và giữ phần phòng thủ ở nhóm ít biến động như `VCB`.
> 3. **Nâng tỷ trọng tiền mặt lên mức an toàn để đề phòng kịch bản giảm `~7%`:** Dựa trên biên dưới `1,585` điểm ngắn hạn và bài test What-if `-7.36%` nếu Fed cùng tỷ giá căng lên, Quỹ giữ sẵn tiền mặt để vừa hạn chế lỗ vừa chủ động sức mua — đồng thời gắn cảm biến vào bộ ba **`S&P 500`, `Lãi suất Fed` và `Tỷ giá`** để kiểm tra sức chịu đựng trước mọi quyết định rót vốn mới.
>
> 9:00 giờ chuông mở phiên vừa reo — anh Minh không còn bị bảng điện dẫn dắt, mà bước vào ngày giao dịch với một kế hoạch đã tính trước rủi ro.
>
> Thưa Thầy, một biểu đồ đứng một mình không thể tự thuyết phục được phòng họp. Chỉ khi **Dữ liệu trung thực**, **Trực quan sắc bén** và **Mạch kể chuyện hợp lý** hòa làm một, dữ liệu mới thực sự tạo ra sự thay đổi.
>
> Phần thuyết trình câu chuyện người dùng nghiệp vụ của Nhóm 8 đến đây là kết thúc. *(Nếu đã hết giờ, đọc ngay câu kết bên dưới; nếu còn ~2.5–3 phút, dùng câu chuyển sang Slide 10–12 để lật mở hậu trường kỹ thuật của **anh Hiếu** trước khi cảm ơn!)*
>
> **Nhánh A (Hết giờ — kết thúc tại Slide 9):** *"Em và các thành viên trong nhóm xin cảm ơn Thầy và các bạn đã lắng nghe ạ!"*
>
> **Nhánh B (Còn thời gian — chuyển sang 3 Slide hậu trường anh Hiếu):** *"Đó là trọn vẹn phần của anh Minh ở góc nhìn nghiệp vụ. Nhưng đằng sau bức màn thì chuyện gì xảy ra? Hãy xem **anh Hiếu người quản trị kỹ thuật** đã làm thế nào để toàn bộ hệ thống vừa chạy mượt ở tầng dưới, vừa giữ dữ liệu mới nhất mà vẫn sạch 100%!"*

---

## Slide 10 *(Tùy chọn — ~1.0 phút nếu còn thời gian)*: Hậu Trường Kỹ Thuật 1 — Để Anh Minh Kéo Mượt Dưới 35ms: Dual-Mode & Kiến Trúc Lambda *(Phần 8 + Phần 1)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Nguyễn Hữu Dũng** *(Phần 8 — Dual-Mode UX, Caching đa tầng, Pushdown SQL)* + **Lưu Phúc Bảo** *(Phần 1 — Kiến trúc Lambda: Batch gốc vs. Live Clone)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Tách đôi góc nhìn & Kiến trúc Lambda giúp anh Minh kéo mượt `<35ms` mà không bao giờ làm bẩn dữ liệu gốc"*
* **Ảnh cần chụp từ Web Dashboard:**
  1. **Ảnh 10A — Chuyển Sidebar sang `Quản trị Kỹ thuật`:**
     * *Thao tác trên Web:* Ở Sidebar bấm chọn `Chế độ Khung nhìn: Quản trị Kỹ thuật` $\to$ **Chụp thanh Sidebar bên trái + phần đầu `Tab 5: Hồ Dữ Liệu & Data Health`** *(thấy rõ bộ lọc ngày tự động ẩn đi, lộ ra 2 tabs kiểm toán `Tab 5` & `Tab 6`, cùng phần `Chọn phân vùng dữ liệu hoạt động trên toàn hệ thống`: `Luồng Thời Gian Thực (Lambda Live 2025–2026)` vs. `Chốt Kỳ Báo Cáo Nghiệm Thu (Batch 2015–2024)`)*.
  2. **Ảnh 10B — Dải 4 thẻ `Quản Trị Vòng Đời Kiến Trúc Lambda` + Cảnh báo Drift (`Tab 5`):**
     * *Thao tác trên Web:* Giữ chế độ `Luồng Thời Gian Thực (Lambda Live 2025–2026)` ở `Tab 5` $\to$ **Chụp 4 thẻ Watermark** (`Batch Watermark: 2026-11-23`, `Speed Watermark: 2026-11-23`, `Phiên chờ Retrain: 0 phiên`, `Cảnh báo Sốc & Drift: 2 cảnh báo — Đã hấp thụ vào VAR`) và 2 hộp cảnh báo `FPT -30.8%` / `VCB -17.3%`.
* **Cách dàn lên Slide:** **Ảnh 10A** đặt bên trái (~42%), **Ảnh 10B** đặt bên phải (~58%) với 2 nhãn callout ngắn: *"Batch gốc (2015–2024) bất biến | Live Clone (2025–2026) phục vụ anh Minh"* và *"Cache + tính sẵn trong RAM -> What-if <35ms"*.

### 🎙️ Lời thoại thuyết trình (Script)
> "Bây giờ hãy đứng vào vai của **anh Hiếu — Kỹ sư quản trị kỹ thuật**. Để anh Minh lúc 8:30 sáng chỉ cần bấm chuột là biểu đồ hiện ra ngay, kéo thanh trượt What-if phản hồi trong nháy mắt, anh Hiếu phải giải hai bài toán ngầm phía sau:
> - **Thứ nhất là 'giấu sự phức tạp đi':** Chỉ với một cú click ở thanh bên trái chuyển từ `Phân tích Nghiệp vụ` sang **`Quản trị Kỹ thuật`**, 4 tab kể chuyện của anh Minh biến mất để nhường chỗ cho **`Tab 5` và `Tab 6`** dành riêng cho anh Hiếu. Anh Minh không bao giờ bấm nhầm vào nút kỹ thuật hay làm hỏng dữ liệu chuẩn.
> - **Thứ hai là tách luồng theo Kiến trúc Lambda (`Batch` & `Speed`):** Hệ thống luôn giữ **một kho chuẩn gốc (`2015–2024`) bất biến** làm mốc đối chiếu báo cáo và bản sao lưu an toàn; đồng thời mở riêng **một bản chạy thực tế (`Live`)** để hứng phiên mới mỗi ngày, kết hợp bộ nhớ đệm tính sẵn cho web phản hồi ngay lập tức, và chỉ chạy **tái huấn luyện định kỳ (`Retrain`)** trên bản Live này khi cần cập nhật mô hình. Nhờ vậy anh Minh vừa có số liệu mới sáng nay chạy mượt mà, vừa không bao giờ làm hỏng kho chuẩn gốc."

---

## Slide 11 *(Tùy chọn — ~1.0 phút nếu còn thời gian)*: Hậu Trường Kỹ Thuật 2 — Dữ Liệu Sáng Nay Được Kéo Về, Đồng Bộ & Kiểm Sạch Ra Sao? *(Phần 1 + Phần 2)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Lưu Phúc Bảo** *(Phần 1 — Speed Layer, kéo API, đồng bộ lịch & lỗi nguồn)* + **Nguyễn Thành Long** *(Phần 2 — 7 hợp đồng Pandera, Hampel Filter & Data Health trên Tab 5)* + **Nguyễn Hữu Dũng** *(Phần 8 — `live_stream_engine.py`)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Dữ liệu sáng `24/11/2026` tự động qua 'cổng gác' Pandera 100% sạch và Hampel trước khi tới màn hình anh Minh"*
* **Ảnh cần chụp từ Web Dashboard (giữ nguyên `Quản trị Kỹ thuật` $\to$ `Tab 5: Hồ Dữ Liệu & Data Health`):**
  1. **Ảnh 11A — Bảng điều khiển Speed Layer & Tái huấn luyện:**
     * *Thao tác trên Web:* Ngay dưới 4 thẻ Watermark ở `Tab 5`, mở sẵn expander `Bảng Điều Khiển Speed Layer Thực Nghiệm (Dành cho Kỹ Sư Dữ Liệu P01)` $\to$ **Chụp cụm nút** gồm `Kích hoạt Tái Huấn Luyện Batch (Retrain VAR)`, `Nạp đến ngày này`, `Kéo dữ liệu mới nhất` và `Reset Sandbox về 2024`.
  2. **Ảnh 11B — Chứng nhận `Data Health` & Biên bản Pandera Contracts:**
     * *Thao tác trên Web:* Cuộn xuống giữa `Tab 5` $\to$ **Chụp dải 4 thẻ chất lượng dữ liệu** (`100.0% 11/11 Mục tiêu`, `0.00% Null`, `100% Star Schema`, `Xử lý giá dầu WTI âm: +0.01 USD`) cùng **bảng `1. Biên Bản Kiểm Toán Tự Động Pandera Contracts (7 Schemas)`**.
* **Cách dàn lên Slide:** **Ảnh 11A** đặt bên trái (~45%), **Ảnh 11B** đặt bên phải (~55%), nối bằng mũi tên ở giữa: *"API (`vnstock`, `yfinance`) $\to$ Đồng bộ lệch múi giờ & độ trễ $\to$ Cổng kiểm sạch 100% $\to$ Retrain VAR"*.

### 🎙️ Lời thoại thuyết trình (Script)
> "Câu hỏi thứ hai của anh Hiếu là: **làm sao lấy được dữ liệu chốt đêm qua của S&P 500 và chiều qua của HOSE đặt cạnh nhau mà không bị 'lệch pha' hay rác số liệu?**
> - **Ở ảnh bên trái (Speed Layer):** Mỗi khi cần cập nhật phiên mới, anh Hiếu bấm **`Kéo dữ liệu mới nhất`** từ `vnstock` và `yfinance`. Hệ thống tự tách đồng hồ sàn Việt Nam (`UTC+7`) với sàn Mỹ (`New York`); những ngày sàn nghỉ lễ hay số liệu kinh tế công bố trễ hơn vài ngày thì tuyệt đối **không lấy số ngày sau điền ngược về ngày trước** — đảm bảo tại ngày nào anh Minh cũng chỉ nhìn thấy đúng thông tin thực sự đã công bố tới ngày đó. Khi có biến động bất thường vượt ngưỡng (`FPT -30.8%`, `VCB -17.3%`), chỉ một nút **`Retrain VAR`** là toàn bộ dự báo tự cập nhật theo phân phối mới.
> - **Ở ảnh bên phải (Cổng kiểm toán chất lượng):** Trước khi số liệu lọt ra trang chủ, toàn bộ dữ liệu phải vượt qua **7 bộ hợp đồng kiểm tra tự động Pandera** (`100% Passed`, `0% Null`) và bộ lọc ngoại lai **Hampel** — nhờ đó những ca lỗi đời thật như *`yfinance` nhân vống khối lượng FPT gấp 200 lần*, *lệch ngày chia tách VCB*, hay *giá dầu thô âm `-37.63 USD` thời Covid* đều được giữ vết kiểm toán sạch sẽ thay vì làm sập công thức!"

---

## Slide 12 *(Tùy chọn — ~0.75 phút nếu còn thời gian)*: Hậu Trường Kỹ Thuật 3 — Chốt Chặn Cuối Chống "Ảo Giác Tương Quan" & Lời Kết *(Phần 3)*
> 👤 **Thành viên phụ trách chuyên môn (đọc kỹ để sẵn sàng phản biện):** **Vũ Hoàng Dương** *(Phần 3 — Biến đổi sai phân, kiểm định chéo ADF vs. KPSS & chính sách trung thực `INCONCLUSIVE` trên Tab 6)*.

### 🖥️ Chỉ dẫn thiết kế Slide & Chụp hình từ Web
* **Good Title (đặt trên đỉnh Slide):** *"Kiểm định chéo ADF & KPSS chạy ngầm đảm bảo mọi chuỗi đầu vào đều dừng — chặn đứng bẫy hồi quy giả mạo"*
* **Ảnh cần chụp từ Web Dashboard (giữ nguyên `Quản trị Kỹ thuật` $\to$ `Tab 6: Chẩn Đoán Tính Dừng ADF/KPSS` ở chế độ `Lambda Live 2025–2026`):**
  1. **Ảnh 12A — Biểu đồ `Trước ↔ Sau`:**
     * *Thao tác trên Web:* `Chỉ số: VNINDEX`, giữ `Phép biến đổi cần xem: log_diff_value` $\to$ mở sub-tab `Trước ↔ Sau` $\to$ **Chụp biểu đồ** *(thấy rõ đường giá gốc có xu hướng đi lên được chuyển thành chuỗi dao động ổn định quanh mốc 0)*.
  2. **Ảnh 12B — `Ma trận ADF / KPSS`:**
     * *Thao tác trên Web:* Chuyển sang sub-tab `Ma trận ADF / KPSS` $\to$ tắt toggle `Chỉ hiển thị chỉ số đang chọn` $\to$ **Chụp Heatmap tổng hợp 11 chỉ số** *(thấy rõ toàn bộ chuỗi đầu vào trên bản Live 2026 đều đạt chuẩn dừng `★`, giữ trọn tính nhất quán với mô hình ở Tab 3 & Tab 4)*.
* **Cách dàn lên Slide:** **Ảnh 12A** bên trái, **Ảnh 12B** bên phải.

### 🎙️ Lời thoại thuyết trình (Script)
> "Và chốt chặn cuối cùng trước khi dữ liệu bước vào mô hình dự báo của anh Minh nằm ở **`Tab 6 — Kiểm định Tính dừng (Phần 3)`**: hai đường giá đều đi lên theo thời gian rất dễ tạo ra những con số tương quan 'ảo'. Anh Hiếu dùng phép biến đổi sai phân log ở **ảnh bên trái** để đưa mọi chuỗi về trạng thái ổn định quanh mốc 0, rồi bắt buộc từng biến số đi qua **kiểm định chéo hai chiều ADF và KPSS ở bảng nhiệt bên phải** — đảm bảo đầu vào mô hình hoàn toàn sạch nhiễu giả mạo *(kể cả khi trên khung 10 năm cũ có chuỗi bậc thang như lãi suất Fed chưa đồng thuận, hệ thống vẫn ghi nhận cảnh báo trung thực để kỹ sư đối chiếu bằng mô hình ngoại sinh riêng)*.
>
> Như vậy, phía sau 15 phút nhẹ nhàng của anh Minh là cả một guồng máy chạy ngầm gồm **Lambda đa tầng, kiểm toán dữ liệu sạch 100% và kiểm định thống kê chặt chẽ**. Nhóm 8 xin cảm ơn Thầy và các bạn đã lắng nghe, và xin sẵn sàng trả lời mọi câu hỏi phản biện từ Thầy ạ!"

---
---

# PHẦN II: TÀI LIỆU PHẢN BIỆN GIẢNG VIÊN (HỎI – ĐÁP KỸ THUẬT CHUYÊN SÂU)

> **Hướng dẫn sử dụng:** Khi TS. Nguyễn Văn Sơn chuyển sang phần hỏi đáp kỹ thuật và chấm điểm từng cá nhân, thành viên phụ trách phần nào sẽ trực tiếp đứng lên bảo vệ phần đó (Lưu Phúc Bảo điều phối và hỗ trợ bọc lót kiến trúc tổng thể). Toàn bộ thông số, tên hàm, tên bảng và kết quả dưới đây đã được đối chiếu trực tiếp với mã nguồn (`src/`), báo cáo (`BaoCao.tex`) và CSDL `financial_macro.duckdb` / `financial_macro_live.duckdb`.

* **Note trong `Slide 2` – `Slide 9` (Phần anh Minh) vs. `Slide 10` – `Slide 12` (Phần anh Hiếu):** Cố ý loại bỏ hoàn toàn mốc kỹ thuật `31/12/2024` khỏi phần kể chuyện nghiệp vụ của anh Minh (`Slide 2 – 9`) để giữ trải nghiệm tự nhiên 100%; toàn bộ cơ chế tách tầng `Batch 2015–2024` vs. `Speed 2025–2026` chỉ được mở ra ở **Slide 10–12 (Hậu trường anh Hiếu nếu còn thời gian)** và chi tiết sâu ở **Mục 2 (Câu 1)** dưới đây.

---

## 1. Bảng Phân Công Đóng Góp & Phạm Vi Bảo Vệ Cá Nhân

| Thành viên | MSSV | Tỷ trọng | Vai trò & Phân hệ | Trọng tâm kỹ thuật chịu trách nhiệm bảo vệ |
| :--- | :---: | :---: | :--- | :--- |
| **Lưu Phúc Bảo** *(Nhóm trưởng)* | `202416131` | **34%** | Điều phối + **Phần 1** (`01_data_engineering`), **Phần 6** (`06_market_viz`), tái cấu trúc Web (`08_web_dashboard`) & **Storytelling** | Kiến trúc Lambda & Medallion 3 tầng trên DuckDB/Parquet, lịch HOSE/NYSE, `ASOF JOIN`, xử lý lỗi nguồn (`VCB`, `FPT`/`MWG`, `OIL_WTI`), SDK `DataLoader`, tái cấu trúc Dual-Mode Dashboard, Tab 1 (`candlestick`, `sector_performance`, `correlation`, `distribution`, `events_linked`), Tab 5, **Master Slide & kịch bản Storytelling 3 hồi**. |
| **Nguyễn Thành Long** | `20235142` | **11%** | **Phần 2** (`02_data_governance`) | Khung DAMA-DMBOK, 24+ hợp đồng `pandera` (`strict=True`, `BluechipsSchema`), Rolling Hampel Filter ($3\times\text{MAD}$, Breakdown Point `50%`), gắn cờ `outlier_flag` vụ dầu âm `20/04/2020`, Data Health Certificate (`data_health_report.json`), Tab 5. |
| **Vũ Hoàng Dương** | `202416175` | **11%** | **Phần 3** (`03_stationarity`) | Biến đổi Log/Diff/Log-diff2, kiểm định chéo ADF vs. KPSS (ma trận $2 \times 2$), dải tiệm cận Bartlett $\pm 1.96/\sqrt{T}$, chính sách trung thực `inconclusive` cho `FEDFUNDS`, bảng `p3_stationarity_diagnostics` & `p3_acf_pacf`, Tab 6. |
| **Nguyễn Minh Tuấn** | `20232356` | **11%** | **Phần 4** (`04_decomposition`) | Robust STL (`period=12` tháng / `252` ngày, sai số tái dựng tối đa `3.64e-12`), đối chứng tham số, 33 kiểm định gãy cấu trúc Chow test AR(1) tại 3 sự kiện lịch sử (`USDVND F=25.53`), xuất HTML dùng chung Plotly runtime & API `build_p4_figure_from_duckdb`, Tab 2. |
| **Đỗ Hồng Đức** | `20235040` | **11%** | **Phần 5** (`05_multidim_var`) | Hệ VAR Ngày (`daily_market`, `p=1`, $\max\lvert\lambda\rvert = 0.167$) & VAR/VARX Tháng (`monthly_macro`, `p=3`, $\max\lvert\lambda\rvert = 0.806$, `Portmanteau p=0.088`), xử lý lệch lịch không `ffill` lợi suất, thứ tự Cholesky, biến giả Chow test, Fan Chart ($\boldsymbol{\Omega}(h)$), FEVD, `run_model(..., db_path)`, Tab 3. |
| **Trần Quang Huy** | `20235112` | **11%** | **Phần 7** (`07_scenario_sim_viz`) | Động cơ What-if trong RAM (`~1.5ms` tính toán lõi, `<35ms` cả khung), giải hệ tam giác $\boldsymbol{\Theta}_0[S, S]\boldsymbol{\varepsilon}_S = \mathbf{d}_S$ chống nhiễu Cholesky đa cú sốc, nút *"Nạp Cú Sốc Thực Tế"*, PyVis Force-Directed (lọc $p$-value chống Hairball, HTML in-memory), Sankey FEVD, cảnh báo vượt `3x` độ lệch chuẩn, Tab 4. |
| **Nguyễn Hữu Dũng** | `20235052` | **11%** | **Phần 8** (`08_web_dashboard`) | Kiến trúc Web Dashboard Streamlit 6 Tabs, Dual-Mode UX & Timeline Modes (`Batch Baseline` vs. `Lambda Live`), Caching đa tầng (`@st.cache_resource`, `@st.cache_data`), Lazy Loading, Pushdown SQL, `live_stream_engine.py`. |

---

## 2. Bộ Câu Hỏi Phản Biện Chuyên Sâu Theo Trụ Cột

### A. Trụ Cột I: Hạ tầng Kiến trúc Lambda & Quản trị Dữ liệu (Phần 1 — Bảo & Phần 2 — Long)

#### Câu 1 (Phần 1 — Bảo): *"Tại sao chứng khoán là thời gian thực mà các em lại không cho mô hình VAR/STL chạy real-time từng giây? Tại sao phải dùng Kiến trúc Lambda?"*
* **Trả lời:**
  1. **Lệch tần suất kinh tế lượng:** Các chuỗi vĩ mô (`CPI`, `FEDFUNDS`, `INDPRO`, `VN_CPI`, `VN_RATE`) công bố theo **tháng**, không tồn tại ở cấp độ giây/phút để chạy VAR đồng cấp.
  2. **Lỗi biên & thiếu bậc tự do:** Robust STL làm trơn 2 phía sẽ bị *end-point bias* (lệch đường xu thế mỗi khi có nến mới), còn Chow test không đủ quan sát hậu sự kiện để kiểm định tức thời.
  3. **Giải pháp Kiến trúc Lambda 3 tầng:**
     * **Batch Layer (`financial_macro.duckdb`):** Đóng băng bất biến 10 năm chuẩn (`2015–2024`: `15,762` dòng `fact_timeseries`, `12,911` dòng `fact_vn_bluechips`) và "đúc khuôn" sẵn ma trận IRF, FEVD, dự báo VAR.
     * **Speed Layer (`financial_macro_live.duckdb` + `stream_replay_buffer.parquet`):** Hấp thụ dữ liệu vi sai `2025–2026` cho cả chuỗi ngày (hiện đến hết phiên `23/11/2026` của VN & Mỹ, `15,374` dòng Bluechips) lẫn 5 chuỗi vĩ mô tháng (`2015–09/2026`, `141` tháng/chuỗi) theo *High-Water Mark* tách riêng múi giờ từng sàn (`Asia/Ho_Chi_Minh` vs. `America/New_York`) và giám sát *Drift* (phát hiện cú sập `FPT -30.8%` và `VCB -17.3%`) mà **không làm ô nhiễm** CSDL Gold gốc.
     * **Serving Layer:** Kết hợp khung nhìn thống nhất; có cơ chế tái huấn luyện khép vòng có kiểm soát qua tham số `db_path` trên bản Live Clone tại Tab 5 cho cả **`daily_market`**, **`monthly_macro`** và **`monthly_varx`** *(Lưu ý khi đối chứng: Báo cáo LaTeX giữ nguyên số liệu chốt kỳ Batch `2015–2024`, còn Slide & Demo trình bày số liệu `Lambda Live` đã Retrain tới cuối `2026`)*.

#### Câu 1B (Phần 1 — Bảo): *"Tại sao phải giữ lõi lịch sử `2015–2024` đóng băng ở một file riêng (`financial_macro.duckdb`) mà không nạp nối và Retrain đè thẳng lên một CSDL duy nhất?"*
* **Trả lời:**
  1. **Lý do cốt lõi nhất — Bảo toàn "Bản gốc bất biến đã kiểm toán sạch" (*Immutable Master Dataset*):** Dữ liệu thực tế kéo hàng ngày từ `vnstock`, `yfinance` luôn tiềm ẩn rủi ro lỗi (lệch ngày chia tách `VCB`, volume ảo `FPT`/`MWG`, thiếu nến hoặc API trả sai) và bước `Retrain` cũng có thể gặp sự cố hoặc hấp thụ nhiễu cực đoan. Nếu chỉ dùng một CSDL duy nhất rồi ghi đè trực tiếp, một đợt nạp lỗi sẽ làm **ô nhiễm dây chuyền toàn bộ kho 10 năm**, mất luôn bản sạch để đối chiếu sai lệch và không có đường quay lui.
  2. **Cách ly sang bản Live Clone + Khôi phục tức thì:** Toàn bộ Speed Layer (`2025–2026`) và `Batch Retraining` chỉ thao tác trên bản sao `financial_macro_live.duckdb`. Bản gốc `financial_macro.duckdb` giữ trạng thái bất biến để vừa bảo đảm tính tái lập 100% cho các bảng trong Báo cáo LaTeX (`BaoCao.tex`), vừa cho phép bấm **`Reset Sandbox về 2024`** để khôi phục nguyên trạng bất cứ lúc nào.
  3. **Vì sao không phải "Batch Retrain là xong hết":** Retrain chỉ đưa mô hình tới phiên hiện tại, nhưng ngày hôm sau dữ liệu mới lại tiếp tục sinh ra. Thay vì chạy lại toàn bộ 3 mô hình VAR + kiểm định Phần 3 sau mỗi phiên đơn lẻ, **Speed Layer** vẫn chạy hàng ngày để cập nhật giá, thẻ KPI và cảnh báo *Drift* (`> 2.5σ`), còn **`Retrain VAR`** được kích hoạt định kỳ trên bản Live Clone khi đủ phiên chờ hoặc có biến động cấu trúc lớn.
  4. **Liên hệ thực tế triển khai Production (nếu Thầy hỏi *"Các hệ thống thực tế có copy ra 2 file như vậy không?"*):** Về **nguyên lý kiến trúc** thì hoàn toàn chuẩn công nghiệp — gồm *Immutable Master Dataset*, mẫu *Write–Audit–Publish (WAP)* và *Drift-triggered Retraining*. Còn về **kỹ thuật triển khai**, cơ chế copy sang 2 tệp DuckDB là bản hiện thực tinh gọn phù hợp quy mô đồ án đơn máy (`~25 MB`); khi mở rộng lên hệ thống doanh nghiệp hàng chục TB, thay vì nhân đôi tệp vật lý, cùng nguyên lý này được thay bằng **Zero-copy Branching & Time Travel** trên **Apache Iceberg / Delta Lake** (kết hợp **lakeFS / Project Nessie**) cùng **Model Registry (MLflow)** để quản lý phiên bản mô hình và rollback tức thì.

#### Câu 2 (Phần 1 — Bảo): *"Lịch giao dịch Việt Nam (HOSE) nghỉ Tết, Mỹ (NYSE) nghỉ Lễ Tạ ơn, và số liệu vĩ mô tháng công bố trễ. Các em đồng bộ thế nào để không bị Look-ahead Bias (rò rỉ dữ liệu tương lai)?"*
* **Trả lời:**
  1. **Khung ngày giao dịch (HOSE vs. NYSE):** Tuyệt đối không dùng nội suy hai chiều (`bfill` hay linear interpolation). Tại tầng Silver (`clean_transform.py`), chuẩn hóa lịch Mon–Fri, chỉ dùng **Forward-Fill (`ffill`)** cho chuỗi *mức giá* phục vụ trực quan hóa và gắn 2 cờ `is_trading_day_vn`, `is_trading_day_us` để các phân hệ tính toán (tương quan Phần 6, VAR Phần 5) lọc đúng phiên thực tế.
  2. **Độ trễ công bố vĩ mô (Publication Lag):** 5 chuỗi tháng công bố trễ từ 1–16 ngày sau kỳ tham chiếu. Khung nhìn `v_market_macro_asof` trong DuckDB dùng toán tử **`ASOF LEFT JOIN`** theo mốc `release_date` đã cộng bù độ trễ, đảm bảo tại ngày $t$ chỉ nhìn thấy số liệu vĩ mô thực sự đã công bố trước hoặc tại $t$.

#### Câu 3 (Phần 1 — Bảo): *"Trong quá trình thu thập dữ liệu thực tế từ `vnstock` và `yfinance`, nhóm gặp những lỗi dữ liệu thô nào phức tạp nhất?"*
* **Trả lời (3 sự cố thực tế đã xử lý triệt để):**
  1. **Lệch ngày chia tách cổ phiếu `VCB` trên `yfinance`:** Ngày giao dịch không hưởng quyền thực tế trên HOSE (tỷ lệ chia `1.495`) là **`03/03/2025`** (giá điều chỉnh từ `91,862`đ về `61,446`đ), nhưng `yfinance` (`VCB.VN`) ghi nhận cờ `Stock Splits = 1.495` muộn 9 ngày vào **`12/03/2025`**, khiến giá trước `03/03` bị bỏ quên không hồi tố và tạo cú sụt ảo gần **`-33%`**. Nhóm bổ sung quy tắc hồi tố tường minh tại `03/03/2025` kết hợp bộ quét tự động bước nhảy giảm `>10%`.
  2. **Lỗi khối lượng `yfinance` gấp 200 lần & lệch đơn vị `vnstock`:** Ngày `24/09/2021` và `04/10/2021`, khối lượng thực tế của `FPT` (`1.45` và `2.28` triệu cp) bị `yfinance` nhân vống lên `290.89` và `457.28` triệu cp; `MWG` (`1.32` và `2.19` triệu cp) bị đẩy lên `263.76` và `438.00` triệu cp (chiếm ~60% cổ phiếu lưu hành trong 1 ngày — phi thực tế). Nhóm ưu tiên `vnstock` làm nguồn chính cho cổ phiếu Việt Nam, tự động chuẩn hóa đơn vị giá (`< 1,000` nhân `1,000`), chỉ dùng `yfinance` làm fallback kèm kiểm tra bất thường khối lượng.
  3. **Giá dầu WTI âm lịch sử `-37.63 USD` ngày `20/04/2020`** (xem thêm Câu 4).

#### Câu 4 (Phần 2 — Long): *"Tại sao không xóa dòng giá dầu WTI âm ngày 20/04/2020? Và tại sao dùng Rolling Hampel Filter thay vì Z-score cổ điển?"*
* **Trả lời:**
  1. **Xử lý giá dầu âm:** Nếu xóa dòng `20/04/2020` là làm đứt gãy chuỗi liên tục và xóa mất rủi ro đuôi cực đoan thật sự của kinh tế thế giới. Tại tầng Silver/Governance, hệ thống áp dụng **Cắt sàn kỹ thuật dương `WTI_PRICE_FLOOR = +0.01 USD`** (để $\ln(P_t/P_{t-1})$ xác định, không sinh `NaN`/`-inf`, giữ nguyên `log_return` trong biên kỹ thuật `[-8.0, +8.0]` trên Pandera schema) và bật cờ **`outlier_flag = True`** để bảo toàn dấu vết kiểm toán.
  2. **Ưu thế của Rolling Hampel Filter ($3\times\text{MAD}$) vs. Z-score:** Z-score dùng trung bình $\mu$ và độ lệch chuẩn $\sigma$ có điểm đổ vỡ (*Breakdown Point*) bằng `0%` — chính các cú sốc Black Swan kéo phình $\sigma$ làm thuật toán tự che mờ các ngoại lai nhỏ hơn (*Masking/Swamping effect*). Hampel Filter thay bằng **Trung vị trượt** và **$\text{MAD}_t = 1.4826 \times \text{median}(|x - \tilde{x}_t|)$**, đạt Breakdown Point **`50%`**, bắt chính xác `53` ngoại lai của `OIL_WTI` (`21/04/2020: -60.17%`) và `72` ngoại lai của `VNINDEX` (`28/01/2021: -6.91%`, `09/03/2020: -6.48%`).
  3. **Kiểm toán Pandera (`schemas.py`):** Cài đặt **24+ quy tắc trên 7 schemas (`strict=True` cho bảng đồng bộ)**, đảm bảo `11/11` tập dữ liệu đạt `PASSED`, `0.00%` Null và `0` bản ghi mồ côi trên Star Schema.

---

### B. Trụ Cột II: Toán học Chuỗi Thời gian & Mô hình Kinh tế lượng (Phần 3 — Dương, Phần 4 — Tuấn, Phần 5 — Đức)

#### Câu 5 (Phần 3 — Dương): *"Tại sao phải kiểm định song song cả ADF và KPSS? Và tại sao `FEDFUNDS` bị loại khỏi cờ bàn giao Phần 5?"*
* **Trả lời:**
  1. **Cặp giả thuyết đối ngẫu:** ADF có $H_0$: *Chuỗi không dừng (có nghiệm đơn vị)*; KPSS có $H_0$: *Chuỗi dừng*. Với mẫu ngắn hoặc gần nghiệm đơn vị, ADF hay bị yếu lực (*Low Power*). Kết hợp ma trận $2 \times 2$: chuỗi chỉ được xác nhận $I(0)$ (`handoff_to_part5 = True`) khi **đồng thời** ADF bác bỏ $H_0$ ($p < 0.05$) và KPSS không bác bỏ $H_0$ ($p \ge 0.05$). Nếu chỉ 1 bên đạt (ví dụ chuỗi dừng quanh xu thế *Trend-Stationary*), hệ thống gắn nhãn `inconclusive` thay vì kết luận ẩu.
  2. **Trường hợp `FEDFUNDS`:** Với tần suất tháng ($T = 119$ sau sai phân bậc 1 `diff_value`) và dạng đường bậc thang (*Step-function*), `FEDFUNDS` cho **`ADF p = 0.065 > 0.05`**. Hệ thống kiên quyết giữ trạng thái `inconclusive` (`handoff_to_part5 = False`), không cố ép số liệu; Phần 5 sau đó sử dụng $\Delta\text{FEDFUNDS}$ ở vai trò **biến ngoại sinh** (`exog`) trong mô hình và ghi nhận rõ hạn chế này.
  3. **Dải tiệm cận Bartlett ($\pm 1.96/\sqrt{T}$):** Với $T = 2,513$ phiên ngày của `VNINDEX`, dải ngưỡng là $\pm 0.0391$; với $T = 118$ tháng của `CPI`, dải là $\pm 0.1804$. Đồng thời loại bỏ cột trễ $k = 0$ ($\rho(0) \equiv 1$) theo nguyên lý Data-to-Ink của Tufte để tránh co cụm trục tung.

#### Câu 6 (Phần 4 — Tuấn): *"Tại sao chọn Robust STL thay vì phân rã cổ điển? Và tại sao Phần 5 lại KHÔNG dùng chuỗi khử mùa vụ `seasonally_adjusted` từ STL đưa vào mô hình VAR?"*
* **Trả lời:**
  1. **Tại sao chọn Robust STL:** Phân rã cổ điển bằng trung bình trượt đối xứng bị mất dữ liệu ở hai đầu mút và rất nhạy với ngoại lai (cú sốc giá dầu `20/04/2020` làm méo cả đường xu thế). Robust STL dùng vòng lặp trong/ngoài với trọng số *bisquare* gán trọng số gần `0` cho điểm cực trị, đạt sai số tái dựng tối đa chỉ **`3.64e-12`** trên toàn bộ 11 chỉ số.
  2. **Tại sao KHÔNG đưa `seasonally_adjusted` vào VAR dự báo:**
     * *Lý do 1 (Khử mùa vụ kép):* `CPI` (`CPIAUCSL`) và `INDPRO` từ FRED đã được BLS/Fed khử mùa vụ sẵn từ nguồn (thành phần mùa vụ STL tìm thêm rất nhỏ: SD `0.53` so với phần dư `1.48` ở CPI).
     * *Lý do 2 (Chống Look-ahead Bias):* Thuật toán STL làm trơn hai phía trên toàn mẫu (`in-sample`), nên thành phần tại thời điểm $t$ có chứa thông tin từ tương lai; đưa vào mô hình dự báo ngoài mẫu sẽ gây rò rỉ dữ liệu. Vì vậy chuỗi STL chỉ dùng để phân tích cấu trúc mô tả ở Tab 2, còn dữ liệu đưa vào VAR là biến giả xung từ **33 kết quả Chow test** (ví dụ `USDVND` tại Fed Hike 2022 có `F = 25.53`, Bond Crunch 2022 có `F = 24.29`).

#### Câu 7 (Phần 5 — Đức): *"Trong Phần 5, làm sao xử lý lệch lịch HOSE/NYSE mà KHÔNG làm sai phương sai? Và tại sao bậc trễ BIC chọn $p = 1$ nhưng mô hình tháng lại chạy $p = 3$?"*
* **Trả lời:**
  1. **Khác biệt giữa Bảng Giá (`market_daily`) và Đầu vào VAR:** Bảng Silver `market_daily` dùng `ffill` trên *mức giá* để vẽ đồ thị liên tục. Nhưng với VAR tính trên *lợi suất*, nếu dùng giá đã `ffill`, mỗi ngày nghỉ lễ sẽ sinh lợi suất `0.0` giả tạo làm co lệch phương sai! Do đó, Phần 5 chỉ giữ **giao các ngày cả 5 chuỗi cùng giao dịch** (`2,417` quan sát ngày từ `2015–2024`), không `ffill` lợi suất và không `bfill` (lợi suất phiên mở cửa sau kỳ nghỉ đã tự tích lũy biến động cả kỳ nghỉ). Với mô hình tháng, lợi suất ngày được cộng dồn theo tính chất cộng của log-return.
  2. **Chọn bậc trễ $p = 3$ cho mô hình tháng (`monthly_macro`):** Mặc dù BIC phạt nặng chọn $p = 1$, ở bậc $p = 1$ và $p = 2$ phần dư vẫn còn tự tương quan (chưa qua kiểm định Portmanteau $\alpha = 5\%$). Pipeline tăng dần bậc trễ tới bậc nhỏ nhất đạt nhiễu trắng là **`p = 3`** (`Portmanteau p = 0.088 > 0.05`, hệ ổn định với $\max|\lambda| = 0.806 < 1$). Với mô hình ngày (`daily_market`), giữ **`p = 1`** ($\max|\lambda| = 0.167$) và ghi nhận trung thực hiện tượng biến động tụ cụm (hiệu ứng ARCH) của chuỗi tài chính ngày.
  3. **Fan Chart & Batch Retraining:** Khoảng tin cậy $50\%, 80\%, 95\%$ tính từ ma trận phương sai sai số tích lũy $\boldsymbol{\Omega}(h) = \sum_{i=0}^{h-1} \boldsymbol{\Psi}_i \boldsymbol{\Sigma}_u \boldsymbol{\Psi}_i'$ rồi quy đổi ngược sang mức điểm. Hàm `run_model(..., db_path=...)` hỗ trợ tái huấn luyện cô lập trên Live Clone theo giao thức Phần 1.

---

### C. Trụ Cột III: Trực quan hóa, What-if & Web Dashboard (Phần 6 — Bảo, Phần 7 — Huy, Phần 8 — Dũng)

#### Câu 8 (Phần 6 — Bảo): *"Khi trực quan hóa 5 ngành Bluechips và tương quan lăn, nhóm giải quyết bài toán đè nhãn, hụt dữ liệu đầu kỳ và 'cái bẫy điểm neo' như thế nào?"*
* **Trả lời:**
  1. **Chống đè nhãn cuối đường (*Direct Labeling*):** Trong `sector_performance.py`, thay vì để legend rời rạc bắt mắt người xem nhảy qua lại, nhóm dùng nhãn trực tiếp cuối đường kết hợp thuật toán **`_resolve_label_positions()`** tự động giãn khoảng cách tối thiểu `min_gap` theo trục Y và cân bằng lại trọng tâm để 6 nhãn (`VNINDEX` + 5 mã) không bao giờ đè lên nhau.
  2. **Khắc phục "Cái bẫy điểm neo" (*Start-date Sensitivity*):** Chỉ số tích lũy `Base-100` hay `Excess Return` thay đổi thứ hạng nếu chọn ngày xuất phát $t_0$ khác nhau (ví dụ `2015–2024` `FPT` dẫn đầu `+1,545%`, nhưng `2025–2026` `VIC` dẫn đầu `+1,078%`). Do đó Sub-tab 2 nối liền với **Ma trận Market Beta & FX Beta** tính trực tiếp trên chuỗi lợi suất dừng $I(0)$ (bất biến theo điểm neo giá đầu kỳ).
  3. **Historical Lookback Buffer & Dung sai ngày nghỉ chéo:** Khi người dùng lọc khung `1Y` trên Sidebar, `correlation.py` tính trước cửa sổ lăn $W \in \{30, 60, 90, 180\}$ trên toàn lịch sử rồi mới cắt khung hiển thị, giúp đường tương quan liền mạch ngay từ phiên đầu kỳ; đồng thời dùng `min_periods = max(int(0.7 * W), 10)` trên tập ngày giao dịch HOSE để chịu dung sai 30% ngày nghỉ lệch pha.
  4. **Tufte & Wilke:** Loại bỏ hoàn toàn Pie chart & 3D (*Lie Factor $\approx 1.0$*), hạ lưới nền xuống alpha `6–8%`, và tách Sub-tab 1 OHLCV vào `@st.fragment` để bật/tắt SMA/Bollinger mượt mà.

#### Câu 8B (Phần 6 — Bảo): *"Tại sao nhóm chỉ lấy 5 cổ phiếu (`VCB`, `FPT`, `HPG`, `VIC`, `MWG`)? Chỉ dùng 5 mã này có đại diện được cho cả VN-Index không?"*
* **Trả lời (Thẳng thắn về ranh giới + Lý do thiết kế):**
  1. **Thừa nhận thẳng giới hạn học thuật:** 5 cổ phiếu **không thay thế** được toàn bộ rổ ~400 mã của VN-Index vì 4 lý do: (i) *Rủi ro cá biệt doanh nghiệp (Idiosyncratic Risk)* — biến động riêng của `VIC` hay `FPT` không đại diện hết cho cả ngành bất động sản hay công nghệ; (ii) *Thiếu một số ngành lớn* như Dầu khí (`GAS`), Thực phẩm (`VNM`), Chứng khoán (`SSI`); (iii) *Thiên lệch kẻ sống sót (Survivorship Bias)* khi chọn các doanh nghiệp đầu ngành tồn tại tốt 2015–2026; và (iv) *Chưa gắn tỷ trọng vốn hóa* trên đồ thị so sánh tương đối.
  2. **Lý do nhóm chọn đúng 5 mã này cho Dashboard:**
     * *Độ phủ kênh truyền dẫn vĩ mô:* Mỗi mã ứng với một kênh nhạy cảm vĩ mô khác nhau — Ngân hàng (`VCB`: lãi suất/tín dụng), Công nghệ (`FPT`: tỷ giá/xuất khẩu phần mềm), Thép (`HPG`: chu kỳ sản xuất/đầu tư công), Bất động sản (`VIC`: chi phí vốn/trái phiếu), Bán lẻ (`MWG`: lạm phát/sức mua nội địa); đồng thời Ngân hàng + Bất động sản chiếm **~53% vốn hóa** thị trường Việt Nam.
     * *Tuân thủ nguyên lý trực quan hóa (Eliminate Clutter):* Chỉ giữ 5–6 đường giúp biểu đồ sạch, phân biệt màu rõ ràng và chống đè nhãn; nếu đưa 20–30 mã hoặc chỉ số ngành phụ vào cùng lúc sẽ biến đồ thị thành "mớ mì Ý" (Spaghetti chart). Vì vậy trên Dashboard, **VN-Index đóng vai trò thước đo thị trường chung**, còn 5 mã đóng vai trò **mẫu khảo sát phân hóa ngành**, không đánh đồng 5 mã là toàn bộ VN-Index.

#### Câu 9 (Phần 7 — Huy): *"Tại sao kéo thanh trượt What-if lại phản hồi dưới 35ms (1.5ms tính lõi)? Và tại sao S&P 500 không có mũi tên Granger tới VN-Index trên mạng lưới nhưng lại chiếm 20% trên Sankey FEVD?"*
* **Trả lời:**
  1. **Tốc độ `<35ms` (`~1.5ms` hàm `run_whatif_simulation`):** Hệ thống không ước lượng lại VAR. Bảng `fact_irf` đã lưu sẵn ma trận phản ứng xung trực giao $\boldsymbol{\Theta}_h = \boldsymbol{\Psi}_h \mathbf{P}$, nên mô phỏng chỉ là phép nhân ma trận trong RAM: $\Delta \mathbf{Y}_{t+h} = \boldsymbol{\Theta}_h \boldsymbol{\varepsilon}$.
  2. **Xử lý đa cú sốc đồng thời (Không bị nhiễu Cholesky ngay kỳ đầu):** Nếu người dùng kéo 2–3 thanh trượt cùng lúc mà cộng từng cú sốc đơn lẻ, cú sốc biến đứng trước trong thứ tự Cholesky sẽ lan sang biến đứng sau ngay ở kỳ $h=0$, làm biến đứng sau sai lệch khỏi con số trên thanh trượt. Vì vậy `whatif_engine.py` giải hệ tuyến tính tam giác dưới $\boldsymbol{\Theta}_0[S, S]\boldsymbol{\varepsilon}_S = \mathbf{d}_S$ để giữ chính xác giá trị người dùng chọn.
  3. **Nghịch lý S&P 500 (`Granger` vs. `FEVD`):** Kiểm định Granger chỉ xét giá trị *quá khứ (các kỳ trễ)* của S&P 500 ở mô hình tháng; trong khi FEVD còn tính cả *tác động cùng kỳ (contemporaneous)* thông qua phân rã Cholesky (trong đó `SP500` đứng trước `VNINDEX`), nên `SP500` vẫn đóng góp **`20.7%`** trên `Lambda Live` (`20.0%` trên Batch 2015–2024) phương sai dự báo của `VNINDEX` sau 12 tháng.
  4. **Chống Hairball trên PyVis:** Từ `110` cặp biến, thanh lọc $p$-value chỉ giữ **`16` cạnh** ở $p \le 0.05$ (`7` cạnh ở $p \le 0.01$) trên `Lambda Live` (so với `19`/`8` cạnh ở Batch 2015–2024), sinh HTML trực tiếp trong RAM (`net.generate_html()`) không ghi file đĩa, và hiển thị cảnh báo đỏ khi cú sốc kéo vượt `3x` độ lệch chuẩn phần dư lịch sử.

#### Câu 10 (Phần 8 — Dũng): *"Làm sao Streamlit giữ tốc độ chuyển Tab dưới 0.5 giây khi nhúng cả Plotly nặng và PyVis HTML? Và việc tách Dual-Mode UX giải quyết vấn đề gì?"*
* **Trả lời:**
  1. **Tối ưu hiệu năng 4 lớp:**
     * `@st.cache_resource`: Giữ kết nối DuckDB `read_only=True` an toàn, không tranh chấp khóa tệp.
     * `@st.cache_data`: Cache kết quả truy vấn theo khóa tham số và làm mới theo `db_mtime` khi Speed Layer nạp phiên mới.
     * **SQL Pushdown & Lazy Loading:** Đẩy các phép tính cửa sổ trượt (tính 4 KPI header, drawdown 90 phiên) xuống thẳng DuckDB SQL, chỉ khởi tạo biểu đồ của Tab đang mở.
     * **Cách ly Namespace (`_prepare_module_env`):** Dọn sạch các module trùng tên (như `constants.py`, `visualizations.py`) trong `sys.modules` khi Dashboard gọi xen kẽ Phần 4, 5, 6, 7.
  2. **Tách Dual-Mode UX:** Ngăn người dùng nghiệp vụ (Giám đốc quỹ) bấm nhầm vào nút *Retrain VAR* hoặc bị rối mắt bởi bảng kiểm định ADF/KPSS, đồng thời bảo vệ dữ liệu Gold gốc bằng bản sao cô lập khi ở chế độ `Lambda Live` tại Tab 5.

---

## 3. Checklist Chuẩn Bị Trước Giờ Bảo Vệ (Dành Cho Nhóm 8)

1. **Chạy kiểm tra trước ứng dụng:** `python -m streamlit run src/08_web_dashboard/app.py` (đảm bảo ở chế độ **Lambda Live** đang hiển thị phiên chốt mới nhất `23/11/2026` cho cả VN & Mỹ: VN-Index `1,697.14`, S&P 500 `7,237.17 (+4.73%)`, cảnh báo `FPT -16.79% / 30 phiên`).
2. **Mở sẵn 2 Tab dự phòng trên trình duyệt:**
   * Tab trình duyệt 1: Giao diện Slide thuyết trình (`10 Slides chính` cho anh Minh + `3 Slides hậu trường` cho anh Hiếu nếu còn thời gian).
   * Tab trình duyệt 2: Web Dashboard đang chạy sẵn tại Tab 1 và Tab 4 (sẵn sàng chuyển nhanh sang Tab 5 & Tab 6 ở `Quản trị Kỹ thuật` nếu nói Slide 10–12 hoặc khi Thầy yêu cầu kiểm tra).
3. **Giữ nhịp 20 phút:** Hồi 1 (`7.5 phút` + `1.5 phút` mở đầu = `9 phút`), Hồi 2 (`5.5 phút`), Hồi 3 (`5.5 phút`) — nếu đi nhanh hơn tiến độ còn dư ~2.5–3 phút mới nói thêm Slide 10–12; dừng đúng 2 giây ở những con số trọng tâm (`FPT 45,000đ / -49.1%`, `VIC +103.4%`, `USD/VND F=25.53`, `~39% rủi ro quốc tế / ~42% vĩ mô`, `-7.36% kịch bản Fed + tỷ giá khả thi`) để tạo sức nặng thuyết phục!
