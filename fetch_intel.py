#!/usr/bin/env python3
"""V2 情報層（規則式、零成本、不呼叫任何 AI／付費 API）。由 fetch_news.py 在所有抓取完成後呼叫 build_all()。

產出：
  data/news.json             （就地加上每則新聞的 imp 業務重要性分數與 imp_parts；熱度 heat 保持不變、分開呈現）
  data/executive_brief.json  每日主管晨報（5–8 件事件；規則式，僅依標題整理，標示事實／分析／預測／待確認）
  data/market_dashboard.json 房貸／信貸 KPI（最新值、月增、年增、36 個月序列；標明流量／存量與統計母體）
  data/product_history.json  同業產品每週快照與差異（公告起利率、優惠、APR、基準日分開）
  data/policy_calendar.json  政策變更中心（policy_center.json 人工查核內容＋未來 30 天行事曆＋近期法令依層級標示）
  data/data_health.json      資料健康度（每個來源：最新資料期、發布時間、最後成功抓取、頻率、狀態、自動檢查）
規則模板：impact_rules.json（Python 與前端共用）。
"""
import json, re
from datetime import datetime, timedelta, timezone, date
from pathlib import Path

TZ = timezone(timedelta(hours=8))
ROOT = Path(__file__).parent
DATA = ROOT / "data"
CAT_NAME = {}


