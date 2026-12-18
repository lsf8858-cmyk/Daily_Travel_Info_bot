"""每日旅遊小情報 LINE 推播機器人：主程式。

環境變數：
  LINE_CHANNEL_ACCESS_TOKEN  必填（DRY_RUN 時可不填）
  LINE_TO                    推播對象：userId 或 groupId
  GEMINI_API_KEY             選填：有填才會挑稿、翻譯、把小知識改寫成小故事
  DRY_RUN=1                  只產生預覽，不推播
  FORCE_WEEKDAY=0~6          測試用，指定星期
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import random
import re
import sys
from pathlib import Path

import requests
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flex import build_message  # noqa: E402
from sources import google_news_rss, wiki_category_members, wiki_summary  # noqa: E402
import summarize  # noqa: E402
from summarize import pick_news, rewrite_knowledge  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TZ = dt.timezone(dt.timedelta(hours=8))
HISTORY = ROOT / "data" / "history.json"
IMG_EXT = {".png", ".jpg", ".jpeg"}
EXCLUDE = ["死亡", "身亡", "罹難", "車禍", "地震", "颱風", "槍", "詐騙", "逮捕", "股價", "選舉", "疫情", "墜機",
           "killed", "dead", "crash", "shooting", "earthquake", "arrest", "stocks", "election"]
LOG: list[str] = []  # 寫進 Summary 的除錯訊息


def log(msg: str):
    print(msg)
    LOG.append(msg)


def key_of(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]


def load_history() -> dict:
    h = json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else {}
    for k in ("news", "knowledge"):
        h.setdefault(k, {})
    h.pop("trivia", None)
    return h


def save_history(h: dict, keep_days: int, today: dt.date):
    cutoff = (today - dt.timedelta(days=keep_days)).isoformat()
    h["news"] = {k: v for k, v in h["news"].items() if v >= cutoff}  # 小知識不過期，避免重複
    HISTORY.write_text(json.dumps(h, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


# ---------------- 圖片網址 ----------------
def raw_url(path: Path) -> str | None:
    repo = os.getenv("GITHUB_REPOSITORY")
    if not repo:
        return None
    branch = os.getenv("GITHUB_REF_NAME", "main")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{path.relative_to(ROOT).as_posix()}"


def list_images(folder: Path) -> list[Path]:
    return sorted(p for p in folder.glob("*") if p.suffix.lower() in IMG_EXT) if folder.exists() else []


def gallery_url(folder: str, seed: int) -> str | None:
    files = list_images(ROOT / "images" / folder) or list_images(ROOT / "images" / "default")
    return raw_url(files[seed % len(files)]) if files else None


def icon_url(category: str) -> str | None:
    for name in (category, "default"):
        for ext in (".png", ".jpg"):
            p = ROOT / "images" / "icons" / f"{name}{ext}"
            if p.exists():
                return raw_url(p)
    return None


# ---------------- 新聞 ----------------
def priority_score(title: str, words: dict) -> int:
    t = title.lower()
    score = 0
    if any(w.lower() in t for w in words.get("美食", [])):
        score += 2
    if any(w.lower() in t for w in words.get("景點", [])):
        score += 2
    return score


def collect(keywords, locale, cfg, history, seed, per_kw=10) -> list[dict]:
    kws = list(keywords)
    random.Random(seed).shuffle(kws)
    pool, seen = [], set()
    for kw in kws:
        try:
            items = google_news_rss(kw, cfg["lookback_days"], locale)
        except Exception as exc:
            log(f"⚠️ 新聞抓取失敗「{kw}」：{exc}")
            continue
        for it in items[:per_kw]:
            k = key_of(it["title"])
            if k in seen or k in history["news"] or any(w.lower() in it["title"].lower() for w in EXCLUDE):
                continue
            seen.add(k)
            pool.append(it)
    # 規則排序：美食／景點優先，其次較新
    pool.sort(key=lambda x: (priority_score(x["title"], cfg["priority_words"]), x["published"]), reverse=True)
    return pool


def choose_news(pool, countries, n):
    picked = pick_news(pool, countries, n)
    return picked if picked is not None else pool[:n]


# ---------------- 小知識 ----------------
def collect_knowledge(day, n, history, seed) -> list[dict]:
    rng = random.Random(seed)
    used = history["knowledge"]
    kcfg = day.get("knowledge", {})
    seeds = kcfg.get("seeds", {})
    cats = kcfg.get("wiki_categories", {})

    candidates = [(cat, t) for cat, ts in seeds.items() for t in ts if t not in used]
    rng.shuffle(candidates)
    # 盡量讓 3 則分屬不同分類（見下方 prefer_new_cat）
    notes, cats_used = [], set()

    def try_add(cat, title):
        if title in used or any(x["title"] == title for x in notes):
            return False
        try:
            s = wiki_summary(title)
        except Exception as exc:
            log(f"⚠️ 維基讀取失敗「{title}」：{exc}")
            return False
        if not s:
            log(f"⚠️ 維基查無條目或太短：「{title}」（可到 schedule.yaml 修改）")
            return False
        if s["title"] in used:
            return False
        s["category"] = cat
        s["key"] = title
        notes.append(s)
        cats_used.add(cat)
        return True

    for prefer_new_cat in (True, False):
        for cat, t in candidates:
            if len(notes) >= n:
                break
            if prefer_new_cat and cat in cats_used:
                continue
            try_add(cat, t)

    # seeds 不夠 → 從維基分類隨機挑
    if len(notes) < n and cats:
        pairs = [(cat, c) for cat, cs in cats.items() for c in cs]
        rng.shuffle(pairs)
        for cat, wc in pairs:
            if len(notes) >= n:
                break
            try:
                members = wiki_category_members(wc)
            except Exception as exc:
                log(f"⚠️ 維基分類讀取失敗 {wc}：{exc}")
                continue
            if not members:
                log(f"⚠️ 維基分類沒有條目：{wc}（可到 schedule.yaml 修改）")
                continue
            rng.shuffle(members)
            for t in members[:8]:
                if len(notes) >= n:
                    break
                try_add(cat, t)

    for k in notes:  # 沒有 AI 時：節錄維基前幾句
        k["extract"] = trim(k["extract"], 160)
    return notes


def trim(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    m = max(cut.rfind("。"), cut.rfind("！"), cut.rfind("？"))
    return cut[:m + 1] if m > 60 else cut + "…"


# ---------------- 推播與預覽 ----------------
def push_line(message: dict):
    r = requests.post(
        "https://api.line.me/v2/bot/message/push",
        headers={"Authorization": f"Bearer {os.environ['LINE_CHANNEL_ACCESS_TOKEN']}",
                 "Content-Type": "application/json"},
        data=json.dumps({"to": os.environ["LINE_TO"], "messages": [message]},
                        ensure_ascii=False, separators=(",", ":")).encode("utf-8"), timeout=30,
    )
    print("LINE 回應：", r.status_code, r.text[:300])
    r.raise_for_status()


def ai_status() -> str:
    if not os.getenv("GEMINI_API_KEY"):
        return "❌ 沒設定 GEMINI_API_KEY（用原標題／維基節錄）"
    if not summarize.MODELS:
        return "❌ 沒設定模型名稱（Variables：GEMINI_MODEL／GEMINI_MODEL_TEST）"
    used = sorted(set(summarize.USED))
    return f"✅ 呼叫 {len(summarize.USED)} 次，使用 {'、'.join(used) or '（全部失敗，見 log）'}"


def write_summary(day, weekday, notes, foreign, domestic, message):
    size_kb = len(json.dumps(message, ensure_ascii=False).encode()) / 1024
    L = [f"## {day['emoji']} 週{'一二三四五六日'[weekday]}｜{day['label']}",
         f"AI：{ai_status()}｜Flex 大小 {size_kb:.1f} KB", "",
         "### 📒 小知識"]
    L += [f"- **[{k['category']}] {k.get('headline') or k['title']}**：{k.get('body') or k['extract']}" for k in notes] or ["- （無）"]
    L += ["", "### 🌍 當地新聞"]
    L += [f"- [{it.get('headline') or it['title']}]({it['link']})（{it['source']}）" for it in foreign] or ["- （無）"]
    L += ["", "### 🇹🇼 台灣報導"]
    L += [f"- [{it.get('headline') or it['title']}]({it['link']})（{it['source']}）" for it in domestic] or ["- （無）"]
    if LOG:
        L += ["", "### ⚠️ 訊息", *[f"- {m}" for m in LOG]]
    L += ["", "<details><summary>Flex JSON（可貼到 LINE Flex Simulator 預覽）</summary>", "", "```json",
          json.dumps(message, ensure_ascii=False), "```", "</details>"]
    text = "\n".join(L)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main():
    cfg = yaml.safe_load((ROOT / "config" / "schedule.yaml").read_text(encoding="utf-8"))
    now = dt.datetime.now(TZ)
    weekday = int(os.getenv("FORCE_WEEKDAY") or now.weekday())
    day = cfg["days"][weekday]
    seed = int(now.strftime("%Y%m%d")) + weekday
    history = load_history()

    notes = collect_knowledge(day, cfg["knowledge_count"], history, seed)
    notes = rewrite_knowledge(notes, day["countries"]) or notes

    f_pool = collect(day["foreign"]["keywords"], day["foreign"], cfg, history, seed)
    foreign = choose_news(f_pool, day["countries"], cfg["foreign_count"])
    d_pool = collect(day["domestic_keywords"], None, cfg, history, seed)
    domestic = choose_news(d_pool, day["countries"], cfg["domestic_count"])

    date_str = now.strftime("%m/%d") + f"（{'一二三四五六日'[weekday]}）"
    message = build_message(day, weekday, date_str, gallery_url(day["gallery"], seed), notes, icon_url,
                            foreign, domestic)
    write_summary(day, weekday, notes, foreign, domestic, message)
    (ROOT / "flex_preview.json").write_text(json.dumps(message, ensure_ascii=False, indent=1), encoding="utf-8")

    if os.getenv("DRY_RUN") == "1":
        print("DRY_RUN：不推播")
        return

    push_line(message)
    today = now.date().isoformat()
    for it in foreign + domestic:
        history["news"][key_of(it["title"])] = today
    for k in notes:
        history["knowledge"][k["key"]] = today
        history["knowledge"][k["title"]] = today
    save_history(history, cfg["history_keep_days"], now.date())


if __name__ == "__main__":
    main()
