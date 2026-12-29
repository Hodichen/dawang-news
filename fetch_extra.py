#!/usr/bin/env python3
"""資料面板的延伸指標（只用官方、免登入來源；抓不到一律顯示「資料暫缺」，絕不估算）。

新增卡片：
  * ctrl_rule      選擇性信用管制現行成數（規則卡；來源＝央行理監事會決議新聞稿，會自動核對原文並偵測是否有新決議）
  * restricted_2nd 本國銀行新承作受限不動產貸款（第2戶，最新度數列）  央行 xlsx（每月底更新）
  * re_concentration 全體銀行不動產貸款集中度                          央行 xlsx（每月底更新）
  * qingan_total / qingan_30  公股銀行青安貸款累計撥貸                  財政部國庫署 pdf（需 pdftotext）
  * m1b_yoy / m2_yoy  M1B、M2 年增率                                  央行新聞稿「金融情況」（每月約 23 日）
  * npl_re         購屋／建築貸款逾放比 — 暫缺（金管會僅在新聞稿揭露，無可擷取的原始檔）
  * link-out       銀行法72-2不動產放款比率、住宅價格指數
歷史：data/stats_history.json（只存官方月資料，供迷你走勢圖；回補僅用央行附表內建的官方月序列）。
"""
import re, json, csv, io, subprocess, tempfile, urllib.parse, os
from datetime import datetime
from fetch_stats import (http_get, TZ, text_of, read_xlsx_rows, num, MONTHS, roc_ym, sign, direction, card,
                         attachment_url, fmt_amount)

HIST_KEEP = 48  # V2：保留 48 個月，供 36 個月走勢與年增率
SPARK_N = 12
GROUP_CREDIT = "政策與風險｜選擇性信用管制、不動產授信與政策性貸款"
GROUP_MONEY = "貨幣與信用"
GROUP_DEPOSIT = "存量｜全體銀行存款餘額（月底）"
CBC_DEPOSIT_URL = "https://www.cbc.gov.tw/public/data/OpenData/%E7%B6%93%E7%A0%94%E8%99%95/EI79M01.csv"
CBC_DEPOSIT_SOURCE = "中央銀行 全體銀行存款餘額（存戶部門別；EI79M01）"
DEPOSIT_FIELDS = {"dep_total": ("全體銀行 存款餘額合計", "合計-原始值"), "dep_individual": ("全體銀行 個人存款餘額", "個人-原始值"), "dep_private": ("全體銀行 民營企業存款餘額", "民營企業-原始值")}
CBC_RULE_PAGE = "https://www.cbc.gov.tw/tw/cp-302-197347-b0c83-1.html"
CBC_RE_PAGE = "https://www.cbc.gov.tw/tw/cp-4215-124958-228b5-1.html"
CBC_RESTRICT_PAGE = "https://www.cbc.gov.tw/tw/cp-5241-132381-e3fe7-1.html"
CBC_SCHEDULE_PAGE = "https://www.cbc.gov.tw/tw/cp-302-197354-6795d-1.html"
CBC_XLSX = "https://www.cbc.gov.tw/public/data/Ebanking/%s.xlsx"
NTA_PAGE = "https://www.nta.gov.tw/singlehtml/251?cntId=nta_9979_251"
MOF_PDF = "https://service.mof.gov.tw/public/Data/statistic/Other_Statistics/" + urllib.parse.quote("安心貸款").replace("%", "%%") + "%d%02d.pdf"
BANKING_STAT = "https://www.banking.gov.tw/ch/home.jsp?id=595&parentpath=0"
MOI_PIP = "https://pip.moi.gov.tw/"
RULE_DATE = datetime(2026, 12, 18, tzinfo=TZ)
RULE_MEETING_DATE = datetime(2026, 12, 17, tzinfo=TZ)
NEXT_MEETING = "2027年3月18日（週四）"
# 央行 2026/9/17 新聞稿已核對之歷史點（用於迷你走勢圖；兩點皆為該新聞稿原文）
SEED = {"re_concentration": [["2026-03", 35.56], ["2026-07", 34.44]]}


def _q(u):
    p = urllib.parse.urlsplit(u)
    return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(p.path), p.query, ""))


# ---------- 歷史 ----------
def hist_merge(hist, cid, points):
    cur = {p: v for p, v in hist.get(cid, [])}
    for p, v in points:
        cur[p] = v
    hist[cid] = [[p, cur[p]] for p in sorted(cur)][-HIST_KEEP:]


