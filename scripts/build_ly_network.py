"""
Build node and edge lists for the 11th Legislative Yuan bill co-sponsorship network.
Source: Legislative Yuan API v2 (https://v2.ly.govapi.tw)

Usage:  python scripts/build_ly_network.py
Output: data/processed/nodes.csv, data/processed/edges.csv, data/raw/bills_raw.json
Only uses the Python standard library. Takes ~20-40 min for all bills (it is polite to the API).
Re-running resumes from bills_raw.json, so you can stop and restart safely.
"""
import csv, json, os, time, urllib.error, urllib.parse, urllib.request
from collections import Counter
from itertools import combinations
from pathlib import Path

BASE = "https://v2.ly.govapi.tw"
TERM = 11
ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
CACHE = RAW_DIR / "bills_raw.json"
# Party caucuses can be listed as proposers; they are organisations, not legislators.
CAUCUSES = {"台灣民眾黨立法院黨團", "中國國民黨立法院黨團", "民主進步黨立法院黨團"}
# The 8 standing committees; special ones (程序/紀律/修憲/經費稽核) are not a legislator's "home" committee.
STANDING = {"內政委員會", "外交及國防委員會", "經濟委員會", "財政委員會", "教育及文化委員會",
            "交通委員會", "司法及法制委員會", "社會福利及衛生環境委員會"}


def get(path, params=None, tries=6):
    url = BASE + path + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "sna-course-project"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            wait = 5 * (2 ** i) if e.code == 429 else 2 * (i + 1)   # back off hard when told "too many requests"
            print(f"  waiting {wait}s ({e.code}) ...")
            time.sleep(wait)
        except Exception as e:
            print(f"  retry {i+1}: {e}")
            time.sleep(2 * (i + 1))
    return None


def load_cache():
    return json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}


def save_cache(cache):
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False)


def list_bills(cache):
    """List all bills. Ask the list endpoint for co-signers too, so we can skip
    thousands of one-by-one requests if the API includes them here."""
    ids, page, got_cosigners = [], 1, False
    while True:
        d = get("/bills", {"屆": TERM, "提案來源": "委員提案", "議案類別": "法律案",
                           "limit": 500, "page": page,
                           "output_fields": ["議案編號", "提案人", "連署人", "會期", "議案名稱"]})
        if not d or not d.get("bills"):
            break
        # The list omits the 連署人 field for bills with no co-signers, so check per page, not per bill.
        got_cosigners = got_cosigners or any("連署人" in b for b in d["bills"])
        for b in d["bills"]:
            ids.append(b["議案編號"])
            if got_cosigners:
                cache[b["議案編號"]] = {"提案人": b.get("提案人") or [], "連署人": b.get("連署人") or [],
                                       "會期": b.get("會期"), "議案名稱": b.get("議案名稱")}
        print(f"listed page {page}/{d.get('total_page')}  ({len(ids)} bills)")
        if page >= d.get("total_page", page):
            break
        page += 1
        time.sleep(1)
    save_cache(cache)
    print("Co-signers came with the list -> no one-by-one fetching needed." if got_cosigners
          else "Co-signers not in the list -> fetching bills one by one (slow but steady).")
    return ids


def fetch_bills(ids, cache):
    todo = [b for b in ids if b not in cache]
    for n, bid in enumerate(todo, 1):
        d = get(f"/bills/{bid}")
        if d and d.get("data"):
            b = d["data"]
            cache[bid] = {"提案人": b.get("提案人", []) or [], "連署人": b.get("連署人", []) or [],
                          "會期": b.get("會期"), "議案名稱": b.get("議案名稱")}
        if n % 50 == 0:
            save_cache(cache)
            print(f"fetched {n}/{len(todo)}")
        time.sleep(1.0)   # slow and steady avoids 429 errors
    save_cache(cache)
    return {k: v for k, v in cache.items() if k in set(ids)}


def fetch_legislators():
    out, page = {}, 1
    while True:
        d = get("/legislators", {"屆": TERM, "limit": 100, "page": page})
        if not d or not d.get("legislators"):
            break
        for L in d["legislators"]:
            name = L.get("委員姓名")
            seat = "party-list" if "不分區" in (L.get("選區名稱") or "") else "district"
            # entries look like "第11屆第1會期：教育及文化委員會" -> strip the session prefix
            comms = [c.split("：")[-1] for c in (L.get("委員會") or [])]
            home = Counter(c for c in comms if c in STANDING).most_common(1)
            out[name] = {"party": L.get("黨團") or L.get("黨籍"),   # caucus: 無黨籍 members sit with a caucus
                         "party_membership": L.get("黨籍"), "seat_type": seat,
                         "district": L.get("選區名稱"), "gender": L.get("性別"),
                         "committee": home[0][0] if home else "",
                         "all_committees": ";".join(dict.fromkeys(comms)),
                         "start_date": L.get("到職日"), "end_date": L.get("離職日期") or ""}
        if page >= d.get("total_page", page):
            break
        page += 1
    return out


def main():
    cache = load_cache()
    ids = list_bills(cache)
    bills = fetch_bills(ids, cache)
    missing = len(ids) - len(bills)
    legs = fetch_legislators()

    weights, n_bills = Counter(), Counter()
    for b in bills.values():
        people = sorted((set(b["提案人"]) | set(b["連署人"])) - CAUCUSES)
        for p in people:
            n_bills[p] += 1
        for a, c in combinations(people, 2):
            weights[(a, c)] += 1

    names = sorted(set(n_bills) | set(legs))
    with open(PROCESSED_DIR / "nodes.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Id", "Label", "party", "party_membership", "seat_type", "district", "committee",
                    "all_committees", "gender", "start_date", "end_date", "n_bills"])
        for nm in names:
            a = legs.get(nm, {})
            w.writerow([nm, nm, a.get("party", "UNKNOWN"), a.get("party_membership", ""), a.get("seat_type", ""),
                        a.get("district", ""), a.get("committee", ""), a.get("all_committees", ""),
                        a.get("gender", ""), a.get("start_date", ""), a.get("end_date", ""), n_bills.get(nm, 0)])

    with open(PROCESSED_DIR / "edges.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Source", "Target", "Type", "Weight"])
        for (a, c), wt in sorted(weights.items()):
            w.writerow([a, c, "Undirected", wt])

    unknown = [n for n in names if n not in legs]
    print(f"\nDone. {len(bills)} bills, {len(names)} nodes, {len(weights)} edges.")
    if missing:
        print(f"{missing} bills could not be fetched. Run the script again to fill them in.")
    if unknown:
        print(f"Names not matched to the legislator list (check spelling): {unknown}")


if __name__ == "__main__":
    main()
