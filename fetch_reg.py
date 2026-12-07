#!/usr/bin/env python3
"""法規更新（只用免登入的官方來源；以關鍵字篩選與房貸／信貸／授信／消金相關者）。

來源：
  * 金管會「最新法令函釋」RSS（含銀行局等所屬各局）  → 類型：新訂／修正／廢止／函令
  * 金管會「法規草案預告」RSS                          → 類型：預告
  * 全國法規資料庫「最新訊息」頁（跨機關法規命令、草案）→ 只留關鍵字相符者
  * 中央銀行新聞稿 RSS（選擇性信用管制、不動產抵押貸款等）
  * 金管會「裁罰案件」RSS（只收銀行／金控／洗錢／授信相關，視窗 90 天；中信體系與銀行者標示重點）
  * 聯徵中心「重要事項公告」RSS（防詐、個資、信用報告、授信月報）
  * 金融消費評議中心「最新消息」RSS
未接：銀行公會自律規範（未找到免登入 RSS）。任一來源失敗 → 沿用上次資料並標示。
"""
import re, html, json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from fetch_news import http_get, TZ

KW = ["房貸", "信貸", "授信", "消費金融", "消金", "信用管制", "個資", "個人資料", "洗錢", "公平待客", "銀行法", "金融消費者",
      "銀行", "貸款", "不動產抵押", "金融服務業", "詐騙", "徵信", "擔保", "金融機構", "利率", "金融消費", "存款"]
NEWLAW = "https://www.fsc.gov.tw/RSS/Newlaw?serno=201202290008&language=chinese"
NOTICE = "https://www.fsc.gov.tw/RSS/Noticelaw?serno=201202290010&language=chinese"
MOJ = "https://law.moj.gov.tw/News/NewsList.aspx"
FSC_PAGES = {"newlaw": "https://www.fsc.gov.tw/ch/home.jsp?id=128&parentpath=0,3", "notice": "https://www.fsc.gov.tw/ch/home.jsp?id=133&parentpath=0,3"}
ISSUER = {"金管銀": "金管會（銀行局）", "金管證": "金管會（證期局）", "金管保": "金管會（保險局）", "金管檢": "金管會（檢查局）", "金管法": "金管會（法律事務處）"}
WINDOW_DAYS = 45
PENALTY_DAYS = 90
PENALTY = "https://www.fsc.gov.tw/RSS/Messages?serno=201202290003&language=chinese"
JCIC = "https://www.jcic.org.tw/main_ch/Rss.ashx?uid=69&pid=37"
FOI = "https://www.foi.org.tw/Rss.ashx?Arti=16&Lang=1"
HL_RX = re.compile(r"中國信託|中信|台灣人壽|銀行")
PEN_RX = re.compile(r"銀行|金融控股|金控|洗錢|貸款|授信|中國信託|台灣人壽|信用卡|電子支付")
JCIC_RX = re.compile(r"防詐|詐|個資|個人資料|信用報告|授信|聯徵|信用資料")
FOI_RX = re.compile(r"評議|金融消費|詐|個資|個人資料|授信|聯徵|信用報告|資安|貸款")
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def kind(title, default):
    t = title
    if t.startswith("預告"):
        return "預告"
    if re.search(r"廢止|下架", t):
        return "廢止"
    if re.search(r"修正", t):
        return "修正"
    if re.search(r"訂定|訂頒|制定|增訂|公告.*為.*金融服務業|核准", t) and "解釋令" not in t:
        return "新訂"
    return default


def hit(t):
    return any(k in t for k in KW)


def fsc_rss(url, default, source):
    root = ET.fromstring(http_get(url))
    out = []
    for it in root.findall("./channel/item"):
        title = re.sub(r"\s+", " ", html.unescape(it.findtext("title") or "")).strip()
        desc = re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or ""))
        m = re.search(r"發文字號[:：]\s*(金管[銀證保檢法])", desc)
        issuer = ISSUER.get(m.group(1), "金管會") if m else "金管會"
        dt = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
        dt = datetime(dt.year, dt.month, dt.day, tzinfo=TZ)  # 只有日期（GMT 00:00 = 台灣當日）
        link = html.unescape(html.unescape(it.findtext("link") or "")).strip()
        out.append({"date": dt.date().isoformat(), "issuer": issuer, "title": title, "type": kind(title, default),
                    "url": link, "source": source, "match": hit(title) or "銀行局" in issuer})
    return out


def penalty():
    root = ET.fromstring(http_get(PENALTY))
    out = []
    for it in root.findall("./channel/item"):
        title = re.sub(r"\s+", " ", html.unescape(it.findtext("title") or "")).strip()
        dt = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc)
        link = html.unescape(html.unescape(it.findtext("link") or "")).strip()
        out.append({"date": dt.date().isoformat(), "issuer": "金管會", "title": title if len(title) <= 90 else title[:88] + "…",
                    "type": "裁罰", "url": link, "source": "金管會裁罰案件", "match": bool(PEN_RX.search(title)),
                    "hl": bool(HL_RX.search(title)), "win": PENALTY_DAYS})
    return out


def jcic():
    root = ET.fromstring(http_get(JCIC))
    out = []
    for it in root.findall("./channel/item"):
        title = re.sub(r"\s+", " ", html.unescape(it.findtext("title") or "")).strip()
        mm = re.match(r"^【([^】]*)】(.*)$", title)
        if mm:
            title = (mm.group(1) + "：" + mm.group(2).strip()) if mm.group(2).strip() else mm.group(1)
        if len(title) < 6:
            continue
        dt = parsedate_to_datetime(it.findtext("pubDate")).astimezone(TZ)
        out.append({"date": dt.date().isoformat(), "issuer": "聯徵中心", "title": title[:90], "type": "公告",
                    "url": html.unescape(it.findtext("link") or "").strip(), "source": "聯徵中心公告", "match": bool(JCIC_RX.search(title))})
    return out


