"""
Animated Box Office Trends & Family Franchise Dynamics
Analyzes the 50 highest-grossing animated films, dual-peak seasonality, and franchise dominance.
"""
from typing import Dict, List, Optional, Tuple
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from .config import (
    BRIDGE_GENRE_PATH,
    DIM_GENRE_PATH,
    DIM_MOVIE_PATH,
    FACT_FINANCIALS_PATH,
    OUTPUT_ANIMATED_BENCHMARKS,
    adjust_inflation,
)
from .franchise_resolver import resolve_animated_benchmarks


# Known animated franchises / sequel indicators in Top 50
FRANCHISE_ANIMATED_KEYWORDS = [
    "toy story", "shrek", "despicable me", "minions", "frozen",
    "ice age", "finding dory", "incredibles 2", "super mario",
    "inside out 2", "sing 2", "kung fu panda", "madagascar",
    "how to train your dragon", "spider-man: across the spider-verse",
    "puss in boots", "moana 2", "cars 2", "cars 3", "monsters university",
    "secret life of pets 2", "hotel transylvania", "croods",
]


def analyze_animated_trends(
    con: Optional[duckdb.DuckDBPyConnection] = None,
) -> Tuple[pd.DataFrame, Dict]:
    """
    Analyze the 50 highest-grossing animated films and the full animated cohort in Gold.
    """
    close_con = False
    if con is None:
        con = duckdb.connect()
        close_con = True

    try:
        # 1. Resolve Top 50 Animated benchmarks
        df_bench = resolve_animated_benchmarks(con)

        # Classify Franchise/Sequel vs Original IP
        is_franchise_list = []
        decade_list = []
        for _, r in df_bench.iterrows():
            t_src = str(r["title_source"]).lower()
            is_fran = any(kw in t_src for kw in FRANCHISE_ANIMATED_KEYWORDS)
            is_franchise_list.append(is_fran)

            y = r["release_year"]
            if pd.notna(y):
                y_int = int(y)
                dec = f"{(y_int // 10) * 10}s"
            else:
                dec = "Unknown"
            decade_list.append(dec)

        df_bench["is_franchise_or_sequel"] = is_franchise_list
        df_bench["release_decade"] = decade_list

        # 2. Seasonality and Financial Performance from Gold Lakehouse
        q_financials = f"""
        SELECT 
            m.movie_key,
            m.title,
            m.release_year,
            EXTRACT(MONTH FROM m.release_date) AS release_month,
            f.budget,
            f.revenue,
            f.roi,
            CASE 
                WHEN g.genre_name = 'Animation' THEN 'Animation'
                ELSE 'Live-Action'
            END AS movie_type
        FROM '{FACT_FINANCIALS_PATH}' f
        JOIN '{DIM_MOVIE_PATH}' m ON f.movie_key = m.movie_key
        JOIN '{BRIDGE_GENRE_PATH}' b ON f.movie_key = b.movie_key
        JOIN '{DIM_GENRE_PATH}' g ON b.genre_key = g.genre_key
        WHERE f.revenue > 0 AND f.budget > 100000
        """
        df_fin = con.execute(q_financials).df().drop_duplicates(subset=["movie_key"])

        df_anim = df_fin[df_fin["movie_type"] == "Animation"].copy()
        df_live = df_fin[df_fin["movie_type"] == "Live-Action"].copy()

        # Seasonality flags: Summer (5, 6, 7) & Holiday (11, 12)
        df_anim["is_summer"] = df_anim["release_month"].isin([5, 6, 7])
        df_anim["is_holiday"] = df_anim["release_month"].isin([11, 12])
        df_anim["is_peak_family_season"] = df_anim["is_summer"] | df_anim["is_holiday"]

        # Dual-peak test
        anim_peak = df_anim[df_anim["is_peak_family_season"]]["revenue"].dropna()
        anim_offpeak = df_anim[~df_anim["is_peak_family_season"]]["revenue"].dropna()

        if len(anim_peak) > 5 and len(anim_offpeak) > 5:
            t_stat, p_val = stats.ttest_ind(np.log10(anim_peak), np.log10(anim_offpeak), equal_var=False)
            u_stat, u_pval = stats.mannwhitneyu(anim_peak, anim_offpeak)
        else:
            t_stat, p_val, u_stat, u_pval = 0.0, 1.0, 0.0, 1.0

        # Comparative statistics: Animation vs Live-Action
        anim_roi = df_anim["roi"].dropna()
        live_roi = df_live["roi"].dropna()

        anim_median_roi = float(np.median(anim_roi)) if len(anim_roi) > 0 else 0.0
        live_median_roi = float(np.median(live_roi)) if len(live_roi) > 0 else 0.0

        anim_blockbuster_pct = float(np.mean(anim_roi >= 2.5)) * 100.0 if len(anim_roi) > 0 else 0.0
        live_blockbuster_pct = float(np.mean(live_roi >= 2.5)) * 100.0 if len(live_roi) > 0 else 0.0

        anim_loss_pct = float(np.mean(anim_roi < 0)) * 100.0 if len(anim_roi) > 0 else 0.0
        live_loss_pct = float(np.mean(live_roi < 0)) * 100.0 if len(live_roi) > 0 else 0.0

        # Top 50 Franchise share
        franchise_share_pct = float(np.mean(df_bench["is_franchise_or_sequel"])) * 100.0

        findings = {
            "top50_animated_count": len(df_bench),
            "top50_total_gross_real_usd": float(np.sum(df_bench["worldwide_gross_real_usd"].dropna())),
            "top50_mean_gross_real_usd": float(np.mean(df_bench["worldwide_gross_real_usd"].dropna())),
            "top50_franchise_share_pct": round(franchise_share_pct, 2),
            "top50_original_share_pct": round(100.0 - franchise_share_pct, 2),
            "animation_gold_count": len(df_anim),
            "animation_peak_season_count": int(np.sum(df_anim["is_peak_family_season"])),
            "animation_peak_season_pct": round(float(np.mean(df_anim["is_peak_family_season"])) * 100.0, 2),
            "seasonality_ttest_t": round(float(t_stat), 4),
            "seasonality_ttest_p": round(float(p_val), 4),
            "seasonality_mannwhitney_p": round(float(u_pval), 4),
            "animation_median_roi": round(anim_median_roi, 4),
            "live_action_median_roi": round(live_median_roi, 4),
            "animation_blockbuster_pct": round(anim_blockbuster_pct, 2),
            "live_action_blockbuster_pct": round(live_blockbuster_pct, 2),
            "animation_loss_pct": round(anim_loss_pct, 2),
            "live_action_loss_pct": round(live_loss_pct, 2),
        }

        # Save deliverables
        df_bench.to_parquet(OUTPUT_ANIMATED_BENCHMARKS, index=False)
        return df_bench, findings
    finally:
        if close_con:
            con.close()


if __name__ == "__main__":
    print("Analyzing animated trends...")
    df_bench, findings = analyze_animated_trends()
    print(f"Top 50 animated benchmarks resolved: {len(df_bench)} films.")
    print("Franchise share:", findings["top50_franchise_share_pct"], "%")
    print("Animation median ROI:", findings["animation_median_roi"], "vs Live-Action:", findings["live_action_median_roi"])
    print("Animation loss rate:", findings["animation_loss_pct"], "% vs Live-Action:", findings["live_action_loss_pct"], "%")