def attach_spark(c, hist, nd=3, scale=1.0):
    pts = hist.get(c["id"], [])[-SPARK_N:]
    if len(pts) >= 3:
        c["spark"] = [round(v * scale, nd) for _, v in pts]
        c["spark_periods"] = [p for p, _ in pts]


def series_cbc(items):
    """由央行附表（含完整月序列）取最近 HIST_KEEP（48）個月的官方月資料，回傳 {card_id: [[YYYY-MM, value], ...]}。"""
    from fetch_stats import latest_monthly
    out = {}
    # 五大銀行
    (y, m), it = latest_monthly(items, r"(\d+)年(\d+)月五大銀行新承做放款平均利率")
    rows = read_xlsx_rows(http_get(attachment_url(it["link"], "xls")))
    mrows = [r for r in rows if str(r.get(13, "")).strip().split(" ")[0].rstrip(".") in [x.rstrip(".") for x in MONTHS]
             and r.get(2) is not None and re.match(r"^\s*\d", str(r.get(0, "")))]
    last = mrows[-HIST_KEEP:]
    ay, am = y + 1911, m
    seq = []
    for r in reversed(last):
        lab = str(r.get(13)).strip().split(" ")[0].rstrip(".")
        if lab != MONTHS[am - 1].rstrip("."):
            break
        seq.append((f"{ay}-{am:02d}", r))
        am -= 1
        if am == 0:
            am, ay = 12, ay - 1
    for cid, ci, sc in (("nb_housing_rate", 2, 1), ("nb_housing_amt", 1, 1), ("nb_consumer_rate", 8, 1), ("nb_total_rate", 10, 1)):
        out[cid] = [[p, num(r[ci])] for p, r in reversed(seq) if r.get(ci) not in (None, "--")]
    # 全體銀行餘額
    try:
        import xlrd
        (y, m), it = latest_monthly(items, r"(\d+)年(\d+)月消費者貸款及建築貸款餘額統計")
        sh = xlrd.open_workbook(file_contents=http_get(attachment_url(it["link"], "xls"))).sheet_by_index(0)
        lab = lambda r: str(sh.cell_value(r, 11)).strip().split(" ")[0]
        mr = [r for r in range(sh.nrows) if lab(r) in MONTHS and isinstance(sh.cell_value(r, 2), float)][-HIST_KEEP:]
        ay, am = y + 1911, m
        seq = []
        for r in reversed(mr):
            if lab(r) != MONTHS[am - 1]:
                break
            seq.append((f"{ay}-{am:02d}", r))
            am -= 1
            if am == 0:
                am, ay = 12, ay - 1
        for cid, col in (("bal_house", 3), ("bal_construct", 10), ("bal_consumer", 2), ("bal_other", 8)):
            out[cid] = [[p, float(sh.cell_value(r, col))] for p, r in reversed(seq)]
    except ImportError:
        pass
    return out


# ---------- 卡片 ----------
def mk(cid, title, source, url, group=GROUP_CREDIT, **kw):
    return card(cid, group, title, source, url, **kw)


