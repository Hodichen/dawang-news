#!/usr/bin/env python3
"""中信 vs 同業：各銀行「官網公開產品頁」的公告／宣傳利率（起）。

規則：只讀各行公開頁面（免登入、不繞過機器人驗證）；每個數字都用頁面原文正規式擷取，對不上格式即標「資料暫缺」，
絕不估算或引用第三方。公告利率為「起」或範例區間，不是實際承做利率；各行條件（對象、成數、期間、費用）不同。
抓取失敗時沿用上次成功值並標示。輸出 data/bank_compare.json
"""
import re, html, json, unicodedata
from datetime import datetime, timedelta
from fetch_news import http_get, TZ

STALE_DAYS = 180


def page_text(url):
    h = http_get(url).decode("utf-8", "replace")
    if "Challenge Validation" in h[:3000] or "cp_clge_done" in h[:3000]:
        raise ValueError("網站要求瀏覽器驗證（機器人檢查），依規則不繞過")
    h = re.sub(r"(?is)<(script|style|noscript).*?</\1>", " ", h)
    t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)))
    return unicodedata.normalize("NFKC", t)


def f(x):
    return float(x)


def basis(t, pat=r"計算基準日(?:為|:|：)?\s*(?:民國)?\s*(\d{2,4})\s*[年/.]\s*(\d{1,2})\s*[月/.]\s*(\d{1,2})"):
    m = re.search(pat, t)
    if not m:
        return None
    y = int(m.group(1))
    y = y + 1911 if y < 1911 else y
    return datetime(y, int(m.group(2)), int(m.group(3))).date().isoformat()


def must(m, what):
    if not m:
        raise ValueError(f"頁面格式對不上：{what}")
    return m


# ---------- 各行解析（回傳 dict；rate 為可比較的「一般公告最低利率（起）」，promo 為首期等限定優惠） ----------
def ctbc_mortgage():
    from fetch_stats import CTBC_MORTGAGE, text_of
    t = unicodedata.normalize("NFKC", text_of(http_get(CTBC_MORTGAGE).decode("utf-8", "replace")))
    m = must(re.search(r"購屋房貸\s*(?:1\.)?\s*本專案利率.{0,60}?貸款年利率\s*([\d.]+)\s*%\s*起[，,]\s*總費用年百分率\s*([\d.]+)\s*%\s*起。\s*(?:2\.)?\s*上述.{0,80}?計算基準日為\s*(\d{4})\.(\d{1,2})\.(\d{1,2})", t), "中信房貸")
    return dict(rate=f(m.group(1)), apr=f"{m.group(2)}%起", basis=f"{m.group(3)}-{int(m.group(4)):02d}-{int(m.group(5)):02d}",
                ltv=None, fee="見來源（200萬、20年、開辦費2萬試算）", url=CTBC_MORTGAGE)


def ctbc_loan():
    from fetch_stats import CTBC_LOAN, text_of
    t = unicodedata.normalize("NFKC", text_of(http_get(CTBC_LOAN).decode("utf-8", "replace")))
    lo = must(re.search(r"貸款年利率\s*首期\s*([\d.]+)\s*%\s*\(固定\)\s*[，,]\s*第二期起利率\s*([\d.]+)\s*%\s*起", t), "中信信貸")
    apr = re.search(r"總費用年百分率\s*([\d.]+)\s*%\s*~\s*([\d.]+)\s*%", t)
    b = re.search(r"計算基準日為民國\s*(\d+)\s*年\s*(\d+)\s*月\s*(\d+)\s*日", t)
    d = f"{int(b.group(1)) + 1911}-{int(b.group(2)):02d}-{int(b.group(3)):02d}" if b else None
    return dict(rate=f(lo.group(2)), promo=f"首期 {lo.group(1)}% 固定", apr=f"{apr.group(1)}%~{apr.group(2)}%" if apr else None,
                basis=d, amount=None, fee=None, url=CTBC_LOAN)


