# SNA_Polictics_Analysis

第 11 屆立法院委員提案共同連署網絡分析。研究問題見 `docs/`（跨黨「橋樑委員」是否集中在小黨籍／區域立委／特定委員會）。

## 目錄結構

```
data/
  raw/         API 原始回應快取（bills_raw.json），不經手動修改，重跑 scripts/build_ly_network.py 會自動續抓
  processed/   清理後的 nodes.csv / edges.csv，供後續分析與未來 Neo4j 匯入使用
scripts/
  build_ly_network.py   從立法院 API 抓法案，產生 data/processed/{nodes,edges}.csv
  describe_data.py      期末報告第 II 章與第 V 章的描述統計（法案數、黨團提案、權重分布、資料清理項目），輸出 outputs/data_summary.txt
  analyze_network.py    算 density、degree/betweenness centrality、各組平均（Table 4-1）、Louvain community、modularity Q、E-I index
  plot_network.py       期末報告 Figure 2-1～2-3（權重分布、全網絡、門檻網絡），另輸出 Gephi 用的 network_full.gexf
  build_twomode.py      產生立委-議案兩模式示意圖（outputs/twomode_network.png，Stage 3 使用）
outputs/       分析結果與圖表（可重現，重跑對應 script 即可覆蓋）
docs/          各階段報告、研究問題說明文件
```

## 執行順序

```
pip install -r requirements.txt

python scripts/build_ly_network.py                                  # 只有要重新抓資料才需要跑，很慢(20-40 分)
python scripts/describe_data.py                                     # 描述統計 -> outputs/data_summary.txt
python scripts/analyze_network.py                                   # 中心性、各組平均、Louvain -> outputs/analysis_results.txt
python scripts/plot_network.py --en                                 # Figure 2-1～2-3（英文標籤，與期末報告一致；不加 --en 為中文標籤）
python scripts/build_twomode.py                                     # 兩模式示意圖（Stage 3）
```

報告中的數字與產生它的程式：

| 報告位置 | 程式 | 輸出 |
|---|---|---|
| 第 II 章：資料範圍、黨團提案、權重分布、資料清理、資料品質 | describe_data.py | outputs/data_summary.txt |
| 第 II 章：Figure 2-1～2-3 | plot_network.py --en | outputs/fig_*.png |
| 第 IV 章：社群、橋樑委員、Table 4-1 | analyze_network.py | outputs/analysis_results.txt |
| 第 V 章：民眾黨黨團提案拆解（379 / 310 / 69） | describe_data.py | outputs/data_summary.txt |
| Stage 3：E-I index、modularity Q、KMT–DPP ties | analyze_network.py | outputs/analysis_results.txt |

## 資料定義（Stage 2）

| 元素 | 定義 |
|---|---|
| 節點 | 第 11 屆立委 |
| 連結 | 兩人共同出現在同一法案（委員提案、法律案）的提案人或連署人名單 |
| 方向 | 無向 |
| 權重 weight | 兩人共同提案或連署的法案數 |
| 節點屬性 | 黨籍、區域或不分區、委員會 |