def ctrl_rule(items):
    c = mk("ctrl_rule", "選擇性信用管制：現行貸款成數（第十次）", "中央銀行 2026/12/17 理監事會決議與修正對照表", CBC_RULE_PAGE)
    t = re.sub(r"\s+", "", text_of(http_get(CBC_RULE_PAGE).decode("utf-8", "replace")))
    checks = [r"自本年12月18日起實施", r"刪除自然人第2戶購屋貸款之貸款成數上限規定", r"均由3成調升為4成",
              r"臺北市由7千萬元以上調整為8千萬元以上", r"新北市由6千萬元以上調整為7千萬元以上",
              r"其他地區由4千萬元以上調整為5千萬元以上", r"刪除工業區閒置土地抵押貸款規定",
              r"刪除貸款成數上限，無寬限期"]
    if not all(re.search(x, t) for x in checks):
        raise ValueError("央行第十次修正原文不符預期，須人工核對")
    c.update(status="ok", value="第2戶取消成數上限", period="2026年12月18日起實施（第十次）",
             prev_period="第九次（2026/9/18–12/17）", prev_value="第2戶最高7成", change="取消央行成數上限；仍無寬限期", dir="up",
             bars=[["公司法人購置住宅", 40], ["自然人第1戶（非高價）", None], ["自然人第2戶（非高價）", None],
                   ["第3戶以上", 40], ["高價住宅", 40], ["餘屋貸款", 40], ["購地貸款", 50], ["工業區閒置土地（刪除管制）", None]],
             lines=["公司法人購屋最高4成，無寬限期", "自然人名下有房屋者第1戶：不設成數限制、無寬限期",
                    "自然人第2戶：取消央行成數上限、仍無寬限期", "第3戶以上及高價住宅最高4成，無寬限期",
                    "餘屋貸款最高4成", "高價住宅門檻：台北8,000萬、新北7,000萬、其他5,000萬元",
                    "購地貸款維持5成、保留1成動工款並檢附具體興建計畫", "工業區閒置土地抵押貸款：刪除管制規定"],
             note=f"下次理監事會：{NEXT_MEETING}（央行預定日程）。取消央行成數上限不等於可全額貸款或保證核貸；仍按銀行授信與其他適用規定。")
    newer = [i for i in items if i["title"] == "中央銀行理監事聯席會議決議新聞稿" and i["pub"] > RULE_MEETING_DATE.replace(hour=23)]
    if newer:
        d = max(newer, key=lambda i: i["pub"])["pub"]
        c["warn"] = f"央行已於 {d.year}/{d.month:02d}/{d.day:02d} 發布新一次理監事會決議，現行成數可能已調整，請至來源核對"
        c["status"] = "stale"
    c["published"] = next((i["pub"].isoformat(timespec="seconds") for i in items if i.get("title") == "中央銀行理監事聯席會議決議新聞稿" and i["pub"].date() == RULE_MEETING_DATE.date()), "2026-12-17T16:48:00+08:00")
    c["extra_links"] = [{"label": "理監事會預定日程", "url": CBC_SCHEDULE_PAGE}]
    return c


def restricted_2nd():
    c = mk("restricted_2nd", "本國銀行新承作受限貸款：自然人第2戶（最新度數列）", "中央銀行 受限不動產貸款情形（月）", CBC_RESTRICT_PAGE)
    rows = read_xlsx_rows(http_get(_q(CBC_XLSX % "本國銀行新承作受限不動產貸款情形")))
    per = next((str(r.get(1)) for r in rows[:5] if re.match(r"\d+年\d+月$", str(r.get(1, "")))), None)
    mm = re.match(r"(\d+)年(\d+)月", per or "")
    if not mm:
        raise ValueError("附表找不到資料期")
    hdr = " ".join(str(v) for r in rows[:4] for v in r.values() if v)
    if "撥款金額" not in hdr or "加權平均" not in hdr:
        raise ValueError("附表欄位標題對不上")
    # 第2戶群組：「第2戶」列起，到「第3戶以上」之前的所有「全國」列；取最後一列＝最新度數
    i2 = next(i for i, r in enumerate(rows) if str(r.get(3, "")).startswith("第2戶"))
    i3 = next(i for i, r in enumerate(rows) if str(r.get(3, "")).startswith("第3戶以上"))
    grp = [r for r in rows[i2:i3] if str(r.get(4, "")).startswith("全國")]
    if not grp:
        raise ValueError("找不到第2戶全國列")
    last = grp[-1]
    amt, pct = num(last[5]), num(last[6])
    lab = str(last[4])
    c.update(status="ok", value=f"{pct:.2f}%", period=roc_ym(int(mm.group(1)), int(mm.group(2))),
             lines=[f"撥款金額 {amt:.2f} 億元", f"加權平均貸款成數 {pct:.2f}%（官方附表：{lab}）"],
             note="僅含當月新撥款案件，依附表最新度數列。歷史數據不代表目前成數上限；2026/12/18 起第2戶央行成數上限已取消。不同度數不可直接比較。",
             _key=f"{per}|{amt}|{pct}")
    return c


