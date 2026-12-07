#!/usr/bin/env python3
"""今日摘要：用固定規則從 news.json / stats.json 挑 3–5 則重點（不使用任何 LLM 或付費 API）。

規則（依序）：
  1. 中國信託：24 小時內最新一則（沒有就取最新）
  2. 央行／金管會：官方公告加分、重要關鍵字加分、例行公告（開標結果、每日新聞…）扣分，再看新舊
  3. 房市／貸款：標題含 房貸/信貸/選擇性信用管制/利率 等字加分，再看新舊
  4. 股市：優先「收盤」報導，其次最新
  5. 數據：近 45 天內發布的房貸相關官方數據（只引用 stats.json 的真實值）
同一事件（標題近似）不重複。
"""
import re
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=8))
MAXLEN = 40
IMPORTANT = ["理監事", "升息", "降息", "重貼現", "選擇性信用管制", "房貸", "信貸", "貸款", "利率", "裁罰", "預告", "修正", "辦法", "新台幣", "虛擬資產", "洗錢", "詐騙", "盜轉"]
ROUTINE = ["開標結果", "每日新聞", "外資新聞稿", "券幣", "博物館", "定期存單", "流動準備", "退票", "衍生性金融商品交易量", "人民幣業務概況", "外匯市場概況"]
LOAN_KW = ["房貸", "信貸", "選擇性信用管制", "利率", "貸款", "升息", "降息", "限貸", "新青安", "青安"]


def _dt(it):
    return datetime.fromisoformat(it["time"])


def _bigrams(t):
    n = re.sub(r"[\W_]+", "", t).lower()
    return {n[i:i + 2] for i in range(len(n) - 1)}


def _similar(a, b):
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= 0.5


def _trim(t, n=MAXLEN):
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n].rstrip() + "…"


def _recent(items, now, hours):
    out = [i for i in items if now - _dt(i) <= timedelta(hours=hours)]
    return out or items


def _bullet(tag, it, cat):
    return {"tag": tag, "cat": cat, "text": _trim(it["title"]), "title": it["title"], "source": it["source"],
            "url": it["url"], "time": it["time"], "official": bool(it.get("official")),
            "date_only": bool(it.get("date_only"))}


def _pick(items, scorer, used):
    best = None
    for it in items:
        bg = _bigrams(it["title"])
        if any(_similar(bg, u) for u in used):
            continue
        key = (scorer(it), it["time"])
        if best is None or key > best[0]:
            best = (key, it, bg)
    if best:
        used.append(best[2])
        return best[1]
    return None


def _data_bullet(stats, now):
    if not stats:
        return None
    order = ["nb_housing_rate", "bal_house", "nb_housing_amt", "rediscount"]
    cards = {c["id"]: c for c in stats.get("cards", [])}
    cands = []
    for cid in order:
        c = cards.get(cid)
        if not c or c.get("status") != "ok" or not c.get("published") or not c.get("value"):
            continue
        pub = datetime.fromisoformat(c["published"])
        if now - pub <= timedelta(days=45):
            cands.append((pub, -order.index(cid), c))
    if not cands:
        return None
    pub, _, c = max(cands, key=lambda x: x[1])  # 依 order 優先（房貸利率最優先）
    title = c["title"].replace(" ", "")
    if c["id"] == "rediscount":
        m = re.search(r"(\d+)年(\d+)月(\d+)日", c["period"] or "")
        when = f"{m.group(2)}/{m.group(3)} 理監事會決議" if m else (c["period"] or "")
        chg = "與上次持平" if c.get("change") == "持平" else (f"較上次 {c['change']}" if c.get("change") else "")
        text = f"{title} {c['value']}（{when}）" + (f"，{chg}" if chg else "")
    else:
        m = re.search(r"(\d+)年(\d+)月", c["period"] or "")
        label = f"{m.group(2)}月" if m else ""
        chg = "與上月持平" if c.get("change") == "持平" else (f"較上月 {c['change']}" if c.get("change") else "")
        text = f"{label}{title} {c['value']}" + (f"，{chg}" if chg else "")
    return {"tag": "數據", "cat": "stats", "text": text, "title": text, "source": c["source"], "url": c["source_url"],
            "time": c["published"], "official": True, "date_only": True}


def _reg_bullet(reg, now):
    if not reg:
        return None
    rec = [i for i in reg.get("items", []) if i.get("new") and not i.get("stale")]
    if not rec:
        return None
    # 優先：銀行／授信／洗錢／個資／信用管制 相關，其次較新
    pri = ["中國信託", "台灣人壽", "裁罰", "房貸", "信貸", "授信", "信用管制", "洗錢", "個資", "個人資料", "公平待客", "銀行法", "金融消費", "銀行", "貸款"]
    i = max(rec, key=lambda x: (sum(k in x["title"] for k in pri), x["date"]))
    title = re.sub(r"\s+", " ", i["title"])
    return {"tag": "法規", "cat": "reg", "text": f"【{i['type']}】" + _trim(title, MAXLEN), "title": title, "source": i["issuer"],
            "url": i["url"], "time": i["date"] + "T00:00:00+08:00", "official": True, "date_only": True}


def build_summary(news, stats, reg=None, now=None):
    now = now or datetime.now(TZ)
    cats = {c["id"]: c["items"] for c in news.get("categories", [])}
    used, bullets = [], []

    CT_GOOD = ["中信金", "中國信託商業銀行", "中國信託銀行", "中信銀", "信貸", "房貸", "信用卡", "重訊", "台灣人壽", "裁罰", "資安"]
    CT_BAD = ["受邀參加", "個股：", "個股:", "證券主辦", "前瞻論壇"]
    it = _pick(_recent(cats.get("ctbc", []), now, 24),
               lambda i: 3 * sum(k in i["title"] for k in CT_GOOD) - 6 * sum(k in i["title"] for k in CT_BAD) + (10 if i.get("kind") == "重訊" else 0), used)
    if it:
        bullets.append(_bullet("中國信託", it, "ctbc"))

    pool = [(i, "央行") for i in cats.get("cbc", [])] + [(i, "金管會") for i in cats.get("fsc", [])]
    name_of = {id(i): n for i, n in pool}
    items = _recent([i for i, _ in pool], now, 48)
    def off_score(i):
        t = i["title"]
        return (12 if i.get("official") else 0) + 4 * min(2, sum(k in t for k in IMPORTANT)) - 8 * sum(k in t for k in ROUTINE)
    it = _pick(items, off_score, used)
    if it:
        bullets.append(_bullet(name_of[id(it)], it, "cbc" if name_of[id(it)] == "央行" else "fsc"))

    pool = ([(i, "新青安") for i in cats.get("xinqing", [])] + [(i, "房市") for i in cats.get("housing", [])]
            + [(i, "貸款") for i in cats.get("loan", [])] + [(i, "同業") for i in cats.get("peer", [])])
    name_of = {id(i): n for i, n in pool}
    it = _pick(_recent([i for i, _ in pool], now, 24), lambda i: sum(k in i["title"] for k in LOAN_KW), used)
    if it:
        bullets.append(_bullet(name_of[id(it)], it, {"房市": "housing", "新青安": "xinqing", "同業": "peer"}.get(name_of[id(it)], "loan")))

    it = _pick(_recent(cats.get("stock", []), now, 24), lambda i: 1 if "收盤" in i["title"] else 0, used)
    if it:
        bullets.append(_bullet("股市", it, "stock"))

    r = _reg_bullet(reg, now)
    if r:
        bullets.append(r)
    d = _data_bullet(stats, now)
    if d:
        bullets.append(d)
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)", "bullets": bullets[:6]}
