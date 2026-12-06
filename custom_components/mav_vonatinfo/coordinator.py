"""Data update coordinator for MÁV Vonatinfó."""
from __future__ import annotations

from datetime import datetime, time, timedelta
import logging
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import StationNotFound, VonatinfoClient, VonatinfoError
from .const import (
    CONF_ACTIVE_FROM,
    CONF_ACTIVE_TO,
    CONF_COUNT,
    CONF_FROM,
    CONF_NEWS_HOURS,
    CONF_NEWS_KEYWORDS,
    CONF_SCAN_INTERVAL,
    CONF_TO,
    CONF_WORKDAYS_ONLY,
    DEFAULT_ACTIVE_FROM,
    DEFAULT_ACTIVE_TO,
    DEFAULT_COUNT,
    DEFAULT_NEWS_HOURS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_SCAN_INTERVAL,
    NEWS_REFRESH_MINUTES,
    TIMEZONE,
)
from .news import default_keywords, parse_feed, relevant_news, split_keywords
from .parser import build_departures, parse_board_date

_LOGGER = logging.getLogger(__name__)
_TZ = ZoneInfo(TIMEZONE)


def _parse_time(value: str | None, fallback: str) -> time:
    try:
        return time.fromisoformat(value or fallback)
    except ValueError:
        return time.fromisoformat(fallback)


class VonatinfoCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls the station board(s) only inside the configured time window."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        options = {**entry.data, **entry.options}
        self.from_station: str = options[CONF_FROM]
        self.to_station: str | None = options.get(CONF_TO) or None
        self.count: int = int(options.get(CONF_COUNT, DEFAULT_COUNT))
        self.active_from = _parse_time(options.get(CONF_ACTIVE_FROM), DEFAULT_ACTIVE_FROM)
        self.active_to = _parse_time(options.get(CONF_ACTIVE_TO), DEFAULT_ACTIVE_TO)
        self.workdays_only: bool = bool(options.get(CONF_WORKDAYS_ONLY, False))
        self.client = VonatinfoClient(async_get_clientsession(hass))
        self.news_keywords: list[str] = default_keywords(
            self.from_station, self.to_station
        ) + split_keywords(options.get(CONF_NEWS_KEYWORDS))
        self.news_hours = float(options.get(CONF_NEWS_HOURS, DEFAULT_NEWS_HOURS))
        self._feed_items: list[dict] = []
        self._feed_fetched: datetime | None = None

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {self.from_station}",
            update_interval=timedelta(
                minutes=max(
                    MIN_SCAN_INTERVAL,
                    int(options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
                )
            ),
        )

    def is_active(self, now: datetime) -> bool:
        if self.workdays_only and now.weekday() >= 5:
            return False
        current = now.time()
        if self.active_from <= self.active_to:
            return self.active_from <= current <= self.active_to
        return current >= self.active_from or current <= self.active_to  # over midnight

    async def _async_refresh_news(self, now: datetime) -> list[dict]:
        """Relevant MÁVINFORM notices; the feed is re-read at most every few minutes."""
        if not self.news_keywords or self.news_hours <= 0:
            return []
        stale = self._feed_fetched is None or now - self._feed_fetched >= timedelta(
            minutes=NEWS_REFRESH_MINUTES
        )
        if stale:
            try:
                self._feed_items = parse_feed(await self.client.async_get_news_feed())
                self._feed_fetched = now
            except VonatinfoError as err:
                _LOGGER.warning("MÁVINFORM feed unavailable: %s", err)
        hits = relevant_news(self._feed_items, self.news_keywords, now, self.news_hours)
        return [
            {
                "title": h["title"],
                "link": h["link"],
                "published": h["published"].isoformat() if h["published"] else None,
                "keyword": h["keyword"],
            }
            for h in hits[:5]
        ]

    async def _async_update_data(self) -> dict[str, Any]:
        now = datetime.now(_TZ)
        if not self.is_active(now):
            return {
                "active": False,
                "departures": [],
                "news": [],
                "updated": None,
                "board_date": None,
            }

        try:
            raw, from_board = await self.client.async_get_board(self.from_station)
            to_board = None
            if self.to_station:
                _, to_board = await self.client.async_get_board(self.to_station)
        except StationNotFound as err:
            raise UpdateFailed(f"Station board is empty: {err}") from err
        except VonatinfoError as err:
            raise UpdateFailed(str(err)) from err

        departures = build_departures(
            from_board,
            to_board,
            now_minutes=now.hour * 60 + now.minute,
            limit=self.count,
        )
        board_date = parse_board_date(raw) or now.date()
        for dep in departures:
            hour, minute = (int(x) for x in dep["departure_expected"].split(":"))
            dep["departure_timestamp"] = datetime.combine(
                board_date, time(hour, minute), tzinfo=_TZ
            ).isoformat()

        return {
            "active": True,
            "departures": departures,
            "news": await self._async_refresh_news(now),
            "updated": now.isoformat(timespec="minutes"),
            "board_date": board_date.isoformat(),
        }
