# Ablation semantic A1–A3

Ablation dùng **unique canonical tags**: một document là một tag, khác semantic chính dùng document theo phim. Các biến thể/seed dùng chung tập tag cố định, cùng thứ tự `tag_key`, reference và mẫu geometry. Đổi seed mô hình không đổi thành phần dữ liệu.

## Pipeline cơ sở

Frozen SentenceTransformer embeddings → UMAP-5d → HDBSCAN → cộng word counts theo cụm non-noise → c-TF-IDF với `reduce_frequent_words=True` → keywords.

Nhánh `bertopic_tag` ghép các thành phần bằng code ablation, không gọi toàn bộ API `BERTopic.fit_transform()`, không merge về K cố định. Encoder không fine-tune. Reducer/clustering fit và được đánh giá nội tại trên cùng tập tag cố định: protocol **transductive intrinsic**, không phải held-out generalization.

## A1 — Giảm chiều

| Variant | Reducer |
| --- | --- |
| `umap_5d` | UMAP 5 chiều, pipeline cơ sở |
| `umap_2d` | UMAP 2 chiều |
| `tsne_2d` | t-SNE 2 chiều |
| `pca_5d` | PCA 5 chiều |

Giữ embeddings, cấu hình HDBSCAN và c-TF-IDF sqrt; fit lại reducer/clustering. UMAP-2d là đối chứng cùng số chiều với t-SNE-2d. Projection khác scale/geometry nên cùng HDBSCAN không đồng nghĩa đã tối ưu mỗi pipeline. t-SNE trong thí nghiệm được cấu hình 2d, không phải bản chất chỉ có thể chạy 2d.

## A2 — Trọng số keywords

Tái sử dụng labels UMAP-5d/HDBSCAN của cùng seed; giữ vocabulary/raw class counts, chỉ thay công thức weighting.

| Variant | Cách tính |
| --- | --- |
| `tf` | TF chuẩn hóa L1 |
| `cluster_tfidf` | TF-IDF coi mỗi cụm là document, chuẩn hóa L1 |
| `ctfidf` | ClassTfidfTransformer mặc định |
| `ctfidf_sqrt` | c-TF-IDF với reduce_frequent_words |
| `ctfidf_bm25` | c-TF-IDF với BM25-inspired IDF; không phải retrieval BM25 đầy đủ |

Labels/K/noise/geometry không đổi giữa weighting cùng seed. Khác weights có thể vẫn trùng top keywords và coherence. Hash labels giúp kiểm chứng điều kiện đối chứng.

## A3 — Mô hình và đơn vị document

| Variant | Fit trên | Đánh giá labels trên |
| --- | --- | --- |
| `bertopic_tag` | Từng canonical tag; dùng lại A1 UMAP-5d | Tập tag cố định |
| `lda_tag` | Word counts của từng tag | Tập tag cố định |
| `lda_movie` | Word counts của chuỗi unique tags từng phim | Vẫn transform từng tag trong tập cố định |

Hai LDA dùng vocabulary chung và `match_k`: n_components bằng K non-noise của BERTopic-tag ở seed tương ứng. K có thể thay đổi theo nguồn/seed. Không có cluster/vocabulary thì ghi SKIPPED. NMF chỉ thuộc semantic comparison chính.

Mỗi seed có 4 + 5 + 3 = 12 dòng cấu hình. Một số dòng dùng lại clustering/representation; không coi mọi dòng là fit độc lập hoặc cộng thời gian alias như công việc riêng.

## Chạy ablation

Ví dụ cấu hình quy mô nhỏ; giới hạn dữ liệu và tham số có thể điều chỉnh theo mục tiêu nghiên cứu:

```bash
python src/05_nlp_movie_absa/run_ablation.py \
  --bronze-tags data/01_bronze/bronze_raw_movielens_tags.parquet \
  --max-movies 300 --max-tags 500 --seeds 11 42 73 \
  --min-cluster-size 10 --min-samples 3 \
  --lda-iterations 5 --tsne-iterations 500 \
  --reference-documents 300 --geometry-sample 300 \
  --output-dir src/05_nlp_movie_absa/outputs/runs/example/ablations_pilot
```

Các giá trị trên là ví dụ tường minh, không phải toàn bộ mặc định CLI. Dùng `--help` để đọc mặc định hiện hành. `--max-movies 0` hoặc `--max-tags 0` bỏ giới hạn tương ứng. Cần ít nhất hai seed khác nhau; output đích phải rỗng. Tên `ablations_pilot` trong ví dụ tương thích với lựa chọn run của figure builder.

## Đánh giá và artifacts

Báo coherence c_v/c_npmi trên reference tag và phim, support, diversity, assigned coverage, silhouette gốc, trustworthiness, ARI và thời gian. Đọc [METRICS.md](METRICS.md). Không so trực tiếp điểm intrinsic này với held-out semantic.

LDA-movie có lợi thế với reference phim cùng loại corpus đã fit; LDA-tag có lợi thế tương tự với reference tag. Hai reference không tạo ra kiểm định độc lập. Tag ngắn khiến đồng xuất hiện thưa và metric có thể NA. Số liệu hợp lệ/support phải đi cùng mean/sample SD.

`results.csv`, `summary.csv`, `stability.csv` và `stability_summary.csv` chứa kết quả; `runs/<group>/<variant>/seed_<N>/` chứa labels/topics/models/projections theo nhánh. `tag_universe.parquet`, `movie_universe.parquet`, `original_embeddings.npy` và `coherence_references.json` ghi tập dữ liệu cố định/reference; tên file là định danh kỹ thuật. `REPORT.md`, `figures/` và manifest phục vụ báo cáo/provenance.
