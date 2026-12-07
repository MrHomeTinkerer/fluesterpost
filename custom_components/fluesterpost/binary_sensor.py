"""Binärsensor „WhatsApp verbunden“."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import FluesterpostConfigEntry, FluesterpostCoordinator

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FluesterpostConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Verbindungs-Sensor anlegen."""
    async_add_entities([FluesterpostConnectedSensor(entry.runtime_data.coordinator)])


class FluesterpostConnectedSensor(CoordinatorEntity[FluesterpostCoordinator], BinarySensorEntity):
    """An = WhatsApp verbunden. Aus = abgemeldet, getrennt oder Add-on nicht erreichbar.

    Bleibt bewusst auch dann verfügbar, wenn die Bridge nicht erreichbar ist (Zustand „aus“),
    damit eine einfache Automation auf „aus“ alle Fälle abdeckt.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: FluesterpostCoordinator) -> None:
        """Sensor am Hauptgerät."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_connected"
        self._attr_device_info = dr.DeviceInfo(identifiers={(DOMAIN, entry.entry_id)})

    @property
    def available(self) -> bool:
        """Immer verfügbar (siehe Klassenbeschreibung)."""
        return True

    @property
    def is_on(self) -> bool:
        """WhatsApp verbunden und Bridge erreichbar."""
        return self.coordinator.connected
