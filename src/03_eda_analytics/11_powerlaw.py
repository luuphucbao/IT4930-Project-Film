# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/11_powerlaw.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Kiểm định phân phối luật lũy thừa (Clauset-Shalizi-Newman 2009) trên
#            doanh thu thực và hệ số thu hồi vốn, kèm mô phỏng độ bất ổn của ROI trung bình.
# ==============================================================================
"""
P03 - 11: Box Office Power-Law Dynamics (Q3 Distributional fit) — phương pháp Clauset

Hồi quy tuyến tính trên đồ thị log-log (cách làm cũ) bị lệch và R² cao không chứng minh
power-law (Clauset, Shalizi & Newman 2009). Quy trình đúng:
  1. Chọn xmin bằng cách cực tiểu khoảng cách KS; ước lượng α bằng MLE trên phần đuôi x >= xmin.
  2. Goodness-of-fit: bootstrap bán tham số → p > 0.1 thì power-law là giả thuyết chấp nhận được.
  3. So sánh với phân phối thay thế (lognormal, exponential) bằng likelihood ratio (Vuong).

Áp dụng cho 2 biến: revenue (USD 2001) và hệ số thu hồi revenue/budget.
Ý nghĩa của α (mật độ p(x) ~ x^-α): α < 3 → phương sai vô hạn về lý thuyết; α < 2 → trung bình vô hạn.
"""
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats

from config import COLORS, apply_style, money_tick, record_findings, save_fig
from data_loader import load_main
from stats_utils import compare_tail_models, fit_powerlaw, powerlaw_gof_pvalue

N_BOOT = 1000


# Ước lượng luật lũy thừa, tính p-value bootstrap GoF, so sánh với log-normal/exponential và in tóm tắt.
def analyse(x, name):
    fit = fit_powerlaw(x)
    fit["gof_p"] = powerlaw_gof_pvalue(x, fit, n_boot=N_BOOT)
    fit.update(compare_tail_models(x, fit))
    lr_ln, lr_ex = fit["pl_vs_lognormal"], fit["pl_vs_exponential"]
    print(f"  {name}: α = {fit['alpha']:.2f} ± {fit['alpha_se']:.2f}, xmin = {fit['xmin']:,.3g}, "
          f"tail n = {fit['n_tail']} ({fit['tail_share']:.1%}), GoF p = {fit['gof_p']:.3f}")
    print(f"     LR vs lognormal R = {lr_ln['R']:.2f} (p = {lr_ln['p']:.3f}) | "
          f"vs exponential R = {lr_ex['R']:.2f} (p = {lr_ex['p']:.3f})")
    return fit


# Diễn giải kết luận kiểm định độ phù hợp luật lũy thừa và kết quả so sánh Vuong thành chuỗi tiếng Việt.
def verdict(fit):
    plausible = "power-law CHẤP NHẬN được" if fit["gof_p"] > 0.1 else "power-law BỊ BÁC BỎ"
    ln = fit["pl_vs_lognormal"]
    vs_ln = ("không phân biệt được với lognormal" if ln["p"] >= 0.1
             else "lognormal tốt hơn" if ln["R"] < 0 else "power-law tốt hơn lognormal")
    ex = fit["pl_vs_exponential"]
    vs_ex = ("tốt hơn exponential" if ex["R"] > 0 and ex["p"] < 0.1 else "chưa phân biệt với exponential")
    return f"{plausible} (GoF p = {fit['gof_p']:.2f}); {vs_ln}; {vs_ex}"


# Vẽ đồ thị log-log CCDF thực nghiệm đối chiếu với đường khớp luật lũy thừa và log-normal cắt cụt tại xmin.
def ccdf_panel(ax, x, fit, unit_scale, xlabel, title):
    xs = np.sort(x)
    ccdf = 1 - np.arange(len(xs)) / len(xs)
    ax.loglog(xs / unit_scale, ccdf, "o", markersize=3, alpha=0.35, color=COLORS["navy"], label="Dữ liệu (CCDF)")
    p_tail = fit["tail_share"]
    grid = np.logspace(np.log10(fit["xmin"]), np.log10(xs.max()), 200)
    ax.loglog(grid / unit_scale, p_tail * (grid / fit["xmin"]) ** (1 - fit["alpha"]), color=COLORS["red"], lw=2.5,
              label=f"Power-law: α = {fit['alpha']:.2f} ± {fit['alpha_se']:.2f}")
    mu, sigma = fit["lognormal_mu"], fit["lognormal_sigma"]
    sf_min = stats.norm.sf((np.log(fit["xmin"]) - mu) / sigma)
    ax.loglog(grid / unit_scale, p_tail * stats.norm.sf((np.log(grid) - mu) / sigma) / sf_min,
              color=COLORS["gold"], lw=2.5, ls="--", label="Lognormal (cắt tại xmin)")
    ax.axvline(fit["xmin"] / unit_scale, color=COLORS["gray"], ls=":", lw=1.5)
    ax.annotate(f"xmin = {money_tick(fit['xmin'] / unit_scale)}\nđuôi = {fit['n_tail']} phim ({p_tail:.0%})",
                xy=(fit["xmin"] / unit_scale, 0.02), xytext=(-8, 0), textcoords="offset points", ha="right",
                fontsize=10, color=COLORS["gray"])
    ax.set_xlabel(xlabel)
    ax.set_ylabel("P(X ≥ x)")
    ax.set_title(title, fontsize=13)
    ax.legend(fontsize=10, loc="lower left")


