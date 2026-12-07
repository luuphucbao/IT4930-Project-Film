# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/run_ablation.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điểm chạy dòng lệnh cho chuỗi thí nghiệm ablation (A1–A3) trên không gian tag chung theo giao thức transductive.
# ==============================================================================
"""A1–A3: reduction → fixed-label keyword weighting → match-K model comparison.

Chạy riêng với run_baseline.py: protocol ablation transductive trên unique tags.
Reducer/clustering fit và đánh giá nội tại trên cùng tag universe; thuật ngữ
này mô tả phạm vi fit/đánh giá, không phải chỉ phạm vi dictionary chuẩn hóa.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import os
from pathlib import Path
import sys
import tempfile
import time

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "src.05_nlp_movie_absa"

from .studies.semantic.tag_filter import filter_bronze_tags
from .shared.embeddings import EmbeddingConfig, embed_documents
from .shared.artifacts import write_json, artifact_inventory
from .studies.semantic.ablations.config import AblationConfig
from .studies.semantic.ablations.experiment import prepare_universe, run_experiments
from .studies.semantic.ablations.reporting import GROUP_LABELS, save_report


# Chạy trọn quy trình lọc tag, nhúng câu, thực nghiệm A1–A3 và ghi báo cáo cùng manifest trong thư mục tạm.
def _run_ablation(bronze_tags, output_dir, config, embedding_model):
    """Hoàn tất toàn bộ artifacts trong staging trước khi publish manifest."""
    config.validate()
    started = time.perf_counter()
    filtered = filter_bronze_tags(bronze_tags)
    filtered.save(output_dir / "tag_filter")
    tags, movies = prepare_universe(filtered.events, config)
    print(f"Shared universe: {len(tags)} canonical tags / {len(movies)} movies", flush=True)
    start = time.perf_counter()
    embeddings, metadata = embed_documents(tags.tag.tolist(), embedding_model, EmbeddingConfig(
        device=config.device, embedding_batch_size=config.embedding_batch_size))
    embedding_seconds = time.perf_counter()-start
    results, stability = run_experiments(tags, movies, embeddings, output_dir, config)
    save_report(output_dir)
    write_json(output_dir / "manifest.json", {
        "status": "COMPLETE", "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "protocol": "transductive_shared_tag_universe", "config": asdict(config),
        "ablation_groups": GROUP_LABELS,
        "n_tags": len(tags), "n_movies": len(movies),
        "tag_universe_sha256": hashlib.sha256(tags.to_json(orient="records").encode()).hexdigest(),
        "tag_filter": filtered.metrics, "embedding_model": embedding_model,
        "embedding_metadata": metadata, "embedding_seconds": embedding_seconds,
        "total_seconds": time.perf_counter()-started,
        "n_runs": len(results), "n_stability_pairs": len(stability),
        "versions": {name: version(name) for name in (
            "numpy", "scipy", "pandas", "scikit-learn", "gensim", "bertopic",
            "sentence-transformers", "umap-learn", "hdbscan", "torch")},
        "files": artifact_inventory(output_dir),
    })
    return results, stability


# Đảm bảo thư mục đích rỗng, thực thi ablation trong vùng tạm rồi phát hành nguyên tử kèm manifest COMPLETE/FAILED.
def run_ablation(bronze_tags, output_dir, config=None,
                 embedding_model="sentence-transformers/all-MiniLM-L6-v2"):
    """Output riêng, manifest COMPLETE chỉ xuất hiện sau khi publish mọi file."""
    config = config or AblationConfig()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    # Không trộn artifacts của các seed/config cũ vào một thí nghiệm mới.
    if any(output_dir.iterdir()):
        raise ValueError("Ablation output directory must be empty; choose a new run directory")
    write_json(output_dir / "manifest.json", {"status": "RUNNING"})
    try:
        with tempfile.TemporaryDirectory(prefix=".p05-ablation-", dir=output_dir.parent) as temp:
            stage = Path(temp)
            result = _run_ablation(Path(bronze_tags), stage, config, embedding_model)
            files = [p for p in stage.rglob("*") if p.is_file() and p.name != "manifest.json"]
            for source in files + [stage / "manifest.json"]:
                target = output_dir / source.relative_to(stage)
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target)
            return result
    except Exception as exc:
        write_json(output_dir / "manifest.json", {"status": "FAILED", "error": str(exc)})
        raise


# Khởi tạo bộ phân tích tham số dòng lệnh cho các cấu hình thí nghiệm ablation.
def _build_parser():
    root = Path(__file__).resolve().parents[2]
    defaults = AblationConfig()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bronze-tags", type=Path,
                        default=root / "data/01_bronze/bronze_raw_movielens_tags.parquet")
    parser.add_argument("--output-dir", type=Path,
                        default=Path(__file__).resolve().parent / "outputs/ablations")
    parser.add_argument("--seeds", type=int, nargs="+", default=list(defaults.seeds))
    for flag in ("corpus_seed", "max_movies", "max_tags", "top_words", "max_features",
                 "min_cluster_size", "min_samples", "n_neighbors", "tsne_iterations",
                 "lda_iterations", "reference_documents", "geometry_sample", "trust_neighbors",
                 "embedding_batch_size"):
        parser.add_argument("--" + flag.replace("_", "-"), type=int, default=getattr(defaults, flag))
    parser.add_argument("--tsne-perplexity", type=float, default=defaults.tsne_perplexity)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--embedding-model", default="sentence-transformers/all-MiniLM-L6-v2")
    return parser


# Đọc tham số dòng lệnh, dựng đối tượng AblationConfig và kích hoạt chạy thí nghiệm ablation.
def main(argv=None):
    args = _build_parser().parse_args(argv)
    config = AblationConfig(**{key: tuple(args.seeds) if key == "seeds" else getattr(args, key)
                               for key in AblationConfig.__dataclass_fields__})
    run_ablation(args.bronze_tags, args.output_dir, config, args.embedding_model)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