def deposit_series(raw):
    """央行 EI79M01 單位為新台幣百萬元；嚴格核對表頭、月期、同月完整資料。"""
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    cols = {field for _, field in DEPOSIT_FIELDS.values()}
    if not {"期間", *cols}.issubset(set(rows.fieldnames or [])):
        raise ValueError("央行存款 CSV 表頭變更")
    pts = {}
    for r in rows:
        m = re.fullmatch(r"(\d{4})M(0[1-9]|1[0-2])", (r.get("期間") or "").strip())
        if not m:
            continue
        period = f"{m.group(1)}-{m.group(2)}"
        if period in pts:
            raise ValueError("央行存款 CSV 期別重複")
        vals = {}
        for cid, (_, field) in DEPOSIT_FIELDS.items():
            v = (r.get(field) or "").strip().replace(",", "")
            if re.fullmatch(r"\d+", v):
                vals[cid] = int(v)
        pts[period] = vals
    if not pts:
        raise ValueError("央行存款 CSV 無資料")
    latest = max(pts)
    if len(pts[latest]) != len(DEPOSIT_FIELDS) or any(v <= 0 for v in pts[latest].values()) or latest > datetime.now(TZ).strftime("%Y-%m"):
        raise ValueError("央行存款最新資料期／欄位異常")
    if pts[latest]["dep_individual"] + pts[latest]["dep_private"] > pts[latest]["dep_total"]:
        raise ValueError("央行存款分項超過總額")
    return {cid: [[p, pts[p][cid]] for p in sorted(pts) if cid in pts[p]][-HIST_KEEP:] for cid in DEPOSIT_FIELDS}


def deposit_cards(hist):
    from fetch_stats import amount_card
    series = deposit_series(http_get(CBC_DEPOSIT_URL))
    out = []
    for cid, seq in series.items():
        if hist.get(cid) and seq[-1][0] < hist[cid][-1][0]:
            raise ValueError("央行存款資料期倒退，保留上次成功值")
    for cid, (title, _) in DEPOSIT_FIELDS.items():
        seq = series[cid]; p, v = seq[-1]
        y,m = map(int,p.split("-")); prevp = f"{y-1}-12" if m==1 else f"{y}-{m-1:02d}"
        prev = dict(seq).get(prevp)
        # Replace the available official series, including historical revisions.
        hist[cid] = seq
        c = mk(cid, title, CBC_DEPOSIT_SOURCE, CBC_DEPOSIT_URL, group=GROUP_DEPOSIT)
        amount_card(c, v, prev, p+"月底", prevp+"月底", note="存戶部門別月末存量，原始單位新台幣百萬元；不等於M2，個人及民營企業為總額之分項，勿重複相加。")
        c["extra_links"] = [{"label":"央行資料集及欄位","url":"https://data.gov.tw/dataset/6543"},{"label":"金融統計月報表16C（單位與數據）","url":"https://www.cbc.gov.tw/public/data/EBOOKXLS/081_EI79_A4L.pdf"}]
        out.append(c)
    return out


def re_concentration(hist):
    c = mk("re_concentration", "全體銀行 不動產貸款集中度（不動產貸款／總放款）", "中央銀行 不動產貸款相關資訊", CBC_RE_PAGE)
    rows = read_xlsx_rows(http_get(_q(CBC_XLSX % "不動產貸款相關資訊")))
    per = next((str(r.get(1)) for r in rows[:6] if re.match(r"\d+年\d+月底", str(r.get(1, "")))), None)
    val = next((r.get(2) for r in rows[:8] if "不動產貸款占總放款比率" in str(r.get(1, ""))), None)
    mm = re.match(r"(\d+)年(\d+)月底", per or "")
    if not (mm and val):
        raise ValueError("附表格式對不上")
    v = round(float(val) * 100, 2)
    p = f"{int(mm.group(1)) + 1911}-{int(mm.group(2)):02d}"
    hist_merge(hist, "re_concentration", SEED["re_concentration"])
    hist_merge(hist, "re_concentration", [[p, v]])
    prev = [pt for pt in hist["re_concentration"] if pt[0] < p]
    d = v - prev[-1][1] if prev else None
    c.update(status="ok", value=f"{v:.2f}%", period=f"{int(mm.group(1)) + 1911}年{int(mm.group(2))}月底",
             gauge={"value": v, "max": 37.61, "label": "近期高點 37.61%（2024/6，央行9/17新聞稿）", "unit": "%"},
             note="全體銀行＝本國銀行＋外國及大陸銀行在台分行；不動產貸款＝購置住宅＋房屋修繕＋建築貸款。與金管會「銀行法72-2不動產放款比率」口徑不同，不可相比。")
    if prev:
        pp = prev[-1][0]
        c.update(prev_period=f"{pp[:4]}年{int(pp[5:])}月底（央行9/17新聞稿公布點）", prev_value=f"{prev[-1][1]:.2f}%",
                 change=("持平" if abs(d) < 1e-9 else f"{sign(d, 2)} 個百分點"), dir=direction(d))
    return c


def _pdftext(b):
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(b)
        name = f.name
    try:
        import unicodedata
        return unicodedata.normalize("NFKC", subprocess.run(["pdftotext", "-layout", name, "-"], capture_output=True, text=True, timeout=60, check=True).stdout)
    finally:
        os.unlink(name)


