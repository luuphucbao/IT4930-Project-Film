# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/association_metrics.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Tính bổ sung chỉ số Zhang bị chặn trong [-1, 1] và gán nhãn phân loại luật cùng/khác franchise cho bảng luật kết hợp.
# ==============================================================================
"""Độ đo bổ sung cho luật kết hợp X => Y: Zhang's metric và nhãn loại luật.

Năm độ đo support, confidence, lift, leverage, conviction do mlxtend tính trong miner.build_rules().
File này thêm độ đo thứ sáu (Zhang) và cột rule_category, tính từ các cột support đã có nên không cần
chạy lại FP-Growth.
"""
import numpy as np


# [P08-ZHANG-METRICS] Tính độ đo Zhang bị chặn [-1, 1] khắc phục thiên lệch độ phổ biến của Lift & phân loại cùng/khác vũ trụ
def zhang_metric(support, antecedent_support, consequent_support):
    """Zhang's metric của luật X => Y, nằm trong [-1, 1].

        zhang = (conf(X => Y) - conf(không X => Y)) / max(conf(X => Y), conf(không X => Y))

    với  conf(X => Y)       = supp(X và Y) / supp(X)
         conf(không X => Y) = (supp(Y) - supp(X và Y)) / (1 - supp(X))

    Dương: có X thì Y dễ xuất hiện hơn; âm: có X thì Y khó xuất hiện hơn; 0: độc lập.
    Khác Lift ở chỗ có chặn trên là 1 nên so sánh được giữa các luật có vế phải phổ biến khác nhau.
    Nhận số hoặc mảng. Trường hợp không xác định (supp(X) = 0 hoặc 1, hoặc cả hai confidence bằng 0) trả về 0.
    """
    s = np.asarray(support, dtype=float)
    sx = np.asarray(antecedent_support, dtype=float)
    sy = np.asarray(consequent_support, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        conf_x = s / sx
        conf_not_x = (sy - s) / (1 - sx)
        zhang = (conf_x - conf_not_x) / np.maximum(conf_x, conf_not_x)
    zhang = np.where(np.isfinite(zhang), zhang, 0.0)
    return zhang if zhang.ndim else float(zhang)


# Chuyển mảng cờ same_franchise thành nhãn "intra_franchise" hoặc "cross_franchise".
def rule_category(same_franchise):
    """Nhãn loại luật theo cột same_franchise (mapping tin cậy của P02):

    intra_franchise : mọi phim ở X và Y cùng thuộc ít nhất một franchise
    cross_franchise : còn lại (khác franchise, hoặc có phim không nằm trong mapping)
    """
    return np.where(np.asarray(same_franchise, dtype=bool), "intra_franchise", "cross_franchise")


# Trả về bản sao bảng luật được bổ sung hai cột zhang_metric và rule_category.
def add_rule_metrics(rules):
    """Trả về bản sao của bảng luật có thêm cột zhang_metric và rule_category.

    Cần các cột support, antecedent_support, consequent_support; nếu thiếu same_franchise (chưa có mapping
    P02) thì mọi luật được gán cross_franchise.
    """
    out = rules.copy()
    out["zhang_metric"] = zhang_metric(out["support"], out["antecedent_support"], out["consequent_support"])
    same = out["same_franchise"].fillna(False) if "same_franchise" in out else np.zeros(len(out), dtype=bool)
    out["rule_category"] = rule_category(same)
    return out
