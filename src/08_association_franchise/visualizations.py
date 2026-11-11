"""
Visualizations for Module 08: Co-Watching Mining, Animated Trends & Franchise Dynamics
Produces publication-quality 300 DPI academic figures and interactive Plotly network graph.
"""
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .config import (
    COLORS,
    FIGURES_DIR,
    OUTPUT_FIGURES_DIR,
    OUTPUT_NETWORK_HTML,
    apply_plot_style,
)


def plot_fpgrowth_benchmark(
    benchmark_df: pd.DataFrame,
    output_path: Optional[Path] = None,
) -> Path:
    """
    Figure 1: Runtime and speedup comparison: FP-Growth vs Apriori across support thresholds.
    """
    apply_plot_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

    supports = benchmark_df["min_support"] * 100.0
    x = np.arange(len(supports))
    width = 0.35

    # Left panel: Wall-clock runtime (ms, log scale)
    ax1.bar(x - width / 2, benchmark_df["apriori_time_ms"], width, label="Apriori (Candidate Generation)", color=COLORS["accent_red"], alpha=0.85)
    ax1.bar(x + width / 2, benchmark_df["fpgrowth_time_ms"], width, label="FP-Growth (2-Pass FP-Tree)", color=COLORS["primary"], alpha=0.85)
    ax1.set_yscale("log")
    ax1.set_xlabel("Minimum Support Threshold (%)")
    ax1.set_ylabel("Execution Time (ms, log scale)")
    ax1.set_title("A. Algorithmic Runtime: Apriori vs FP-Growth")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{s:.1f}%" for s in supports])
    ax1.legend(loc="upper right")
    ax1.grid(axis="y", linestyle="--", alpha=0.5)

    # Right panel: Speedup ratio
    bars = ax2.bar(x, benchmark_df["speedup_ratio"], color=COLORS["teal"], width=0.45, alpha=0.9)
    ax2.axhline(10.0, color=COLORS["secondary"], linestyle="--", linewidth=1.5, label="10x Speedup Target")
    ax2.set_xlabel("Minimum Support Threshold (%)")
    ax2.set_ylabel("FP-Growth Speedup Ratio (x faster)")
    ax2.set_title("B. Empirical Speedup of FP-Growth over Apriori")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{s:.1f}%" for s in supports])
    for bar in bars:
        h = bar.get_height()
        ax2.annotate(f"{h:.1f}x", xy=(bar.get_x() + bar.get_width() / 2, h),
                     xytext=(0, 4), textcoords="offset points", ha="center", va="bottom", fontweight="bold")
    ax2.legend(loc="upper left")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)

    plt.tight_layout()
    out = output_path or (FIGURES_DIR / "01_fpgrowth_vs_apriori_benchmark.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()

    # Also save to output figures
    out_alt = OUTPUT_FIGURES_DIR / "01_fpgrowth_vs_apriori_benchmark.png"
    if out != out_alt:
        plt.figure()
        # copy
        import shutil
        shutil.copy(out, out_alt)

    return out


def plot_association_rules_scatter(
    rules_df: pd.DataFrame,
    output_path: Optional[Path] = None,
) -> Path:
    """
    Figure 2: Support vs Confidence scatter plot, color-coded by Lift and sized by Zhang's metric.
    """
    apply_plot_style()
    fig, ax = plt.subplots(figsize=(10, 6.5))

    if rules_df.empty:
        ax.text(0.5, 0.5, "No Association Rules Found", ha="center", va="center")
        out = output_path or (FIGURES_DIR / "02_association_rules_support_conf_lift.png")
        plt.savefig(out, dpi=300, bbox_inches="tight")
        plt.close()
        return out

    # Sample if too large for scatter
    plot_data = rules_df.head(500) if len(rules_df) > 500 else rules_df

    x = plot_data["support"] * 100.0
    y = plot_data["confidence"] * 100.0
    lift = plot_data["lift"]
    zhang = np.clip(plot_data["zhang_metric"], 0.05, 1.0)
    sizes = 30 + zhang * 150

    scatter = ax.scatter(
        x, y, c=lift, s=sizes, cmap="plasma", alpha=0.75, edgecolors="none"
    )
    cbar = plt.colorbar(scatter, ax=ax)
    cbar.set_label("Association Lift Metric (X => Y)", fontweight="bold")

    # Annotate top rules
    top_lift_rules = plot_data.sort_values(by="lift", ascending=False).head(5)
    for _, r in top_lift_rules.iterrows():
        ant = r["antecedent_title"]
        con = r["consequent_title"]
        # shorten title if too long
        label = f"{ant[:18]} => {con[:18]} (Lift={r['lift']:.1f})"
        ax.annotate(
            label,
            xy=(r["support"] * 100.0, r["confidence"] * 100.0),
            xytext=(10, 5),
            textcoords="offset points",
            fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", alpha=0.8, edgecolor="#D1D5DB"),
            arrowprops=dict(arrowstyle="->", connectionstyle="arc3,rad=0.1", color=COLORS["primary"], lw=0.8)
        )

    ax.set_xlabel("Rule Support P(X & Y) (%)", fontweight="bold")
    ax.set_ylabel("Rule Confidence P(Y | X) (%)", fontweight="bold")
    ax.set_title("Co-Watching Association Rules: Support, Confidence, Lift & Zhang's Metric", pad=15)
    ax.grid(True, linestyle="--", alpha=0.5)

    plt.tight_layout()
    out = output_path or (FIGURES_DIR / "02_association_rules_support_conf_lift.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()

    out_alt = OUTPUT_FIGURES_DIR / "02_association_rules_support_conf_lift.png"
    if out != out_alt:
        import shutil
        shutil.copy(out, out_alt)

    return out


def plot_franchise_network(
    rules_df: pd.DataFrame,
    output_png: Optional[Path] = None,
    output_html: Optional[Path] = None,
) -> Tuple[Path, Path]:
    """
    Figure 3: Directed Franchise Co-Watching Network Graph (static 300 DPI + interactive Plotly HTML).
    """
    apply_plot_style()

    # Build directed graph from top rules with highest Lift
    top_rules = rules_df[rules_df["lift"] >= 2.0].sort_values(by="lift", ascending=False).head(40)

    G = nx.DiGraph()
    for _, r in top_rules.iterrows():
        u = r["antecedent_title"]
        v = r["consequent_title"]
        # truncate for node readability
        u_label = u.split(" & ")[0][:24]
        v_label = v.split(" & ")[0][:24]
        G.add_edge(u_label, v_label, weight=float(r["lift"]), confidence=float(r["confidence"]))

    fig, ax = plt.subplots(figsize=(12, 9))
    if len(G) == 0:
        ax.text(0.5, 0.5, "No Strong Network Edges", ha="center", va="center")
        out_png = output_png or (FIGURES_DIR / "03_franchise_cowatch_network.png")
        plt.savefig(out_png, dpi=300)
        plt.close()
        return out_png, OUTPUT_NETWORK_HTML

    pos = nx.spring_layout(G, k=0.6, seed=42)

    # Node sizes by degree
    degrees = dict(G.degree())
    node_sizes = [300 + degrees[n] * 120 for n in G.nodes()]

    # Draw nodes and edges
    nx.draw_networkx_nodes(G, pos, node_size=node_sizes, node_color=COLORS["primary"], alpha=0.9, ax=ax)
    nx.draw_networkx_labels(G, pos, font_size=8, font_family="sans-serif", font_color="black", ax=ax)

    edges = G.edges()
    weights = [G[u][v]["weight"] for u, v in edges]
    max_w = max(weights) if weights else 1.0
    edge_widths = [1.0 + (w / max_w) * 3.5 for w in weights]

    nx.draw_networkx_edges(
        G, pos, edgelist=edges, width=edge_widths,
        edge_color=COLORS["accent_red"], alpha=0.65,
        arrowsize=14, arrowstyle="->", connectionstyle="arc3,rad=0.1", ax=ax
    )

    ax.set_title("Franchise Co-Watching Network: Cinematic Universe Pathways (Lift >= 2.0)", pad=15)
    ax.axis("off")

    plt.tight_layout()
    out_png = output_png or (FIGURES_DIR / "03_franchise_cowatch_network.png")
    plt.savefig(out_png, dpi=300, bbox_inches="tight")
    plt.close()

    out_alt_png = OUTPUT_FIGURES_DIR / "03_franchise_cowatch_network.png"
    if out_png != out_alt_png:
        import shutil
        shutil.copy(out_png, out_alt_png)

    # 2. Interactive Plotly Network HTML
    edge_x = []
    edge_y = []
    for edge in G.edges():
        x0, y0 = pos[edge[0]]
        x1, y1 = pos[edge[1]]
        edge_x.extend([x0, x1, None])
        edge_y.extend([y0, y1, None])

    edge_trace = go.Scatter(
        x=edge_x, y=edge_y,
        line=dict(width=1.5, color="#B42828"),
        hoverinfo="none",
        mode="lines"
    )

    node_x = []
    node_y = []
    node_text = []
    for node in G.nodes():
        x, y = pos[node]
        node_x.append(x)
        node_y.append(y)
        node_text.append(f"Movie: {node}<br>Degree Connections: {degrees[node]}")

    node_trace = go.Scatter(
        x=node_x, y=node_y,
        mode="markers+text",
        hoverinfo="text",
        text=[n[:16] for n in G.nodes()],
        textposition="top center",
        marker=dict(
            color="#102C57",
            size=[15 + degrees[n] * 3 for n in G.nodes()],
            line=dict(width=2, color="#D4AF37")
        ),
        hovertext=node_text
    )

    plotly_fig = go.Figure(
        data=[edge_trace, node_trace],
        layout=go.Layout(
            title=dict(text="Interactive Cinematic Universe Co-Watching Network (P08 for P10)", font=dict(size=16)),
            showlegend=False,
            hovermode="closest",
            margin=dict(b=20, l=5, r=5, t=40),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False)
        )
    )

    out_html = output_html or OUTPUT_NETWORK_HTML
    plotly_fig.write_html(str(out_html))

    return out_png, out_html


def plot_sequel_decay_trajectories(
    trajectories_df: pd.DataFrame,
    output_path: Optional[Path] = None,
) -> Path:
    """
    Figure 4: Franchise Sequel Decay Trajectories across installments (k = 1..K).
    """
    apply_plot_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    # Top franchises with >= 5 installments
    major_frans = [
        "Marvel Cinematic Universe", "James Bond", "Star Wars", "Fast & Furious",
        "Transformers", "DC Extended Universe", "Jurassic Park", "Toy Story",
    ]

    color_cycle = [COLORS["primary"], COLORS["accent_blue"], COLORS["accent_red"],
                   COLORS["teal"], COLORS["purple"], COLORS["orange"], COLORS["gray"], COLORS["secondary"]]

    for idx, f_name in enumerate(major_frans):
        sub = trajectories_df[trajectories_df["franchise_name"] == f_name].sort_values(by="installment_number")
        if sub.empty:
            continue
        c = color_cycle[idx % len(color_cycle)]
        k_vals = sub["installment_number"].values
        real_gross_b = sub["worldwide_gross_real_usd"].values / 1e9
        retention = sub["baseline_retention_ratio"].values

        # Left panel: Real Gross (Billions USD)
        ax1.plot(k_vals, real_gross_b, marker="o", label=f_name, color=c, linewidth=2, markersize=5)

        # Right panel: Baseline Retention Ratio (vs Part 1)
        ax2.plot(k_vals, retention, marker="s", label=f_name, color=c, linewidth=2, markersize=5)

    ax1.set_xlabel("Chronological Installment Index (k = 1, 2, ...)", fontweight="bold")
    ax1.set_ylabel("Worldwide Real Gross (Billion USD, 2026 CPI)", fontweight="bold")
    ax1.set_title("A. Box Office Trajectory Across Sequels")
    ax1.grid(True, linestyle="--", alpha=0.5)
    ax1.legend(loc="upper right", fontsize=8.5)

    ax2.axhline(1.0, color="#374151", linestyle="--", linewidth=1.5, label="Part 1 Baseline (Retention = 1.0)")
    ax2.set_xlabel("Chronological Installment Index (k = 1, 2, ...)", fontweight="bold")
    ax2.set_ylabel("Baseline Retention Ratio (Gross_k / Gross_1)", fontweight="bold")
    ax2.set_title("B. Sequel Retention & Franchise Fatigue Dynamics")
    ax2.grid(True, linestyle="--", alpha=0.5)
    ax2.legend(loc="upper right", fontsize=8.5)

    plt.tight_layout()
    out = output_path or (FIGURES_DIR / "04_franchise_sequel_decay_trajectories.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()

    out_alt = OUTPUT_FIGURES_DIR / "04_franchise_sequel_decay_trajectories.png"
    if out != out_alt:
        import shutil
        shutil.copy(out, out_alt)

    return out


def plot_franchise_efficiency_matrix(
    metrics_df: pd.DataFrame,
    output_path: Optional[Path] = None,
) -> Path:
    """
    Figure 5: Top 20 Franchises Total Gross and Fatigue Slopes.
    """
    apply_plot_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 7))

    top20 = metrics_df.sort_values(by="total_real_gross_usd", ascending=True)

    # Panel A: Total Real Gross
    y_pos = np.arange(len(top20))
    gross_b = top20["total_real_gross_usd"] / 1e9

    bars = ax1.barh(y_pos, gross_b, color=COLORS["primary"], alpha=0.85, height=0.65)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(top20["franchise_name"], fontsize=9)
    ax1.set_xlabel("Total Worldwide Real Gross (Billion USD, 2026 CPI)", fontweight="bold")
    ax1.set_title("A. Total Lifetime Real Gross by Cinematic Universe")
    ax1.grid(axis="x", linestyle="--", alpha=0.5)

    for bar in bars:
        w = bar.get_width()
        ax1.annotate(f"${w:.1f}B", xy=(w, bar.get_y() + bar.get_height() / 2),
                     xytext=(5, 0), textcoords="offset points", ha="left", va="center", fontsize=8)

    # Panel B: Franchise Fatigue Slope Beta
    top_fatigue = metrics_df[metrics_df["num_films"] >= 5].sort_values(by="fatigue_slope_beta", ascending=True)
    y_pos2 = np.arange(len(top_fatigue))
    colors_beta = [COLORS["accent_red"] if b < -0.015 else (COLORS["teal"] if b > 0.015 else COLORS["gray"])
                   for b in top_fatigue["fatigue_slope_beta"]]

    bars2 = ax2.barh(y_pos2, top_fatigue["fatigue_slope_beta"], color=colors_beta, alpha=0.85, height=0.65)
    ax2.axvline(0.0, color="#374151", linestyle="-", linewidth=1.2)
    ax2.set_yticks(y_pos2)
    ax2.set_yticklabels(top_fatigue["franchise_name"], fontsize=9)
    ax2.set_xlabel("Franchise Fatigue Slope (Beta, OLS on log10 Gross vs k)", fontweight="bold")
    ax2.set_title("B. Fatigue Slope: Decay (Red) vs Growth (Teal)")
    ax2.grid(axis="x", linestyle="--", alpha=0.5)

    plt.tight_layout()
    out = output_path or (FIGURES_DIR / "05_top20_franchises_efficiency_matrix.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()

    out_alt = OUTPUT_FIGURES_DIR / "05_top20_franchises_efficiency_matrix.png"
    if out != out_alt:
        import shutil
        shutil.copy(out, out_alt)

    return out


def plot_animated_box_office_dynamics(
    animated_df: pd.DataFrame,
    findings: Dict,
    output_path: Optional[Path] = None,
) -> Path:
    """
    Figure 6: Animated Box Office Dynamics (Decade progression, Franchise Dominance & ROI stability).
    """
    apply_plot_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))

    # Panel A: Franchise Dominance in Top 50 Animated Films
    shares = [findings["top50_franchise_share_pct"], findings["top50_original_share_pct"]]
    labels = [f"Sequel / Franchise IP\n({shares[0]:.1f}%)", f"Original IP\n({shares[1]:.1f}%)"]
    colors_pie = [COLORS["primary"], COLORS["secondary"]]

    ax1.pie(
        shares, labels=labels, colors=colors_pie, autopct="%1.1f%%",
        startangle=140, explode=(0.06, 0), textprops={"fontsize": 11, "fontweight": "medium"}
    )
    ax1.set_title("A. IP Composition of Top 50 Highest-Grossing Animated Films")

    # Panel B: Financial Efficiency (Animation vs Live-Action)
    metrics_comp = ["Median ROI", "Blockbuster Rate (%)", "Loss Rate (%)"]
    anim_vals = [findings["animation_median_roi"], findings["animation_blockbuster_pct"], findings["animation_loss_pct"]]
    live_vals = [findings["live_action_median_roi"], findings["live_action_blockbuster_pct"], findings["live_action_loss_pct"]]

    x = np.arange(len(metrics_comp))
    width = 0.35

    ax2.bar(x - width / 2, anim_vals, width, label="Animation (Family IP)", color=COLORS["teal"], alpha=0.85)
    ax2.bar(x + width / 2, live_vals, width, label="Live-Action", color=COLORS["accent_red"], alpha=0.85)
    ax2.set_xticks(x)
    ax2.set_xticklabels(metrics_comp, fontweight="bold")
    ax2.set_ylabel("Metric Value")
    ax2.set_title("B. Financial Efficiency & Downside Risk: Animation vs Live-Action")
    ax2.legend(loc="upper right")
    ax2.grid(axis="y", linestyle="--", alpha=0.5)

    for i in range(len(metrics_comp)):
        ax2.annotate(f"{anim_vals[i]:.1f}", xy=(x[i] - width / 2, anim_vals[i]), xytext=(0, 3),
                     textcoords="offset points", ha="center", va="bottom", fontsize=9, fontweight="bold")
        ax2.annotate(f"{live_vals[i]:.1f}", xy=(x[i] + width / 2, live_vals[i]), xytext=(0, 3),
                     textcoords="offset points", ha="center", va="bottom", fontsize=9, fontweight="bold")

    plt.tight_layout()
    out = output_path or (FIGURES_DIR / "06_animated_box_office_dynamics.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()

    out_alt = OUTPUT_FIGURES_DIR / "06_animated_box_office_dynamics.png"
    if out != out_alt:
        import shutil
        shutil.copy(out, out_alt)

    return out
