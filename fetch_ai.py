#!/usr/bin/env python3
"""各新聞區塊的「AI 重點」：3 則、每則 ≤30 字、繁體中文。

做法（零成本、無新增金鑰）：
  * 在 GitHub Actions 內用內建 GITHUB_TOKEN（workflow 需 `permissions: models: read`）呼叫
    GitHub Models 免費額度：https://models.github.ai/inference/chat/completions
  * 模型預設 openai/gpt-4o-mini（可用環境變數 AI_MODEL 覆寫）
  * 只把「該區塊的標題＋來源」交給模型，要求不得編造、不得加入標題沒有的數字或事實
  * 驗證：剛好 3 則、每則 6–30 字、無網址、數字都必須出現在標題中、與標題至少共用 2 組雙字詞
  * 任何失敗（沒有 token、配額／限流、逾時、格式或驗證不過）→ 該區塊退回「規則式」：
    熱度最高的 3 個不同事件的標題縮短到 30 字內，並標示為「依熱度摘錄標題」，不假裝是 AI
"""
import json, os, re, sys, time, urllib.request, urllib.error
from datetime import datetime
from fetch_news import TZ

ENDPOINT = "https://models.github.ai/inference/chat/completions"
MODEL = os.environ.get("AI_MODEL", "openai/gpt-4o-mini")
MAXLEN = 30
TOP_N = 8          # 每區塊餵給模型的標題數（依熱度）
PAUSE = 5          # 兩次呼叫之間的秒數（免費額度有每分鐘上限）

SYSTEM = ("你是台灣財經新聞的編輯助理。只能根據使用者提供的新聞標題與來源整理重點，"
          "不可編造、不可推測、不可加入標題裡沒有的事實或數字、不可給投資建議。"
          "輸出剛好 3 行，每行以「- 」開頭，繁體中文，每行 30 個字以內，白話易讀，不要網址、不要編號、不要其他說明。")


def _clean(t):
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\s*[-｜|—–]\s*[^-｜|—–]{2,14}$", "", t) if re.search(r"\s[-｜|—–]\s", t) else t
    return t


def shorten(title, n=MAXLEN):
    t = _clean(title)
    t = re.sub(r"^[【\[（(][^】\]）)]{1,8}[】\]）)]\s*", "", t)  # 去掉開頭【即時】之類標籤
    if len(t) <= n:
        return t
    toks = re.split(r"([ 　，：；！？｜|])", t)
    out = ""
    for tk in toks:
        if len(out) + len(tk) > n:
            break
        out += tk
    out = out.strip(" 　，：；！？｜|")
    if len(out) >= 10:
        return out
    return t[:n - 1].rstrip() + "…"


def _bg(t):
    n = re.sub(r"[\W_]+", "", t).lower()
    return {n[i:i + 2] for i in range(len(n) - 1)}


def top_items(cat, n):
    out, seen = [], []
    for it in cat["items"]:  # 已依熱度排序
        b = _bg(it["title"])
        if any(len(b & s) >= 4 and len(b & s) / max(1, min(len(b), len(s))) >= 0.13 for s in seen):
            continue
        seen.append(b)
        out.append(it)
        if len(out) >= n:
            break
    return out


def rule_based(cat):
    pts = []
    for it in top_items(cat, 3):
        pts.append(shorten(it["title"]))
    return pts


def validate(points, titles):
    if len(points) != 3:
        return "不是 3 則"
    blob = " ".join(titles)
    bgs = _bg(blob)
    for p in points:
        if not (6 <= len(p) <= MAXLEN):
            return f"長度不符：{p}"
        if re.search(r"https?://|www\.|\.com", p):
            return "含網址"
        for num in re.findall(r"\d[\d,\.]*", p):
            if num.strip(",.") not in blob.replace(",", ""):
                return f"數字不在來源標題：{num}"
        if len(_bg(p) & bgs) < 2:
            return f"與標題重疊太少：{p}"
    return None


class ApiDown(Exception):
    pass


def call_model(token, lines):
    body = json.dumps({"model": MODEL, "temperature": 0.2, "max_tokens": 300, "messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "以下是今天這個區塊的新聞標題（依熱度排序）：\n" + "\n".join(lines) + "\n\n請輸出 3 行重點。"}]}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json", "Accept": "application/json",
        "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read().decode("utf-8", "replace")
        status = r.status
    try:
        d = json.loads(raw)
    except ValueError:
        raise ApiDown(f"回應不是 JSON（HTTP {status}）：{raw[:120]!r}")
    return d["choices"][0]["message"]["content"]


def parse(txt):
    pts = []
    for ln in txt.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        ln = re.sub(r"^(?:[-•*·]|\d+[\.、)）])\s*", "", ln).strip()
        if ln:
            pts.append(ln)
    return pts


def build_ai(news, prev):
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_MODELS_TOKEN")
    now = datetime.now(TZ).isoformat(timespec="seconds")
    blocks, n_ai, quota_hit = {}, 0, False
    for cat in news["categories"]:
        titles = [f"{it['title']}（{it['source']}）" for it in top_items(cat, TOP_N)]
        raw_titles = [it["title"] for it in top_items(cat, TOP_N)]
        err, pts = None, None
        if not cat["items"]:
            blocks[cat["id"]] = {"mode": "none", "points": [], "error": "沒有新聞"}
            continue
        if not token:
            err = "沒有 GITHUB_TOKEN（本機執行）"
        elif quota_hit:
            err = "AI 服務不可用（見第一個區塊的錯誤），略過其餘區塊"
        else:
            try:
                txt = call_model(token, titles)
                cand = parse(txt)
                bad = validate(cand, raw_titles)
                if bad:
                    err = "驗證未過：" + bad
                else:
                    pts = cand
            except urllib.error.HTTPError as e:
                err = f"HTTP {e.code}"
                try:
                    err += "：" + e.read().decode("utf-8", "replace")[:120]
                except Exception:  # noqa
                    pass
                quota_hit = True      # 配額／權限／服務已停用：不再浪費時間打其餘區塊
            except ApiDown as e:
                err = str(e)[:200]
                quota_hit = True
            except Exception as e:  # noqa
                err = repr(e)[:150]
                quota_hit = True
            if not quota_hit:
                time.sleep(PAUSE)
        if pts:
            n_ai += 1
            blocks[cat["id"]] = {"mode": "ai", "model": MODEL, "points": pts}
        else:
            print(f"[ai] {cat['id']} fallback: {err}")
            blocks[cat["id"]] = {"mode": "fallback", "points": rule_based(cat), "error": err}
    status = "ai" if n_ai == len([b for b in blocks.values() if b["mode"] != "none"]) else ("partial" if n_ai else "fallback")
    return {"updated": now, "timezone": "Asia/Taipei (UTC+8)", "model": MODEL, "status": status, "ai_blocks": n_ai,
            "note": "AI 彙整，請以原文為準；AI 不可用時改為依熱度摘錄標題。", "first_error": next((b.get("error") for b in blocks.values() if b.get("error")), None), "blocks": blocks}


if __name__ == "__main__":
    ROOT = __import__("pathlib").Path(__file__).parent
    news = json.loads((ROOT / "data" / "news.json").read_text(encoding="utf-8"))
    print(json.dumps(build_ai(news, None), ensure_ascii=False, indent=1)[:2500])
