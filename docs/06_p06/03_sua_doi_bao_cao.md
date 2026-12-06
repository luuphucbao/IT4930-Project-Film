# Đề xuất chỉnh sửa báo cáo — Phần P06 (Phạm Đức Mạnh, 20235155)

**Tệp áp dụng:** `BaoCao_TongKet_IT4930.tex` (số dòng theo bản trên `main` sau commit `2c8ff99`)
- Dòng 246 (bảng phân công) → sửa "36 tests" thành "53 tests".
- Mục 1.2, dòng 322–331 (hồ sơ P06) → thay bằng bản ở **mục 1**.
- Dòng 405 (kiến trúc tổng thể) → đồng bộ số ở **mục 1**.
- Chương P06 → chèn section mới ở **mục 3** (sau section "Kết quả thực nghiệm định lượng…", trước "Kiểm thử tự động…").
- Chương P06 (và 1 câu ở Chương P10) → sửa các đoạn cũ theo **mục 3b** (số liệu, bảng Inception/Interstellar, bảng tệp, bảng kiểm thử).

**Mốc số liệu:** đo ngày 02–06/12/2026 trên Lakehouse bản 29/11/2026, laptop AMD Ryzen 5 5600H, RAM 16 GB, chỉ CPU.

> **Điều kiện:** các số "12 tệp / 2,487 dòng / 53 test / Collection 0.943" và 3 hình mới khớp với code trên nhánh
> `feature/p06-semantic-search` (commit `c1de2bc` và các commit sau), nên chỉ đúng khi nhánh này được merge vào `main`.
> Nếu nhóm quyết định chuyển production sang văn bản bỏ tên phim (đề xuất ở mục 3), các số production
> (Agreement, ILD, Collection, bảng Inception/Interstellar ở Chương P06) cần đo lại sau khi build lại.

---

## 1. Mục 1.2 — bản LaTeX thay thế (dán đè dòng 322–331)

> Các cụm "(chi tiết xem Bảng~ef{tab:p06-…})" trỏ tới 3 bảng trong section mới ở **mục 3**; cần chèn section đó để tham chiếu không hiện "??".

```latex
\subsection{Phạm Đức Mạnh --- 20235155: Phần 6 (Truy xuất Phim theo Ngữ nghĩa Nội dung Sentence-BERT)}
\begin{itemize}
    \item \textbf{Nhiệm vụ:} Cho phép tìm phim theo \emph{nội dung} thay vì chỉ theo tên hay thể loại: người dùng mô tả cốt truyện bằng lời (ví dụ ``một nhóm trộm xâm nhập giấc mơ để cấy ý tưởng'') hoặc chọn một phim mẫu, hệ thống trả về các phim gần nghĩa nhất trong 10,885 phim, khoảng 17 ms trên CPU. P06 là nhánh nội dung của hệ gợi ý: cấp ứng viên Tầng 1 và đặc trưng ``tương đồng cốt truyện'' cho P09, cấp ma trận nhúng cho Phân hệ 1 của Web P10.
    \item \textbf{Đóng góp quan trọng cho nhóm:}
    \begin{itemize}
        \item \textit{Biến mô tả phim thành dữ liệu tìm kiếm được:} 84,430 phim lưu trữ MovieLens không có cốt truyện, còn tóm tắt TMDB thường chỉ 1--3 câu. P06 khoanh vùng 10,885 phim (1920--2026) có overview TMDB hoặc plot OMDb từ 30 ký tự trở lên, rồi hợp nhất 7 bảng Gold/Silver thành một văn bản 8 trường cho mỗi phim (tên và năm, thể loại, đạo diễn, 3 diễn viên chính, 8 nhãn MovieLens, tagline, overview, plot OMDb); trung bình 124 token, 99.4\% nằm trọn giới hạn 256 token của mô hình.
        \item \textit{Tìm kiếm chính xác tuyệt đối mà vẫn nhanh, không cần thư viện tìm kiếm xấp xỉ:} Mã hóa toàn bộ phim một lần và chuẩn hóa $L_2$, nhờ đó độ tương đồng Cosine với cả 10,885 phim chỉ còn một phép nhân ma trận--vector $E\hat{\mathbf{q}}$ trên ma trận 16.72 MB ($\approx$1 ms), chọn Top-$K$ bằng \texttt{argpartition} $O(N)$ ($\approx$0.2 ms); phần lớn độ trễ còn lại là bước mã hóa câu hỏi.
        \item \textit{Bàn giao ổn định cho P09 và P10:} Dùng \texttt{movie\_key} làm khóa để không nhầm 284 tựa phim trùng tên (phân giải theo năm, ví dụ \texttt{"Arrival (2016)"}); chốt hợp đồng 3 tệp artifact khớp thứ tự dòng, vector chuẩn hóa $L_2$ và 7 cột kết quả cố định, có kiểm thử khóa hợp đồng. P09 dùng P06 ở ba chỗ (35 ứng viên Tầng 1, đặc trưng \texttt{p06\_semantic\_cosine}, nhóm giải thích TreeSHAP ``Tương đồng cốt truyện''); P10 nạp trực tiếp ma trận nhúng.
        \item \textit{Bộ đánh giá toàn diện, có đáp án cho tìm kiếm ngữ nghĩa:} Lần đầu đo được hệ thống có tìm \emph{đúng phim} hay không, thay vì chỉ đo gián tiếp qua thể loại. Bộ đánh giá gồm ba bài: tìm đúng phim qua một mô tả viết lại (1,000 câu), nhận ra phim cùng loạt (661 phim) và tìm theo mô tả tự do song ngữ Anh--Việt (30 câu); đồng thời sửa lỗi chỉ số Collection HitRate luôn bằng 0 (nay đạt 0.943). Đây là căn cứ cho các kết luận dưới đây (chi tiết xem Bảng~\ref{tab:p06-ablation}).
        \item \textit{Cách ghép văn bản tốt hơn --- bỏ tên phim khỏi văn bản nhúng:} Tên phim đặt ở đầu văn bản là nguyên nhân kết quả bị ``kéo theo tên phim'' (25\% kết quả chỉ trùng từ với tên) và là lý do SBERT từng thua TF-IDF. Chỉ cần bỏ tên phim, không đổi mô hình: độ chính xác tìm theo mô tả tăng từ 0.617 lên 0.702, độ đồng thuận thể loại từ 0.596 lên 0.798, vượt TF-IDF (0.700); đổi lại Collection HitRate giảm nhẹ từ 0.959 xuống 0.926. Thay đổi giữ nguyên 384 chiều và định dạng bàn giao, được đề xuất áp dụng cho bản đang chạy (chi tiết xem Bảng~\ref{tab:p06-ablation}).
        \item \textit{Mô hình đa ngôn ngữ giúp hệ thống hiểu câu hỏi tiếng Việt:} Giao diện Web là tiếng Việt nhưng mô hình hiện tại chỉ hiểu tiếng Anh (tìm đúng 0/30 câu tiếng Việt). Mô hình đa ngôn ngữ cùng 384 chiều (\texttt{paraphrase-multilingual-MiniLM-L12-v2}) tìm đúng 20/30 và thay được mà không phải sửa P09/P10, với điều kiện đặt cốt truyện lên đầu văn bản vì mô hình chỉ đọc 128 token (chi tiết xem Bảng~\ref{tab:p06-models}).
        \item \textit{MiniLM-L6 là lựa chọn cân bằng nhất; fine-tune là hướng nâng cấp cho ô tìm theo mô tả:} Mô hình lớn gấp 5 lần (\texttt{all-mpnet-base-v2}) chậm gấp 4.5 lần mà không tốt hơn khi tìm theo mô tả tự do, nên giữ \texttt{all-MiniLM-L6-v2}. Huấn luyện thêm trên dữ liệu phim nâng mạnh khả năng tìm theo mô tả (Recall@10 đạt 0.867; số câu đúng ở hạng 1 từ 10/30 lên 24/30) nhưng làm giảm chất lượng gợi ý phim tương tự (Collection HitRate giảm 5--7 điểm), nên được đề xuất riêng cho ô tìm theo mô tả, chưa thay bản đang chạy (chi tiết xem Bảng~\ref{tab:p06-models} và Bảng~\ref{tab:p06-finetune}).
    \end{itemize}
    \item \textbf{Bàn giao:} 12 tệp \texttt{src/06\_semantic\_search/} (2,487 dòng, gồm bộ thực nghiệm \texttt{experiments.py} và \texttt{finetune.py}); chỉ mục 10,885 $\times$ 384 chiều; trên bản đang chạy: đồng thuận thể loại@10 0.596 (ngẫu nhiên 0.356; TF-IDF 0.706), ILD@10 0.774, Collection HitRate@10 0.943; độ trễ khoảng 17 ms (dao động 12--20 ms giữa các lần đo, CPU Ryzen 5 5600H); API \texttt{SemanticMovieRetriever}; 53/53 ca \texttt{pytest} đạt (Chương~\ref{chap:p06}).
\end{itemize}
```

