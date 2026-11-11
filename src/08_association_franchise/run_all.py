"""
Master Pipeline Runner for Module 08: Co-Watching Mining, Animated Trends & Franchise Dynamics
Executes complete data extraction, FP-Growth pattern mining, sequel decay modeling,
and generates all 300 DPI figures and handoff artifacts in a single idempotent run.
"""
import json
import time
from pathlib import Path
import duckdb
import pandas as pd

from .animated_trends import analyze_animated_trends
from .config import (
    FIGURES_DIR,
    OUTPUT_ANIMATED_BENCHMARKS,
    OUTPUT_FIGURES_DIR,
    OUTPUT_FRANCHISE_METRICS,
    OUTPUT_ITEMSETS_PARQUET,
    OUTPUT_KEY_FINDINGS_JSON,
    OUTPUT_NETWORK_HTML,
    OUTPUT_RULES_CSV,
    OUTPUT_RULES_PARQUET,
    OUTPUT_SEQUEL_TRAJECTORIES,
)
from .data_loader import extract_user_liked_baskets, load_movie_metadata
from .franchise_dynamics import compute_sequel_decay_trajectories, save_franchise_dynamics
from .franchise_resolver import resolve_animated_benchmarks, resolve_franchise_movies
from .miner import MovieFranchiseMiner
from .visualizations import (
    plot_animated_box_office_dynamics,
    plot_association_rules_scatter,
    plot_fpgrowth_benchmark,
    plot_franchise_efficiency_matrix,
    plot_franchise_network,
    plot_sequel_decay_trajectories,
)


