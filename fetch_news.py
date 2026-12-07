#!/usr/bin/env python3
"""大王Daily情報戰情室 — 每日新聞彙整（僅用標準函式庫，無需 API 金鑰）。
來源：Google News RSS（zh-TW/TW）＋ 金管會、央行官方 RSS。
只改寫 data/news.json。
"""
import json, re, sys, time, html, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET
from pathlib import Path

TZ = timezone(timedelta(hours=8))
ROOT = Path(__file__).parent
UA = "Mozilla/5.0 (compatible; dawang-news-bot/1.0; +https://github.com)"
GN = "https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"


def http_get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa
            last = e
            time.sleep(2 * (i + 1))
    raise last


BLOCK_SOURCES = {"www.tmgm.com", "TradingView", "Facebook", "Instagram", "YouTube"}


def norm(t):
    return re.sub(r"[\W_]+", "", t).lower()[:18]


def to_dt(s):
    try:
        d = parsedate_to_datetime(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(TZ)
    except Exception:
        return None


def clean(t):
    return html.unescape(re.sub(r"\s+", " ", t or "")).strip()


def tidy_title(t):
    """去掉轉載站／欄目尾巴，例如「 | 太報」「- 工商時報」。"""
    for _ in range(2):
        t = re.sub(r"\s*[|｜]\s*[^|｜]{1,12}$", "", t)
        t = re.sub(r"(?:\s[-–—]\s*|[-–—]\s+)[^-–—|｜]{1,10}$", "", t)
    return t.strip()


def bigrams(t):
    n = re.sub(r"[\W_]+", "", t).lower()
    return {n[i:i + 2] for i in range(len(n) - 1)}


def similar(a, b):
    if not a or not b:
        return False
    return len(a & b) / min(len(a), len(b)) >= 0.5


def fetch_google(query, window):
    url = GN.format(q=urllib.parse.quote(f"{query} {window}"))
    root = ET.fromstring(http_get(url))
    out = []
    for it in root.findall("./channel/item"):
        title = clean(it.findtext("title"))
        src_el = it.find("source")
        source = clean(src_el.text) if src_el is not None and src_el.text else ""
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3].strip()
        elif not source and " - " in title:
            title, source = title.rsplit(" - ", 1)
        dt = to_dt(it.findtext("pubDate"))
        title = tidy_title(title)
        link = (it.findtext("link") or "").strip()
        if title and link and dt:
            out.append({"title": title, "source": source or "Google 新聞", "url": link,
                        "time": dt.isoformat(), "official": False})
    return out


