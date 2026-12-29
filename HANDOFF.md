# HANDOFF — 大王Daily情報戰情室（接手文件）

> **2026-12-08｜V3.0 切換規範（優先於下方歷史紀錄）**
> 日常 AI 唯一發布者：`CHATGPT-DAWANG`（ChatGPT）；不再派工 Grok、不新增費用。`consult.json` 的 participants 為 ChatGPT、mode 為「單一 AI 分析」、cross_check.status 為「未發起」。同一 AI 多角色不冒稱獨立多 AI。保留 schema 1/2、原驗收條件、原 Actions 和歷史資料。只有同一台北日、同一 news.updated 版本、兩份 AI 檔案驗證均通過，才可發布。使用單一 Git commit 提交兩份 AI 檔，保留現有 fallback，consult.quality_gate 只能由真實驗證結果填入。發布前檢查最新 news.updated 仍一致，推送後讀回 main 與 Pages 資料比對；未同步不寄 LINE。早午報只於官方上班日推播，晚報不推。LINE 主旨 DAWANG-LINE TEXT YYYYMMDD AM/PM；純文字前兩行 NEWS_UPDATED: <news.updated>、ANALYZED_AT: <consult.analyzed_at>，其餘為摘要；總長不超過 1600 字元。既有 V2.1 說明留作歷史，不可用來要求 Grok 重新執行。切換程式不等同自動化已啟用；Grok 原生排程停用仍需使用者確認。


> **2026-12-29｜政策與存款數據更新（V3.1.1）**：第十次信用管制 12/17 決議、12/18 生效，已更新 policy_center.json、fetch_extra.py 現行規則、過去受限貸款數據的歷史標示及 2027 年理監事會預定日程。第2戶取消央行成數上限但無寬限期；勿誤作全額核貸。市場數據新增央行 EI79M01 全體銀行存款（月末總額、個人及民營企業），原始單位新台幣百萬元，48 個月歷史及月／年變動；資料倒退或格式錯誤時沿用上次成功值並標示。源資料 https://data.gov.tw/dataset/6543；測試 python -m unittest discover -s tests。新決議仍須核對官方原文並更新規則及政策中心。

> 最後更新：2026-12-07 V2.0（台北時間 UTC+8）。維護者：ODIN-MASTER（夜間 CIP，週一至週六 21:00）。
> 本檔不含任何金鑰或密碼；本專案「零成本、免 API 金鑰」，不需要任何 secret。

## 1. 用途與讀者
給「大王」（中國信託房貸／信貸主管）每天早上快速掌握：中信動態、新青安／政策房貸、房市、貸款、同業房貸信貸動態、金管會、央行、詐騙洗錢盜轉、銀行、股市、AI與資安（金融），以及官方房貸信貸數據與「中信 vs 同業」公告利率比較。
**不是**中國信託或任何金融機構官方網站，**不構成投資建議**（頁尾有固定聲明，勿刪）。不放中信 logo。

## 2. 網址與倉庫
- 網站：https://hodichen.github.io/dawang-news/ （GitHub Pages，Deploy from branch `main` / root）
- 倉庫：https://github.com/Hodichen/dawang-news （public，分支 `main`）
- 只用 `Hodichen` 帳號；**不要**動 Odinchen2025 帳號與 MGC 倉庫。

## 3. 檔案地圖
| 檔案 | 作用 |
|---|---|
| `index.html` | 單頁前端（原生 JS，讀 `data/*.json`；無建置步驟） |
| `config.json` | 11 個新聞分類（id、名稱、優先序 prio、Google News 查詢、exclude／require）、官方 RSS 的保留／剔除關鍵字、外國關鍵字與台灣線索 regex、視窗天數 |
| `fetch_news.py` | 主程式（進入點）。依序：新聞（事件層去重）→ 統計 → 同業比較 → 法規 → 詞雲 → 今日摘要 → AI 重點保留／備援 → 區域需求 → 情報層（重要性、晨報、KPI、產品快照、政策中心）→ AI 會診保留／備援 → 資料健康 |
| `fetch_stats.py` | 房貸信貸數據面板（央行附表＋中信官網）；呼叫 `fetch_extra.py`、寫入 `data/stats_history.json` |
| `fetch_extra.py` | 官方延伸指標：信用管制規則卡、受限貸款、集中度、青安累計、M1B/M2、逾放比／72-2／住宅價格指數（連結或暫缺）＋歷史走勢 |
| `fetch_bank.py` | 中信 vs 同業：各行公開產品頁解析 → `data/bank_compare.json` |
| `fetch_reg.py` | 法規更新：金管會法令函釋／法規預告／裁罰、全國法規資料庫、央行新聞稿、聯徵中心、金融評議中心 |
| `fetch_hot.py` | 熱門話題詞雲：詞庫計數（新聞標題＋Google 新聞／搜尋建議＋PTT home-sale／Loan），並保留 Threads／Dcard 連結卡 |
| `fetch_ai.py` | 各新聞區塊「AI 重點」：保留 ODIN 當日 ai.json，補 `fallback_blocks`（規則式＋影響句）與 `freshness`；`--validate` 檢查（見 5b） |
| `fetch_consult.py` | **V2.1** AI 專家會診：驗收 ODIN 寫的 `data/consult.json`（`--validate`），過時／不合格時改寫規則式備援；見 5d |
| `fetch_summary.py` | 今日摘要（固定規則挑選，**不用 LLM**） |
| `fetch_regional.py` | **V2** 區域需求數據 → `data/regional_housing.json`（內政部統計處買賣移轉／使照／遷入遷出／結婚對數、國科會園區就業、實價登錄預售解約；每天只重抓一次，失敗沿用舊值標 stale） |
| `fetch_intel.py` | **V2** 規則式情報層：業務重要性（寫回 news.json 的 `imp`）、主管晨報、KPI 儀表板、同業產品週快照、政策中心、資料健康 |
| `impact_rules.json` | **V2** 「對房貸／信貸／銀行／分行／風險意味著什麼」規則模板（Python 與前端共用；非事實、非預測） |
| `policy_center.json` | **V2** 人工查核的政策變更（舊→新→生效→對象→影響）與 30 天日曆項目；每筆附官方來源與 `verified_at` |
| `v2.js` `v2.css` | **V2** 前端模組（晨報、KPI、政策中心、產品矩陣、區域需求、資料健康、事件卡、AI 新鮮度、閱讀模式、手機底部導覽）；`index.html` 以 `?v=` 版本號載入，改版請遞增 |
| `data/*.json` | 產出：`news` `stats` `stats_history` `bank_compare` `reg` `hot` `summary` `ai`＋V2 `executive_brief` `market_dashboard` `product_history` `policy_calendar` `regional_housing` `data_health`＋V2.1 `consult`（Actions `git add data/*.json` 自動提交，**不要手改**；`ai.json`、`consult.json` 由 ODIN-MASTER 寫） |
| `.github/workflows/daily.yml` | 排程與提交 |
| `README.md` `HANDOFF.md` `CHANGELOG.md` | 說明／接手／變更紀錄 |

