"""「今日 AI 會診結論」：data/consult.json 的驗證器與規則式備援。

分工（零成本、不新增 AI 通道）：
  * GitHub Actions（07:00／12:00／18:00）只做資料蒐集＋規則式備援；本檔在 fetch_news.py 最後被呼叫：
      - data/consult.json 是 CHATGPT-DAWANG（ChatGPT）例行任務（07:30／12:30／18:30）讀原文與官方資料後寫的 AI 分析；
      - 通過驗證且新鮮（依據的新聞版本落後 ≤ 6 小時、日期為今天）→ 保留，補上 freshness 與 quality_gate；
      - 缺檔、過時、或驗證未通過 → 改寫成「規則式備援（非 AI）」，並在 fallback_reason 說明原因。
  * 日常營運由 ChatGPT 單一 AI 執行，不啟動跨 AI 查證。

用法：
  python fetch_consult.py --validate          # 驗證 data/consult.json（ODIN 提交前必跑；非 0 結束碼＝不可發布）
  python fetch_consult.py --validate FILE      # 驗證指定檔
schema 見 HANDOFF.md 5d。
"""
import json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=8))
ROOT = Path(__file__).parent
DATA = ROOT / "data"
SECTIONS = [("top5", "今日五大重點"), ("mortgage", "房貸市場研判"), ("credit", "信貸市場研判"), ("peer", "同業競爭觀察"),
            ("branch", "分行通路商機"), ("risk", "授信風險提醒"), ("actions", "主管行動建議"), ("watch", "未來值得追蹤的事件")]
LABELS = {"事實", "分析", "預測", "待確認"}
XSTATUS = {"未發起", "進行中", "已完成", "失敗"}
READ = {"全文", "僅標題", "官方資料檔"}
MIN_C, MAX_C = 50, 150
MAX_LAG_H = 6
OFFICIAL_FILES = ["stats.json", "market_dashboard.json", "policy_calendar.json", "regional_housing.json",
                  "bank_compare.json", "reg.json", "executive_brief.json"]
# 依實際 AI 家族辨識參與者；日常營運僅允許 ChatGPT。
FAMILY = {"grok": "Grok", "odin": "Grok", "fpai": "Grok", "mgc": "Grok", "chatgpt": "ChatGPT", "gpt": "ChatGPT",
          "openai": "ChatGPT", "gemini": "Gemini", "claude": "Claude", "muse": "Muse"}


def clen(s):
    return len(re.sub(r"\s", "", s or ""))


def family(p):
    n = (p.get("family") or p.get("name") or "").lower()
    for k, v in FAMILY.items():
        if k in n:
            return v
    return p.get("family") or p.get("name") or "?"


def nums(text):
    out = []
    # 來源代號（S1、S12）與「第N則」不是數據，先移除
    text = re.sub(r"(?<![A-Za-z0-9])S\d{1,2}(?!\d)", "", text or "")
    text = re.sub(r"第\d+則", "", text)
    for m in re.findall(r"\d[\d,]*(?:\.\d+)?", text):
        v = m.replace(",", "").rstrip(".")
        if v:
            out.append(v)
    return out


def norm_blob(t):
    return (t or "").replace(",", "").replace("，", "")


def bigr(t):
    n = re.sub(r"[\W_]+", "", t or "")
    return {n[i:i + 2] for i in range(len(n) - 1)}


def parse(iso):
    try:
        return datetime.fromisoformat(iso)
    except Exception:  # noqa
        return None