**Đồng bộ dòng 405:** thay `\textbf{P06} Sentence-BERT 384-d (10,795 phim, 9.33 ms)` bằng `\textbf{P06} Sentence-BERT 384-d (10,885 phim, $\approx$17 ms)`.

---

## 2. Đối chiếu số cũ → mới (mục 1.2)

| Nội dung | Bản nháp | Bản sửa | Nguồn |
|---|---|---|---|
| Số phim | 10,795 | **10,885** | `artifacts/index_meta.json` |
| Tựa trùng tên | 283 | **284** | `index_meta.json` |
| Ma trận nhúng | 16.58 MB | **16.72 MB** | 10,885 × 384 × 4 byte |
| Độ trễ | 9.33 ms, 107.2 QPS | **≈17 ms** (12–20 ms qua 5 lần đo; tìm kiếm ≈1.2 ms) | `evaluation.benchmark_latency`, 100 truy vấn/lần |
| Agreement SBERT / ngẫu nhiên | 0.5856 / 0.3486 | **0.5964 / 0.3564** (+ TF-IDF 0.7062) | `evaluation_metrics.json` |
| Collection HitRate@10 | (không nêu; code luôn ra 0) | **0.943** | `evaluation_metrics.json` sau khi sửa lỗi |
| Số tệp / dòng code | 9 / 1,453 | **12 / 2,487** | gồm bộ thực nghiệm mới |
| Số test | 36/36 | **53/53** | `pytest tests/test_06_semantic_search` |
| Tiêu chí chọn phim | "văn bản đầy đủ" | overview **hoặc** plot OMDb ≥ 30 ký tự | `corpus.py` |
| *Mới:* thực nghiệm mở rộng | — | xem mục 3 và `docs/06_p06/02_experiments.md` | `artifacts/experiments/experiment_results.json` |

Đã kiểm tra, giữ nguyên: 84,430 phim archive / 96,187 Gold, 1920–2026, 384 chiều.

**Về độ trễ:** laptop tự điều chỉnh xung nhịp nên 5 lần đo cho 12.4 / 17.1 / 18.4 / 19.4 / 20.1 ms. Gần như toàn bộ là bước mã hóa câu truy vấn; phần tìm kiếm ổn định ≈1.2 ms. Nếu demo trên máy khác nên đo lại trên máy đó.

---

## 3. Chương P06 — section mới đề xuất chèn

Chi tiết đầy đủ (phương pháp, toàn bộ bảng, giới hạn) ở `docs/06_p06/02_experiments.md`.

