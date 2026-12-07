# ==============================================================================
# Phân hệ  : P08 — Association Rules (FP-Growth) & Franchise Dynamics
# Tệp      : src/08_association_franchise/visualizations.py
# Phụ trách: Hoàng Ngọc Nam (20235172)
# Mô tả    : Vẽ đồ thị mạng đồng xem tương tác (PyVis HTML) và bộ biểu đồ tĩnh 300 DPI cho benchmark, luật kết hợp, franchise và phim hoạt hình.
# ==============================================================================
"""Hình của P08 từ kết quả của một run: đồ thị mạng tương tác (HTML) và các biểu đồ tĩnh (PNG, 300 DPI).

Chạy từ thư mục gốc repo (sau run_all):
    python -m src.08_association_franchise.visualizations                     # dùng run mới nhất
    python -m src.08_association_franchise.visualizations --run p08-20261114T144948Z

Ghi vào <run>/figures/ và chép PNG sang docs/08_p08/figures/ để báo cáo LaTeX dùng.

Đồ thị mạng: node là phim (màu theo franchise, kích thước theo support). Cạnh là luật 1 phim => 1 phim có
Lift > MIN_EDGE_LIFT; mỗi cặp phim chỉ vẽ một cạnh (chiều có Confidence cao hơn), độ dày theo Lift.
"""
import argparse
import json
import shutil

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from pyvis.network import Network  # noqa: E402

from .animated_trends import overall_ml_avg  # noqa: E402
from .config import (ARTIFACTS_DIR, BENCHMARK_OUT_DIR, DIM_MOVIE_PATH, DOCS_FIGURES_DIR,  # noqa: E402
                     SILVER_FRANCHISE_PATH, TRUSTED_MAPPING_PATH)
from .data_loader import movie_titles  # noqa: E402

NETWORK_HTML = "franchise_network.html"
# Tên 6 hình theo cấu trúc chung của nhóm, cộng 2 hình bổ sung dùng trong chương báo cáo
FIG_BENCHMARK = "01_fpgrowth_vs_apriori_benchmark.png"
FIG_RULES = "02_association_rules_support_conf_lift.png"
FIG_NETWORK = "03_franchise_cowatch_network.png"
FIG_SEQUEL_DECAY = "04_franchise_sequel_decay_trajectories.png"
FIG_FRANCHISE_MATRIX = "05_top20_franchises_efficiency_matrix.png"
FIG_ANIMATED = "06_animated_box_office_dynamics.png"
FIG_TOP_RULES = "07_top_rules_by_lift.png"
FIG_ANIMATED_SEQUELS = "08_animated_sequels.png"
FIG_TRAJECTORIES = "09_franchise_trajectories.png"

DOCS_FIG_DIR = DOCS_FIGURES_DIR
MIN_FILMS = 5          # cùng ngưỡng với franchise.decay_insight (franchise có hơn 5 phim)

# Bảng màu (đã kiểm tra mù màu): xanh = nhóm chính, cam = nhóm so sánh; còn lại là màu trung tính
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, SURFACE, NEUTRAL = "#E5E7EB", "#9CA3AF", "white", "#b8b6ae"


# Thiết lập cấu hình giao diện matplotlib thống nhất toàn nhóm (font DejaVu Sans, nền trắng, lưới nét đứt nhạt).
def setup_style():
    """Cùng style với P03/P06: DejaVu Sans, nền trắng, bỏ khung trên/phải, lưới nét đứt nhạt."""
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10,
        "figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
        "axes.edgecolor": "#9CA3AF", "axes.labelcolor": INK, "axes.titlecolor": INK,
        "axes.titlesize": 11, "axes.titleweight": "bold", "axes.labelsize": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.labelsize": 9, "ytick.labelsize": 9, "xtick.labelcolor": INK, "ytick.labelcolor": INK,
        "grid.color": "#E5E7EB", "grid.linestyle": "--", "grid.linewidth": 0.6,
        "legend.frameon": False, "legend.fontsize": 9,
    })


# Định dạng số thực theo chuẩn tiếng Việt với dấu phẩy thập phân và ký tự dấu trừ chuẩn (−).
def vn(x, digits=2):
    """Số kiểu Việt Nam: dấu phẩy thập phân, dấu trừ thật."""
    return f"{x:.{digits}f}".replace(".", ",").replace("-", "−")


# Rút gọn chuỗi vượt quá n ký tự bằng cách cắt cuối và thêm dấu ba chấm (…).
def short(text, n=34):
    return text if len(text) <= n else text[: n - 1] + "…"


# Lưu biểu đồ matplotlib ra PNG 300 DPI trong thư mục figures của run và sao chép sang docs/08_p08/figures/.
def save(fig, run_dir, name):
    out = run_dir / "figures" / name
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    DOCS_FIG_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out, DOCS_FIG_DIR / name)
    return out


# ---------------------------------------------------------------------------
# Đồ thị mạng tương tác (pyvis)
# ---------------------------------------------------------------------------

MIN_EDGE_LIFT = 2.0
MAX_EDGES = 300    # nhiều hơn thì trang rất chậm
OTHER_COLOR = "#B0B7C3"
SAME_FRANCHISE_EDGE = "#D62728"
PALETTE = ["#1F77B4", "#FF7F0E", "#2CA02C", "#9467BD", "#8C564B", "#E377C2", "#17BECF", "#BCBD22",
           "#393B79", "#AD494A", "#637939", "#8C6D31", "#7B4173", "#3182BD", "#E6550D", "#31A354",
           "#756BB1", "#636363", "#FD8D3C", "#74C476"]


