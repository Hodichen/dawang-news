#!/usr/bin/env python3
"""區域需求數據（V2 方向一）→ data/regional_housing.json。只用官方開放資料，免金鑰。

資料集（皆為政府資料開放授權條款第1版）：
  1. 建物買賣移轉棟數（分縣市，月）— 內政部統計處 statis.moi.gov.tw funid=c0510302（data.gov.tw 13898）
  2. 核發使用執照：住宿類（H類）住宅 件數／總樓地板面積（分縣市，月）— 同上 funid=c0850201（data.gov.tw 13488）
  3. 遷入／遷出人數（分縣市，月）— 同上 funid=c0130101（data.gov.tw 14242）
  4. 結婚登記對數（分縣市，月）— 同上 funid=c0140101（data.gov.tw 14241）
  5. 科學園區從業員工數 — 國科會 mas.nstc.gov.tw（data.gov.tw 7599：三園區；41272：竹科各園區含年月）
  6. 實價登錄 預售屋買賣「解約情形」註記（季檔）— 內政部 plvr.land.moi.gov.tw DownloadSeason
青安缺口、轉貸量：查無官方公開統計 → 一律標「資料暫缺」，不推估。
每天只在第一次執行（或手動 --force）時重抓；失敗沿用上次資料並標 stale。
"""
import csv, io, json, re, ssl, sys, time, urllib.request, zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ = timezone(timedelta(hours=8))
ROOT = Path(__file__).parent
OUT = ROOT / "data" / "regional_housing.json"
UA = "Mozilla/5.0 (compatible; dawang-news-bot/1.0; +https://github.com/Hodichen/dawang-news)"
STATIS = ("https://statis.moi.gov.tw/micst/webMain.aspx?sys=220&kind=21&type=1&cycle=41&outmode=12&utf=1"
          "&compmode=0&outkind=3&funid={funid}&{fld}&codspc0=0,2,3,2,6,1,9,1,12,1,15,{cs},&ym={ym}&ymt={ymt}")
SIX = ["臺北市", "新北市", "桃園市", "臺中市", "臺南市", "高雄市"]
COUNTIES = SIX + ["基隆市", "新竹市", "新竹縣", "苗栗縣", "彰化縣", "南投縣", "雲林縣", "嘉義市", "嘉義縣", "屏東縣",
                  "宜蘭縣", "花蓮縣", "臺東縣", "澎湖縣", "金門縣", "連江縣"]
LVR_CODE = {"a": "臺北市", "b": "臺中市", "c": "基隆市", "d": "臺南市", "e": "高雄市", "f": "新北市", "g": "宜蘭縣",
            "h": "桃園市", "i": "嘉義市", "j": "新竹縣", "k": "苗栗縣", "m": "南投縣", "n": "彰化縣", "o": "新竹市",
            "p": "雲林縣", "q": "嘉義縣", "t": "屏東縣", "u": "花蓮縣", "v": "臺東縣", "w": "金門縣", "x": "澎湖縣", "z": "連江縣"}
MONTHS_KEEP = 40


def _legacy_ctx():
    # 部分政府網站（如國科會 mas.nstc.gov.tw）只支援較舊的 TLS 密碼套件，GitHub Actions 的 OpenSSL 預設會握手失敗。
    # 仍驗證憑證，只放寬密碼套件安全等級與允許舊式重新協商。
    ctx = ssl.create_default_context()
    ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
    ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
    return ctx


def http_get(url, tries=5, timeout=90):
    last, legacy = None, False
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout, context=_legacy_ctx() if legacy else None) as r:
                return r.read()
        except Exception as e:  # noqa
            if "SSL" in repr(e) and "HANDSHAKE" in repr(e).upper():
                legacy = True
            last = e
            time.sleep(3 * (i + 1))
    raise last


def roc_ym(d):
    return f"{d.year - 1911}{d.month:02d}"


def num(x):
    x = str(x).strip().replace(",", "")
    return None if x in ("", "-", "…", "－") else float(x)


