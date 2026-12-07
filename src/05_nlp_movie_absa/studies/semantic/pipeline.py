# ==============================================================================
# Phân hệ  : P05 — NLP Tag Semantics, Sentiment & Cultural Prestige (CPI)
# Tệp      : src/05_nlp_movie_absa/studies/semantic/pipeline.py
# Phụ trách: Hồ Đoàn Bảo Châu (202400032)
# Mô tả    : Điều phối trọn đường ống nghiên cứu ngữ nghĩa tag (lọc chuẩn hóa Bronze, xây dựng kho chung, huấn luyện BERTopic/LDA/NMF, đa seed và phát hành manifest).
# ==============================================================================
"""Semantic study: Bronze tag filter → BERTopic/LDA/NMF → topic artifacts only."""
from __future__ import annotations
from dataclasses import dataclass, replace
import os
from pathlib import Path
import tempfile
import time
import joblib
import numpy as np
import pandas as pd
from .tag_filter import filter_bronze_tags
from .corpus import build_corpus, corpus_digest, split_corpus
from .evaluation import topic_metrics
from .reporting import (save_bertopic_projection, save_comparison,
    save_manifest, save_topic_outputs, write_json)
from ...shared.embeddings import embed_documents
from .topic_models import TopicConfig, fit_bertopic, fit_classical, vectorize


@dataclass
class _TopicInputs:
    """Dữ liệu đã chia một lần, dùng chung cho cả ba mô hình và đánh giá."""
    corpus: pd.DataFrame
    train_mask: np.ndarray
    train: list[str]
    test: list[str]
    vectorizer: object
    train_counts: object
    test_counts: object
    references: list[str]


# Tạo kho văn bản phim, chia tập train/test, khớp CountVectorizer trên tập train và chọn tập tài liệu tham chiếu đo coherence.
def _prepare_topic_inputs(tags, output_dir, config, max_documents, test_fraction, coherence_documents):
    """Cố định corpus/splits/reference trước khi chạy bất kỳ mô hình nào."""
    corpus = split_corpus(
        build_corpus(tags, max_documents, config.corpus_seed), test_fraction, config.corpus_seed,
    )
    corpus.to_parquet(output_dir / "corpus.parquet", index=False)
    train_mask = corpus.split.eq("train").to_numpy()
    train = corpus.loc[train_mask, "text"].tolist()
    test = corpus.loc[~train_mask, "text"].tolist()
    print(f"Shared corpus: {len(train)} train / {len(test)} test movie documents", flush=True)

    # Chỉ fit vocabulary trên train; test chỉ đi qua transform().
    vectorizer, train_counts, test_counts = vectorize(train, test, config)
    reference_ids = np.sort(np.random.default_rng(config.corpus_seed).choice(
        len(test), min(len(test), coherence_documents), replace=False,
    ))
    references = [test[index] for index in reference_ids]
    write_json(
        output_dir / "coherence_reference_ids.json",
        corpus.loc[~train_mask].iloc[reference_ids].document_id.tolist(),
    )
    return _TopicInputs(
        corpus, train_mask, train, test, vectorizer, train_counts, test_counts, references,
    )


# Huấn luyện một mô hình chủ đề (LDA, NMF hoặc BERTopic dùng embedding có bộ nhớ đệm), lưu checkpoint và tọa độ chiếu.
def _fit_topic_model(name, data, config, output_dir, embedding_model, embedding_cache=None):
    """Huấn luyện một mô hình; thời gian embedding được ghi riêng với BERTopic."""
    if name in {"lda", "nmf"}:
        result = fit_classical(name, data.vectorizer, data.train_counts, data.test_counts, config)
        joblib.dump(result.model, output_dir / f"models/{name}.joblib")
        return result, 0.0, {}

    reused = embedding_cache is not None and "vectors" in embedding_cache
    if reused:
        embeddings, embedding_info = embedding_cache["vectors"], embedding_cache["info"]
        embedding_seconds = 0.0
    else:
        start = time.perf_counter()
        embeddings, embedding_info = embed_documents(data.corpus.text.tolist(), embedding_model, config)
        embedding_seconds = time.perf_counter() - start
        if embedding_cache is not None:
            embedding_cache.update(vectors=embeddings, info=embedding_info, seconds=embedding_seconds)
    embedding_info = {**embedding_info, "embedding_reused_across_seeds": reused}
    np.save(output_dir / "models/document_embeddings.npy", embeddings)
    result = fit_bertopic(
        data.train, data.test, data.vectorizer,
        embeddings[data.train_mask], embeddings[~data.train_mask], config,
    )
    # Pickle giữ UMAP/HDBSCAN prediction state; chỉ tải checkpoint tin cậy.
    result.model.save(str(output_dir / "models/bertopic.pkl"), serialization="pickle")
    save_bertopic_projection(result, data.corpus, data.train_mask, output_dir)
    return result, embedding_seconds, embedding_info


