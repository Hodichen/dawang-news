#!/usr/bin/env python3
"""房貸／信貸公開數據（只抓官方公開資料，絕不估算或編造）。

來源：
  * 中央銀行新聞稿 RSS 及其附表（xlsx / xls）：五大銀行新承做放款、消費者貸款及建築貸款餘額
  * 中央銀行理監事聯席會議決議新聞稿：重貼現率
  * 中國信託銀行官網公開頁面：購屋房貸、分期型信貸的公告利率
抓不到或格式對不上 → 該卡片沿用上次成功的值（標示取得日），從未成功過則顯示「資料暫缺，請見來源」。
xls 解析需要 xlrd（GitHub Actions 內 pip install，免費、無金鑰）；xlsx 只用標準函式庫。
"""
import io, re, html, zipfile, json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from fetch_news import http_get, TZ

CBC_RSS = "https://www.cbc.gov.tw/tw/rss-302-1.xml"
CBC_NEWS = "https://www.cbc.gov.tw/tw/lp-302-1.html"
CTBC_MORTGAGE = "https://www.ctbcbank.com/content/dam/minisite/long/loan/mortgage/info.html"
CTBC_LOAN = "https://www.ctbcbank.com/content/dam/minisite/long/loan/leader/loan1.html"
CTBC_RATE_PAGE = "https://www.ctbcbank.com/twrbo/zh_tw/dep_index/dep_ratequery/dep_tw_rate.html?targetTab=tab3"
MONTHS = ["Jan.", "Feb.", "Mar.", "Apr.", "May", "June", "July", "Aug.", "Sep.", "Oct.", "Nov.", "Dec."]
GROUP_FLOW = "流量｜當月新承做（五大銀行實際承做，不含中信）"
GROUP_STOCK = "存量｜全體銀行貸款餘額（月底）"
GROUP_POLICY = "政策利率與房貸定價"
GROUP_CTBC = "中國信託公開資訊（公告利率，非實際承做）"
GROUP_CBC = GROUP_FLOW