# Chạy kiểm định Clauset cho doanh thu và hệ số thu hồi, mô phỏng độ bất ổn của trung bình ROI, vẽ biểu đồ và lưu JSON.
def main():
    apply_style()
    fin = load_main()
    revenue = fin["revenue_real"].values
    multiple = np.exp(fin["log_multiple"].values)
    print(f"n = {len(fin):,} phim, bootstrap = {N_BOOT}\n")

    fit_rev = analyse(revenue, "Revenue (USD 2001)")
    fit_mul = analyse(multiple, "Revenue / Budget")

    # Biểu đồ 25: 3 panel phân phối
    fig, axes = plt.subplots(1, 3, figsize=(21, 6.5))
    lr = np.log10(revenue)
    axes[0].hist(lr, bins=50, density=True, color=COLORS["navy"], alpha=0.75, edgecolor="white", linewidth=0.5)
    grid = np.linspace(lr.min(), lr.max(), 300)
    axes[0].plot(grid, stats.norm.pdf(grid, lr.mean(), lr.std()), color=COLORS["gold"], lw=2.5,
                 label="Chuẩn trên thang log (= lognormal)")
    ticks = np.arange(3, 10)
    axes[0].set_xticks(ticks)
    axes[0].set_xticklabels(["$1K", "$10K", "$100K", "$1M", "$10M", "$100M", "$1B"])
    axes[0].set_xlabel("Revenue (USD giá 2001, thang log)")
    axes[0].set_ylabel("Mật độ")
    axes[0].set_title(f"Thân phân phối ~ lognormal, nhưng lệch trái (skew = {stats.skew(lr):.2f}):\n"
                      "thảm họa phòng vé nhiều hơn lognormal dự đoán", fontsize=13)
    axes[0].legend(fontsize=10, loc="upper left")

    ccdf_panel(axes[1], revenue, fit_rev, 1e6, "Revenue (triệu USD giá 2001)",
               f"Revenue: α = {fit_rev['alpha']:.2f} > 3 → phương sai hữu hạn\n{verdict(fit_rev).split(';')[0]}")
    ccdf_panel(axes[2], multiple, fit_mul, 1, "Revenue / Budget (lần)",
               f"Revenue/Budget: α = {fit_mul['alpha']:.2f} < 3 → phương sai VÔ HẠN\n"
               f"{verdict(fit_mul).split(';')[0]}")
    fig.suptitle("Box Office Power-Law (Clauset 2009): đuôi dày ở hệ số thu hồi vốn, "
                 "power-law và lognormal không tách được bằng LR", fontsize=15, y=1.03)
    save_fig(fig, "11_powerlaw_ccdf.png")

    # Biểu đồ 26: trung bình không hội tụ, trung vị ổn định
    rng = np.random.default_rng(11)
    sizes = np.unique(np.logspace(1, np.log10(len(multiple)), 60).astype(int))
    roi = multiple - 1
    paths_mean, paths_med = [], []
    for _ in range(300):
        perm = rng.permutation(roi)
        paths_mean.append([perm[:k].mean() for k in sizes])
        paths_med.append([np.median(perm[:k]) for k in sizes])
    fig, ax = plt.subplots(figsize=(12, 6.5))
    for paths, color, name, final in ((np.array(paths_mean), COLORS["gold"], "ROI trung bình", roi.mean()),
                                      (np.array(paths_med), COLORS["navy"], "ROI trung vị", np.median(roi))):
        lo, hi = np.percentile(paths, [5, 95], axis=0)
        ax.fill_between(sizes, lo, hi, color=color, alpha=0.25)
        ax.plot(sizes, np.median(paths, axis=0), color=color, lw=2.5,
                label=f"{name} (giá trị trên toàn bộ: {final:.2f}) — dải 90% của 300 lần lấy mẫu")
    ax.set_xscale("log")
    ax.set_xlabel("Số phim trong mẫu (thang log)")
    ax.set_ylabel("ROI ước lượng")
    ax.set_ylim(-1, 6)
    ax.legend(fontsize=10, loc="upper right")
    width_mean = np.subtract(*np.percentile(np.array(paths_mean)[:, sizes.searchsorted(500)], [95, 5]))
    width_med = np.subtract(*np.percentile(np.array(paths_med)[:, sizes.searchsorted(500)], [95, 5]))
    ax.set_title(f"Vì đuôi dày: với 500 phim, dải dao động của ROI trung bình rộng {width_mean:.2f}, "
                 f"của trung vị chỉ {width_med:.2f}", fontsize=13)
    save_fig(fig, "11_mean_instability.png")

    # Chuẩn hóa các giá trị số lồng trong từ điển kết quả power-law sang kiểu float chuẩn để xuất JSON.
    def clean(f):
        return {k: (v if not isinstance(v, dict) else {kk: float(vv) for kk, vv in v.items()})
                for k, v in f.items()}

    record_findings("11_powerlaw", {
        "method": "Clauset-Shalizi-Newman 2009: KS-min xmin, MLE alpha, semi-parametric bootstrap GoF, Vuong LR",
        "n_boot": N_BOOT,
        "revenue_real": clean(fit_rev), "revenue_real_verdict": verdict(fit_rev),
        "revenue_multiple": clean(fit_mul), "revenue_multiple_verdict": verdict(fit_mul),
        "log10_revenue_skew": stats.skew(lr), "log10_revenue_excess_kurtosis": stats.kurtosis(lr),
        "sample500_band_width_mean_roi": width_mean, "sample500_band_width_median_roi": width_med,
    })
    print(f"\n  Revenue: {verdict(fit_rev)}\n  Multiple: {verdict(fit_mul)}")


if __name__ == "__main__":
    main()
