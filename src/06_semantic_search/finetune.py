# ==============================================================================
# Phân hệ  : P06 — Semantic Search (Sentence-BERT)
# Tệp      : src/06_semantic_search/finetune.py
# Phụ trách: Phạm Đức Mạnh (20235155)
# Mô tả    : Thực nghiệm tinh chỉnh tự giám sát (fine-tuning) mô hình MiniLM
#            trên cặp (OMDb plot, văn bản phim) có kiểm soát rò rỉ dữ liệu kiểm thử.
# ==============================================================================

"""Fine-tuning experiment for P06: does adapting MiniLM to the film corpus help?

Training signal (self-supervised, no labels needed): for a film whose OMDb plot
and TMDB overview were written independently, the OMDb plot is the anchor and the
film's document *without* the OMDb plot is the positive. In-batch negatives with
``MultipleNegativesRankingLoss``, the standard sentence-transformers recipe.

Leakage control -- training films and test films never overlap:

* the 1,000 paraphrase benchmark films and the 30 free-text target films are
  excluded from training;
* collection, genre and free-text benchmarks measure tasks the model is never
  trained on, so they show whether the gain transfers beyond the training task;
* hyper-parameters are the library defaults fixed up front (lr 2e-5, batch 32,
  warm-up 10 %, 1 epoch), not tuned on the benchmarks.

Fine-tuned models are written to ``artifacts/experiments/models/ft_*`` and never
replace the production embedding consumed by P09/P10.

Run from the repository root (CPU)::

    python -m src.06_semantic_search.finetune --variants full,no_title --epochs 1
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import CORPUS_FILE
from .experiments import (
    EXPERIMENT_DIR,
    LOCAL_MODEL_DIR,
    MODELS,
    RESULTS_FILE,
    SEED,
    TOP_K,
    VARIANTS,
    Benchmarks,
    DenseRetriever,
    ModelSpec,
    _clean,
    build_benchmarks,
    build_documents,
    compose_variant_text,
    evaluate_cell,
    paraphrase_candidates,
)

FINETUNE_RESULTS_FILE = EXPERIMENT_DIR / "finetune_results.json"
FINETUNE_SUMMARY_FILE = EXPERIMENT_DIR / "finetune_summary.md"


@dataclass(frozen=True)
class FineTuneConfig:
    base: str = "minilm"
    variant: str = "no_title"
    epochs: int = 1
    batch_size: int = 32
    learning_rate: float = 2e-5
    warmup_ratio: float = 0.1
    weight_decay: float = 0.01
    max_seq_length: int = 256
    seed: int = SEED

    # Tạo định danh duy nhất cho phiên tinh chỉnh theo mô hình gốc, biến thể văn bản và số epoch.
    @property
    def name(self) -> str:
        return f"ft_{self.base}_{self.variant}_e{self.epochs}"


@dataclass
class TrainingPairs:
    rows: np.ndarray
    anchors: list[str]
    positives: list[str]


# Tạo các cặp huấn luyện (OMDb plot, văn bản không chứa OMDb plot) sau khi loại bỏ toàn bộ phim thuộc tập benchmark.
def training_pairs(corpus: pd.DataFrame, bench: Benchmarks, variant_name: str) -> TrainingPairs:
    """(OMDb plot, document without OMDb plot) for every eligible film outside the benchmarks."""
    excluded = set(int(r) for r in bench.paraphrase_rows) | set(int(r) for r in bench.freetext_rows)
    rows = np.asarray([int(r) for r in paraphrase_candidates(corpus) if int(r) not in excluded], dtype=int)
    variant = VARIANTS[variant_name]
    anchors, positives = [], []
    for pos in rows:
        row = corpus.iloc[pos]
        anchors.append(_clean(row["omdb_plot"]))
        positives.append(compose_variant_text(row, variant, include_plot=False))
    return TrainingPairs(rows=rows, anchors=anchors, positives=positives)


# Xác định đường dẫn nguồn mô hình gốc (ưu tiên bản sao cục bộ trong artifacts nếu đã tồn tại).
def _base_source(spec: ModelSpec) -> str:
    local_copy = LOCAL_MODEL_DIR / spec.hf_id.split("/")[-1]
    return str(local_copy) if (local_copy / "config.json").exists() else spec.hf_id


# [P06-MNRL-FINETUNE] Tinh chỉnh tự giám sát MiniLM bằng MultipleNegativesRankingLoss trên cặp (OMDb plot, doc), loại sạch tập benchmark
def fine_tune(cfg: FineTuneConfig, pairs: TrainingPairs, out_dir: Path, log_every: int = 20) -> dict:
    """Plain PyTorch loop on CPU; returns the training log."""
    import torch
    from sentence_transformers import SentenceTransformer, losses
    from transformers import get_linear_schedule_with_warmup

    torch.manual_seed(cfg.seed)
    rng = np.random.default_rng(cfg.seed)
    model = SentenceTransformer(_base_source(MODELS[cfg.base]), device="cpu")
    model.max_seq_length = cfg.max_seq_length
    loss_fn = losses.MultipleNegativesRankingLoss(model)

    n = len(pairs.anchors)
    steps_per_epoch = n // cfg.batch_size  # drop the ragged last batch
    total_steps = steps_per_epoch * cfg.epochs
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.learning_rate, weight_decay=cfg.weight_decay)
    scheduler = get_linear_schedule_with_warmup(optimizer, int(total_steps * cfg.warmup_ratio), total_steps)

    history: list[dict] = []
    running, step = [], 0
    start = time.perf_counter()
    model.train()
    for epoch in range(cfg.epochs):
        order = rng.permutation(n)
        for b in range(steps_per_epoch):
            idx = order[b * cfg.batch_size : (b + 1) * cfg.batch_size]
            features = [
                model.tokenize([pairs.anchors[i] for i in idx]),
                model.tokenize([pairs.positives[i] for i in idx]),
            ]
            loss = loss_fn(features, None)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()
            running.append(float(loss.item()))
            step += 1
            if step % log_every == 0 or step == total_steps:
                avg = float(np.mean(running))
                running = []
                elapsed = time.perf_counter() - start
                history.append({"step": step, "epoch": epoch + 1, "loss": round(avg, 4), "seconds": round(elapsed, 1)})
                print(f"    step {step}/{total_steps} loss={avg:.4f} ({elapsed:.0f}s)", flush=True)
    model.eval()
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save(str(out_dir))
    return {
        "pairs": n,
        "steps": total_steps,
        "train_seconds": round(time.perf_counter() - start, 1),
        "loss_history": history,
    }


# Nạp tệp JSON kết quả tinh chỉnh hiện có hoặc khởi tạo cấu trúc lưu trữ rỗng.
def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"runs": {}}


# Xuất bảng Markdown so sánh trực tiếp hiệu năng giữa mô hình gốc và các phiên bản đã tinh chỉnh.
def write_finetune_summary(results: dict, baseline_cells: dict) -> str:
    k = TOP_K
    cols = [
        ("Para R@1", "paraphrase_recall@1"),
        (f"Para R@{k}", f"paraphrase_recall@{k}"),
        ("Para MRR", "paraphrase_mrr"),
        (f"Coll Hit@{k}", f"collection_hitrate@{k}"),
        (f"Genre Agr@{k}", f"genre_agreement@{k}"),
        (f"EN R@{k}", f"freetext_en_recall@{k}"),
        ("EN MRR", "freetext_en_mrr"),
        (f"VI R@{k}", f"freetext_vi_recall@{k}"),
        ("EN trùng tên", f"freetext_en_title_overlap@{k}"),
    ]
    header = "| Mô hình | Biến thể | " + " | ".join(c for c, _ in cols) + " | Train s |\n"
    header += "|" + "---|" * (len(cols) + 3) + "\n"
    lines = []
    for name, run in results["runs"].items():
        variant = run["config"]["variant"]
        base = baseline_cells.get(run["config"]["base"], {}).get(variant)
        for label, cell, secs in (
            ("MiniLM-L6 gốc", base, "–"),
            (f"MiniLM-L6 fine-tune ({run['config']['epochs']} epoch)", run["eval"], run["training"]["train_seconds"]),
        ):
            if cell is None:
                continue
            values = " | ".join(f"{cell[key]:.3f}" for _, key in cols)
            lines.append(f"| {label} | {VARIANTS[variant].label} | {values} | {secs} |")
    meta = results.get("split", {})
    text = (
        "# P06 fine-tuning summary\n\n"
        f"Cặp huấn luyện: {meta.get('train_pairs')} phim (loại {meta.get('excluded_benchmark_films')} phim benchmark). "
        "Mục tiêu: OMDb plot -> văn bản phim không chứa OMDb plot, MultipleNegativesRankingLoss.\n\n"
        + header + "\n".join(lines) + "\n"
    )
    FINETUNE_SUMMARY_FILE.write_text(text, encoding="utf-8")
    return text


# Điều phối toàn bộ quy trình tinh chỉnh, kiểm tra chống rò rỉ dữ liệu và đánh giá lại trên các benchmark P06.
def run_finetune(variant_names: list[str], epochs: int, base: str = "minilm", batch_size: int = 32) -> dict:
    EXPERIMENT_DIR.mkdir(parents=True, exist_ok=True)
    corpus = pd.read_parquet(CORPUS_FILE).reset_index(drop=True)
    bench = build_benchmarks(corpus)
    held_out = set(int(r) for r in bench.paraphrase_rows)
    results = _load(FINETUNE_RESULTS_FILE)

    for variant_name in variant_names:
        cfg = FineTuneConfig(base=base, variant=variant_name, epochs=epochs, batch_size=batch_size)
        pairs = training_pairs(corpus, bench, variant_name)
        overlap = set(pairs.rows.tolist()) & (held_out | set(bench.freetext_rows.tolist()))
        if overlap:
            raise RuntimeError(f"training pairs leak {len(overlap)} benchmark films")
        results["split"] = {
            "train_pairs": len(pairs.rows),
            "excluded_benchmark_films": len(held_out | set(bench.freetext_rows.tolist())),
        }
        out_dir = LOCAL_MODEL_DIR / cfg.name
        print(f"\n[*] Fine-tuning {cfg.name} on {len(pairs.rows)} pairs ...", flush=True)
        training = fine_tune(cfg, pairs, out_dir)

        # Evaluate exactly like the baseline cells; drop any stale embedding cache first.
        cache_key = cfg.name
        for suffix in (".npy", ".json"):
            (EXPERIMENT_DIR / f"emb_{cache_key}{suffix}").unlink(missing_ok=True)
        spec = ModelSpec(cfg.name, f"local/{cfg.name}", f"{MODELS[base].label} fine-tuned")
        retriever = DenseRetriever(spec)
        documents = build_documents(corpus, VARIANTS[variant_name], held_out)
        print(f"[*] Evaluating {cfg.name} ...", flush=True)
        cell = evaluate_cell(retriever, corpus, bench, documents, cache_key)
        results["runs"][cfg.name] = {"config": asdict(cfg), "training": training, "eval": cell}
        FINETUNE_RESULTS_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(
            f"    para R@10={cell['paraphrase_recall@10']:.3f} coll={cell['collection_hitrate@10']:.3f} "
            f"EN R@10={cell['freetext_en_recall@10']:.3f} agr={cell['genre_agreement@10']:.3f}",
            flush=True,
        )

    baseline = json.loads(RESULTS_FILE.read_text(encoding="utf-8"))["cells"] if RESULTS_FILE.exists() else {}
    print("\n" + write_finetune_summary(results, baseline), flush=True)
    return results


# Điểm vào dòng lệnh (CLI) để chạy thực nghiệm tinh chỉnh mô hình Sentence-BERT trên CPU.
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="P06 fine-tuning experiment (CPU).")
    parser.add_argument("--variants", default="full,no_title", help=f"comma list: {list(VARIANTS)}")
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--batch-size", type=int, default=32)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    variants = [v.strip() for v in args.variants.split(",") if v.strip()]
    unknown = [v for v in variants if v not in VARIANTS]
    if unknown:
        raise SystemExit(f"unknown variant(s) {unknown}; pick from {list(VARIANTS)}")
    run_finetune(variants, args.epochs, batch_size=args.batch_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