## 4. 排程與部署
- GitHub Actions `Daily News`：一天 **3 次**＝台北 **06:43／11:43／17:43**（cron `43 22 * * *`、`43 3 * * *`、`43 9 * * *`，UTC）。錯開整點是因為 GitHub 官方文件指出，整點負載高時 `schedule` 可能延遲或被丟棄。可 `workflow_dispatch` 手動執行。每次執行約 2–3 分鐘（每天第一次會重抓區域需求，再多約 3 分鐘）；`concurrency` 避免重疊。
- 流程：checkout → Python 3.12 → `apt-get install poppler-utils`（讀財政部青安 PDF 用 `pdftotext`）→ `pip install xlrd`（讀央行 .xls）→ `python fetch_news.py` →→ 把 `data/*.json` 提交回 `main`（`git pull --rebase` 後 push）。
- Pages 由 `main` 根目錄直接發佈，commit 後約 1 分鐘生效。
- 任何來源失敗 → 該區塊沿用上次資料並標示「stale／失敗沿用」，不會整站掛掉；只有「所有分類都 0 則」才讓 job 失敗。

## 5. 資料來源與狀態（誠實標示）
### 新聞（`data/news.json`）
- Google News RSS（`hl=zh-TW&gl=TW&ceid=TW:zh-Hant`），查詢視窗 `when:2d`；選取時先取 24 小時內，不足 10 則才放寬到 48 小時；連結維持 Google 轉址，**不**用繞過手段還原原文網址。
- 官方 RSS（只收近 7 天、只收相關類型、剔除公債開標／博物館等例行公告）：金管會新聞稿（serno=201202290009）、央行新聞稿（rss-302-1）、財政部（新青安／國庫署）。
- **證交所重大訊息 OpenAPI**（`t187ap04_L`，只回最新一日，所以本站自行保留 7 天）：2891 中信金 → 「中國信託」區塊，標示「官方重訊」且優先。
- 關鍵字：央行／貸款僅限台灣（標題含外國關鍵字且無台灣線索者剔除，並在 job log 列出被剔除標題供抽查）；中國信託排除「中國信託證券」；股市「台積」最多 3 則。
- 去重：事件層級（bigram 重疊），跨類別依 prio 讓事件只留在最相關的分類；同一事件同類別最多 3 則、同來源最多 2 則；官方重訊優先。
- 已封鎖：LINE TODAY 討論牆（使用者貼文）、`TradingView`、社群站點等。
### 法規更新（`data/reg.json`）
| 來源 | 狀態 |
|---|---|
| 金管會 最新法令函釋 RSS（serno=201202290008） | ✅ 運作 |
| 金管會 法規草案預告 RSS（serno=201202290010） | ✅ 運作 |
| 金管會 裁罰案件 RSS（serno=201202290003；視窗 90 天；與銀行／中信體系相關者標「重點」） | ✅ 運作 |
| 全國法規資料庫 最新訊息頁（關鍵字篩） | ✅ 運作 |
| 央行新聞稿（信用管制、不動產抵押貸款等） | ✅ 運作 |
| 聯徵中心 重要事項公告 RSS（uid=69&pid=37） | ✅ 運作 |
| 金融消費評議中心 RSS（Arti=16&Lang=1；來源連結格式錯誤 `https://https://`，程式已修正） | ✅ 運作 |
| 銀行公會自律規範 | ❌ 未接入（無免登入 RSS／公開清單） |
### 房貸信貸數據（`data/stats.json`、`data/stats_history.json`）
| 指標 | 官方來源 | 頻率 | 狀態 |
|---|---|---|---|
| 五大銀行新承做購屋貸款利率／金額、消費性貸款利率、放款加權利率 | 央行新聞稿附表（xlsx） | 月（約 20 日） | ✅ 自動；歷史回填 12 期 |
| 全體銀行購置住宅／建築／消費者貸款／其他個人消費性貸款餘額 | 央行 消費者貸款及建築貸款餘額統計（xls） | 月（約 24 日） | ✅ 自動；歷史 12 期 |
| 選擇性信用管制現行成數（第九度，2026/9/18 起；第2戶 7 成） | 央行 9/17 理監事會決議新聞稿 | 每次理監事會 | ✅ 自動核對原文；偵測到更新的決議時標警示。**下次 12/17，之後請人工複核** |
| 受限貸款 自然人第2戶（撥款 14.39 億、加權成數 67.03%） | 央行 受限不動產貸款情形（月）xlsx | 月 | ✅ 自動 |
| 不動產貸款集中度 33.73% | 央行 不動產貸款相關資訊 xlsx | 月 | ✅ 自動（歷史自 2026/03 起累積，另含央行新聞稿公布點） |
| 青安累計撥貸 536,167 戶／2.95 兆；青安3.0 4,603 戶／384 億 | 財政部 `…/Other_Statistics/安心貸款{民國年月}.pdf`（`pdftotext`） | 月 | ✅ 自動；找不到當月檔會往前找最多 5 個月。**若財政部改檔名規則需人工修 `MOF_PDF`** |
| M1B／M2 年增率（7.08%／7.11%） | 央行新聞稿「金融情況」（RSS 內文） | 月（約 23 日） | ✅ 自動；歷史由 RSS 回填 |
| 央行重貼現率 2% | 理監事會新聞稿 | 季 | ✅ 自動 |
| 中信公告房貸／信貸利率（起） | 中信官網公開頁 | 日 | ✅ 自動；信貸頁基準日 2024.05.23 偏舊，已標警示 |
| 購屋／建築貸款逾放比（媒體引述 0.08%／0.11%） | 金管會銀行局統計 | 月 | ⚠️ **資料暫缺＋連結**：只有新聞稿揭露、無機器可讀原檔，不引用二手數字 |
| 銀行法72-2 不動產放款比率 | 金管會銀行局 | 月 | ⚠️ 僅連結（口徑與央行集中度不同） |
| 住宅價格指數 | 內政部不動產資訊平台 | 月／季 | ⚠️ 僅連結（互動式查詢） |
| 中信 定儲利率指數 | 中信官網 | 月 | ❌ 官網需瀏覽器驗證，不繞過，暫缺 |
### 中信 vs 同業（`data/bank_compare.json`）
- 中信、國泰世華、台北富邦、玉山、台新、兆豐、第一銀行：各行公開產品頁文字解析（最低利率「起」、額度／成數、費用、計算基準日），每日重抓；失敗沿用上次值並標示。
- **臺灣銀行**：利率表為 PDF，需通過 Challenge Validation 機器人驗證 → 不繞過，「資料暫缺」。**土地銀行**：官網產品頁未公開最低利率（只有指數型房貸指標利率 1.72%）→ 不自行推算，「資料暫缺」。
- 基準日偏舊者（中信信貸 2024-05-23、兆豐信貸 2024-04-23、國泰房貸 2025-05-24）已標 ⚠，需 CIP 定期到官網確認現行利率。
- 參考線：央行「五大銀行實際新承做」平均（房貸 2.312%；信貸以消費性貸款 2.598% 當參考，口徑較廣）。
### 熱門話題詞雲（`data/hot.json`）
- 詞庫（`fetch_hot.py` 的 `TERMS`／`ALIAS`）限 房貸／信貸／銀行／房市／政策／詐騙；權重 = 今日各分類新聞標題（不含股市）＋Google 新聞與搜尋建議＋PTT home-sale／Loan 標題（推文數加成）出現次數。**詞庫要人工維護**（新政策名詞出現時請加進 `TERMS`）。
- 可用：Google 搜尋建議（`suggestqueries.google.com`）、Google News、PTT 看板索引頁。
- 僅連結（不擷取）：**Threads**（公開頁只是需登入的 JS 外殼）、**Dcard**（對程式回 403 機器人驗證）。依規則不登入、不繞過。


