# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/stats_utils.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Thư viện hàm thống kê dùng chung cho P03 gồm kiểm định 2 nhóm/đa nhóm,
#            hồi quy OLS HC3, hiệu chỉnh FDR, chỉ số Gini/Lorenz và kiểm định luật lũy thừa.
# ==============================================================================
"""
P03 - Hàm thống kê dùng chung (chỉ cần numpy + scipy).
"""
import numpy as np
import pandas as pd
from scipy import optimize, stats


# So sánh hai nhóm bằng Welch t-test, Mann-Whitney U, khoảng tin cậy 95% và kích thước hiệu ứng (Cohen's d, rank-biserial).
def compare_two(a, b):
    """Welch t-test + Mann-Whitney U + effect sizes. a, b: 1-D arrays (đã log nếu cần)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t, p_t = stats.ttest_ind(a, b, equal_var=False)
    u, p_u = stats.mannwhitneyu(a, b, alternative="two-sided")
    pooled = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    diff = a.mean() - b.mean()
    se = np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    df = se ** 4 / ((a.var(ddof=1) / len(a)) ** 2 / (len(a) - 1) + (b.var(ddof=1) / len(b)) ** 2 / (len(b) - 1))
    half = stats.t.ppf(0.975, df) * se
    return {
        "n_a": len(a), "n_b": len(b), "mean_a": a.mean(), "mean_b": b.mean(),
        "median_a": np.median(a), "median_b": np.median(b),
        "diff": diff, "diff_ci95": (diff - half, diff + half),
        "welch_t": t, "welch_p": p_t, "mw_u": u, "mw_p": p_u,
        "cohen_d": diff / pooled, "rank_biserial": 2 * u / (len(a) * len(b)) - 1,
    }


# Quy đổi giá trị p-value sang ký hiệu mức ý nghĩa thống kê (***, **, *, ns).
def stars(p):
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "ns"


# So sánh nhiều nhóm bằng ANOVA một chiều, Alexander-Govern, Kruskal-Wallis, Levene và kích thước hiệu ứng (eta^2, epsilon^2).
def compare_groups(groups):
    """groups: dict name -> array. One-way ANOVA, Alexander-Govern, Kruskal, Levene + effect sizes."""
    arrays = [np.asarray(v, float) for v in groups.values()]
    allv = np.concatenate(arrays)
    f, p_f = stats.f_oneway(*arrays)
    ag = stats.alexandergovern(*arrays)
    h, p_h = stats.kruskal(*arrays)
    lev, p_lev = stats.levene(*arrays, center="median")
    ss_between = sum(len(x) * (x.mean() - allv.mean()) ** 2 for x in arrays)
    ss_total = ((allv - allv.mean()) ** 2).sum()
    return {
        "k": len(arrays), "n": len(allv),
        "anova_F": f, "anova_p": p_f, "eta_sq": ss_between / ss_total,
        "alexander_govern_A": ag.statistic, "alexander_govern_p": ag.pvalue,
        "kruskal_H": h, "kruskal_p": p_h, "epsilon_sq": h / (len(allv) - 1),
        "levene_W": lev, "levene_p": p_lev,
    }


# Tạo ma trận thiết kế hồi quy gồm hằng số, các biến số và biến giả (one-hot) theo nhóm cơ sở.
def design_matrix(df, numeric, categorical=None, baselines=None):
    X = df[numeric].astype(float).copy()
    for col in categorical or []:
        base = (baselines or {}).get(col) or df[col].value_counts().index[0]
        levels = [lv for lv in sorted(df[col].dropna().unique()) if lv != base]
        for lv in levels:
            X[f"{col}[{lv}]"] = (df[col] == lv).astype(float)
    X.insert(0, "const", 1.0)
    return X


# Ước lượng hồi quy OLS kèm sai số chuẩn bền vững phương sai thay đổi HC3, khoảng tin cậy 95% và R^2.
def ols(y, X):
    y = np.asarray(y, float)
    Xv = X.to_numpy(float)
    n, k = Xv.shape
    xtx_inv = np.linalg.pinv(Xv.T @ Xv)
    beta = xtx_inv @ Xv.T @ y
    resid = y - Xv @ beta
    h = np.einsum("ij,jk,ik->i", Xv, xtx_inv, Xv)
    meat = Xv.T @ (Xv * (resid ** 2 / (1 - h) ** 2)[:, None])
    se = np.sqrt(np.diag(xtx_inv @ meat @ xtx_inv))
    tval = beta / se
    pval = 2 * stats.t.sf(np.abs(tval), n - k)
    r2 = 1 - (resid ** 2).sum() / ((y - y.mean()) ** 2).sum()
    t_crit = stats.t.ppf(0.975, n - k)
    table = pd.DataFrame({"coef": beta, "se_hc3": se, "t": tval, "p": pval,
                          "ci_low": beta - t_crit * se, "ci_high": beta + t_crit * se}, index=X.columns)
    return {"table": table, "r2": r2, "adj_r2": 1 - (1 - r2) * (n - 1) / (n - k), "n": n, "k": k}


# Tính R^2 kiểm định chéo k-fold cho mô hình hồi quy tuyến tính OLS.
def cv_r2(y, X, folds=5, seed=42):
    y = np.asarray(y, float)
    Xv = X.to_numpy(float)
    idx = np.random.default_rng(seed).permutation(len(y))
    sse = 0.0
    for part in np.array_split(idx, folds):
        train = np.setdiff1d(idx, part)
        beta = np.linalg.lstsq(Xv[train], y[train], rcond=None)[0]
        sse += ((y[part] - Xv[part] @ beta) ** 2).sum()
    return 1 - sse / ((y - y.mean()) ** 2).sum()


# Hiệu chỉnh p-value kiểm định bội theo phương pháp Benjamini-Hochberg (kiểm soát tỷ lệ phát hiện sai FDR).
def bh_adjust(pvals):
    """Trả về adjusted p-values (Benjamini-Hochberg). Input: list/array of raw p-values."""
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    adj[order] = np.minimum(1, np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1])
    return adj


# Thực hiện kiểm định hậu nghiệm Welch t-test từng cặp có hiệu chỉnh Benjamini-Hochberg, trả về ma trận p-value.
def pairwise_welch(groups):
    """groups: dict name -> array. Pairwise Welch t-tests with BH correction."""
    names = list(groups.keys())
    pairs, pvals = [], []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = np.asarray(groups[names[i]], float), np.asarray(groups[names[j]], float)
            _, p = stats.ttest_ind(a, b, equal_var=False)
            pairs.append((names[i], names[j]))
            pvals.append(p)
    adj = bh_adjust(pvals)
    matrix = pd.DataFrame(np.ones((len(names), len(names))), index=names, columns=names)
    for (a, b), p_adj in zip(pairs, adj):
        matrix.loc[a, b] = p_adj
        matrix.loc[b, a] = p_adj
    return matrix


# Tính hệ số bất bình đẳng Gini cho mảng giá trị không âm.
def gini(x):
    x = np.asarray(x, float)
    if (x < 0).any():
        raise ValueError("gini() requires non-negative values")
    x = np.sort(x)
    n = len(x)
    return 2 * np.sum(np.arange(1, n + 1) * x) / (n * x.sum()) - (n + 1) / n


# Tính tọa độ đường cong Lorenz (tỷ lệ tích lũy số lượng và tỷ lệ tích lũy giá trị).
def lorenz(x):
    x = np.sort(np.asarray(x, float))
    return np.insert(np.arange(1, len(x) + 1) / len(x), 0, 0), np.insert(np.cumsum(x) / x.sum(), 0, 0)


# Quét các ứng viên xmin để tìm cặp (alpha MLE, xmin) tối thiểu hóa khoảng cách Kolmogorov-Smirnov (Clauset et al., 2009).
def _scan_xmin(x_sorted, candidates_idx):
    """Với mỗi ứng viên xmin: alpha MLE + khoảng cách KS. Trả về best (D, alpha, xmin, n_tail)."""
    n = len(x_sorted)
    logx = np.log(x_sorted)
    suffix_log = np.cumsum(logx[::-1])[::-1]
    best = (np.inf, np.nan, np.nan, 0)
    for i in candidates_idx:
        xmin, n_tail = x_sorted[i], n - i
        alpha = 1 + n_tail / (suffix_log[i] - n_tail * np.log(xmin))
        tail = x_sorted[i:]
        cdf_model = 1 - (tail / xmin) ** (1 - alpha)
        ecdf_hi = np.arange(1, n_tail + 1) / n_tail
        d = max(np.abs(ecdf_hi - cdf_model).max(), np.abs(ecdf_hi - 1 / n_tail - cdf_model).max())
        if d < best[0]:
            best = (d, alpha, xmin, n_tail)
    return best


# Sinh lưới chỉ số ứng viên xmin đảm bảo kích thước đuôi tối thiểu và ngưỡng dưới xmin_floor.
def _candidate_idx(x_sorted, min_tail, grid, xmin_floor=None):
    start = 0 if xmin_floor is None else int(np.searchsorted(x_sorted, xmin_floor))
    return np.unique(np.linspace(start, len(x_sorted) - min_tail, grid).astype(int))


# [P03-POWERLAW-CSN] Kiểm định luật lũy thừa Clauset-Shalizi-Newman (KS-min xmin, MLE alpha, bootstrap GoF, Vuong LR)
# Ước lượng phân phối luật lũy thừa (alpha, sai số chuẩn, xmin, tỷ lệ đuôi và thống kê KS) cho dữ liệu đầu vào.
def fit_powerlaw(x, min_tail=50, grid=400, xmin_floor=None):
    """xmin_floor: ngưỡng dưới cho xmin (dữ liệu đếm cần xmin đủ lớn để xấp xỉ liên tục hợp lệ)."""
    x_sorted = np.sort(np.asarray(x, float))
    d, alpha, xmin, n_tail = _scan_xmin(x_sorted, _candidate_idx(x_sorted, min_tail, grid, xmin_floor))
    return {"alpha": alpha, "alpha_se": (alpha - 1) / np.sqrt(n_tail), "xmin": xmin,
            "n_tail": n_tail, "tail_share": n_tail / len(x_sorted), "ks_D": d}


# Tính p-value độ phù hợp (goodness-of-fit) của phân phối luật lũy thừa bằng bootstrap bán tham số Clauset.
def powerlaw_gof_pvalue(x, fit, n_boot=500, min_tail=50, grid=150, seed=7, xmin_floor=None):
    """Bootstrap bán tham số của Clauset: p > 0.1 thì power-law là giả thuyết chấp nhận được."""
    rng = np.random.default_rng(seed)
    x = np.asarray(x, float)
    n = len(x)
    body = x[x < fit["xmin"]]
    hits = 0
    for _ in range(n_boot):
        n_t = rng.binomial(n, fit["n_tail"] / n)
        tail = fit["xmin"] * (1 - rng.random(n_t)) ** (-1 / (fit["alpha"] - 1))
        syn = np.sort(np.concatenate([tail, rng.choice(body, n - n_t, replace=True)]))
        hits += _scan_xmin(syn, _candidate_idx(syn, min_tail, grid, xmin_floor))[0] >= fit["ks_D"]
    return hits / n_boot


# Tính log-likelihood từng điểm của phân phối luật lũy thừa liên tục với tham số alpha và xmin.
def _loglik_powerlaw(t, alpha, xmin):
    return np.log(alpha - 1) - np.log(xmin) - alpha * np.log(t / xmin)


# Ước lượng MLE phân phối log-normal cắt cụt trái tại xmin bằng tối ưu hóa Nelder-Mead.
def fit_truncated_lognormal(t, xmin):
    lt = np.log(t)

    # Hàm đối log-likelihood âm của phân phối log-normal cắt cụt trái dùng cho tối ưu Nelder-Mead.
    def nll(params):
        mu, log_sigma = params
        sigma = np.exp(log_sigma)
        return -(stats.norm.logpdf(lt, mu, sigma) - lt - stats.norm.logsf(np.log(xmin), mu, sigma)).sum()

    res = optimize.minimize(nll, x0=[lt.mean(), np.log(lt.std())], method="Nelder-Mead",
                            options={"xatol": 1e-8, "fatol": 1e-8, "maxiter": 5000})
    mu, sigma = res.x[0], np.exp(res.x[1])
    ll = stats.norm.logpdf(lt, mu, sigma) - lt - stats.norm.logsf(np.log(xmin), mu, sigma)
    return mu, sigma, ll


# Thực hiện kiểm định tỷ số hợp lý Vuong so sánh hai mô hình không lồng nhau dựa trên chênh lệch log-likelihood.
def vuong_test(ll_a, ll_b):
    """R > 0 nghiêng về mô hình a. p nhỏ (<0.1) thì dấu của R đáng tin."""
    diff = ll_a - ll_b
    R = diff.sum()
    sd = diff.std(ddof=1)
    z = R / (sd * np.sqrt(len(diff)))
    return {"R": R, "z": z, "p": 2 * stats.norm.sf(abs(z))}


# So sánh độ phù hợp phần đuôi giữa mô hình luật lũy thừa với log-normal cắt cụt và phân phối mũ bằng kiểm định Vuong.
def compare_tail_models(x, fit):
    t = np.asarray(x, float)
    t = t[t >= fit["xmin"]]
    ll_pl = _loglik_powerlaw(t, fit["alpha"], fit["xmin"])
    mu, sigma, ll_ln = fit_truncated_lognormal(t, fit["xmin"])
    lam = 1 / (t - fit["xmin"]).mean()
    ll_exp = np.log(lam) - lam * (t - fit["xmin"])
    return {"lognormal_mu": mu, "lognormal_sigma": sigma, "exp_lambda": lam,
            "pl_vs_lognormal": vuong_test(ll_pl, ll_ln),
            "pl_vs_exponential": vuong_test(ll_pl, ll_exp)}