# Tìm thư mục run P08 mới nhất có chứa manifest.json trong artifacts/.
def latest_run():
    runs = sorted(p for p in ARTIFACTS_DIR.glob("p08-*") if (p / "manifest.json").exists())
    if not runs:
        raise SystemExit(f"Chưa có run nào trong {ARTIFACTS_DIR}; chạy run_all trước.")
    return runs[-1]


# Lọc tối đa max_edges luật 1-1 có Lift > min_lift, khử trùng hai chiều bằng chiều có Confidence cao hơn.
def pick_edges(run_dir, min_lift=MIN_EDGE_LIFT, max_edges=MAX_EDGES):
    """Các cạnh mạnh nhất: luật 1 => 1 có Lift > min_lift, mỗi cặp phim một cạnh."""
    rules = pd.read_parquet(run_dir / "rules_for_recsys.parquet")
    rules = rules[rules["lift"] > min_lift].copy()
    # Hai chiều A=>B và B=>A có cùng Lift; giữ chiều có Confidence cao hơn
    rules["pair"] = rules.apply(lambda r: tuple(sorted((r["antecedent_key"], r["consequent_key"]))), axis=1)
    rules = rules.sort_values("confidence", ascending=False).drop_duplicates("pair")
    return rules.sort_values("lift", ascending=False).head(max_edges).reset_index(drop=True)


# Gom siêu dữ liệu cho từng nút phim gồm tiêu đề, năm phát hành, support đơn lẻ và franchise tin cậy P02.
def node_info(run_dir, movie_keys):
    """Tên phim, support (tập 1 phim) và franchise (nếu nằm trong mapping tin cậy P02) của từng node."""
    con = duckdb.connect()
    keys = pd.DataFrame({"movie_key": sorted(movie_keys)})
    con.register("keys", keys)
    info = con.execute("""
        SELECT k.movie_key, m.title, m.release_year FROM keys k
        LEFT JOIN read_parquet(?) m USING (movie_key)""", [str(DIM_MOVIE_PATH)]).df()

    itemsets = pd.read_parquet(run_dir / "frequent_itemsets.parquet")
    single = itemsets[itemsets["length"] == 1].copy()
    single["movie_key"] = single["itemset_keys"].apply(lambda k: int(k[0]))
    info = info.merge(single[["movie_key", "support"]], on="movie_key", how="left")

    if TRUSTED_MAPPING_PATH.exists():
        # Một phim có thể thuộc nhiều franchise: tô màu theo franchise hạng cao nhất, tooltip ghi đủ
        trusted = pd.read_parquet(TRUSTED_MAPPING_PATH)[["movie_key", "franchise_name"]]
        rank = pd.read_parquet(SILVER_FRANCHISE_PATH)[["franchise_name", "franchise_rank"]]
        trusted = (trusted.merge(rank, on="franchise_name", how="left")
                          .sort_values(["movie_key", "franchise_rank"])
                          .groupby("movie_key", as_index=False)
                          .agg(franchise_name=("franchise_name", "first"),
                               franchise_all=("franchise_name", " / ".join)))
        info = info.merge(trusted, on="movie_key", how="left")
    else:
        info["franchise_name"] = None
        info["franchise_all"] = None
    return info


# Gán bảng màu cố định cho 20 franchise theo thứ tự franchise_rank để màu sắc ổn định giữa các lần vẽ.
def franchise_colors():
    """Mỗi franchise một màu cố định (theo thứ tự hạng) để đồ thị lần nào cũng giống nhau."""
    names = pd.read_parquet(SILVER_FRANCHISE_PATH).sort_values("franchise_rank")["franchise_name"].tolist()
    return {name: PALETTE[i % len(PALETTE)] for i, name in enumerate(names)}


# Dựng đối tượng đồ thị mạng tương tác PyVis với nút phim (màu theo franchise, cỡ theo support) và cạnh luật đồng xem.
def build_network(run_dir, min_lift=MIN_EDGE_LIFT, max_edges=MAX_EDGES):
    edges = pick_edges(run_dir, min_lift, max_edges)
    keys = set(edges["antecedent_key"]) | set(edges["consequent_key"])
    info = node_info(run_dir, keys).set_index("movie_key")
    colors = franchise_colors()

    net = Network(height="820px", width="100%", directed=True, bgcolor="#FFFFFF", font_color="#222222",
                  cdn_resources="in_line")
    net.barnes_hut(gravity=-6000, spring_length=140)
    for key in sorted(keys):
        row = info.loc[key]
        title = row["title"] if pd.notna(row["title"]) else str(key)
        year = f" ({int(row['release_year'])})" if pd.notna(row["release_year"]) else ""
        franchise = row["franchise_name"] if pd.notna(row["franchise_name"]) else "không thuộc mapping franchise"
        franchise_all = row["franchise_all"] if pd.notna(row["franchise_all"]) else franchise
        support = row["support"] if pd.notna(row["support"]) else 0
        net.add_node(int(key), label=title, color=colors.get(franchise, OTHER_COLOR),
                     size=8 + 40 * support,
                     title=f"{title}{year}<br>movie_key: {key}<br>franchise: {franchise_all}<br>support: {support:.1%}")
    for _, e in edges.iterrows():
        same = bool(e.get("same_franchise", False))
        net.add_edge(int(e["antecedent_key"]), int(e["consequent_key"]), value=float(e["lift"]),
                     color=SAME_FRANCHISE_EDGE if same else "#9AA3B2",
                     title=f"Lift {e['lift']:.2f} · Confidence {e['confidence']:.1%} · Support {e['support']:.1%}")
    return net, edges, info