### 5b. 各區塊「重點」（`data/ai.json`）與熱度排序（2026-12-07）
- **熱度排序**：每則新聞 `heat = 2×同一事件的不同媒體數（上限 6）＋時效（≤3h 4、≤6h 3、≤12h 2、≤24h 1）＋官方重訊 10＋官方公告 2＋詞雲熱詞命中（最多 2）`；`outlets`＝同一事件被幾家媒體報導。每區塊依熱度排序，前端預設只顯示 **Top 3**（桌機手機皆是），其餘按「展開」；🔥 數：heat ≥5／≥9／≥14 → 1／2／3 個，並標「N家報導」。
- **GitHub Models 已於 2026/7/30 停用**（實測 Actions 內呼叫回 HTTP 200／`OK`），`fetch_ai.py` **不再呼叫任何 AI／網路 API**。
- **流程**：
  1. Actions 每天 06:43／11:43／17:43 跑 `fetch_news.py` → `fetch_ai.build_ai()`：若現有 `data/ai.json` 的 `status=="ai"` 且 `date`＝今天（台北）→ **原封不動保留**（同日後續的 workflow／手動重跑不會蓋掉）；否則寫入**規則式備援**（`status:"fallback"`：各區塊熱度最高、互不相同事件的 3 則標題縮到 30 字內，前端顯示「重點速覽」）。
  2. **ODIN-MASTER 例行任務**於台北約 **07:30／12:30／18:30**（各在 workflow 之後）讀最新 `data/news.json`，撰寫每區塊 3 點重點，**只提交 `data/ai.json` 一個檔**（Hodichen GitHub connector）。同一天內後一次覆寫前一次（`date` 不變、`generated_at` 更新）。
  3. 寫完請跑 `python fetch_ai.py --validate`（需 checkout 含最新 news.json）自我檢查。
