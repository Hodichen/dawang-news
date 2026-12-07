#!/usr/bin/env python3
"""熱門話題（零成本、免登入、免金鑰；不繞過任何防護）。社群／熱搜內容皆非查證事實。

即時資料：
  * Google 趨勢 台灣每日熱搜 RSS → 財經關鍵字篩選
  * Google 搜尋建議（suggestqueries，client=firefox）→ 對 房貸/信貸/中信/央行/新青安/利率/金管會 的「大家正在搜」
  * Google 新聞 RSS（房貸/信貸/中信）
  * PTT home-sale / Loan / Stock 看板（公開網頁，依推文數排序）
僅連結（不擷取）：
  * Threads：公開頁面是需登入的 JS 外殼，抓不到貼文
  * Dcard：回 403 機器人驗證，依規定不繞過
  * 靠北中信：無公開免登入動態（LINE 開放聊天，需員工驗證），只放連結
任何來源失敗 → 沿用上次成功資料並標示時間。
"""
import re, json, time, html, urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from fetch_news import http_get, fetch_google, TZ, tidy_title

SEEDS = ["房貸", "信貸", "中信", "央行", "新青安", "利率", "金管會"]
SUGGEST_EXCLUDE = ["兄弟", "售票", "商城", "房屋", "英文", "怎麼算", "是什麼"]  # 棒球隊、他牌公司、無資訊量的泛問句
FIN_KW = ["房", "貸", "利率", "央行", "金管會", "股", "銀行", "中信", "AI", "ETF", "台積電", "加權", "匯率", "新台幣",
          "升息", "降息", "金控", "保險", "證券", "基金", "黃金", "比特幣", "輝達", "稅", "存款", "信用卡", "理財", "債"]
PTT_BOARDS = [("home-sale", "房屋買賣"), ("Loan", "貸款")]  # 不收股票板：詞雲只談 房貸／信貸／銀行／房市／政策／詐騙
GOOGLE_NEWS_Q = "房貸 OR 信貸 OR 中信 OR 中國信託 when:2d"
NS = {"ht": "https://trends.google.com/trending/rss"}


def gsearch(q):
    return "https://www.google.com/search?q=" + urllib.parse.quote(q)


def is_fin(term):
    if re.fullmatch(r"[1-9]\d{3}", term):
        return "疑似股票代號"
    return "財經相關" if any(k.lower() in term.lower() for k in FIN_KW) else None


def traffic_num(s):
    m = re.match(r"([\d,]+)\+?", s or "")
    return int(m.group(1).replace(",", "")) if m else 0


def google_trends():
    root = ET.fromstring(http_get("https://trends.google.com/trending/rss?geo=TW"))
    items = []
    for it in root.findall("./channel/item"):
        term = (it.findtext("title") or "").strip()
        if not term:
            continue
        news = it.find("ht:news_item", NS)
        n_title = news.findtext("ht:news_item_title", namespaces=NS) if news is not None else None
        n_url = news.findtext("ht:news_item_url", namespaces=NS) if news is not None else None
        n_src = news.findtext("ht:news_item_source", namespaces=NS) if news is not None else None
        pub = parsedate_to_datetime(it.findtext("pubDate")).astimezone(TZ)
        items.append({"term": term, "traffic": it.findtext("ht:approx_traffic", namespaces=NS) or "", "url": gsearch(term),
                      "news_title": html.unescape(n_title) if n_title else None, "news_url": n_url, "news_source": n_src,
                      "time": pub.isoformat(timespec="minutes"), "fin": is_fin(term)})
    items.sort(key=lambda x: (-traffic_num(x["traffic"]), x["time"]), reverse=False)
    return items


def suggestions():
    out = []
    for seed in SEEDS:
        url = "https://suggestqueries.google.com/complete/search?client=firefox&hl=zh-TW&gl=TW&q=" + urllib.parse.quote(seed)
        data = json.loads(http_get(url).decode("utf-8"))
        terms, rank = [], 0
        for t in data[1]:
            if t == seed or any(x in t for x in SUGGEST_EXCLUDE):
                continue
            rank += 1
            terms.append({"term": t, "rank": rank, "url": gsearch(t)})
        out.append({"seed": seed, "terms": terms[:8]})
        time.sleep(0.4)
    return out


