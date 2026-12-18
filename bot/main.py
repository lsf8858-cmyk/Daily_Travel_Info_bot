"""每日旅遊小情報 LINE 推播機器人：主程式。

環境變數：
  LINE_CHANNEL_ACCESS_TOKEN  必填（DRY_RUN 時可不填）
  LINE_TO                    推播對象：自己的 userId 或群組 groupId
  GEMINI_API_KEY             選填，有填才用 AI 挑稿改寫
  DRY_RUN=1                  只產生預覽，不推播
  FORCE_WEEKDAY=0~6          測試用，強制指定星期幾
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import random
import sys
from pathlib import Path

import requests
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flex import build_message  # noqa: E402
from sources import google_news_rss  # noqa: E402
from summarize import pick_and_rewrite  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TZ = dt.timezone(dt.timedelta(hours=8))
HISTORY = ROOT / "data" / "history.json"
EXCLUDE = ["死亡", "身亡", "罹難", "車禍", "地震", "颱風", "槍", "詐騙", "逮捕", "股價", "選舉", "疫情"]


def load_yaml(p: Path):
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def key_of(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]


def load_history() -> dict:
    if HISTORY.exists():
        return json.loads(HISTORY.read_text(encoding="utf-8"))
    return {"news": {}, "trivia": {}}


def save_history(h: dict, keep_days: int, today: dt.date):
    cutoff = (today - dt.timedelta(days=keep_days)).isoformat()
    h["news"] = {k: v for k, v in h["news"].items() if v >= cutoff}
    HISTORY.write_text(json.dumps(h, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


def gallery_url(folder: str, seed: int) -> str | None:
    """images/<folder>/ 內的圖每天輪播；用 raw.githubusercontent.com 網址給 LINE 讀。"""
    d = ROOT / "images" / folder
    files = sorted(p for p in d.glob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg"}) if d.exists() else []
    if not files:
        d = ROOT / "images" / "default"
        files = sorted(p for p in d.glob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg"}) if d.exists() else []
    repo = os.getenv("GITHUB_REPOSITORY")
    if not files or not repo:
        return None
    branch = os.getenv("GITHUB_REF_NAME", "main")
    f = files[seed % len(files)].relative_to(ROOT).as_posix()
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{f}"


def collect_news(day_cfg, cfg, history, seed) -> list[dict]:
    kws = list(day_cfg["keywords"])
    random.Random(seed).shuffle(kws)
    pool, seen = [], set()
    for kw in kws[:4]:  # 每天輪流用 4 組關鍵字
        try:
            items = google_news_rss(kw, cfg["lookback_days"])
        except Exception as exc:
            print(f"[rss] {kw} 失敗：{exc}")
            continue
        for it in items[:10]:
            k = key_of(it["title"])
            if k in seen or k in history["news"]:
                continue
            if any(w in it["title"] for w in EXCLUDE):
                continue
            seen.add(k)
            pool.append(it)
    return pool


def push_line(message: dict):
    token = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
    to = os.environ["LINE_TO"]
    r = requests.post(
        "https://api.line.me/v2/bot/message/push",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"to": to, "messages": [message]}, timeout=30,
    )
    print("LINE 回應：", r.status_code, r.text[:300])
    r.raise_for_status()


def write_summary(day_cfg, items, trivia, message):
    """寫到 GitHub Actions 的 Summary 頁（網頁直接看，不用下載 artifact 或 raw log）。"""
    lines = [f"## {day_cfg['emoji']} {day_cfg['label']}", ""]
    for t in trivia:
        lines.append(f"- 🧠 **{t['title']}**：{t['body']}")
    for it in items:
        lines.append(f"- [{it.get('headline') or it['title']}]({it['link']})（{it.get('source', '')}）{it.get('blurb', '')}")
    if not items and not trivia:
        lines.append("- 今天沒有內容")
    lines += ["", "<details><summary>Flex JSON</summary>", "", "```json",
              json.dumps(message, ensure_ascii=False, indent=1)[:60000], "```", "</details>"]
    text = "\n".join(lines)
    print(text)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main():
    cfg = load_yaml(ROOT / "config" / "schedule.yaml")
    now = dt.datetime.now(TZ)
    weekday = int(os.getenv("FORCE_WEEKDAY", now.weekday()))
    day_cfg = cfg["days"][weekday]
    seed = int(now.strftime("%Y%m%d"))
    history = load_history()
    n = cfg["items_per_day"]

    # 1) 週日冷知識
    trivia = []
    if day_cfg.get("use_trivia"):
        bank = load_yaml(ROOT / "data" / "trivia.yaml") or []
        unused = [t for t in bank if t.get("verified") and t["id"] not in history["trivia"]]
        trivia = unused[:2]

    # 2) 新聞
    pool = collect_news(day_cfg, cfg, history, seed)
    need = max(n - len(trivia), 0)
    items = pick_and_rewrite(pool, day_cfg["countries"], day_cfg["themes"], need)
    if items is None:  # 沒有 AI：取最新的幾則
        pool.sort(key=lambda x: x["published"], reverse=True)
        items = pool[:need]
        for it in items:
            it["tag"] = day_cfg["themes"][0]

    date_str = now.strftime("%Y/%m/%d") + f"（{'一二三四五六日'[weekday]}）"
    message = build_message(day_cfg, weekday, date_str, gallery_url(day_cfg["gallery"], seed), items, trivia)
    write_summary(day_cfg, items, trivia, message)
    (ROOT / "flex_preview.json").write_text(json.dumps(message, ensure_ascii=False, indent=1), encoding="utf-8")

    if os.getenv("DRY_RUN") == "1":
        print("DRY_RUN：不推播")
        return

    push_line(message)
    today = now.date()
    for it in items:
        history["news"][key_of(it["title"])] = today.isoformat()
    for t in trivia:
        history["trivia"][t["id"]] = today.isoformat()
    save_history(history, cfg["history_keep_days"], today)


if __name__ == "__main__":
    main()