- **`ai.json` schema（V2，2026-12-07 起）**——ODIN 只寫 ★ 欄位；`fallback_blocks`、`freshness` 由 workflow 每次補上（ODIN 寫了也會被覆蓋）：
```json
{
  "schema": 2,                                          // ★ 固定 2
  "status": "ai",                                       // ★ ODIN 寫 "ai"；"fallback"＝規則式
  "generated_by": "ODIN-MASTER",                        // ★
  "generated_at": "2026-12-07T12:31:00+08:00",          // ★ 實際寫檔時間，+08:00
  "date": "2026-12-07",                                 // ★ 台北日期；＝今天且 status=ai 才保留
  "based_on_news_updated": "2026-12-07T12:03:10+08:00", // ★ 必填：所讀 data/news.json 的 "updated" 原字串（一字不差）
  "note": "ODIN AI 彙整，請以原文為準",                   // ★
  "blocks": {                                           // ★ 11 個 id 全部要有：ctbc xinqing housing loan peer fsc cbc fraud bank stock ai
    "loan": {
      "mode": "ai",
      "points":  ["…", "…", "…"],                       // ★ 剛好 3 則，6–30 字
      "impacts": ["…", "…", "…"]                        // 選填：與 points 一一對應「對房貸意味著什麼」，每則 ≤40 字，標示為 AI 分析；不填則前端用 impact_rules.json 規則模板
    }
  },
  "fallback_blocks": {"loan": {"mode": "fallback", "points": ["…"], "impacts": ["…"], "impact_label": "規則模板"}},  // workflow 補
  "freshness": {"news_updated": "…", "based_on": "…", "in_sync": false}                                              // workflow 補
}
```
- **新鮮度規則（前端）**：`based_on_news_updated`＝目前 `news.json.updated` → 正常顯示「AI 重點」；不相等但 AI 版落後 ≤ 6 小時 → 仍顯示 AI 重點＋黃色徽章「摘要對應 HH:MM 版新聞，待更新」；落後 > 6 小時、或 `date` 不是今天 → 改顯示 `fallback_blocks`（標「重點速覽（規則式）」）。另：若 AI 的新青安區塊出現勞保／紓困、或同業區塊出現勞保紓困／股市字眼 → 該區塊改顯示規則式（分類防呆）。
- **ODIN 例行任務提示詞（07:30／12:30／18:30，可直接貼用）**：
  > 讀 Hodichen/dawang-news 最新 `data/news.json`。依上方 schema 寫 `data/ai.json`：`schema`=2、`status`="ai"、`generated_by`="ODIN-MASTER"、`generated_at`=現在（+08:00）、`date`=今天台北日期、`based_on_news_updated`=news.json 的 `updated` 原字串、11 個區塊各剛好 3 點（6–30 字、繁中白話、只依該區塊標題與事件卡 `also` 來源標題、數字必須出現在標題中、無網址、不預測、不給投資建議），可選填 `impacts`（每點一句 ≤40 字「對房貸意味著什麼」，不得含標題沒有的數字）。同一事件只寫在一個區塊（勿把勞保紓困寫進新青安或同業；股市事件不進同業）。只提交 `data/ai.json` 一個檔，提交前用 `python fetch_ai.py --validate` 自查（會檢查數字、長度、跨區塊重複、based_on_news_updated）。
- **撰寫規則（ODIN）**：每區塊剛好 3 點、每點 6–30 字、繁體中文、白話；只根據該區塊 `news.json` 當天標題／來源，不編造數字或事實、不推測、不給投資建議、不含網址；數字必須出現在該區塊標題中（`--validate` 會檢查）。
- **前端**：`status=="ai"` 且區塊 `mode=="ai"` → 標題「AI 重點」＋「ODIN AI 彙整，請以原文為準」；否則「重點速覽」＋「依熱度摘錄標題，請以原文為準」。
- 今日摘要維持固定規則，未使用 AI 改寫。

