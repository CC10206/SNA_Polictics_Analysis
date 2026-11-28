# Neo4j（長期專案規劃，尚未實作）

這份文件是跟 Max 之後把專案擴充成 graph 資料庫時的架構規劃，目前 Stage 3 不依賴這裡的任何東西——
現有分析仍然走 `data/processed/*.csv` → `scripts/analyze_network.py`（networkx）這條路徑。

## 為什麼要换成 graph 資料庫

現在的 pipeline 是「先在 Python 裡把立委-立委共同連署次數算成一條加權邊（weight），再存成 edges.csv」。
這個預先聚合的動作會丟掉細節：誰是提案人、誰是連署人、哪個會期、哪種法案類型。之後如果想：

- 比較不同會期的網絡演變
- 分開看「提案人網絡」跟「連署人網絡」
- 用不同的 weight 門檻重新算 betweenness，卻不用重新改 Python 聚合邏輯

都得回頭改 `build_ly_network.py` 重新產生 edges.csv。改用 graph 資料庫，把「立委-議案」的原始關係存進去，
之後要什麼樣的聚合都用查詢語言（Cypher）現場算，不用重新 ETL。

## 技術選型：Neo4j

- Neo4j Desktop（免費）＋ Graph Data Science (GDS) plugin（免費，非商業用途）：degree、betweenness、Louvain
  這幾個 Stage 3 需要的指標，GDS 都有現成演算法（`gds.degree`、`gds.betweenness`、`gds.louvain`），不用自己寫
- Cypher 查詢語言好上手，兩人可以共用存成 `.cypher` 檔的查詢，不用同步 Python 環境版本
- 之後要兩人即時共用同一個資料庫，可以升級成 Neo4j Aura Free（雲端 hosted，免費額度，不需要信用卡）；
  現階段各自在本機 Neo4j Desktop 跑同一份 import 腳本即可，不需要共用 DB

## Graph Model（規劃）

跟現在 CSV 不一樣的地方：**不要預先把立委-立委關係聚合好**，而是存最原始的「立委簽了哪個議案」兩模式關係，
一模式的共同連署網絡改成用 Cypher 現場投影 (projection) 出來。

```
節點：
  (:Legislator {id, name, party, seat_type, district, committee, gender})
  (:Bill {id, name, session, bill_type})
  (:Party {name})
  (:Committee {name})

關係：
  (:Legislator)-[:SIGNED {role: "提案人" | "連署人"}]->(:Bill)
  (:Legislator)-[:MEMBER_OF]->(:Party)
  (:Legislator)-[:SITS_ON]->(:Committee)
```

一模式的「共同連署」網絡（現在 edges.csv 存的東西）變成一條查詢，例如算兩人共同連署數：

```cypher
MATCH (a:Legislator)-[:SIGNED]->(b:Bill)<-[:SIGNED]-(c:Legislator)
WHERE a.id < c.id
WITH a, c, count(b) AS weight
WHERE weight >= 5          // 門檻網，想換門檻改這個數字就好，不用重跑 ETL
RETURN a, c, weight
```

## 匯入流程（之後要做的事，目前還沒寫）

1. 從 `data/raw/bills_raw.json` 另外產生匯入用的 CSV（跟現在 nodes.csv/edges.csv 不同，是未聚合的）：
   - `legislators.csv`、`bills.csv`、`parties.csv`、`committees.csv`（節點）
   - `signed.csv`（立委-議案關係，含 role 欄位）
2. 在 Neo4j 裡建 uniqueness constraint 再用 `LOAD CSV` 匯入（這個資料量，123 位立委、幾千筆法案，
   不需要用到 `neo4j-admin database import` 那種百萬筆等級的大量匯入工具）：
   ```cypher
   CREATE CONSTRAINT FOR (l:Legislator) REQUIRE l.id IS UNIQUE;
   CREATE CONSTRAINT FOR (b:Bill) REQUIRE b.id IS UNIQUE;
   ```
3. 用 GDS 做 `gds.graph.project` 把上面的 Cypher 投影出的一模網絡存成記憶體中的 graph，
   再跑 `gds.betweenness.stream`、`gds.louvain.stream`

## 視覺化

- Neo4j Browser / Bloom：互動式探索（例如重現剛剛「王美惠跨幾筆議案」那種查詢，改成直接點圖）
- 書面報告要放的靜態圖，還是建議從 Neo4j 查詢結果匯出，再用 Python（matplotlib/networkx，
  跟現在 `scripts/build_twomode.py` 一樣的做法）畫出排版乾淨的圖，Bloom 的截圖排版彈性不夠

## 跟現有 CSV pipeline 的關係

`data/processed/*.csv` 不會被取代，仍然是「人類可讀、可以直接丟進 Git diff 看變化」的真實資料來源；
Neo4j 匯入檔是從它／`bills_raw.json` 另外衍生出來的一份，供查詢分析用。