# Xuất đồ thị mạng đồng xem tương tác ra tệp HTML UTF-8 và trả về thống kê số nút, tổng số cạnh, số cạnh nội bộ.
def write_network_html(run_dir, min_lift=MIN_EDGE_LIFT, max_edges=MAX_EDGES):
    """Ghi <run>/figures/franchise_network.html; trả về (đường dẫn, số phim, số cạnh, số cạnh cùng franchise)."""
    net, edges, info = build_network(run_dir, min_lift, max_edges)
    out = run_dir / "figures" / NETWORK_HTML
    out.parent.mkdir(exist_ok=True)
    # Tự ghi UTF-8: net.write_html dùng mã hóa mặc định của Windows (cp1252) và lỗi với tên phim có dấu
    out.write_text(net.generate_html(), encoding="utf-8")
    n_same = int(edges.get("same_franchise", pd.Series(dtype=bool)).fillna(False).sum())
    return out, len(info), len(edges), n_same


# ---------------------------------------------------------------------------
# Luật kết hợp, benchmark, đồ thị mạng
# ---------------------------------------------------------------------------

# Tra cứu cột collection_id của TMDB trong dim_movie tương ứng với danh sách movie_keys.
def tmdb_collections(movie_keys):
    """collection_id của TMDB (trong dim_movie) cho từng movie_key; NaN nếu phim không thuộc collection nào."""
    dim = pd.read_parquet(DIM_MOVIE_PATH, columns=["movie_key", "collection_id"]).set_index("movie_key")
    return dim["collection_id"].reindex(list(movie_keys))


# Kiểm tra từng cặp phim (a_keys, b_keys) có thuộc cùng một collection TMDB hay không.
def same_collection(a_keys, b_keys):
    """True khi hai phim cùng một collection của TMDB (cùng loạt phim); phim không có collection -> False."""
    a = tmdb_collections(a_keys).to_numpy()
    b = tmdb_collections(b_keys).to_numpy()
    return np.array([pd.notna(x) and pd.notna(y) and x == y for x, y in zip(a, b)], dtype=bool)


# Rút gọn tiêu đề phim dài (ví dụ rút gọn cụm "Harry Potter and the") để hiển thị gọn trên trục biểu đồ.
def short_title(title, n=40):
    """Rút gọn tên phim cho nhãn: 'Harry Potter and the X (năm)' -> 'Harry Potter: X (năm)'."""
    title = title.replace("Harry Potter and the ", "Harry Potter: ")
    return short(title, n)


