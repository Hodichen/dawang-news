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
PTT_BOARDS = [("home-sale", "房屋買賣"), ("Loan", "貸款"), ("Stock", "股票")]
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
    trends = google_trends()
    fin = [t for t in trends if t["fin"]]
    fin.sort(key=lambda x: -traffic_num(x["traffic"]))
    other = sorted([t for t in trends if not t["fin"]], key=lambda x: -traffic_num(x["traffic"]))
    sug = suggestions()
    news = [{"title": i["title"], "source": i["source"], "url": i["url"], "time": i["time"]}
            for i in fetch_google(GOOGLE_NEWS_Q, "")[:8]]
    return {"status": "live", "asof": now, "searching": sug, "trending_fin": fin[:10], "trending_other": other[:15],
            "news": news, "trend_total": len(trends)}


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
    return {"board": board, "label": label, "items": uniq[:6], "url": f"{base}/bbs/{board}/index.html"}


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


def build_hot(prev):
    prev = prev or {}
    out = {"updated": datetime.now(TZ).isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)",
           "disclaimer": "熱搜與社群討論，非查證事實"}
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
    out.update(LINKOUT)
    return out