def qingan(hist):
    now = datetime.now(TZ)
    y, m = now.year - 1911, now.month
    txt = None
    for _ in range(5):
        try:
            cand = _pdftext(http_get(MOF_PDF % (y, m), tries=1))
            if "公股銀行辦理青年安心成家貸款" in cand:
                txt = cand
                break
        except FileNotFoundError:
            raise ValueError("執行環境沒有 pdftotext")
        except Exception:
            pass
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    if not txt:
        raise ValueError("找不到財政部青安貸款統計 PDF")
    pm = re.search(r"截至(\d+)年(\d+)月底", txt)
    t30 = re.search(r"青安3\.0\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)", txt)
    tot = re.search(r"\n\s*合計\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)\s+([\d,]+)", txt)
    if not (pm and t30 and tot):
        raise ValueError("青安統計 PDF 格式對不上")
    ry, rm = int(pm.group(1)), int(pm.group(2))
    per = f"{ry + 1911}年{rm}月底"
    pkey = f"{ry + 1911}-{rm:02d}"
    # 撥貸情形：累計戶數(3)、金額(4) 為每列倒數第 4、3 個數字之前… 欄序：受理(本月戶,金,累戶,金) 撥貸(本月戶,金,累戶,金)
    tot_h, tot_a = int(tot.group(7).replace(",", "")), int(tot.group(8).replace(",", ""))
    t30_h, t30_a = int(t30.group(7).replace(",", "")), int(t30.group(8).replace(",", ""))
    hist_merge(hist, "qingan_total", [[pkey, tot_h]])
    hist_merge(hist, "qingan_30", [[pkey, t30_h]])
    out = []
    for cid, title, h, a, note in (
            ("qingan_total", "公股銀行 青安貸款 累計撥貸（2010/12 起）", tot_h, tot_a, "8 家公股銀行自有資金辦理；累計含青安1.0／2.0／3.0。"),
            ("qingan_30", "青安3.0 累計撥貸（2026/8/1 起）", t30_h, t30_a, "青安3.0 自 2026/8/1 實施，申辦期程至 2029/7/31。")):
        c = mk(cid, title, "財政部國庫署 公股銀行青安貸款統計", NTA_PAGE, group=GROUP_CREDIT)
        c.update(status="ok", value=f"{h:,} 戶", period=per, lines=[f"累計撥貸金額 {a:,} 億元"], note=note,
                 extra_links=[{"label": "統計表 PDF", "url": MOF_PDF % (ry, rm)}])
        pts = hist.get(cid, [])
        prev = [p for p in pts if p[0] < pkey]
        if prev:
            d = h - prev[-1][1]
            c.update(prev_period=f"{prev[-1][0][:4]}年{int(prev[-1][0][5:])}月底", prev_value=f"{prev[-1][1]:,} 戶",
                     change=f"{sign(d, 0)} 戶", dir=direction(d))
        out.append(c)
    return out


def money_cards(items, hist):
    from fetch_stats import latest_monthly
    pts = {"m1b_yoy": [], "m2_yoy": []}
    link = {}
    for it in items:
        m = re.match(r"(\d+)年(\d+)月金融情況$", it["title"])
        if not m:
            continue
        t = text_of(it["desc"])
        g = re.search(r"M1B\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+M2\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)", t)
        if not g:
            continue
        p = f"{int(m.group(1)) + 1911}-{int(m.group(2)):02d}"
        pts["m1b_yoy"].append([p, float(g.group(2))])
        pts["m2_yoy"].append([p, float(g.group(5))])
        link[p] = it
    if not link:
        raise ValueError("找不到金融情況新聞稿")
    for cid in pts:
        hist_merge(hist, cid, pts[cid])
    last = max(link)
    it = link[last]
    out = []
    for cid, title in (("m1b_yoy", "M1B 年增率（日平均）"), ("m2_yoy", "M2 年增率（日平均）")):
        c = mk(cid, title, "中央銀行 新聞稿「金融情況」", it["link"], group=GROUP_MONEY)
        series = hist[cid]
        cur = series[-1]
        prev = series[-2] if len(series) > 1 else None
        d = cur[1] - prev[1] if prev else None
        c.update(status="ok", value=f"{cur[1]:.2f}%", period=f"{cur[0][:4]}年{int(cur[0][5:])}月",
                 note="日平均、未經季節調整的年增率；每月約23日公布。", published=it["pub"].isoformat(timespec="seconds"))
        if prev:
            c.update(prev_period=f"{prev[0][:4]}年{int(prev[0][5:])}月", prev_value=f"{prev[1]:.2f}%",
                     change=("持平" if abs(d) < 1e-9 else f"{sign(d, 2)} 個百分點"), dir=direction(d))
        out.append(c)
    return out


