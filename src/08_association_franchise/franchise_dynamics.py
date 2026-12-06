"""
Franchise Fatigue and Sequel Decay Dynamics
Analyzes trajectory of box office revenues and audience retention across 20 cinematic universes.
"""
from typing import Dict, List, Optional, Tuple
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from .config import (
    DIM_FRANCHISE_PATH,
    OUTPUT_FRANCHISE_METRICS,
    OUTPUT_SEQUEL_TRAJECTORIES,
    adjust_inflation,
)
from .franchise_resolver import get_franchise_catalog, resolve_franchise_movies


def compute_sequel_decay_trajectories(
    con: Optional[duckdb.DuckDBPyConnection] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Compute installment-level trajectory (k=1..K) and aggregate health metrics
    for the top 20 cinematic universes in the Lakehouse.
    """
    close_con = False
    if con is None:
        con = duckdb.connect()
        close_con = True

    try:
        # 1. Resolve franchise movies with strict chronological installment order
        df_movies = resolve_franchise_movies(con)

        # 2. Compute installment trajectory metrics
        trajectories = []
        franchise_summaries = []

        grouped = df_movies.groupby("franchise_name")
        for f_name, group in grouped:
            # Ensure chronological sort
            group = group.sort_values(by="installment_number").reset_index(drop=True)
            k_count = len(group)

            grosses_nominal = group["worldwide_gross_usd"].values
            grosses_real = group["worldwide_gross_real_usd"].values
            years = group["release_year"].values

            # Part 1 baseline
            p1_real = grosses_real[0] if len(grosses_real) > 0 and pd.notna(grosses_real[0]) else 1.0
            if p1_real <= 0:
                p1_real = 1.0

            retention_ratios = []
            stepwise_growths = []

            for i in range(k_count):
                cur_real = grosses_real[i] if pd.notna(grosses_real[i]) and grosses_real[i] > 0 else 0.0
                ret_p1 = cur_real / p1_real if p1_real > 0 else 1.0
                retention_ratios.append(float(ret_p1))

                if i == 0:
                    stepwise_growths.append(0.0)
                else:
                    prev_real = grosses_real[i - 1] if pd.notna(grosses_real[i - 1]) and grosses_real[i - 1] > 0 else 0.0
                    if prev_real > 0:
                        growth = (cur_real - prev_real) / prev_real
                    else:
                        growth = 0.0
                    stepwise_growths.append(float(growth))

                trajectories.append({
                    "franchise_name": f_name,
                    "movie_key": group.iloc[i]["movie_key"],
                    "installment_number": int(group.iloc[i]["installment_number"]),
                    "gross_rank_in_franchise": int(group.iloc[i]["gross_rank_in_franchise"]),
                    "title_source": group.iloc[i]["title_source"],
                    "title_matched": group.iloc[i]["title_matched"],
                    "release_year": int(years[i]) if pd.notna(years[i]) else None,
                    "worldwide_gross_usd": float(grosses_nominal[i]) if pd.notna(grosses_nominal[i]) else 0.0,
                    "worldwide_gross_real_usd": float(cur_real),
                    "baseline_retention_ratio": round(ret_p1, 4),
                    "stepwise_growth_rate": round(stepwise_growths[-1], 4),
                    "match_tier": group.iloc[i]["match_tier"],
                })

            # Franchise level fatigue slope: OLS on log10(real_gross) vs k
            valid_mask = (grosses_real > 0) & np.isfinite(grosses_real)
            k_indices = np.arange(1, k_count + 1)[valid_mask]
            valid_grosses = grosses_real[valid_mask]

            if len(valid_grosses) >= 4:
                log_grosses = np.log10(valid_grosses)
                slope, intercept, r_value, p_value, std_err = stats.linregress(k_indices, log_grosses)
                fatigue_slope = float(slope)
                slope_p_val = float(p_value)
                r_sq = float(r_value ** 2)
            else:
                fatigue_slope = 0.0
                slope_p_val = 1.0
                r_sq = 0.0

            # Classify Franchise Dynamics Regime
            if k_count >= 5:
                if fatigue_slope < -0.015:
                    regime = "Post-Peak Sequel Decay"
                elif fatigue_slope > 0.015:
                    regime = "Compounding / Event Universe"
                else:
                    regime = "Cyclic Reboot Resilience"
            else:
                regime = "Compact Trilogy / Quadrilogy"

            # Aggregate statistics
            tot_nom = float(np.sum(grosses_nominal[pd.notna(grosses_nominal)]))
            tot_real = float(np.sum(valid_grosses))
            mean_real = float(np.mean(valid_grosses)) if len(valid_grosses) > 0 else 0.0
            std_real = float(np.std(valid_grosses)) if len(valid_grosses) > 0 else 0.0
            cv_real = float(std_real / mean_real) if mean_real > 0 else 0.0

            # Late sequel retention (k >= 3 vs k = 1)
            late_ret = [retention_ratios[j] for j in range(k_count) if j >= 2]
            mean_late_retention = float(np.mean(late_ret)) if late_ret else 1.0

            franchise_summaries.append({
                "franchise_name": f_name,
                "num_films": k_count,
                "total_nominal_gross_usd": tot_nom,
                "total_real_gross_usd": round(tot_real, 2),
                "mean_real_gross_per_film": round(mean_real, 2),
                "gross_cv": round(cv_real, 4),
                "fatigue_slope_beta": round(fatigue_slope, 4),
                "fatigue_slope_p_value": round(slope_p_val, 4),
                "fatigue_r_squared": round(r_sq, 4),
                "mean_late_retention_ratio": round(mean_late_retention, 4),
                "dynamics_regime": regime,
                "first_release_year": int(np.min(years[pd.notna(years)])),
                "latest_release_year": int(np.max(years[pd.notna(years)])),
            })

        df_traj = pd.DataFrame(trajectories)
        df_metrics = pd.DataFrame(franchise_summaries).sort_values(
            by="total_real_gross_usd", ascending=False
        ).reset_index(drop=True)

        return df_traj, df_metrics
    finally:
        if close_con:
            con.close()


def save_franchise_dynamics(
    df_traj: pd.DataFrame,
    df_metrics: pd.DataFrame,
) -> Dict[str, str]:
    """Save trajectory and metrics tables to outputs."""
    df_traj.to_parquet(OUTPUT_SEQUEL_TRAJECTORIES, index=False)
    df_metrics.to_parquet(OUTPUT_FRANCHISE_METRICS, index=False)
    return {
        "trajectories_parquet": str(OUTPUT_SEQUEL_TRAJECTORIES),
        "metrics_parquet": str(OUTPUT_FRANCHISE_METRICS),
    }


if __name__ == "__main__":
    print("Computing sequel decay trajectories...")
    df_traj, df_metrics = compute_sequel_decay_trajectories()
    save_franchise_dynamics(df_traj, df_metrics)
    print(f"Computed trajectories for {len(df_traj)} movies across {len(df_metrics)} franchises.")
    print("Top 5 Franchises by Real Gross:")
    print(df_metrics[["franchise_name", "num_films", "total_real_gross_usd", "fatigue_slope_beta", "dynamics_regime"]].head())
