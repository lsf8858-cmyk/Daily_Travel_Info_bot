"""素材來源：Google News RSS（台灣版／各國版）＋中文維基百科（小知識）。"""
from __future__ import annotations

import datetime as dt
import html
import re
import urllib.parse

import feedparser
import requests

UA = "DailyTravelInfoBot/1.0 (personal LINE bot; GitHub Actions)"
TAG_RE = re.compile(r"<[^>]+>")
TW = {"hl": "zh-TW", "gl": "TW", "ceid": "TW:zh-Hant"}


# ---------------- 新聞 ----------------
def google_news_rss(keyword: str, lookback_days: int = 7, locale: dict | None = None) -> list[dict]:
    loc = locale or TW
    q = urllib.parse.quote(f"{keyword} when:{lookback_days}d")
    url = f"https://news.google.com/rss/search?q={q}&hl={loc['hl']}&gl={loc['gl']}&ceid={loc['ceid']}"
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)

    items = []
    for e in feed.entries:
        title = html.unescape(e.get("title", "")).strip()
        source = ""
        if " - " in title:  # Google News 標題格式：「標題 - 媒體名」
            title, source = title.rsplit(" - ", 1)
        published = ""
        if e.get("published_parsed"):
            published = dt.datetime(*e.published_parsed[:6], tzinfo=dt.timezone.utc).isoformat()
        items.append({
            "title": title.strip(),
            "source": source.strip(),
            "link": e.get("link", ""),
            "published": published,
            "summary": TAG_RE.sub("", html.unescape(e.get("summary", ""))).strip(),
            "keyword": keyword,
        })
    return items


# ---------------- 維基百科 ----------------
WIKI_API = "https://zh.wikipedia.org/w/api.php"
WIKI_REST = "https://zh.wikipedia.org/api/rest_v1/page/summary/"
HEADERS_TW = {"User-Agent": UA, "Accept-Language": "zh-tw"}  # 轉成臺灣正體


def wiki_category_members(category: str, limit: int = 200) -> list[str]:
    r = requests.get(WIKI_API, headers=HEADERS_TW, timeout=20, params={
        "action": "query", "list": "categorymembers", "cmtitle": category,
        "cmtype": "page", "cmlimit": limit, "format": "json",
    })
    r.raise_for_status()
    titles = [m["title"] for m in r.json().get("query", {}).get("categorymembers", [])]
    return [t for t in titles if "列表" not in t and not t.startswith(("List", "Template"))]


def wiki_summary(title: str) -> dict | None:
    r = requests.get(WIKI_REST + urllib.parse.quote(title.replace(" ", "_")), headers=HEADERS_TW, timeout=20)
    if r.status_code != 200:
        return None
    d = r.json()
    if d.get("type") == "disambiguation":
        return None
    extract = (d.get("extract") or "").strip()
    if len(extract) < 40:  # 太短的條目略過
        return None
    return {
        "title": d.get("title", title),
        "extract": extract,
        "url": d.get("content_urls", {}).get("mobile", {}).get("page", ""),
    }