def validate(c, news, root=ROOT, now=None):
    """回傳 (errors, warnings, freshness)。errors 非空＝不可發布。"""
    now = now or datetime.now(TZ)
    E, W = [], []
    for k in ("schema", "status", "mode", "participants", "analyzed_at", "date", "based_on_news_updated",
              "sources_read", "cross_check", "sections"):
        if k not in c:
            E.append(f"缺欄位 {k}")
    if E:
        return E, W, {}
    if c["status"] not in ("ai", "fallback"):
        E.append("status 必須是 ai 或 fallback")
    # 所有權：AI 會診結論只能由 CHATGPT-DAWANG 產生（HANDOFF「所有權」）；備援只能由本程式產生
    if c["status"] == "ai" and c.get("generated_by") != "CHATGPT-DAWANG":
        E.append(f"generated_by 必須是 CHATGPT-DAWANG（目前 {c.get('generated_by')}）；其他 AI 不得直接寫 consult.json")
    if c["status"] == "fallback" and not str(c.get("generated_by", "")).startswith("fetch_consult.py"):
        E.append("fallback 的 generated_by 必須是 fetch_consult.py")
    # —— 參與者誠實標示 ——
    parts = c.get("participants") or []
    fams = {family(p) for p in parts if p.get("type", "AI") == "AI"}
    xc = c.get("cross_check") or {}
    if c["status"] == "ai":
        if fams != {"ChatGPT"}:
            E.append("現行大王Daily僅允許 ChatGPT AI 參與")
        if xc.get("status") != "未發起":
            E.append("現行日常營運不啟動跨 AI 查證")
        if not parts:
            E.append("participants 不可空白")
        if len(fams) == 1 and c["mode"] != "單一 AI 分析":
            E.append(f"只有 {fams} 參與，mode 必須是「單一 AI 分析」")
        if len(fams) >= 2 and not c["mode"].startswith("多 AI 會診"):
            E.append("兩個以上不同 AI 參與時 mode 應為「多 AI 會診（…）」")
        if len(fams) >= 2 and xc.get("status") != "已完成":
            E.append("列出第二個 AI，但交叉查證未完成：不得列為參與者")
        if re.search(r"多\s*AI|會診", c["mode"]) and len(fams) < 2:
            E.append("單一 AI 不得標示為多 AI 會診")
        for p in parts:
            if p.get("roles") and p.get("roles_label") != "同一 AI 多角色":
                E.append(f"{p.get('name')} 列了專家角色，roles_label 必須是「同一 AI 多角色」")
    elif c["mode"] != "規則式備援（非 AI）":
        E.append("fallback 的 mode 必須是「規則式備援（非 AI）」")
    if xc.get("status") not in XSTATUS:
        E.append(f"cross_check.status 必須是 {sorted(XSTATUS)}")
    if xc.get("status") in ("進行中", "已完成", "失敗") and not xc.get("request_id"):
        E.append("cross_check 已發起但缺 request_id")
    if xc.get("status") == "已完成":
        if not xc.get("receipt_file_id"):
            E.append("cross_check 已完成但缺 receipt_file_id（ChatGPT 回執 Drive 檔 ID）")
        if not (c.get("consensus") or c.get("dissent")):
            E.append("cross_check 已完成但沒有 consensus／dissent")
    if "nonce" in json.dumps(c, ensure_ascii=False).lower():
        E.append("consult.json 不得含 nonce")
    # —— 來源 ——
    src = {}
    for s in c.get("sources_read") or []:
        if not s.get("id") or not s.get("url"):
            E.append(f"來源缺 id／url：{s.get('title')}")
            continue
        if s.get("read") not in READ:
            E.append(f"來源 {s['id']} read 必須是 {sorted(READ)}")
        if not re.match(r"https?://", s["url"]):
            E.append(f"來源 {s['id']} url 不是網址")
        src[s["id"]] = s
    official_blob = ""
    for f in OFFICIAL_FILES:
        p = root / "data" / f
        if p.exists():
            official_blob += norm_blob(p.read_text(encoding="utf-8"))
    news_titles = {}
    for cat in news.get("categories", []):
        for it in cat["items"]:
            news_titles[it["url"]] = it["title"]
            for a in it.get("also", []):
                news_titles[a["url"]] = a["title"]
    # —— 區塊與結論 ——
    secs = {s.get("id"): s for s in c.get("sections") or []}
    allc = []
    for sid, name in SECTIONS:
        s = secs.get(sid)
        if not s:
            E.append(f"缺區塊 {sid}（{name}）")
            continue
        items = s.get("items") or []
        if c["status"] == "ai":
            if sid == "top5" and len(items) != 5:
                E.append(f"今日五大重點必須剛好 5 則（目前 {len(items)}）")
            if sid != "top5" and not (1 <= len(items) <= 3):
                E.append(f"{name} 需 1–3 則（目前 {len(items)}）")
        for i, it in enumerate(items, 1):
            tag = f"{name}#{i}"
            con = it.get("conclusion", "")
            n = clen(con)
            if c["status"] == "ai" and not (MIN_C <= n <= MAX_C):
                E.append(f"{tag} 結論長度 {n} 字（需 {MIN_C}–{MAX_C}）")
            if c["status"] == "fallback" and n > MAX_C:
                E.append(f"{tag} 結論超過 {MAX_C} 字")
            if it.get("label") not in LABELS:
                E.append(f"{tag} label 必須是 {sorted(LABELS)}")
            if c["status"] == "ai" and clen(it.get("research", "")) < MIN_C:
                E.append(f"{tag} 缺完整研究內容 research")
            cited = it.get("sources") or []
            if not cited:
                E.append(f"{tag} 沒有引用來源")
            bad = [x for x in cited if x not in src]
            if bad:
                E.append(f"{tag} 引用不存在的來源 {bad}")
            # 數字必須出現在所引來源（原文摘錄／標題）或官方資料檔
            blob = ""
            use_official = False
            for x in cited:
                s2 = src.get(x) or {}
                blob += norm_blob(s2.get("title", "")) + norm_blob(" ".join(s2.get("evidence") or []))
                blob += norm_blob(news_titles.get(s2.get("url"), ""))
                if s2.get("read") == "官方資料檔":
                    use_official = True
            if use_official:
                blob += official_blob
            for v in sorted(set(nums(con) + nums(it.get("research", "")))):
                if v not in blob:
                    E.append(f"{tag} 數字 {v} 不在所引來源或官方資料檔")
            allc.append((sid, tag, con))
    for (s1, t1, a), (s2, t2, b) in [(x, y) for i, x in enumerate(allc) for y in allc[i + 1:]]:
        if s1 != s2:
            ba, bb = bigr(a), bigr(b)
            if ba and bb and len(ba & bb) / min(len(ba), len(bb)) >= 0.6:
                E.append(f"跨區塊重複：{t1} ／ {t2}")
    # —— 新鮮度 ——
    nu, bo = news.get("updated"), c.get("based_on_news_updated")
    fr = {"news_updated": nu, "based_on": bo, "in_sync": nu == bo, "lag_hours": None, "state": "同步"}
    pn, pb = parse(nu or ""), parse(bo or "")
    if pn and pb:
        lag = (pn - pb).total_seconds() / 3600
        fr["lag_hours"] = round(lag, 2)
        if lag < -0.01:
            E.append("based_on_news_updated 晚於 news.json（不可能）")
        elif lag > MAX_LAG_H:
            fr["state"] = "過時"
        elif lag > 0.01:
            fr["state"] = "待更新"
    else:
        E.append("based_on_news_updated／news.json updated 無法解析")
    if c.get("date") != now.date().isoformat():
        fr["state"] = "過時"
        W.append(f"date={c.get('date')} 不是今天")
    pa = parse(c.get("analyzed_at") or "")
    if c["status"] == "ai" and pa is None:
        E.append("analyzed_at 無法解析")
    if pa and pa > now + timedelta(minutes=10):
        E.append("analyzed_at 是未來時間")
    if pa and pb and pa < pb:
        E.append("analyzed_at 早於所依據的新聞版本")
    return E, W, fr