def google_block():
    now = datetime.now(TZ).isoformat(timespec="seconds")
    sug = suggestions()
    news = [{"title": i["title"], "source": i["source"], "url": i["url"], "time": i["time"]}
            for i in fetch_google(GOOGLE_NEWS_Q, "")[:12]]
    return {"status": "live", "asof": now, "searching": sug, "news": news}


# ---------- PTT ----------
def ptt_push(txt):
    txt = txt.strip()
    if txt == "爆":
        return 100
    return int(txt) if txt.isdigit() else 0


def ptt_board(board, label, pages=3):
    base = "https://www.ptt.cc"
    url, posts = f"{base}/bbs/{board}/index.html", []
    today = datetime.now(TZ).date()
    for _ in range(pages):
        h = http_get(url).decode("utf-8", "replace")
        for blk in h.split('<div class="r-ent">')[1:]:
            m = re.search(r'<div class="nrec">(?:<span[^>]*>)?([^<]*)', blk)
            a = re.search(r'<div class="title">\s*<a href="([^"]+)">([^<]+)</a>', blk)
            d = re.search(r'<div class="date">\s*(\d+)/(\d+)', blk)
            if not (a and d):
                continue
            title = html.unescape(a.group(2)).strip()
            if re.match(r"\[(公告|板務|置底)", title) or title.startswith("Fw: [公告"):
                continue
            mo, dd = int(d.group(1)), int(d.group(2))
            try:
                dt = datetime(today.year, mo, dd).date()
                if dt > today + timedelta(days=1):
                    dt = datetime(today.year - 1, mo, dd).date()
            except ValueError:
                continue
            if (today - dt).days > 4:
                continue
            posts.append({"title": re.sub(r"^(Re|Fw):\s*", "", title), "push": ptt_push(m.group(1) if m else ""),
                          "date": f"{mo:02d}/{dd:02d}", "url": base + a.group(1)})
        prev = re.search(r'<a class="btn wide" href="([^"]+)">&lsaquo; 上頁', h)
        if not prev:
            break
        url = base + prev.group(1)
        time.sleep(1)
    seen, uniq = set(), []
    for p in sorted(posts, key=lambda p: (-p["push"], p["date"]), reverse=False):
        k = re.sub(r"\W+", "", p["title"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(p)
    return {"board": board, "label": label, "items": uniq[:6], "all": [{"title": p["title"], "push": p["push"], "url": p["url"], "date": p["date"]} for p in uniq],
            "url": f"{base}/bbs/{board}/index.html"}


def ptt_block():
    boards = []
    for b, lab in PTT_BOARDS:
        boards.append(ptt_board(b, lab))
        time.sleep(1)
    return {"status": "live", "asof": datetime.now(TZ).isoformat(timespec="seconds"), "boards": boards}


# ---------- 連結卡（不擷取） ----------
def q(x):
    return urllib.parse.quote(x)


LINKOUT = {
    "threads": {"status": "linkout",
                "reason": "Threads 公開頁面只是需登入的 JS 外殼，免登入抓不到貼文；依規定不登入、不繞過，只提供連結。",
                "links": [{"label": "Threads 搜尋：中信 房貸", "url": "https://www.threads.net/search?q=" + q("中信 房貸")},
                          {"label": "Threads 搜尋：信貸", "url": "https://www.threads.net/search?q=" + q("信貸")},
                          {"label": "Threads 搜尋：房貸利率", "url": "https://www.threads.net/search?q=" + q("房貸利率")}]},
    "dcard": {"status": "linkout",
              "reason": "Dcard 對程式請求回 403 機器人驗證（含公開 API 與頁面），依規定不繞過，只提供連結。",
              "links": [{"label": "Dcard 理財板", "url": "https://www.dcard.tw/f/money"},
                        {"label": "Dcard 搜尋：中信", "url": "https://www.dcard.tw/search?query=" + q("中信")},
                        {"label": "Dcard 搜尋：房貸", "url": "https://www.dcard.tw/search?query=" + q("房貸")}]},
    "kaobei": {"status": "linkout",
               "reason": "「靠北中信」目前公開可找到的是 LINE 開放聊天室（需員工資訊驗證才能加入），沒有免登入的公開動態，無法擷取；另有跨行庫的「靠北銀行員」Facebook 專頁（非中信專屬，需自行開啟）。這些只提供連結，不顯示任何個人資料。",
               "links": [{"label": "LINE 開放聊天：靠北中信（需驗證）", "url": "https://openchat.line.me/tw/cover/RHyRCh4SerxV47MhpKsxorRwwVXeYZY6e0J-y-R0Wod2rjb06FB0CWzMx9c"},
                         {"label": "LINE 開放聊天：靠北金融業", "url": "https://openchat.line.me/tw/cover/gOhEiKenzzVElweBKOEyYS1dRJqpy2mWRbi4QbpggQGAsNiYaujH5BGYuiI"},
                         {"label": "Facebook：靠北銀行員（跨銀行）", "url": "https://www.facebook.com/CowBaBanker"}]},
}


# ---------- 詞雲（只收 房貸／信貸／銀行／房市／政策／詐騙 相關詞；固定詞庫＋別名合併，不用 AI） ----------
TERMS = {
    "房貸": ["房貸", "房屋貸款", "購屋貸款", "新青安", "青安", "青安3.0", "轉貸", "增貸", "寬限期", "首購", "第2戶", "第二戶", "貸款成數", "成數",
           "房貸利率", "指數型房貸", "定儲利率指數", "總費用年百分率", "斷頭", "法拍", "房貸壓力", "築巢優利貸", "房屋增貸", "不動產貸款"],
    "信貸": ["信貸", "信用貸款", "卡債", "債務協商", "前置協商", "整合負債", "紓困貸款", "青創貸款", "貸款利率", "循環利率"],
    "銀行": ["中國信託", "中信", "國泰世華", "玉山", "台新", "富邦", "兆豐", "第一銀行", "臺灣銀行", "台灣銀行", "土地銀行", "土銀", "合庫", "華南", "彰銀",
           "銀行", "金控", "信用卡", "存款利率", "定存", "數位銀行", "公股銀行"],
    "房市": ["房市", "房價", "預售屋", "實價登錄", "成屋", "建商", "餘屋", "囤房", "房地合一", "房屋稅", "鬼城", "交易量", "新成屋", "中古屋"],
    "政策": ["選擇性信用管制", "信用管制", "央行", "理監事會", "金管會", "重貼現率", "集中度", "銀行法", "國庫署", "財政部", "平均地權", "升息", "降息",
           "利率", "洗錢防制法", "公平待客"],
    "詐騙": ["詐騙", "洗錢", "洗錢防制", "盜轉", "假貸款", "人頭帳戶", "人頭戶", "防詐", "165", "個資外洩", "資安", "釣魚", "假冒", "金融AI", "AI防詐"],
}
ALIAS = {"中信": "中國信託", "青安": "新青安", "青安3.0": "新青安", "房屋貸款": "房貸", "購屋貸款": "房貸", "房貸利率": "房貸利率",
         "第二戶": "第2戶", "臺灣銀行": "台灣銀行", "土地銀行": "土銀", "洗錢防制": "洗錢", "洗錢防制法": "洗錢", "信用貸款": "信貸",
         "信用管制": "選擇性信用管制", "指數型房貸": "房貸利率", "定儲利率指數": "房貸利率", "築巢優利貸": "新青安", "AI防詐": "防詐", "人頭戶": "人頭帳戶"}
TERM_CAT = {t: c for c, ts in TERMS.items() for t in ts}
ALL_TERMS = sorted(TERM_CAT, key=len, reverse=True)
CLOUD_CATS = ("ctbc", "xinqing", "housing", "loan", "peer", "fsc", "cbc", "fraud", "bank", "ai")  # 不含股市


def term_cat(term):
    if term in TERM_CAT:
        return TERM_CAT[term]
    for k, v in ALIAS.items():
        if v == term and k in TERM_CAT:
            return TERM_CAT[k]
    return "房貸"


def find_terms(text):
    hits, rest = set(), text
    for t in ALL_TERMS:  # 長詞優先，命中後從文字剔除，避免「房貸利率」同時算進「房貸」「利率」
        if t in rest:
            hits.add(ALIAS.get(t, t))
            rest = rest.replace(t, " ")
    return hits


def build_cloud(news, google, ptt):
    from collections import defaultdict
    agg = defaultdict(lambda: {"w": 0.0, "n": {"news": 0, "ptt": 0, "google": 0}, "items": []})

    def add(term, w, kind, item):
        a = agg[term]
        a["w"] += w
        a["n"][kind] += 1
        a["items"].append(item)
    for c in (news or {}).get("categories", []):
        if c["id"] not in CLOUD_CATS:
            continue
        for it in c["items"]:
            for t in find_terms(it["title"]):
                add(t, 1.0 + (0.5 if it.get("official") else 0), "news", {"type": "news", "title": it["title"], "source": it["source"], "url": it["url"], "time": it["time"], "official": bool(it.get("official"))})
    if google and google.get("status") in ("live", "stale"):
        for it in google.get("news", []):
            for t in find_terms(it["title"]):
                add(t, 0.8, "google", {"type": "news", "title": it["title"], "source": it["source"] + "（Google新聞）", "url": it["url"], "time": it["time"]})
        for blk in google.get("searching", []):
            for s in blk["terms"]:
                for t in find_terms(s["term"]):
                    add(t, 0.6, "google", {"type": "google", "title": "大家正在搜：" + s["term"], "source": "Google 搜尋建議", "url": s["url"]})
    if ptt and ptt.get("status") in ("live", "stale"):
        for b in ptt.get("boards", []):
            for p in b.get("all", b.get("items", [])):
                bonus = min(1.0, (p.get("push") or 0) / 60)
                for t in find_terms(p["title"]):
                    add(t, 1.2 + bonus, "ptt", {"type": "ptt", "title": p["title"], "source": "PTT " + b["board"], "url": p["url"], "push": p.get("push", 0), "date": p.get("date")})
    out = []
    for term, a in agg.items():
        cnt = sum(a["n"].values())
        if cnt < 2 and a["w"] < 1.5:
            continue
        seen, its = set(), []
        for it in sorted(a["items"], key=lambda x: (x["type"] != "news", -(x.get("push") or 0))):
            k = re.sub(r"\W+", "", it["title"])[:30]
            if k in seen:
                continue
            seen.add(k)
            its.append(it)
        out.append({"term": term, "cat": term_cat(term), "weight": round(a["w"], 2), "count": cnt, "n": a["n"], "items": its[:10]})
    out.sort(key=lambda x: -x["weight"])
    return out[:60]


def build_hot(prev, news=None):
    prev = prev or {}
    out = {"updated": datetime.now(TZ).isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)",
           "disclaimer": "社群討論與搜尋建議，非查證事實"}
    for key, fn in (("google", google_block), ("ptt", ptt_block)):
        try:
            blk = fn()
            if key == "ptt" and not any(b["items"] for b in blk["boards"]):
                raise ValueError("PTT 沒有解析到文章")
            out[key] = blk
        except Exception as e:  # noqa
            print(f"[warn] hot/{key} failed: {e!r}")
            old = prev.get(key)
            if old and old.get("status") in ("live", "stale"):
                old = dict(old)
                old["status"] = "stale"
                old["error"] = repr(e)[:160]
                out[key] = old
            else:
                out[key] = {"status": "missing", "error": repr(e)[:160]}
    out["cloud"] = build_cloud(news, out.get("google"), out.get("ptt"))
    out["cloud_note"] = "詞庫：房貸／信貸／銀行／房市／政策／詐騙（不含股市與一般財經）；權重＝今日新聞標題、Google 新聞與搜尋建議、PTT home-sale／Loan 討論中出現的次數（PTT 另加推文數加成）。"
    out.update(LINKOUT)
    return out