def jload(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def jsave(name, obj):
    (DATA / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------- 規則模板 ----------------
RULES = jload(ROOT / "impact_rules.json", {"rules": [], "default_by_cat": {}})


def impact_for(text, cat=None):
    for r in RULES["rules"]:
        if re.search(r["rx"], text):
            return r
    d = RULES.get("default_by_cat", {}).get(cat)
    return {"id": "default", "mortgage": d or "", "credit": "", "bank": "", "branch": "", "risk": "", "track": ""}


# ---------------- 業務重要性（與熱度分開） ----------------
W = {"credit": 30, "regulation": 25, "market": 20, "risk": 15, "timely": 10}
RX = {
    "credit_hi": r"房貸|信貸|授信|貸款|放款|成數|青安|轉貸|增貸|撥貸|逾放|限貸|信用管制|寬限期|DBR|聯徵|紓困",
    "credit_md": r"銀行|房市|房價|預售|交屋|信用卡|消費金融|存款|理財|財富管理|建商|移轉|利率",
    "reg_hi": r"金管會|央行|中央銀行|理監事|信用管制|函令|法令|修正|草案|預告|裁罰|財政部|立法院|新制|規範|公平待客|72-2|勞動部|勞保局",
    "mkt_hi": r"國泰|台新|玉山|富邦|兆豐|第一銀|一銀|合庫|華南|土銀|臺銀|台銀|永豐|中信|中國信託|同業|市占|升息|降息|利率",
    "mkt_md": r"房市|移轉|交屋|建案|台股|外資|高資產|AUM",
    "risk_hi": r"詐|盜轉|洗錢|資安|外洩|個資|駭|逾放|違約|裁罰|追繳|斷頭|擠兌",
    "risk_md": r"跌|重挫|崩|凍|觀望|鬆動|風險|示警",
}


def importance(it, cat, now):
    t = it["title"]
    p = {}
    p["credit"] = 1.0 if re.search(RX["credit_hi"], t) else 0.5 if re.search(RX["credit_md"], t) else 0.1
    p["regulation"] = (1.0 if it.get("official") and cat in ("fsc", "cbc", "xinqing") else
                       0.8 if re.search(RX["reg_hi"], t) else 0.0)
    p["market"] = 1.0 if re.search(RX["mkt_hi"], t) and re.search(RX["credit_hi"], t) else \
        0.6 if re.search(RX["mkt_hi"], t) or re.search(RX["mkt_md"], t) else 0.1
    p["risk"] = 1.0 if re.search(RX["risk_hi"], t) else 0.5 if re.search(RX["risk_md"], t) else 0.0
    age = (now - datetime.fromisoformat(it["time"])).total_seconds() / 3600
    p["timely"] = 1.0 if age <= 6 else 0.6 if age <= 24 else 0.3 if age <= 48 else 0.1
    if it.get("kind") == "重訊":
        p["regulation"] = max(p["regulation"], 0.6)
    score = round(sum(W[k] * p[k] for k in W))
    return score, {k: round(W[k] * p[k]) for k in W}


def annotate_news(news, now):
    for c in news.get("categories", []):
        CAT_NAME[c["id"]] = c["name"]
        for it in c["items"]:
            it["imp"], it["imp_parts"] = importance(it, c["id"], now)
    return news


# ---------------- 主管晨報 ----------------
NUM_RX = re.compile(r"(?:\d{1,4}/\d{1,2})|(?:\d[\d,]*(?:\.\d+)?\s*(?:萬筆|萬張|萬戶|萬元|億美元|億元|兆元|萬|億|兆|%|％|點|元|筆|戶|棟|成|碼|張|倍|件|人|家|年|個月))")
FORECAST_RX = re.compile(r"預估|預測|估|上看|恐|可能|有望|預期|將|拚|挑戰|看好|示警|專家")


def key_numbers(titles):
    seen, out = set(), []
    for t in titles:
        for m in NUM_RX.findall(t):
            m = m.strip()
            if m not in seen and not re.fullmatch(r"\d{4}年", m):
                seen.add(m)
                out.append(m)
    return out[:6]


# 晨報不收廠商行銷稿（例：某資訊公司「推出／整合…方案因應新制」）
BRIEF_SKIP = re.compile(r"解決方案|全棧|後量子|因應.{0,6}新制|攜手.{0,8}(推出|打造)|新品|開箱|贊助|抽獎")


def build_brief(news, stats, now):
    cands = []
    for c in news.get("categories", []):
        for it in c["items"]:
            cands.append((c["id"], it))
    cands.sort(key=lambda x: (-x[1].get("imp", 0), -x[1].get("heat", 0)))
    picked, per_cat = [], {}
    for cid, it in cands:
        if per_cat.get(cid, 0) >= 2 or BRIEF_SKIP.search(it["title"]):
            continue
        if len(picked) >= 8 or (len(picked) >= 5 and it.get("imp", 0) < 45):
            break
        picked.append((cid, it))
        per_cat[cid] = per_cat.get(cid, 0) + 1
    events = []
    for rank, (cid, it) in enumerate(picked, 1):
        srcs = [{"source": it["source"], "title": it["title"], "url": it["url"], "time": it["time"], "official": bool(it.get("official"))}]
        srcs += [{"source": a["source"], "title": a["title"], "url": a["url"], "time": a["time"], "official": bool(a.get("official"))}
                 for a in it.get("also", [])]
        times = sorted(s["time"] for s in srcs)
        titles = [s["title"] for s in srcs]
        r = impact_for(" ".join(titles[:3]), cid)
        official = any(s["official"] for s in srcs)
        fc = [s["title"] for s in srcs if FORECAST_RX.search(s["title"])][:2]
        to_confirm = ["原文細節（本站未擷取全文，僅依標題整理）"]
        if not official:
            to_confirm.append("尚未見官方公告或重訊佐證")
        if len({s["source"] for s in srcs}) == 1:
            to_confirm.append("目前僅單一來源報導")
        events.append({
            "rank": rank, "cat": cid, "cat_name": CAT_NAME.get(cid, cid), "title": it["title"],
            "basis": "僅依標題整理",
            "background": "資料暫缺（本站只取得標題，未擷取原文；不生成未經證實的背景）",
            "facts": [{"text": f"{s['source']}{'（官方）' if s['official'] else ''}標題：{s['title']}", "url": s["url"]} for s in srcs[:3]],
            "key_numbers": key_numbers(titles[:4]),
            "key_numbers_note": "數字擷取自上列標題原文，本站未另行查核" if not official else "數字擷取自標題；官方來源請點連結核對",
            "analysis": {k: r.get(k, "") for k in ("bank", "mortgage", "credit", "branch", "risk")},
            "analysis_label": RULES.get("label", "分析｜規則模板"), "rule": r.get("id"),
            "forecast": fc, "forecast_note": "以上為媒體或受訪者的預測／觀點，非事實" if fc else "",
            "to_confirm": to_confirm, "track": r.get("track", ""),
            "sources": srcs[:8], "n_sources": len({s["source"] for s in srcs}),
            "event_time": times[0], "latest_time": times[-1],
            "importance": it.get("imp"), "imp_parts": it.get("imp_parts"), "heat": it.get("heat"),
        })
    data_watch = []
    for c in (stats or {}).get("cards", []):
        if c.get("status") == "ok" and c.get("change") and c["id"] in ("nb_housing_rate", "nb_housing_amt", "bal_house", "bal_other", "re_concentration"):
            data_watch.append({"title": c["title"], "value": c["value"], "period": c["period"], "change": c["change"],
                               "source": c["source"], "url": c["source_url"], "group": c["group"]})
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)",
            "news_updated": news.get("updated"), "mode": "rule",
            "generated_by": "fetch_intel.py（規則式，非 AI）",
            "label": "規則式晨報：依業務重要性挑選事件；事實＝標題原文，分析＝規則模板，非 AI 分析",
            "events": events, "data_watch": data_watch}