def statis(funid, fld, cs, months=MONTHS_KEEP):
    """回傳 {(YYYY-MM, 縣市或'全國'): [欄位值...]} 與欄位名。"""
    now = datetime.now(TZ)
    start = (now.replace(day=1) - timedelta(days=31 * months))
    url = STATIS.format(funid=funid, fld=fld, cs=cs, ym=roc_ym(start), ymt=roc_ym(now))
    raw = http_get(url).decode("utf-8-sig", errors="replace")
    rows = list(csv.reader(io.StringIO(raw)))
    hdr = rows[0][1:]
    out = {}
    for r in rows[1:]:
        if not r:
            continue
        m = re.match(r"^\s*(\d+)年\s+(\d+)月/\s*([^/]+?)(?:/\s*(.+))?$", r[0])
        if not m:
            continue
        y, mo, area, sub = int(m.group(1)) + 1911, int(m.group(2)), m.group(3).strip(), (m.group(4) or "").strip()
        area = "全國" if area == "區域別總計" else area
        out[(f"{y}-{mo:02d}", area, sub)] = [num(v) for v in r[1:]]
    return out, hdr, url


def series_by_area(d, sub, col):
    s = {}
    for (p, a, sb), v in d.items():
        if sb == sub and col < len(v) and v[col] is not None:
            s.setdefault(a, {})[p] = v[col]
    return {a: [[p, s[a][p]] for p in sorted(s[a])][-MONTHS_KEEP:] for a in s}


def summarize(series, areas):
    """每個縣市：最新月、值、月增率、年增率（同月比較）。"""
    out = []
    for a in areas:
        pts = series.get(a) or []
        if not pts:
            out.append({"area": a, "status": "missing"})
            continue
        p, v = pts[-1]
        dd = dict(pts)
        prev_p = sorted(dd)[-2] if len(dd) > 1 else None
        y, m = int(p[:4]), int(p[5:])
        yoy_p = f"{y - 1}-{m:02d}"
        o = {"area": a, "period": p, "value": v}
        if prev_p and dd[prev_p]:
            o["mom_pct"] = round((v / dd[prev_p] - 1) * 100, 1)
        if yoy_p in dd and dd[yoy_p]:
            o["yoy_pct"] = round((v / dd[yoy_p] - 1) * 100, 1)
        out.append(o)
    return out


def ds_transfers():
    d, hdr, url = statis("c0510302", "fldlst=11&codspc1=0,14,", "16")
    s = series_by_area(d, "買賣", 0)
    return {"title": "建物買賣移轉棟數", "unit": "棟", "kind": "流量｜當月登記（以登記月計，非簽約月）",
            "source": "內政部統計處「建物所有權登記─按區域別登記項目別分」", "dataset": "https://data.gov.tw/dataset/13898",
            "url": url, "series": {a: s[a] for a in ["全國"] + COUNTIES if a in s},
            "latest": summarize(s, ["全國"] + COUNTIES)}


def ds_permits():
    d, hdr, url = statis("c0850201", "fldlst=0000000001000000000001", "18")
    s_cnt = series_by_area(d, "", 0)
    s_area = series_by_area(d, "", 1)
    if "住宅" not in "".join(hdr):
        raise ValueError(f"使用執照欄位標題對不上：{hdr}")
    return {"title": "核發使用執照：住宿類（H類）住宅", "unit": "件／平方公尺", "kind": "流量｜當月核發（使照≈新成屋可交屋，非交屋戶數）",
            "source": "內政部統計處「核發建築物使用執照統計─按區域別及用途別分」", "dataset": "https://data.gov.tw/dataset/13488",
            "url": url, "series_count": {a: s_cnt[a] for a in ["全國"] + COUNTIES if a in s_cnt},
            "series_floor_m2": {a: s_area[a] for a in ["全國"] + COUNTIES if a in s_area},
            "latest_count": summarize(s_cnt, ["全國"] + COUNTIES), "latest_floor_m2": summarize(s_area, ["全國"] + COUNTIES)}


