"""Dữ liệu giả cho test P08 (không đọc data/)."""
import numpy as np
import pandas as pd
import scipy.sparse as sp


def make_basket(n_users=400, seed=0):
    """Ma trận thưa user x phim giả, cột là movie_key dạng chuỗi (giống build_basket).

    Có ý đồ: phim 10 và 20 hay đi cùng nhau (có 10 thì 90% có 20, không có 10 thì chỉ 10% có 20),
    phim 30 độc lập, phim 40 hiếm. Nhờ vậy luật 10 => 20 có Lift khoảng 1.8.
    """
    rng = np.random.default_rng(seed)
    has_10 = rng.random(n_users) < 0.5
    has_20 = np.where(has_10, rng.random(n_users) < 0.9, rng.random(n_users) < 0.1)
    has_30 = rng.random(n_users) < 0.5
    has_40 = rng.random(n_users) < 0.02
    matrix = sp.csr_matrix(np.column_stack([has_10, has_20, has_30, has_40]).astype(bool))
    return pd.DataFrame.sparse.from_spmatrix(matrix, columns=["10", "20", "30", "40"])