# Lần lượt huấn luyện các mô hình chủ đề được chọn, tính chỉ số đánh giá trên tập tham chiếu chung và ghi kết quả từng mô hình.
def _run_topic_models(data, config, models, output_dir, embedding_model, embedding_cache=None):
    """Fit → đánh giá trên reference chung → lưu topics và assignments."""
    metrics = {}
    for name in models:
        print(f"Fitting {name}", flush=True)
        result, embedding_seconds, embedding_info = _fit_topic_model(
            name, data, config, output_dir, embedding_model, embedding_cache,
        )
        metric, per_topic = topic_metrics(
            result.topics, result.test_labels, data.references,
            data.vectorizer.build_analyzer(), config.top_words,
        )
        metric.update(
            fit_and_inference_seconds=result.fit_seconds,
            embedding_seconds=embedding_seconds,
            train_noise_fraction=float(np.mean(result.train_labels < 0)),
            **result.extra,
            **embedding_info,
        )
        metrics[name] = metric
        save_topic_outputs(name, result, per_topic, data.corpus, data.train_mask, output_dir)
        write_json(output_dir / "topic_metrics.json", metrics)
        print(
            f"{name}: topics={metric['n_topics']} c_v={metric['coherence_cv']} "
            f"test_noise={metric['test_noise_fraction']:.3f}",
            flush=True,
        )
    return metrics