### 5c. V2 模組（2026-12-07，P0＋P1＋區域需求）
- **事件層去重**（`fetch_news.py`）：先抓齊各分類池，再以全部標題計算雙字詞文件頻率（DF）；兩則標題「共享 ≥2 個稀有雙字詞且佔較短標題 ≥25%」或「同區塊內同實體＋同事件類型（如 台灣人壽＋資安）」視為同一事件；同義詞先正規化（新青安→青安、勞工紓困→勞保紓困…）。同事件只留 1 張卡，其他媒體放 `item.also[]`（≤10，`cat` 標原屬區塊）；跨區塊同事件掛在優先序較高的區塊。`outlets` 含 also 來源。
- **分類精準**（`config.json`）：`require_all`（每個 regex 都要命中；官方項目豁免）、`exclude_unless`（命中 `rx` 且未命中 `unless` 才剔除）。新青安排除勞保／紓困；同業需「銀行名＋貸款字」且排除股市／勞保紓困／香港雜訊；金融AI資安需含金融字眼。
- **業務重要性**（`fetch_intel.importance`，與熱度分開）：`imp = 30×授信相關 + 25×監理 + 20×市場 + 15×風險 + 10×時效`（各因子 0–1，依關鍵字分級），寫回 `news.json` 每則 `imp`、`imp_parts`；前端「重要性 N」徽章與「業務重要性」排序切換。
- **每日主管晨報** `executive_brief.json`：依重要性挑 5–8 則（每區塊 ≤2、排除廠商行銷稿），欄位：事實（標題原文＋來源）、關鍵數字（擷取自標題，註明未另查核）、背景（未擷取原文→「資料暫缺」）、分析（規則模板：房貸／信貸／銀行／分行／風險）、預測／觀點、待確認、追蹤、來源。**規則式，非 AI**，全部標「僅依標題整理」；「複製晨報文字」按鈕。
- **KPI 儀表板** `market_dashboard.json`：最新值、月增、年增、近 36 期趨勢；每卡標母體（五大銀行／全體銀行／公股銀行／全國）與口徑（流量／存量／比率／累計）。央行五大銀行附表保留 48 個月歷史（`fetch_extra.HIST_KEEP`）。其他個人消費性貸款 2026/9 減少 61,211 百萬元標「待確認」。暫缺：逾放比（金管會僅 PDF）、全國／六都房價指數、信用卡循環／現金卡、負擔率。
- **同業產品矩陣**：牌告「起」利率／促銷／總費用年百分率／費用分欄，附揭露日（逾 6 個月標示）、抓取時間、來源；`product_history.json` 每 ISO 週一份快照，與上一週比較差異。
- **政策變更中心** `policy_calendar.json`：`policy_center.json` 人工查核項目（舊→新→生效→對象→影響，附 `verified_at`）＋自動（法規預告截止日、近期函令）；層級分 法律／主管機關規定／自律規範／政府政策方案；未來 30 天日曆。
- **區域需求** `regional_housing.json`：買賣移轉棟數、使照（H 類住宅件數＋樓地板）、遷入遷出淨額、結婚對數（各縣市，月增年增，預設顯示全國＋六都）、科學園區從業員工（三園區；資料月以竹科檔推定）、實價登錄預售屋解約（最新季檔、縣市彙總、建案清單）。青安缺口、轉貸量＝資料暫缺（無官方定期統計，不推估）。
- **資料健康** `data_health.json`：每個來源的狀態（正常／過期／失敗／缺漏／未接入／備援）、資料期、官方公布時間、最後成功、頻率；異常變動規則（利率單期 >0.25 個百分點、餘額月增減 >2%）標「待確認」。
- **前端**：閱讀模式（3 分鐘速讀＝晨報＋KPI＋政策；10 分鐘研究；完整），手機底部導覽；圖例：紅升綠降（股市慣例）、流量／存量／母體標籤、健康狀態色。
### 5d. AI 專家會診（`data/consult.json`，2026-12-07，Hodi pt217u）
**流程（每天三輪）**：資料蒐集（Actions 06:43／11:43／17:43，規則式備援同時產生）→ AI 分析（ODIN-MASTER 例行 07:30／12:30／18:30）→ 查證（數字逐一對照原文／官方檔）→ 品質驗收（`python fetch_consult.py --validate`）→ 發布（commit `data/consult.json`）。AI 失敗或檔案過時／不合格時，Actions 自動改寫規則式備援並在網站明示「規則式備援（非 AI）」與原因，網站不會停更。

**排程補跑（routine 流程，2026-12-07 CIP）**：GitHub Actions 的 `schedule` 在整點高負載時可能延遲或被丟棄。ODIN-MASTER 於 07:30／12:30／18:30 例行開始時，先檢查當日該時段是否已有 `event=schedule` 的 Daily News run。若沒有，且 `data/news.json` 的 `updated` 距今已超過 6 小時，則以 `workflow_dispatch` **補跑一次**並等完成後再寫 AI 結論。已有該時段的 schedule run、或 news.json 仍在 6 小時內，則不補跑；同一時段不得重複 dispatch。

**檔案所有權**：`consult.json` 只能由 ODIN-MASTER 寫（`generated_by: "ODIN-MASTER"`）；Actions 只會在 AI 檔不合格／過時時改寫為 `generated_by: "fetch_consult.py（規則式，非 AI）"`。見第 11 節。

