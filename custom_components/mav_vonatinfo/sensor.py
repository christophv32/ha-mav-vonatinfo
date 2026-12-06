"""Sensors for MÁV Vonatinfó."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import VonatinfoCoordinator

ATTRIBUTION = "Adatforrás: vonatinfo.mav.hu (nem hivatalos integráció)"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: VonatinfoCoordinator = entry.runtime_data
    async_add_entities(
        [NextDepartureSensor(coordinator, entry), NextDelaySensor(coordinator, entry)]
    )


class _Base(CoordinatorEntity[VonatinfoCoordinator], SensorEntity):
    """Common entity setup."""

    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION

    def __init__(self, coordinator: VonatinfoCoordinator, entry: ConfigEntry, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="MÁV (vonatinfo.mav.hu)",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _next(self) -> dict[str, Any] | None:
        deps = (self.coordinator.data or {}).get("departures") or []
        return deps[0] if deps else None


class NextDepartureSensor(_Base):
    """Expected time of the next departure; the full list is in the attributes."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:train"

    def __init__(self, coordinator: VonatinfoCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "next_departure")

    @property
    def native_value(self) -> datetime | None:
        nxt = self._next
        if not nxt:
            return None
        return datetime.fromisoformat(nxt["departure_timestamp"])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        data = self.coordinator.data or {}
        return {
            "from_station": self.coordinator.from_station,
            "to_station": self.coordinator.to_station,
            "active": data.get("active", False),
            "updated": data.get("updated"),
            "departures": data.get("departures", []),
            "news": data.get("news", []),
        }


class NextDelaySensor(_Base):
    """Delay of the next departing train, in minutes."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_icon = "mdi:clock-alert-outline"

    def __init__(self, coordinator: VonatinfoCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "next_delay")

    @property
    def native_value(self) -> int | None:
        nxt = self._next
        return nxt["delay"] if nxt else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        nxt = self._next or {}
        return {
            "train_number": nxt.get("train_number"),
            "train_type": nxt.get("train_type"),
            "departure": nxt.get("departure"),
            "departure_expected": nxt.get("departure_expected"),
        }