```latex
% ---------------------------------------------------------------------------
\section{Thực nghiệm mở rộng: Bộ đánh giá có đáp án, Ablation văn bản, So sánh mô hình và Fine-tune}
% ---------------------------------------------------------------------------

Đánh giá theo thể loại không đo được việc tìm đúng phim theo mô tả và không phát hiện được hiện tượng truy vấn tự do bị kéo theo tên phim (ví dụ câu ``psychological thriller with memory loss and mind games'' trả về \textit{Mind Games}, \textit{Memory}, \textit{In Memory}). P06 bổ sung module \texttt{experiments.py} với ba bài có đáp án: (i) \textbf{Paraphrase known-item} --- 1,000 truy vấn là plot OMDb, đáp án là chính phim đó với văn bản từ overview TMDB (plot của phim truy vấn được rút khỏi chỉ mục, loại các cặp gần trùng); (ii) \textbf{Collection HitRate@10} trên 661 phim thuộc 234 bộ phim nhiều phần; (iii) \textbf{30 mô tả tự do song ngữ Anh--Việt} không chứa từ nào trong tên phim. Mọi cấu hình chạy trên cùng corpus 10,885 phim, \texttt{seed=42}, $K=10$.

\begin{table}[H]
\centering
\footnotesize
\caption{Ablation thành phần văn bản với \texttt{all-MiniLM-L6-v2} (Para: paraphrase; EN: mô tả tự do tiếng Anh; ``Trùng tên'': tỷ lệ kết quả có tên chứa từ khóa của câu hỏi)}
\label{tab:p06-ablation}
\begin{tabularx}{\textwidth}{>{\raggedright\arraybackslash}X r r r r r r}
\toprule
\textbf{Biến thể văn bản} & \textbf{Para R@10} & \textbf{Para MRR} & \textbf{Coll@10} & \textbf{Agr@10} & \textbf{EN R@10} & \textbf{Trùng tên} \\
\midrule
Overview + Plot & \textbf{0.753} & \textbf{0.656} & 0.815 & 0.578 & 0.867 & 0.060 \\
+ Thể loại & 0.750 & 0.629 & 0.800 & \textbf{0.813} & 0.867 & \textbf{0.057} \\
+ Đạo diễn, diễn viên & 0.697 & 0.567 & 0.874 & 0.786 & 0.800 & 0.097 \\
+ Nhãn, tagline (bỏ tên phim) & 0.702 & 0.563 & 0.926 & 0.798 & 0.867 & 0.097 \\
Đầy đủ, tên phim ở cuối & 0.698 & 0.555 & 0.956 & 0.741 & 0.733 & 0.167 \\
Đầy đủ, tên phim ở đầu (production) & 0.617 & 0.477 & \textbf{0.959} & 0.596 & 0.733 & 0.253 \\
\midrule
\textit{TF-IDF trên văn bản production} & 0.709 & 0.559 & 0.974 & 0.700 & 0.800 & 0.157 \\
\bottomrule
\end{tabularx}
\end{table}

Đặt tên phim ở đầu văn bản là nguyên nhân chính của hiện tượng kéo theo tên (25.3\% kết quả trùng từ với tên phim). Chỉ cần bỏ tên phim, Recall@10 paraphrase tăng từ 0.617 lên 0.702, đồng thuận thể loại từ 0.596 lên 0.798 (vượt TF-IDF 0.700) và Recall@10 mô tả tự do từ 0.733 lên 0.867, đổi lại Collection HitRate giảm nhẹ từ 0.959 xuống 0.926 do các phần phim cùng bộ thường trùng tên. Như vậy kết quả SBERT thua TF-IDF ở Bảng~\ref{tab:p06-model-eval} đến từ cách ghép văn bản chứ không phải từ mô hình.

\begin{table}[H]
\centering
\footnotesize
\caption{So sánh mô hình nhúng (VI: 30 mô tả tiếng Việt; độ trễ gồm mã hóa câu hỏi và tìm kiếm, đo trên cùng CPU)}
\label{tab:p06-models}
\begin{tabularx}{\textwidth}{>{\raggedright\arraybackslash}X c r r r r r}
\toprule
\textbf{Mô hình (biến thể văn bản)} & \textbf{Chiều} & \textbf{Para R@10} & \textbf{Coll@10} & \textbf{EN R@10} & \textbf{VI R@10} & \textbf{ms} \\
\midrule
TF-IDF 1--2 gram (production) & -- & 0.709 & \textbf{0.974} & 0.800 & 0.100 & 11 \\
\texttt{all-MiniLM-L6-v2} (production) & 384 & 0.617 & 0.959 & 0.733 & 0.000 & 20 \\
\texttt{all-MiniLM-L6-v2} (bỏ tên phim) & 384 & 0.702 & 0.926 & \textbf{0.867} & 0.000 & 21 \\
\texttt{all-MiniLM-L6-v2} (Plot + Thể loại) & 384 & \textbf{0.750} & 0.800 & \textbf{0.867} & 0.000 & 21 \\
\texttt{all-mpnet-base-v2} (bỏ tên phim) & 768 & 0.730 & 0.941 & 0.733 & 0.000 & 94 \\
\texttt{multilingual-e5-small} (Plot + Thể loại) & 384 & 0.664 & 0.819 & 0.700 & 0.167 & 39 \\
\texttt{paraphrase-multilingual-MiniLM-L12-v2} (Plot + Thể loại) & 384 & 0.706 & 0.753 & 0.767 & \textbf{0.667} & 36 \\
\bottomrule
\end{tabularx}
\end{table}

MiniLM-L6 vẫn là lựa chọn cân bằng nhất cho tiếng Anh: \texttt{all-mpnet-base-v2} lớn gấp 5 lần chỉ hơn 2.8 điểm Recall@10 paraphrase, nhưng chậm gấp 4.5 lần, chỉ mục gấp đôi và phá hợp đồng 384 chiều với P09/P10. Với tiếng Việt, \texttt{paraphrase-multilingual-MiniLM-L12-v2} tìm đúng 20/30 câu so với 0/30 của MiniLM-L6, với điều kiện đặt cốt truyện lên đầu văn bản: mô hình chỉ đọc 128 token nên khi cốt truyện đứng sau thể loại, tên người và nhãn thì 50.7\% văn bản bị cắt và Recall@10 tiếng Việt chỉ đạt 0.367. Hướng tích hợp đề xuất là định tuyến theo ngôn ngữ: câu hỏi tiếng Việt dùng chỉ mục đa ngôn ngữ thứ hai (thêm 16.7 MB), câu tiếng Anh giữ MiniLM-L6.

Để trả lời câu hỏi ``huấn luyện thêm trên dữ liệu phim có tốt hơn chỉ sửa văn bản không'', P06 fine-tune \texttt{all-MiniLM-L6-v2} bằng module \texttt{finetune.py}. Tín hiệu huấn luyện tự giám sát, không cần gán nhãn: câu neo là plot OMDb, câu dương là văn bản của chính phim đó đã rút plot OMDb, hàm mất mát \texttt{MultipleNegativesRankingLoss} với 31 mẫu âm trong cùng batch. Tập huấn luyện gồm 3,653 phim, loại toàn bộ 1,024 phim đích của bài paraphrase và bài mô tả tự do. Siêu tham số mặc định được chốt trước khi chạy, không tinh chỉnh theo tập chấm: lr $2\times10^{-5}$, batch 32, warm-up 10\%, 1 epoch (114 bước), khoảng 19 phút trên CPU.

\begin{table}[H]
\centering
\footnotesize
\caption{Fine-tune \texttt{all-MiniLM-L6-v2} trên dữ liệu phim (EN@1: số mô tả tự do tiếng Anh đúng ở hạng 1)}
\label{tab:p06-finetune}
\begin{tabularx}{\textwidth}{>{\raggedright\arraybackslash}X r r r r r r}
\toprule
\textbf{Mô hình (biến thể văn bản)} & \textbf{Para R@10} & \textbf{Coll@10} & \textbf{Agr@10} & \textbf{EN R@10} & \textbf{EN@1} & \textbf{Trùng tên} \\
\midrule
Gốc (production) & 0.617 & \textbf{0.959} & 0.596 & 0.733 & 10/30 & 0.253 \\
Fine-tune (production) & \textbf{0.867} & 0.903 & 0.664 & \textbf{0.933} & 24/30 & 0.113 \\
Gốc (bỏ tên phim) & 0.702 & 0.926 & \textbf{0.798} & 0.867 & 15/30 & 0.097 \\
Fine-tune (bỏ tên phim) & 0.859 & 0.855 & 0.674 & 0.900 & \textbf{25/30} & \textbf{0.080} \\
\bottomrule
\end{tabularx}
\end{table}

Fine-tune cải thiện mạnh việc tìm theo mô tả trên các phim mô hình chưa từng thấy khi huấn luyện: Recall@10 paraphrase tăng từ 0.617 lên 0.867, số mô tả tự do đúng ở hạng 1 tăng từ 10 lên 24, và tỷ lệ kết quả trùng tên giảm từ 25.3\% xuống 11.3\% dù văn bản vẫn đặt tên phim ở đầu. Đổi lại, độ tương tự phim--phim giảm: Collection HitRate giảm 5--7 điểm và đồng thuận thể loại của biến thể bỏ tên phim giảm từ 0.798 xuống 0.674, vì mô hình được tối ưu cho ``câu hỏi $\to$ phim'' nên bớt chú ý tới thể loại, đạo diễn và diễn viên. Bài paraphrase cùng dạng với nhiệm vụ huấn luyện nên mức tăng ở đây là cận trên; kết quả mới có 1 lần chạy. Do đó fine-tune được ghi nhận là hướng phát triển cho đường tìm theo mô tả, còn độ tương tự phim--phim nên giữ mô hình gốc. Tiếng Việt vẫn đạt 0/30 vì dữ liệu huấn luyện toàn tiếng Anh. Kiến trúc giữ nguyên nên độ trễ và kích thước chỉ mục không đổi.
```

## 3b. Sửa các đoạn đã có trong Chương P06 (và 1 chỗ ở Chương P10)