# ---------------- KPI 儀表板 ----------------
KPI = [
    # id, 標題, 母體, 流量/存量, 單位, 歷史值換算, 小數, 變動方式, 板塊
    ("nb_housing_amt", "新承做購屋貸款金額", "五大銀行（台銀、合庫、一銀、華銀、土銀）", "流量｜當月新承做", "億元", 0.01, 2, "pct", "mortgage"),
    ("nb_housing_rate", "新承做購屋貸款利率", "五大銀行（台銀、合庫、一銀、華銀、土銀）", "流量｜當月新承做加權平均", "%", 1, 3, "pp", "mortgage"),
    ("bal_house", "購置住宅貸款餘額", "全體銀行（含外商及陸銀在台分行）", "存量｜月底", "兆元", 1e-6, 3, "pct", "mortgage"),
    ("bal_construct", "建築貸款餘額", "全體銀行（含外商及陸銀在台分行）", "存量｜月底", "兆元", 1e-6, 3, "pct", "mortgage"),
    ("re_concentration", "不動產貸款集中度", "全體銀行", "比率｜月底", "%", 1, 2, "pp", "mortgage"),
    ("qingan_total", "青安貸款累計撥貸戶數（2010/12 起）", "公股銀行", "累計", "戶", 1, 0, "abs", "mortgage"),
    ("qingan_30", "青安3.0 累計撥貸戶數（2026/8/1 起）", "公股銀行", "累計", "戶", 1, 0, "abs", "mortgage"),
    ("nb_consumer_rate", "新承做消費性貸款利率（口徑廣於信貸）", "五大銀行", "流量｜當月新承做加權平均", "%", 1, 3, "pp", "credit"),
    ("bal_consumer", "消費者貸款餘額（小計，含購屋）", "全體銀行", "存量｜月底", "兆元", 1e-6, 3, "pct", "credit"),
    ("bal_other", "其他個人消費性貸款餘額（最接近信貸，非純信貸）", "全體銀行", "存量｜月底", "兆元", 1e-6, 3, "pct", "credit"),
    ("dep_total", "全體銀行存款餘額", "全體銀行（央行存戶部門別）", "存量｜月底", "兆元", 1e-6, 3, "pct", "deposit"),
    ("dep_individual", "個人存款餘額", "全體銀行・個人", "存量｜月底", "兆元", 1e-6, 3, "pct", "deposit"),
    ("dep_private", "民營企業存款餘額", "全體銀行・民營企業", "存量｜月底", "兆元", 1e-6, 3, "pct", "deposit"),
]
ANOMALY = {"bal_other": {"2026-09": "央行附表 2026/9 較 8 月減少 61,211 百萬元，原因未經官方說明，月變動待確認，勿直接解讀為需求轉弱"}}


def _shift(p, months):
    y, m = int(p[:4]), int(p[5:7])
    m -= months
    while m <= 0:
        m += 12
        y -= 1
    return f"{y}-{m:02d}"


