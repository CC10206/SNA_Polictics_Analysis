"""Section II figures: edge-weight distribution + one-mode co-sponsorship network (full and thresholded).

Reads data/processed/{nodes,edges}.csv and writes to outputs/:
  fig_weight_distribution.png  (Figure 2-1)
  fig_network_full.png         (Figure 2-2)
  fig_network_w5.png           (Figure 2-3)
  network_full.gexf            (open in Gephi if you want an interactive layout)

Usage: python scripts/plot_network.py --en          # English labels, as in the final report
       python scripts/plot_network.py               # Chinese labels
Options: --threshold 5   --exclude 韓國瑜 江啟臣 游錫堃
"""
import argparse
import csv
import math
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
from adjustText import adjust_text
from matplotlib import font_manager
from matplotlib.lines import Line2D

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent

_installed = {f.name for f in font_manager.fontManager.ttflist}
FONT = next((f for f in ["Microsoft JhengHei", "Noto Sans CJK TC", "PingFang TC", "Heiti TC"] if f in _installed), "DejaVu Sans")
plt.rcParams["font.sans-serif"] = [FONT]
plt.rcParams["axes.unicode_minus"] = False

PARTY_COLOR = {"中國國民黨": "#4a90d9", "民主進步黨": "#2ecc71", "台灣民眾黨": "#e67e22"}
# Romanized names as used in the report text (only names that can be labeled need an entry)
EN_NAMES = {"陳昭姿": "Chen Chao-tzu", "陳玉珍": "Chen Yu-jen", "林德福": "Lin Te-fu", "林思銘": "Lin Szu-ming",
            "陳雪生": "Chen Hsueh-sheng", "邱鎮軍": "Chiu Chen-chun", "王美惠": "Wang Mei-hui", "伍麗華": "Wu Li-hua",
            "盧縣一": "Lu Hsien-yi", "張嘉郡": "Chang Chia-chun", "王正旭": "Wang Cheng-hsu", "黃珊珊": "Huang Shan-shan",
            "張啓楷": "Chang Chi-kai", "江啟臣": "Chiang Chi-chen", "游錫堃": "You Si-kun", "韓國瑜": "Han Kuo-yu"}
USE_EN = False


def label(n):
    base = re.split(r"[A-Za-z]", n)[0]  # 伍麗華Saidhai‧Tahovecahe -> 伍麗華
    return EN_NAMES.get(base, base) if USE_EN else base


PARTY_EN = {"中國國民黨": "KMT", "民主進步黨": "DPP", "台灣民眾黨": "TPP"}


def load(root, exclude):
    nodes = {r["Id"]: r for r in csv.DictReader(open(root / "data/processed/nodes.csv", encoding="utf-8-sig"))
             if r["Id"] not in exclude}
    G = nx.Graph()
    for n, r in nodes.items():
        G.add_node(n, **r)
    for e in csv.DictReader(open(root / "data/processed/edges.csv", encoding="utf-8-sig")):
        if e["Source"] in nodes and e["Target"] in nodes:
            G.add_edge(e["Source"], e["Target"], weight=int(e["Weight"]))
    return G


def plot_weight_distribution(G, out):
    within, cross = [], []
    for a, b, d in G.edges(data=True):
        (within if G.nodes[a]["party"] == G.nodes[b]["party"] else cross).append(d["weight"])
    bins = [1, 2, 3, 5, 10, 20, 50, 100, 200, 500, 1000, 2000]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist([within, cross], bins=bins, label=[f"Within-party ({len(within)} edges)", f"Cross-party ({len(cross)} edges)"],
            color=["#7f8c8d", "#c0392b"], rwidth=0.9)
    ax.set_xscale("log")
    ax.axvline(5, color="black", ls="--", lw=1)
    ax.text(5.3, ax.get_ylim()[1] * 0.92, "threshold = 5", fontsize=9)
    ax.set_xlabel("Edge weight (number of bills co-signed, log scale)")
    ax.set_ylabel("Number of legislator pairs")
    ax.set_title("Distribution of co-sponsorship edge weights")
    ax.legend(frameon=False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)