Các đoạn dưới đây còn số liệu cũ (dữ liệu 28/10: 10,795 phim, 9.33 ms, 283 tựa trùng) hoặc mô tả sai so với code.
Mỗi mục: tìm đúng chuỗi **Cũ** trong `BaoCao_TongKet_IT4930.tex` và thay bằng **Mới** (đã kiểm tra mỗi chuỗi Cũ xuất hiện đúng 1 lần trong bản báo cáo trên `main`).
Số liệu lấy từ `artifacts/evaluation_metrics.json`, `index_meta.json` (bản 29/11) và lần chạy lại Top-5 ngày 06/12/2026.

> **Hình:** 3 hình trong `docs/06_p06/figures/` đã được vẽ lại trên dữ liệu 29/11 ngay trong nhánh này,
> khớp với các chú thích mới bên dưới. Không cần làm gì thêm với hình.

**1. Đoạn mở đầu chương**

Cũ:
```latex
Hệ thống làm giàu văn bản đa nguồn cho 10,795 phim có cốt truyện (1920--2026), nhúng bằng Bi-Encoder \texttt{all-MiniLM-L6-v2} (384 chiều, 16.58 MB RAM), đạt độ trễ đầu cuối 9.33 ms trên CPU (107.2 QPS) và
```
Mới:
```latex
Hệ thống làm giàu văn bản đa nguồn cho 10,885 phim có cốt truyện (1920--2026), nhúng bằng Bi-Encoder \texttt{all-MiniLM-L6-v2} (384 chiều, 16.72 MB RAM), đạt độ trễ đầu cuối khoảng 17 ms trên CPU (dao động 12--20 ms giữa các lần đo; riêng phép tìm kiếm $\approx$ 1.2 ms) và
```

**2. Mục 7.1, đoạn đầu**

Cũ:
```latex
để thu hồi Top-$K$ ứng viên sát nghĩa nhất trong dưới 10 ms. Cấu trúc mã nguồn \texttt{src/06\_semantic\_search/} gồm \textbf{9 tệp Python (1,453 dòng)}
```
Mới:
```latex
để thu hồi Top-$K$ ứng viên sát nghĩa nhất trong khoảng 17 ms trên CPU. Cấu trúc mã nguồn \texttt{src/06\_semantic\_search/} gồm \textbf{12 tệp Python (2,487 dòng)}
```

**3. Bảng tab:p06_files — visualize.py**

Cũ:
```latex
\texttt{visualize.py} & 345 dòng (13.1 KB) &
```
Mới:
```latex
\texttt{visualize.py} & 345 dòng (13.2 KB) &
```

**4. Bảng tab:p06_files — evaluation.py**

Cũ:
```latex
\texttt{evaluation.py} & 278 dòng (11.7 KB) & Đánh giá định lượng trên 500 phim mẫu (Agr.@10, Jaccard@10, ILD@10, độ trễ) đối chiếu TF-IDF \& Random. \\
```
Mới:
```latex
\texttt{evaluation.py} & 286 dòng (12.0 KB) & Đánh giá định lượng trên 500 phim mẫu (Agr.@10, Jaccard@10, ILD@10, Collection HitRate@10, độ trễ) đối chiếu TF-IDF \& Random. \\
```

**5. Bảng tab:p06_files — corpus.py**

Cũ:
```latex
\texttt{corpus.py} & 210 dòng (8.6 KB) & Trích xuất 10,795 phim giàu cốt truyện từ Gold/Silver và hàm làm giàu văn bản đa tầng \texttt{compose\_text}. \\
```
Mới:
```latex
\texttt{corpus.py} & 211 dòng (8.7 KB) & Trích xuất 10,885 phim có overview TMDB hoặc plot OMDb từ 30 ký tự trở lên từ Gold/Silver và hàm ghép văn bản 8 trường \texttt{compose\_text}. \\
```

**6. Bảng tab:p06_files — index.py, search.py**

Cũ:
```latex
\texttt{index.py}, \texttt{search.py} & 336 dòng (12.6 KB) & Chỉ mục ma trận chuẩn hóa $L_2$, chọn Top-$K$ bằng \texttt{argpartition}, phân giải 283 tựa trùng tên
```
Mới:
```latex
\texttt{index.py}, \texttt{search.py} & 342 dòng (12.8 KB) & Chỉ mục ma trận chuẩn hóa $L_2$, chọn Top-$K$ bằng \texttt{argpartition}, phân giải 284 tựa trùng tên
```

**7. Bảng tab:p06_files — run.py, embedder.py**

Cũ:
```latex
\texttt{run.py}, \texttt{embedder.py} & 207 dòng (8.9 KB) &
```
Mới:
```latex
\texttt{run.py}, \texttt{embedder.py} & 207 dòng (8.7 KB) &
```

**8. Bảng tab:p06_files — config.py (bỏ τ_min không có trong code) + thêm dòng bộ thực nghiệm**

Cũ:
```latex
\texttt{config.py}, \texttt{\_\_init\_\_.py} & 77 dòng (2.5 KB) & Cấu hình đường dẫn artifact, ngưỡng lọc Cosine $\tau_{\min}=0.45$ và giao diện công khai. \\
```
Mới:
```latex
\texttt{config.py}, \texttt{\_\_init\_\_.py} & 77 dòng (2.5 KB) & Cấu hình đường dẫn artifact, mô hình, số chiều, độ sâu truy hồi mặc định ($K=50$) và giao diện công khai; ngưỡng \texttt{min\_score} là tham số tùy chọn, mặc định tắt. \\
\texttt{experiments.py}, \texttt{freetext\_queries.py}, \texttt{finetune.py} & 1,019 dòng (44.6 KB) & Bộ thực nghiệm: 3 bài có đáp án, ablation 6 biến thể văn bản, so sánh 5 mô hình, fine-tune MiniLM-L6; 30 truy vấn song ngữ. \\
```

**9. Khung cam phạm vi kho phim (tiêu đề)**

Cũ:
```latex
\textbf{Phân định phạm vi kho phim (10,795 vs. 84,430 phim archive):}
```
Mới:
```latex
\textbf{Phân định phạm vi kho phim (10,885 vs. 84,430 phim archive):}
```

**10. Khung cam phạm vi kho phim (nội dung)**

Cũ:
```latex
\textbf{10,795 phim giàu cốt truyện (1920--2026)}
```
Mới:
```latex
\textbf{10,885 phim giàu cốt truyện (1920--2026)}
```

**11. Mục 7.2 — ma trận nhúng**

Cũ:
```latex
$E \in \mathbb{R}^{10795 \times 384}$ (\texttt{float32}, dung lượng đúng \textbf{16.58 MB})
```
Mới:
```latex
$E \in \mathbb{R}^{10885 \times 384}$ (\texttt{float32}, dung lượng đúng \textbf{16.72 MB})
```

**12. Mục 7.2 — chi phí tìm kiếm**

Cũ:
```latex
phép đo tương đồng Cosine với toàn bộ 10,795 phim quy về đúng một phép nhân ma trận--vector $E\hat{\mathbf{q}}$ ($4.1 \times 10^6$ FLOPs, tốn $0.69$ ms) và chọn Top-$K$ bằng \texttt{argpartition} độ phức tạp $O(N)$ ($0.09$ ms).
```
Mới:
```latex
phép đo tương đồng Cosine với toàn bộ 10,885 phim quy về đúng một phép nhân ma trận--vector $E\hat{\mathbf{q}}$ ($\approx 4.2 \times 10^6$ phép nhân--cộng, $\approx 1.0$ ms) và chọn Top-$K$ bằng \texttt{argpartition} độ phức tạp $O(N)$ ($\approx 0.2$ ms).
```