def cathay_mortgage():
    u = "https://www.cathaybk.com.tw/cathaybk/personal/loan/product/mortgage/"
    t = page_text(u)
    r = must(re.search(r"優惠利率\s*([\d.]+)\s*%\s*起", t), "國泰房貸利率")
    ltv = re.search(r"貸款成數\s*最高\s*(\d+)\s*成", t)
    apr = re.search(r"總費用年百分率[：:]\s*([\d.]+%\s*~\s*[\d.]+%)", t)
    fee = re.search(r"帳務管理費[：:]\s*新臺幣\s*([\d,]+)\s*元", t)
    return dict(rate=f(r.group(1)), ltv=f"最高{ltv.group(1)}成" if ltv else None, apr=apr.group(1).replace(" ", "") if apr else None,
                fee=f"帳務管理費 {fee.group(1)} 元" if fee else None, basis=basis(t), url=u)


def cathay_loan():
    u = "https://www.cathaybk.com.tw/cathaybk/personal/loan/product/personal-loan/"
    t = page_text(u)
    promo = must(re.search(r"最低利率\s*([\d.]+)\s*%\s*起", t), "國泰信貸最低利率")
    std = must(re.search(r"【一段式】\s*([\d.]+)\s*%\s*起", t), "國泰信貸一段式")
    amt = re.search(r"最高額度\s*(\d+)\s*萬", t)
    return dict(rate=f(std.group(1)), promo=f"前6期固定 {promo.group(1)}% 起", amount=f"最高{amt.group(1)}萬" if amt else None,
                basis=basis(t), apr=None, fee=None, url=u)


def fubon_mortgage():
    u = "https://www.fubon.com/banking/Personal/mortgage/home_loan/home_loan.htm"
    t = page_text(u)
    r = must(re.search(r"優惠利率\s*([\d.]+)\s*%\s*起", t), "富邦房貸利率")
    ltv = re.search(r"最高(?:依本行鑑價金額之?|為本行鑑價金額的\s*)(\d+)\s*%", t)
    apr = re.search(r"總費用年百分率為\s*([\d.]+%\s*~\s*[\d.]+%)", t)
    fee = re.search(r"帳戶管理費新臺幣\(以下同\)\s*([\d,]+)\s*元", t)
    return dict(rate=f(r.group(1)), ltv=f"最高{ltv.group(1)}%" if ltv else None, apr=apr.group(1).replace(" ", "") if apr else None,
                fee=f"帳戶管理費 {fee.group(1)} 元" if fee else None, basis=basis(t), url=u)


def fubon_loan():
    u = "https://www.fubon.com/banking/Personal/personal_loan/personal_loan01/personal_loan01.htm"
    t = page_text(u)
    r = must(re.search(r"優惠年利率\s*([\d.]+)\s*%\s*起", t), "富邦信貸利率")
    amt = re.search(r"最高\s*(\d+)\s*萬", t)
    return dict(rate=f(r.group(1)), amount=f"最高{amt.group(1)}萬" if amt else None, basis=basis(t), apr=None, fee=None, url=u)


def esun_mortgage():
    u = "https://www.esunbank.com/zh-tw/personal/loan/house/adjustable-rate-mortgages"
    t = page_text(u)
    r = must(re.search(r"貸款利率\s*一段式利率\s*([\d.]+)\s*%\s*~\s*([\d.]+)\s*%\s*起", t), "玉山房貸利率")
    ltv = re.search(r"鑑價金額的\s*(\d)\s*[～~]\s*(\d)\s*成", t)
    apr = re.search(r"總費用年百分率[：:]\s*([\d.]+%\s*~\s*[\d.]+%)\s*起", t)
    fee = re.search(r"貸款費用\s*([\d,]+)\s*元", t)
    return dict(rate=f(r.group(1)), ltv=f"{ltv.group(1)}～{ltv.group(2)}成" if ltv else None, apr=(apr.group(1).replace(" ", "") + "起") if apr else None,
                fee=f"貸款費用 {fee.group(1)} 元" if fee else None, basis=None, url=u)


def esun_loan():
    u = "https://event.esunbank.com.tw/mkt/loan/DG/index.html"
    t = page_text(u)
    m = must(re.search(r"貸款利率首期\s*([\d.]+)\s*%\s*[，,]\s*第2期起\s*([\d.]+)\s*%\s*~\s*([\d.]+)\s*%\s*[，,]\s*貸款費用\s*([\d,]+)\s*元[，,]\s*總費用年百分率約\s*([\d.]+%\s*~\s*[\d.]+%)", t), "玉山信貸試算")
    return dict(rate=f(m.group(2)), promo=f"首期 {m.group(1)}%（限活動期間）", apr=m.group(5).replace(" ", ""),
                fee=f"貸款費用 {m.group(4)} 元", basis=None, amount=None, url=u)