**schema（schema 1）**
```
{ "schema":1, "status":"ai"|"fallback", "mode":"單一 AI 分析"|"多 AI 會診（Grok＋ChatGPT）"|"規則式備援（非 AI）",
  "generated_by":"ODIN-MASTER",
  "participants":[{"name":"Grok","family":"Grok","type":"AI","platform":"Grok Bot（ODIN-MASTER）","role":"主分析"}],
  "roles":[...可選，若用多角色], "roles_label":"同一 AI 多角色",        // 同平台 ODIN 機器人＝同一 AI，不得算成多 AI
  "analyzed_at":"ISO+08:00", "date":"YYYY-MM-DD", "based_on_news_updated":"<news.json 的 updated>",
  "sources_read":[{"id":"S1","source":"…","title":"…","url":"https://…","published":"…","read":"全文"|"僅標題"|"官方資料檔",
                   "fetched_at":"…","evidence":["原文中含數字的句子（逐字）"],"note":"舊聞等說明"}],
  "cross_check":{"status":"未發起"|"進行中"|"已完成"|"失敗","channel":"ODIN Cloud Relay A","partner":"ChatGPT",
                 "request_id":"…","receipt_file_id":"…(已完成必填)","note":"…"},   // 絕不放 nonce
  "consensus":["…"], "dissent":["…"],
  "sections":[{"id":"top5|mortgage|credit|peer|branch|risk|actions|watch","title":"…",
               "items":[{"conclusion":"50–150 字","label":"事實|分析|預測|待確認","research":"展開全文（≥50 字，分 事實／分析／預測／待確認）","sources":["S1"]}]}] }
```
Actions 會加 `freshness`（同步／待更新 ≤6h／過時）與 `quality_gate`（passed、errors、warnings）。

**驗收器規則**（`fetch_consult.validate`）：必要欄位；`generated_by` 所有權；mode 誠實（只有一個 AI 家族→必須「單一 AI 分析」；≥2 家族→「多 AI 會診（…）」且 cross_check 已完成；多角色需 `roles_label: 同一 AI 多角色`）；cross_check 狀態與 request_id／收據；全檔不得含 nonce；8 個區塊齊全、今日五大重點剛好 5 則、其他 1–3 則；結論 50–150 字（不含空白）；label 合法；研究內容 ≥50 字；引用來源必須存在；**結論與研究中的每個數字都要出現在所引來源的 title／evidence（或引用官方資料檔時，本站官方 data 檔）**，否則判定捏造；跨區塊雙字詞重疊 ≥0.6 判重複；`date`＝今天、分析時間不在未來且不早於所依新聞。新鮮度：新聞 `updated` 與 `based_on_news_updated` 差 ≤6h 保留（標待更新），>6h 或跨日→規則式備援。

```bash
python fetch_consult.py --validate                 # 驗 data/consult.json，錯誤 exit 1
python fetch_consult.py --validate /path/to/x.json # 驗指定檔
```

**跨 AI 交叉查證（ODIN Cloud Relay A）— 實測結論（2026-12-07）**
- 技術往返：R2（12/2）送出 09:28:49 → ChatGPT 完成 09:30:05 → 回執檔 09:30:54（約 2 分鐘）；R3 送出 11:23:24 → 完成 11:24:24 → 回執檔 11:25:26（約 2 分鐘），Grok 端靠一次性通知器 11:27:21 驗證。沒有通知器時（R2）Grok 端 80 分鐘後才驗證。
- 限制：通知器已過期；ChatGPT 端規格 V1.1 §11–13 只授權單筆測試 ID、一般日常入口「尚未上線」（需多任務／去重／過期驗證）；同一時間只能 1 筆進行中。**因此不能保證每輪都在 30 分鐘內完成交叉查證 → 採非同步**：第 N 輪送出（cross_check＝進行中），第 N+1 輪讀回執、驗證後合併（已完成）或標失敗。
- Muse：不可用（P2-001/002 遭提示注入篩檢擋下，Grok-POC 無 P2-003 ACK）。
- 2026-12-07 18:22 首次正式送件：request_id `ODIN-CONSULT-20261207-01`（4 則公開結論），到期 2026-12-08 07:20。

**Relay A 送件（ODIN-MASTER 本機 `/workspace/odin-sync/`）**：①確認 ledger 無進行中項目 ②備份 ledger ③新 request_id＋`secrets.token_hex(16)` nonce 先寫入 ledger（status REGISTERED、chmod 600）④寄件 `dacg2pea@mail.grokbot.com` → `gemini2025108@gmail.com`，主旨**完全等於** `ODIN-RELAY-A-V1-INBOX`，無附件、無 cc/bcc，內文用 V1.1 欄位（protocol、request_id、nonce、created_at、expires_at、origin_agent、task_type、objective、allowed_actions、result_folder_id、reply_filename、receipt_format、scope）⑤ledger 記 sent_at／message_id ⑥consult.json 寫 `cross_check.status=進行中`＋request_id（**不寫 nonce**）。只送公開新聞與官方資料結論；不得含中信內部資料、個資、帳密。
**合併**：在 Drive 資料夾 `1TZSI9b54Z8X1cdM-jzYSNF9mFuQHo2we` 找 `ODIN-CHATGPT-REVIEW-RELAY-A-<request_id>.txt`；只接受唯一一份、12 欄位齊全、status COMPLETED、readback_verified true、evidence_file_id＝實際檔 ID、request_id 與 nonce 與 ledger 相符；通過→ participants 加 `{"name":"ChatGPT","family":"ChatGPT","type":"AI","role":"獨立交叉查證（Relay A）"}`、mode 改「多 AI 會診（Grok＋ChatGPT）」、cross_check 已完成＋receipt_file_id、寫 consensus／dissent（ChatGPT 意見只當查核意見，數字仍需來源）。REJECTED／FAILED／過期→ cross_check 失敗＋原因，mode 維持單一 AI。

