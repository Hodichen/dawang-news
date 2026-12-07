# 大王Daily LINE 推播（說明與模板範例）

本資料夾只放說明與 Flex 模板範例，**不含任何 Token、LINE userId／groupId 或接收名單**。
推播程式（Apps Script）與接收名單保存在中繼帳號的 Apps Script「指令碼屬性」，不進 GitHub。

## 推播規則

- 只在台灣上班日推播，依行政院人事行政總處「中華民國政府行政機關辦公日曆表」（data.gov.tw 資料集 14718）；抓不到時暫以週一到週五判斷並通知管理員。
- 每天兩次（台北時間）：早報在 07:30 後 AI 分析驗收完成才推（時窗至 10:30），午報在 12:30 後（時窗至 15:30）。18:00 那輪只更新網站，不推。
- 內容 8 項：當日重要金融新聞、房貸、信貸、中國信託及同業競爭、央行及金管會政策、分行通路商機、個人金融授信風險、AI 綜合研判及主管行動建議；每項含標題、分析、管理結論。
- 早報談今日經營方向；午報只列早報之後的新增事件與變化，沒變化的項目標「無新變化」。
- 推播前核對：`data/consult.json`、`data/ai.json` 的 `based_on_news_updated` 必須等於 `data/news.json` 的 `updated`，且線上網站已是同一版本。
- 標示實際參與的 AI；只有 Grok 時標「單一 AI 分析（Grok）」，交叉查證結果未驗證前不併入、不標多 AI。
- 防重複：每則推播有 `push_id`（`DAWANG-YYYYMMDD-AM|PM`），同一 `push_id` 只推一次；LINE 端另帶 `X-Line-Retry-Key`。
- 額度：每次推播前讀 LINE `/v2/bot/message/quota` 與 `/quota/consumption`，不足時停推並通知管理員，不升級付費方案。
- 大王Daily 與 FPAI 的接收名單分開保存與管理。

## 檔案

| 檔案 | 說明 |
| --- | --- |
| `flex_am.example.json` | 早報 Flex Message 範例（以 2026-12-07 18:45 公開資料產生） |
| `flex_pm.example.json` | 午報 Flex Message 範例（同一份資料，示範「無新變化」去重） |

AI 分析僅供內部參考，非中國信託官方意見，不構成投資建議；本站無任何中信內部資料。
