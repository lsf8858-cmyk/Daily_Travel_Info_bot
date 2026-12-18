"""Flex Message 版面：「登機證／旅行手帳」風格。

1 則 carousel（只算 1 則訊息）：
  封面登機證 → 小知識 ×3 → 當地新聞（5 則 1 張）→ 台灣報導（5 則 1 張 ×2）
"""
from __future__ import annotations

import json

PAPER = "#FFF8EC"      # 手帳米色紙
INK = "#2B2B2B"
SUB = "#7A7066"
NAVY = "#1F3A5F"
CITY = {"TPE": "台北", "NRT": "東京", "ICN": "首爾", "SYD": "雪梨", "BKK": "曼谷",
        "HKG": "香港", "PVG": "上海", "FRA": "法蘭克福"}
WEEK = "一二三四五六日"


def T(text, **kw):
    return {"type": "text", "text": str(text) if text else " ", "wrap": True, **kw}


def airmail(color: str, n: int = 8) -> dict:
    """航空信封條紋：國家色／海軍藍交錯小色塊。"""
    cells = []
    for i in range(n):
        cells.append({"type": "box", "layout": "vertical", "contents": [],
                      "height": "6px", "flex": 1, "cornerRadius": "2px",
                      "backgroundColor": color if i % 2 == 0 else NAVY})
    return {"type": "box", "layout": "horizontal", "spacing": "4px", "contents": cells}


def dotted() -> dict:
    return T("・・・・・・・・・・・・・・・・・・・・", size="xxs", color="#D9CBB5", align="center")


def header(color: str, kicker: str, title: str, right: str = "") -> dict:
    return {"type": "box", "layout": "vertical", "paddingAll": "14px", "paddingBottom": "10px",
            "backgroundColor": PAPER, "spacing": "sm", "contents": [
                airmail(color),
                {"type": "box", "layout": "horizontal", "margin": "md", "contents": [
                    T(kicker, size="xxs", color=color, weight="bold", flex=0),
                    T(right, size="xxs", color=SUB, align="end"),
                ]},
                T(title, size="lg", weight="bold", color=INK),
            ]}


# ---------------- 封面 ----------------
def cover(day: dict, weekday: int, date_str: str, hero_url: str | None, counts: dict) -> dict:
    c = day["color"]
    o, d = day["route"]

    def city(code, align):
        return {"type": "box", "layout": "vertical", "flex": 2, "contents": [
            T(code, size="3xl", weight="bold", color=INK, align=align),
            T(CITY.get(code, ""), size="xxs", color=SUB, align=align)]}

    def field(k, v):
        return {"type": "box", "layout": "vertical", "flex": 1, "contents": [
            T(k, size="xxs", color=SUB), T(v, size="sm", weight="bold", color=INK)]}

    b = {
        "type": "bubble", "size": "mega",
        "styles": {"body": {"backgroundColor": PAPER}},
        "body": {"type": "box", "layout": "vertical", "paddingAll": "16px", "spacing": "md", "contents": [
            airmail(c),
            {"type": "box", "layout": "horizontal", "contents": [
                T("✈ BOARDING PASS", size="xs", weight="bold", color=c),
                T("每日旅遊小情報", size="xs", color=SUB, align="end")]},
            {"type": "box", "layout": "horizontal", "alignItems": "center", "contents": [
                city(o, "start"),
                T("- - ✈ - -", size="sm", color=c, align="center", flex=2),
                city(d, "end")]},
            {"type": "box", "layout": "vertical", "cornerRadius": "10px", "backgroundColor": c,
             "paddingAll": "10px", "contents": [
                 T(f"{day['emoji']} 週{WEEK[weekday]}｜{day['label']}", size="md", weight="bold",
                   color="#FFFFFF", align="center")]},
            {"type": "box", "layout": "horizontal", "contents": [
                field("DATE", date_str), field("GATE", "／".join(day["themes"]))]},
            dotted(),
            {"type": "box", "layout": "horizontal", "contents": [
                field("小知識", f"{counts['k']} 則"), field("當地新聞", f"{counts['f']} 則"),
                field("台灣報導", f"{counts['d']} 則")]},
            T("往左滑，準備登機 →", size="xxs", color=SUB, align="end"),
        ]},
    }
    if hero_url:
        b["hero"] = {"type": "image", "url": hero_url, "size": "full", "aspectRatio": "4:3", "aspectMode": "cover"}
    return b


