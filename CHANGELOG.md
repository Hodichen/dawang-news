# CHANGELOG — 大王Daily情報戰情室

時間皆為台北時間（UTC+8）；提交者皆為 Hodichen 帳號（由 Grok Bot 代為提交，依 Hodi 的需求）。Commit 連結：`https://github.com/Hodichen/dawang-news/commit/<sha>`。
（自動更新提交 `Auto-update: …` 由 Actions 產生，不逐筆列出。）

| 日期時間 | 變更 | 原因／提出者 | Commit | 驗證 |
|---|---|---|---|---|
| 2026-12-07 14:35 | 初版：前端、抓取程式、workflow、首批資料；Google 新聞＋金管會／央行官方 RSS，7 個分類 | Hodi 要求建置每日自動更新的財經新聞站 | [e424708](https://github.com/Hodichen/dawang-news/commit/e424708)、[3daf074](https://github.com/Hodichen/dawang-news/commit/3daf074)、[2abe028](https://github.com/Hodichen/dawang-news/commit/2abe028) | Actions 成功、Pages 上線、手機截圖 |
| 2026-12-07 14:45 | 網站更名為「大王Daily情報戰情室」 | Hodi 指定名稱 | [2ef723f](https://github.com/Hodichen/dawang-news/commit/2ef723f) | 線上標題確認 |
| 2026-12-07 14:47 | 改版：分類區塊網格、黏頂跳轉 chips、可展開清單、Morandi 配色 | Hodi 要求更好讀的版面 | [67bc90e](https://github.com/Hodichen/dawang-news/commit/67bc90e) | 手機／桌機截圖 |
| 2026-12-07 15:02 | 新增「中國信託」新聞區塊＋房貸信貸數據面板（央行附表、重貼現率、中信官網公告利率）；綠色主色；Actions 安裝 xlrd | Hodi 為中信房貸信貸主管，要看中信動態與官方數據 | [e9f787d](https://github.com/Hodichen/dawang-news/commit/e9f787d)、[3613679](https://github.com/Hodichen/dawang-news/commit/3613679) | Actions run #2 成功；數據對照央行原表 |
| 2026-12-07 15:18 | 今日摘要列、法規更新區塊、熱門話題（Google 熱搜／PTT／連結卡）、資料面板標示修正（五大銀行≠中信、資料期、流量／存量分組、中信信貸「資料較舊」警示） | Hodi 與 FPAI-MACRO 對資料面板的修正意見 | [e1c2e82](https://github.com/Hodichen/dawang-news/commit/e1c2e82f314445a3aaeb73123cae1ab7c3eb848c)、[7667166](https://github.com/Hodichen/dawang-news/commit/76671668bbb12d7c42b302f512a317ab472636c3) | Actions run #3 成功（15:19 自動更新提交 d594c70），線上頁面可開 |
| 2026-12-07 15:5x | **新聞品質**（FPAI-NEWS）：央行／貸款限台灣（`foreign_rx`＋台灣線索，job log 列出被剔除標題）；中國信託排除「中國信託證券」；股市台積最多 3 則；Google News 視窗 7d→2d（先 24h，不足放寬 48h）；官方 RSS 只收近 7 天且只收相關類型（剔除公債開標、博物館等）；事件層級跨類別去重（依 prio 保留在最相關分類、同事件同類別 ≤3 則、同來源 ≤2 則、官方重訊優先）；Google 新聞連結加 `hl=zh-TW&gl=TW&ceid=TW:zh-Hant`（不還原原文網址，避免繞過）；封鎖 LINE TODAY 討論牆；新增證交所重大訊息 OpenAPI（2891→中國信託，「官方重訊」）| FPAI-NEWS 品質審查（Hodi 轉達） | 見下方「本輪提交」 | 本機執行檢查各類別則數與被剔除標題；線上驗證見下 |
| 同上 | **新分類**：「新青安與政策房貸」「詐騙、洗錢與盜轉」「同業房貸信貸動態」；AI 區塊改名「AI與資安（金融）」並限定 AI＋資安／金融（去除輝達／半導體）；區塊順序依 Hodi 指定 | Hodi 在 widget 選擇新增 | 同上 | 同上 |
| 同上 | **法規來源擴充**：金管會裁罰 RSS（90 天、與銀行／中信體系相關標「重點」）、聯徵中心公告 RSS、金融評議中心 RSS（修正來源 `https://https://` 連結與 `GMT+08:00` 日期格式）；銀行公會仍未接入 | FPAI-NEWS 建議的免費官方來源 | 同上 | 本機與 Actions 日誌 `[法規]` 各來源狀態 |
| 同上 | **資料面板新增（皆對照官方頁面驗證）**：選擇性信用管制現行成數規則卡（第九度，2026/9/18 起，下次理監事會 12/17）、受限貸款第2戶（14.39 億／67.03%）、不動產貸款集中度 33.73%、青安累計撥貸 536,167 戶／2.95 兆與青安3.0 4,603 戶／384 億、M1B 7.08%／M2 7.11%；購屋／建築逾放比（0.08%／0.11%）因無官方機器可讀原檔→「資料暫缺」＋連結；72-2、住宅價格指數→連結 | Hodi／FPAI-MACRO 指標清單 | 同上 | 與央行 xlsx／新聞稿、財政部 PDF 逐值比對相符 |
| 同上 | **圖表**：`data/stats_history.json`（央行附表回填近 12 個月；M1B/M2 由歷年新聞稿 RSS 回填；集中度／青安從今日起累積），資料卡折線（紅點＝最新）、信用管制成數橫條、受限成數／集中度量表 | Hodi 要求資料面板更視覺化 | 同上 | 截圖 |
| 同上 | **中信 vs 同業**：`data/bank_compare.json`＋`fetch_bank.py`；房貸／信貸橫條圖＋表格（最低利率起、額度／成數、費用、資料日期、來源）、央行五大銀行實際承做參考線、「公告／宣傳利率（起），非實際承做」警語；台銀（機器人驗證）、土銀（未公開）標資料暫缺；基準日過舊標 ⚠ | Hodi 要求同業比較 | 同上 | 各行頁面文字逐項比對 |
| 同上 | **熱門話題改為詞雲**（詞庫計數：新聞標題＋Google 新聞／搜尋建議＋PTT home-sale／Loan；不含股市與一般財經），點詞列出相關新聞與討論；Threads／Dcard／靠北中信保留小型連結卡（附不擷取原因）；移除 Google 熱搜榜 | Hodi 要求（原熱門話題太分散） | 同上 | 截圖＋點詞互動 |
| 同上 | **版面**：「新」徽章（24 小時內）、手機每區塊 3 則＋展開、縮小黏頂列、白底標題＋4px 色條；`HANDOFF.md`、`CHANGELOG.md` 建立；workflow 安裝 poppler-utils 並提交新資料檔 | Hodi widget 回覆；Hodi 取消 Google Drive，改用倉庫文件交接 | 見下方「本輪提交」 | 手機／桌機截圖 |
| 2026-12-07 16:10–16:25 | **第三輪（t204u）**：①熱門話題連結卡改為整張可點、標示「點此前往（需登入，無法自動抓取）」；②今日摘要／法規更新改方框磚（桌機 2–3 欄、手機 1 欄，附分類／類型標籤）；③每個新聞區塊頂端加 3 點重點框（`fetch_ai.py`：GitHub Models＋驗證＋規則式退回）——**GitHub Models 已停用，目前全部走規則式退回，不假冒 AI**；④中信 vs 同業每家銀行固定色（圖例、橫條、表格色點一致，中信綠＋外框）；⑤新聞區塊改熱度 Top 3＋展開（桌機手機皆是）、🔥與「N家報導」、版面更緊湊 | Hodi t204u | [6934688](https://github.com/Hodichen/dawang-news/commit/6934688c5b248f49cb5891e22982288e91bdc8b4)、[5d3fcfd](https://github.com/Hodichen/dawang-news/commit/5d3fcfde746ee445faadbd308ea8c152147bcdf8) | Actions run #5、#6 成功（#6 16:18–16:20）；線上 `ai.json`：`status=fallback`，first_error＝`回應不是 JSON（HTTP 200）：'OK'`；截圖 `screenshots-keep/round3-*.png` |
| 2026-12-07 16:40–16:50 | **t208u／t209u**：①移除「靠北中信」連結卡（需特殊登入；hot.json／fetch_hot／前端／HANDOFF 皆移除，只留公開來源與 Threads／Dcard 連結卡）；②**AI 重點改由 ODIN-MASTER 例行任務撰寫**：移除 GitHub Models 呼叫與 workflow 的 `models: read`／`GITHUB_TOKEN`；`fetch_ai.py` 改為「今天且 status=ai 的 ai.json 原封保留，否則寫規則式備援」＋`--validate`；前端 status=ai 時顯示「AI 重點／ODIN AI 彙整，請以原文為準」；HANDOFF 5b 改寫並載明 ai.json schema；首版 AI 重點（11 區塊 ×3 點，generated_by=ODIN-MASTER）由我依當日標題撰寫；③**排程改為每天 3 次**：台北 07:00／12:00／18:00（cron `0 23 * * *`、`0 4 * * *`、`0 10 * * *`），頁尾更新時間文字同步 | Hodi（t208u、t209u、AI 重點核准） | [d4aa492](https://github.com/Hodichen/dawang-news/commit/d4aa4929188d3bae16547e7a13cc4cf553e84979)（程式／workflow／首版 ai.json）＋文件提交（見 git log `Docs:`） | `fetch_ai.py --validate` 通過；Actions run #7 成功；跑完後線上 ai.json 仍為 ODIN 版（status ai、generated_at 16:29:41+08:00，被保留未覆蓋）；hot.json 無 kaobei；頁面顯示「AI 重點／ODIN AI 彙整」與新頁尾。線上截圖 `screenshots-keep/ai-desktop.png`、`ai-mobile.png`（本機保存，未入庫） |

## 本輪提交（2026-12-07 15:4x–15:5x）
- [cf01d69](https://github.com/Hodichen/dawang-news/commit/cf01d69374fe8e848cf67500b2b3eea45e1760e4)：config、fetch_news、fetch_extra、fetch_bank
- [0fe1d16](https://github.com/Hodichen/dawang-news/commit/0fe1d16da18b086fcd38a3e0b243fa23766dfc3d)：fetch_hot、fetch_reg、fetch_summary、fetch_stats
- [a2d96ba](https://github.com/Hodichen/dawang-news/commit/a2d96baf793ebd4296f2f35c34b8df7b14de9003)：index.html、workflow
- 文件提交（HANDOFF／CHANGELOG／README）：見 git log 最新的 `Docs:` 提交；另 `Docs` 提交內含「官方重訊置頂」小修（fetch_news.py）

## 線上驗證（2026-12-07 15:50）
- Actions `Daily News` run #4（[47774743336](https://github.com/Hodichen/dawang-news/actions/runs/47774743336)，由 a2d96ba 觸發，15:47–15:49）成功，含 `apt-get install poppler-utils` 與 `pdftotext` 解析青安 PDF。
- 線上 `data/*.json` 已為 15:48 資料：11 分類各有內容、`twse_ok=true` 且「官方重訊」（2891 台灣人壽資安事件）出現在中國信託區塊、法規 7 個來源 live（銀行公會未接入）、數據卡 22 張（逾放比 missing、72-2／住宅價格指數 linkout、定儲指數 missing）、同業比較 14/18 列有資料（台銀、土銀暫缺）、詞雲 32 詞。
- run #3（7667166，15:18）亦已確認成功（15:19 自動更新提交 d594c70）。
