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


CLUSTER_MAX = 3


def same_event(a, b):
    """事件層級的近似判斷（跨類別）：共同 bigram 佔較短標題 ≥45% 且至少 6 組，或 Jaccard ≥ 0.35。"""
    if not a or not b:
        return False
    inter = len(a & b)
    return (inter >= 6 and inter / min(len(a), len(b)) >= 0.45) or inter / len(a | b) >= 0.35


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
        if "news.google.com" in link and "hl=" not in link:  # 補上語系參數，避免開到非繁中/非台灣版
            link += ("&" if "?" in link else "?") + "hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
        if title and link and dt:
            out.append({"title": title, "source": source or "Google 新聞", "url": link,
                        "time": dt.isoformat(), "official": False})
    return out


def fetch_official(feed, days):
    root = ET.fromstring(http_get(feed["url"]))
    cutoff = datetime.now(TZ) - timedelta(days=days)
    keep = re.compile(feed["keep"]) if feed.get("keep") else None
    drop = re.compile(feed["drop"]) if feed.get("drop") else None
    out = []
    for it in root.findall("./channel/item"):
        title = clean(it.findtext("title"))
        link = html.unescape((it.findtext("link") or "").strip())
        raw = it.findtext("pubDate") or it.findtext("pubdate")
        dt = to_dt(raw)
        if not (title and link and dt):
            continue
        if keep and not keep.search(title):  # 只收與房貸／信貸／銀行監理相關的類型
            continue
        if drop and drop.search(title):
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


TWSE_URL = "https://openapi.twse.com.tw/v1/opendata/t187ap04_L"
TWSE_SRC = "臺灣證券交易所 重大訊息"
MOPS_URL = "https://mops.twse.com.tw/mops/#/web/t05st02"


def fetch_twse(codes):
    """TWSE 重大訊息 OpenAPI（官方；只提供最近一個交易日，所以每日累積保存近 7 天）。"""
    out = []
    for r in json.loads(http_get(TWSE_URL).decode("utf-8")):
        if str(r.get("公司代號")) not in codes:
            continue
        d, t = str(r.get("發言日期", "")), str(r.get("發言時間", "000000")).zfill(6)
        try:
            dt = datetime(int(d[:-4]) + 1911, int(d[-4:-2]), int(d[-2:]), int(t[:2]), int(t[2:4]), int(t[4:6]), tzinfo=TZ)
        except Exception:
            continue
        subj = clean(r.get("主旨 ") or r.get("主旨") or "")
        out.append({"title": f"【官方重訊】{r.get('公司名稱', '')}（{r.get('公司代號')}）：{subj}", "source": TWSE_SRC,
                    "url": MOPS_URL, "time": dt.isoformat(), "official": True, "kind": "重訊"})
    return out


def heat_score(it, now):
    age = (now - datetime.fromisoformat(it["time"])).total_seconds() / 3600
    rec = 4 if age <= 3 else 3 if age <= 6 else 2 if age <= 12 else 1 if age <= 24 else 0
    return 2 * min(it.get("outlets", 1), 6) + rec + (10 if it.get("kind") == "重訊" else 0) + (2 if it.get("official") else 0)


