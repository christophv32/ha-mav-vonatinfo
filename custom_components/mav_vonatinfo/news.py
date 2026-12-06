"""MÁVINFORM news feed: parsing and keyword matching.

Pure Python, no Home Assistant imports, so it can be unit tested on its own.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
import html
import re
from xml.etree.ElementTree import ParseError

from defusedxml import ElementTree as SafeET

_TAG_RE = re.compile(r"<[^>]+>")


def parse_feed(xml_text: str) -> list[dict]:
    """Return feed items as dicts: title, link, published (aware datetime or None)."""
    try:
        root = SafeET.fromstring(xml_text)
    except (ParseError, ValueError):
        return []
    items = []
    for item in root.iter("item"):
        title = html.unescape((item.findtext("title") or "").strip())
        if not title:
            continue
        description = html.unescape(_TAG_RE.sub(" ", item.findtext("description") or ""))
        published = None
        raw_date = item.findtext("pubDate")
        if raw_date:
            try:
                published = parsedate_to_datetime(raw_date.strip())
            except (TypeError, ValueError):
                published = None
        items.append(
            {
                "title": title,
                "description": re.sub(r"\s+", " ", description).strip(),
                "link": (item.findtext("link") or "").strip(),
                "published": published,
            }
        )
    return items


def default_keywords(*stations: str | None) -> list[str]:
    """Station names as keywords; Budapest termini are skipped (too generic)."""
    words = []
    for station in stations:
        if station and not station.casefold().startswith("budapest"):
            words.append(station.strip())
    return words


def split_keywords(text: str | None) -> list[str]:
    return [w.strip() for w in re.split(r"[,;\n]", text or "") if w.strip()]


def _matcher(keywords: list[str]) -> re.Pattern | None:
    words = sorted({k for k in keywords if k}, key=len, reverse=True)
    if not words:
        return None
    # word-start match only, so "Cegléd" also finds "ceglédi" and "Fót" finds "Fóton"
    return re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in words) + ")", re.IGNORECASE)


def relevant_news(
    items: list[dict], keywords: list[str], now: datetime, max_age_hours: float
) -> list[dict]:
    """Items that mention a keyword and are not older than ``max_age_hours``, newest first."""
    pattern = _matcher(keywords)
    if pattern is None:
        return []
    limit = now - timedelta(hours=max_age_hours)
    hits = []
    for item in items:
        published = item.get("published")
        if published is not None and published < limit:
            continue
        text = f"{item['title']} {item.get('description', '')}"
        match = pattern.search(text)
        if not match:
            continue
        hits.append({**item, "keyword": match.group(0)})
    hits.sort(key=lambda i: i["published"] or now, reverse=True)
    return hits