def static_cards():
    c1 = mk("npl_re", "本國銀行 購屋／建築貸款逾放比", "金管會銀行局 金融統計", BANKING_STAT,
            note="金管會僅在新聞稿揭露此二項比率，銀行局頁面無可自動擷取的原始檔；為避免引用二手數字，暫不顯示，請見來源。",
            error="無可擷取之官方原始檔")
    c2 = mk("art72_2", "銀行法72-2 不動產放款比率（本國銀行平均）", "金管會銀行局 金融統計", BANKING_STAT,
            note="金管會每月底公布；無固定機器可讀檔，請至來源查詢（與央行「不動產貸款集中度」口徑不同）。", status="linkout")
    c3 = mk("house_price_idx", "住宅價格指數", "內政部不動產資訊平台", MOI_PIP,
            note="官方指數發布頁面為互動式查詢，無固定檔案可自動擷取，請見來源。", status="linkout")
    return [c1, c2, c3]


def build_extra(items, hist, prev_cards):
    """回傳 (cards, status_map)。每張卡片失敗時沿用上次成功值並標示。"""
    cards, st = [], {}

    def run(cid_list, fn):
        try:
            res = fn()
            res = res if isinstance(res, list) else [res]
            for c in res:
                c["asof"] = datetime.now(TZ).isoformat(timespec="seconds")
                cards.append(c)
                st[c["id"]] = c["status"]
        except Exception as e:  # noqa
            print(f"[warn] extra {cid_list} failed: {e!r}")
            for cid in cid_list:
                o = prev_cards.get(cid)
                if o and o.get("status") in ("ok", "stale") and o.get("value"):
                    o = dict(o)
                    o["status"] = "stale"
                    cards.append(o)
                    st[cid] = "stale"
                else:
                    c = mk(cid, TITLES[cid][0], TITLES[cid][1], TITLES[cid][2], group=TITLES[cid][3], error=repr(e)[:200])
                    cards.append(c)
                    st[cid] = "missing"
    run(["ctrl_rule"], lambda: ctrl_rule(items))
    run(list(DEPOSIT_FIELDS), lambda: deposit_cards(hist))
    run(["restricted_2nd"], restricted_2nd)
    run(["re_concentration"], lambda: re_concentration(hist))
    run(["qingan_total", "qingan_30"], lambda: qingan(hist))
    run(["m1b_yoy", "m2_yoy"], lambda: money_cards(items, hist))
    for c in static_cards():
        cards.append(c)
        st[c["id"]] = c["status"]
    return cards, st


TITLES = {
    "ctrl_rule": ("選擇性信用管制：現行貸款成數（第十次）", "中央銀行 理監事會決議新聞稿", CBC_RULE_PAGE, GROUP_CREDIT),
    "restricted_2nd": ("本國銀行新承作受限貸款：自然人第2戶（最新度數列）", "中央銀行 受限不動產貸款情形（月）", CBC_RESTRICT_PAGE, GROUP_CREDIT),
    "re_concentration": ("全體銀行 不動產貸款集中度", "中央銀行 不動產貸款相關資訊", CBC_RE_PAGE, GROUP_CREDIT),
    "qingan_total": ("公股銀行 青安貸款 累計撥貸（2010/12 起）", "財政部國庫署", NTA_PAGE, GROUP_CREDIT),
    "qingan_30": ("青安3.0 累計撥貸（2026/8/1 起）", "財政部國庫署", NTA_PAGE, GROUP_CREDIT),
    "m1b_yoy": ("M1B 年增率", "中央銀行 金融情況", "https://www.cbc.gov.tw/tw/lp-302-1.html", GROUP_MONEY),
    "m2_yoy": ("M2 年增率", "中央銀行 金融情況", "https://www.cbc.gov.tw/tw/lp-302-1.html", GROUP_MONEY),
}

TITLES.update({cid: (title, CBC_DEPOSIT_SOURCE, CBC_DEPOSIT_URL, GROUP_DEPOSIT) for cid, (title, _) in DEPOSIT_FIELDS.items()})