def build_dashboard(stats, hist, regional, now):
    cards = {c["id"]: c for c in (stats or {}).get("cards", [])}
    out = []
    for cid, title, pop, kind, unit, sc, nd, chg, board in KPI:
        pts = [[p, round(v * sc, nd + 2)] for p, v in (hist or {}).get(cid, [])]
        c = cards.get(cid, {})
        o = {"id": cid, "board": board, "title": title, "population": pop, "kind": kind, "unit": unit,
             "source": c.get("source"), "url": c.get("source_url"), "published": c.get("published"),
             "status": c.get("status", "missing") if pts else "missing", "series": pts[-37:]}
        if pts:
            p, v = pts[-1]
            d = dict(pts)
            o.update(period=p, value=round(v, nd))
            for lab, back in (("mom", 1), ("yoy", 12)):
                q = _shift(p, back)
                if q in d and d[q]:
                    o[lab + "_period"] = q
                    if chg == "pp":
                        o[lab] = round(v - d[q], 3)
                        o[lab + "_unit"] = "個百分點"
                    elif chg == "pct":
                        o[lab] = round((v / d[q] - 1) * 100, 2)
                        o[lab + "_unit"] = "%"
                    else:
                        o[lab] = round(v - d[q])
                        o[lab + "_unit"] = unit
            o["history_months"] = len(pts)
            an = ANOMALY.get(cid, {})
            o["anomalies"] = [{"period": k, "note": v} for k, v in an.items() if k in d]
        out.append(o)
    t = ((regional or {}).get("datasets") or {}).get("transfers")
    if t and t.get("series", {}).get("全國"):
        pts = t["series"]["全國"]
        p, v = pts[-1]
        d = dict(pts)
        o = {"id": "transfers", "board": "mortgage", "title": "建物買賣移轉棟數", "population": "全國（內政部統計處）",
             "kind": "流量｜當月登記（以登記月計）", "unit": "棟", "source": t["source"], "url": t["dataset"],
             "status": t.get("status"), "series": pts[-37:], "period": p, "value": v, "history_months": len(pts)}
        for lab, back in (("mom", 1), ("yoy", 12)):
            q = _shift(p, back)
            if q in d and d[q]:
                o[lab], o[lab + "_unit"], o[lab + "_period"] = round((v / d[q] - 1) * 100, 2), "%", q
        out.append(o)
    gaps = [
        {"title": "購屋貸款／建築貸款逾放比", "status": "資料暫缺", "population": "本國銀行（金管會）", "url": "https://www.banking.gov.tw/ch/home.jsp?id=595&parentpath=0",
         "note": "官方僅 PDF，尚未接入自動解析；請點來源。金管會建築貸款（本國銀行）與央行建築貸款（全體銀行）口徑不同，數字不可混用"},
        {"title": "全國／六都住宅價格指數", "status": "資料暫缺", "population": "內政部", "url": "https://pip.moi.gov.tw/",
         "note": "官方頁面需瀏覽器渲染，無法自動擷取；不使用媒體轉述值"},
        {"title": "信用卡循環信用、現金卡、信貸逾放比", "status": "資料暫缺", "population": "金管會／央行", "url": "https://www.banking.gov.tw/ch/home.jsp?id=595&parentpath=0",
         "note": "來源已確認（金管會開放資料 banking66.csv 等），列入下一輪接入"},
        {"title": "房貸負擔率、房價所得比", "status": "資料暫缺", "population": "內政部", "url": "https://pip.moi.gov.tw/",
         "note": "官方頁面需瀏覽器渲染"},
    ]
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)",
            "note": "五大銀行＝台銀、合庫、一銀、華銀、土銀，非全體銀行，亦非中國信託實際承做。流量（當月新承做）與存量（月底餘額）不可相加或互除；存款按央行存戶部門別，個人與民營企業為合計的分項，勿重複相加。",
            "kpis": out, "gaps": gaps}


# ---------------- 同業產品快照（每週） ----------------
SNAP_FIELDS = ("status", "rate", "promo", "apr", "basis", "fee")


