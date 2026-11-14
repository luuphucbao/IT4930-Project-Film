"""FP-Growth, Apriori, luật kết hợp, các độ đo và FP-Tree tự cài, trên dữ liệu giả nhỏ."""
import importlib

import numpy as np
import pandas as pd
import pytest
from mlxtend.frequent_patterns import apriori, association_rules, fpgrowth

from .p08_fixtures import make_basket

mining = importlib.import_module("src.08_association_franchise.miner")
metrics = importlib.import_module("src.08_association_franchise.association_metrics")
FPTree = importlib.import_module("src.08_association_franchise.fptree").FPTree


def itemset_collection(df):
    return {frozenset(s) for s in df["itemsets"]}


def test_fpgrowth_and_apriori_find_same_itemsets(small_basket):
    fp = fpgrowth(small_basket, min_support=0.1, max_len=3)
    ap = apriori(small_basket, min_support=0.1, max_len=3, low_memory=True)
    assert itemset_collection(fp) == itemset_collection(ap)
    assert len(fp) > 0


def test_support_matches_manual_count(small_basket):
    itemsets = fpgrowth(small_basket, min_support=0.1, use_colnames=True, max_len=2)
    both = itemsets[itemsets["itemsets"] == frozenset({"10", "20"})]["support"].iloc[0]
    manual = (small_basket["10"].sparse.to_dense() & small_basket["20"].sparse.to_dense()).mean()
    assert both == pytest.approx(manual)


def test_rules_have_no_overlap_and_high_lift(small_basket):
    itemsets, _ = mining.mine_itemsets(small_basket, 0.1)
    rules = mining.build_rules(small_basket, itemsets)
    assert len(rules) > 0
    assert (rules["lift"] > mining.MIN_LIFT).all()
    # mỗi ô là 1 list nên phải kiểm tra từng luật (từng dòng), không thể set() cả cột
    for x, y in zip(rules["antecedent_keys"], rules["consequent_keys"]):
        assert set(x) & set(y) == set()


def test_rule_keys_are_integers(small_basket):
    itemsets, _ = mining.mine_itemsets(small_basket, 0.1)
    rules = mining.build_rules(small_basket, itemsets)
    first = rules.iloc[0]
    assert all(isinstance(k, int) for k in first["antecedent_keys"] + first["consequent_keys"])
    assert 10 in first["antecedent_keys"] + first["consequent_keys"]    # luật mạnh nhất là cặp 10 <-> 20


def test_rules_for_recsys_keeps_only_one_to_one():
    basket = make_basket(seed=3)
    itemsets, _ = mining.mine_itemsets(basket, 0.05)
    rules = mining.build_rules(basket, itemsets)
    recsys = mining.rules_for_recsys(rules)
    assert (recsys["antecedent_keys"].apply(len) == 1).all()
    assert (recsys["consequent_keys"].apply(len) == 1).all()
    assert (recsys["rank_within_x"] >= 1).all()
    top_per_x = recsys.groupby("antecedent_key")["lift"].first()      # rank 1 phải là Lift cao nhất trong nhóm
    assert (top_per_x == recsys.groupby("antecedent_key")["lift"].max()).all()


# ---------------------------------------------------------------------------
# Zhang's metric và nhãn loại luật
# ---------------------------------------------------------------------------

def test_zhang_metric_hand_computed():
    # supp(X) = 0.4, supp(Y) = 0.5, supp(XY) = 0.3
    # conf(X=>Y) = 0.75; conf(không X=>Y) = (0.5 - 0.3) / 0.6 = 1/3; zhang = (0.75 - 1/3) / 0.75
    assert metrics.zhang_metric(0.3, 0.4, 0.5) == pytest.approx((0.75 - 1 / 3) / 0.75)


