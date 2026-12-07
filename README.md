# 大王Daily情報戰情室

每日自動彙整台灣財經新聞：房市、股市、金管會、央行、貸款、銀行、AI科技。

- 免費、免 API 金鑰：GitHub Pages ＋ GitHub Actions
- 排程：每日台北時間約 07:00（cron `0 23 * * *` UTC），可手動 `workflow_dispatch`
- 來源：Google 新聞 RSS（zh-TW / TW）＋ 金管會、中央銀行官方 RSS
- `fetch_news.py` 只改寫 `data/news.json`；分類與關鍵字在 `config.json`
- 本站為個人資訊整理，非任何金融機構官方網站。新聞彙整自公開來源，版權歸原媒體。

## 啟用 Pages
Settings → Pages → Source: **Deploy from a branch** → Branch: `main` / `/ (root)` → Save。