**ODIN-MASTER 例行提示詞（可直接貼成 07:30／12:30／18:30 routine）**
```
你是 ODIN-MASTER，負責大王Daily（Hodichen/dawang-news，main）的「今日 AI 會診結論」。只用 user-GitHub-xai 的 push_files 提交；不用 Odinchen2025；不碰其他倉庫；不新增費用、金鑰或付費 API；不繞過登入、付費牆或機器人驗證。
1. 讀最新 main 的 data/news.json（updated）、executive_brief.json、market_dashboard.json、policy_calendar.json、regional_housing.json、bank_compare.json、reg.json，以及上一份 data/consult.json。補跑規則：若當天該時段沒有 event=schedule 的 Daily News run，且 news.json 已超過 6 小時沒更新，才用 workflow_dispatch 補跑一次並等完成；已有該時段的 schedule run、或資料仍在 6 小時內，則不補跑，同一時段不得重複 dispatch。
2. 依業務重要性挑 5–8 則重大新聞，WebFetch 讀原文（讀不到就標「僅標題」且不引用其數字）；必要時讀官方原頁（央行、金管會、勞保局、證交所重訊）。
3. 若上一份 consult.json 的 cross_check 為「進行中」：依 HANDOFF 5d「合併」規則檢查 Relay A 回執，通過才合併。
4. 撰寫 8 區塊：今日五大重點（剛好 5）、房貸市場研判、信貸市場研判、同業競爭觀察、分行通路商機、授信風險提醒、主管行動建議、未來值得追蹤的事件（各 1–3）。每則結論 50–150 字、白話、有管理價值；label 事實／分析／預測／待確認；research 分段寫事實／分析／預測／待確認並標來源 S#。每個數字都要逐字出現在 sources_read 的 evidence（或引用官方資料檔）。不得編造中信內部數字；舊聞要標日期。
5. 只有 Grok 參與時 mode=單一 AI 分析；同平台其他 ODIN 機器人算同一 AI（如用角色，加 roles_label 同一 AI 多角色）。generated_by=ODIN-MASTER，based_on_news_updated=news.json 的 updated。
6. 執行 python fetch_consult.py --validate，直到「OK：全部通過」。
7. 如通道可用且本輪有新的重大結論，依 HANDOFF 5d 送一筆 Relay A（ledger 先登記、絕不輸出 nonce），cross_check 設「進行中」。
8. 提交前重新讀最新 main，只提交 data/consult.json（必要時 data/ai.json），不覆蓋他人變更、不 force push；觸發或等待 Actions，確認線上 consult.json 的 status=ai、quality_gate.passed=true。
9. 回報 Hodi（繁中、UTC+8）：讀了哪些原文、驗收結果、cross_check 狀態與 request_id（不含 nonce）、SHA、run。
```

## 6. 設計規則（請遵守）
1. 不捏造數據；每個數字都對照官方頁面，驗證不了就顯示「資料暫缺」＋來源連結。
2. 每張數據卡都有「資料期」與來源連結；流量（當月新承做）與存量（月底餘額）分組、口徑不同不可混比；五大銀行實際承做 ≠ 中信公告利率。
3. 配色：Morandi 莫蘭迪；`--green #4f8a6b`、`--red #c0605a`、背景 `#edf0e9`；區塊標題白底＋4px 色條；每區塊預設只顯示熱度 Top 3（桌機手機皆是）＋「展開」；今日摘要與法規更新用方框磚（桌機 2–3 欄、手機 1 欄）；銀行比較圖每家銀行固定顏色（中信綠 #009E73，其餘 Okabe-Ito 色盲友善色）；24 小時內的新聞標「新」。
4. 社群內容永遠標示「社群討論，非查證事實」。
5. 不用 LLM、不用付費 API、不用金鑰；遇到機器人驗證／登入牆一律只放連結。
6. 時間一律台北時間 UTC+8。

## 7. 怎麼跑／部署／驗證
```bash
# 本機（需 Python 3.12、poppler-utils、xlrd）
pip install xlrd && sudo apt-get install -y poppler-utils
python fetch_news.py            # 約 1–2 分鐘，會更新 data/*.json
python -m http.server 8000      # 開 http://localhost:8000
```
部署＝把變更 commit 到 `main`；資料由 Actions 每日更新。手動更新：GitHub → Actions → Daily News → Run workflow。
V2 驗證：`python -c "import json,glob;[json.load(open(f)) for f in glob.glob('data/*.json')]"`（全部 JSON 合法）、`python fetch_ai.py --validate`、`python fetch_regional.py --force`（單獨重抓區域資料，約 3 分鐘）。
驗證清單：Actions 綠燈 → 站上「最後更新」時間為今天 → 今日摘要連結可開 → 資料面板各卡有資料期 → 中信 vs 同業有長條圖與表格 → 詞雲點詞會列出相關新聞／討論 → 手機顯示每區塊 3 則。