def iso_week(d):
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def build_products(bank, prev, now):
    prev = prev or {}
    weeks = dict(prev.get("weeks", {}))
    wk = iso_week(now.date())
    snap = {}
    for r in (bank or {}).get("rows", []):
        snap[f"{r['bank']}:{r['product']}"] = {k: r.get(k) for k in SNAP_FIELDS} | {"name": r.get("name"), "fetched_at": r.get("fetched_at")}
    weeks[wk] = snap  # 同一週內以最新抓取覆蓋
    keep = sorted(weeks)[-16:]
    weeks = {k: weeks[k] for k in keep}
    changes = []
    older = [k for k in keep if k < wk]
    if older:
        base = weeks[older[-1]]
        for key, cur in snap.items():
            old = base.get(key)
            if not old:
                changes.append({"key": key, "name": cur.get("name"), "field": "（新增追蹤）", "old": None, "new": None})
                continue
            for f in ("rate", "promo", "apr", "basis", "fee", "status"):
                if (old.get(f) or None) != (cur.get(f) or None):
                    changes.append({"key": key, "name": cur.get("name"), "field": f, "old": old.get(f), "new": cur.get(f)})
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)", "week": wk,
            "compare_to": older[-1] if older else None,
            "note": "每週快照（ISO 週）；比較本週最新抓取與上一個有快照的週。首週僅建立基準，尚無差異。",
            "changes": changes, "weeks": weeks}


# ---------------- 政策變更中心／30 天行事曆 ----------------
LEVELS = {
    "法律": "立法院通過之法律（如銀行法）",
    "主管機關規定": "金管會、央行等依法訂定之規定、函令、法規命令",
    "自律規範": "銀行公會等自律組織之規範（非法律，但會員銀行須遵循）",
    "政府政策方案": "部會推動之政策性貸款或方案（如青安、勞保紓困貸款）",
    "銀行內規": "各銀行內部規定（本站不揭露、不推測）",
    "市場慣例": "業界常見做法，無強制力",
}


def reg_level(it):
    iss = it.get("issuer", "") + it.get("source", "")
    if "公會" in iss:
        return "自律規範"
    if "法規資料庫" in iss or it.get("type") in ("法律",):
        return "法律／法規命令（依條文性質判斷）"
    return "主管機關規定" if re.search(r"金管會|央行|中央銀行|財政部|內政部|勞動部", iss) else "待確認"


def build_policy(reg, now):
    center = jload(ROOT / "policy_center.json", {"changes": [], "calendar": []})
    today = now.date()
    horizon = today + timedelta(days=30)
    cal = []
    for e in center.get("calendar", []):
        d = date.fromisoformat(e["date"])
        if today <= d <= horizon:
            cal.append(dict(e, days=(d - today).days, origin="人工查核"))
    for it in (reg or {}).get("items", []):
        m = re.search(r"預告期間[：:]\s*(\d{4})[./](\d{1,2})[./](\d{1,2})\s*[~～-]\s*(\d{4})[./](\d{1,2})[./](\d{1,2})", it.get("title", ""))
        if m:
            end = date(int(m.group(4)), int(m.group(5)), int(m.group(6)))
            if today <= end <= horizon:
                cal.append({"date": end.isoformat(), "days": (end - today).days, "title": "法規預告期截止（可提意見）：" + re.sub(r"--預告期間.*$", "", it["title"])[:80],
                            "level": "主管機關規定（草案）", "issuer": it.get("issuer"), "url": it.get("url"), "origin": "自動（法規預告 RSS）"})
    cal.sort(key=lambda x: x["date"])
    recent = []
    for it in (reg or {}).get("items", [])[:20]:
        recent.append({"date": it.get("date"), "title": it.get("title"), "issuer": it.get("issuer"), "type": it.get("type"),
                       "level": reg_level(it), "url": it.get("url"), "basis": "僅依標題整理"})
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)", "levels": LEVELS,
            "changes": center.get("changes", []), "calendar": cal, "recent_rules": recent,
            "calendar_note": "未來 30 天；只列官方已公告日期。人工查核項目附查核時間與來源。"}


# ---------------- 資料健康度 ----------------
FREQ = {"news": "每日 3 次（07:00／12:00／18:00）", "monthly": "月", "quarterly": "季", "irregular": "不定期"}
STATUS_ZH = {"ok": "正常", "live": "正常", "stale": "過期", "failed": "失敗", "missing": "缺漏", "linkout": "未接入（僅連結）",
             "not_connected": "未接入", "fallback": "備援"}


def _age_days(iso):
    try:
        return (datetime.now(TZ) - datetime.fromisoformat(iso)).days
    except Exception:
        return None