def foi():
    t = http_get(FOI).decode("utf-8", "replace")
    out = []
    for blk in re.findall(r"(?s)<item>(.*?)</item>", t):
        title = html.unescape(re.search(r"<title>(.*?)</title>", blk, re.S).group(1)).strip()
        link = html.unescape(re.search(r"<link>(.*?)</link>", blk, re.S).group(1)).strip()
        link = re.sub(r"^https://https://", "https://", link).replace("foi.org.tw//", "foi.org.tw/")  # 來源連結格式錯誤，修正
        m = re.search(r"(?i)<pubdate>\w+, (\d+) (\w+) (\d{4})", blk)
        if not m:
            continue
        d = f"{int(m.group(3)):04d}-{MON[m.group(2)]:02d}-{int(m.group(1)):02d}"
        out.append({"date": d, "issuer": "金融消費評議中心", "title": title[:90], "type": "公告", "url": link,
                    "source": "金融評議中心公告", "match": bool(FOI_RX.search(title))})
    return out


def moj():
    h = http_get(MOJ).decode("utf-8", "replace")
    out = []
    for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", h):
        tds = re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)
        if len(tds) < 4:
            continue
        d = re.search(r"(\d{3})-(\d{2})-(\d{2})", tds[1])
        a = re.search(r'<a[^>]+href="([^"]+)"[^>]*>([^<]+)</a>', tds[3])
        if not (d and a):
            continue
        title = re.sub(r"\s+", " ", html.unescape(a.group(2))).strip()
        cat = re.sub(r"<[^>]+>|\s+", "", tds[2])
        iss = re.match(r"([^：:]{2,12})(?:公告|令)[：:]", title)
        if iss:
            title = title[iss.end():].strip()
        out.append({"date": f"{int(d.group(1)) + 1911}-{d.group(2)}-{d.group(3)}", "issuer": (iss.group(1) if iss else "各機關"),
                    "title": title, "type": kind(title, "預告" if "草案" in cat else "函令"),
                    "url": html.unescape(a.group(1)).strip(), "source": "全國法規資料庫", "match": hit(title)})
    return out


def cbc(items):
    out = []
    cutoff = datetime.now(TZ) - timedelta(days=WINDOW_DAYS)
    for it in items:
        t = it["title"]
        if it["pub"] >= cutoff and re.search(r"信用管制|不動產抵押|金融機構辦理|預告訂定|預告修正|辦法", t):
            out.append({"date": it["pub"].date().isoformat(), "issuer": "中央銀行", "title": t, "type": kind(t, "函令"),
                        "url": it["link"], "source": "中央銀行新聞稿", "match": True})
    return out


def build_reg(prev, cbc_items=None):
    prev = prev or {}
    now = datetime.now(TZ)
    srcs, items = {}, []
    plan = [("fsc_newlaw", "金管會 最新法令函釋 RSS", lambda: fsc_rss(NEWLAW, "函令", "金管會法令函釋")),
            ("fsc_notice", "金管會 法規草案預告 RSS", lambda: fsc_rss(NOTICE, "預告", "金管會法規預告")),
            ("moj", "全國法規資料庫 最新訊息", moj),
            ("fsc_penalty", "金管會 裁罰案件 RSS", penalty),
            ("jcic", "聯徵中心 重要事項公告 RSS", jcic),
            ("foi", "金融消費評議中心 最新消息 RSS", foi),
            ("cbc", "中央銀行新聞稿（信用管制等）", lambda: cbc(cbc_items) if cbc_items is not None else (_ for _ in ()).throw(ValueError("央行資料未取得")))]
    for sid, name, fn in plan:
        try:
            got = fn()
            srcs[sid] = {"name": name, "status": "live", "count": len(got)}
            items += got
        except Exception as e:  # noqa
            print(f"[warn] reg/{sid} failed: {e!r}")
            srcs[sid] = {"name": name, "status": "failed", "error": repr(e)[:120]}
    srcs["ba"] = {"name": "銀行公會 自律規範", "status": "not_connected", "error": "未找到免登入 RSS／公開清單，暫未接入"}
    failed = [s for s, v in srcs.items() if v["status"] == "failed"]
    if failed and prev.get("items"):  # 失敗來源沿用上次資料
        keep_src = {"fsc_newlaw": "金管會法令函釋", "fsc_notice": "金管會法規預告", "moj": "全國法規資料庫", "cbc": "中央銀行新聞稿", "fsc_penalty": "金管會裁罰案件", "jcic": "聯徵中心公告", "foi": "金融評議中心公告"}
        for old in prev["items"]:
            if any(old.get("source") == keep_src[f] for f in failed):
                old = dict(old)
                old["stale"] = True
                items.append(old)
        for f in failed:
            srcs[f]["status"] = "stale"
    seen, keep = set(), []
    for i in sorted(items, key=lambda x: x["date"], reverse=True):
        cutoff = (now - timedelta(days=i.get("win", WINDOW_DAYS))).date().isoformat()
        if not i.get("match") or i["date"] < cutoff:
            continue
        k = re.sub(r"\W+", "", i["title"])[:40]
        if k in seen:
            continue
        seen.add(k)
        i["new"] = i["date"] >= (now - timedelta(days=3)).date().isoformat()
        keep.append(i)
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)", "window_days": WINDOW_DAYS,
            "keywords": KW, "sources": srcs, "items": keep[:18]}