def plot_network(G, pos, out, title, label_top=8):
    fig, ax = plt.subplots(figsize=(9, 8))
    wmax = max(d["weight"] for *_, d in G.edges(data=True))
    cross = [(a, b) for a, b in G.edges() if G.nodes[a]["party"] != G.nodes[b]["party"]]
    within = [(a, b) for a, b in G.edges() if G.nodes[a]["party"] == G.nodes[b]["party"]]
    nx.draw_networkx_edges(G, pos, edgelist=within, ax=ax, edge_color="#bdc3c7",
                           width=[0.2 + 1.2 * G[a][b]["weight"] / wmax for a, b in within], alpha=0.35)
    nx.draw_networkx_edges(G, pos, edgelist=cross, ax=ax, edge_color="#c0392b",
                           width=[0.2 + 1.2 * G[a][b]["weight"] / wmax for a, b in cross], alpha=0.25)
    deg = dict(G.degree())
    for seat, shape in (("district", "o"), ("party-list", "s")):
        ns = [n for n in G if G.nodes[n]["seat_type"] == seat]
        nx.draw_networkx_nodes(G, pos, nodelist=ns, ax=ax, node_shape=shape,
                               node_color=[PARTY_COLOR.get(G.nodes[n]["party"], "#999") for n in ns],
                               node_size=[20 + 2.2 * deg[n] for n in ns], edgecolors="white", linewidths=0.6)
    btw = nx.betweenness_centrality(G, weight=None)
    top = sorted(btw, key=btw.get, reverse=True)[:label_top]
    texts = [ax.text(pos[n][0], pos[n][1], label(n), fontsize=13, ha="center", va="center", zorder=5,
                     fontfamily=FONT, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
             for n in top]
    # iter_lim (not the default 1-second time limit) keeps label positions identical across runs and machines
    adjust_text(texts, ax=ax, expand=(1.6, 1.9), iter_lim=300, arrowprops=dict(arrowstyle="-", color="#444", lw=0.6))
    handles = [Line2D([], [], marker="o", ls="", color=c, label=PARTY_EN[p], markersize=8) for p, c in PARTY_COLOR.items()]
    handles += [Line2D([], [], marker="o", ls="", color="#555", label="District", markersize=7, fillstyle="none"),
                Line2D([], [], marker="s", ls="", color="#555", label="Party-list", markersize=7, fillstyle="none"),
                Line2D([], [], color="#c0392b", label="Cross-party edge"),
                Line2D([], [], color="#bdc3c7", label="Within-party edge")]
    ax.legend(handles=handles, loc="lower left", frameon=False, fontsize=12)
    iso = [n for n in G if pos[n][1] <= -1.19]  # nodes placed in the bottom row (isolates of the thresholded graph)
    if iso:
        nx.draw_networkx_labels(G, {n: (pos[n][0], pos[n][1] - 0.06) for n in iso}, labels={n: label(n) for n in iso},
                                ax=ax, font_size=12, font_color="#555", font_family=FONT)
    ax.set_title(f"{title}\nnodes={G.number_of_nodes()}  edges={G.number_of_edges()}  density={nx.density(G):.3f}  "
                 f"(size = degree, labels = top-{label_top} betweenness)", fontsize=13)
    ax.margins(0.06)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)


def shared_layout(Gt):
    """One layout for both network figures so they are comparable.
    Computed on the largest connected component of the thresholded graph with log-scaled weights
    (raw weights span 1..~1500 and would collapse each party into a point); isolates go in a row at the bottom."""
    giant = Gt.subgraph(max(nx.connected_components(Gt), key=len)).copy()
    for a, b, d in giant.edges(data=True):
        d["lw"] = math.log1p(d["weight"])
    pos = nx.spring_layout(giant, weight="lw", seed=42, k=0.6, iterations=300)
    rest = sorted(n for n in Gt if n not in pos)
    for i, n in enumerate(rest):
        pos[n] = (0.25 + 0.3 * i, -1.2)
    return pos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT), help="repo root (default: the folder above scripts/)")
    ap.add_argument("--threshold", type=int, default=5)
    ap.add_argument("--exclude", nargs="*", default=[])
    ap.add_argument("--en", action="store_true", help="label legislators with romanized names (English report)")
    args = ap.parse_args()
    global USE_EN
    USE_EN = args.en
    root = Path(args.root)
    out = root / "outputs"
    out.mkdir(exist_ok=True)

    G = load(root, set(args.exclude))
    plot_weight_distribution(G, out / "fig_weight_distribution.png")

    Gt = nx.Graph()
    Gt.add_nodes_from(G.nodes(data=True))
    Gt.add_edges_from((a, b, d) for a, b, d in G.edges(data=True) if d["weight"] >= args.threshold)
    pos = shared_layout(Gt)
    plot_network(G, pos, out / "fig_network_full.png", "Co-sponsorship network, all ties (weight >= 1)")
    plot_network(Gt, pos, out / f"fig_network_w{args.threshold}.png",
                 f"Co-sponsorship network, thresholded (weight >= {args.threshold})")
    nx.write_gexf(G, out / "network_full.gexf")  # open in Gephi for interactive layout (ForceAtlas2)
    print("written:", *sorted(p.name for p in out.glob("*") if p.suffix in (".png", ".gexf")))


if __name__ == "__main__":
    main()
