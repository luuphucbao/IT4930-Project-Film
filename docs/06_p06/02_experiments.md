# P06 — Thực nghiệm mở rộng: bộ đánh giá có đáp án, ablation văn bản, so sánh mô hình và fine-tune

> **Mốc:** chạy ngày 06/12/2026 trên Lakehouse bản 29/11/2026 (corpus 10,885 phim), laptop AMD Ryzen 5 5600H, chỉ CPU.
> **Tái lập:** `python -m src.06_semantic_search.experiments --models minilm,tfidf --variants all`, sau đó
> `--models multi_minilm,e5_small,mpnet --variants no_title` và `--models multi_minilm,e5_small --variants plot_genres`;
> fine-tune: `python -m src.06_semantic_search.finetune --variants full,no_title --epochs 1` (`finetune_results.json`).
> Kết quả ghi vào `src/06_semantic_search/artifacts/experiments/` (`experiment_results.json`, `experiment_summary.md`);
> thí nghiệm không đụng artifact production mà P09/P10 đang dùng.

## 1. Vì sao cần thêm thực nghiệm

Bản đánh giá cũ chỉ đo qua **thể loại** (Agreement, Jaccard, ILD), nên có ba lỗ hổng:

1. Không đo được việc "tìm đúng phim theo mô tả", là chức năng chính mà Phân hệ 1 (P10) đưa cho người dùng.
2. Chỉ số Collection HitRate luôn bằng 0 do lỗi code (kết quả tìm kiếm không có cột `collection_name`).
3. Thử nghiệm định tính cho thấy truy vấn tự do bị **kéo theo tên phim** — ví dụ câu "psychological thriller with memory loss and mind games" trả về *Mind Games*, *Memory*, *In Memory*… — và truy vấn tiếng Việt cho kết quả gần như ngẫu nhiên.

## 2. Bộ đánh giá mới (3 bài có đáp án)

| Bài | Cách dựng | Quy mô | Chỉ số |
|---|---|---|---|
| **Paraphrase known-item** | Truy vấn = plot OMDb của phim; đáp án = chính phim đó, có văn bản lấy từ overview TMDB. Plot OMDb của các phim truy vấn được **rút khỏi chỉ mục** để không lộ đáp án. Loại các cặp mà hai đoạn gần trùng nhau (Jaccard từ ≥ 0.5 hoặc chứa nhau). | 1,000 truy vấn (lấy mẫu `seed=42` từ 4,676 cặp hợp lệ) | Recall@1, Recall@10, MRR |
| **Collection HitRate** | Phim gốc thuộc một bộ phim nhiều phần; trúng nếu Top-10 có phần khác cùng bộ. | 661 phim gốc / 234 bộ phim | HitRate@10 |
| **Mô tả tự do song ngữ** | 30 câu mô tả cốt truyện phim nổi tiếng, **không chứa từ nào trong tên phim**, mỗi câu có bản tiếng Anh và tiếng Việt (`freetext_queries.py`). | 30 câu × 2 ngôn ngữ | Recall@10, MRR, tỷ lệ kết quả có tên trùng từ khóa |

Giữ thêm Agreement/Jaccard/ILD thể loại trên 500 phim gốc như bản cũ để so sánh liên tục.
Hạng của phim đích được tính bi quan (hòa điểm tính bất lợi cho phim đích), để truy vấn không khớp từ nào không được tính là trúng.

**Độ tin cậy:** với 1,000 truy vấn, sai số chuẩn của Recall@10 khoảng ±1.5 điểm %; với 661 phim gốc khoảng ±1 điểm %;
với 30 câu tự do, mỗi câu tương ứng 3.3 điểm %, nên chỉ chênh lệch từ ~10 điểm trở lên mới đáng tin.

## 3. Ablation thành phần văn bản (mô hình production `all-MiniLM-L6-v2`)

| Biến thể văn bản | Para R@1 | Para R@10 | Para MRR | Coll Hit@10 | Agr thể loại@10 | EN R@10 | EN MRR | Kết quả trùng tên |
|---|---|---|---|---|---|---|---|---|
| Overview + Plot | **0.599** | **0.753** | **0.656** | 0.815 | 0.578 | 0.867 | 0.665 | 0.060 |
| + Thể loại | 0.569 | 0.750 | 0.629 | 0.800 | **0.813** | 0.867 | **0.727** | **0.057** |
| + Đạo diễn, diễn viên | 0.498 | 0.697 | 0.567 | 0.874 | 0.786 | 0.800 | 0.710 | 0.097 |
| + Nhãn, tagline, **bỏ tên phim** (`no_title`) | 0.490 | 0.702 | 0.563 | 0.926 | 0.798 | 0.867 | 0.604 | 0.097 |
| Đầy đủ, tên phim ở cuối | 0.483 | 0.698 | 0.555 | 0.956 | 0.741 | 0.733 | 0.568 | 0.167 |
| **Đầy đủ, tên phim ở đầu (production)** | 0.402 | 0.617 | 0.477 | **0.959** | 0.596 | 0.733 | 0.463 | 0.253 |
| *TF-IDF trên văn bản production* | *0.479* | *0.709* | *0.559* | *0.974* | *0.700* | *0.800* | *0.551* | *0.157* |