def fallback(news, reason, prev=None, now=None):
    """規則式備援：不產生分析與行動建議，只把官方數據與事件清單整理成短句，並清楚標示非 AI。"""
    now = now or datetime.now(TZ)
    rd = lambda f: json.loads((DATA / f).read_text(encoding="utf-8")) if (DATA / f).exists() else {}
    dash, pol, rg = rd("market_dashboard.json"), rd("policy_calendar.json"), rd("regional_housing.json")
    sources, secs = [], {sid: [] for sid, _ in SECTIONS}

    def add_src(sid_, title, url):
        for s in sources:
            if s["url"] == url:
                return s["id"]
        k = f"S{len(sources) + 1}"
        sources.append({"id": k, "title": title, "url": url, "read": "官方資料檔", "source": title})
        return k

    K = {k["id"]: k for k in dash.get("kpis", []) if k.get("status") == "ok"}

    def kline(i, fmt):
        k = K.get(i)
        return (fmt(k), add_src(None, k["source"], k["url"])) if k else None

    sign = lambda v: ("+" if v > 0 else "") + f"{v}"
    for sid, i, f in [
        ("mortgage", "nb_housing_rate", lambda k: f"五大銀行（非全體、非中信）{k['period']} 新承做購屋貸款利率 {k['value']}%，月變動 {sign(k.get('mom'))} 個百分點。"),
        ("mortgage", "nb_housing_amt", lambda k: f"五大銀行 {k['period']} 新承做購屋貸款 {k['value']} 億元，月增 {sign(k.get('mom'))}%、年增 {sign(k.get('yoy'))}%（流量）。"),
        ("credit", "nb_consumer_rate", lambda k: f"五大銀行 {k['period']} 新承做消費性貸款利率 {k['value']}%（口徑廣於信貸），月變動 {sign(k.get('mom'))} 個百分點。"),
        ("credit", "bal_other", lambda k: f"全體銀行其他個人消費性貸款餘額 {k['period']} 為 {k['value']} 兆元，月增 {sign(k.get('mom'))}%（存量，最接近信貸但非純信貸）。"),
        ("branch", "transfers", lambda k: f"全國建物買賣移轉 {k['period']} 為 {int(k['value'])} 棟，月增 {sign(k.get('mom'))}%、年增 {sign(k.get('yoy'))}%（以登記月計）。"),
    ]:
        r = kline(i, f)
        if r:
            secs[sid].append({"conclusion": r[0], "label": "事實", "research": "", "sources": [r[1]]})
    for c in (pol.get("calendar") or [])[:3]:
        k = add_src(None, c.get("issuer") or "官方", c["url"])
        secs["watch"].append({"conclusion": f"{c['date']}：{c['title']}"[:MAX_C], "label": "事實", "research": "", "sources": [k]})
    note = "規則式備援不產生研判、風險判讀與行動建議；今日五大重點請見下方「主管晨報」事件清單。"
    for sid in ("top5", "peer", "risk", "actions"):
        secs[sid] = []
    out = {"schema": 1, "status": "fallback", "mode": "規則式備援（非 AI）",
           "participants": [], "analyzed_at": now.isoformat(timespec="seconds"), "date": now.date().isoformat(),
           "based_on_news_updated": news.get("updated"), "generated_by": "fetch_consult.py（規則式，非 AI）",
           "fallback_reason": reason, "note": note, "sources_read": sources,
           "cross_check": (prev or {}).get("cross_check") or {"status": "未發起"},
           "consensus": [], "dissent": [],
           "sections": [{"id": sid, "title": name, "items": secs[sid]} for sid, name in SECTIONS]}
    if prev and prev.get("status") == "ai":
        out["previous_ai"] = {"analyzed_at": prev.get("analyzed_at"), "based_on_news_updated": prev.get("based_on_news_updated"),
                              "mode": prev.get("mode")}
    return out