# Vẽ biểu đồ cột ngang top cặp phim 1-1 có Lift cao nhất, phân màu theo cùng loạt phim hay khác loạt phim TMDB.
def plot_top_rules(run_dir, top=12):
    """Các cặp phim có Lift cao nhất (mỗi cặp một thanh, giữ chiều có Confidence cao hơn).

    Màu theo collection của TMDB (cùng loạt phim hay không), không theo danh sách ghép của P02: danh sách ghép
    bỏ sót nhiều phim (ví dụ không ghép được phim Harry Potter nào) nên tô theo nó sẽ báo thiếu."""
    rules = pd.read_parquet(run_dir / "rules_for_recsys.parquet")
    rules["pair"] = rules.apply(lambda r: tuple(sorted((r["antecedent_key"], r["consequent_key"]))), axis=1)
    rules = (rules.sort_values("confidence", ascending=False).drop_duplicates("pair")
                  .sort_values("lift", ascending=False).head(top).iloc[::-1])
    name = movie_titles(list(rules["antecedent_key"]) + list(rules["consequent_key"]))
    labels = [f"{short_title(name[a])}  →  {short_title(name[b])}" for a, b in zip(rules["antecedent_key"],
                                                                                   rules["consequent_key"])]
    same = same_collection(rules["antecedent_key"], rules["consequent_key"])

    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    ax.barh(labels, rules["lift"], color=np.where(same, BLUE, MUTED), height=0.62)
    for y, v in enumerate(rules["lift"]):
        ax.text(v + 0.08, y, vn(v), va="center", fontsize=8, color=INK2)
    ax.set_xlabel("Lift")
    ax.set_xlim(0, rules["lift"].max() * 1.12)
    ax.grid(axis="x")
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0)
    ax.set_title(f"{top} cặp phim có Lift cao nhất (luật 1 phim → 1 phim)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=MUTED)]
    ax.legend(handles, [f"Cùng loạt phim ({int(same.sum())} cặp)", f"Khác loạt phim ({int((~same).sum())} cặp)"],
              loc="upper center", bbox_to_anchor=(0.3, -0.1), ncol=2)
    return save(fig, run_dir, FIG_TOP_RULES)


# Vẽ biểu đồ cột ngang so sánh thời gian chạy trung vị giữa FP-Growth và Apriori trên ma trận thưa và đặc.
def plot_benchmark(run_dir):
    bench = pd.read_csv(BENCHMARK_OUT_DIR / "benchmark.csv", encoding="utf-8-sig")
    bench[["algo", "input"]] = bench["cấu hình"].str.split(" / ", expand=True)
    meta = json.loads((BENCHMARK_OUT_DIR / "benchmark.json").read_text(encoding="utf-8"))
    inputs = [("thưa", "Ma trận thưa"), ("đặc", "Ma trận đặc")]

    fig, ax = plt.subplots(figsize=(6.2, 2.4))
    height = 0.36
    for i, (algo, color) in enumerate((("FP-Growth", BLUE), ("Apriori", ORANGE))):
        vals = [bench.loc[(bench["algo"] == algo) & (bench["input"] == key), "trung vị (giây)"].iloc[0]
                for key, _ in inputs]
        ys = np.arange(len(inputs)) + (i - 0.5) * (height + 0.04)
        ax.barh(ys, vals, height=height, color=color, label=algo)
        for y, v in zip(ys, vals):
            ax.text(v + 0.8, y, f"{vn(v)} s", va="center", fontsize=8, color=INK2)
    ax.set_yticks(range(len(inputs)), [label for _, label in inputs])
    ax.invert_yaxis()
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Thời gian (giây, trung vị của 3 lần đo)")
    ax.grid(axis="x")
    ax.set_axisbelow(True)
    n_tx = f"{meta['n_transactions']:,}".replace(",", ".")
    ax.set_title(f"FP-Growth và Apriori (min_support = {vn(meta['min_support'])}, {n_tx} giao dịch)")
    ax.set_xlim(0, bench["trung vị (giây)"].max() * 1.15)
    ax.legend(loc="upper right")
    return save(fig, run_dir, "p08_benchmark.png")


# Vẽ biểu đồ đường thang log so sánh thời gian khai phá và bước dựng cây theo các mức min_support.
def plot_benchmark_grid(run_dir):
    """Thời gian theo min_support (thang log): thuật toán theo màu, thưa/đặc theo kiểu nét."""
    grid = pd.read_csv(BENCHMARK_OUT_DIR / "benchmark_grid.csv", encoding="utf-8-sig")
    meta = json.loads((BENCHMARK_OUT_DIR / "benchmark_grid.json").read_text(encoding="utf-8"))
    series = [  # (cấu hình trong CSV, nhãn, màu, kiểu nét, marker)
        ("FP-Growth / thưa", "FP-Growth, ma trận thưa", BLUE, "-", "o"),
        ("FP-Growth / đặc", "FP-Growth, ma trận đặc", BLUE, "--", "o"),
        ("FP-Growth / thưa: riêng bước dựng cây", "FP-Growth: riêng bước dựng cây", BLUE, ":", "s"),
        ("Apriori / thưa", "Apriori, ma trận thưa", ORANGE, "-", "o"),
        ("Apriori / đặc", "Apriori, ma trận đặc", ORANGE, "--", "o"),
        ("FP-Tree tự cài: dựng cây", "FP-Tree tự cài của P08: dựng cây", AQUA, "-", "^"),
    ]
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    for config, label, color, style, marker in series:
        sub = grid[grid["cấu hình"] == config].sort_values("min_support")
        ax.plot(sub["min_support"], sub["trung vị (giây)"], color=color, ls=style, lw=2, marker=marker, ms=6,
                label=label)
    supports = sorted(grid["min_support"].unique())
    n_sets = grid[grid["cấu hình"] == "FP-Growth / thưa"].set_index("min_support")["số tập phổ biến"]
    count = lambda n: f"{int(n):,}".replace(",", ".")    # 1.234 kiểu Việt Nam
    digits = lambda s: 2 if round(s, 2) == s else 3      # 0,20 và 0,075
    ax.set_xticks(supports, [f"{vn(s, digits(s))}\n({count(n_sets[s])} tập)" for s in supports])
    ax.invert_xaxis()                        # support giảm dần sang phải = bài toán nặng dần
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: vn(v, 0 if v >= 1 else 1)))
    ax.set_xlabel("min_support (số tập phổ biến tìm được)")
    ax.set_ylabel("Thời gian (giây, thang log)")
    ax.grid(True, which="major")
    ax.set_axisbelow(True)
    n_tx = f"{meta['n_transactions']:,}".replace(",", ".")
    ax.set_title(f"Thời gian khai phá theo support ({n_tx} giao dịch, tập tối đa {meta['max_len']} phim)")
    ax.legend(loc="center left", bbox_to_anchor=(1.01, 0.5))
    return save(fig, run_dir, FIG_BENCHMARK)


