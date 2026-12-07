"""Gemeinsame Basis für die Entitäten am Hauptgerät „Flüsterpost“."""

from __future__ import annotations

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import FluesterpostCoordinator


class FluesterpostEntity(CoordinatorEntity[FluesterpostCoordinator]):
    """Entität am Hauptgerät, aktualisiert über den Coordinator."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FluesterpostCoordinator, key: str) -> None:
        """Eindeutige ID aus Config Entry und Schlüssel, Gerät = Hauptgerät."""
        super().__init__(coordinator)
        entry_id = coordinator.config_entry.entry_id
        self._attr_unique_id = f"{entry_id}_{key}"
        self._attr_device_info = dr.DeviceInfo(identifiers={(DOMAIN, entry_id)})