def build_health(news, stats, hist, bank, reg, hot, ai, regional, prev, now):
    prev_last = {s["id"]: s.get("last_success") for s in (prev or {}).get("sources", [])}
    S = []

    def add(sid, name, group, status, latest=None, published=None, freq=None, url=None, note=None, ok_now=False, checks=None):
        st = STATUS_ZH.get(status, status)
        last = now.isoformat(timespec="seconds") if ok_now else prev_last.get(sid)
        S.append({"id": sid, "name": name, "group": group, "status": st, "latest_period": latest, "published": published,
                  "last_success": last, "frequency": freq, "url": url, "note": note, "checks": checks or []})
    for c in news.get("categories", []):
        times = [i["time"] for i in c["items"]]
        add("news_" + c["id"], "新聞：" + c["name"], "新聞", "stale" if c.get("stale") else ("ok" if c["items"] else "missing"),
            latest=max(times) if times else None, freq=FREQ["news"], note=c.get("sources"), ok_now=not c.get("stale") and bool(c["items"]))
    for c in (stats or {}).get("cards", []):
        checks = []
        v = c.get("value") or ""
        if c.get("status") == "ok":
            if c["id"].startswith(("bal_", "dep_")) and "兆元" not in v and "億元" not in v:
                checks.append("單位異常：餘額應為兆元／億元")
            if c["id"].endswith("_rate") and "%" not in v:
                checks.append("單位異常：利率應為 %")
            if not c.get("period"):
                checks.append("欄位缺漏：資料期")
            if not re.search(r"五大銀行|全體銀行|本國銀行|公股|中信|央行|中國信託|青安|選擇性|M1B|M2|重貼現", c.get("title", "")):
                checks.append("統計母體未標示")
        pts = (hist or {}).get(c["id"], [])
        if len(pts) >= 2 and pts[-2][1]:
            (p1, a), (p2, b) = pts[-2], pts[-1]
            if c["id"].endswith("_rate") or c["id"] in ("re_concentration",):
                if abs(b - a) > 0.25:
                    checks.append(f"異常變動待確認：{p2} 較 {p1} 變動 {b - a:+.3f} 個百分點")
            elif c["id"].startswith(("bal_", "dep_")) and abs(b / a - 1) > 0.02:
                checks.append(f"異常變動待確認：{p2} 較 {p1} 變動 {(b / a - 1) * 100:+.2f}%")
        for k, note in ANOMALY.get(c["id"], {}).items():
            if any(p == k for p, _ in pts):
                checks.append(f"{k}：{note}")
        add("stat_" + c["id"], c.get("title"), "官方數據", c.get("status", "missing"), latest=c.get("period"),
            published=c.get("published"), freq=FREQ["monthly"], url=c.get("source_url"), note=c.get("error") or c.get("warn"),
            ok_now=c.get("status") == "ok", checks=checks)
    for r in (bank or {}).get("rows", []):
        checks = []
        if r.get("basis"):
            try:
                age = (now.date() - date.fromisoformat(r["basis"])).days
                if age > 180:
                    checks.append(f"揭露基準日 {r['basis']} 已逾 6 個月，可能過時")
            except Exception:
                pass
        elif r.get("status") == "ok":
            checks.append("頁面未標示基準日")
        add(f"bank_{r['bank']}_{r['product']}", f"同業產品：{r['name']}{'房貸' if r['product'] == 'mortgage' else '信貸'}", "同業產品",
            r.get("status", "missing"), latest=r.get("basis"), freq="每日 3 次抓取（揭露日由銀行決定）", url=r.get("url"),
            note=r.get("error") or r.get("warn"), ok_now=r.get("status") == "ok", checks=checks)
    for k, s in ((reg or {}).get("sources") or {}).items():
        add("reg_" + k, "法規：" + s.get("name", k), "法規", s.get("status"), freq=FREQ["news"], note=s.get("error"),
            ok_now=s.get("status") == "live")
    for k in ("google", "ptt"):
        if hot and k in hot:
            add("hot_" + k, {"google": "熱門：Google 搜尋建議／新聞", "ptt": "熱門：PTT 看板標題"}[k], "熱門話題",
                hot[k].get("status"), freq=FREQ["news"], ok_now=hot[k].get("status") == "live")
    for k, d in ((regional or {}).get("datasets") or {}).items():
        latest = None
        if d.get("latest"):
            latest = next((x.get("period") for x in d["latest"] if x.get("period")), None)
        latest = latest or d.get("period") or d.get("season") or (d.get("latest_count") or [{}])[0].get("period")
        add("reg_" + k if False else "region_" + k, "區域：" + (d.get("title") or k), "區域需求", d.get("status", "missing"),
            latest=latest, freq=FREQ["monthly"] if k != "presale_cancel" else FREQ["quarterly"], url=d.get("dataset") or d.get("url"),
            note=d.get("error"), ok_now=d.get("status") == "ok" and (d.get("fetched_at") or "")[:10] == now.date().isoformat())
    # AI 重點新鮮度
    ai = ai or {}
    insync = ai.get("based_on_news_updated") == news.get("updated")
    add("ai", "AI 重點（ODIN）", "AI", "ok" if ai.get("status") == "ai" and insync else ("fallback" if ai.get("status") != "ai" else "stale"),
        latest=ai.get("based_on_news_updated"), published=ai.get("generated_at"), freq="每日 3 次（ODIN 07:30／12:30／18:30）",
        note=None if insync else f"AI 依據的新聞版本 {ai.get('based_on_news_updated')}，最新新聞 {news.get('updated')}", ok_now=False)
    # AI 會診（consult.json）
    cs = jload(DATA / "consult.json") or {}
    if cs:
        qg, fr = cs.get("quality_gate") or {}, cs.get("freshness") or {}
        st = "fallback" if cs.get("status") != "ai" else ("ok" if fr.get("state") in ("同步", "待更新") else "stale")
        add("consult", "AI 會診結論（ODIN／Grok）", "AI", st, latest=cs.get("based_on_news_updated"), published=cs.get("analyzed_at"),
            freq="每日 3 次（ODIN 07:30／12:30／18:30）",
            note=(cs.get("fallback_reason") or f"{cs.get('mode')}；交叉查證：{(cs.get('cross_check') or {}).get('status')}；新鮮度：{fr.get('state')}")
            + ("" if qg.get("passed", True) else "；品質驗證未通過"), ok_now=(st == "ok" and qg.get("passed", True)))
    cnt = {}
    for s in S:
        cnt[s["status"]] = cnt.get(s["status"], 0) + 1
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)",
            "legend": {"正常": "本次抓取成功", "過期": "本次失敗，沿用上次有效資料", "失敗": "本次失敗且無可沿用資料",
                       "缺漏": "來源存在但未取得數值", "未接入": "尚未自動抓取（附來源連結）", "備援": "使用規則式備援"},
            "summary": cnt, "sources": S}


