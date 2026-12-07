"""Config flow for MÁV Vonatinfó."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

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
    CONF_DAYS,
    DEFAULT_ACTIVE_FROM,
    DEFAULT_ACTIVE_TO,
    DEFAULT_COUNT,
    DEFAULT_NEWS_HOURS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    WEEKDAYS,
    resolve_days,
)


def _options_schema(defaults: dict[str, Any]) -> dict:
    return {
        vol.Required(
            CONF_COUNT, default=defaults.get(CONF_COUNT, DEFAULT_COUNT)
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(min=1, max=10, mode=selector.NumberSelectorMode.BOX)
        ),
        vol.Required(
            CONF_SCAN_INTERVAL,
            default=max(
                MIN_SCAN_INTERVAL,
                int(defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)),
            ),
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=MIN_SCAN_INTERVAL,
                max=MAX_SCAN_INTERVAL,
                unit_of_measurement="min",
                mode=selector.NumberSelectorMode.BOX,
            )
        ),
        vol.Required(
            CONF_ACTIVE_FROM, default=defaults.get(CONF_ACTIVE_FROM, DEFAULT_ACTIVE_FROM)
        ): selector.TimeSelector(),
        vol.Required(
            CONF_ACTIVE_TO, default=defaults.get(CONF_ACTIVE_TO, DEFAULT_ACTIVE_TO)
        ): selector.TimeSelector(),
        vol.Required(CONF_DAYS, default=resolve_days(defaults)): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=WEEKDAYS,
                multiple=True,
                mode=selector.SelectSelectorMode.LIST,
                translation_key="days",
            )
        ),
        vol.Optional(
            CONF_NEWS_KEYWORDS, default=defaults.get(CONF_NEWS_KEYWORDS, "")
        ): selector.TextSelector(),
        vol.Required(
            CONF_NEWS_HOURS, default=defaults.get(CONF_NEWS_HOURS, DEFAULT_NEWS_HOURS)
        ): selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=0, max=48, unit_of_measurement="h", mode=selector.NumberSelectorMode.BOX
            )
        ),
    }


async def _validate_station(hass, station: str) -> str | None:
    """Return an error key, or None if the station board can be read."""
    client = VonatinfoClient(async_get_clientsession(hass))
    try:
        await client.async_get_board(station)
    except StationNotFound:
        return "station_not_found"
    except VonatinfoError:
        return "cannot_connect"
    return None


class VonatinfoConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            from_station = user_input[CONF_FROM].strip()
            to_station = (user_input.get(CONF_TO) or "").strip()
            user_input[CONF_FROM] = from_station
            user_input[CONF_TO] = to_station

            await self.async_set_unique_id(f"{from_station}|{to_station}".casefold())
            self._abort_if_unique_id_configured()

            if not user_input.get(CONF_DAYS):
                errors[CONF_DAYS] = "no_days"
            elif error := await _validate_station(self.hass, from_station):
                errors[CONF_FROM] = error
            elif to_station and (error := await _validate_station(self.hass, to_station)):
                errors[CONF_TO] = error

            if not errors:
                title = f"{from_station} → {to_station}" if to_station else from_station
                data = {CONF_FROM: from_station, CONF_TO: to_station}
                options = {k: v for k, v in user_input.items() if k not in data}
                return self.async_create_entry(title=title, data=data, options=options)

        schema = vol.Schema(
            {
                vol.Required(CONF_FROM): selector.TextSelector(),
                vol.Optional(CONF_TO): selector.TextSelector(),
                **_options_schema(user_input or {}),
            }
        )
        if user_input:
            # keep what the user typed when the form is shown again with an error
            schema = self.add_suggested_values_to_schema(schema, user_input)
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return VonatinfoOptionsFlow()


class VonatinfoOptionsFlow(OptionsFlow):
    """Change polling and display options."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input.get(CONF_DAYS):
                return self.async_create_entry(data=user_input)
            errors[CONF_DAYS] = "no_days"
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(_options_schema(dict(user_input or self.config_entry.options))),
            errors=errors,
        )