# Vẽ bản tĩnh rút gọn của đồ thị mạng đồng xem bằng NetworkX (bố cục Kamada-Kawai) cho báo cáo in ấn.
def plot_network(run_dir, max_edges=90, n_labels=4):
    """Bản tĩnh, rút gọn của đồ thị mạng: chỉ các cạnh Lift cao nhất để in được.

    Bản đầy đủ, tương tác: figures/franchise_network.html (write_network_html).
    """
    edges = pick_edges(run_dir, max_edges=max_edges)
    keys = set(edges["antecedent_key"]) | set(edges["consequent_key"])
    info = node_info(run_dir, keys).set_index("movie_key")
    graph = nx.Graph()
    for e in edges.itertuples():
        graph.add_edge(int(e.antecedent_key), int(e.consequent_key), lift=e.lift,
                       same=bool(getattr(e, "same_franchise", False)))
    pos = nx.kamada_kawai_layout(graph)

    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    normal = [(u, v) for u, v, d in graph.edges(data=True) if not d["same"]]
    same = [(u, v) for u, v, d in graph.edges(data=True) if d["same"]]
    nx.draw_networkx_edges(graph, pos, edgelist=normal, ax=ax, edge_color=NEUTRAL, width=0.6, alpha=0.7)
    nx.draw_networkx_edges(graph, pos, edgelist=same, ax=ax, edge_color=ORANGE, width=1.6)
    nodes = list(graph.nodes)
    in_map = [pd.notna(info.loc[n, "franchise_name"]) for n in nodes]
    sizes = [20 + 900 * (info.loc[n, "support"] if pd.notna(info.loc[n, "support"]) else 0) for n in nodes]
    nx.draw_networkx_nodes(graph, pos, nodelist=nodes, ax=ax, node_size=sizes,
                           node_color=[BLUE if m else NEUTRAL for m in in_map],
                           edgecolors=SURFACE, linewidths=0.8)
    top = sorted(graph.degree, key=lambda d: -d[1])[:n_labels]
    for i, (node, _) in enumerate(top):
        x, y = pos[node]
        ax.annotate(short(str(info.loc[node, "title"]), 26), (x, y), xytext=(0, 8 if i % 2 == 0 else -14),
                    textcoords="offset points",
                    ha="center", fontsize=7, color=INK,
                    bbox=dict(boxstyle="round,pad=0.15", fc=SURFACE, ec="none", alpha=0.85))
    ax.set_axis_off()
    ax.set_title(f"Đồ thị đồng xem rút gọn: {graph.number_of_edges()} cạnh có Lift cao nhất, "
                 f"{graph.number_of_nodes()} phim")
    handles = [plt.Line2D([], [], marker="o", ls="", color=BLUE, ms=7),
               plt.Line2D([], [], marker="o", ls="", color=NEUTRAL, ms=7),
               plt.Line2D([], [], color=ORANGE, lw=1.6)]
    ax.legend(handles, ["Phim có trong mapping franchise P02", "Phim khác", "Cạnh nối hai phim cùng franchise"],
              loc="lower left")
    return save(fig, run_dir, FIG_NETWORK)


# ---------------------------------------------------------------------------
# Franchise
# ---------------------------------------------------------------------------