def trial_select(pool, cat, cfg, hours, state):
    """在不改動全域狀態下試選；回傳 (items, new_bigrams, new_urls)。"""
    now = datetime.now(TZ)
    cut = now - timedelta(hours=hours)
    seen_bg = list(state["bg"])
    seen_url = set(state["urls"])
    per, cap = cfg["per_category"], cfg["max_per_source"]
    cand = [p for p in pool if p["official"] or datetime.fromisoformat(p["time"]) >= cut]
    cand.sort(key=lambda x: x["time"], reverse=True)
    twse = [p for p in cand if p.get("kind") == "重訊"][:5]
    off = [p for p in cand if p["official"] and p.get("kind") != "重訊"][:8]
    pool2 = twse + off + [p for p in cand if not p["official"]]
    items, per_src, cnt_terms, new_bg = [], {}, {}, []
    clusters = []  # [(bigrams, 已收則數)]：同一事件在同一類別最多收 CLUSTER_MAX 則（不同媒體寫同一件事不洗版）
    for it in pool2:
        if it["url"] in seen_url:
            continue
        bg = bigrams(it["title"])
        if any(same_event(bg, x) for x in seen_bg):  # 事件層級去重（含跨類別；先處理的類別保留該事件）
            continue
        if not it["official"] and per_src.get(it["source"], 0) >= cap:
            continue
        capped = False
        for term, mx in (cat.get("cap_terms") or {}).items():
            if term in it["title"]:
                if cnt_terms.get(term, 0) >= mx:
                    capped = True
                cnt_terms[term] = cnt_terms.get(term, 0) + 1
        if capped:
            continue
        cl = next((c for c in clusters if len(bg & c[0]) >= 4 and len(bg & c[0]) / min(len(bg), len(c[0])) >= 0.13), None)
        if cl and cl[1] >= CLUSTER_MAX:
            continue
        if cl:
            cl[1] += 1
        else:
            clusters.append([set(bg), 1])
        per_src[it["source"]] = per_src.get(it["source"], 0) + 1
        items.append(it)
        seen_bg.append(bg)
        new_bg.append(bg)
        seen_url.add(it["url"])
        if len(items) >= per:
            break
    # 熱度：同一事件被幾家媒體報導（以整個候選池計，不只被選上的）＋時效＋官方／重訊加權
    cb = [(p["source"], bigrams(p["title"])) for p in cand]
    for it in items:
        b0 = bigrams(it["title"])
        it["outlets"] = len({src for src, b in cb if b is b0 or (len(b & b0) >= 5 and len(b & b0) / max(1, min(len(b), len(b0))) >= 0.25)} | {it["source"]})
        it["heat"] = heat_score(it, now)
    items.sort(key=lambda x: x["time"], reverse=True)
    items.sort(key=lambda x: -x["heat"])
    return items, new_bg, seen_url


