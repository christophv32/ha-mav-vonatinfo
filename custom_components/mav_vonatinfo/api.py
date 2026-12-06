"""Minimal async client for the public vonatinfo.mav.hu station board."""
from __future__ import annotations

import asyncio
import logging

import aiohttp

from .const import API_URL, MAVINFORM_URL, USER_AGENT
from .parser import BoardEntry, parse_board

_LOGGER = logging.getLogger(__name__)


class VonatinfoError(Exception):
    """Request to vonatinfo failed."""


class StationNotFound(VonatinfoError):
    """The station board came back empty."""


class VonatinfoClient:
    """Fetches and parses station boards."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session

    async def async_get_raw_board(self, station: str) -> str:
        payload = {"a": "STATION", "jo": {"a": station, "language": "1"}}
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "Referer": "https://vonatinfo.mav.hu/",
            "User-Agent": USER_AGENT,
        }
        try:
            async with asyncio.timeout(30):
                resp = await self._session.post(API_URL, json=payload, headers=headers)
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise VonatinfoError(f"Request failed for {station}: {err}") from err

        result = (data or {}).get("d", {}).get("result")
        if not isinstance(result, str):
            raise VonatinfoError(f"Unexpected response for {station}")
        return result

    async def async_get_board(self, station: str) -> tuple[str, list[BoardEntry]]:
        raw = await self.async_get_raw_board(station)
        entries = parse_board(raw)
        if not entries:
            raise StationNotFound(station)
        return raw, entries

    async def async_get_news_feed(self) -> str:
        """Raw MÁVINFORM RSS (the latest ~10 notices)."""
        try:
            async with asyncio.timeout(30):
                resp = await self._session.get(
                    MAVINFORM_URL, headers={"User-Agent": USER_AGENT}
                )
                resp.raise_for_status()
                return await resp.text()
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise VonatinfoError(f"MÁVINFORM request failed: {err}") from err