def test_zhang_metric_is_zero_when_independent_and_negative_when_repelling():
    assert metrics.zhang_metric(0.2, 0.4, 0.5) == pytest.approx(0.0)       # supp(XY) = supp(X) * supp(Y)
    assert metrics.zhang_metric(0.1, 0.4, 0.5) < 0                         # có X thì Y hiếm hơn
    assert metrics.zhang_metric(0.4, 0.4, 0.4) == pytest.approx(1.0)       # X và Y luôn đi cùng nhau


def test_zhang_metric_handles_undefined_cases():
    assert metrics.zhang_metric(0.5, 1.0, 0.5) == 0.0                      # supp(X) = 1: không có "không X"
    assert metrics.zhang_metric(0.0, 0.0, 0.5) == 0.0


def test_zhang_metric_matches_mlxtend(small_basket):
    itemsets = fpgrowth(small_basket, min_support=0.05)
    rules = association_rules(itemsets, num_itemsets=len(small_basket), metric="confidence", min_threshold=0.1)
    ours = metrics.zhang_metric(rules["support"], rules["antecedent support"], rules["consequent support"])
    assert len(rules) > 0
    assert np.allclose(ours, rules["zhangs_metric"])
    assert ((ours >= -1) & (ours <= 1)).all()


def test_add_rule_metrics_adds_columns_without_changing_input():
    rules = pd.DataFrame({"support": [0.3, 0.2], "antecedent_support": [0.4, 0.4],
                          "consequent_support": [0.5, 0.5], "same_franchise": [True, False]})
    out = metrics.add_rule_metrics(rules)
    assert list(out["rule_category"]) == ["intra_franchise", "cross_franchise"]
    assert out["zhang_metric"].iloc[1] == pytest.approx(0.0)
    assert "zhang_metric" not in rules.columns


def test_add_rule_metrics_without_franchise_mapping():
    rules = pd.DataFrame({"support": [0.3], "antecedent_support": [0.4], "consequent_support": [0.5]})
    assert list(metrics.add_rule_metrics(rules)["rule_category"]) == ["cross_franchise"]


# ---------------------------------------------------------------------------
# FP-Tree tự cài, trên 5 giao dịch viết tay: số node và count tính được trên giấy
# ---------------------------------------------------------------------------

TOY = [
    ["A", "B", "D"],
    ["B", "C", "E"],
    ["A", "B", "C", "E"],
    ["B", "E"],
    ["A", "B", "C", "E"],
]


def test_header_table_order_and_counts():
    tree = FPTree(TOY, min_support=0.4)          # min_count = 2 nên D (1 lần) bị loại
    header = tree.header
    assert list(header["item"]) == ["B", "E", "A", "C"]          # xếp theo số đếm giảm dần, hòa thì theo tên
    assert list(header["support_count"]) == [5, 4, 3, 3]
    assert list(header["support"]) == [1.0, 0.8, 0.6, 0.6]


def test_tree_shape():
    stats = FPTree(TOY, min_support=0.4).stats()
    assert stats["n_nodes"] == 6
    assert stats["max_depth"] == 4
    assert stats["total_item_occurrences"] == 15
    assert stats["compression_ratio"] == 0.4                     # 6 node / 15 lần xuất hiện


def test_node_counts_follow_the_paths():
    tree = FPTree(TOY, min_support=0.4)
    b = tree.root.children["B"]
    assert b.count == 5
    assert b.children["E"].count == 4 and b.children["A"].count == 1
    assert b.children["E"].children["A"].children["C"].count == 2


def test_nodes_table_links_parents():
    nodes = FPTree(TOY, min_support=0.4).nodes_table()
    assert len(nodes) == 6
    by_id = nodes.set_index("node_id")
    for node_id, row in by_id.iterrows():
        if row["parent_id"] != 0:                                # mọi node (trừ con của gốc) phải có cha trong bảng
            assert row["parent_id"] in by_id.index
        assert row["depth"] >= 1
    assert (nodes["parent_id"] == 0).sum() == 1                  # chỉ B là con của gốc
    assert len(FPTree(TOY, min_support=0.4).nodes_table(max_depth=2)) == 3