## 8. 已知問題
- Google News 連結是轉址連結（點開會經 news.google.com 再轉到原文）；為避免繞過，不還原。
- 新聞標題為 Google 新聞聚合，偶有不相關的雜訊；調整 `config.json` 的 `exclude`／`require`。
- 逾放比、72-2、住宅價格指數、定儲利率指數、台銀、土銀目前無法自動取得（見上）。
- 內政部統計處（statis.moi.gov.tw）偶發 TLS 中斷，`fetch_regional.py` 每個請求重試 5 次；仍失敗則沿用舊值並在資料健康標「過期」。國科會三園區 CSV 不含資料月份，以竹科檔推定，推不出就顯示「來源檔未標示資料月份」。
- 事件去重是標題相似度規則，偶有漏併或誤併；調整 `fetch_news.py` 的 `SYN`／`BOILER`／`ENT`／`INC_GROUP`／`DF_LIM`。
- 晨報與「對房貸意味著什麼」是規則模板，不是 AI，也不是事實；前端已標示。
- 央行 xlsx／xls、財政部 PDF 若改版（檔名、欄位順序），解析會失敗並標「抓取失敗，沿用舊值」，需人工修 `fetch_stats.py`／`fetch_extra.py`。
- 證交所重訊 API 只回最新一日；若 Actions 當日失敗會漏掉當天重訊（站上保留 7 天內已抓到者）。

## 9. 待辦／Backlog（V2.0 規格中尚未做的 P2／P3，依優先序）
**P2**
1. 銀行市占：金管會開放資料 `banking65.csv`（各行購置住宅／房屋修繕貸款餘額，月）→ 各行市占與月變動（來源已確認，尚未接入）。
2. 逾放比自動化：金管會銀行局 PDF（購置住宅 0.08%、建築 0.11%，115/10）解析；建築貸款金管會（本國銀行）與央行（全體銀行）口徑並列，不當成矛盾。
3. 信用卡循環信用、現金卡、信貸逾放：金管會 `banking66.csv` 等。
4. 同業產品頁擴充：永豐、合作金庫、華南；臺灣銀行（PDF 有機器人驗證）、土地銀行（未揭露最低利率）維持連結。
5. 住宅價格指數：目前只有臺北市季 CSV，接入時必須標「僅臺北市」；全國／六都官方頁需瀏覽器渲染，不使用媒體轉述值。
6. 風險雷達（逾放、集中度、限貸、詐騙態樣的紅黃綠燈，含圖例）。
7. 分行通路情報（依縣市需求數據＋新聞地名）。
8. 中信 定儲利率指數（官網需瀏覽器）、事件時間軸（同事件跨日追蹤）。
**P3**
9. 資產融資／車貸、知識庫（法規條文與名詞）、房貸／信貸試算器。
10. 9:16 分享卡、列印版、收藏／我的關注、更多閱讀模式（目前已有 3 種模式與手機底部導覽）。
11. 詞雲詞庫維護與同義詞合併；事件去重同義詞表 `fetch_news.SYN` 擴充。

## 10. 人工／CIP 定期工作（夜間 CIP 週一至週六 21:00）
- ODIN AI 例行任務（07:30／12:30／18:30）若連續失敗，網站會自動顯示規則式「重點速覽」，不會壞；請檢查該例行任務。
- 每月 24 日後：檢查資料面板是否更新到上月（央行、財政部 PDF）；若財政部 PDF 檔名改了，修 `fetch_extra.py` 的 `MOF_PDF`。
- **12/17 理監事會後**：確認「信用管制現行成數」卡已偵測到新決議；若有新措施，人工更新 `policy_center.json`（舊→新→生效→對象→影響＋官方連結＋verified_at）；若決議變更，更新 `fetch_extra.py` 的 `RULE_*` 常數與 `NEXT_MEETING`。
- 每月：到金管會銀行局統計頁人工查「購屋／建築貸款逾放比」與「72-2」，需要時在 HANDOFF 或卡片備註登記（目前網站只顯示連結）。
- 每月：到中信官網確認信貸利率頁基準日（2024.05.23 偏舊）；兆豐信貸、國泰房貸同理；臺灣銀行與土地銀行利率人工查。
- 偶爾：確認 Threads／Dcard 是否有免登入的公開管道（目前無）。
- 看 Actions 紀錄中的 `[外國相關剔除]` 清單，確認沒有誤刪台灣新聞。

## 11. 所有權（Ownership，2026-12-07 起，Hodi t218u）
- ChatGPT 與 ODIN 都可以修改本倉庫，但 **AI 分析結論只歸 ODIN-MASTER**：`data/consult.json`、`data/ai.json`，以及網站上「今日 AI 會診結論」「各區塊 AI 重點」的分析文字。
- 其他 AI（含 ChatGPT）可以改程式、UI、抓取器，**不得直接編輯 AI 結論檔**；交叉查證意見一律經 ODIN Cloud Relay A 回傳，由 ODIN-MASTER 驗證後合併。
- 驗收器強制：`consult.json`／`ai.json` 的 `status: "ai"` 必須 `generated_by: "ODIN-MASTER"`；規則式備援必須由 `fetch_consult.py`／`fetch_ai.py` 產生。不符合→驗收失敗、網站改用備援。
- 每次提交前先讀最新 `main`，不覆蓋他人變更；不 force push；有衝突就逐段合併。

