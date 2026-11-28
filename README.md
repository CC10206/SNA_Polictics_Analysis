# SNA_Polictics_Analysis

第 11 屆立法院委員提案共同連署網絡分析。研究問題見 `docs/`（跨黨「橋樑委員」是否集中在小黨籍／區域立委／特定委員會）。

## 目錄結構

```
data/
  raw/         API 原始回應快取（bills_raw.json），不經手動修改，重跑 scripts/build_ly_network.py 會自動續抓
  processed/   清理後的 nodes.csv / edges.csv，供後續分析與未來 Neo4j 匯入使用
scripts/
  build_ly_network.py   從立法院 API 抓法案，產生 data/processed/{nodes,edges}.csv
  analyze_network.py    算 density、degree/betweenness centrality、Louvain community
  build_twomode.py      產生立委-議案兩模式示意圖（outputs/twomode_network.png）
outputs/       分析結果與圖表（可重現，重跑對應 script 即可覆蓋）
docs/          各階段報告、研究問題說明文件
neo4j/         長期專案的 graph 資料庫匯入腳本與 schema（規劃中，見 neo4j/README.md）
```

## 執行順序

```
python scripts/build_ly_network.py      # 只有要重新抓資料才需要跑，很慢(20-40 分)
python scripts/analyze_network.py       # 讀 data/processed/*.csv，輸出統計數字
python scripts/build_twomode.py         # 讀 data/raw + data/processed，輸出示意圖
```

## 資料定義（Stage 2）

| 元素 | 定義 |
|---|---|
| 節點 | 第 11 屆立委 |
| 連結 | 兩人共同出現在同一法案（委員提案、法律案）的提案人或連署人名單 |
| 方向 | 無向 |
| 權重 weight | 兩人共同提案或連署的法案數 |
| 節點屬性 | 黨籍、區域或不分區、委員會 |
