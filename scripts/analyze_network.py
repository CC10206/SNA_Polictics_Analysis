"""
Main network analysis for the 11th Legislative Yuan co-sponsorship network.
Reads nodes.csv / edges.csv (built by build_ly_network.py) and computes the
metrics required for Stage 3: node/edge counts, density, degree centrality,
betweenness centrality, and community detection (compared against party),
plus the party-mixing measures cited in Stage 3: modularity Q of the Louvain
partition, the weighted E-I index by party, and the number of KMT-DPP ties.

Usage: python scripts/analyze_network.py   (prints the results and saves them to outputs/analysis_results.txt)
"""
import contextlib
import csv
import io
import sys
from pathlib import Path

import networkx as nx
import community as community_louvain  # python-louvain

sys.stdout.reconfigure(encoding="utf-8")

PROCESSED_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"
OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"


def load_graph(weight_threshold=1):
    nodes = list(csv.DictReader(open(PROCESSED_DIR / "nodes.csv", encoding="utf-8-sig")))
    edges = list(csv.DictReader(open(PROCESSED_DIR / "edges.csv", encoding="utf-8-sig")))

    G = nx.Graph()
    for n in nodes:
        G.add_node(n["Id"], **n)
    for e in edges:
        w = int(e["Weight"])
        if w >= weight_threshold:
            G.add_edge(e["Source"], e["Target"], weight=w)
    return G


def report(G, label):
    n, e = G.number_of_nodes(), G.number_of_edges()
    density = nx.density(G)
    print(f"\n=== {label} ===")
    print(f"nodes={n}  edges={e}  density={density:.4f}")

    deg = dict(G.degree())
    wdeg = dict(G.degree(weight="weight"))
    # weight = # bills co-sponsored, not a distance, so betweenness is computed on
    # unweighted topology (networkx would otherwise treat high co-sponsorship as "far apart")
    betw = nx.betweenness_centrality(G, weight=None)

    top_deg = sorted(deg, key=deg.get, reverse=True)[:10]
    top_betw = sorted(betw, key=betw.get, reverse=True)[:10]

    print("\nTop 10 by degree (unweighted, # distinct co-sponsors):")
    for p in top_deg:
        print(f"  {p:12s} degree={deg[p]:3d}  weighted_degree={wdeg[p]:5d}  party={G.nodes[p]['party']}")

    print("\nTop 10 by betweenness centrality:")
    for p in top_betw:
        print(f"  {p:12s} betweenness={betw[p]:.4f}  seat_type={G.nodes[p]['seat_type']:10s} party={G.nodes[p]['party']} committee={G.nodes[p]['committee']}")

    # group comparisons for the RQ
    def group_avg(attr_fn, metric):
        groups = {}
        for p in G.nodes:
            k = attr_fn(G.nodes[p])
            groups.setdefault(k, []).append(metric[p])
        return {k: (sum(v) / len(v), len(v)) for k, v in groups.items()}

    print("\nAvg betweenness by party:")
    for k, (avg, n_) in sorted(group_avg(lambda a: a["party"], betw).items(), key=lambda x: -x[1][0]):
        print(f"  {k:10s} avg_betweenness={avg:.4f}  n={n_}")

    print("\nAvg betweenness by seat_type:")
    for k, (avg, n_) in group_avg(lambda a: a["seat_type"], betw).items():
        print(f"  {k:10s} avg_betweenness={avg:.4f}  n={n_}")

    print("\nAvg betweenness by committee:")
    for k, (avg, n_) in sorted(group_avg(lambda a: a["committee"] or "(none)", betw).items(), key=lambda x: -x[1][0]):
        print(f"  {k:12s} avg_betweenness={avg:.4f}  n={n_}")

    # community detection (Louvain) vs party crosstab
    partition = community_louvain.best_partition(G, weight="weight", random_state=42)
    n_comms = len(set(partition.values()))
    print(f"\nLouvain communities: {n_comms}")
    crosstab = {}
    for p, c in partition.items():
        party = G.nodes[p]["party"]
        crosstab.setdefault(c, {}).setdefault(party, 0)
        crosstab[c][party] += 1
    for c, counts in sorted(crosstab.items()):
        print(f"  community {c}: {counts}")
    q = community_louvain.modularity(partition, G, weight="weight")
    print(f"Modularity Q (weighted): {q:.3f}")

    # party mixing: weighted E-I index = (external - internal) / (external + internal)
    ext = sum(d["weight"] for a, b, d in G.edges(data=True) if G.nodes[a]["party"] != G.nodes[b]["party"])
    inn = sum(d["weight"] for a, b, d in G.edges(data=True) if G.nodes[a]["party"] == G.nodes[b]["party"])
    kmt_dpp = sum(1 for a, b in G.edges() if {G.nodes[a]["party"], G.nodes[b]["party"]} == {"中國國民黨", "民主進步黨"})
    print(f"\nE-I index by party (weighted): {(ext - inn) / (ext + inn):.3f}")
    print(f"KMT-DPP ties: {kmt_dpp}")

    return {"betw": betw, "deg": deg, "partition": partition}


if __name__ == "__main__":
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        G_full = load_graph(weight_threshold=1)
        report(G_full, "FULL network (weight >= 1)")

        G_thresh = load_graph(weight_threshold=5)
        report(G_thresh, "THRESHOLDED network (weight >= 5)")
    print(buf.getvalue(), end="")
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUTS_DIR / "analysis_results.txt").write_text(buf.getvalue(), encoding="utf-8")
