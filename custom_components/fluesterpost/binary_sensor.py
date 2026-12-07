"""Binärsensor „WhatsApp verbunden“."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import FluesterpostConfigEntry, FluesterpostCoordinator
from .entity import FluesterpostEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FluesterpostConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Verbindungs-Sensor anlegen."""
    async_add_entities([FluesterpostConnectedSensor(entry.runtime_data.coordinator)])


class FluesterpostConnectedSensor(FluesterpostEntity, BinarySensorEntity):
    """An = WhatsApp verbunden. Aus = abgemeldet, getrennt oder App nicht erreichbar.

    Bleibt bewusst auch dann verfügbar, wenn die Bridge nicht erreichbar ist (Zustand „aus“),
    damit eine einfache Automation auf „aus“ alle Fälle abdeckt.
    """

    _attr_translation_key = "connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: FluesterpostCoordinator) -> None:
        """Sensor am Hauptgerät."""
        super().__init__(coordinator, "connected")

    @property
    def available(self) -> bool:
        """Immer verfügbar (siehe Klassenbeschreibung)."""
        return True

    @property
    def is_on(self) -> bool:
        """WhatsApp verbunden und Bridge erreichbar."""
        return self.coordinator.connected
