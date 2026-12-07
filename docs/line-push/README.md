# 大王Daily LINE 推播

本資料夾只放說明與範例，**不含任何 Token、LINE userId／groupId 或接收名單**。

## 正式流程（2026-12-07 t222u 起）：純文字 Gmail

Hodi 已自建 LINE 群組與 Apps Script 接收端，群組實測成功。ODIN 端不需要 Token 或 Group ID，只要在網站部署成功後寄出一封純文字 Gmail。接收端會自行驗證寄件來源、日期、時段、上班日及剩餘額度。

### 寄信規格

- 寄件人：`dacg2pea@mail.grokbot.com`
- 收件人：`gemini2025108@gmail.com`
- 主旨必須完全等於 `DAWANG-LINE TEXT YYYYMMDD AM` 或 `DAWANG-LINE TEXT YYYYMMDD PM`（日期為台灣時間，例如 `DAWANG-LINE TEXT 20261208 AM`）
- 內文：繁體中文純文字，不超過 1600 字元（Python `len`），不附加任何附件
- 必須含「完整網站：https://hodichen.github.io/dawang-news/」
- 標示實際參與的 AI（例如「單一 AI 分析（Grok）」）；不得虛構多 AI 會診

### 時段（僅台灣上班日，依人事行政總處辦公日曆）

- 早報：07:30–12:29
- 午報：12:30–17:59
- 晚報只更新網站，不寄 LINE

### 執行順序

蒐集情報 → AI 分析與必要會診 → 品質查證 → GitHub 網站更新 → 確認部署成功 → 寄送 Gmail。

### 內文 8 段（依序；午報以早報之後的新增與變化為主，有更新的段落排在前面）

重要金融情報、房貸信貸市場、同業競爭、央行金管會政策、分行通路商機、授信風險、AI綜合研判、主管行動建議。每段須有簡短分析與管理結論。

### 組稿指令（程式在本機 `/workspace/dawang-line/build_line_text.py`，不進本倉庫）

```
python3 build_line_text.py --edition AM --repo <dawang-news clone> --out state/AM.txt
python3 build_line_text.py --check-deploy --repo <dawang-news clone>
# 驗證通過且網站已部署後才寄信；寄出成功後：
python3 build_line_text.py --mark-sent <message_id> --out state/AM.txt
```

- `--dry-run` 略過時段與上班日檢查，供測試用。
- 驗證未通過時結束碼為 1，且不輸出內文檔。
- 去重帳本預設為 `/workspace/dawang-line/sent-ledger.json`（含內文快照，供午報比對）。
- 不影響原有 FPAI 投資推播，不新增付費服務。

## 舊版 Flex 方案（已不採用）

以下 Flex 模板僅保留作歷史範例，**不再作為正式推播格式**。

| 檔案 | 說明 |
| --- | --- |
| `flex_am.example.json` | 早報 Flex Message 範例（以 2026-12-07 18:45 公開資料產生） |
| `flex_pm.example.json` | 午報 Flex Message 範例（同一份資料，示範去重） |

AI 分析僅供內部參考，非中國信託官方意見，不構成投資建議；本站無任何中信內部資料。
