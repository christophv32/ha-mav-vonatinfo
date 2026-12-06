"""Unit tests for MÁVINFORM feed parsing and matching."""
from datetime import datetime, timedelta, timezone
import importlib.util
from pathlib import Path
import sys

_spec = importlib.util.spec_from_file_location(
    "mav_vonatinfo_news",
    Path(__file__).parents[1] / "custom_components" / "mav_vonatinfo" / "news.py",
)
news = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = news
_spec.loader.exec_module(news)

TZ = timezone(timedelta(hours=1))
NOW = datetime(2026, 12, 7, 16, 0, tzinfo=TZ)


def _item(title, when, link="https://www.mavcsoport.hu/mavinform/1"):
    return (
        f"<item><title>{title}</title><link>{link}</link><description></description>"
        f"<pubDate>{when}</pubDate><guid>{link}</guid></item>"
    )


FEED = (
    '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>MÁVINFORM</title>'
    + _item("Z50: délutáni járatkimaradás", "Mon, 07 Dec 2026 15:48:06 +0100", "https://x/1")
    + _item("A ceglédi vonalon helyreállhat a menetrend", "Mon, 07 Dec 2026 15:31:03 +0100", "https://x/2")
    + _item("Nőtt egy győri S10-es vonat menetideje", "Mon, 07 Dec 2026 12:55:32 +0100", "https://x/3")
    + _item("Vágányzár Fót és Vácrátót között", "Sun, 06 Dec 2026 07:00:00 +0100", "https://x/4")
    + _item("Késik a Nyugatiból induló vonat", "Mon, 07 Dec 2026 15:00:00 +0100", "https://x/5")
    + _item("Pótlóbusz &amp; menetrend", "not a date", "https://x/6")
    + "</channel></rss>"
)


def test_parse_feed():
    items = news.parse_feed(FEED)
    assert len(items) == 6
    assert items[0]["title"] == "Z50: délutáni járatkimaradás"
    assert items[0]["published"] == datetime(2026, 12, 7, 15, 48, 6, tzinfo=TZ)
    assert items[5]["title"] == "Pótlóbusz & menetrend" and items[5]["published"] is None


def test_bad_feed_is_empty():
    assert news.parse_feed("<html>nope") == []


def test_default_keywords_skip_budapest():
    assert news.default_keywords("Budapest-Nyugati", "Cegléd") == ["Cegléd"]
    assert news.default_keywords("Fót", None) == ["Fót"]


def test_matching_suffix_forms_and_line_codes():
    items = news.parse_feed(FEED)
    hits = news.relevant_news(items, ["Cegléd", "Z50"], NOW, max_age_hours=6)
    assert [h["link"] for h in hits] == ["https://x/1", "https://x/2"]
    assert hits[1]["keyword"].lower() == "cegléd"


def test_age_filter_and_word_start():
    items = news.parse_feed(FEED)
    assert news.relevant_news(items, ["Fót"], NOW, max_age_hours=6) == []
    assert [h["link"] for h in news.relevant_news(items, ["Fót"], NOW, max_age_hours=48)] == ["https://x/4"]
    # "Vác" must not match inside another word, only at a word start ("Vácrátót" is fine, "Avác" is not)
    assert news.relevant_news(items, ["rátót"], NOW, max_age_hours=48) == []


def test_split_keywords():
    assert news.split_keywords(" S70, Z70 ;Göd\n") == ["S70", "Z70", "Göd"]
    assert news.split_keywords(None) == []
