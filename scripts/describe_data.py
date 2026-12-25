"""
Descriptive statistics behind Section II (Network Formation) and the caucus
limitation in Section V of the final report: bill counts, signer counts,
caucus-initiated bills, data-quality checks, legislator turnover, committee
assignment, and the edge-weight distribution (within- vs cross-party).

Reads data/raw/bills_raw.json and data/processed/{nodes,edges}.csv.
Prints the summary and saves it to outputs/data_summary.txt.

Usage: python scripts/describe_data.py
"""
import csv
import json
import statistics as st
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUTS_DIR = ROOT / "outputs"
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

TERM_START = "2024/02/01"  # first day of the 11th Legislative Yuan
THRESHOLD = 5              # weight threshold of the thresholded network
TPP_CAUCUS = "台灣民眾黨立法院黨團"
STANDING_COMMITTEES = {
    "內政委員會", "外交及國防委員會", "經濟委員會", "財政委員會",
    "教育及文化委員會", "交通委員會", "司法及法制委員會", "社會福利及衛生環境委員會",
}

lines = []


def out(text=""):
    print(text)
    lines.append(text)


def pct(a, b):
    return f"{100 * a / b:.1f}%"


def load():
    bills = json.load(open(RAW_DIR / "bills_raw.json", encoding="utf-8"))
    nodes = {r["Id"]: r for r in csv.DictReader(open(PROCESSED_DIR / "nodes.csv", encoding="utf-8-sig"))}
    edges = list(csv.DictReader(open(PROCESSED_DIR / "edges.csv", encoding="utf-8-sig")))
    return bills, nodes, edges


def is_caucus(name):
    return "黨團" in name


def describe_bills(bills, nodes):
    out("=== Bills (Data Sources and Scope) ===")
    out(f"bills: {len(bills)}")
    sessions = Counter(b.get("會期") for b in bills.values())
    out("bills per session: " + ", ".join(f"{s}: {n}" for s, n in sorted(sessions.items(), key=lambda x: str(x[0]))))

    n_prop = sum(len(b.get("提案人") or []) for b in bills.values())
    n_cosign = sum(len(b.get("連署人") or []) for b in bills.values())
    out(f"proposer occurrences: {n_prop}   co-signatory occurrences: {n_cosign}")

    # names listed per bill (proposers + co-signatories, de-duplicated; caucus names included as listed)
    sizes = [len(dict.fromkeys((b.get("提案人") or []) + (b.get("連署人") or []))) for b in bills.values()]
    out(f"names listed per bill: mean {st.mean(sizes):.1f}, median {st.median(sizes):g}, max {max(sizes)}")

    caucus_bills = [b for b in bills.values() if any(is_caucus(x) for x in (b.get("提案人") or []))]
    by_caucus = Counter(x for b in caucus_bills for x in (b.get("提案人") or []) if is_caucus(x))
    with_cosigners = sum(1 for b in caucus_bills if b.get("連署人"))
    out(f"\ncaucus-initiated bills: {len(caucus_bills)} (with any co-signatory: {with_cosigners})")
    for name, n in by_caucus.most_common():
        out(f"  {name}: {n}")

    # Section V, limitation 1: do TPP caucus bills create ties?
    tpp = [b for b in caucus_bills if TPP_CAUCUS in (b.get("提案人") or [])]
    named = [[x for x in set((b.get("提案人") or []) + (b.get("連署人") or [])) if x in nodes] for b in tpp]
    creates = [m for m in named if len(m) >= 2]
    all_tpp = all(nodes[x]["party"] == "台灣民眾黨" for m in creates for x in m)
    out(f"TPP caucus bills: {len(tpp)} -> {len(creates)} list >= 2 legislators (ties among TPP only: {all_tpp}), "
        f"{len(tpp) - len(creates)} list 0-1 legislators (no ties)")

    # data-quality check: non-caucus bills listing fewer than 15 legislators
    non_caucus = [s for b, s in zip(bills.values(), sizes) if not any(is_caucus(x) for x in (b.get("提案人") or []))]
    out(f"\nnon-caucus bills listing < 15 legislators: {sum(s < 15 for s in non_caucus)} "
        f"(of which < 2: {sum(s < 2 for s in non_caucus)})")


def describe_nodes(nodes):
    out("\n=== Legislators (Nodes and Data Cleaning) ===")
    out(f"legislators: {len(nodes)}")
    out("party (caucus): " + ", ".join(f"{p} {n}" for p, n in Counter(r["party"] for r in nodes.values()).most_common()))
    out("seat type: " + ", ".join(f"{s} {n}" for s, n in Counter(r["seat_type"] for r in nodes.values()).most_common()))

    left = [r["Id"] for r in nodes.values() if r["end_date"]]
    joined = [r["Id"] for r in nodes.values() if r["start_date"] != TERM_START]
    out(f"left office during the term: {len(left)}   entered during the term: {len(joined)}")

    few = sorted((int(r["n_bills"]), r["Id"]) for r in nodes.values() if int(r["n_bills"]) <= 2)
    out("legislators listed on <= 2 bills: " + ", ".join(f"{n} ({k})" for k, n in few))

    multi = [r["Id"] for r in nodes.values()
             if len({c for c in r["all_committees"].split(";") if c in STANDING_COMMITTEES}) > 1]
    none = [r["Id"] for r in nodes.values() if not r["committee"]]
    out(f"served on more than one standing committee: {len(multi)}")
    out("no committee data: " + ", ".join(none))


def describe_edges(nodes, edges):
    out("\n=== Edges (Definition of Nodes, Edges, and Weights) ===")
    n = len(nodes)
    w = sorted(int(e["Weight"]) for e in edges)
    out(f"edges: {len(w)}   density: {2 * len(w) / (n * (n - 1)):.3f}")
    out(f"weight: min {w[0]}, Q1 {w[int(0.25 * len(w))]}, median {st.median(w):g}, mean {st.mean(w):.1f}, max {w[-1]}")

    cross = [e for e in edges if nodes[e["Source"]]["party"] != nodes[e["Target"]]["party"]]
    cross_w = sum(int(e["Weight"]) for e in cross)
    out(f"within-party edges: {len(w) - len(cross)}   cross-party edges: {len(cross)} ({pct(len(cross), len(w))} of edges, "
        f"{pct(cross_w, sum(w))} of total weight)")

    kept = [e for e in edges if int(e["Weight"]) >= THRESHOLD]
    kept_cross = [e for e in kept if nodes[e["Source"]]["party"] != nodes[e["Target"]]["party"]]
    out(f"weight >= {THRESHOLD}: {len(kept)} edges ({pct(len(kept), len(w))}), of which cross-party: {len(kept_cross)}")


if __name__ == "__main__":
    bills, nodes, edges = load()
    describe_bills(bills, nodes)
    describe_nodes(nodes)
    describe_edges(nodes, edges)
    (OUTPUTS_DIR / "data_summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