**13. Mục 7.2 — compose_text (8 trường, độ phủ, 284 tựa trùng)**

Cũ:
```latex
hàm \texttt{compose\_text} ghép 5 tầng thông tin (độ dài trung bình 474.2 ký tự $\approx 85$ WordPiece tokens): \textit{Tựa phim (Năm)} $\Vert$ \textit{Thể loại} (phủ 93.9\%) $\Vert$ \textit{Đạo diễn} (98.1\%) $\Vert$ \textit{Top 3 Diễn viên} (95.4\%) $\Vert$ \textit{Top 8 Nhãn MovieLens} (27.7\%) $\Vert$ \textit{Tagline} (50.2\%) $\Vert$ \textit{Overview TMDB + Plot OMDb} (20.4\%). Ngoài ra, bộ phân giải \texttt{resolve\_title(title, release\_year)} phân biệt rõ \textbf{283 tựa phim trùng tên} qua các thập kỷ.
```
Mới:
```latex
hàm \texttt{compose\_text} ghép 8 trường thông tin (độ dài trung bình 533.6 ký tự $\approx 124$ WordPiece token; 99.4\% văn bản nằm trọn giới hạn 256 token): \textit{Tựa phim (Năm)} $\Vert$ \textit{Thể loại} (phủ 93.9\%) $\Vert$ \textit{Đạo diễn} (98.3\%) $\Vert$ \textit{Top 3 Diễn viên} (95.4\%) $\Vert$ \textit{Top 8 Nhãn MovieLens} (27.5\%) $\Vert$ \textit{Tagline} (49.8\%) $\Vert$ \textit{Overview TMDB} (98.8\%) $\Vert$ \textit{Plot OMDb} (65.1\%, bỏ qua nếu trùng overview). Ngoài ra, bộ phân giải \texttt{resolve\_title(title, release\_year)} phân biệt rõ \textbf{284 tựa phim trùng tên} qua các thập kỷ.
```

**14. Mục 7.3 — ý 1 (Agreement, ILD, Collection)**

Cũ:
```latex
TF-IDF đạt Agreement thể loại cao hơn (0.7026) do khớp cơ học theo chuỗi từ khóa lặp lại, trong khi Sentence-BERT đạt Agreement 0.5856 (vượt xa 0.3486 ngẫu nhiên) nhưng sở hữu độ đa dạng danh mục cao hơn hẳn (\textbf{ILD@10 $= 0.7690$} vs. $0.7139$), kết nối được các tác phẩm cùng chiều sâu nghệ thuật dù khác nhãn thể loại cứng.
```
Mới:
```latex
TF-IDF đạt Agreement thể loại cao hơn (0.7062) do khớp trực tiếp tên thể loại và từ khóa có sẵn trong văn bản, trong khi Sentence-BERT đạt Agreement 0.5964 (vượt xa 0.3564 ngẫu nhiên) với độ đa dạng danh mục cao hơn (\textbf{ILD@10 $= 0.7736$} vs. $0.7124$). Cả hai cùng đạt Collection HitRate@10 0.943 (ngẫu nhiên 0.000). Phần thực nghiệm mở rộng (Bảng~\ref{tab:p06-ablation}) cho thấy khoảng cách Agreement với TF-IDF chủ yếu do tên phim được đặt ở đầu văn bản.
```

**15. Mục 7.3 — ý 2 (Cosine, bỏ τ_min, độ trễ)**

Cũ:
```latex
Cặp phim ngẫu nhiên có Cosine trung bình $\mu = 0.2487$ ($\sigma = 0.0912$), còn nhóm Top-10 tương đồng đạt $\approx 0.52$, củng cố ngưỡng lọc nhiễu $\tau_{\min}=0.45$. Độ trễ trung bình đầu cuối đạt \textbf{9.33 ms} (mã hóa truy vấn 8.53 ms + nhân ma trận 0.69 ms + \texttt{argpartition} 0.09 ms), tương đương thông lượng \textbf{107.2 QPS} trên CPU.
```
Mới:
```latex
Cặp phim ngẫu nhiên có Cosine trung bình $\mu = 0.2474$ ($\sigma = 0.0919$; phân vị 95 là 0.396, phân vị 99 là 0.474), còn nhóm Top-10 lân cận đạt trung bình $\approx 0.55$; vì vậy 0.45 được dùng làm ngưỡng tham khảo cho tham số tùy chọn \texttt{min\_score} (mặc định không bật). Lần đo độ trễ trong Hình~\ref{fig:p06-latency} đạt \textbf{20.05 ms} (mã hóa truy vấn 18.84 ms + nhân ma trận 1.01 ms + \texttt{argpartition} 0.20 ms; p95 25.5 ms, $\approx$ 50 QPS). Qua 5 lần đo, độ trễ trung bình khoảng 17 ms, dao động 12--20 ms do CPU laptop tự điều chỉnh xung nhịp; riêng phần tìm kiếm ổn định $\approx$ 1.2 ms.
```

**16. Bảng tab:p06-model-eval (số mới, thêm cột Collection, bỏ 14.20 ms không tái lập được)**

Cũ:
```latex
\begin{tabularx}{\textwidth}{>{\raggedright\arraybackslash}X r r r r}
\toprule
\textbf{Mô hình đối chứng} & \textbf{Agreement@10} & \textbf{Jaccard@10} & \textbf{ILD@10} & \textbf{Độ trễ TB} \\
\midrule
\textbf{Sentence-BERT (Enriched 384-d)} & \textbf{0.5856} & \textbf{0.2936} & \textbf{0.7690} & \textbf{9.33 ms} \\
TF-IDF Baseline (Sparse BoW) & 0.7026 & 0.4141 & 0.7139 & 14.20 ms \\
Lấy mẫu ngẫu nhiên (Random) & 0.3486 & 0.1368 & 0.8662 & $<0.10$ ms \\
```
Mới:
```latex
\begin{tabularx}{\textwidth}{>{\raggedright\arraybackslash}X r r r r r}
\toprule
\textbf{Mô hình đối chứng} & \textbf{Agreement@10} & \textbf{Jaccard@10} & \textbf{ILD@10} & \textbf{Coll.@10} & \textbf{Độ trễ TB} \\
\midrule
\textbf{Sentence-BERT (Enriched 384-d)} & 0.5964 & 0.3040 & 0.7736 & \textbf{0.943} & $\approx$17 ms \\
TF-IDF Baseline (Sparse BoW) & \textbf{0.7062} & \textbf{0.4204} & 0.7124 & \textbf{0.943} & $\approx$11 ms \\
Lấy mẫu ngẫu nhiên (Random) & 0.3564 & 0.1479 & 0.8670 & 0.000 & $<0.10$ ms \\
```

**17. Hình fig:p06-embedding-space — chú thích**

Cũ:
```latex
\caption{Không gian nhúng 2D 10,795 phim (trái)
```
Mới:
```latex
\caption{Không gian nhúng 2D 10,885 phim (trái)
```

**18. Hình fig:p06-latency — chú thích**

Cũ:
```latex
phân rã độ trễ truy vấn 9.33 ms trên CPU (phải).}
```
Mới:
```latex
phân rã độ trễ truy vấn của một lần đo (20.05 ms) trên CPU (phải).}
```