def main():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    prev_path = ROOT / "data" / "news.json"
    prev = {}
    if prev_path.exists():
        try:
            prev = {c["id"]: c for c in json.loads(prev_path.read_text(encoding="utf-8")).get("categories", [])}
        except Exception:
            prev = {}
    foreign = re.compile(cfg["foreign_rx"])
    cue = re.compile(cfg["taiwan_cue_rx"])
    now = datetime.now(TZ)
    # TWSE 重大訊息（一次抓取，依類別分配）
    twse_all, twse_ok = [], True
    try:
        codes = set(sum([c.get("twse", []) for c in cfg["categories"]], []))
        twse_all = fetch_twse(codes)
    except Exception as e:
        twse_ok = False
        print(f"[warn] twse failed: {e}", file=sys.stderr)
    state = {"bg": [], "urls": set()}
    results, status, dropped_foreign = {}, {}, {}
    for c in sorted(cfg["categories"], key=lambda x: x["prio"]):  # 先處理較「專屬」的類別，事件只留在最相關的類別
        pool, ok = [], False
        try:
            if c.get("official"):
                pool += fetch_official(cfg["official_feeds"][c["official"]], cfg["official_window_days"])
            ok = True
        except Exception as e:
            print(f"[warn] {c['id']} official failed: {e}", file=sys.stderr)
        try:
            pool += fetch_google(c["query"], f"when:{max(cfg['gn_windows_hours']) // 24}d")
            ok = True
        except Exception as e:
            print(f"[warn] {c['id']} google failed: {e}", file=sys.stderr)
        if c.get("twse"):
            codes = set(c["twse"])
            fresh = [t for t in twse_all if any(f"（{k}）" in t["title"] for k in codes)]
            old = [i for i in prev.get(c["id"], {}).get("items", []) if i.get("kind") == "重訊"
                   and datetime.fromisoformat(i["time"]) >= now - timedelta(days=cfg["twse_window_days"])]
            seen = {i["title"] for i in fresh}
            pool += fresh + [i for i in old if i["title"] not in seen]
        pool = [p for p in pool if p["source"] not in BLOCK_SOURCES and not re.search(r"討論牆|俠盜獵車手", p["title"])]  # 討論牆＝使用者貼文，非新聞
        ex = c.get("exclude")
        if ex:
            rx = re.compile("|".join(map(re.escape, ex)))
            pool = [p for p in pool if not rx.search(p["title"])]
        if c.get("require"):
            rq = re.compile(c["require"])
            pool = [p for p in pool if p["official"] or rq.search(p["title"])]
        if c.get("require_cue"):  # 必須與台灣有關（例：央行類別只收台灣央行）
            pool = [p for p in pool if p["official"] or cue.search(p["title"]) or re.search(r"理監事會|重貼現率|信用管制|不動產貸款|央行總裁", p["title"])]
        if c.get("foreign"):  # 只留台灣相關：標題含外國關鍵字且沒有台灣線索者剔除
            keep, dr = [], []
            for p in pool:
                (dr if (not p["official"] and foreign.search(p["title"]) and not cue.search(p["title"])) else keep).append(p)
            pool = keep
            dropped_foreign[c["id"]] = [p["title"] for p in dr]
        items = None
        for hrs in cfg["gn_windows_hours"]:
            items, nbg, nurls = trial_select(pool, c, cfg, hrs, state)
            if len(items) >= cfg["min_target"]:
                break
        state["bg"] += nbg
        state["urls"] = nurls
        stale = False
        if not items and c["id"] in prev:  # 本次抓取失敗 → 沿用上次資料
            items, stale = prev[c["id"]].get("items", []), True
        status[c["id"]] = {"ok": ok, "stale": stale, "count": len(items)}
        srcs = ["Google 新聞"]
        if c.get("official"):
            srcs.insert(0, cfg["official_feeds"][c["official"]]["source"] + "官方 RSS（僅相關類型、近7天）")
        if c.get("twse"):
            srcs.insert(0, "證交所重大訊息 OpenAPI")
        results[c["id"]] = {"id": c["id"], "name": c["name"], "items": items, "sources": "＋".join(srcs), "stale": stale}
    cats = [results[c["id"]] for c in cfg["categories"]]  # 顯示順序＝config 順序
    out = {"site": cfg["site_name"], "updated": now.isoformat(timespec="seconds"),
           "timezone": "Asia/Taipei (UTC+8)", "twse_ok": twse_ok, "categories": cats}
    (ROOT / "data").mkdir(exist_ok=True)
    prev_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for c in cats:
        print(f"{c['name']}: {len(c['items'])}{' (stale)' if c['stale'] else ''}")
    for k, v in dropped_foreign.items():
        if v:
            print(f"  [外國相關剔除:{k}] {len(v)} 則，例：{v[:3]}")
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
    # 中信 vs 同業（各行官網公開產品頁）
    try:
        from fetch_bank import build_bank
        bp = ROOT / "data" / "bank_compare.json"
        oldb = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else None
        stp0 = ROOT / "data" / "stats.json"
        bk = build_bank(oldb, json.loads(stp0.read_text(encoding="utf-8")) if stp0.exists() else None)
        bp.write_text(json.dumps(bk, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("  [同業比較]", {r["name"] + ("房" if r["product"] == "mortgage" else "信"): r["status"] for r in bk["rows"]})
    except Exception as e:  # noqa
        print(f"[warn] bank compare failed: {e!r}", file=sys.stderr)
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
    # 熱門話題（詞雲；失敗不影響其他）
    hot = None
    try:
        from fetch_hot import build_hot
        hp = ROOT / "data" / "hot.json"
        oldh = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else None
        hot = build_hot(oldh, out)
        hp.write_text(json.dumps(hot, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("  [熱門] cloud:", len(hot.get("cloud", [])), "terms; status", {k: hot[k]["status"] for k in ("google", "ptt") if k in hot})
    except Exception as e:  # noqa
        print(f"[warn] hot failed: {e!r}", file=sys.stderr)
    # 熱度加權：標題命中今日詞雲前 20 大詞（PTT／搜尋建議／新聞共同熱詞）者 +1~2，並依熱度重排後寫回
    try:
        from fetch_hot import find_terms
        top = {c["term"] for c in (hot.get("cloud") or [])[:20]} if hot else set()
        for c in cats:
            for it in c["items"]:
                it["mention"] = min(2, len(find_terms(it["title"]) & top)) if top else 0
                it["heat"] = it.get("heat", 0) + it["mention"]
            c["items"].sort(key=lambda x: x["time"], reverse=True)
            c["items"].sort(key=lambda x: -x.get("heat", 0))
        prev_path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("  [熱度] 各分類 Top3：", {c["id"]: [(i.get("heat"), i.get("outlets")) for i in c["items"][:3]] for c in cats})
    except Exception as e:  # noqa
        print(f"[warn] heat rank failed: {e!r}", file=sys.stderr)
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
    # 各區塊「AI 重點」（GitHub Models 免費額度；失敗退回規則式摘要）
    try:
        from fetch_ai import build_ai
        ap = ROOT / "data" / "ai.json"
        olda = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else None
        ai = build_ai(out, olda)
        ap.write_text(json.dumps(ai, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("  [AI重點]", ai["status"], ai.get("model"), {k: v["mode"] for k, v in ai["blocks"].items()})
    except Exception as e:  # noqa
        print(f"[warn] ai failed: {e!r}", file=sys.stderr)
    if all(len(c["items"]) == 0 for c in cats):
        sys.exit(1)


if __name__ == "__main__":
    main()