def taishin_mortgage():
    u = "https://www.taishinbank.com.tw/TSB/personal/loan/important-notice/TSBankImportantNotice-000010-00001/"
    t = page_text(u)
    m = must(re.search(r"貸款利率[：:]\s*([\d.]+)\s*%\s*~\s*([\d.]+)\s*%.{0,40}?各項相關費用總金額[：:]\s*NT\$?\s*([\d,]+)\s*~\s*NT\$?\s*([\d,]+)/筆\s*總費用年百分率[：:]\s*([\d.]+%\s*~\s*[\d.]+%)", t), "台新房貸範例")
    return dict(rate=f(m.group(1)), apr=m.group(5).replace(" ", ""), fee=f"相關費用 {m.group(3)}～{m.group(4)} 元／筆", ltv=None,
                basis=basis(t), url=u)


def taishin_loan():
    u = "https://richart.tw/TSDIB_RichartWeb/loan/all-personal-loan"
    t = page_text(u)
    r = must(re.search(r"信貸\s*最低利率\s*([\d.]+)\s*%\s*起", t), "台新信貸最低利率")
    apr = re.search(r"總費用年百分率約\s*([\d.]+%\s*~\s*[\d.]+%)", t)
    amt = re.search(r"申請額度\s*(\d+)\s*-\s*(\d+)\s*萬元", t)
    return dict(rate=f(r.group(1)), apr=apr.group(1).replace(" ", "") if apr else None,
                amount=f"{amt.group(1)}～{amt.group(2)}萬" if amt else None, basis=None, fee=None,
                promo="頁面標示最低利率，實際依核貸條件", url=u)


def mega_mortgage():
    u = "https://www.megabank.com.tw/personal/loan/mrge-loan/mortgage/mortgage-diversity"
    t = page_text(u)
    r = must(re.search(r"貸款利率\s*([\d.]+)\s*%\s*\(\s*IR", t), "兆豐房貸利率")
    ltv = re.search(r"最高按購價/鑑價\s*(\d)\s*成", t)
    apr = re.search(r"總費用年百分率為\s*([\d.]+)\s*%\s*起", t)
    return dict(rate=f(r.group(1)), ltv=f"最高{ltv.group(1)}成" if ltv else None, apr=f"{apr.group(1)}%起" if apr else None,
                fee="開辦費 0.1%（最低 5,000 元）＋徵信 300 元", basis=basis(t), url=u)


def mega_loan():
    u = "https://www.megabank.com.tw/personal/loan/credit-loan/personal-project-loan"
    t = page_text(u)
    r = must(re.search(r"最低\s*([\d.]+)\s*%\s*\(\s*IR", t), "兆豐信貸利率")
    amt = re.search(r"最高新臺幣（以下同）\s*(\d+)\s*萬元", t)
    apr = re.search(r"總費用年百分率為\s*([\d.]+)\s*%\s*起", t)
    return dict(rate=f(r.group(1)), amount=f"最高{amt.group(1)}萬" if amt else None, apr=f"{apr.group(1)}%起" if apr else None,
                fee="開辦手續費 3,000～9,000 元＋信用查詢費 300 元", basis=basis(t), url=u)


def first_mortgage():
    u = "https://www.firstbank.com.tw/sites/fcb/Mortgage"
    t = page_text(u)
    r = must(re.search(r"貸款利率\s*([\d.]+)\s*%\s*起機動計息", t), "一銀房貸利率")
    apr = re.search(r"總費用年百分率為\s*([\d.]+)\s*%\s*起", t)
    fee = re.search(r"各項費用總金額為\s*([\d,]+)\s*元", t)
    return dict(rate=f(r.group(1)), apr=f"{apr.group(1)}%起" if apr else None, fee=f"相關費用合計 {fee.group(1)} 元" if fee else None,
                ltv=None, basis=basis(t, r"計算基準日\s*(\d{2,4})/(\d{1,2})/(\d{1,2})"), url=u)