**19. Mục 7.3 — đoạn kiểm chứng Inception/Interstellar (kết quả mới; bỏ câu sai về score_candidates)**

Cũ:
```latex
Kiểm chứng định tính trên hai phim quen thuộc cho kết quả sát chủ đề (Bảng~\ref{tab:p06-cases}): truy vấn \textit{Inception (2010)} trả về \textit{Source Code (2011, 0.5278)}, \textit{Déjà Vu (2006, 0.5162)}, \textit{Total Recall (1990, 0.5143)}, \textit{Vanilla Sky (2001, 0.4989)}; truy vấn \textit{Interstellar (2014)} trả về \textit{Dune (2021, 0.5976)}, \textit{Prometheus (2012, 0.5824)}, \textit{2001: A Space Odyssey (1968, 0.5664)} và \textit{Close Encounters of the Third Kind (1977, 0.5594)}. Hàm \texttt{score\_candidates} được P09 gọi trực tiếp làm tín hiệu \texttt{plot\_semantics}.
```
Mới:
```latex
Kiểm chứng định tính trên hai phim quen thuộc (Bảng~\ref{tab:p06-cases}): truy vấn \textit{Inception (2010)} trả về các phim khoa học viễn tưởng và giật gân trí tuệ như \textit{Transcendence (2014, 0.5333)}, \textit{Total Recall (1990, 0.5197)} và \textit{Escape Plan (2013, 0.5098)}; truy vấn \textit{Interstellar (2014)} trả về \textit{Prometheus (2012, 0.6264)}, \textit{Journey to the Center of the Earth (2008, 0.5903)} và \textit{The Martian (2015, 0.5789)}. Hai kết quả \textit{Alien Spa} và \textit{Alienation} (2026) có văn bản rất ngắn (khoảng 300 ký tự so với trung bình 534), nên phần đầu văn bản gồm tên phim và thể loại chiếm tỷ trọng lớn trong vector --- đúng giới hạn được phân tích ở phần thực nghiệm mở rộng. P09 dùng lại chính ma trận nhúng này để tính đặc trưng \texttt{p06\_semantic\_cosine} giữa phim gốc và ứng viên ở Tầng 2, giải thích qua nhóm TreeSHAP \texttt{plot\_semantics}.
```

**20. Bảng tab:p06-cases (Top-5 đo lại trên corpus 10,885 phim)**

Cũ:
```latex
1 & \textit{Source Code} (2011) & 0.5278 & 1 & \textit{Dune} (2021) & 0.5976 \\
2 & \textit{The Taking of Pelham 1 2 3} (2009) & 0.5223 & 2 & \textit{Alienation} (2026) & 0.5866 \\
3 & \textit{Déjà Vu} (2006) & 0.5162 & 3 & \textit{Prometheus} (2012) & 0.5824 \\
4 & \textit{The Number 23} (2007) & 0.5147 & 4 & \textit{Journey to the Center of the Earth} (2008) & 0.5754 \\
5 & \textit{Total Recall} (1990) & 0.5143 & 7 & \textit{2001: A Space Odyssey} (1968) & 0.5664 \\
```
Mới:
```latex
1 & \textit{Transcendence} (2014) & 0.5333 & 1 & \textit{Prometheus} (2012) & 0.6264 \\
2 & \textit{In the Grey} (2026) & 0.5309 & 2 & \textit{Alien Spa} (2026) & 0.5951 \\
3 & \textit{Total Recall} (1990) & 0.5197 & 3 & \textit{Alienation} (2026) & 0.5936 \\
4 & \textit{Escape Plan} (2013) & 0.5098 & 4 & \textit{Journey to the Center of the Earth} (2008) & 0.5903 \\
5 & \textit{The Taking of Pelham 1 2 3} (2009) & 0.5065 & 5 & \textit{The Martian} (2015) & 0.5789 \\
```

**21. Mục kiểm thử — câu dẫn**

Cũ:
```latex
gồm \textbf{3 tệp với 36 ca kiểm thử}, đạt \textbf{36/36 PASSED}
```
Mới:
```latex
gồm \textbf{4 tệp với 53 ca kiểm thử}, đạt \textbf{53/53 PASSED}
```

**22. Bảng tab:p06_pytest — tiêu đề cột**

Cũ:
```latex
\textbf{Tệp kiểm thử (36 ca, 100\% PASSED)}
```
Mới:
```latex
\textbf{Tệp kiểm thử (53 ca, 100\% PASSED)}
```

**23. Bảng tab:p06_pytest — test_corpus.py**

Cũ:
```latex
\texttt{test\_corpus.py} & Nạp dữ liệu Gold/Silver, làm giàu văn bản 5 tầng \texttt{compose\_text} và loại bỏ bản ghi rỗng. \\
```
Mới:
```latex
\texttt{test\_corpus.py} & Hàm ghép văn bản \texttt{compose\_text} (thứ tự trường, trường làm giàu, bỏ trường thiếu, thiếu năm), giới hạn corpus ở lát TMDB, văn bản không rỗng và ngưỡng 30 ký tự. \\
```

**24. Bảng tab:p06_pytest — test_index.py**

Cũ:
```latex
\texttt{test\_index.py} & Chuẩn hóa vector $L_2$, kích thước ma trận $10{,}795 \times 384$, lưu/nạp artifact nhị phân. \\
```
Mới:
```latex
\texttt{test\_index.py} & Top-$K$ theo thứ tự điểm, loại phim gốc, lọc \texttt{min\_score}/thể loại/năm, \texttt{score\_candidates}, hợp đồng 7 cột bàn giao, từ chối corpus và ma trận nhúng lệch dòng, lưu/nạp artifact. \\
```

**25. Bảng tab:p06_pytest — test_search.py + thêm dòng test_experiments.py**

Cũ:
```latex
\texttt{test\_search.py} & Truy hồi Top-$K$ bằng \texttt{argpartition}, phân giải 283 tựa trùng tên và API \texttt{score\_candidates} cho P09. \\
```
Mới:
```latex
\texttt{test\_search.py} & API \texttt{SemanticMovieRetriever}: tìm theo văn bản và theo phim mẫu, phân giải tựa trùng tên theo năm, TF-IDF baseline, công thức chỉ số đánh giá, kiểm tra số chiều nhúng. \\
\texttt{test\_experiments.py} & Biến thể văn bản, bộ đánh giá paraphrase/collection/song ngữ, chỉ số Recall/MRR (hạng bi quan khi hòa điểm), tách tập huấn luyện fine-tune khỏi tập chấm và sửa lỗi Collection HitRate. \\
```

**26. Chương P10 (MyCine) — số phim có embedding P06**

Cũ:
```latex
ngoài phạm vi 10,795 phim có embedding đầy đủ
```
Mới:
```latex
ngoài phạm vi 10,885 phim có embedding đầy đủ
```

---

## 3c. Chỗ cần sửa ngoài báo cáo (slide, kịch bản, tài liệu, code của phần khác)

Các tệp dưới đây không thuộc P06 nhưng còn số liệu P06 cũ (10,795 phim, 9.33 ms). Đề xuất thay như sau:

| # | Tệp : dòng | Cũ | Mới | Ai sửa |
|---|---|---|---|---|
| 1 | `Slide_ThuyetTrinh_IT4930.tex:137` | `Sentence-BERT 384-d (10,795 phim)` | `Sentence-BERT 384-d (10,885 phim)` | Bảo (slide) |
| 2 | `KICH_BAN_THUYET_TRINH_TAM_THOI_IT4930.md:270` | `` `10.795` phim``, ``**`9.33 ms`** (`p95 = 11.43 ms`, `107.2 QPS`)`` | `` `10.885` phim``, ``khoảng **`17 ms`** trên CPU (dao động 12–20 ms; riêng tìm kiếm ≈1.2 ms)`` | Bảo |
| 3 | `KICH_BAN_THUYET_TRINH_TAM_THOI_IT4930.md:290` | `` `9.33 ms` (`p95 = 11.43 ms`)``, `` `10.795` phim`` | `` khoảng `17 ms` ``, `` `10.885` phim`` | Bảo |
| 4 | `PhanTich_Luong_HeThong_SOICT_Movie_DSS.md:132` | `` `10.795` phim có mô tả đầy đủ; độ trễ truy vấn Cosine TB `9.33 ms` (`p95 = 11.43 ms`, `107.2 QPS`)`` | `` `10.885` phim có mô tả (overview TMDB hoặc plot OMDb); độ trễ truy vấn khoảng `17 ms` trên CPU`` | Bảo |
| 5 | `src/10_web_dashboard/storytelling_mode.py:463` (chữ hiển thị trên Web) | `Nhúng 10.795 vector 384 chiều, tìm kiếm ngữ nghĩa tương đồng cosine $<15\text{ms}$.` | `Nhúng 10.885 vector 384 chiều, tìm kiếm ngữ nghĩa tương đồng cosine khoảng 17 ms trên CPU.` | P10 |
| 6 | `src/10_web_dashboard/storytelling_mode.py:230` | `p06_count = 10795` (giá trị mặc định khi không đọc được `index_meta.json`) | `p06_count = 10885` | P10 |
| 7 | `src/09_hybrid_recommender/candidate_retrieval.py:83` (chú thích code) | `all 10,795 normalized vectors (<0.5 ms)` | `all 10,885 normalized vectors (~1 ms)` | P09 |

Không cần sửa theo P06: Top-5 *Inception* ở Slide 7, kịch bản (dòng 212, 220) và `PhanTich…md:160–167`
(*The Dark Knight, Total Recall, Déjà Vu, Interstellar, Catch Me If You Can*) là kết quả **xếp hạng lai của P09**,
không phải Top-5 thuần P06 trong bảng `tab:p06-cases`. Hai bảng khác nhau là đúng.

Đã sửa trong nhánh P06 (không cần làm thêm): `README.md` (dòng P06), `docs/06_p06/README.md`,
`docs/06_p06/01_corpus_scope.md`, 3 hình `docs/06_p06/figures/`; `docs/06_p06/chapter_p06.tex` được đánh dấu là bản thảo cũ (báo cáo không nạp tệp này).

### ⚠️ Lưu ý khi demo: câu hỏi tiếng Việt

`api/services.py → semantic_search()` (ô "Theo mô tả" của MyCine) truyền nguyên câu người dùng gõ xuống
`p06_retriever.search_text()`. Mô hình `all-MiniLM-L6-v2` chỉ học tiếng Anh, nên câu tiếng Việt cho kết quả gần như ngẫu nhiên:

| Câu hỏi | Kết quả Top-10 của bản đang chạy |
|---|---|
| "Tôi muốn xem phim siêu anh hùng." | 0/10 phim siêu anh hùng (Portraits, Hangman, The Hanged Woman…; điểm 0.24–0.32 ≈ mức ngẫu nhiên) |
| "I want to watch a superhero movie." | ≈ 9/10 đúng (Batman v Superman, Superman, Watchmen, Justice League, Iron Man…) |
| Câu tiếng Việt với MiniLM đa ngôn ngữ (thí nghiệm) | ≈ 6–7/10 đúng (Justice League, Batman & Robin, The Incredibles, Suicide Squad…) |

**Khuyến nghị:** khi demo ô tìm theo mô tả, gõ câu **tiếng Anh**. Trên bộ 30 câu, tiếng Việt đạt 0/30, còn tiếng Anh đạt 22/30 trong Top-10.

### Cần nhóm quyết định (code đã sẵn, production chưa đổi)

| # | Đề xuất | Lợi ích (số đo) | Chi phí / ảnh hưởng |
|---|---|---|---|
| 1 | Bỏ tên phim khỏi văn bản nhúng (`no_title`) | Paraphrase R@10 0.617 → 0.702; Agreement 0.596 → 0.798; kết quả trùng tên 25% → 10% | Build lại ~5 phút; vẫn 384 chiều, cùng tệp và cột; số P09/P10 trong báo cáo thay đổi, P09 nên train lại |
| 2 | Định tuyến câu tiếng Việt sang `paraphrase-multilingual-MiniLM-L12-v2` | Tiếng Việt 0/30 → 20/30 | Thêm chỉ mục 16.7 MB, ~36 ms/câu; sửa API P06 và chỗ gọi ở P09/MyCine |
| 3 | Fine-tune MiniLM-L6 cho ô tìm theo mô tả | Paraphrase R@10 → 0.867; tiếng Anh đúng hạng 1 từ 10/30 lên 24/30 | Collection −5..7 điểm; P09 phải train lại → chỉ ghi là hướng phát triển |

Nếu chưa kịp quyết, giữ production hiện tại: báo cáo (mục 3) đã viết các thay đổi này là **đề xuất có số liệu**, chưa phải là đã áp dụng.

---

## 4. Giải thích chi tiết đóng góp của P06 (để nắm khi thuyết trình)

### 4.1. Vai trò trong hệ thống
P06 là nhánh **nội dung** của hệ gợi ý: biến mỗi phim thành một vector 384 chiều mô tả "phim nói về cái gì", nhờ đó:
- Người dùng gõ mô tả tự do hoặc chọn một phim mẫu → nhận danh sách phim gần nghĩa.
- Phim mới chưa có ai chấm điểm (cold-start) vẫn được gợi ý, việc mà lọc cộng tác P07 không làm được.

### 4.2. Đóng góp 1 — Xây corpus văn bản đủ giàu
- **Vấn đề:** 84,430/96,187 phim Gold là phim archive MovieLens không có tóm tắt. Overview TMDB thường chỉ 1–3 câu (trung bình 262 ký tự).
- **Giải pháp:** chỉ lấy phim `tmdb_2026` có overview hoặc plot OMDb ≥ 30 ký tự → 10,885 phim; phim archive vẫn được P07/P05 phục vụ ở tầng hợp nhất P09. `compose_text` ghép 8 trường từ 7 bảng: `dim_movie`, `bridge_movie_genre` + `dim_genre`, `bridge_movie_person` + `dim_person`, `silver_movie_enrichment`, `silver_tags`.
- **Độ phủ:** thể loại 93.9%, đạo diễn 98.3%, diễn viên 95.4%, overview 98.8%, plot OMDb 65.1%, tagline 49.8%, nhãn 27.5%. Trung bình 124 token; 68 phim (0.62%) vượt 256 token.

