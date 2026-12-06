"""MÁVINFORM disruption binary sensor."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import VonatinfoCoordinator

ATTRIBUTION = "Adatforrás: MÁVINFORM (nem hivatalos integráció)"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([LineDisruptionSensor(entry.runtime_data, entry)])


class LineDisruptionSensor(CoordinatorEntity[VonatinfoCoordinator], BinarySensorEntity):
    """On while a recent MÁVINFORM notice mentions one of the route's keywords."""

    _attr_has_entity_name = True
    _attr_translation_key = "line_disruption"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_attribution = ATTRIBUTION
    _attr_icon = "mdi:train-variant"

    def __init__(self, coordinator: VonatinfoCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_line_disruption"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="MÁV (vonatinfo.mav.hu)",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _news(self) -> list[dict[str, Any]]:
        return (self.coordinator.data or {}).get("news") or []

    @property
    def is_on(self) -> bool:
        return bool(self._news)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        latest = self._news[0] if self._news else {}
        return {
            "title": latest.get("title"),
            "link": latest.get("link"),
            "published": latest.get("published"),
            "keywords": self.coordinator.news_keywords,
            "news": self._news,
        }
