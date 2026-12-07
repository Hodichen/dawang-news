# 大王Daily情報戰情室

> **2026-12-08｜V3.0 切換規範（優先於下方歷史紀錄）**
> 日常 AI 唯一發布者：`CHATGPT-DAWANG`（ChatGPT）；不再派工 Grok、不新增費用。`consult.json` 的 participants 為 ChatGPT、mode 為「單一 AI 分析」、cross_check.status 為「未發起」。同一 AI 多角色不冒稱獨立多 AI。保留 schema 1/2、原驗收條件、原 Actions 和歷史資料。只有同一台北日、同一 news.updated 版本、兩份 AI 檔案驗證均通過，才可發布。使用單一 Git commit 提交兩份 AI 檔，保留現有 fallback，consult.quality_gate 只能由真實驗證結果填入。發布前檢查最新 news.updated 仍一致，推送後讀回 main 與 Pages 資料比對；未同步不寄 LINE。早午報只於官方上班日推播，晚報不推。LINE 主旨 DAWANG-LINE TEXT YYYYMMDD AM/PM；純文字前兩行 NEWS_UPDATED: <news.updated>、ANALYZED_AT: <consult.analyzed_at>，其餘為摘要；總長不超過 1600 字元。既有 V2.1 說明留作歷史，不可用來要求 Grok 重新執行。切換程式不等同自動化已啟用；Grok 原生排程停用仍需使用者確認。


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

## V2.0 模組（2026-12-07）
每日主管晨報（規則式，非 AI）、房貸／信貸 KPI 儀表板（月增／年增／36 期趨勢，標母體與流量／存量）、政策變更中心＋30 天日曆、同業產品矩陣＋每週快照差異、區域需求數據（買賣移轉、使照、遷入遷出、結婚對數、園區就業、預售屋解約）、資料健康中心、一事件多來源的事件卡、業務重要性（與熱度分開）、AI 重點新鮮度檢查。細節與 `ai.json` schema 見 `HANDOFF.md` 5b／5c。

## V2.1 AI 專家會診（2026-12-07）
首頁最上方「今日 AI 會診結論」：今日五大重點、房貸市場研判、信貸市場研判、同業競爭觀察、分行通路商機、授信風險提醒、主管行動建議、未來值得追蹤的事件；每則 50–150 字，可展開完整研究與來源。揭露列標示實際參與的 AI、分析時間、所依新聞時間、新鮮度、讀了全文或只看標題、交叉查證狀態與品質驗收。只有 Grok 時標「單一 AI 分析」。AI 檔過時或不合格時自動改為「規則式備援（非 AI）」。`data/consult.json` 由 ODIN-MASTER 撰寫，`python fetch_consult.py --validate` 驗收；流程與 schema 見 `HANDOFF.md` 5d。

## 所有權（Ownership）
ChatGPT 與 ODIN 都可修改本倉庫；但 `data/consult.json`、`data/ai.json` 與網站上的 AI 分析文字只由 **ODIN-MASTER** 撰寫（驗收器檢查 `generated_by: "ODIN-MASTER"`）。其他 AI 可改程式、UI、抓取器，不得直接改 AI 結論檔，交叉查證意見經 ODIN Cloud Relay A 回傳後由 ODIN 合併。提交前先讀最新 main，不覆蓋他人變更、不 force push。詳見 `HANDOFF.md` 第 11 節。

## Backlog（P2／P3）
P2：銀行市占（banking65.csv）、逾放比 PDF 自動化、信用卡／現金卡逾放（banking66.csv）、永豐／合庫／華南產品頁、臺北市房價指數（僅臺北）、風險雷達、分行通路情報、定儲利率指數、事件時間軸。
P3：資產融資、知識庫、試算器、9:16 分享卡、列印版、收藏、更多閱讀模式。詳見 `HANDOFF.md` 第 9 節。
