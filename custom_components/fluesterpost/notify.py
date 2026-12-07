"""Notify-Entities: eine pro Empfänger (Subentry)."""

from __future__ import annotations

from homeassistant.components.notify import (
    NotifyEntity,
    NotifyEntityDescription,
    NotifyEntityFeature,
)
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import FluesterpostError
from .const import (
    CONF_RECIPIENT_TYPE,
    CONF_TARGET,
    DOMAIN,
    RECIPIENT_GROUP,
    SUBENTRY_RECIPIENT,
)
from .coordinator import FluesterpostConfigEntry, FluesterpostCoordinator
from .helpers import format_message, is_german

PARALLEL_UPDATES = 0


def _model(language: str | None, *, is_group: bool) -> str:
    """Gerätemodell in der Sprache von Home Assistant (Deutsch, sonst Englisch)."""
    if is_german(language):
        return "WhatsApp-Gruppe" if is_group else "WhatsApp-Kontakt"
    return "WhatsApp group" if is_group else "WhatsApp contact"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FluesterpostConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Für jeden Empfänger eine Notify-Entity anlegen."""
    bridge_device_id = dr.async_get_device_id_by_identifier(
        hass, (DOMAIN, entry.entry_id), config_entry_id=entry.entry_id
    )
    for subentry_id, subentry in entry.subentries.items():
        if subentry.subentry_type != SUBENTRY_RECIPIENT:
            continue
        async_add_entities(
            [FluesterpostNotifyEntity(entry, subentry, bridge_device_id, hass.config.language)],
            config_subentry_id=subentry_id,
        )


class FluesterpostNotifyEntity(CoordinatorEntity[FluesterpostCoordinator], NotifyEntity):
    """WhatsApp an einen festen Empfänger (Nummer oder Gruppe).

    Nicht verfügbar, solange die App nicht erreichbar oder WhatsApp nicht verbunden ist.
    """

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = NotifyEntityFeature.TITLE
    entity_description = NotifyEntityDescription(key="send_message")

    def __init__(
        self,
        entry: FluesterpostConfigEntry,
        subentry: ConfigSubentry,
        bridge_device_id: str | None,
        hass_language: str | None = None,
    ) -> None:
        """Entity für einen Empfänger."""
        super().__init__(entry.runtime_data.coordinator)
        self._entry = entry
        self._target: str = subentry.data[CONF_TARGET]
        self._is_group = subentry.data[CONF_RECIPIENT_TYPE] == RECIPIENT_GROUP
        self._attr_unique_id = f"{entry.entry_id}_{subentry.subentry_id}"
        self._attr_device_info = dr.DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_{subentry.subentry_id}")},
            entry_type=dr.DeviceEntryType.SERVICE,
            manufacturer="Flüsterpost",
            model=_model(hass_language, is_group=self._is_group),
            name=f"WhatsApp {subentry.title}",
            via_device_id=bridge_device_id,
        )

    @property
    def available(self) -> bool:
        """Verfügbar, wenn App erreichbar und WhatsApp verbunden ist."""
        return self.coordinator.connected

    async def async_send_message(self, message: str, title: str | None = None) -> None:
        """Nachricht senden; der Titel wird fett vorangestellt."""
        client = self._entry.runtime_data.client
        text = format_message(message, title)
        try:
            if self._is_group:
                await client.async_send_group_message(self._target, text)
            else:
                await client.async_send_message(self._target, text)
        except FluesterpostError as err:
            if err.code == "not_connected":
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="not_connected"
                ) from err
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="send_failed",
                translation_placeholders={"error": str(err)},
            ) from err