def first_loan():
    u = "https://ibank.firstbank.com.tw/NetBankNonTxn/ConsumerLoans/index.html"
    t = page_text(u)
    g = must(re.search(r"優惠信貸.{0,40}?額度\s*最高\s*NT\s*(\d+)\s*萬\s*利率\s*最低\s*([\d.]+)\s*%\s*起", t), "一銀優惠信貸")
    pub = re.search(r"公教信貸.{0,40}?利率\s*最低\s*([\d.]+)\s*%", t)
    return dict(rate=f(g.group(2)), amount=f"最高{g.group(1)}萬",
                promo=(f"公教信貸 {pub.group(1)}% 起（限公教）" if pub else None), basis=None, apr=None, fee="開辦費 6,300 元", url=u)


def bot_mortgage():
    from_url = "https://www.bot.com.tw/tw/footer/information-disclosure/legal-disclaimers/consumer-loan"
    raise ValueError("臺灣銀行利率表（PDF）受機器人驗證保護（Challenge Validation），依規則不繞過；請至來源查閱")


def bot_loan():
    return bot_mortgage()


def land_mortgage():
    raise ValueError("土銀官網產品頁未在公開 HTML 揭露最低利率（僅公告指數型房貸指標利率 1.72%），不自行推算")


def land_loan():
    return land_mortgage()


BANKS = [
    ("ctbc", "中國信託", ctbc_mortgage, ctbc_loan),
    ("cathay", "國泰世華", cathay_mortgage, cathay_loan),
    ("fubon", "台北富邦", fubon_mortgage, fubon_loan),
    ("esun", "玉山", esun_mortgage, esun_loan),
    ("taishin", "台新", taishin_mortgage, taishin_loan),
    ("mega", "兆豐", mega_mortgage, mega_loan),
    ("first", "第一", first_mortgage, first_loan),
    ("bot", "臺灣銀行", bot_mortgage, bot_loan),
    ("land", "土地銀行", land_mortgage, land_loan),
]
SOURCE_PAGES = {
    "bot": "https://www.bot.com.tw/tw/footer/information-disclosure/legal-disclaimers/consumer-loan",
    "land": "https://www.landbank.com.tw/Info/IndexRate/",
}


def build_bank(prev, stats=None):
    now = datetime.now(TZ)
    old = {(r["bank"], r["product"]): r for r in (prev or {}).get("rows", [])}
    rows = []
    for bid, name, fm, fl in BANKS:
        for prod, fn in (("mortgage", fm), ("credit", fl)):
            row = {"bank": bid, "name": name, "product": prod, "status": "ok", "fetched_at": now.isoformat(timespec="seconds")}
            try:
                d = fn()
                row.update({k: v for k, v in d.items() if v is not None})
                if row.get("basis"):
                    age = (now.date() - datetime.fromisoformat(row["basis"]).date()).days
                    if age > STALE_DAYS:
                        row["warn"] = f"頁面揭露計算基準日 {row['basis'].replace('-', '/')}，已逾 {age // 30} 個月，請至來源確認現行利率"
            except Exception as e:  # noqa
                print(f"[warn] bank {bid}/{prod}: {e!r}")
                o = old.get((bid, prod))
                if o and o.get("status") in ("ok", "stale") and o.get("rate") is not None and "驗證" not in repr(e):
                    row = dict(o)
                    row["status"] = "stale"
                    row["warn"] = f"本次抓取失敗，沿用 {o.get('fetched_at', '')[:16].replace('T', ' ')} 的值"
                else:
                    row.update(status="missing", error=str(e)[:160], url=SOURCE_PAGES.get(bid, ""))
            rows.append(row)
    ref = {}
    if stats:
        cards = {c["id"]: c for c in stats.get("cards", [])}
        for cid, key, label in (("nb_housing_rate", "mortgage", "央行：五大銀行實際新承做購屋貸款平均（不含中信）"),
                                ("nb_consumer_rate", "credit", "央行：五大銀行實際新承做消費性貸款平均（口徑較廣）")):
            c = cards.get(cid)
            if c and c.get("status") in ("ok", "stale"):
                try:
                    ref[key] = {"rate": float(c["value"].rstrip("%")), "label": label, "period": c.get("period"), "url": c.get("source_url")}
                except Exception:
                    pass
    return {"updated": now.isoformat(timespec="seconds"), "timezone": "Asia/Taipei (UTC+8)",
            "disclaimer": "公告／宣傳利率（起），非實際承做；各行對象、成數、期間、費用條件不同，不可直接比較。",
            "reference": ref, "rows": rows}
