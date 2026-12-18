"""組 LINE Flex Message：1 則 carousel ＝ 封面 + 每日內容卡（只算 1 則訊息）。"""
from __future__ import annotations

THEME_COLOR = {
    0: "#E85D75", 1: "#8E6CCF", 2: "#F2A541", 3: "#2BA84A",
    4: "#3A86FF", 5: "#D7263D", 6: "#5C6B73",
}


def _text(text, **kw):
    return {"type": "text", "text": text or " ", "wrap": True, **kw}


def cover_bubble(day_cfg: dict, weekday: int, date_str: str, image_url: str | None) -> dict:
    color = THEME_COLOR[weekday]
    bubble = {
        "type": "bubble",
        "size": "kilo",
        "body": {
            "type": "box", "layout": "vertical", "spacing": "md",
            "backgroundColor": color,
            "contents": [
                _text(f"{day_cfg['emoji']} 每日旅遊小情報", size="sm", color="#FFFFFFCC"),
                _text(day_cfg["label"], size="xl", weight="bold", color="#FFFFFF"),
                _text("今日主打：" + "／".join(day_cfg["themes"]), size="sm", color="#FFFFFF"),
                _text(date_str, size="xs", color="#FFFFFFAA"),
                _text("👉 往左滑看今天的內容", size="xs", color="#FFFFFF", margin="lg"),
            ],
        },
    }
    if image_url:
        bubble["hero"] = {
            "type": "image", "url": image_url, "size": "full",
            "aspectRatio": "1:1", "aspectMode": "cover",
        }
    return bubble


def news_bubble(item: dict, weekday: int) -> dict:
    color = THEME_COLOR[weekday]
    headline = item.get("headline") or item["title"]
    blurb = item.get("blurb") or ""
    tag = item.get("tag", "")
    footer_src = item.get("source", "")
    contents = [
        {"type": "box", "layout": "baseline", "contents": [
            _text(f"#{tag}" if tag else "#旅遊情報", size="xs", color=color, weight="bold"),
        ]},
        _text(headline, size="md", weight="bold", maxLines=3),
    ]
    if blurb:
        contents.append(_text(blurb, size="sm", color="#555555", maxLines=4))
    contents.append(_text(footer_src, size="xxs", color="#999999"))
    return {
        "type": "bubble", "size": "kilo",
        "body": {"type": "box", "layout": "vertical", "spacing": "sm", "contents": contents},
        "footer": {"type": "box", "layout": "vertical", "contents": [{
            "type": "button", "style": "primary", "height": "sm", "color": color,
            "action": {"type": "uri", "label": "看原文", "uri": item["link"]},
        }]},
    }


def trivia_bubble(t: dict, weekday: int) -> dict:
    color = THEME_COLOR[weekday]
    bubble = {
        "type": "bubble", "size": "kilo",
        "body": {"type": "box", "layout": "vertical", "spacing": "sm", "contents": [
            _text(f"#冷知識｜{t.get('country', '')}", size="xs", color=color, weight="bold"),
            _text(t["title"], size="md", weight="bold"),
            _text(t["body"], size="sm", color="#555555"),
        ]},
    }
    if t.get("source", "").startswith("http"):
        bubble["footer"] = {"type": "box", "layout": "vertical", "contents": [{
            "type": "button", "style": "link", "height": "sm",
            "action": {"type": "uri", "label": "資料來源", "uri": t["source"]},
        }]}
    return bubble


def empty_bubble() -> dict:
    return {
        "type": "bubble", "size": "kilo",
        "body": {"type": "box", "layout": "vertical", "contents": [
            _text("今天沒有抓到新的旅遊情報 🙈", size="md", weight="bold"),
            _text("明天再來看看吧！", size="sm", color="#888888"),
        ]},
    }


def build_message(day_cfg, weekday, date_str, image_url, items, trivia) -> dict:
    bubbles = [cover_bubble(day_cfg, weekday, date_str, image_url)]
    bubbles += [trivia_bubble(t, weekday) for t in trivia]
    bubbles += [news_bubble(it, weekday) for it in items]
    if len(bubbles) == 1:
        bubbles.append(empty_bubble())
    return {
        "type": "flex",
        "altText": f"{day_cfg['emoji']} {day_cfg['label']}：今日旅遊小情報",
        "contents": {"type": "carousel", "contents": bubbles[:12]},  # carousel 上限 12 張
    }
