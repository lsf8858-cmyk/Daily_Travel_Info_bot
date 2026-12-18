"""（選用）Gemini：新聞挑稿＋翻譯摘要、小知識改寫成小故事。

沒設定 GEMINI_API_KEY 時兩個函式都回傳 None，主程式改用規則排序／維基原文節錄。
"""
from __future__ import annotations

import json
import os

import requests

# 模型名稱由 workflow 依「測試／正式」帶入；可用逗號列多個，額度用完（429）自動換下一個
MODELS = [m.strip() for m in os.getenv("GEMINI_MODEL", "").split(",") if m.strip()]
USED: list[str] = []  # 實際用到的模型（寫進 Summary）


def enabled() -> bool:
    return bool(os.getenv("GEMINI_API_KEY") and MODELS)


def _call(prompt: str):
    if not enabled():
        return None
    for model in MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            r = requests.post(url, params={"key": os.environ["GEMINI_API_KEY"]}, timeout=90, json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.5},
            })
            if r.status_code == 429:
                print(f"[gemini] {model} 額度已滿，改用下一個模型")
                continue
            r.raise_for_status()
            USED.append(model)
            return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as exc:
            print(f"[gemini] {model} 失敗：{exc}")
            continue
    return None


NEWS_PROMPT = """你是旅遊小編，讀者是台灣上班族。主題國家：{countries}。
以下是候選新聞（JSON，可能是中文或英文）。請挑出 {n} 則最像「旅遊情報」的新聞：
- 優先順序：美食（餐廳、小吃、超商新品、甜點）> 景點（新景點、秘境、季節美景、市集）> 其他旅遊資訊
- 排除：政治、社會案件、天災傷亡、股市財經、航空公司財報
- 同一件事只留一則
每則輸出 idx（原編號）、headline（繁體中文、臺灣用語、20 字內）、
blurb（40 字內，只能根據標題與摘要，不可捏造價格、地址、營業時間）。
只輸出 JSON 陣列。

候選新聞：
{items}
"""


def pick_news(items: list[dict], countries: list[str], n: int) -> list[dict] | None:
    if not items or not enabled():
        return None
    payload = [{"idx": i, "title": it["title"], "summary": it["summary"][:120]} for i, it in enumerate(items[:60])]
    picks = _call(NEWS_PROMPT.format(countries="、".join(countries), n=n,
                                     items=json.dumps(payload, ensure_ascii=False)))
    if not isinstance(picks, list):
        return None
    out, used = [], set()
    for p in picks:
        idx = p.get("idx")
        if isinstance(idx, int) and 0 <= idx < len(items) and idx not in used:
            used.add(idx)
            it = dict(items[idx])
            it["headline"] = p.get("headline") or it["title"]
            it["blurb"] = p.get("blurb", "")
            out.append(it)
    return out[:n] or None


KNOW_PROMPT = """你是旅遊小編，要把維基百科的介紹改寫成給台灣讀者看的「旅遊小知識／小故事」。
國家：{countries}。以下每則有 idx、條目名稱、分類、維基原文（JSON）。
每則輸出：
- idx
- title：吸睛標題，繁體中文、臺灣用語，16 字內，可用問句
- body：110～150 字，口吻輕鬆像在跟朋友聊天，挑最有趣的典故、由來或冷知識來講；
  只能使用原文中有的事實，不可加入原文沒有的數字、年份、人名
只輸出 JSON 陣列。

資料：
{items}
"""


def rewrite_knowledge(notes: list[dict], countries: list[str]) -> list[dict] | None:
    if not notes or not enabled():
        return None
    payload = [{"idx": i, "name": k["title"], "category": k["category"], "text": k["extract"][:800]}
               for i, k in enumerate(notes)]
    res = _call(KNOW_PROMPT.format(countries="、".join(countries), items=json.dumps(payload, ensure_ascii=False)))
    if not isinstance(res, list):
        return None
    out = [dict(k) for k in notes]
    for p in res:
        idx = p.get("idx")
        if isinstance(idx, int) and 0 <= idx < len(out):
            out[idx]["headline"] = p.get("title") or out[idx]["title"]
            out[idx]["body"] = p.get("body") or ""
    return out