def ds_migration():
    d, hdr, url = statis("c0130101", "fldspc=0,14,", "16")
    i_in, i_out = hdr.index("遷入人數"), hdr.index("遷出人數")
    net, ins, outs = {}, {}, {}
    for (p, a, sb), v in d.items():
        if sb or v[i_in] is None or v[i_out] is None:
            continue
        net.setdefault(a, {})[p] = v[i_in] - v[i_out]
        ins.setdefault(a, {})[p] = v[i_in]
        outs.setdefault(a, {})[p] = v[i_out]
    srt = lambda m: [[p, m[p]] for p in sorted(m)][-MONTHS_KEEP:]
    latest = []
    for a in COUNTIES:
        if a not in net:
            continue
        ps = sorted(net[a])
        last12 = ps[-12:]
        latest.append({"area": a, "period": ps[-1], "in": ins[a][ps[-1]], "out": outs[a][ps[-1]], "net": net[a][ps[-1]],
                       "net_12m": sum(net[a][p] for p in last12), "months_12m": f"{last12[0]}～{last12[-1]}"})
    return {"title": "遷入－遷出（淨遷入人數）", "unit": "人", "kind": "流量｜當月戶籍登記（含縣市內遷徙，縣市淨遷入＝遷入－遷出）",
            "source": "內政部統計處「遷入遷出人數─按區域別分」", "dataset": "https://data.gov.tw/dataset/14242", "url": url,
            "series_net": {a: srt(net[a]) for a in COUNTIES if a in net}, "latest": latest}


def ds_marriage():
    d, hdr, url = statis("c0140101", "fldlst=11", "16")
    s = series_by_area(d, "", 0)
    return {"title": "結婚登記對數", "unit": "對", "kind": "流量｜當月登記（新婚家庭為首購／換屋潛在需求）",
            "source": "內政部統計處「結婚登記對數─按區域別分」", "dataset": "https://data.gov.tw/dataset/14241", "url": url,
            "series": {a: s[a] for a in ["全國"] + COUNTIES if a in s}, "latest": summarize(s, ["全國"] + COUNTIES)}


def ds_parks():
    u3 = "https://mas.nstc.gov.tw/OPENDATA/GetFile?format=csv&serialno=75&fileodr=0"
    uh = "https://mas.nstc.gov.tw/OPENDATA/GetFile?format=csv&serialno=373&fileodr=7"
    rows3 = list(csv.reader(io.StringIO(http_get(u3).decode("utf-8-sig"))))
    h = rows3[0]
    it = h.index("總人數")
    parks = {}
    for r in rows3[1:]:
        if len(r) > it and r[1] in ("合計", "總計"):
            parks[r[0]] = int(float(r[it]))
    sub = {}
    for r in rows3[1:]:
        if len(r) > it and r[1] not in ("合計", "總計"):
            sub[(r[0], r[1])] = int(float(r[it]))
    # 竹科各園區檔有年月 → 以「新竹園區」人數比對推定三園區檔的資料月份；比對不到就標「來源未標示」
    hsp = {}
    for r in list(csv.reader(io.StringIO(http_get(uh).decode("utf-8-sig"))))[1:]:
        if len(r) >= 5 and r[0].isdigit():
            hsp.setdefault(f"{int(r[0]) + 1911}-{int(r[1]):02d}", {})[r[3]] = int(float(r[4]))
    period, basis = None, "來源檔未標示資料月份"
    v = sub.get(("新竹科學園區", "新竹園區"))
    cand = [p for p, m in hsp.items() if v is not None and m.get("新竹園區") == v]
    if len(cand) == 1:
        period, basis = cand[0], "以竹科管理局檔（含年月）之新竹園區人數比對推定"
    hs_series = {p: sum(m.values()) for p, m in hsp.items() if len(m) >= 4}
    return {"title": "科學園區從業員工數", "unit": "人", "kind": "存量｜月底就業人數（不含營造廠、承攬商員工）",
            "source": "國家科學及技術委員會（data.gov.tw 7599、41272）", "dataset": "https://data.gov.tw/dataset/7599",
            "url": u3, "period": period, "period_basis": basis,
            "parks": [{"park": k, "employees": v} for k, v in parks.items()],
            "hsinchu_by_month": [[p, hsp[p]] for p in sorted(hsp)][-24:],
            "note": "園區就業增加多代表當地租屋與首購需求，非房貸實際申貸數"}