# ---------------- 小知識 ----------------
def knowledge(k: dict, i: int, day: dict, icon_url: str | None) -> dict:
    c = day["color"]
    title_row = [
        {"type": "box", "layout": "vertical", "flex": 1, "justifyContent": "center", "contents": [
            {"type": "box", "layout": "horizontal", "contents": [
                {"type": "box", "layout": "vertical", "flex": 0, "cornerRadius": "20px", "borderWidth": "1px",
                 "borderColor": c, "paddingStart": "8px", "paddingEnd": "8px", "paddingTop": "2px",
                 "paddingBottom": "2px", "contents": [T(f"#{k['category']}", size="xxs", color=c, weight="bold")]},
                {"type": "filler"}]},
            T(k.get("headline") or k["title"], size="md", weight="bold", color=INK, margin="sm"),
        ]},
    ]
    if icon_url:
        title_row.append({"type": "image", "url": icon_url, "size": "72px", "flex": 0,
                          "aspectRatio": "1:1", "aspectMode": "fit"})
    else:
        title_row.append(T(day["emoji"], size="3xl", flex=0, gravity="center"))

    body = k.get("body") or k["extract"]
    return {
        "type": "bubble", "size": "mega",
        "styles": {"body": {"backgroundColor": PAPER}, "footer": {"backgroundColor": PAPER}},
        "body": {"type": "box", "layout": "vertical", "paddingAll": "16px", "spacing": "md", "contents": [
            airmail(c),
            {"type": "box", "layout": "horizontal", "contents": [
                T(f"TRAVEL NOTE  No.{i:02d}", size="xxs", weight="bold", color=c),
                T(f"{'・'.join(day['countries'])}小知識", size="xxs", color=SUB, align="end")]},
            {"type": "box", "layout": "horizontal", "spacing": "md", "contents": title_row},
            dotted(),
            T(body, size="sm", color="#4A4440", lineSpacing="6px"),
        ]},
        "footer": {"type": "box", "layout": "vertical", "paddingTop": "0px", "contents": [
            T(f"取材：維基百科「{k['title']}」（CC BY-SA）", size="xxs", color="#B3A899",
              action={"type": "uri", "label": "wiki", "uri": k["url"]} if k.get("url") else None),
        ]},
    }


# ---------------- 新聞 ----------------
def news_row(it: dict, no: int, color: str) -> dict:
    date = it.get("published", "")[5:10].replace("-", "/")
    meta = "｜".join(x for x in [it.get("source", ""), date] if x)
    contents = [
        {"type": "box", "layout": "horizontal", "spacing": "sm", "contents": [
            T(f"{no:02d}", size="sm", weight="bold", color=color, flex=0),
            T(it.get("headline") or it["title"], size="sm", weight="bold", color=INK, maxLines=3, flex=1),
        ]},
    ]
    if it.get("blurb"):
        contents.append(T(it["blurb"], size="xs", color=SUB, maxLines=2, margin="xs"))
    contents.append({"type": "box", "layout": "horizontal", "margin": "xs", "contents": [
        T(meta, size="xxs", color="#B3A899", flex=1),
        T("閱讀 ›", size="xxs", color=color, align="end", flex=0)]})
    return {"type": "box", "layout": "vertical", "paddingAll": "10px", "cornerRadius": "8px",
            "backgroundColor": "#FFFFFF", "contents": contents,
            "action": {"type": "uri", "label": "open", "uri": it["link"]}}


def news(items: list[dict], day: dict, kicker: str, title: str, start_no: int, page: str) -> dict:
    c = day["color"]
    rows = [news_row(it, start_no + i, c) for i, it in enumerate(items)]
    if not rows:
        rows = [T("今日無最新相關新聞", size="sm", color=SUB, align="center")]
    return {
        "type": "bubble", "size": "mega",
        "styles": {"header": {"backgroundColor": PAPER}, "body": {"backgroundColor": PAPER}},
        "header": header(c, kicker, title, page),
        "body": {"type": "box", "layout": "vertical", "paddingAll": "12px", "paddingTop": "0px",
                 "spacing": "sm", "contents": rows},
    }


# ---------------- 組合 ----------------
def _strip_none(o):
    if isinstance(o, dict):
        return {k: _strip_none(v) for k, v in o.items() if v is not None}
    if isinstance(o, list):
        return [_strip_none(v) for v in o]
    return o


def _kb(o) -> float:
    return len(json.dumps(o, ensure_ascii=False, separators=(",", ":")).encode()) / 1024


def build_message(day, weekday, date_str, hero_url, notes, icon_url_fn, foreign, domestic, _retry=True) -> dict:
    counts = {"k": len(notes), "f": len(foreign), "d": len(domestic)}
    bubbles = [cover(day, weekday, date_str, hero_url, counts)]
    bubbles += [knowledge(k, i + 1, day, icon_url_fn(k["category"])) for i, k in enumerate(notes)]
    bubbles.append(news(foreign, day, "LOCAL NEWS", f"{'・'.join(day['countries'])}當地新聞", 1, ""))
    for p in range(0, max(len(domestic), 1), 5):
        chunk = domestic[p:p + 5]
        total = max((len(domestic) + 4) // 5, 1)
        bubbles.append(news(chunk, day, "TW NEWS", "台灣媒體報導", p + 1, f"{p // 5 + 1}/{total}"))
    msg = _strip_none({
        "type": "flex",
        "altText": f"{day['emoji']} 週{WEEK[weekday]}｜{day['label']}：今日旅遊小情報",
        "contents": {"type": "carousel", "contents": bubbles[:12]},
    })
    # LINE 上限：每張 bubble 10 KB、整則 carousel 50 KB → 超過就拿掉新聞摘要重做
    too_big = _kb(msg) > 48 or any(_kb(b) > 9.5 for b in msg["contents"]["contents"])
    if too_big and _retry:
        strip = lambda xs: [{**x, "blurb": ""} for x in xs]
        print("[flex] 超過大小上限，拿掉新聞摘要")
        return build_message(day, weekday, date_str, hero_url, notes, icon_url_fn,
                             strip(foreign), strip(domestic), _retry=False)
    return msg