def fetch_official(feed, days):
    root = ET.fromstring(http_get(feed["url"]))
    cutoff = datetime.now(TZ) - timedelta(days=days)
    out = []
    for it in root.findall("./channel/item"):
        title = clean(it.findtext("title"))
        link = html.unescape((it.findtext("link") or "").strip())
        raw = it.findtext("pubDate")
        dt = to_dt(raw)
        if not (title and link and dt):
            continue
        date_only = bool(raw and "00:00:00" in raw)
        if date_only:  # 金管會只給日期（GMT 00:00 即台灣當日），固定為當日 00:00 +08:00
            u = to_dt(raw).astimezone(timezone.utc)
            dt = datetime(u.year, u.month, u.day, tzinfo=TZ)
        if dt < cutoff:
            continue
        out.append({"title": title, "source": feed["source"], "url": link,
                    "time": dt.isoformat(), "official": True, "date_only": date_only})
    return out


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    prev_path = ROOT / "data" / "news.json"
    prev = {}
    if prev_path.exists():
        try:
            prev = {c["id"]: c for c in json.loads(prev_path.read_text(encoding="utf-8")).get("categories", [])}
        except Exception:
            prev = {}
    per, cap = cfg["per_category"], cfg["max_per_source"]
    seen_titles, seen_urls = set(), set()
    cats, status = [], {}
    for c in cfg["categories"]:
        pool, ok = [], False
        try:
            if c.get("official"):
                pool += fetch_official(cfg["official_feeds"][c["official"]], cfg["official_window_days"])
            ok = True
        except Exception as e:
            print(f"[warn] {c['id']} official failed: {e}", file=sys.stderr)
        try:
            pool += fetch_google(c["query"], cfg["gn_window"])
            ok = True
        except Exception as e:
            print(f"[warn] {c['id']} google failed: {e}", file=sys.stderr)
        pool = [p for p in pool if p["source"] not in BLOCK_SOURCES]
        ex = c.get("exclude")
        if ex:
            pool = [p for p in pool if not re.search("|".join(map(re.escape, ex)), p["title"])]
        # 官方公告優先收錄（最多 8 則），其餘依時間新到舊補滿
        pool.sort(key=lambda x: (not x["official"], ""), reverse=False)
        pool.sort(key=lambda x: x["time"], reverse=True)
        off = [p for p in pool if p["official"]][:8]
        pool = off + [p for p in pool if not p["official"]]
        items, per_src, kept_bg = [], {}, []
        for it in pool:
            k = norm(it["title"])
            if k in seen_titles or it["url"] in seen_urls:
                continue
            bg = bigrams(it["title"])
            if any(similar(bg, x) for x in kept_bg):  # 同類別內近似標題（同一事件多家轉載）只留一則
                continue
            if not it["official"] and per_src.get(it["source"], 0) >= cap:
                continue
            per_src[it["source"]] = per_src.get(it["source"], 0) + 1
            items.append(it)
            kept_bg.append(bg)
            seen_titles.add(k); seen_urls.add(it["url"])
            if len(items) >= per:
                break
        items.sort(key=lambda x: x["time"], reverse=True)
        stale = False
        if not items and c["id"] in prev:  # 本次抓取失敗 → 沿用上次資料
            items, stale = prev[c["id"]].get("items", []), True
            for it in items:
                seen_titles.add(norm(it["title"]))
        status[c["id"]] = {"ok": ok, "stale": stale, "count": len(items)}
        cats.append({"id": c["id"], "name": c["name"], "items": items,
                     "sources": "金管會官方 RSS＋Google 新聞" if c["id"] == "fsc" else
                                "央行官方 RSS＋Google 新聞" if c["id"] == "cbc" else "Google 新聞",
                     "stale": stale})
    out = {"site": cfg["site_name"], "updated": datetime.now(TZ).isoformat(timespec="seconds"),
           "timezone": "Asia/Taipei (UTC+8)", "categories": cats}
    (ROOT / "data").mkdir(exist_ok=True)
    prev_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for c in cats:
        print(f"{c['name']}: {len(c['items'])}{' (stale)' if c['stale'] else ''}")
    # 房貸信貸官方數據（失敗不影響新聞）
    try:
        from fetch_stats import build_stats
        sp = ROOT / "data" / "stats.json"
        old = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else None
        st = build_stats(old)
        sp.write_text(json.dumps(st, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        for k in st["cards"]:
            print(f"  [{k['status']}] {k['title']}: {k['value']} ({k['period']})")
    except Exception as e:  # noqa
        print(f"[warn] stats failed: {e!r}", file=sys.stderr)
    # 法規更新（官方來源；失敗不影響其他）
    try:
        from fetch_reg import build_reg
        rp = ROOT / "data" / "reg.json"
        oldr = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None
        try:
            from fetch_stats import cbc_items
            cb = cbc_items()
        except Exception:
            cb = None
        reg = build_reg(oldr, cb)
        rp.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("  [法規]", {k: v["status"] for k, v in reg["sources"].items()}, len(reg["items"]), "則")
    except Exception as e:  # noqa
        print(f"[warn] reg failed: {e!r}", file=sys.stderr)
    # 熱門話題（Google 熱搜／搜尋建議、PTT；失敗不影響其他）
    try:
        from fetch_hot import build_hot
        hp = ROOT / "data" / "hot.json"
        oldh = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else None
        hot = build_hot(oldh)
        hp.write_text(json.dumps(hot, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("  [熱門] google:", hot["google"]["status"], "ptt:", hot["ptt"]["status"])
    except Exception as e:  # noqa
        print(f"[warn] hot failed: {e!r}", file=sys.stderr)
    # 今日摘要（固定規則，無 LLM）
    try:
        from fetch_summary import build_summary
        stp = ROOT / "data" / "stats.json"
        stats_now = json.loads(stp.read_text(encoding="utf-8")) if stp.exists() else None
        rgp = ROOT / "data" / "reg.json"
        reg_now = json.loads(rgp.read_text(encoding="utf-8")) if rgp.exists() else None
        sm = build_summary(out, stats_now, reg_now)
        (ROOT / "data" / "summary.json").write_text(json.dumps(sm, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        for b in sm["bullets"]:
            print(f"  [摘要:{b['tag']}] {b['text']} — {b['source']}")
    except Exception as e:  # noqa
        print(f"[warn] summary failed: {e!r}", file=sys.stderr)
    if all(len(c["items"]) == 0 for c in cats):
        sys.exit(1)


if __name__ == "__main__":
    main()