def build_all(news, now=None):
    now = now or datetime.now(TZ)
    stats = jload(DATA / "stats.json")
    hist = jload(DATA / "stats_history.json", {})
    bank = jload(DATA / "bank_compare.json")
    reg = jload(DATA / "reg.json")
    hot = jload(DATA / "hot.json")
    regional = jload(DATA / "regional_housing.json")
    annotate_news(news, now)
    out = {}
    for name, fn in (("executive_brief.json", lambda: build_brief(news, stats, now)),
                     ("market_dashboard.json", lambda: build_dashboard(stats, hist, regional, now)),
                     ("product_history.json", lambda: build_products(bank, jload(DATA / "product_history.json"), now)),
                     ("policy_calendar.json", lambda: build_policy(reg, now))):
        try:
            out[name] = fn()
            jsave(name, out[name])
        except Exception as e:  # noqa
            print(f"[warn] intel {name} failed: {e!r}")
    return out


def build_health_file(news, now=None):
    now = now or datetime.now(TZ)
    h = build_health(news, jload(DATA / "stats.json"), jload(DATA / "stats_history.json", {}), jload(DATA / "bank_compare.json"),
                     jload(DATA / "reg.json"), jload(DATA / "hot.json"), jload(DATA / "ai.json"),
                     jload(DATA / "regional_housing.json"), jload(DATA / "data_health.json"), now)
    jsave("data_health.json", h)
    return h


if __name__ == "__main__":
    n = jload(DATA / "news.json")
    build_all(n)
    build_health_file(n)
    print("ok")