Truy vấn tiếng Việt: MiniLM-L6 đạt **0/30** ở mọi biến thể (mô hình chỉ học tiếng Anh).

**Nhận xét**

1. **Tên phim ở đầu văn bản là nguyên nhân chính của lỗi kéo theo tên.** 25.3% kết quả tìm theo mô tả có tên chứa từ khóa của câu hỏi; bỏ tên phim còn 9.7%, chỉ giữ cốt truyện còn 6%.
2. **Chỉ bỏ tên phim** (`no_title` so với production) đã tăng Paraphrase R@10 từ 0.617 lên 0.702, MRR từ 0.477 lên 0.563, Agreement thể loại từ 0.596 lên 0.798 và tìm theo mô tả tiếng Anh từ 0.733 lên 0.867. Đổi lại Collection HitRate giảm nhẹ 0.959 → 0.926, vì các phần phim cùng bộ thường trùng tên.
3. **Sau khi bỏ tên phim, SBERT bắt kịp hoặc vượt TF-IDF:** Paraphrase ngang nhau (R@10 0.702 vs 0.709, MRR 0.563 vs 0.559), Agreement thể loại cao hơn rõ (0.798 vs 0.700), tìm theo mô tả tiếng Anh cao hơn (R@10 0.867 vs 0.800). Biến thể chỉ gồm cốt truyện và thể loại vượt TF-IDF ở cả Paraphrase (0.750) lẫn mô tả tự do (MRR 0.727). Kết quả "thua TF-IDF" trong bản đánh giá cũ đến từ cách ghép văn bản, không phải từ mô hình.
4. **Đánh đổi giữa các trường:** đạo diễn và diễn viên làm loãng nội dung cốt truyện (Paraphrase R@10 0.750 → 0.697) nhưng giúp nhận ra phim cùng bộ (Collection 0.800 → 0.874). Lưu ý bài Paraphrase dùng truy vấn là cốt truyện nên tự nhiên có lợi cho văn bản chỉ có cốt truyện; bài Collection thì có lợi cho văn bản có tên phim và tên người.

## 4. So sánh mô hình nhúng

| Mô hình | Chiều / token tối đa | Biến thể | Para R@10 | Para MRR | Coll Hit@10 | Agr@10 | EN R@10 | EN MRR | **VI R@10** | VI MRR | Truy vấn (ms) | Chỉ mục (MB) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TF-IDF 1–2 gram | 25k / – | production | 0.709 | 0.559 | 0.974 | 0.700 | 0.800 | 0.551 | 0.100 | 0.047 | 11 | 6.5 |
| **all-MiniLM-L6-v2** (production) | 384 / 256 | production | 0.617 | 0.477 | 0.959 | 0.596 | 0.733 | 0.463 | 0.000 | 0.001 | 20 | 16.7 |
| all-MiniLM-L6-v2 | 384 / 256 | `no_title` | 0.702 | 0.563 | 0.926 | 0.798 | **0.867** | 0.604 | 0.000 | 0.001 | 21 | 16.7 |
| all-MiniLM-L6-v2 | 384 / 256 | + Thể loại | **0.750** | **0.629** | 0.800 | 0.813 | **0.867** | **0.727** | 0.000 | 0.002 | 21 | 16.7 |
| all-mpnet-base-v2 | 768 / 384 | `no_title` | 0.730 | 0.575 | 0.941 | 0.794 | 0.733 | 0.484 | 0.000 | 0.002 | 94 | 33.4 |
| paraphrase-multilingual-MiniLM-L12-v2 | 384 / 128 | `no_title` | 0.583 | 0.441 | 0.874 | 0.924 | 0.500 | 0.190 | 0.367 | 0.137 | 36 | 16.7 |
| paraphrase-multilingual-MiniLM-L12-v2 | 384 / 128 | + Thể loại | 0.706 | 0.589 | 0.753 | 0.840 | 0.767 | 0.510 | **0.667** | **0.436** | 36 | 16.7 |
| multilingual-e5-small | 384 / 512 | `no_title` | 0.581 | 0.460 | 0.950 | 0.892 | 0.600 | 0.462 | 0.200 | 0.095 | 38 | 16.7 |
| multilingual-e5-small | 384 / 512 | + Thể loại | 0.664 | 0.593 | 0.819 | 0.877 | 0.700 | 0.542 | 0.167 | 0.190 | 39 | 16.7 |

