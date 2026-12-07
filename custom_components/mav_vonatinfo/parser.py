"""Parser for the station board HTML returned by vonatinfo.mav.hu.

Pure Python, no Home Assistant imports, so it can be unit tested on its own.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import date
import html
import re

_ROW_RE = re.compile(r'<tr[^>]*valign="top"[^>]*>([\s\S]*?)</tr>', re.IGNORECASE)
_CELL_RE = re.compile(r"<td[^>]*>([\s\S]*?)</td>", re.IGNORECASE)
_TIME_RE = re.compile(r"\b(\d{1,2}):(\d{2})\b")
_TRAIN_NO_RE = re.compile(r"<a[^>]*>\s*([^<]+?)\s*</a>", re.IGNORECASE)
_DATE_RE = re.compile(r"(\d{4})\.(\d{2})\.(\d{2})\.")
_ROUTE_RE = re.compile(
    r"(?:(\d{1,2}:\d{2})\s+(.+?))?\s*--\s*(?:(.+?)\s+(\d{1,2}:\d{2}))?\s*$"
)
_TAG_RE = re.compile(r"<[^>]+>")
_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)


@dataclass
class BoardEntry:
    """One train on a station board."""

    train_number: str
    train_type: str
    arrival: str | None
    arrival_expected: str | None
    departure: str | None
    departure_expected: str | None
    platform: str | None
    origin: str | None
    origin_time: str | None
    destination: str | None
    destination_time: str | None

    def as_dict(self) -> dict:
        return asdict(self)


_BREAK = " "


def _text(fragment: str) -> str:
    """Strip tags; only <br> becomes a line break, raw newlines are whitespace."""
    fragment = _BR_RE.sub(_BREAK, fragment)
    fragment = _TAG_RE.sub(" ", fragment)
    fragment = html.unescape(fragment)
    fragment = re.sub(r"\s+", " ", fragment.replace(_BREAK, "\0"))
    return "\n".join(part.strip() for part in fragment.split("\0")).strip()


def _times(cell: str) -> tuple[str | None, str | None]:
    """Return (scheduled, expected) from a time cell.

    The cell looks like ``07:00<br><span style="color:red">07:03</span>``;
    the second time is only present when the train runs late or early.
    """
    found = [f"{int(h):02d}:{m}" for h, m in _TIME_RE.findall(cell)]
    if not found:
        return None, None
    scheduled = found[0]
    expected = found[1] if len(found) > 1 else scheduled
    return scheduled, expected


def to_minutes(hhmm: str) -> int:
    hour, minute = hhmm.split(":")
    return int(hour) * 60 + int(minute)


def delay_minutes(scheduled: str | None, expected: str | None) -> int:
    """Delay in minutes, handling the midnight wrap (23:58 -> 00:03 = 5)."""
    if not scheduled or not expected:
        return 0
    diff = to_minutes(expected) - to_minutes(scheduled)
    if diff < -720:
        diff += 1440
    elif diff > 720:
        diff -= 1440
    return diff


def parse_board_date(board_html: str) -> date | None:
    match = _DATE_RE.search(board_html)
    if not match:
        return None
    year, month, day = (int(x) for x in match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_board(board_html: str) -> list[BoardEntry]:
    """Parse every train row of a station board."""
    entries: list[BoardEntry] = []
    for row in _ROW_RE.findall(board_html):
        cells = _CELL_RE.findall(row)
        # Stations: arrival | departure | platform | train.
        # Halts (megállóhely, e.g. Ivacs) have no platform column: arrival | departure | train.
        if len(cells) < 3:
            continue
        arr, arr_exp = _times(cells[0])
        dep, dep_exp = _times(cells[1])
        platform = _text(cells[2]) or None if len(cells) >= 4 else None

        info = cells[-1]
        number_match = _TRAIN_NO_RE.search(info)
        train_number = _text(number_match.group(1)) if number_match else ""
        info_lines = [line.strip() for line in _text(info).split("\n") if line.strip()]
        first_line = info_lines[0] if info_lines else ""
        train_type = first_line[len(train_number):].strip() if first_line.startswith(train_number) else first_line

        origin = origin_time = destination = destination_time = None
        if len(info_lines) > 1:
            route = _ROUTE_RE.search(info_lines[-1])
            if route:
                origin_time, origin, destination, destination_time = route.groups()
                origin = origin.strip() if origin else None
                destination = destination.strip() if destination else None

        if not train_number:
            continue
        entries.append(
            BoardEntry(
                train_number=train_number,
                train_type=train_type,
                arrival=arr,
                arrival_expected=arr_exp,
                departure=dep,
                departure_expected=dep_exp,
                platform=platform,
                origin=origin,
                origin_time=origin_time,
                destination=destination,
                destination_time=destination_time,
            )
        )
    return entries


def build_departures(
    from_board: list[BoardEntry],
    to_board: list[BoardEntry] | None,
    now_minutes: int,
    limit: int,
    grace_minutes: int = 1,
) -> list[dict]:
    """Upcoming departures from the first board.

    If ``to_board`` is given, only trains that also stop there later are kept,
    and their (expected) arrival there is added.
    """
    to_index: dict[str, BoardEntry] = {}
    if to_board is not None:
        for entry in to_board:
            to_index.setdefault(entry.train_number, entry)

    result: list[dict] = []
    for entry in from_board:
        if not entry.departure:
            continue  # terminates here, no departure
        expected = entry.departure_expected or entry.departure
        if to_minutes(expected) < now_minutes - grace_minutes:
            continue

        arrival = arrival_expected = None
        if to_board is not None:
            target = to_index.get(entry.train_number)
            if target is None or not (target.arrival or target.departure):
                continue
            arrival = target.arrival or target.departure
            arrival_expected = target.arrival_expected or target.departure_expected or arrival
            if to_minutes(arrival) <= to_minutes(entry.departure):
                continue  # runs the other way

        result.append(
            {
                "train_number": entry.train_number,
                "train_type": entry.train_type,
                "departure": entry.departure,
                "departure_expected": expected,
                "delay": delay_minutes(entry.departure, expected),
                "platform": entry.platform,
                "destination": entry.destination,
                "arrival": arrival,
                "arrival_expected": arrival_expected,
            }
        )

    result.sort(key=lambda d: to_minutes(d["departure_expected"]))
    return result[:limit]