# Vẽ biểu đồ phân bố tốc độ thay đổi doanh thu thực mỗi phần (Sequel Decay) của từng franchise kèm KTC 95% bootstrap.
def plot_sequel_decay(run_dir):
    """Mức thay đổi doanh thu thực mỗi phần (từ hệ số góc log) của từng franchise."""
    fm = pd.read_parquet(run_dir / "franchise_metrics.parquet")
    fm = fm[fm["sequel_decay_slope_log_real"].notna()].copy()
    fm["pct"] = (np.exp(fm["sequel_decay_slope_log_real"]) - 1) * 100
    fm = fm.sort_values("pct")
    used = fm["n_films_used"] > MIN_FILMS
    summary = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))["summary"]["franchise"]
    ins = summary["insight_2_slope_log_real"]
    mean, lo, hi = ((np.exp(ins[k]) - 1) * 100 for k in ("mean", "ci_low", "ci_high"))

    fig, ax = plt.subplots(figsize=(6.6, 5.0))
    ys = np.arange(len(fm))
    ax.axvspan(lo, hi, color=BLUE, alpha=0.12, lw=0)
    ax.axvline(mean, color=BLUE, lw=1, ls="--")
    ax.axvline(0, color=AXIS, lw=1)
    ax.scatter(fm.loc[used, "pct"], ys[used.to_numpy()], s=40, color=BLUE, zorder=3,
               edgecolors=SURFACE, linewidths=1, label=f"Có hơn {MIN_FILMS} phim (tính vào trung bình)")
    ax.scatter(fm.loc[~used, "pct"], ys[~used.to_numpy()], s=40, facecolors=SURFACE, edgecolors=MUTED,
               linewidths=1.4, zorder=3, label=f"Từ {MIN_FILMS} phim trở xuống (không tính)")
    ax.set_yticks(ys, [f"{n} ({k} phim)" for n, k in zip(fm["franchise_name"], fm["n_films_used"])])
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x")
    ax.set_axisbelow(True)
    ax.set_xlabel("Thay đổi doanh thu thực trung bình mỗi phần (%, USD 2024)")
    ax.text(0.02, 0.62,
            f"Đường đứt: trung bình\n{ins['n_franchise']} franchise = {vn(mean, 1)}%/phần\n"
            f"Vùng tô: KTC 95% bootstrap\n[{vn(lo, 1)}%; {vn(hi, 1)}%]",
            transform=ax.transAxes, fontsize=8, color=INK2, va="top")
    ax.set_title("Sequel Decay theo franchise (hệ số góc log doanh thu thực)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.12), ncol=2)
    return save(fig, run_dir, FIG_SEQUEL_DECAY)


# Chuẩn bị dữ liệu quỹ đạo doanh thu thực (% so với phần đỉnh cao) cho các franchise có nhiều hơn min_films phim.
def trajectory_panels(movies, metrics, min_films=MIN_FILMS):
    """Doanh thu thực từng phần, tính theo % so với phần cao nhất, của các franchise có hơn `min_films` phim.

    Chỉ dùng phim đã chiếu xong và có doanh thu, đúng các phim dùng để tính Sequel Decay.
    Trả về list (tên, mảng %, thay đổi % mỗi phần), xếp từ tăng nhiều nhất đến giảm nhiều nhất.
    """
    usable = movies[movies["is_final"] & movies["worldwide_gross_usd"].notna()
                    & movies["worldwide_gross_real_usd"].notna()]
    chosen = metrics[metrics["n_films_used"] > min_films].sort_values("sequel_decay_slope_log_real", ascending=False)
    panels = []
    for _, r in chosen.iterrows():
        g = usable[usable["franchise_name"] == r["franchise_name"]].sort_values("installment_order")
        real = g["worldwide_gross_real_usd"].to_numpy(float)
        if len(real) != r["n_films_used"]:
            raise ValueError(f"{r['franchise_name']}: {len(real)} phim, franchise_metrics ghi {r['n_films_used']}")
        panels.append((r["franchise_name"], 100 * real / real.max(),
                       100 * (np.exp(r["sequel_decay_slope_log_real"]) - 1)))
    return panels


# Vẽ lưới tiểu đồ thị quỹ đạo doanh thu thực qua từng phần phim của các franchise lớn, đánh dấu phần đạt đỉnh.
def plot_trajectories(run_dir):
    """Mỗi franchise một ô nhỏ: quỹ đạo doanh thu thực qua các phần, chấm cam là phần cao nhất."""
    panels = trajectory_panels(pd.read_parquet(run_dir / "franchise_movie_metrics.parquet"),
                               pd.read_parquet(run_dir / "franchise_metrics.parquet"))
    short_names = {"Marvel Cinematic Universe": "Marvel (MCU)", "DC Extended Universe": "DC (DCEU)"}
    n_cols = 5
    n_rows = -(-len(panels) // n_cols)
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(9.2, 1.62 * n_rows), sharey=True, squeeze=False)
    for ax, (name, pct, change) in zip(axes.flat, panels):
        parts = np.arange(1, len(pct) + 1)
        ax.plot(parts, pct, color=BLUE, lw=1.6, zorder=2)
        ax.plot(parts[pct.argmax()], 100, "o", ms=6, color=ORANGE, mec=SURFACE, mew=1, zorder=3)
        label = "0" if round(change) == 0 else f"{change:+.0f}".replace("-", "−")
        ax.set_title(short_names.get(name, name), fontsize=8.5, pad=12)
        ax.text(0.5, 1.02, f"{label}%/phần", transform=ax.transAxes, ha="center", va="bottom", fontsize=7.5,
                color=INK2)
        ax.set_ylim(0, 112)
        ax.set_yticks([0, 50, 100])
        ax.set_xticks([1, len(pct)] if len(pct) < 12 else [1, len(pct) // 2, len(pct)])
        ax.tick_params(labelsize=7.5)
        ax.grid(True, axis="y")
    for ax in axes.flat[len(panels):]:
        ax.set_visible(False)
    fig.supxlabel("Phần phim (theo thứ tự ra mắt)", fontsize=9)
    fig.supylabel("Doanh thu thực (% so với phần cao nhất)", fontsize=9)
    fig.tight_layout(h_pad=0.8, w_pad=0.6)
    return save(fig, run_dir, FIG_TRAJECTORIES)


# ---------------------------------------------------------------------------
# Phim hoạt hình
# ---------------------------------------------------------------------------

# Vẽ biểu đồ phân tán doanh thu toàn cầu (thang log) và điểm MovieLens của top 50 phim hoạt hình, phân biệt franchise và độc lập.
def plot_animated_scatter(run_dir, n_label=4):
    trends = pd.read_parquet(run_dir / "animated_trends.parquet")
    rated = trends[trends["ml_avg_rating"].notna()].copy()
    rated["gross_b"] = rated["worldwide_gross_usd"] / 1e9
    r = np.corrcoef(np.log(rated["gross_b"]), rated["ml_avg_rating"])[0, 1]
    base = overall_ml_avg()

    fig, ax = plt.subplots(figsize=(6.6, 4.4))
    ax.axhline(base, color=MUTED, lw=1, ls="--")
    ax.text(0.99, base - 0.02, f"TB toàn MovieLens: {vn(base)}", ha="right", va="top", fontsize=8, color=INK2,
            transform=ax.get_yaxis_transform())
    for flag, color, label in ((True, BLUE, "Thuộc franchise/collection"), (False, ORANGE, "Phim độc lập")):
        sub = rated[rated["is_franchise"] == flag]
        ax.scatter(sub["gross_b"], sub["ml_avg_rating"], s=42, color=color, edgecolors=SURFACE,
                   linewidths=1, zorder=3, label=f"{label} ({len(sub)})")
    extremes = pd.concat([rated.nlargest(n_label, "ml_avg_rating"), rated.nsmallest(n_label, "ml_avg_rating")])
    for row in extremes.itertuples():
        ax.annotate(f"{short(row.title, 28)} ({row.release_year})", (row.gross_b, row.ml_avg_rating),
                    xytext=(5, 0), textcoords="offset points", va="center", fontsize=7, color=INK2)
    ax.set_xscale("log")
    ticks = [0.6, 0.8, 1, 1.5, 2, 2.5]
    ax.set_xticks(ticks, [vn(t, 1) for t in ticks])
    ax.minorticks_off()
    ax.set_xlabel("Doanh thu toàn cầu (tỷ USD danh nghĩa, thang log)")
    ax.set_ylabel("Điểm trung bình MovieLens")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: vn(v, 1)))
    ax.grid(True)
    ax.set_axisbelow(True)
    ax.set_title(f"Top 50 phim hoạt hình: doanh thu và điểm khán giả ({len(rated)} phim có rating, "
                 f"r = {vn(r)})")
    ax.legend(loc="upper right")
    return save(fig, run_dir, FIG_ANIMATED)


# Vẽ biểu đồ tạ so sánh điểm MovieLens và doanh thu giữa phần sớm nhất và muộn nhất của các loạt phim hoạt hình top 50.
def plot_animated_sequels(run_dir):
    """Phần sớm nhất và muộn nhất (trong top 50, có rating) của mỗi collection: điểm và doanh thu."""
    con = duckdb.connect()
    df = con.execute("""
        SELECT replace(m.collection_name, ' Collection', '') AS coll, a.title, a.release_year,
               a.worldwide_gross_usd / 1e9 AS gross_b, a.ml_avg_rating
        FROM read_parquet(?) a JOIN read_parquet(?) m USING (movie_key)
        WHERE m.collection_name IS NOT NULL AND a.ml_avg_rating IS NOT NULL
    """, [str(run_dir / "animated_trends.parquet"), str(DIM_MOVIE_PATH)]).df()
    df = df[df.groupby("coll")["title"].transform("size") >= 2].sort_values(["coll", "release_year"])
    first = df.groupby("coll").first()
    last = df.groupby("coll").last()
    order = (last["ml_avg_rating"] - first["ml_avg_rating"]).sort_values().index[::-1]
    first, last = first.loc[order], last.loc[order]
    ys = np.arange(len(order))
    labels = [f"{c} ({first.loc[c, 'release_year']} → {last.loc[c, 'release_year']})" for c in order]

    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.6), sharey=True)
    for ax, col, xlabel in ((axes[0], "ml_avg_rating", "Điểm trung bình MovieLens"),
                            (axes[1], "gross_b", "Doanh thu toàn cầu (tỷ USD danh nghĩa)")):
        ax.hlines(ys, first[col], last[col], color=NEUTRAL, lw=2, zorder=1)
        # Phần sớm hơn là vòng tròn rỗng lớn hơn để vẫn thấy khi hai điểm trùng nhau (Toy Story)
        ax.scatter(first[col], ys, s=70, facecolors=SURFACE, edgecolors=BLUE, linewidths=2, zorder=3,
                   label="Phần sớm hơn")
        ax.scatter(last[col], ys, s=34, color=ORANGE, edgecolors=SURFACE, linewidths=0.8, zorder=4,
                   label="Phần muộn hơn")
        ax.set_xlabel(xlabel)
        ax.grid(axis="x")
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.2))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: vn(v, 1)))
    axes[0].set_yticks(ys, labels)
    axes[0].invert_yaxis()
    fig.suptitle("Điểm giảm ở phần sau nhưng doanh thu thường tăng", fontsize=11, fontweight="bold")
    axes[1].legend(loc="upper center", bbox_to_anchor=(-0.1, -0.18), ncol=2)
    fig.tight_layout()
    return save(fig, run_dir, FIG_ANIMATED_SEQUELS)