Độ trễ đo trên cùng máy trong lúc chạy thí nghiệm (mã hóa 1 câu + nhân ma trận + Top-10), chỉ dùng để so sánh tương đối.

**Nhận xét**

1. **MiniLM-L6 vẫn là lựa chọn tốt nhất cho tiếng Anh.** mpnet (lớn gấp ~5 lần) chỉ hơn 2.8 điểm Paraphrase R@10 so với MiniLM-L6 cùng biến thể, nhưng chậm gấp ~4.5 lần, chỉ mục gấp đôi và đổi sang 768 chiều sẽ phá hợp đồng 384 chiều với P09/P10; với mô tả tự do tiếng Anh thì còn kém hơn.
2. **Tiếng Việt cần mô hình đa ngôn ngữ.** `paraphrase-multilingual-MiniLM-L12-v2` tìm đúng 20/30 câu tiếng Việt (R@10 0.667, MRR 0.436), trong khi MiniLM-L6 là 0/30. Cùng 384 chiều nên thay được mà không đổi P09/P10.
3. **Thứ tự trường quan trọng với mô hình có giới hạn token ngắn.** Mô hình đa ngôn ngữ chỉ đọc 128 token: với `no_title`, 50.7% văn bản bị cắt và trung bình chỉ giữ 78.6% phần cốt truyện; đặt cốt truyện lên trước thì giữ 94.2%, nhờ đó VI R@10 tăng từ 0.367 lên 0.667 và Paraphrase R@10 từ 0.583 lên 0.706.
4. Mô hình đa ngôn ngữ đổi lại kém hơn MiniLM-L6 ở tiếng Anh (EN MRR 0.510 vs 0.727) và chậm gần gấp đôi. e5-small kém hơn MiniLM đa ngôn ngữ ở tiếng Việt trong thiết lập này.

## 5. Fine-tune MiniLM-L6 trên dữ liệu phim

**Câu hỏi:** huấn luyện thêm mô hình trên chính corpus phim có tốt hơn chỉ sửa cách ghép văn bản không?

**Thiết lập** (`python -m src.06_semantic_search.finetune --variants full,no_title --epochs 1`):

- **Tín hiệu huấn luyện tự giám sát, không cần gán nhãn:** câu neo là plot OMDb của phim; câu dương là văn bản của chính phim đó, đã rút plot OMDb ra. Dùng `MultipleNegativesRankingLoss`: 31 phim khác trong cùng batch làm mẫu âm.
- **Tách tập chặt chẽ:** train trên 3,653 phim; loại toàn bộ 1,024 phim đích của bài Paraphrase và bài mô tả tự do. Tập train và tập chấm không có phim chung, có kiểm tra tự động.
- **Siêu tham số mặc định, chốt trước khi chạy và không tinh chỉnh theo kết quả chấm:** lr 2e-5, batch 32, warm-up 10%, 1 epoch (114 bước), AdamW, cắt gradient 1.0, `seed=42`.
- **Chỉ dùng CPU:** khoảng 10 s/bước, 18–19 phút cho mỗi lần train, cộng ~4 phút mã hóa lại corpus. Mô hình lưu ở `artifacts/experiments/models/ft_*`, không thay thế production.

| Mô hình | Biến thể | Para R@1 | Para R@10 | Para MRR | Coll Hit@10 | Agr@10 | ILD@10 | EN R@10 | EN MRR | EN đúng hạng 1 | Kết quả trùng tên |
|---|---|---|---|---|---|---|---|---|---|---|---|
| MiniLM-L6 gốc | production | 0.402 | 0.617 | 0.477 | **0.959** | 0.596 | 0.772 | 0.733 | 0.463 | 10/30 | 0.253 |
| MiniLM-L6 fine-tune | production | **0.714** | **0.867** | **0.771** | 0.903 | 0.664 | 0.724 | **0.933** | 0.836 | 24/30 | 0.113 |
| MiniLM-L6 gốc | `no_title` | 0.490 | 0.702 | 0.563 | 0.926 | **0.798** | 0.632 | 0.867 | 0.604 | 15/30 | 0.097 |
| MiniLM-L6 fine-tune | `no_title` | 0.690 | 0.859 | 0.751 | 0.855 | 0.674 | 0.714 | 0.900 | **0.859** | **25/30** | **0.080** |

