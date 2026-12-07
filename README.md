# 大王Daily情報戰情室

每日自動彙整台灣財經與房貸信貸情報：中國信託、新青安與政策房貸、房市、貸款、同業動態、金管會、央行、詐騙洗錢盜轉、銀行、股市、AI與資安（金融）；另有法規更新、房貸信貸官方數據、中信 vs 同業公告利率、熱門話題詞雲。

- 免費、免 API 金鑰：GitHub Pages ＋ GitHub Actions
- 排程：每日台北時間 07:00／12:00／18:00（cron `0 23 * * *`、`0 4 * * *`、`0 10 * * *`，UTC），可手動 `workflow_dispatch`
- 來源：Google 新聞 RSS（zh-TW / TW）＋ 金管會、中央銀行官方 RSS
- `fetch_news.py` 依序產生 `data/news.json`、`stats.json`（＋`stats_history.json`）、`bank_compare.json`（中信 vs 同業）、`reg.json`（法規更新）、`hot.json`（詞雲）、`summary.json`（今日摘要，固定規則、不用 AI）；新增「中國信託」新聞區塊；分類與關鍵字在 `config.json`
- 本站為個人資訊彙整，非中國信託或任何金融機構官方網站。新聞彙整自公開來源，版權歸原媒體。

## 啟用 Pages
Settings → Pages → Source: **Deploy from a branch** → Branch: `main` / `/ (root)` → Save。

## 房貸信貸數據面板
`fetch_stats.py` 每日抓取官方公開數據寫入 `data/stats.json`：央行新聞稿附表（五大銀行新承做放款利率與金額、全體銀行購置住宅／建築／消費者貸款餘額）、央行理監事會重貼現率、中國信託官網公開的房貸／信貸公告利率。
只收真實抓到的數字並附期別與來源連結；抓不到就沿用上次成功值（標示日期），從未成功過則顯示「資料暫缺，請見來源」。
解析 `.xls` 需要 `xlrd`、財政部 PDF 需要 `pdftotext`（poppler-utils）；Actions 內都會安裝，免費。

交接與更新紀錄見 [HANDOFF.md](HANDOFF.md)、[CHANGELOG.md](CHANGELOG.md)。