def run_full_pipeline(
    user_limit: int = 10000,
    min_item_frequency: int = 60,
    min_support: float = 0.03,
    min_confidence: float = 0.30,
    min_lift: float = 2.0,
) -> dict:
    """
    Execute entire P08 pipeline from data extraction to figures generation.
    """
    t_start = time.time()
    print("=" * 80)
    print("🎬 STARTING MODULE 08 PIPELINE: CO-WATCHING MINING & FRANCHISE DYNAMICS")
    print("=" * 80)

    con = duckdb.connect()

    # Step 1: Entity Resolution for Franchises and Animated Benchmarks
    print("\n[Step 1/6] Resolving franchise and animated benchmark movies...")
    df_franchise_movies = resolve_franchise_movies(con)
    n_fran_matched = df_franchise_movies["movie_key"].notna().sum()
    print(f"   -> Matched {n_fran_matched}/{len(df_franchise_movies)} Wikipedia franchise films to Gold movie_key.")

    df_anim_benchmarks = resolve_animated_benchmarks(con)
    n_anim_matched = df_anim_benchmarks["movie_key"].notna().sum()
    print(f"   -> Matched {n_anim_matched}/{len(df_anim_benchmarks)} animated benchmark films to Gold movie_key.")

    # Step 2: Extract Baskets from MovieLens Ratings (rating >= 4.0)
    print("\n[Step 2/6] Extracting user co-watching baskets from 32M ratings...")
    t0 = time.time()
    baskets, movie_meta = extract_user_liked_baskets(
        con=con,
        min_rating=4.0,
        min_basket_size=5,
        max_basket_size=300,
        user_limit=user_limit,
        min_item_frequency=min_item_frequency,
    )
    print(f"   -> Extracted {len(baskets)} valid user baskets in {time.time() - t0:.2f}s.")

    # Step 3: Mine Association Rules with FP-Growth & Benchmark vs Apriori
    print("\n[Step 3/6] Mining association rules via FP-Growth...")
    miner = MovieFranchiseMiner(
        min_support=min_support,
        min_confidence=min_confidence,
        min_lift=min_lift,
        max_len=3,
    )
    rules_df = miner.fit_fpgrowth(baskets, movie_meta)
    print(f"   -> Discovered {len(rules_df)} association rules with Lift >= {min_lift}.")

    # Benchmark vs Apriori on sample
    print("   -> Running empirical benchmark: FP-Growth vs Apriori...")
    bench_baskets = baskets[:2000] if len(baskets) > 2000 else baskets
    benchmark_df = miner.benchmark_vs_apriori(bench_baskets, support_grid=[0.08, 0.06, 0.04])
    speedup_mean = float(benchmark_df["speedup_ratio"].mean())
    print(f"   -> FP-Growth achieved average {speedup_mean:.1f}x speedup over Apriori.")

    # Save rule deliverables
    miner.save_deliverables()
    print("   -> Saved p08_association_rules.parquet and p08_frequent_itemsets.parquet.")

    # Step 4: Franchise Dynamics & Sequel Decay Trajectories
    print("\n[Step 4/6] Computing sequel decay trajectories and franchise fatigue...")
    df_traj, df_franchise_metrics = compute_sequel_decay_trajectories(con)
    save_franchise_dynamics(df_traj, df_franchise_metrics)
    print(f"   -> Computed trajectories for {len(df_traj)} movies across {len(df_franchise_metrics)} franchises.")
    print("   -> Saved p08_sequel_trajectories.parquet and p08_franchise_metrics.parquet.")

    # Step 5: Animated Box Office Trends & Dual-Peak Seasonality
    print("\n[Step 5/6] Analyzing animated family box office dynamics...")
    df_anim, anim_findings = analyze_animated_trends(con)
    print(f"   -> Analyzed Top 50 Animated Films (Franchise share: {anim_findings['top50_franchise_share_pct']}%).")
    print(f"   -> Animation median ROI: {anim_findings['animation_median_roi']} vs Live-Action: {anim_findings['live_action_median_roi']}.")
    print("   -> Saved p08_animated_benchmarks.parquet.")

    # Step 6: Generate Publication-Quality Visualizations (300 DPI)
    print("\n[Step 6/6] Rendering 6 academic figures (300 DPI) & interactive network...")
    fig1 = plot_fpgrowth_benchmark(benchmark_df)
    print(f"   -> Generated Figure 1: {fig1.name}")

    fig2 = plot_association_rules_scatter(rules_df)
    print(f"   -> Generated Figure 2: {fig2.name}")

    fig3_png, fig3_html = plot_franchise_network(rules_df)
    print(f"   -> Generated Figure 3 (Static): {fig3_png.name} & (Interactive HTML): {fig3_html.name}")

    fig4 = plot_sequel_decay_trajectories(df_traj)
    print(f"   -> Generated Figure 4: {fig4.name}")

    fig5 = plot_franchise_efficiency_matrix(df_franchise_metrics)
    print(f"   -> Generated Figure 5: {fig5.name}")

    fig6 = plot_animated_box_office_dynamics(df_anim, anim_findings)
    print(f"   -> Generated Figure 6: {fig6.name}")

    # Build master key findings JSON
    key_findings = {
        "metadata": {
            "module": "P08 - Co-Watching Mining, Animated Trends & Franchise Dynamics",
            "execution_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "elapsed_seconds": round(time.time() - t_start, 2),
        },
        "association_mining": {
            "num_user_baskets": len(baskets),
            "num_association_rules": len(rules_df),
            "min_lift_threshold": min_lift,
            "max_lift_discovered": float(rules_df["lift"].max()) if not rules_df.empty else 0.0,
            "mean_lift": round(float(rules_df["lift"].mean()), 4) if not rules_df.empty else 0.0,
            "mean_zhang_metric": round(float(rules_df["zhang_metric"].mean()), 4) if not rules_df.empty else 0.0,
            "intra_franchise_rules_count": int((rules_df["rule_category"] == "intra_franchise").sum()) if not rules_df.empty else 0,
            "cross_franchise_rules_count": int((rules_df["rule_category"] != "intra_franchise").sum()) if not rules_df.empty else 0,
        },
        "algorithm_benchmark": {
            "fpgrowth_speedup_mean": round(speedup_mean, 2),
            "itemsets_equivalence_verified": bool(benchmark_df["equivalent"].all()),
            "benchmark_records": benchmark_df.to_dict(orient="records"),
        },
        "franchise_dynamics": {
            "num_cinematic_universes": len(df_franchise_metrics),
            "num_franchise_movies": len(df_traj),
            "total_real_gross_usd": float(df_franchise_metrics["total_real_gross_usd"].sum()),
            "regimes_distribution": df_franchise_metrics["dynamics_regime"].value_counts().to_dict(),
            "highest_grossing_franchise": df_franchise_metrics.iloc[0]["franchise_name"],
            "most_fatigued_franchise": df_franchise_metrics[df_franchise_metrics["num_films"] >= 5].sort_values(by="fatigue_slope_beta").iloc[0]["franchise_name"],
        },
        "animated_trends": anim_findings,
    }

    with open(OUTPUT_KEY_FINDINGS_JSON, "w", encoding="utf-8") as f:
        json.dump(key_findings, f, indent=2, ensure_ascii=False)
    print(f"\n   -> Saved master findings to {OUTPUT_KEY_FINDINGS_JSON.name}")

    con.close()
    elapsed = time.time() - t_start
    print("=" * 80)
    print(f"✅ MODULE 08 PIPELINE COMPLETED SUCCESSFULLY IN {elapsed:.2f} SECONDS")
    print("=" * 80)
    return key_findings


if __name__ == "__main__":
    run_full_pipeline()