### 4.3. Đóng góp 2 — Tìm kiếm chính xác, nhanh, không cần FAISS
- Phim mã hóa trước một lần; khi truy vấn chỉ mã hóa câu hỏi.
- Chuẩn hóa L2 → cosine = tích vô hướng → một phép nhân ma trận × vector (≈4.2 × 10⁶ phép nhân-cộng).
- `argpartition` chọn Top-K trong O(N) thay vì sắp xếp cả N.
- Ma trận 16.72 MB, tìm kiếm ≈1.2 ms → chưa cần ANN (ANN có sai số xấp xỉ, chỉ đáng dùng ở hàng triệu vector).
- ~94% độ trễ là mã hóa câu hỏi; muốn nhanh hơn phải tăng tốc bước đó (GPU, ONNX, lượng tử hóa).

### 4.4. Đóng góp 3 — Hợp đồng bàn giao cho P09/P10
- `movie_key` làm khóa (284 tựa trùng); `resolve_title` khớp chính xác rồi lọc theo năm.
- Artifact: `movie_corpus.parquet` (10,885 × 18), `movie_embeddings.npy` (10,885 × 384), `index_meta.json`; dòng i của corpus ↔ vector i.
- 7 cột kết quả cố định; test khóa hợp đồng: `test_result_columns_are_the_p09_handoff_contract`, `test_mismatched_corpus_and_embeddings_are_rejected`, `test_save_and_load_roundtrip`.
- Nơi dùng: P09 `candidate_retrieval.py` (35 ứng viên Tầng 1), `hybrid_ranker.py` (`p06_semantic_cosine`), nhóm TreeSHAP `plot_semantics`; P10 `data_gateway.py` + `subsystem1_recommender.py` (Phân hệ 1).

### 4.5. Đóng góp 4 — Bộ đánh giá có đáp án, ablation, so sánh mô hình và fine-tune
- **Vì sao:** đánh giá cũ chỉ đo qua thể loại, nên (a) TF-IDF "thắng" mà không rõ lý do, (b) không đo được tìm theo mô tả, (c) chỉ số Collection bị lỗi luôn bằng 0.
- **Ba bài có đáp án:**
  - *Paraphrase:* plot OMDb và overview TMDB là hai đoạn viết độc lập về cùng một phim → tìm được nhau nghĩa là hiểu nghĩa, không phải khớp từ. Rút plot của phim truy vấn khỏi chỉ mục để không lộ đáp án; loại 2,267 cặp gần trùng (còn 4,676 cặp hợp lệ, lấy mẫu 1,000).
  - *Collection:* các phần phim cùng bộ nên đứng gần nhau.
  - *Song ngữ:* 30 câu không chứa từ trong tên phim → vừa đo tìm theo mô tả, vừa lộ ra lỗi kéo theo tên.
- **Phát hiện chính:**
  1. Tên phim đặt đầu văn bản → 25% kết quả chỉ trùng từ với tên. Bỏ tên phim cải thiện gần như mọi chỉ số (Collection giảm nhẹ 3 điểm).
  2. "SBERT thua TF-IDF" là do cách ghép văn bản: bỏ tên phim thì SBERT ngang TF-IDF ở paraphrase và vượt ở thể loại, mô tả tự do.
  3. Tiếng Việt: MiniLM-L6 0/30; MiniLM đa ngôn ngữ 20/30 khi đặt cốt truyện lên đầu (mô hình chỉ đọc 128 token).
  4. mpnet không đáng đổi: chậm 4.5 lần, 768 chiều.
  5. Fine-tune (3,653 cặp plot OMDb → văn bản phim, tách khỏi tập chấm, 1 epoch, 19 phút CPU): paraphrase R@10 0.617 → 0.867, mô tả tự do đúng hạng 1 từ 10/30 lên 24/30, trùng tên 25% → 11%; nhưng Collection −5..7 điểm và Agreement của biến thể bỏ tên phim 0.798 → 0.674. Tốt cho tìm theo mô tả, kém hơn cho phim tương tự → hướng phát triển, không thay production.
- **Một lỗi đo lường đã tự phát hiện và sửa:** ban đầu tính hạng "lạc quan" khi hòa điểm, làm TF-IDF với câu tiếng Việt (không khớp từ nào, mọi điểm = 0) trông như đúng 80%. Đã đổi sang hạng bi quan và thêm test.

### 4.6. Kết quả production (giữ nguyên trong báo cáo cho tới khi nhóm quyết định đổi)

| Mô hình | Agreement@10 | Jaccard@10 | ILD@10 | Collection@10 |
|---|---|---|---|---|
| Sentence-BERT | 0.5964 | 0.3040 | 0.7736 | 0.943 |
| TF-IDF | 0.7062 | 0.4204 | 0.7124 | 0.943 |
| Ngẫu nhiên | 0.3564 | 0.1479 | 0.8670 | 0.000 |

(Collection ở bảng này chỉ trên ~35 phim thuộc bộ phim nhiều phần nằm trong 500 phim mẫu; con số đáng tin hơn là bài 661 phim ở mục 3.)

---

## 5. Câu hỏi phản biện có thể gặp

1. **"Sao SBERT thua TF-IDF?"** — Ablation cho thấy do tên phim đặt đầu văn bản: bỏ tên phim thì Agreement 0.798 > TF-IDF 0.700, paraphrase ngang nhau, mô tả tự do cao hơn. TF-IDF còn được lợi vì tên thể loại có sẵn trong văn bản.
2. **"Sao không chuyển luôn sang biến thể tốt hơn?"** — Đổi văn bản làm thay đổi kết quả P09/P10 đã chốt trong báo cáo; nhóm đang cân nhắc. Thay đổi không phá hợp đồng (vẫn 384 chiều, cùng tệp và cột), chỉ cần build lại.
3. **"Bộ 30 câu do nhóm tự viết, có thiên vị không?"** — Có giới hạn đó, nên chỉ dùng để thấy chênh lệch lớn (0/30 vs 20/30). Kết luận chính dựa trên bài paraphrase 1,000 truy vấn tự động (sai số ±1.5 điểm).
4. **"Sao không dùng mô hình lớn hơn?"** — Đã thử mpnet: chậm 4.5 lần, chỉ mục gấp đôi, không tốt hơn ở mô tả tự do.
4b. **"Sao không huấn luyện lại mô hình trên dữ liệu phim?"** — Đã thử fine-tune với tập train tách hẳn khỏi tập chấm. Tìm theo mô tả tăng mạnh (paraphrase R@10 0.617 → 0.867), nhưng gợi ý phim tương tự giảm (Collection −5..7 điểm), và đổi embedding buộc P09 phải train lại. Vì vậy em ghi là hướng phát triển cho ô tìm theo mô tả. Lưu ý: bài paraphrase cùng dạng với bài train nên mức tăng là cận trên, mới chạy 1 lần.
5. **"Bỏ 84,430 phim thì tìm phim cũ thế nào?"** — Qua P07 (hành vi) và P05 (nhãn) trong tầng hợp nhất P09.
6. **"Độ trễ sao dao động?"** — Laptop tự đổi xung nhịp CPU; 12–20 ms qua 5 lần đo. Phần tìm kiếm ổn định ≈1.2 ms và tăng tuyến tính theo số phim.
7. **"Corpus lớn lên thì sao?"** — 100 nghìn phim ≈ 150 MB, ~10 ms cho phép nhân. Hàng triệu phim mới cần FAISS/ANN; lớp `SemanticIndex` tách riêng nên thay được mà không đổi API.
