# ==============================================================================
# Phân hệ  : P09 — Hybrid Recommender & Dual TreeSHAP XAI
# Tệp      : src/09_hybrid_recommender/run_pipeline.py
# Phụ trách: Nguyễn Quang Huy (20230039)
# Mô tả    : Kịch bản chạy trọn gói toàn bộ quy trình P09 từ nạp danh mục hợp nhất, huấn luyện GBDT, khởi tạo TreeSHAP, chạy benchmark, xuất 5 biểu đồ 300 DPI đến trình diễn truy vấn mẫu.
# ==============================================================================

"""Master 1-Click Execution Pipeline for Module 9 (P09).
"""

from __future__ import annotations

import argparse
import sys
import time

from .api import HybridMovieRecommenderAPI
from .corpus_bridge import UnifiedMovieCatalog
from .evaluation import OfflineRecSysEvaluator
from .hybrid_ranker import Stage2GBDTRanker
from .shap_explainer import DualTreeSHAPExplainer
from .visualizations import generate_all_p09_figures


# Thực thi đầy đủ 5 bước của quy trình P09 (nạp danh mục, huấn luyện/nạp GBDT, khởi tạo TreeSHAP, chạy đối sánh ngoại tuyến, vẽ biểu đồ) và chạy demo trực tiếp.
def run_full_p09_pipeline(force_retrain: bool = False) -> None:
    print("=" * 75)
    print("🎬 MODULE 9: TWO-STAGE HYBRID RECSYS & EXPLAINABLE AI PIPELINE")
    print("=" * 75)
    t_init = time.time()

    # Step 1: Initialize Unified Catalog
    print("\n[Step 1/5] Loading Unified Movie Catalog & Cross-Module Bridges...")
    catalog = UnifiedMovieCatalog.load(force_reload=force_retrain)
    print(f" -> Catalog initialized: {len(catalog.movies):,} movies.")
    print(f" -> P05 Semantic Embeddings mapped: {len(catalog.p05_key_to_row):,} movies.")
    print(f" -> P06 SBERT Embeddings mapped: {len(catalog.p06_key_to_row):,} movies.")
    print(f" -> P07 SVD Model: {len(catalog.svd_model.movie_ids):,} items.")

    # Step 2: Fit / Load GBDT Meta-Ranker
    print("\n[Step 2/5] Initializing Stage-2 GBDT Meta-Ranker...")
    ranker = Stage2GBDTRanker.train_or_load(catalog, force_retrain=force_retrain)
    print(f" -> GBDT Ranker ready: {ranker.model.n_estimators} estimators, max_depth={ranker.model.max_depth}.")

    # Step 3: Initialize TreeSHAP Explainer
    print("\n[Step 3/5] Initializing Dual TreeSHAP Explainer...")
    explainer = DualTreeSHAPExplainer(ranker, catalog)
    print(f" -> TreeSHAP Explainer active: RecSys base value = {explainer.expected_value:.4f}")
    print(f" -> Box Office Explainer active: Base revenue log10 = {explainer.box_office_expected_value:.4f}")

    # Step 4: Run Multi-Baseline Evaluation
    print("\n[Step 4/5] Executing Multi-Baseline Offline Ranking Benchmark...")
    evaluator = OfflineRecSysEvaluator(catalog, ranker)
    benchmark_report = evaluator.run_full_benchmark()

    print("\n" + "-" * 75)
    print(f"{'Mô hình Recommender':<45} | {'HR@10':<7} | {'NDCG@10':<7} | {'ILD@10':<7} | Ca chấm/tổng")
    print("-" * 75)
    for model_name, metrics in benchmark_report["models_comparison"].items():
        values = [
            f"{metrics[key]:.4f}" if metrics[key] is not None else "--"
            for key in ("hr_at_10", "ndcg_at_10", "ild_at_10")
        ]
        counts = f"{metrics['num_cases_scored']}/{benchmark_report['num_test_cases']}"
        print(f"{model_name:<45} | {values[0]:<7} | {values[1]:<7} | {values[2]:<7} | {counts}")
    print("-" * 75)

    # Step 5: Generate 300-DPI Publication Figures
    print("\n[Step 5/5] Generating 05 Publication-Quality 300-DPI Figures...")
    generate_all_p09_figures(catalog, ranker, explainer, benchmark_report)
    print(" -> Figures exported to: docs/09_p09/figures/ (PNG 300 DPI + PDF vector).")

    # Step 6: Interactive Demo Queries
    print("\n" + "=" * 75)
    print("🌟 LIVE DEMO SCENARIOS (P10 PLATFORM PREVIEWS)")
    print("=" * 75)
    api = HybridMovieRecommenderAPI.get_instance()

    demo_seeds = [
        "Inception (2010)",
        "The Godfather (1972)",
        "Toy Story (1995)",
    ]

    for seed in demo_seeds:
        res = api.recommend(seed_title_or_key=seed, top_k=4)
        print(f"\n🎬 Truy vấn: '{seed}' [Chế độ: {res['cold_start']['mode']}]")
        print(f"   ⏱️ Độ trễ: Stage1={res['latency_ms']['stage1_ms']}ms | Stage2={res['latency_ms']['stage2_ms']}ms | TreeSHAP={res['latency_ms']['shap_ms']}ms | Tổng={res['latency_ms']['total_ms']}ms")
        for r in res["recommendations"]:
            print(f"   #{r['rank']}. {r['title']} ({r['release_year']}) - Đạo diễn: {r['director']} | Điểm: {r['predicted_score']}")
            if "shap_explanation" in r:
                summary_lines = r["shap_explanation"].split("\n")
                if len(summary_lines) > 1:
                    print(f"      💡 Lý do chính: {summary_lines[1]}")

    elapsed_total = time.time() - t_init
    print("\n" + "=" * 75)
    print(f"✅ MODULE 9 PIPELINE EXECUTED SUCCESSFULLY IN {elapsed_total:.2f} SECONDS!")
    print("=" * 75)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run complete Module 9 pipeline.")
    parser.add_argument("--retrain", action="store_true", help="Force retrain GBDT ranker.")
    args = parser.parse_args()
    run_full_p09_pipeline(force_retrain=args.retrain)