def build_consult(news, now=None):
    """Actions 呼叫：保留有效的 AI 會診，否則寫規則式備援。回傳最終物件並寫檔。"""
    now = now or datetime.now(TZ)
    p = DATA / "consult.json"
    prev = None
    if p.exists():
        try:
            prev = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:  # noqa
            prev, reason = None, f"consult.json 無法解析：{e!r}"[:160]
    reason = "尚未產生今日 AI 會診（ChatGPT 例行任務 07:30／12:30／18:30）"
    out = None
    if prev and prev.get("status") == "ai":
        E, W, fr = validate(prev, news, now=now)
        if E:
            reason = "AI 會診未通過品質驗證：" + "；".join(E[:3])
        elif fr.get("state") == "過時":
            reason = f"AI 會診已過時（依據新聞 {prev.get('based_on_news_updated')}，最新 {news.get('updated')}）"
        else:
            out = dict(prev)
            out["freshness"] = fr
            out["quality_gate"] = {"passed": True, "checked_at": now.isoformat(timespec="seconds"),
                                   "checked_by": "fetch_consult.py --validate（Actions）", "errors": [], "warnings": W}
    if out is None:
        out = fallback(news, reason, prev, now)
        E, W, fr = validate(out, news, now=now)
        out["freshness"] = fr
        out["quality_gate"] = {"passed": not E, "checked_at": now.isoformat(timespec="seconds"),
                               "checked_by": "fetch_consult.py（Actions）", "errors": E, "warnings": W}
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    if "--validate" in sys.argv:
        args = [a for a in sys.argv[1:] if not a.startswith("--")]
        f = Path(args[0]) if args else DATA / "consult.json"
        c = json.loads(f.read_text(encoding="utf-8"))
        news = json.loads((DATA / "news.json").read_text(encoding="utf-8"))
        E, W, fr = validate(c, news)
        print("新鮮度：", json.dumps(fr, ensure_ascii=False))
        for w in W:
            print("⚠", w)
        print("OK：全部通過" if not E else "\n".join("✗ " + e for e in E))
        sys.exit(1 if E or fr.get("state") != "同步" else 0)
    news = json.loads((DATA / "news.json").read_text(encoding="utf-8"))
    o = build_consult(news)
    print(o["status"], o["mode"], o.get("fallback_reason", ""), o["quality_gate"]["passed"])