# ---------- 小工具 ----------
def text_of(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", "", h)
    h = re.sub(r"(?i)</(tr|p|div|li|h\d|br)>|<br\s*/?>", "\n", h)
    h = re.sub(r"<[^>]+>", " ", h)
    h = html.unescape(h).replace("\xa0", " ")
    return re.sub(r"[ \t\u3000]+", " ", h)


def roc_ym(y, m):
    return f"{y + 1911}年{m}月"


def sign(x, nd):
    return ("+" if x > 0 else "−" if x < 0 else "±") + f"{abs(x):,.{nd}f}"


def direction(x, eps=1e-9):
    return "up" if x > eps else "down" if x < -eps else "flat"


def card(cid, group, title, source, source_url, **kw):
    c = {"id": cid, "group": group, "title": title, "source": source, "source_url": source_url,
         "status": "missing", "value": None, "period": None, "prev_period": None, "prev_value": None,
         "change": None, "dir": None, "note": None, "asof": None, "published": None, "warn": None}
    c.update(kw)
    return c


def rate_card(c, v, pv, period, prev_period, nd=3, note=None):
    d = v - pv if pv is not None else None
    c.update(status="ok", value=f"{v:.{nd}f}%", period=period, prev_period=prev_period,
             prev_value=f"{pv:.{nd}f}%" if pv is not None else None,
             change=("持平" if abs(d) < 1e-9 else f"{sign(d, nd)} 個百分點") if d is not None else None,
             dir=direction(d) if d is not None else None)
    if note is not None:
        c["note"] = note


def fmt_amount(m):  # 百萬元 → 億 / 兆
    if abs(m) >= 1_000_000:
        return f"{m / 1_000_000:.2f} 兆元"
    return f"{m / 100:,.2f} 億元"


def amount_card(c, v, pv, period, prev_period, note=None):
    d = v - pv if pv else None
    pct = d / pv * 100 if pv else None
    c.update(status="ok", value=fmt_amount(v), period=period, prev_period=prev_period,
             prev_value=fmt_amount(pv) if pv else None,
             change=("持平" if d == 0 else f"{sign(d / 100, 1)} 億元（{sign(pct, 2)}%）") if d is not None else None,
             dir=direction(d) if d is not None else None)
    if note is not None:
        c["note"] = note


# ---------- 央行 ----------
def cbc_items():
    root = ET.fromstring(http_get(CBC_RSS))
    out = []
    for it in root.findall("./channel/item"):
        out.append({"title": (it.findtext("title") or "").strip(), "link": (it.findtext("link") or "").strip(),
                    "pub": parsedate_to_datetime(it.findtext("pubDate")).astimezone(TZ),
                    "desc": it.findtext("description") or ""})
    return out


def latest_monthly(items, pattern):
    best = None
    for it in items:
        m = re.search(pattern, it["title"])
        if m:
            key = (int(m.group(1)), int(m.group(2)))
            if best is None or key > best[0]:
                best = (key, it)
    if not best:
        raise ValueError("找不到最新月份新聞稿")
    return best


def attachment_url(page_url, ext):
    h = http_get(page_url).decode("utf-8", "replace")
    m = re.search(r'<a[^>]+href="([^"]+)"[^>]*class="%s"' % ext, h) or \
        re.search(r'<a[^>]+class="%s"[^>]*href="([^"]+)"' % ext, h)
    if not m:
        raise ValueError("新聞稿頁面找不到附表連結")
    return html.unescape(m.group(1))


def read_xlsx_rows(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            ss.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
    sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
    rows = []
    for r in sheet.iter("{%s}row" % ns["m"]):
        row = {}
        for c in r.findall("m:c", ns):
            col = 0
            for ch in re.match(r"[A-Z]+", c.get("r")).group(0):
                col = col * 26 + ord(ch) - 64
            v = c.find("m:v", ns)
            if c.get("t") == "s" and v is not None:
                val = ss[int(v.text)]
            elif c.get("t") == "inlineStr":
                val = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
            else:
                val = v.text if v is not None else None
            row[col - 1] = val
        rows.append(row)
    return rows


def num(x):
    return float(str(x).replace(",", ""))


def five_banks(items):
    (y, m), it = latest_monthly(items, r"(\d+)年(\d+)月五大銀行新承做放款平均利率")
    url = attachment_url(it["link"], "xls")  # 站內以 class="xls" 標示 xls/xlsx
    rows = read_xlsx_rows(http_get(url))
    idx = next(i for i, r in enumerate(rows) if str(r.get(0, "")).startswith("較上月"))
    cur, prev = rows[idx - 1], rows[idx - 2]
    pm = (m - 2) % 12
    if str(cur.get(13)).strip() != MONTHS[m - 1] or str(prev.get(13)).strip() != MONTHS[pm]:
        raise ValueError(f"附表月份對不上（{cur.get(13)}/{prev.get(13)}）")
    if "購屋貸款" not in str(rows[4].get(1, "")) or "消費性貸款" not in str(rows[4].get(7, "")):
        raise ValueError("附表欄位標題對不上")
    py, pmn = (y, m - 1) if m > 1 else (y - 1, 12)
    return it, (y, m), (py, pmn), cur, prev


def consumer_balances(items):
    (y, m), it = latest_monthly(items, r"(\d+)年(\d+)月消費者貸款及建築貸款餘額統計")
    url = attachment_url(it["link"], "xls")
    import xlrd  # 只在 Actions 內 pip install；本機沒有就讓卡片走「暫缺」
    sh = xlrd.open_workbook(file_contents=http_get(url)).sheet_by_index(0)
    hdr = " ".join(str(c) for r in range(0, 9) for c in sh.row_values(r))
    for k in ("購置住宅貸款", "建築貸款", "小計"):
        if k not in hdr:
            raise ValueError("附表欄位標題對不上：" + k)
    mrows = [r for r in range(sh.nrows) if str(sh.cell_value(r, 11)).strip() in MONTHS
             and isinstance(sh.cell_value(r, 2), float)]
    cur, prev = mrows[-1], mrows[-2]
    pm = (m - 2) % 12
    if str(sh.cell_value(cur, 11)).strip() != MONTHS[m - 1] or str(sh.cell_value(prev, 11)).strip() != MONTHS[pm]:
        raise ValueError("附表月份對不上")
    g = lambda r, c: float(sh.cell_value(r, c))
    py, pmn = (y, m - 1) if m > 1 else (y - 1, 12)
    return it, (y, m), (py, pmn), {k: (g(cur, c), g(prev, c)) for k, c in
                                   {"house": 3, "construct": 10, "consumer": 2, "other": 8}.items()}


def rediscount(items):
    rel = sorted([i for i in items if i["title"] == "中央銀行理監事聯席會議決議新聞稿"], key=lambda i: i["pub"], reverse=True)
    def parse(it):
        t = text_of(it["desc"])
        m = re.search(r"重貼現率[^。]*?年息\s*([\d.]+)\s*[%％]", t)
        if not m:
            raise ValueError("決議新聞稿找不到重貼現率")
        return float(m.group(1))
    if not rel:
        raise ValueError("找不到理監事會決議新聞稿")
    cur = rel[0]
    prev = None
    if len(rel) > 1:
        try:
            prev = (parse(rel[1]), rel[1])
        except Exception:
            prev = None
    return cur, parse(cur), prev


def cbc_cards(cards):
    items = cbc_items()
    # 重貼現率
    c = cards["rediscount"]
    try:
        cur, v, prev = rediscount(items)
        d = cur["pub"]
        rate_card(c, v, prev[0] if prev else None, f"{d.year}年{d.month}月{d.day}日 理監事會決議",
                  (lambda p: f"{p.year}年{p.month}月{p.day}日 理監事會決議")(prev[1]["pub"]) if prev else None)
        c["value"] = f"{v:g}%"
        if prev:
            c["prev_value"] = f"{prev[0]:g}%"
        c["source_url"] = cur["link"]
        c["published"] = cur["pub"].isoformat(timespec="seconds")
    except Exception as e:
        c["error"] = repr(e)[:200]
    # 五大銀行
    try:
        it, (y, m), (py, pm), cur, prev = five_banks(items)
        p, pp = roc_ym(y, m), roc_ym(py, pm)
        for cid, ci, kind in (("nb_housing_rate", 2, "r"), ("nb_housing_amt", 1, "a"), ("nb_consumer_rate", 8, "r"), ("nb_total_rate", 10, "r")):
            c = cards[cid]
            c["source_url"] = it["link"]
            c["published"] = it["pub"].isoformat(timespec="seconds")
            try:
                if kind == "r":
                    rate_card(c, num(cur[ci]), num(prev[ci]), p, pp)
                else:
                    amount_card(c, num(cur[ci]), num(prev[ci]), p, pp)
            except Exception as e:
                c["error"] = repr(e)[:200]
    except Exception as e:
        for cid in ("nb_housing_rate", "nb_housing_amt", "nb_consumer_rate", "nb_total_rate"):
            cards[cid]["error"] = repr(e)[:200]
    # 全體銀行餘額
    try:
        it, (y, m), (py, pm), vals = consumer_balances(items)
        p, pp = roc_ym(y, m), roc_ym(py, pm)
        for cid, k in (("bal_house", "house"), ("bal_construct", "construct"), ("bal_consumer", "consumer"), ("bal_other", "other")):
            c = cards[cid]
            c["source_url"] = it["link"]
            c["published"] = it["pub"].isoformat(timespec="seconds")
            amount_card(c, vals[k][0], vals[k][1], p, pp)
    except Exception as e:
        for cid in ("bal_house", "bal_construct", "bal_consumer", "bal_other"):
            cards[cid]["error"] = repr(e)[:200]


# ---------- 中國信託 ----------
def ctbc_mortgage(c):
    t = text_of(http_get(CTBC_MORTGAGE).decode("utf-8", "replace"))
    m = re.search(r"購屋房貸\s*(?:1\.)?\s*本專案利率.{0,60}?貸款年利率\s*([\d.]+)\s*%\s*起[，,]\s*總費用年百分率\s*([\d.]+)\s*%\s*起。\s*(?:2\.)?\s*上述.{0,80}?計算基準日為\s*(\d{4})\.(\d{1,2})\.(\d{1,2})", t)
    if not m:
        raise ValueError("中信房貸頁面格式對不上")
    rate, apr, y, mo, d = float(m.group(1)), float(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5))
    t2 = re.search(r"轉增貸\s*(?:1\.)?\s*本專案利率.{0,60}?貸款年利率\s*([\d.]+)\s*%\s*起", t)
    c.update(status="ok", value=f"{rate:.2f}% 起", period=f"計算基準日 {y}.{mo:02d}.{d:02d}",
             note=f"總費用年百分率 {apr:.2f}% 起（200萬、20年、開辦費2萬試算）" + (f"；轉增貸 {float(t2.group(1)):.2f}% 起" if t2 else "") +
                  "。公告的是「起」的最低利率（採 ARMs 定儲利率指數加碼），非實際承做平均，與五大銀行實際承做平均不可直接比較",
             _key=f"{rate}|{y}-{mo}-{d}")


def ctbc_loan(c):
    t = text_of(http_get(CTBC_LOAN).decode("utf-8", "replace"))
    lo = re.search(r"貸款年利率\s*首期\s*[\d.]+\s*%\s*\(固定\)\s*[，,]\s*第二期起利率\s*([\d.]+)\s*%\s*起", t)
    apr = re.search(r"總費用年百分率\s*([\d.]+)\s*%\s*~\s*([\d.]+)\s*%", t)
    base = re.search(r"計算基準日為民國\s*(\d+)\s*年\s*(\d+)\s*月\s*(\d+)\s*日", t)
    rng = re.search(r"第\s*2\s*期起\s*([\d.]+)\s*%\s*~\s*([\d.]+)\s*%\s*\(機動計息\)", t)
    if not (lo and apr and base):
        raise ValueError("中信信貸頁面格式對不上")
    y, mo, d = int(base.group(1)) + 1911, int(base.group(2)), int(base.group(3))
    rate = float(lo.group(1))
    c.update(status="ok", value=f"{rate:.2f}% 起（第二期起機動）",
             period=f"頁面揭露之計算基準日 {y}.{mo:02d}.{d:02d}",
             note=f"分期型信貸；總費用年百分率 {apr.group(1)}%～{apr.group(2)}%" +
                  (f"，機動利率範圍 {rng.group(1)}%～{rng.group(2)}%" if rng else "") +
                  "。另有首期優惠利率專案，詳見來源",
             _key=f"{rate}|{y}-{mo}-{d}")
    age = (datetime.now(TZ).date() - datetime(y, mo, d).date()).days
    if age > 180:
        c["warn"] = f"資料較舊：頁面揭露之計算基準日 {y}.{mo:02d}.{d:02d}，已逾 {age // 30} 個月，請至來源確認現行利率"
    else:
        c["warn"] = None


def ctbc_index(c):
    # 官網利率查詢頁有防機器人驗證（回 202 驗證頁），無法可靠擷取；不採用第三方轉載值。
    raise ValueError("官網利率查詢頁需瀏覽器驗證，無法自動擷取")


# ---------- 組裝 ----------
def build_stats(prev):
    now = datetime.now(TZ)
    old = {c["id"]: c for c in (prev or {}).get("cards", [])}
    spec = [
        ("nb_housing_rate", GROUP_FLOW, "五大銀行實際新承做購屋貸款平均利率（不含中信）", "中央銀行 新聞稿附表", CBC_NEWS),
        ("nb_housing_amt", GROUP_FLOW, "五大銀行 新承做購屋貸款金額", "中央銀行 新聞稿附表", CBC_NEWS),
        ("nb_consumer_rate", GROUP_FLOW, "五大銀行 新承做消費性貸款利率", "中央銀行 新聞稿附表", CBC_NEWS),
        ("nb_total_rate", GROUP_FLOW, "五大銀行 新承做放款加權平均利率", "中央銀行 新聞稿附表", CBC_NEWS),
        ("bal_house", GROUP_STOCK, "全體銀行 購置住宅貸款餘額", "中央銀行 消費者貸款及建築貸款餘額統計表", CBC_NEWS),
        ("bal_construct", GROUP_STOCK, "全體銀行 建築貸款餘額", "中央銀行 消費者貸款及建築貸款餘額統計表", CBC_NEWS),
        ("bal_consumer", GROUP_STOCK, "全體銀行 消費者貸款餘額（小計）", "中央銀行 消費者貸款及建築貸款餘額統計表", CBC_NEWS),
        ("bal_other", GROUP_STOCK, "全體銀行 其他個人消費性貸款餘額", "中央銀行 消費者貸款及建築貸款餘額統計表", CBC_NEWS),
        ("rediscount", GROUP_POLICY, "央行重貼現率", "中央銀行 理監事會決議新聞稿", CBC_NEWS),
        ("ctbc_index", GROUP_POLICY, "中國信託 定儲利率指數（月）", "中國信託銀行官網 牌告利率查詢", CTBC_RATE_PAGE),
        ("ctbc_mortgage", GROUP_CTBC, "中信公告購屋房貸利率（起），非實際承做", "中國信託銀行官網 房貸注意事項", CTBC_MORTGAGE),
        ("ctbc_loan", GROUP_CTBC, "中信公告分期型信貸利率（起），非實際承做", "中國信託銀行官網 信貸產品頁", CTBC_LOAN),
    ]
    cards = {s[0]: card(*s) for s in spec}
    cards["nb_housing_rate"]["note"] = "實際承做的加權平均，非牌告；與中信公告「起」利率口徑不同，不可直接比較。五大銀行＝台銀、合庫、一銀、華銀、土銀（非中國信託）"
    cards["bal_consumer"]["note"] = "已含購置住宅貸款等，勿與購置住宅貸款相加"
    cards["bal_construct"]["note"] = "對象為建商及土地開發，非零售房貸"
    cards["bal_other"]["note"] = "央行未單獨列示信用貸款；此為最接近信貸的分類（不含房貸、車貸、信用卡循環）"
    cards["rediscount"]["note"] = "房貸實際利率多為「定儲利率指數＋個人加碼」，重貼現率不直接決定房貸利率，僅作政策方向參考"
    def run(fn, cids):
        try:
            fn()
        except Exception as e:  # noqa
            print(f"[warn] stats step failed ({cids[0]}…): {e!r}")
            for cid in cids:
                if cards[cid]["status"] != "ok" and not cards[cid].get("error"):
                    cards[cid]["error"] = repr(e)[:200]
    run(lambda: cbc_cards(cards), [k for k in cards if not k.startswith("ctbc_")])
    run(lambda: ctbc_mortgage(cards["ctbc_mortgage"]), ["ctbc_mortgage"])
    run(lambda: ctbc_loan(cards["ctbc_loan"]), ["ctbc_loan"])
    run(lambda: ctbc_index(cards["ctbc_index"]), ["ctbc_index"])
    out = []
    for cid, c in cards.items():
        o = old.get(cid)
        if c["status"] == "ok":
            c["asof"] = now.isoformat(timespec="seconds")
            if cid.startswith("ctbc_"):  # 中信沒有歷史表：以我們自己上次記錄的值當「上期」
                key = c.pop("_key", None)
                if o and o.get("_key") and o["_key"] != key:
                    c["prev_period"], c["prev_value"] = o.get("period"), o.get("value")
                elif o:
                    c["prev_period"], c["prev_value"] = o.get("prev_period"), o.get("prev_value")
                c["_key"] = key
                c["note"] = (c["note"] or "") + "；「上期」為本站上次記錄值"
        elif o and o.get("status") in ("ok", "stale"):
            keep = dict(o)
            keep["status"] = "stale"
            keep["error"] = c.get("error")
            c = keep
        c.setdefault("error", None)
        out.append(c)
    # ---- 延伸指標＋歷史走勢（官方月資料）----
    try:
        from pathlib import Path
        import fetch_extra as fx
        hp = Path(__file__).parent / "data" / "stats_history.json"
        hist = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {}
        items = cbc_items()
        try:
            for cid, pts in fx.series_cbc(items).items():
                fx.hist_merge(hist, cid, pts)
        except Exception as e:  # noqa
            print(f"[warn] history backfill failed: {e!r}")
        extra, _st = fx.build_extra(items, hist, old)
        out += extra
        scale = {"nb_housing_amt": 0.01, "bal_house": 1e-6, "bal_construct": 1e-6, "bal_consumer": 1e-6, "bal_other": 1e-6, "dep_total": 1e-6, "dep_individual": 1e-6, "dep_private": 1e-6}
        for c in out:
            if c["id"] in hist:
                fx.attach_spark(c, hist, nd=4, scale=scale.get(c["id"], 1.0))
        hp.parent.mkdir(exist_ok=True)
        hp.write_text(json.dumps(hist, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except Exception as e:  # noqa
        print(f"[warn] extra stats failed: {e!r}")
    order = [GROUP_FLOW, GROUP_STOCK, "存量｜全體銀行存款餘額（月底）", "政策與風險｜選擇性信用管制、不動產授信與政策性貸款", "貨幣與信用", GROUP_POLICY, GROUP_CTBC]
    out.sort(key=lambda c: order.index(c["group"]) if c["group"] in order else 99)
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)", "cards": out}
