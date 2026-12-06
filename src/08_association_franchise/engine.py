"""
Cowatch and Franchise Inference Engine
Fast lookup and recommendation API for P09 (Two-Stage Hybrid RecSys) and P10 (Streamlit Platform).
"""
from pathlib import Path
from typing import Dict, List, Optional, Set, Union
import numpy as np
import pandas as pd

from .config import (
    OUTPUT_FRANCHISE_METRICS,
    OUTPUT_RULES_PARQUET,
    OUTPUT_SEQUEL_TRAJECTORIES,
)
from .data_loader import load_movie_metadata


class CowatchFranchiseEngine:
    """
    Lightweight inference engine consuming P08 association rules & franchise metrics.
    Zero-config initialization for downstream integration.
    """

    def __init__(
        self,
        rules_df: Optional[pd.DataFrame] = None,
        franchise_metrics_df: Optional[pd.DataFrame] = None,
        movie_metadata: Optional[Dict[int, Dict]] = None,
    ):
        self.rules_df = rules_df if rules_df is not None else pd.DataFrame()
        self.franchise_metrics_df = (
            franchise_metrics_df if franchise_metrics_df is not None else pd.DataFrame()
        )
        self.movie_metadata = movie_metadata or {}

        # Index rules by antecedent movie_key for O(1) lookup
        self._antecedent_index: Dict[int, List[Dict]] = {}
        self._reindex_rules()

    def _reindex_rules(self):
        """Build fast in-memory inverted index: antecedent_key -> list of rules."""
        self._antecedent_index.clear()
        if self.rules_df.empty:
            return

        for _, r in self.rules_df.iterrows():
            ant_keys = r["antecedent_keys"]
            if isinstance(ant_keys, str):
                keys = [int(x) for x in ant_keys.split(",") if x.strip()]
            elif isinstance(ant_keys, (list, tuple, set, frozenset)):
                keys = [int(x) for x in ant_keys]
            else:
                continue

            con_keys = r["consequent_keys"]
            if isinstance(con_keys, str):
                c_keys = [int(x) for x in con_keys.split(",") if x.strip()]
            elif isinstance(con_keys, (list, tuple, set, frozenset)):
                c_keys = [int(x) for x in con_keys]
            else:
                continue

            rule_entry = {
                "antecedent_keys": keys,
                "consequent_keys": c_keys,
                "antecedent_title": r.get("antecedent_title", ""),
                "consequent_title": r.get("consequent_title", ""),
                "support": float(r["support"]),
                "confidence": float(r["confidence"]),
                "lift": float(r["lift"]),
                "zhang_metric": float(r.get("zhang_metric", 0.0)),
                "is_same_franchise": bool(r.get("is_same_franchise", False)),
                "rule_category": r.get("rule_category", "thematic_cowatch"),
            }

            for k in keys:
                if k not in self._antecedent_index:
                    self._antecedent_index[k] = []
                self._antecedent_index[k].append(rule_entry)

    @classmethod
    def load(
        cls,
        rules_path: Optional[Union[str, Path]] = None,
        franchise_metrics_path: Optional[Union[str, Path]] = None,
    ) -> "CowatchFranchiseEngine":
        """
        Load precomputed rules and metrics from output directory.
        """
        r_path = Path(rules_path) if rules_path else OUTPUT_RULES_PARQUET
        f_path = Path(franchise_metrics_path) if franchise_metrics_path else OUTPUT_FRANCHISE_METRICS

        rules_df = pd.DataFrame()
        if r_path.exists():
            rules_df = pd.read_parquet(r_path)

        metrics_df = pd.DataFrame()
        if f_path.exists():
            metrics_df = pd.read_parquet(f_path)

        meta = load_movie_metadata()
        return cls(rules_df=rules_df, franchise_metrics_df=metrics_df, movie_metadata=meta)

    def recommend_cowatched(
        self,
        seed_movie_keys: List[int],
        top_k: int = 20,
        include_intra_franchise: bool = True,
    ) -> pd.DataFrame:
        """
        Recommend movies frequently co-watched with the given seed movies.
        Returns candidates ranked by combined CowatchScore.
        """
        candidate_scores: Dict[int, Dict] = {}
        seeds_set = set(seed_movie_keys)

        for s in seed_movie_keys:
            rules = self._antecedent_index.get(s, [])
            for r in rules:
                for c_key in r["consequent_keys"]:
                    if c_key in seeds_set:
                        continue
                    if not include_intra_franchise and r["is_same_franchise"]:
                        continue

                    conf = r["confidence"]
                    lift = r["lift"]
                    zhang = r["zhang_metric"]
                    # Composite score: confidence * log(1 + lift) * (1 + max(0, zhang))
                    step_score = conf * float(np.log1p(lift)) * (1.0 + max(0.0, zhang))
                    if r["is_same_franchise"]:
                        step_score *= 1.25  # Franchise continuity bonus

                    if c_key not in candidate_scores:
                        meta = self.movie_metadata.get(c_key, {})
                        candidate_scores[c_key] = {
                            "movie_key": c_key,
                            "title": meta.get("title", f"Movie {c_key}"),
                            "release_year": meta.get("release_year"),
                            "franchise_name": meta.get("franchise_name"),
                            "cowatch_score": 0.0,
                            "max_lift": 0.0,
                            "mean_confidence": [],
                            "zhang_metric": zhang,
                            "is_same_franchise": r["is_same_franchise"],
                            "rule_category": r["rule_category"],
                        }

                    entry = candidate_scores[c_key]
                    entry["cowatch_score"] += step_score
                    entry["max_lift"] = max(entry["max_lift"], lift)
                    entry["mean_confidence"].append(conf)
                    if r["is_same_franchise"]:
                        entry["is_same_franchise"] = True

        if not candidate_scores:
            return pd.DataFrame(columns=[
                "movie_key", "title", "release_year", "franchise_name",
                "cowatch_score", "max_lift", "mean_confidence",
                "zhang_metric", "is_same_franchise", "rule_category",
            ])

        records = []
        for c_key, item in candidate_scores.items():
            records.append({
                "movie_key": c_key,
                "title": item["title"],
                "release_year": item["release_year"],
                "franchise_name": item["franchise_name"],
                "cowatch_score": round(item["cowatch_score"], 4),
                "max_lift": round(item["max_lift"], 4),
                "mean_confidence": round(float(np.mean(item["mean_confidence"])), 4),
                "zhang_metric": round(item["zhang_metric"], 4),
                "is_same_franchise": item["is_same_franchise"],
                "rule_category": item["rule_category"],
            })

        df_out = pd.DataFrame(records)
        df_out = df_out.sort_values(by="cowatch_score", ascending=False).head(top_k).reset_index(drop=True)
        return df_out

    def score_candidate_pairs_for_p09(
        self,
        user_history_keys: List[int],
        candidate_movie_keys: List[int],
    ) -> pd.DataFrame:
        """
        API for P09 (Two-Stage Hybrid Recommender):
        Evaluates co-watching association strength between a user's watched items and candidate items.
        """
        user_seeds = set(user_history_keys)
        # Identify franchises present in user history
        user_franchises = {
            self.movie_metadata.get(k, {}).get("franchise_name")
            for k in user_seeds
        } - {None}

        results = []
        for cand in candidate_movie_keys:
            cand_fran = self.movie_metadata.get(cand, {}).get("franchise_name")
            has_same_fran = bool(cand_fran and cand_fran in user_franchises)

            matching_lifts = []
            matching_confs = []
            matching_zhangs = []

            for u_k in user_history_keys:
                rules = self._antecedent_index.get(u_k, [])
                for r in rules:
                    if cand in r["consequent_keys"]:
                        matching_lifts.append(r["lift"])
                        matching_confs.append(r["confidence"])
                        matching_zhangs.append(r["zhang_metric"])

            if matching_lifts:
                max_lift = float(max(matching_lifts))
                mean_conf = float(np.mean(matching_confs))
                mean_zhang = float(np.mean(matching_zhangs))
                # Base cowatch score
                base_score = mean_conf * float(np.log1p(max_lift)) * (1.0 + max(0.0, mean_zhang))
            else:
                max_lift = 0.0
                mean_conf = 0.0
                mean_zhang = 0.0
                base_score = 0.0

            fran_bonus = 0.50 if has_same_fran else 0.0
            p08_score = base_score + fran_bonus

            results.append({
                "movie_key": cand,
                "title": self.movie_metadata.get(cand, {}).get("title", f"Movie {cand}"),
                "cowatch_lift_max": round(max_lift, 4),
                "cowatch_conf_mean": round(mean_conf, 4),
                "cowatch_zhang_mean": round(mean_zhang, 4),
                "same_franchise_bonus": fran_bonus,
                "p08_cowatch_score": round(p08_score, 4),
            })

        return pd.DataFrame(results)

    def get_franchise_summary_for_p10(self) -> pd.DataFrame:
        """API for P10: returns precomputed 20 franchise metrics."""
        return self.franchise_metrics_df.copy()