# ---------------------------------------------------------------------------
# Hai hình theo cấu trúc chung của nhóm: toàn bộ luật, và 20 franchise
# ---------------------------------------------------------------------------

# Vẽ biểu đồ phân tán toàn bộ luật kết hợp trên mặt phẳng Support–Confidence tô màu theo Lift và khoanh vùng luật nội bộ franchise.
def plot_rules_scatter(run_dir):
    """Toàn bộ luật trên mặt phẳng Support - Confidence, màu theo Lift; khoanh các luật cùng franchise."""
    rules = pd.read_parquet(run_dir / "association_rules.parquet").sort_values("lift")
    same = rules["same_franchise"].fillna(False).astype(bool) if "same_franchise" in rules else None

    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    points = ax.scatter(rules["support"] * 100, rules["confidence"] * 100, c=rules["lift"], cmap="viridis",
                        s=7, alpha=0.6, linewidths=0, rasterized=True)
    if same is not None and same.any():
        intra = rules[same]
        ax.scatter(intra["support"] * 100, intra["confidence"] * 100, s=46, facecolors="none",
                   edgecolors=ORANGE, linewidths=1.4, label=f"Luật cùng franchise ({len(intra)})")
        ax.legend(loc="upper right")
    bar = fig.colorbar(points, ax=ax, pad=0.02)
    bar.set_label("Lift")
    bar.solids.set_alpha(1)
    ax.set_xlabel("Support (% số giao dịch)")
    ax.set_ylabel("Confidence (%)")
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5))
    ax.grid(True)
    ax.set_axisbelow(True)
    n_rules = f"{len(rules):,}".replace(",", ".")
    ax.set_title(f"{n_rules} luật kết hợp: Support, Confidence và Lift")
    return save(fig, run_dir, FIG_RULES)


# Đặt nhãn văn bản cạnh các điểm scatter bằng cách thử 4 hướng trên/dưới/phải/trái để tránh đè điểm và đè nhãn khác.
def label_points(ax, xs, ys, names, sizes, fontsize=6.5):
    """Ghi nhãn cạnh từng điểm; thử lần lượt trên, dưới, phải, trái và lấy vị trí đầu tiên không đè
    điểm nào và không đè nhãn đã đặt. `sizes` là cỡ điểm (tham số s của scatter, đơn vị point^2)."""
    fig = ax.figure
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    px = fig.dpi / 72                                   # 1 point = bao nhiêu pixel
    radius = [np.sqrt(s) / 2 for s in sizes]            # bán kính điểm, đơn vị point
    placed = []
    for x, y, r in zip(xs, ys, radius):                 # nhãn không được đè lên các điểm
        cx, cy = ax.transData.transform((x, y))
        placed.append(matplotlib.transforms.Bbox.from_extents(cx - r * px, cy - r * px, cx + r * px, cy + r * px))
    for x, y, name, r in zip(xs, ys, names, radius):
        gap = r + 2
        offsets = [((0, gap), "center", "bottom"), ((0, -gap), "center", "top"),
                   ((gap, 0), "left", "center"), ((-gap, 0), "right", "center")]
        for offset, ha, va in offsets:
            text = ax.annotate(name, (x, y), xytext=offset, textcoords="offset points", ha=ha, va=va,
                               fontsize=fontsize, color=INK2)
            box = text.get_window_extent(renderer)
            if not any(box.overlaps(other) for other in placed):
                break
            text.remove()
        else:   # cả bốn vị trí đều đè: chấp nhận vị trí phía trên
            text = ax.annotate(name, (x, y), xytext=offsets[0][0], textcoords="offset points", ha="center",
                               va="bottom", fontsize=fontsize, color=INK2)
            box = text.get_window_extent(renderer)
        placed.append(box)