# Thực thi toàn bộ nghiên cứu so sánh mô hình chủ đề (và lặp qua nhiều seed nếu có) bên trong thư mục tạm staging.
def _run_comparison(
    bronze_tags_path, output_dir, config=None, models=("bertopic", "lda", "nmf"),
    max_documents=5000, test_fraction=0.2, coherence_documents=1000,
    embedding_model="sentence-transformers/all-MiniLM-L6-v2", model_seeds=None,
):
    """Thực hiện một lần chạy bên trong staging; không publish kết quả ở đây."""
    config = config or TopicConfig()
    if model_seeds is not None:
        model_seeds = tuple(model_seeds)
        if len(model_seeds) < 2 or len(set(model_seeds)) != len(model_seeds):
            raise ValueError("semantic model_seeds needs at least two distinct seeds")
        primary_seed = config.seed if config.seed in model_seeds else model_seeds[0]
        config = replace(config, seed=primary_seed)
    if not models or set(models) - {"bertopic", "lda", "nmf"}:
        raise ValueError("models must be a nonempty subset of bertopic,lda,nmf")
    if coherence_documents <= 0:
        raise ValueError("coherence_documents must be positive")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "figures").mkdir(exist_ok=True)
    (output_dir / "models").mkdir(exist_ok=True)
    write_json(output_dir / "manifest.json", {"status": "RUNNING"})
    if bronze_tags_path is None:
        raise ValueError("bronze_tags_path is required: normalization must use raw Bronze user/tag events")

    # 1. Chọn đại diện theo user counts toàn Bronze, trước chia phim train/test.
    # Phạm vi dictionary là toàn snapshot; topic models vẫn chỉ fit train ở bước 2.
    filtered = filter_bronze_tags(bronze_tags_path)
    filtered.save(output_dir / "tag_filter")
    print(
        f"Bronze tag filter: {filtered.metrics['input_events']} events, "
        f"{filtered.metrics['valid_soft_variants']} variants -> "
        f"{filtered.metrics['canonical_keys']} keys",
        flush=True,
    )

    # 2. Ba topic models dùng cùng phim, splits và reference đánh giá.
    data = _prepare_topic_inputs(
        filtered.events, output_dir, config, max_documents, test_fraction, coherence_documents,
    )
    embedding_cache = {} if model_seeds is not None else None
    metrics = _run_topic_models(data, config, models, output_dir, embedding_model, embedding_cache)
    seed_study = None
    if model_seeds is not None:
        from .seed_study import summarize_seeds
        run_paths = {config.seed: output_dir}
        for seed in model_seeds:
            if seed == config.seed:
                continue
            run_dir = output_dir / "seed_runs" / f"seed_{seed}"
            run_dir.mkdir(parents=True)
            (run_dir / "figures").mkdir()
            (run_dir / "models").mkdir()
            data.corpus.to_parquet(run_dir / "corpus.parquet", index=False)
            (run_dir / "coherence_reference_ids.json").write_bytes(
                (output_dir / "coherence_reference_ids.json").read_bytes())
            seed_config = replace(config, seed=seed)
            print(f"Semantic repeated run: model_seed={seed}, corpus_seed={config.corpus_seed}", flush=True)
            seed_metrics = _run_topic_models(data, seed_config, models, run_dir, embedding_model, embedding_cache)
            save_comparison(seed_metrics, run_dir)
            save_manifest(
                run_dir, config=seed_config, models=models, corpus_hash=corpus_digest(data.corpus),
                max_documents=max_documents, test_fraction=test_fraction, coherence_documents=coherence_documents,
                train_documents=len(data.train), test_documents=len(data.test),
                source_summary={"tags": {"rows": filtered.metrics["input_events"],
                                         "source_file": str(Path(bronze_tags_path).resolve())}},
                filter_metrics=filtered.metrics, embedding_model=embedding_model)
            run_paths[seed] = run_dir
        seed_study = summarize_seeds(run_paths, output_dir, config, models, embedding_cache.get("seconds", 0.0))

    # 3. Semantic artifacts only; sentiment and prestige run independently.
    source_summary = {"tags": {"rows": filtered.metrics["input_events"],
                               "source_file": str(Path(bronze_tags_path).resolve())}}
    comparison = save_comparison(metrics, output_dir)
    save_manifest(
        output_dir,
        config=config, models=models, corpus_hash=corpus_digest(data.corpus),
        max_documents=max_documents, test_fraction=test_fraction,
        coherence_documents=coherence_documents,
        train_documents=len(data.train), test_documents=len(data.test),
        source_summary=source_summary, filter_metrics=filtered.metrics,
        embedding_model=embedding_model, seed_study=seed_study,
    )
    print(comparison.to_string(index=False), flush=True)
    return metrics


# Kiểm tra thư mục đích rỗng, chạy so sánh trong thư mục tạm rồi phát hành nguyên tử mọi artifact kèm manifest COMPLETE/FAILED.
def run_comparison(bronze_tags_path, output_dir, *args, **kwargs):
    """Chỉ publish sau khi staging hoàn tất; manifest luôn được publish cuối."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise ValueError("Choose an empty semantic output directory")
    write_json(output_dir / "manifest.json", {"status": "RUNNING"})
    try:
        with tempfile.TemporaryDirectory(prefix=".p05-comparison-", dir=output_dir.parent) as temp:
            stage = Path(temp)
            metrics = _run_comparison(bronze_tags_path, stage, *args, **kwargs)
            files = [path for path in stage.rglob("*") if path.is_file() and path != stage / "manifest.json"]
            for source in files + [stage / "manifest.json"]:
                target = output_dir / source.relative_to(stage)
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(source, target)
            return metrics
    except Exception as exc:
        write_json(output_dir / "manifest.json", {"status": "FAILED", "error": str(exc)})
        raise

