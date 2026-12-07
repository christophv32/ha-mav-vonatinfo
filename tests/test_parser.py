"""Unit tests for the station board parser (run: python -m pytest tests)."""
import importlib.util
from pathlib import Path
import sys

_spec = importlib.util.spec_from_file_location(
    "mav_vonatinfo_parser",
    Path(__file__).parents[1] / "custom_components" / "mav_vonatinfo" / "parser.py",
)
parser = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = parser
_spec.loader.exec_module(parser)


def _row(arr, dep, platform, number, kind, route):
    return f"""
    <tr valign="top" onmouseover="this.className='row_highlight';" class="row_odd">
      <td>{arr}</td>
      <td>{dep}</td>
      <td style="color:blue; text-align:center;">{platform}</td>
      <td style="&#xA; color:#000000"><a onclick="map.getData('TRAIN', {{ v: '1' }} );">{number}</a> {kind} <br>{route}</td>
    </tr>
    <tr id="tr1" style="display:none;" class="row_odd"><td colspan="4">részletek</td></tr>"""


HEADER = """<table class="af"><tr><th colspan="4" class="title">Teszt<br><font>
  2026.12.07.
</font></th></tr><tr><th>Érk.</th><th>Ind.</th></tr>"""

FROM_BOARD = HEADER + "".join(
    [
        # delayed, through train
        _row('07:19<br><span style="color:red">07:22</span>', '07:20<br><span style="color:red">07:23</span>',
             "2", "2510", "személy", "07:00 Budapest-Nyugati -- Szob 08:15"),
        # on time, starts here (no arrival)
        _row("", "07:50", "1", "2620", "zónázó", "-- Szolnok 09:25"),
        # terminates here (no departure) -> must be skipped
        _row("07:55", "", "3", "2539", "személy", "06:35 Szob --"),
        # long-distance, named train
        _row("", '08:10<br><span style="color:red">08:16</span>', "12", "712", "NAPFÉNY IC", "-- Szeged 10:16"),
        # already gone
        _row("06:00", "06:01", "2", "2400", "személy", "05:30 Budapest-Nyugati -- Szob 06:55"),
        # real-world formatting: raw newlines between number and type
        _row("", "09:30", "8", "6019</a>\r\n         \r\n        CÍVIS \r\n         <a>", "",
             "-- Debrecen 12:32"),
    ]
) + "</table>"

TO_BOARD = HEADER + "".join(
    [
        _row('07:40<br><span style="color:red">07:43</span>', "07:41", "1", "2510", "személy",
             "07:00 Budapest-Nyugati -- Szob 08:15"),
        # same train number but earlier than at the origin -> other direction, skipped
        _row("07:10", "07:11", "1", "2620", "zónázó", "-- Szolnok 09:25"),
    ]
) + "</table>"


def test_parse_rows():
    rows = parser.parse_board(FROM_BOARD)
    assert [r.train_number for r in rows] == ["2510", "2620", "2539", "712", "2400", "6019"]
    assert rows[5].train_type == "CÍVIS" and rows[5].destination == "Debrecen"
    first = rows[0]
    assert (first.departure, first.departure_expected) == ("07:20", "07:23")
    assert first.platform == "2"
    assert first.train_type == "személy"
    assert (first.origin, first.destination) == ("Budapest-Nyugati", "Szob")
    starts_here = rows[1]
    assert starts_here.arrival is None and starts_here.origin is None
    assert starts_here.destination == "Szolnok"
    assert rows[3].train_type == "NAPFÉNY IC"
    assert rows[2].departure is None and rows[2].destination is None


def test_board_date():
    assert str(parser.parse_board_date(FROM_BOARD)) == "2026-12-07"


def test_departures_without_destination():
    rows = parser.parse_board(FROM_BOARD)
    deps = parser.build_departures(rows, None, now_minutes=7 * 60 + 15, limit=10)
    assert [d["train_number"] for d in deps] == ["2510", "2620", "712", "6019"]
    assert [d["delay"] for d in deps] == [3, 0, 6, 0]


def test_departures_with_destination():
    deps = parser.build_departures(
        parser.parse_board(FROM_BOARD), parser.parse_board(TO_BOARD), now_minutes=7 * 60, limit=10
    )
    assert [d["train_number"] for d in deps] == ["2510"]
    assert deps[0]["arrival"] == "07:40" and deps[0]["arrival_expected"] == "07:43"


def test_limit_and_midnight_delay():
    rows = parser.parse_board(FROM_BOARD)
    assert len(parser.build_departures(rows, None, now_minutes=0, limit=2)) == 2
    assert parser.delay_minutes("23:58", "00:03") == 5
    assert parser.delay_minutes("00:02", "23:59") == -3


HALT_BOARD = HEADER + """
    <tr valign="top" class="row_odd" >
      <td>00:54<br><span style="color:red">00:55</span></td>
      <td>00:55<br><span style="color:red">00:56</span></td>
      <td style="&#xA; color:#000000"><a >2510</a> személy <br>00:15 Budapest-Nyugati -- Szob 01:30</td>
    </tr>
    <tr valign="top" class="row_even" >
      <td>07:50</td>
      <td>07:51</td>
      <td style="&#xA; color:#000000"><a >2537</a>
         gyorsított <br>06:57 Szob -- Budapest-Nyugati 08:25</td>
    </tr>
</table>"""


def test_halt_without_platform_column():
    """Halts (megállóhely, e.g. Ivacs) have only 3 columns: no platform."""
    rows = parser.parse_board(HALT_BOARD)
    assert [r.train_number for r in rows] == ["2510", "2537"]
    assert rows[0].platform is None
    assert (rows[0].departure, rows[0].departure_expected) == ("00:55", "00:56")
    assert rows[1].train_type == "gyorsított" and rows[1].destination == "Budapest-Nyugati"
    deps = parser.build_departures(rows, None, now_minutes=7 * 60, limit=5)
    assert [d["train_number"] for d in deps] == ["2537"] and deps[0]["platform"] is None
