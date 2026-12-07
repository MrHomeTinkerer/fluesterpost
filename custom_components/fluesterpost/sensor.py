"""Sensor: Verbindungsstatus der Bridge."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import BRIDGE_STATES
from .coordinator import FluesterpostConfigEntry, FluesterpostCoordinator
from .entity import FluesterpostEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FluesterpostConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Status-Sensor anlegen."""
    async_add_entities([FluesterpostStatusSensor(entry.runtime_data.coordinator)])


class FluesterpostStatusSensor(FluesterpostEntity, SensorEntity):
    """Status der Bridge: verbunden, wartet auf QR-Code, getrennt usw."""

    _attr_translation_key = "status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = BRIDGE_STATES
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: FluesterpostCoordinator) -> None:
        """Sensor am Hauptgerät."""
        super().__init__(coordinator, "status")

    @property
    def native_value(self) -> str | None:
        """Status laut Bridge."""
        status = self.coordinator.data.get("status")
        return status if status in BRIDGE_STATES else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Verbundene Nummer und Warteschlange."""
        data = self.coordinator.data
        return {
            "number": data.get("number"),
            "name": data.get("name"),
            "queue_length": data.get("queue_length"),
            "webhook_configured": data.get("webhook_configured"),
        }
