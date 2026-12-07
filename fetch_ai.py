#!/usr/bin/env python3
"""各新聞區塊的「重點」3 則（data/ai.json）。

流程（2026-12-07 起）：
  * GitHub Models 已於 2026/7/30 停用，本程式**不再呼叫任何 AI／網路 API**。
  * 台北 07:00／12:00／18:00 的 workflow 跑 `fetch_news.py` 時呼叫 build_ai()：
      - 若現有 data/ai.json 的 status == "ai" 且 date == 今天（台北）→ **原封不動保留**
        （ODIN-MASTER 當天寫的 AI 重點；同一天的後續 workflow／手動重跑都不會蓋掉，下一次 ODIN 例行任務再以新新聞更新）
      - 否則（舊日期或沒有）→ 寫入「規則式」備援：各區塊熱度最高、互不相同事件的 3 則標題縮短至 30 字內
  * 台北約 07:30／12:30／18:30 由 ODIN-MASTER 例行任務（每天 3 次，各自在 workflow 之後）讀 data/news.json，依下列 schema 寫 data/ai.json 並透過
    Hodichen GitHub connector 只提交這一個檔案。
  * 驗證：`python fetch_ai.py --validate`（檢查 data/ai.json 對照 data/news.json：每區塊剛好 3 則、
    6–30 字、無網址、數字必須出現在該區塊當天的標題中、與標題至少重疊 2 組雙字詞）。

ai.json schema：
{
  "status": "ai" | "fallback",
  "generated_by": "ODIN-MASTER" | "fetch_ai.py (rule-based)",
  "generated_at": "2026-12-07T16:35:00+08:00",
  "date": "2026-12-07",                       # 台北日期；與「今天」相同才會被保留
  "based_on_news_updated": "2026-12-07T16:19:28+08:00",   # 所依據的 news.json 的 updated
  "note": "ODIN AI 彙整，請以原文為準",
  "blocks": { "<category id>": {"mode": "ai" | "fallback" | "none", "points": ["…", "…", "…"]}, ... }
}
"""
import json, re, sys
from datetime import datetime
from pathlib import Path
from fetch_news import TZ

MAXLEN = 30
MINLEN = 6
TOP_N = 8


def _clean(t):
    t = re.sub(r"\s+", " ", t).strip()
    return re.sub(r"\s*[-｜|—–]\s*[^-｜|—–]{2,14}$", "", t) if re.search(r"\s[-｜|—–]\s", t) else t


def shorten(title, n=MAXLEN):
    t = _clean(title)
    t = re.sub(r"^[【\[（(][^】\]）)]{1,8}[】\]）)]\s*", "", t)  # 去掉開頭【即時】之類標籤
    if len(t) <= n:
        return t
    toks = re.split(r"([ 　，：；！？｜|])", t)
    out = ""
    for tk in toks:
        if len(out) + len(tk) > n:
            break
        out += tk
    out = out.strip(" 　，：；！？｜|")
    return out if len(out) >= 10 else t[:n - 1].rstrip() + "…"


def _bg(t):
    n = re.sub(r"[\W_]+", "", t).lower()
    return {n[i:i + 2] for i in range(len(n) - 1)}


def top_items(cat, n):
    out, seen = [], []
    for it in cat["items"]:  # news.json 已依熱度排序
        b = _bg(it["title"])
        if any(len(b & s) >= 4 and len(b & s) / max(1, min(len(b), len(s))) >= 0.13 for s in seen):
            continue
        seen.append(b)
        out.append(it)
        if len(out) >= n:
            break
    return out


def rule_based(cat):
    return [shorten(it["title"]) for it in top_items(cat, 3)]


def validate_points(points, titles):
    if len(points) != 3:
        return "不是 3 則"
    blob = " ".join(titles).replace(",", "")
    bgs = _bg(blob)
    for p in points:
        if not (MINLEN <= len(p) <= MAXLEN):
            return f"長度不符（{len(p)}）：{p}"
        if re.search(r"https?://|www\.|\.com", p):
            return f"含網址：{p}"
        for num in re.findall(r"\d[\d,\.]*", p):
            if num.replace(",", "").strip(".") not in blob:
                return f"數字不在來源標題：{num}（{p}）"
        if len(_bg(p) & bgs) < 2:
            return f"與標題重疊太少：{p}"
    return None


def build_ai(news, prev):
    now = datetime.now(TZ)
    today = now.date().isoformat()
    if prev and prev.get("status") == "ai" and prev.get("date") == today:
        print(f"[ai] 保留 {prev.get('generated_by')} 於 {prev.get('generated_at')} 寫的 AI 重點")
        return prev
    blocks = {}
    for cat in news["categories"]:
        pts = rule_based(cat) if cat["items"] else []
        blocks[cat["id"]] = {"mode": "fallback" if pts else "none", "points": pts}
    return {"status": "fallback", "generated_by": "fetch_ai.py (rule-based)", "generated_at": now.isoformat(timespec="seconds"),
            "date": today, "based_on_news_updated": news.get("updated"),
            "note": "依熱度摘錄標題；當日 AI 重點（ODIN-MASTER）尚未產生", "blocks": blocks}


def validate_file(root):
    ai = json.loads((root / "data" / "ai.json").read_text(encoding="utf-8"))
    news = json.loads((root / "data" / "news.json").read_text(encoding="utf-8"))
    bad = []
    for cat in news["categories"]:
        b = ai["blocks"].get(cat["id"])
        if not b:
            bad.append((cat["id"], "缺區塊"))
            continue
        titles = [it["title"] for it in cat["items"]]  # 該區塊今天所有標題（ODIN 以熱度前幾名為主）
        err = validate_points(b["points"], titles)
        if err:
            bad.append((cat["id"], err))
    for k in ("status", "generated_by", "generated_at", "date"):
        if k not in ai:
            bad.append(("schema", "缺欄位 " + k))
    return bad


if __name__ == "__main__":
    root = Path(__file__).parent
    if "--validate" in sys.argv:
        bad = validate_file(root)
        print("OK：全部通過" if not bad else "\n".join(f"✗ {i}: {e}" for i, e in bad))
        sys.exit(1 if bad else 0)
    news = json.loads((root / "data" / "news.json").read_text(encoding="utf-8"))
    print(json.dumps(build_ai(news, None), ensure_ascii=False, indent=1)[:1500])
