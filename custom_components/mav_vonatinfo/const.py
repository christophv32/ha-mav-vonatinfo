"""Constants for the MÁV Vonatinfó integration."""
from __future__ import annotations

DOMAIN = "mav_vonatinfo"
VERSION = "0.2.0"

API_URL = "https://vonatinfo.mav.hu/map.aspx/getData"
USER_AGENT = f"Mozilla/5.0 (compatible; HomeAssistant-mav_vonatinfo/{VERSION})"
TIMEZONE = "Europe/Budapest"

CONF_FROM = "from_station"
CONF_TO = "to_station"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_ACTIVE_FROM = "active_from"
CONF_ACTIVE_TO = "active_to"
CONF_COUNT = "count"
CONF_WORKDAYS_ONLY = "workdays_only"

DEFAULT_SCAN_INTERVAL = 5  # minutes
MIN_SCAN_INTERVAL = 2
MAX_SCAN_INTERVAL = 60
DEFAULT_ACTIVE_FROM = "05:00:00"
DEFAULT_ACTIVE_TO = "23:00:00"
DEFAULT_COUNT = 5

CARD_URL = f"/{DOMAIN}/mav-vonatinfo-card.js"

MAVINFORM_URL = "https://www.mavcsoport.hu/mavinform/rss.xml"
CONF_NEWS_KEYWORDS = "news_keywords"
CONF_NEWS_HOURS = "news_hours"
DEFAULT_NEWS_HOURS = 6
NEWS_REFRESH_MINUTES = 10