def ds_presale_cancel():
    now = datetime.now(TZ)
    y = now.year - 1911
    seasons = [f"{yy}S{q}" for yy in (y, y - 1) for q in (4, 3, 2, 1)]
    last_err = None
    for s in seasons:
        url = f"https://plvr.land.moi.gov.tw/DownloadSeason?season={s}&type=zip&fileName=lvr_landcsv.zip"
        try:
            b = http_get(url, tries=2, timeout=180)
            z = zipfile.ZipFile(io.BytesIO(b))
        except Exception as e:  # noqa — 尚未發布的季別會失敗，往前找
            last_err = e
            continue
        lvr_time = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", z.read("build_time.xml").decode("utf-8", "ignore"))).strip() \
            if "build_time.xml" in z.namelist() else ""
        tot, canc, proj, byc = 0, 0, {}, {}
        for n in z.namelist():
            m = re.match(r"^([a-z])_lvr_land_b\.csv$", n)
            if not m:
                continue
            county = LVR_CODE.get(m.group(1), m.group(1))
            rows = list(csv.reader(io.TextIOWrapper(z.open(n), encoding="utf-8-sig")))
            h = rows[0]
            i, j, k = h.index("解約情形"), h.index("建案名稱"), h.index("鄉鎮市區")
            for r in rows[2:]:
                tot += 1
                if len(r) > i and r[i].strip():
                    canc += 1
                    byc[county] = byc.get(county, 0) + 1
                    key = (county, r[k], r[j].strip() or "（未填建案名稱）")
                    dm = re.match(r"(\d{3})(\d{2})(\d{2})", r[i].strip())
                    d = f"{int(dm.group(1)) + 1911}-{dm.group(2)}-{dm.group(3)}" if dm else None
                    p = proj.setdefault(key, {"county": key[0], "district": key[1], "project": key[2], "cancels": 0, "latest": None})
                    p["cancels"] += 1
                    if d and (not p["latest"] or d > p["latest"]):
                        p["latest"] = d
        lst = sorted(proj.values(), key=lambda x: (x["cancels"], x["latest"] or ""), reverse=True)
        return {"title": "實價登錄 預售屋解約建案清單", "unit": "筆", "kind": "季檔｜預售屋買賣申報中註記「解約」之筆數",
                "source": "內政部不動產交易實價查詢服務網（實價登錄開放資料）", "url": url, "season": s, "lvr_time": lvr_time,
                "records": tot, "cancelled": canc, "by_county": sorted(([c, n] for c, n in byc.items()), key=lambda x: -x[1]),
                "projects": lst[:40],
                "note": "解約註記以本站抓取時官方季檔內容為準；同一建案多筆解約不代表建案整體解約。"}
    raise RuntimeError(f"找不到可下載的實價登錄季檔：{last_err!r}")


DATASETS = [("transfers", ds_transfers), ("permits", ds_permits), ("migration", ds_migration),
            ("marriage", ds_marriage), ("parks", ds_parks), ("presale_cancel", ds_presale_cancel)]
GAPS = [{"id": "qingan_gap", "title": "青安貸款缺口／排隊量", "status": "資料暫缺", "note": "查無官方定期公開統計；不推估"},
        {"id": "refinance", "title": "房貸轉貸量", "status": "資料暫缺", "note": "查無官方定期公開統計（聯徵中心未公開）；不推估"}]


def build_regional(prev=None, force=False):
    now = datetime.now(TZ)
    prev = prev or {}
    out = {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)",
           "note": "官方開放資料；各資料集統計母體與口徑不同，請勿相加或互相換算。", "datasets": {}, "gaps": GAPS}
    old = prev.get("datasets", {})
    for k, fn in DATASETS:
        o = old.get(k)
        fresh_today = o and o.get("status") == "ok" and (o.get("fetched_at") or "")[:10] == now.date().isoformat()
        if fresh_today and not force:
            out["datasets"][k] = o
            continue
        try:
            d = fn()
            d.update(status="ok", fetched_at=now.isoformat(timespec="seconds"), error=None)
            out["datasets"][k] = d
        except Exception as e:  # noqa
            print(f"[warn] regional {k} failed: {e!r}", file=sys.stderr)
            if o:
                o = dict(o)
                o["status"], o["error"] = "stale", repr(e)[:200]
                out["datasets"][k] = o
            else:
                out["datasets"][k] = {"status": "failed", "error": repr(e)[:200], "fetched_at": None}
    return out


if __name__ == "__main__":
    prev = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else None
    r = build_regional(prev, force="--force" in sys.argv)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: v.get("status") for k, v in r["datasets"].items()})
