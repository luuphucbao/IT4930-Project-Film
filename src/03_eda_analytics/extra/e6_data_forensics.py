# ==============================================================================
# Phân hệ  : P03 — EDA & Box Office Statistical Analytics
# Tệp      : src/03_eda_analytics/extra/e6_data_forensics.py
# Phụ trách: Nguyễn Văn Phú Thái (20235214)
# Mô tả    : Phân tích pháp y dữ liệu gồm kiểm tra hiện tượng làm tròn (heaping), kiểm định
#            định luật Benford (ngưỡng Nigrini) và kiểm toán lỗi ánh xạ thực thể Kaggle-TMDB.
# ==============================================================================
"""
EXTRA 6 — Pháp y dữ liệu: con số nào là "đo", con số nào là "ước"? Ánh xạ nào sai?

1. Làm tròn (heaping): budget là con số hãng công bố/ước tính → dồn vào bội số $1M, $5M.
   Revenue là doanh thu bán vé được đếm → hầu như không tròn.
2. Định luật Benford cho chữ số đầu: dữ liệu đo tự nhiên trải qua nhiều bậc độ lớn thường tuân theo
   P(d) = log10(1 + 1/d). Đánh giá bằng MAD theo ngưỡng Nigrini (chữ số đầu):
   < 0.006 rất phù hợp, 0.006–0.012 chấp nhận được, 0.012–0.015 tạm chấp nhận, > 0.015 không phù hợp.
3. Kiểm toán ánh xạ Kaggle → TMDB của P01 (er_audit.py).
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

from extra_config import COLORS, apply_style, record, save
from data_loader import load_main
from er_audit import title_check

BENFORD = np.log10(1 + 1 / np.arange(1, 10))


# Phân loại mức độ phù hợp với định luật Benford dựa trên độ lệch tuyệt đối trung bình MAD theo ngưỡng Nigrini.
def nigrini(mad):
    return ("rất phù hợp" if mad < 0.006 else "chấp nhận được" if mad < 0.012
            else "tạm chấp nhận" if mad < 0.015 else "không phù hợp")


# Tính phân phối chữ số đầu tiên thực nghiệm, thống kê Chi-square và MAD so với phân phối lý thuyết Benford.
def benford(x):
    d = np.array([int(str(int(v))[0]) for v in x if v >= 1])
    obs = np.bincount(d, minlength=10)[1:] / len(d)
    chi = stats.chisquare(obs * len(d), BENFORD * len(d))
    mad = np.abs(obs - BENFORD).mean()
    return obs, {"chi2": chi.statistic, "p": chi.pvalue, "mad": mad, "verdict": nigrini(mad), "n": len(d)}


# Thực hiện kiểm tra làm tròn budget/revenue, kiểm định Benford và kiểm toán lỗi ánh xạ thực thể, xuất biểu đồ, CSV và JSON.
def main():
    apply_style()
    fin = load_main()
    heaping = {
        col: {f"bội số ${k // 1_000_000}M": float((fin[col] % k == 0).mean()) for k in (1_000_000, 5_000_000, 10_000_000)}
        for col in ("budget", "revenue")}
    obs_b, ben_b = benford(fin["budget"])
    obs_r, ben_r = benford(fin["revenue"])
    audit = title_check(fin)
    sus = audit[audit["er_suspect"]].sort_values("revenue", ascending=False)
    small = fin["budget"] < 1e6
    heap_small = float((fin.loc[small, "budget"] % 100_000 == 0).mean())

    print("Heaping:", {k: {kk: round(vv, 3) for kk, vv in v.items()} for k, v in heaping.items()})
    print(f"Benford budget: MAD {ben_b['mad']:.4f} ({ben_b['verdict']}), revenue: MAD {ben_r['mad']:.4f} "
          f"({ben_r['verdict']})")
    print(f"Ánh xạ nghi sai: {len(sus)} / {len(audit)} ({len(sus) / len(audit):.1%})")

    fig = plt.figure(figsize=(22, 7.5))
    gs = fig.add_gridspec(1, 3, width_ratios=[0.9, 0.9, 1.6])
    ax = fig.add_subplot(gs[0])
    labels = ["bội số $1M", "bội số $5M", "bội số $10M"]
    x = np.arange(3)
    ax.bar(x - 0.2, [heaping["budget"][l] * 100 for l in labels], width=0.38, color=COLORS["gold"], label="Budget")
    ax.bar(x + 0.2, [heaping["revenue"][l] * 100 for l in labels], width=0.38, color=COLORS["navy"], label="Revenue")
    for i, l in enumerate(labels):
        ax.text(i - 0.2, heaping["budget"][l] * 100 + 1.5, f"{heaping['budget'][l]:.0%}", ha="center", fontsize=11)
        ax.text(i + 0.2, heaping["revenue"][l] * 100 + 1.5, f"{heaping['revenue'][l]:.1%}", ha="center", fontsize=11)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("% phim")
    ax.set_ylim(0, 100)
    ax.legend(fontsize=11)
    ax.set_title("Budget là số ƯỚC (tròn triệu), revenue là số ĐẾM", fontsize=13)

    ax = fig.add_subplot(gs[1])
    d = np.arange(1, 10)
    ax.plot(d, BENFORD * 100, color=COLORS["ink"], lw=2, ls="--", marker="o", label="Benford lý thuyết")
    ax.bar(d - 0.2, obs_b * 100, width=0.38, color=COLORS["gold"],
           label=f"Budget (MAD {ben_b['mad']:.3f}: {ben_b['verdict']})")
    ax.bar(d + 0.2, obs_r * 100, width=0.38, color=COLORS["navy"],
           label=f"Revenue (MAD {ben_r['mad']:.3f}: {ben_r['verdict']})")
    ax.set_xticks(d)
    ax.set_xlabel("Chữ số đầu tiên")
    ax.set_ylabel("% phim")
    ax.legend(fontsize=10)
    ax.set_title("Định luật Benford (ngưỡng MAD của Nigrini)", fontsize=13)

    ax = fig.add_subplot(gs[2])
    ax.axis("off")
    top = sus.head(12)
    short = lambda t: t if len(t) <= 30 else t[:29] + "…"
    cell = [[short(r.kaggle_name), short(r.tmdb_title), str(r.year), f"${r.revenue / 1e6:,.0f}M"] for r in top.itertuples()]
    t = ax.table(cellText=cell, colLabels=["Tên trong Kaggle (tài chính)", "Phim TMDB được nối vào", "Năm", "Doanh thu"],
                 loc="center", cellLoc="left", colWidths=[0.39, 0.39, 0.08, 0.14])
    t.auto_set_font_size(False)
    t.set_fontsize(10)
    t.scale(1, 1.7)
    for (r, c), cel in t.get_celld().items():
        cel.set_edgecolor("#E5E7EB")
        if r == 0:
            cel.set_text_props(fontweight="bold", color="white")
            cel.set_facecolor(COLORS["navy"])
    ax.set_title(f"P01 nối nhầm {len(sus)} phim ({len(sus) / len(audit):.1%}) sang tmdb_id của phim khác\n"
                 f"(12 phim doanh thu lớn nhất)", fontsize=13)
    fig.suptitle("Pháp y dữ liệu: độ chính xác của từng cột và lỗi ánh xạ thực thể", fontsize=15, y=1.02)
    save(fig, "e6_data_forensics.png")

    sus.to_csv(__import__("extra_config").EXTRA_OUT / "er_suspects.csv", index=False)
    print("[saved] er_suspects.csv")
    record("e6_forensics", {
        "heaping": heaping, "budget_under_1m_round_100k_share": heap_small,
        "benford_budget": ben_b, "benford_revenue": ben_r,
        "benford_budget_observed": obs_b.round(4).tolist(), "benford_revenue_observed": obs_r.round(4).tolist(),
        "er_suspects": len(sus), "er_suspect_share": len(sus) / len(audit),
        "er_examples": sus.head(12)[["kaggle_name", "tmdb_title", "year", "revenue"]].to_dict("records"),
    })


if __name__ == "__main__":
    main()