Tiếng Việt vẫn 0/30 sau fine-tune, vì dữ liệu train toàn tiếng Anh. Độ trễ và kích thước chỉ mục không đổi (~22 ms, 16.7 MB, 384 chiều), vì kiến trúc mô hình giữ nguyên.

**Nhận xét**

1. **Tìm theo mô tả cải thiện mạnh.** Paraphrase R@10 tăng 0.617 → 0.867 (+25 điểm, gấp hơn 15 lần sai số chuẩn) trên các phim mô hình chưa từng thấy khi train. Với 30 câu mô tả tự do (dạng câu hỏi không có trong dữ liệu train), số câu tìm đúng ở hạng 1 tăng từ 10 lên 24.
2. **Fine-tune tự sửa được lỗi kéo theo tên phim mà không cần đổi văn bản.** Trên văn bản production (tên phim ở đầu), tỷ lệ kết quả trùng tên giảm từ 25.3% xuống 11.3%. Mô hình học được rằng phần cốt truyện mới quyết định câu trả lời.
3. **Cái giá là độ tương tự phim–phim.** Collection giảm 5–7 điểm ở cả hai biến thể. Với `no_title`, Agreement thể loại giảm 0.798 → 0.674. Mô hình được tối ưu cho "câu hỏi → phim", nên bớt chú ý tới thể loại, đạo diễn và diễn viên, là những tín hiệu giúp nhận ra phim cùng bộ hoặc cùng thể loại. Sau fine-tune, hai biến thể hội tụ về hành vi gần giống nhau: cách ghép văn bản trở nên ít quan trọng hơn.
4. **Lưu ý về độ công bằng:** bài Paraphrase cùng dạng với nhiệm vụ train (khác phim), nên mức tăng ở đây là cận trên. Bằng chứng tổng quát hóa thật là bài mô tả tự do (tăng) và các bài phim–phim (giảm). Mới chạy 1 seed, 1 epoch; chưa ước lượng dao động giữa các lần train.

**Kết luận:** fine-tune không phải "tốt hơn ở mọi mặt". Nó là lựa chọn tốt nhất cho **tìm theo mô tả** (Phân hệ 1, Stage 1 của P09), nhưng kém hơn `no_title` không fine-tune cho **gợi ý phim tương tự** (đặc trưng `p06_semantic_cosine`, phim tương tự ở P10).

## 6. Đề xuất

| # | Đề xuất | Tác động | Chi phí / rủi ro |
|---|---|---|---|
| 1 | **Bỏ tên phim khỏi văn bản nhúng** (chuyển production sang `no_title`), giữ MiniLM-L6 | Paraphrase R@10 +8.5 điểm, Agreement +20 điểm, tìm theo mô tả EN +13 điểm, kết quả trùng tên giảm từ 25% xuống 10%; Collection −3 điểm | Giữ nguyên 384 chiều, tên tệp và cột. Cần build lại (~5 phút); số liệu P09/P10 trong báo cáo sẽ thay đổi nên cần nhóm đồng ý |
| 2 | **Định tuyến theo ngôn ngữ:** câu hỏi tiếng Việt dùng chỉ mục thứ hai từ `paraphrase-multilingual-MiniLM-L12-v2` (văn bản đặt cốt truyện lên trước), câu tiếng Anh giữ MiniLM-L6 | Tiếng Việt 0/30 → 20/30 mà không làm giảm chất lượng tiếng Anh | Thêm 16.7 MB và ~36 ms cho truy vấn tiếng Việt; cần sửa API P06 và có thể cả P09 |
| 3 | Giữ MiniLM-L6, không chuyển sang mpnet | — | Có bằng chứng định lượng cho lựa chọn mô hình |
| 4 | **Hướng phát triển:** dùng MiniLM-L6 fine-tune cho đường tìm theo mô tả; giữ `no_title` chưa fine-tune cho độ tương tự phim–phim | Tìm theo mô tả: Paraphrase R@10 0.617 → 0.867, EN đúng hạng 1 từ 10/30 lên 24/30 | Hai chỉ mục 384 chiều (+16.7 MB); P09 phải train lại vì `p06_semantic_cosine` đổi; nên chạy thêm seed trước khi đưa vào production |

## 7. Giới hạn

- Bài Paraphrase dùng plot OMDb làm truy vấn: văn phong giống mô tả phim hơn câu hỏi thật của người dùng.
- 30 câu mô tả tự do do nhóm tự viết; đủ để thấy chênh lệch lớn (0/30 so với 20/30) nhưng không đủ để so sánh các chênh lệch nhỏ.
- Chỉ số thể loại và collection là thước đo gián tiếp của "phim tương tự"; chưa có nhãn đánh giá từ người dùng.
