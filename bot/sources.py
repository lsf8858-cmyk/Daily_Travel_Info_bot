"""抓取素材：Google News RSS（繁中／台灣版）。"""
from __future__ import annotations

import datetime as dt
import html
import re
import urllib.parse

import feedparser
import requests

UA = "Mozilla/5.0 (DailyTravelInfoBot)"
TAG_RE = re.compile(r"<[^>]+>")


def google_news_rss(keyword: str, lookback_days: int = 7) -> list[dict]:
    q = urllib.parse.quote(f"{keyword} when:{lookback_days}d")
    url = f"https://news.google.com/rss/search?q={q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=20)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)

    items = []
    for e in feed.entries:
        title = html.unescape(e.get("title", "")).strip()
        source = ""
        if " - " in title:  # Google News 標題格式：「標題 - 媒體名」
            title, source = title.rsplit(" - ", 1)
        published = None
        if e.get("published_parsed"):
            published = dt.datetime(*e.published_parsed[:6], tzinfo=dt.timezone.utc)
        summary = TAG_RE.sub("", html.unescape(e.get("summary", ""))).strip()
        items.append({
            "title": title.strip(),
            "source": source.strip() or (e.get("source", {}) or {}).get("title", ""),
            "link": e.get("link", ""),
            "published": published.isoformat() if published else "",
            "summary": summary,
            "keyword": keyword,
        })
    return items
