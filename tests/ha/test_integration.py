"""Config flow + setup tests (needs pytest-homeassistant-custom-component)."""
from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er

from custom_components.mav_vonatinfo.const import CARD_URL, DOMAIN

from ..test_parser import FROM_BOARD, TO_BOARD

BOARDS = {"Budapest-Nyugati": FROM_BOARD, "Fót": TO_BOARD}


async def _fake_raw(self, station):
    if station not in BOARDS:
        return "<table></table>"
    return BOARDS[station]


USER_INPUT = {
    "from_station": "Budapest-Nyugati",
    "to_station": "Fót",
    "count": 5,
    "scan_interval": 5,
    "active_from": "00:00:00",
    "active_to": "23:59:00",
    "days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
    "news_keywords": "",
    "news_hours": 6,
}


FEED = (
    '<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel>'
    "<item><title>Vágányzár Fót és Vácrátót között</title><link>https://x/1</link>"
    "<pubDate>Mon, 07 Dec 2026 06:30:00 +0100</pubDate></item>"
    "<item><title>A ceglédi vonalon késések</title><link>https://x/2</link>"
    "<pubDate>Mon, 07 Dec 2026 06:40:00 +0100</pubDate></item>"
    "</channel></rss>"
)


async def _fake_feed(self):
    return FEED


@pytest.fixture
def mock_api():
    with patch(
        "custom_components.mav_vonatinfo.api.VonatinfoClient.async_get_raw_board",
        _fake_raw,
    ), patch(
        "custom_components.mav_vonatinfo.api.VonatinfoClient.async_get_news_feed",
        _fake_feed,
    ):
        yield


@pytest.fixture
def no_frontend():
    """The test environment has no compiled frontend; stub it out."""
    with patch("custom_components.mav_vonatinfo.add_extra_js_url") as js, patch(
        "homeassistant.components.frontend.async_setup", return_value=True
    ), patch(
        "homeassistant.components.http.HomeAssistantHTTP.async_register_static_paths"
    ):
        yield js


async def test_flow_and_sensors(hass: HomeAssistant, mock_api, no_frontend, freezer):
    freezer.move_to("2026-12-07 07:00:00+01:00")
    await hass.config.async_update(time_zone="Europe/Budapest")

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    assert result["title"] == "Budapest-Nyugati → Fót"
    await hass.async_block_till_done()

    ent_reg = er.async_get(hass)
    entities = er.async_entries_for_config_entry(ent_reg, result["result"].entry_id)
    ids = {e.translation_key: e.entity_id for e in entities}
    assert set(ids) == {"next_departure", "next_delay", "line_disruption"}

    nxt = hass.states.get(ids["next_departure"])
    assert nxt.state == "2026-12-07T06:23:00+00:00"  # 07:23 local, delayed +3
    deps = nxt.attributes["departures"]
    assert [d["train_number"] for d in deps] == ["2510"]
    assert deps[0]["arrival_expected"] == "07:43"
    assert hass.states.get(ids["next_delay"]).state == "3"

    # MÁVINFORM: only the notice that mentions Fót (Budapest termini are not keywords)
    disruption = hass.states.get(ids["line_disruption"])
    assert disruption.state == "on"
    assert disruption.attributes["title"] == "Vágányzár Fót és Vácrátót között"
    assert disruption.attributes["keywords"] == ["Fót"]
    assert [n["link"] for n in nxt.attributes["news"]] == ["https://x/1"]

    no_frontend.assert_called_once()
    assert CARD_URL in no_frontend.call_args.args[1]

    # duplicate route is rejected
    again = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    again = await hass.config_entries.flow.async_configure(again["flow_id"], USER_INPUT)
    assert again["type"] is FlowResultType.ABORT

    # options flow
    entry = result["result"]
    opt = await hass.config_entries.options.async_init(entry.entry_id)
    opt = await hass.config_entries.options.async_configure(
        opt["flow_id"],
        {
            **{k: USER_INPUT[k] for k in ("count", "scan_interval", "active_from", "active_to")},
            "days": ["mon", "tue", "wed", "thu", "fri"],
            "news_keywords": "Z50, Cegléd",
            "news_hours": 6,
        },
    )
    assert opt["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    # 2026-12-07 is a Monday, so still active with Mon–Fri
    assert hass.states.get(ids["next_departure"]).attributes["active"] is True
    titles = [n["title"] for n in hass.states.get(ids["line_disruption"]).attributes["news"]]
    assert titles == ["A ceglédi vonalon késések", "Vágányzár Fót és Vácrátót között"]


async def test_unknown_station(hass: HomeAssistant, mock_api, no_frontend):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, "from_station": "Nincsilyen"}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"from_station": "station_not_found"}
    # the typed station name is kept in the re-shown form
    fields = {str(k): k for k in result["data_schema"].schema}
    assert fields["from_station"].description["suggested_value"] == "Nincsilyen"


async def test_no_days_selected(hass: HomeAssistant, mock_api, no_frontend):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, "days": []}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"days": "no_days"}


async def test_inactive_day_makes_no_request(hass: HomeAssistant, mock_api, no_frontend, freezer):
    freezer.move_to("2026-12-12 07:00:00+01:00")  # Saturday
    await hass.config.async_update(time_zone="Europe/Budapest")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**USER_INPUT, "days": ["mon", "tue", "wed", "thu", "fri"]}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    state = hass.states.get("sensor.budapest_nyugati_fot_next_departure")
    assert state.attributes["active"] is False
    assert state.attributes["departures"] == []
