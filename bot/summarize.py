"""（選用）用 Gemini 免費 API 把新聞標題改寫成輕鬆的旅遊小卡文字。

沒設定 GEMINI_API_KEY 就自動略過，改用 RSS 原標題，機器人照常運作。
"""
from __future__ import annotations

import json
import os

import requests

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

PROMPT = """你是旅遊小編，讀者是台灣上班族。以下是今天的候選新聞（JSON）。
主題國家：{countries}；主打主題：{themes}。
請從中挑出最有趣、最像「旅遊情報」的 {n} 則（排除政治、社會案件、天災傷亡、股市），
每則輸出：
- idx：原本的編號
- headline：15 字內的吸睛標題（繁體中文、台灣用語）
- blurb：45 字內，說明這是什麼、為什麼值得一看；只能根據標題與摘要，不可捏造價格、地址、營業時間
- tag：從 [{themes}] 選一個
只輸出 JSON 陣列，不要其他文字。

候選新聞：
{items}
"""


def pick_and_rewrite(items: list[dict], countries: list[str], themes: list[str], n: int) -> list[dict] | None:
    key = os.getenv("GEMINI_API_KEY")
    if not key or not items:
        return None

    payload = [{"idx": i, "title": it["title"], "summary": it["summary"][:150]} for i, it in enumerate(items)]
    prompt = PROMPT.format(
        countries="、".join(countries), themes="、".join(themes), n=n,
        items=json.dumps(payload, ensure_ascii=False),
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    try:
        r = requests.post(
            url, params={"key": key}, timeout=60,
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
            },
        )
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        picks = json.loads(text)
    except Exception as exc:  # API 失敗就退回不用 AI
        print(f"[gemini] 略過：{exc}")
        return None

    out = []
    for p in picks:
        idx = p.get("idx")
        if not isinstance(idx, int) or not (0 <= idx < len(items)):
            continue
        it = dict(items[idx])
        it["headline"] = p.get("headline") or it["title"]
        it["blurb"] = p.get("blurb", "")
        it["tag"] = p.get("tag", themes[0])
        out.append(it)
    return out[:n] or None
