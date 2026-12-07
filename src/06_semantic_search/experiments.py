# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/experiments.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Khung thực nghiệm có kiểm soát cho P06: khảo sát khuyết thành phần
#            văn bản (ablation) và so sánh nhiều mô hình nhúng trên 3 bộ benchmark.
# ==============================================================================

"""Controlled experiments for P06: evaluation suite, text ablation, model comparison.

Three benchmarks with a known answer, on top of the genre proxies in ``evaluation``:

1. **Paraphrase known-item** -- the OMDb plot of a film is the query, the film's
   own document (TMDB overview, OMDb plot held out) is the answer. The two texts
   are written independently, so the task measures meaning rather than word overlap.
2. **Collection HitRate@K** -- a seed film that belongs to a multi-film collection
   scores a hit when another member of the collection appears in its Top-K.
3. **Free-text known-item** -- 30 hand-written plot descriptions in English and
   Vietnamese that avoid every title word (``freetext_queries``).

Every combination of embedding model x document text variant is scored on the
same benchmarks. Experiments never touch the production artifacts consumed by
P09/P10; they read ``movie_corpus.parquet`` and write under ``artifacts/experiments``.

Run from the repository root::

    python -m src.06_semantic_search.experiments --models minilm,tfidf --variants all
    python -m src.06_semantic_search.experiments --models multi_minilm,e5_small,mpnet --variants no_title
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import ARTIFACT_DIR, CORPUS_FILE
from .evaluation import genre_agreement, genre_jaccard, intra_list_diversity

EXPERIMENT_DIR = ARTIFACT_DIR / "experiments"
RESULTS_FILE = EXPERIMENT_DIR / "experiment_results.json"
SUMMARY_FILE = EXPERIMENT_DIR / "experiment_summary.md"
LOCAL_MODEL_DIR = EXPERIMENT_DIR / "models"

TOP_K = 10
SEED = 42
N_PARAPHRASE_QUERIES = 1000
N_GENRE_SEEDS = 500
NEAR_DUPLICATE_JACCARD = 0.5
MIN_TEXT_CHARS = 30


# ---------------------------------------------------------------------------
# Document text variants
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TextVariant:
    name: str
    label: str
    title: str  # "front" (production), "end" or "none"
    genres: bool
    people: bool  # directors + top cast
    keywords: bool  # MovieLens tags + tagline


VARIANTS: dict[str, TextVariant] = {
    v.name: v
    for v in [
        TextVariant("plot_only", "Overview + Plot", "none", False, False, False),
        TextVariant("plot_genres", "+ Thể loại", "none", True, False, False),
        TextVariant("plot_genres_people", "+ Đạo diễn, diễn viên", "none", True, True, False),
        TextVariant("no_title", "+ Nhãn, tagline (bỏ tên phim)", "none", True, True, True),
        TextVariant("title_end", "Đầy đủ, tên phim ở cuối", "end", True, True, True),
        TextVariant("full", "Đầy đủ, tên phim ở đầu (production)", "front", True, True, True),
    ]
}


# Chuẩn hóa giá trị ô dữ liệu thành chuỗi đã cắt khoảng trắng, trả về chuỗi rỗng nếu None/NaN.
def _clean(value: object) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    return str(value).strip()


# Định dạng tiêu đề phim kèm năm phát hành (nếu có) dùng cho đầu hoặc cuối văn bản tài liệu.
def _title_head(title: object, release_year: object) -> str:
    year = None if release_year is None or pd.isna(release_year) else release_year
    return f"{_clean(title)} ({year})" if year is not None else _clean(title)


# Ghép văn bản tài liệu của một phim theo cấu hình biến thể văn bản (có thể ẩn OMDb plot khi tách kiểm thử).
def compose_variant_text(row: Any, variant: TextVariant, include_plot: bool = True) -> str:
    """Build one document; ``full`` reproduces ``corpus.compose_text`` exactly."""
    head = _title_head(row.title, row.release_year)
    parts: list[str] = []
    if variant.title == "front":
        parts.append(head)
    genres = _clean(row.genres)
    if variant.genres and genres:
        parts.append(f"Genres: {genres}.")
    if variant.people:
        directors, cast = _clean(row.directors), _clean(row.top_cast)
        if directors:
            parts.append(f"Directed by {directors}.")
        if cast:
            parts.append(f"Starring: {cast}.")
    if variant.keywords:
        tags, tagline = _clean(row.user_tags), _clean(row.tagline)
        if tags:
            parts.append(f"Keywords: {tags}.")
        if tagline:
            parts.append(tagline.rstrip(".") + ".")
    overview = _clean(row.overview)
    if overview:
        parts.append(overview)
    plot = _clean(row.omdb_plot) if include_plot else ""
    if plot and plot.casefold() not in overview.casefold() and overview.casefold() not in plot.casefold():
        parts.append(plot)
    if variant.title == "end":
        parts.append(head)
    return " ".join(p for p in parts if p)


# Tạo danh sách văn bản cho toàn bộ kho phim theo biến thể chỉ định, ẩn OMDb plot tại các dòng tách kiểm thử.
def build_documents(corpus: pd.DataFrame, variant: TextVariant, held_out_rows: set[int]) -> list[str]:
    """Documents for every corpus row; held-out rows lose their OMDb plot."""
    return [
        compose_variant_text(row, variant, include_plot=pos not in held_out_rows)
        for pos, row in enumerate(corpus.itertuples(index=False))
    ]


# ---------------------------------------------------------------------------
# Benchmarks
# ---------------------------------------------------------------------------


# Tách văn bản thành tập hợp các từ (chữ thường) phục vụ tính độ trùng lặp từ vựng.
def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold()))


# Tính độ tương đồng Jaccard theo tập từ giữa hai chuỗi văn bản.
def word_jaccard(a: str, b: str) -> float:
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


# Lọc chỉ số các phim có cả TMDB overview và OMDb plot độc lập (đủ dài và không gần trùng lặp).
def paraphrase_candidates(corpus: pd.DataFrame, max_jaccard: float = NEAR_DUPLICATE_JACCARD) -> np.ndarray:
    """Rows whose TMDB overview and OMDb plot are both present and not near-copies."""
    keep = []
    for pos, (overview, plot) in enumerate(zip(corpus["overview"], corpus["omdb_plot"])):
        overview, plot = _clean(overview), _clean(plot)
        if len(overview) < MIN_TEXT_CHARS or len(plot) < MIN_TEXT_CHARS:
            continue
        o, p = overview.casefold(), plot.casefold()
        if o in p or p in o or word_jaccard(o, p) >= max_jaccard:
            continue
        keep.append(pos)
    return np.asarray(keep, dtype=int)


# Trả về chỉ số các phim thuộc một bộ sưu tập (collection) có ít nhất 2 phim trong kho dữ liệu.
def collection_seeds(corpus: pd.DataFrame) -> np.ndarray:
    """Rows belonging to a collection with at least two films in the corpus."""
    names = corpus["collection_name"].map(_clean)
    counts = names[names != ""].value_counts()
    return np.flatnonzero(names.map(lambda n: n != "" and counts.get(n, 0) >= 2).to_numpy())


# Lấy mẫu ngẫu nhiên cố định hạt giống các phim có nhãn thể loại để đánh giá độ đồng thuận thể loại.
def genre_seeds(corpus: pd.DataFrame, n: int = N_GENRE_SEEDS, seed: int = SEED) -> np.ndarray:
    """Same seed draw as ``evaluation.evaluate_retrievers``."""
    rng = np.random.default_rng(seed)
    valid = np.flatnonzero(corpus["genres"].fillna("").str.len() > 0)
    return rng.choice(valid, size=n, replace=False) if len(valid) > n else valid


# Ánh xạ danh sách truy vấn tự do (tiêu đề, năm, câu EN/VI) sang chỉ số dòng phim đích trong kho dữ liệu.
def resolve_freetext_targets(corpus: pd.DataFrame, queries: list[tuple[str, int, str, str]]):
    titles = corpus["title"].map(_clean).str.casefold().to_numpy()
    years = pd.to_numeric(corpus["release_year"], errors="coerce").to_numpy()
    rows, en, vi, missing = [], [], [], []
    for title, year, q_en, q_vi in queries:
        match = np.flatnonzero((titles == title.casefold()) & (years == year))
        if len(match) != 1:
            missing.append(f"{title} ({year})")
            continue
        rows.append(int(match[0]))
        en.append(q_en)
        vi.append(q_vi)
    return np.asarray(rows, dtype=int), en, vi, missing


@dataclass
class Benchmarks:
    paraphrase_rows: np.ndarray
    paraphrase_queries: list[str]
    paraphrase_pool: int
    collection_rows: np.ndarray
    genre_rows: np.ndarray
    freetext_rows: np.ndarray
    freetext_en: list[str]
    freetext_vi: list[str]
    freetext_missing: list[str]


# Xây dựng đồng bộ các tập kiểm thử paraphrase, collection, thể loại và truy vấn tự do EN/VI.
def build_benchmarks(corpus: pd.DataFrame, n_paraphrase: int = N_PARAPHRASE_QUERIES, seed: int = SEED) -> Benchmarks:
    from .freetext_queries import FREETEXT_QUERIES

    pool = paraphrase_candidates(corpus)
    rng = np.random.default_rng(seed)
    rows = np.sort(rng.choice(pool, size=min(n_paraphrase, len(pool)), replace=False))
    queries = [_clean(corpus["omdb_plot"].iat[r]) for r in rows]
    ft_rows, ft_en, ft_vi, missing = resolve_freetext_targets(corpus, FREETEXT_QUERIES)
    return Benchmarks(
        paraphrase_rows=rows,
        paraphrase_queries=queries,
        paraphrase_pool=int(len(pool)),
        collection_rows=collection_seeds(corpus),
        genre_rows=genre_seeds(corpus),
        freetext_rows=ft_rows,
        freetext_en=ft_en,
        freetext_vi=ft_vi,
        freetext_missing=missing,
    )


# ---------------------------------------------------------------------------
# Metrics (pure numpy, model-agnostic)
# ---------------------------------------------------------------------------


# Tính thứ hạng (bắt đầu từ 1, theo quy tắc bi quan khi hòa điểm) của phim đích trong ma trận điểm số.
def target_ranks(scores: np.ndarray, targets: np.ndarray) -> np.ndarray:
    """1-based rank of each row's target column.

    Ties count against the target (pessimistic rank), so a query that matches
    nothing -- every score equal, e.g. TF-IDF on an out-of-vocabulary language --
    ranks its target last instead of first.
    """
    target_scores = scores[np.arange(len(targets)), targets]
    return (scores >= target_scores[:, None]).sum(axis=1)


# Tính chỉ số Recall@K từ mảng thứ hạng các phim đích.
def recall_at_k(ranks: np.ndarray, k: int = TOP_K) -> float:
    return float(np.mean(ranks <= k)) if len(ranks) else 0.0


# Tính chỉ số Mean Reciprocal Rank (MRR) từ mảng thứ hạng các phim đích.
def mean_reciprocal_rank(ranks: np.ndarray) -> float:
    return float(np.mean(1.0 / ranks)) if len(ranks) else 0.0


# Trích xuất chỉ số Top-K cột có điểm số cao nhất theo thứ tự giảm dần cho từng hàng truy vấn.
def top_k_indices(scores: np.ndarray, k: int = TOP_K) -> np.ndarray:
    part = np.argpartition(-scores, k - 1, axis=1)[:, :k]
    order = np.argsort(-np.take_along_axis(scores, part, axis=1), axis=1)
    return np.take_along_axis(part, order, axis=1)


# Tính tỷ lệ phim gốc có ít nhất một phim khác cùng bộ sưu tập xuất hiện trong Top-K kết quả.
def collection_hitrate(top_idx: np.ndarray, seed_rows: np.ndarray, collections: np.ndarray) -> float:
    if len(seed_rows) == 0:
        return 0.0
    hits = [
        any(collections[c] == collections[s] for c in row if c != s)
        for s, row in zip(seed_rows, top_idx)
    ]
    return float(np.mean(hits))


# Tính tỷ lệ phim trả về có tiêu đề trùng ít nhất một từ nội dung với câu truy vấn để đo thiên lệch tên phim.
def title_overlap_rate(queries: list[str], top_idx: np.ndarray, titles: np.ndarray) -> float:
    """Share of returned films whose title contains a content word of the query."""
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

    total, hits = 0, 0
    for query, row in zip(queries, top_idx):
        content = {w for w in _words(query) if len(w) > 3 and w not in ENGLISH_STOP_WORDS}
        for idx in row:
            total += 1
            hits += bool(content & _words(str(titles[idx])))
    return hits / total if total else 0.0


# ---------------------------------------------------------------------------
# Retrieval models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ModelSpec:
    key: str
    hf_id: str
    label: str
    query_prefix: str = ""
    doc_prefix: str = ""


MODELS: dict[str, ModelSpec] = {
    m.key: m
    for m in [
        ModelSpec("minilm", "sentence-transformers/all-MiniLM-L6-v2", "all-MiniLM-L6-v2 (EN, production)"),
        ModelSpec(
            "multi_minilm",
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            "paraphrase-multilingual-MiniLM-L12-v2",
        ),
        ModelSpec("e5_small", "intfloat/multilingual-e5-small", "multilingual-e5-small", "query: ", "passage: "),
        ModelSpec("mpnet", "sentence-transformers/all-mpnet-base-v2", "all-mpnet-base-v2 (EN)"),
        ModelSpec("tfidf", "tfidf", "TF-IDF (1-2 gram) baseline"),
    ]
}


class DenseRetriever:
    # Khởi tạo bộ truy xuất vector dày đặc từ bản sao mô hình cục bộ (nếu có) hoặc kho HuggingFace trên CPU.
    def __init__(self, spec: ModelSpec, batch_size: int = 32):
        from sentence_transformers import SentenceTransformer

        self.spec = spec
        self.batch_size = batch_size
        # A copy under artifacts/experiments/models wins over the HF cache (Windows
        # without symlink rights cannot always populate the shared cache).
        local_copy = LOCAL_MODEL_DIR / spec.hf_id.split("/")[-1]
        source = str(local_copy) if (local_copy / "config.json").exists() else spec.hf_id
        self.model = SentenceTransformer(source, device="cpu")

    # Trả về thông tin kích thước vector nhúng và độ dài chuỗi tối đa của mô hình hiện tại.
    @property
    def info(self) -> dict[str, Any]:
        return {
            "dimension": int(self.model.get_sentence_embedding_dimension()),
            "max_seq_length": int(self.model.max_seq_length),
        }

    # Mã hóa danh sách văn bản có gắn tiền tố truy vấn/tài liệu thành mảng float32 chuẩn hóa L2.
    def _encode(self, texts: list[str], prefix: str, progress: bool = False) -> np.ndarray:
        vectors = self.model.encode(
            [prefix + t for t in texts],
            batch_size=self.batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=progress,
        )
        return np.asarray(vectors, dtype=np.float32)

    # Mã hóa kho văn bản (hoặc nạp lại từ bộ đệm đĩa theo mã băm SHA-1) và trả về thời gian mã hóa.
    def fit_documents(self, documents: list[str], cache_key: str) -> float:
        """Encode (or load cached) documents; returns encoding seconds (0 on cache hit)."""
        digest = hashlib.sha1((self.spec.hf_id + "\x00" + "\x00".join(documents)).encode("utf-8")).hexdigest()
        emb_path = EXPERIMENT_DIR / f"emb_{cache_key}.npy"
        meta_path = EXPERIMENT_DIR / f"emb_{cache_key}.json"
        if emb_path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("digest") == digest:
                self.doc_vectors = np.load(emb_path)
                return float(meta.get("encode_seconds", 0.0))
        start = time.perf_counter()
        self.doc_vectors = self._encode(documents, self.spec.doc_prefix, progress=True)
        seconds = time.perf_counter() - start
        np.save(emb_path, self.doc_vectors)
        meta_path.write_text(json.dumps({"digest": digest, "encode_seconds": round(seconds, 1)}), encoding="utf-8")
        return seconds

    # Tính ma trận điểm tương đồng cosine giữa danh sách truy vấn văn bản và toàn bộ kho tài liệu.
    def query_scores(self, queries: list[str]) -> np.ndarray:
        return self._encode(queries, self.spec.query_prefix) @ self.doc_vectors.T

    # Tính ma trận điểm tương đồng cosine giữa các phim gốc và toàn bộ kho tài liệu.
    def seed_scores(self, rows: np.ndarray) -> np.ndarray:
        return self.doc_vectors[rows] @ self.doc_vectors.T

    # Đo độ trễ trung bình (mã hóa, tìm kiếm, tổng, phân vị P95) tính bằng mili giây trên tập truy vấn.
    def latency_ms(self, queries: list[str], repeats: int = 3) -> dict[str, float]:
        self._encode([queries[0]], self.spec.query_prefix)  # warm-up
        encode, search = [], []
        for _ in range(repeats):
            for q in queries:
                t0 = time.perf_counter()
                vec = self._encode([q], self.spec.query_prefix)[0]
                t1 = time.perf_counter()
                scores = self.doc_vectors @ vec
                pool = np.argpartition(-scores, TOP_K - 1)[:TOP_K]
                _ = pool[np.argsort(-scores[pool])]
                t2 = time.perf_counter()
                encode.append((t1 - t0) * 1000)
                search.append((t2 - t1) * 1000)
        total = np.add(encode, search)
        return {
            "encode_ms": round(float(np.mean(encode)), 2),
            "search_ms": round(float(np.mean(search)), 3),
            "total_ms": round(float(np.mean(total)), 2),
            "p95_ms": round(float(np.percentile(total, 95)), 2),
        }

    # Trả về dung lượng bộ nhớ (MB) của ma trận vector nhúng tài liệu.
    @property
    def index_mb(self) -> float:
        return round(self.doc_vectors.nbytes / 1e6, 2)


class TfidfRetriever:
    """Same configuration as ``evaluation.TfidfBaselineRetriever``."""

    # Khởi tạo bộ truy xuất baseline TF-IDF (1-2 gram, sublinear TF) để so sánh trực tiếp với mô hình dày đặc.
    def __init__(self, spec: ModelSpec, batch_size: int = 0):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.spec = spec
        self.vectorizer = TfidfVectorizer(max_features=25000, stop_words="english", ngram_range=(1, 2), sublinear_tf=True)

    info = {"dimension": 25000, "max_seq_length": 0}

    # Xây dựng ma trận thưa TF-IDF trên tập tài liệu và trả về thời gian thực thi.
    def fit_documents(self, documents: list[str], cache_key: str) -> float:
        start = time.perf_counter()
        self.matrix = self.vectorizer.fit_transform(documents)
        return time.perf_counter() - start

    # Tính ma trận điểm cosine giữa danh sách câu truy vấn và ma trận TF-IDF của kho phim.
    def query_scores(self, queries: list[str]) -> np.ndarray:
        return (self.vectorizer.transform(queries) @ self.matrix.T).toarray()

    # Tính ma trận điểm cosine giữa các phim gốc và toàn bộ kho phim trong không gian TF-IDF.
    def seed_scores(self, rows: np.ndarray) -> np.ndarray:
        return (self.matrix[rows] @ self.matrix.T).toarray()

    # Đo độ trễ tổng trung bình và phân vị P95 (mili giây) khi truy vấn trên chỉ mục TF-IDF.
    def latency_ms(self, queries: list[str], repeats: int = 3) -> dict[str, float]:
        times = []
        for _ in range(repeats):
            for q in queries:
                t0 = time.perf_counter()
                scores = self.query_scores([q])[0]
                np.argpartition(-scores, TOP_K - 1)[:TOP_K]
                times.append((time.perf_counter() - t0) * 1000)
        return {"encode_ms": None, "search_ms": None, "total_ms": round(float(np.mean(times)), 2),
                "p95_ms": round(float(np.percentile(times, 95)), 2)}

    # Tính dung lượng bộ nhớ (MB) của ma trận thưa CSR lưu chỉ mục TF-IDF.
    @property
    def index_mb(self) -> float:
        m = self.matrix
        return round((m.data.nbytes + m.indices.nbytes + m.indptr.nbytes) / 1e6, 2)


# Khởi tạo đối tượng truy xuất tương ứng (TfidfRetriever hoặc DenseRetriever) theo đặc tả mô hình.
def make_retriever(spec: ModelSpec, batch_size: int):
    return TfidfRetriever(spec) if spec.key == "tfidf" else DenseRetriever(spec, batch_size)


# ---------------------------------------------------------------------------
# Evaluation of one (model, variant) cell
# ---------------------------------------------------------------------------


# Tìm Top-K phim tương tự cho từng phim gốc sau khi loại trừ chính phim gốc khỏi kết quả.
def _seed_top_k(retriever, rows: np.ndarray) -> np.ndarray:
    scores = retriever.seed_scores(rows)
    scores[np.arange(len(rows)), rows] = -np.inf
    return top_k_indices(scores)


# Đánh giá đầy đủ một cặp (mô hình, biến thể văn bản) trên tất cả các benchmark và đo độ trễ/dung lượng.
def evaluate_cell(retriever, corpus: pd.DataFrame, bench: Benchmarks, documents: list[str], cache_key: str) -> dict:
    encode_seconds = retriever.fit_documents(documents, cache_key)
    titles = corpus["title"].to_numpy()
    years = pd.to_numeric(corpus["release_year"], errors="coerce").to_numpy()
    latest_year = np.nanmax(years)
    collections = corpus["collection_name"].map(_clean).to_numpy()
    genres = corpus["genres"].fillna("").to_numpy()

    para_ranks = target_ranks(retriever.query_scores(bench.paraphrase_queries), bench.paraphrase_rows)

    coll_top = _seed_top_k(retriever, bench.collection_rows)
    genre_top = _seed_top_k(retriever, bench.genre_rows)
    agreement = [genre_agreement(genres[s], list(genres[row])) for s, row in zip(bench.genre_rows, genre_top)]
    jaccard = [genre_jaccard(genres[s], list(genres[row])) for s, row in zip(bench.genre_rows, genre_top)]
    ild = [intra_list_diversity(list(genres[row])) for row in genre_top]

    result: dict[str, Any] = {
        "doc_encode_seconds": round(encode_seconds, 1),
        "paraphrase_recall@1": round(recall_at_k(para_ranks, 1), 4),
        f"paraphrase_recall@{TOP_K}": round(recall_at_k(para_ranks), 4),
        "paraphrase_mrr": round(mean_reciprocal_rank(para_ranks), 4),
        f"collection_hitrate@{TOP_K}": round(collection_hitrate(coll_top, bench.collection_rows, collections), 4),
        f"genre_agreement@{TOP_K}": round(float(np.mean(agreement)), 4),
        f"genre_jaccard@{TOP_K}": round(float(np.mean(jaccard)), 4),
        f"genre_ild@{TOP_K}": round(float(np.mean(ild)), 4),
    }
    for lang, queries in (("en", bench.freetext_en), ("vi", bench.freetext_vi)):
        scores = retriever.query_scores(queries)
        ranks = target_ranks(scores, bench.freetext_rows)
        top = top_k_indices(scores)
        result[f"freetext_{lang}_recall@{TOP_K}"] = round(recall_at_k(ranks), 4)
        result[f"freetext_{lang}_mrr"] = round(mean_reciprocal_rank(ranks), 4)
        result[f"freetext_{lang}_title_overlap@{TOP_K}"] = round(title_overlap_rate(queries, top, titles), 4)
        result[f"freetext_{lang}_latest_year_share@{TOP_K}"] = round(float(np.mean(years[top] == latest_year)), 4)
        result[f"freetext_{lang}_ranks"] = [int(r) for r in ranks]
    result["latency"] = retriever.latency_ms(bench.freetext_en + bench.freetext_vi)
    result["index_mb"] = retriever.index_mb
    return result


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


# Nạp kết quả thực nghiệm đã lưu trước đó từ tệp JSON (hoặc khởi tạo từ điển rỗng nếu chưa có).
def _load_results() -> dict:
    if RESULTS_FILE.exists():
        return json.loads(RESULTS_FILE.read_text(encoding="utf-8"))
    return {"cells": {}}


# Xuất bảng tổng hợp kết quả tất cả các tổ hợp thực nghiệm ra tệp Markdown.
def write_summary(results: dict) -> str:
    """Render every evaluated cell as one markdown table."""
    k = TOP_K
    header = (
        f"| Mô hình | Biến thể văn bản | Para R@1 | Para R@{k} | Para MRR | Coll Hit@{k} | Genre Agr@{k} | ILD@{k} "
        f"| EN R@{k} | EN MRR | VI R@{k} | VI MRR | EN trùng tên | EN phim năm mới nhất | Truy vấn ms | Mã hóa corpus s |\n"
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n"
    )
    lines = []
    for model_key, by_variant in results["cells"].items():
        for variant_name, r in by_variant.items():
            lines.append(
                f"| {MODELS[model_key].label} | {VARIANTS[variant_name].label} | {r['paraphrase_recall@1']:.3f} "
                f"| {r[f'paraphrase_recall@{k}']:.3f} | {r['paraphrase_mrr']:.3f} | {r[f'collection_hitrate@{k}']:.3f} "
                f"| {r[f'genre_agreement@{k}']:.3f} | {r[f'genre_ild@{k}']:.3f} "
                f"| {r[f'freetext_en_recall@{k}']:.3f} | {r['freetext_en_mrr']:.3f} "
                f"| {r[f'freetext_vi_recall@{k}']:.3f} | {r['freetext_vi_mrr']:.3f} "
                f"| {r[f'freetext_en_title_overlap@{k}']:.3f} | {r[f'freetext_en_latest_year_share@{k}']:.3f} "
                f"| {r['latency']['total_ms']} | {r['doc_encode_seconds']} |"
            )
    meta = results.get("benchmarks", {})
    text = (
        "# P06 experiment summary\n\n"
        f"Corpus: {meta.get('corpus_size')} phim. Paraphrase: {meta.get('paraphrase_queries')} truy vấn "
        f"(từ {meta.get('paraphrase_pool')} cặp hợp lệ). Collection: {meta.get('collection_seeds')} phim gốc. "
        f"Genre: {meta.get('genre_seeds')} phim gốc. Free-text: {meta.get('freetext_queries')} câu/ngôn ngữ.\n\n"
        + header + "\n".join(lines) + "\n"
    )
    SUMMARY_FILE.write_text(text, encoding="utf-8")
    return text


# Điều phối chạy lưới thực nghiệm cho danh sách mô hình và biến thể văn bản, lưu kết quả JSON và Markdown.
def run_experiments(model_keys: list[str], variant_names: list[str], batch_size: int = 32) -> dict:
    EXPERIMENT_DIR.mkdir(parents=True, exist_ok=True)
    corpus = pd.read_parquet(CORPUS_FILE).reset_index(drop=True)
    bench = build_benchmarks(corpus)
    held_out = set(int(r) for r in bench.paraphrase_rows)

    # Sanity check: the production variant must rebuild the shipped text exactly.
    full_docs = build_documents(corpus, VARIANTS["full"], held_out_rows=set())
    mismatches = int(sum(a != b for a, b in zip(full_docs, corpus["text"])))
    if mismatches:
        raise RuntimeError(f"'full' variant differs from movie_corpus.text on {mismatches} rows")

    results = _load_results()
    results["benchmarks"] = {
        "corpus_size": len(corpus),
        "paraphrase_pool": bench.paraphrase_pool,
        "paraphrase_queries": len(bench.paraphrase_rows),
        "collection_seeds": len(bench.collection_rows),
        "collection_groups": int(corpus["collection_name"].iloc[bench.collection_rows].nunique()),
        "genre_seeds": len(bench.genre_rows),
        "freetext_queries": len(bench.freetext_rows),
        "freetext_missing": bench.freetext_missing,
        "top_k": TOP_K,
        "seed": SEED,
    }
    results.setdefault("models", {})
    for model_key in model_keys:
        spec = MODELS[model_key]
        print(f"\n[*] Loading {spec.hf_id} ...", flush=True)
        retriever = make_retriever(spec, batch_size)
        results["models"][model_key] = {**asdict(spec), **retriever.info}
        for variant_name in variant_names:
            variant = VARIANTS[variant_name]
            print(f"[*] {model_key} x {variant_name}", flush=True)
            documents = build_documents(corpus, variant, held_out)
            cell = evaluate_cell(retriever, corpus, bench, documents, f"{model_key}_{variant_name}")
            results["cells"].setdefault(model_key, {})[variant_name] = cell
            RESULTS_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
            print(
                f"    para R@10={cell['paraphrase_recall@10']:.3f} coll={cell['collection_hitrate@10']:.3f} "
                f"EN R@10={cell['freetext_en_recall@10']:.3f} VI R@10={cell['freetext_vi_recall@10']:.3f} "
                f"agr={cell['genre_agreement@10']:.3f} ({cell['doc_encode_seconds']}s)",
                flush=True,
            )
    write_summary(results)
    print(f"\n[OK] Results: {RESULTS_FILE.as_posix()}\n[OK] Summary: {SUMMARY_FILE.as_posix()}", flush=True)
    return results


# Phân tích đối số danh sách phân cách bằng dấu phẩy (hoặc 'all') và kiểm tra tính hợp lệ của lựa chọn.
def _parse_list(value: str, choices: dict) -> list[str]:
    names = list(choices) if value == "all" else [v.strip() for v in value.split(",") if v.strip()]
    unknown = [n for n in names if n not in choices]
    if unknown:
        raise SystemExit(f"unknown choice(s) {unknown}; pick from {list(choices)}")
    return names


# Điểm vào dòng lệnh (CLI) phân tích tham số và kích hoạt thực nghiệm kiểm soát cho P06.
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="P06 controlled experiments (ablation + model comparison).")
    parser.add_argument("--models", default="minilm,tfidf", help=f"comma list or 'all': {list(MODELS)}")
    parser.add_argument("--variants", default="all", help=f"comma list or 'all': {list(VARIANTS)}")
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    run_experiments(_parse_list(args.models, MODELS), _parse_list(args.variants, VARIANTS), args.batch_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
