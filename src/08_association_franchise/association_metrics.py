"""
Association Rule Metrics and Classification
Computes Support, Confidence, Lift, Leverage, Conviction, and Zhang's Metric,
and categorizes rules into intra_franchise, cross_franchise_animation, and cross_genre_cult.
"""
from typing import Dict, List, Optional, Set, Tuple
import numpy as np
import pandas as pd


def compute_zhang_metric(
    support_a: float, support_b: float, support_ab: float
) -> float:
    """
    Zhang (2000) metric measures dependency between antecedent A and consequent B
    normalized in [-1, 1], eliminating global popularity bias.
    Z(A => B) = (P(B|A) - P(B|~A)) / max(P(B|A), P(B|~A))
    """
    if support_a <= 0.0 or support_b <= 0.0 or support_a >= 1.0:
        return 0.0
    conf_a = support_ab / support_a
    denom_diff = 1.0 - support_a
    conf_not_a = (support_b - support_ab) / denom_diff if denom_diff > 0 else 0.0

    num = conf_a - conf_not_a
    denom = max(conf_a, conf_not_a)
    if denom <= 0:
        return 0.0
    val = num / denom
    return float(np.clip(val, -1.0, 1.0))


def compute_leverage(support_a: float, support_b: float, support_ab: float) -> float:
    """Leverage(A => B) = P(A & B) - P(A) * P(B) in [-0.25, 0.25]."""
    return float(support_ab - (support_a * support_b))


def compute_conviction(confidence: float, support_b: float) -> float:
    """
    Conviction(A => B) = (1 - P(B)) / (1 - Conf(A => B))
    Measures expected error frequency ratio if A and B were independent.
    Clamped to 100.0 to prevent infinity when confidence == 1.0.
    """
    if confidence >= 0.9999:
        return 100.0
    num = 1.0 - support_b
    denom = 1.0 - confidence
    if denom <= 0:
        return 100.0
    return float(min(num / denom, 100.0))


def enrich_association_rules(
    rules_df: pd.DataFrame,
    movie_metadata: Dict[int, Dict],
) -> pd.DataFrame:
    """
    Enrich association rules dataframe with Zhang's metric, resolved titles,
    release years, collections, franchises, and domain rule classification.
    """
    if rules_df.empty:
        return rules_df

    enriched = rules_df.copy()

    # Ensure Zhang's metric is computed
    zhang_vals = []
    for _, r in enriched.iterrows():
        s_a = float(r["antecedent support"])
        s_b = float(r["consequent support"])
        s_ab = float(r["support"])
        z = compute_zhang_metric(s_a, s_b, s_ab)
        zhang_vals.append(z)
    enriched["zhang_metric"] = zhang_vals

    # Resolve antecedent & consequent movie_keys and titles
    ant_keys_list = []
    con_keys_list = []
    ant_titles_list = []
    con_titles_list = []
    rule_types_list = []
    same_franchise_list = []
    same_collection_list = []

    for _, r in enriched.iterrows():
        ant_raw = r["antecedents"]
        con_raw = r["consequents"]

        # Parse keys from frozenset
        ant_keys = [int(x) for x in ant_raw]
        con_keys = [int(x) for x in con_raw]

        ant_keys_list.append(ant_keys)
        con_keys_list.append(con_keys)

        ant_titles = [movie_metadata.get(k, {}).get("title", f"Movie {k}") for k in ant_keys]
        con_titles = [movie_metadata.get(k, {}).get("title", f"Movie {k}") for k in con_keys]

        ant_titles_list.append(" & ".join(ant_titles))
        con_titles_list.append(" & ".join(con_titles))

        # Check franchise and collection membership
        ant_frans = {movie_metadata.get(k, {}).get("franchise_name") for k in ant_keys} - {None}
        con_frans = {movie_metadata.get(k, {}).get("franchise_name") for k in con_keys} - {None}

        ant_colls = {movie_metadata.get(k, {}).get("collection_name") for k in ant_keys} - {None}
        con_colls = {movie_metadata.get(k, {}).get("collection_name") for k in con_keys} - {None}

        is_same_fran = bool(ant_frans and con_frans and (ant_frans & con_frans))
        is_same_coll = bool(ant_colls and con_colls and (ant_colls & con_colls))

        same_franchise_list.append(is_same_fran)
        same_collection_list.append(is_same_coll)

        # Classify rule type
        lift = float(r["lift"])
        zhang = float(r["zhang_metric"])

        if is_same_fran or is_same_coll:
            r_type = "intra_franchise"
        elif "Toy Story" in str(ant_titles + con_titles) or "Shrek" in str(ant_titles + con_titles) or "Despicable Me" in str(ant_titles + con_titles) or "Ice Age" in str(ant_titles + con_titles):
            r_type = "cross_franchise_animation"
        elif lift >= 2.0 and zhang >= 0.50:
            r_type = "cross_genre_cult"
        else:
            r_type = "thematic_cowatch"

        rule_types_list.append(r_type)

    enriched["antecedent_keys"] = ant_keys_list
    enriched["consequent_keys"] = con_keys_list
    enriched["antecedent_title"] = ant_titles_list
    enriched["consequent_title"] = con_titles_list
    enriched["is_same_franchise"] = same_franchise_list
    enriched["is_same_collection"] = same_collection_list
    enriched["rule_category"] = rule_types_list

    return enriched