# Vẽ ma trận hiệu quả 20 franchise theo số phim, doanh thu trung bình/phim, tổng doanh thu (cỡ điểm) và dấu Sequel Decay.
def plot_franchise_matrix(run_dir):
    """20 franchise: số phim và doanh thu trung bình mỗi phim; cỡ điểm theo tổng doanh thu,
    màu theo dấu của hệ số góc log doanh thu thực (Sequel Decay)."""
    fm = pd.read_parquet(run_dir / "franchise_metrics.parquet")
    fm["avg_b"] = fm["avg_film_gross_usd"] / 1e9
    slope = fm["sequel_decay_slope_log_real"]
    groups = [(slope < 0, ORANGE, "Doanh thu thực giảm qua các phần"),
              (slope >= 0, BLUE, "Doanh thu thực không giảm"),
              (slope.isna(), NEUTRAL, "Không đủ phim để tính")]

    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    size = 40 + 520 * fm["total_worldwide_gross_usd"] / fm["total_worldwide_gross_usd"].max()
    for mask, color, label in groups:
        if mask.any():
            ax.scatter(fm.loc[mask, "num_films"], fm.loc[mask, "avg_b"], s=size[mask], color=color, alpha=0.85,
                       edgecolors=SURFACE, linewidths=1, zorder=3, label=f"{label} ({int(mask.sum())})")
    ax.set_xscale("log")
    ticks = [3, 5, 10, 20, 40]
    ax.set_xticks(ticks, [str(t) for t in ticks])
    ax.minorticks_off()
    ax.set_xlim(2.6, 60)
    ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.5))
    label_points(ax, fm["num_films"], fm["avg_b"], fm["franchise_name"], size)
    ax.set_xlabel("Số phim của franchise (thang log)")
    ax.set_ylabel("Doanh thu trung bình mỗi phim (tỷ USD danh nghĩa)")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: vn(v, 1)))
    ax.grid(True)
    ax.set_axisbelow(True)
    ax.set_title("20 franchise: số phim, doanh thu mỗi phim và xu hướng qua các phần")
    legend = ax.legend(loc="upper right", title="Cỡ điểm: tổng doanh thu của franchise")
    legend.get_title().set_fontsize(8)
    for handle in legend.legend_handles:
        handle.set_sizes([40])
    return save(fig, run_dir, FIG_FRANCHISE_MATRIX)


# 6 hình theo cấu trúc chung của nhóm (01-06), rồi 2 hình bổ sung của chương báo cáo (07-08)
PLOTS = (plot_benchmark_grid, plot_rules_scatter, plot_network, plot_sequel_decay, plot_franchise_matrix,
         plot_animated_scatter, plot_top_rules, plot_animated_sequels, plot_trajectories)


# Sinh đồng loạt đồ thị mạng HTML và toàn bộ danh sách biểu đồ PNG cho một run_dir cụ thể.
def render_all(run_dir, min_lift=MIN_EDGE_LIFT, max_edges=MAX_EDGES):
    """Ghi đồ thị mạng HTML và mọi hình PNG của một run. Trả về danh sách file đã ghi."""
    setup_style()
    out, n_nodes, n_edges, n_same = write_network_html(run_dir, min_lift, max_edges)
    print(f"  Đã ghi {out.name}: {n_nodes} phim, {n_edges} cạnh (Lift > {min_lift}), {n_same} cạnh cùng franchise",
          flush=True)
    written = [out]
    for plot in PLOTS:
        if plot is plot_benchmark_grid and not (BENCHMARK_OUT_DIR / "benchmark_grid.csv").exists():
            print(f"  [BỎ QUA] {FIG_BENCHMARK}: chưa có benchmark_grid.csv "
                  "(chạy python -m src.08_association_franchise.miner --benchmark-grid)", flush=True)
            continue
        written.append(plot(run_dir))
        print("  Đã ghi", written[-1].name, flush=True)
    return written


# Điểm vào dòng lệnh vẽ lại toàn bộ đồ thị mạng và biểu đồ tĩnh cho run được chọn (hoặc run mới nhất).
def main():
    parser = argparse.ArgumentParser(description="Đồ thị mạng và biểu đồ tĩnh của P08")
    parser.add_argument("--run", help="run_id (mặc định: run mới nhất)")
    parser.add_argument("--max-edges", type=int, default=MAX_EDGES, help="số cạnh tối đa của đồ thị HTML")
    parser.add_argument("--min-lift", type=float, default=MIN_EDGE_LIFT, help="ngưỡng Lift của cạnh")
    args = parser.parse_args()
    run_dir = ARTIFACTS_DIR / args.run if args.run else latest_run()
    print(f"Run: {run_dir.name}")
    render_all(run_dir, args.min_lift, args.max_edges)
    print(f"Đã chép PNG sang {DOCS_FIG_DIR}")


if __name__ == "__main__":
    main()
