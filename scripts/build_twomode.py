"""
Illustrative two-mode (legislator x bill) network for a hand-picked set of
cross-party bills. This is a supplementary, explanatory figure -- it shows
what "being a bridge" looks like at the bill level -- NOT the main
quantitative analysis (see analyze_network.py for that, run on the full
123-node co-sponsorship network).
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import networkx as nx

sys.stdout.reconfigure(encoding="utf-8")
plt.rcParams["font.sans-serif"] = ["Microsoft JhengHei"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUTS_DIR = ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

BILL_IDS = [
    "202110069320000",
    "202110036270000",
    "202110025780000",
    "202110034610000",
    "202110036290000",
]
PARTY_COLOR = {
    "中國國民黨": "#4A90D9",
    "民主進步黨": "#2ECC71",
    "台灣民眾黨": "#E67E22",
}


def main():
    bills = json.load(open(RAW_DIR / "bills_raw.json", encoding="utf-8"))
    nodes = {r["Id"]: r for r in csv.DictReader(open(PROCESSED_DIR / "nodes.csv", encoding="utf-8-sig"))}

    G = nx.Graph()
    bill_labels = {}
    for bid in BILL_IDS:
        b = bills[bid]
        name = b.get("議案名稱", bid)
        short = name.split("」")[0].lstrip("「")[:12]
        bill_labels[bid] = short
        G.add_node(bid, bipartite="bill", label=short)
        people = sorted((set(b["提案人"]) | set(b["連署人"])) & set(nodes))
        for p in people:
            if p not in G:
                G.add_node(p, bipartite="legislator", party=nodes[p]["party"])
            G.add_edge(p, bid)

    legislators = [n for n, d in G.nodes(data=True) if d["bipartite"] == "legislator"]
    bridge_people = [p for p in legislators if G.degree[p] >= 2]
    print(f"legislators={len(legislators)}  bills={len(BILL_IDS)}  edges={G.number_of_edges()}")
    print(f"people signing >=2 of these 5 bills ({len(bridge_people)}):")
    for p in sorted(bridge_people, key=lambda p: -G.degree[p]):
        print(f"  {p}  ({nodes[p]['party']})  signed {G.degree[p]} of the 5 bills")

    # keep only the bridge people (signed >=2 of the 5 bills) -- single-bill
    # signers would just clutter this illustrative figure without showing a bridge
    G = G.subgraph(bridge_people + BILL_IDS).copy()
    bill_nodes = [n for n in G if G.nodes[n]["bipartite"] == "bill"]

    party_order = {"中國國民黨": 0, "民主進步黨": 1, "台灣民眾黨": 2}
    bridge_people = sorted(bridge_people, key=lambda p: (party_order[nodes[p]["party"]], -G.degree[p]))

    pos = {}
    for i, bid in enumerate(BILL_IDS):
        pos[bid] = (0, -i * 2.2)
    for i, p in enumerate(bridge_people):
        pos[p] = (6, -i * (2.2 * len(BILL_IDS) / len(bridge_people)))

    plt.figure(figsize=(13, 16))
    nx.draw_networkx_nodes(G, pos, nodelist=bill_nodes, node_shape="s",
                            node_color="#444444", node_size=1800)
    for party, color in PARTY_COLOR.items():
        members = [p for p in bridge_people if nodes[p]["party"] == party]
        sizes = [180 + 80 * G.degree[p] for p in members]
        nx.draw_networkx_nodes(G, pos, nodelist=members, node_color=color, node_size=sizes, label=party)

    nx.draw_networkx_edges(G, pos, alpha=0.3)

    bill_pos_labels = {n: bill_labels[n] for n in bill_nodes}
    nx.draw_networkx_labels(G, pos, labels=bill_pos_labels, font_size=9, font_family="Microsoft JhengHei")
    person_labels = {p: f"{p} ({G.degree[p]})" for p in bridge_people}
    label_pos = {p: (x + 0.15, y) for p, (x, y) in pos.items() if p in person_labels}
    nx.draw_networkx_labels(G, label_pos, labels=person_labels, font_size=8,
                             font_family="Microsoft JhengHei", horizontalalignment="left")

    plt.legend(scatterpoints=1, loc="upper right")
    plt.title("Two-mode network: legislators who co-signed >=2 of 5 cross-party bills\n(node size / number = how many of the 5 bills they signed)",
              fontfamily="Microsoft JhengHei")
    plt.xlim(-1, 9)
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(OUTPUTS_DIR / "twomode_network.png", dpi=150)
    print("saved outputs/twomode_network.png")


if __name__ == "__main__":
    main()
