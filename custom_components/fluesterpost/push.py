"""Push-Nachricht über die Home-Assistant-App, wenn WhatsApp länger nicht verbunden ist.

Eingestellt wird das auf der Seite der App Flüsterpost Bridge, verschickt wird es hier:
So kommt die Nachricht auch dann an, wenn die App selbst nicht mehr läuft.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.components.notify import (
    ATTR_MESSAGE,
    ATTR_TITLE,
    DOMAIN as NOTIFY_DOMAIN,
    SERVICE_SEND_MESSAGE as NOTIFY_SEND_MESSAGE,
)
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import PUSH_CHECK_INTERVAL, PUSH_DEFAULT_DELAY, RELINK_STATES
from .coordinator import FluesterpostConfigEntry, FluesterpostCoordinator
from .helpers import is_german

_LOGGER = logging.getLogger(__name__)

MOBILE_APP = "mobile_app"

# (Titel, Text) je Anlass, Deutsch und Englisch
_TEXTS: dict[str, dict[str, tuple[str, str]]] = {
    "de": {
        "disconnected": (
            "WhatsApp getrennt",
            "Flüsterpost ist nicht mehr mit WhatsApp verbunden. Es wird weiter versucht, "
            "die Verbindung aufzubauen.",
        ),
        "relink": (
            "WhatsApp abgemeldet",
            "Flüsterpost muss neu mit WhatsApp gekoppelt werden. Öffne in Home Assistant die "
            "Seite „Flüsterpost“ und scanne den QR-Code.",
        ),
        "unreachable": (
            "Flüsterpost nicht erreichbar",
            "Die App Flüsterpost Bridge antwortet nicht. Prüfe in Home Assistant, ob sie läuft.",
        ),
        "connected": ("WhatsApp verbunden", "Flüsterpost ist wieder mit WhatsApp verbunden. ✅"),
        "test": (
            "Flüsterpost: Test",
            "So meldet sich Flüsterpost, wenn WhatsApp nicht mehr verbunden ist. 🐸",
        ),
    },
    "en": {
        "disconnected": (
            "WhatsApp disconnected",
            "Flüsterpost is no longer connected to WhatsApp. It keeps trying to reconnect.",
        ),
        "relink": (
            "WhatsApp logged out",
            "Flüsterpost has to be linked with WhatsApp again. Open the “Flüsterpost” page in "
            "Home Assistant and scan the QR code.",
        ),
        "unreachable": (
            "Flüsterpost not reachable",
            "The Flüsterpost Bridge app does not respond. Check in Home Assistant whether it "
            "is running.",
        ),
        "connected": ("WhatsApp connected", "Flüsterpost is connected to WhatsApp again. ✅"),
        "test": (
            "Flüsterpost: Test",
            "This is how Flüsterpost lets you know when WhatsApp is disconnected. 🐸",
        ),
    },
}


@callback
def async_push_devices(hass: HomeAssistant) -> list[dict[str, str]]:
    """Handys und Tablets mit der Home-Assistant-App: ID (Entity Registry) und Name."""
    device_registry = dr.async_get(hass)
    devices = []
    for entity in er.async_get(hass).entities.values():
        if (
            entity.platform != MOBILE_APP
            or entity.domain != NOTIFY_DOMAIN
            or entity.disabled_by is not None
        ):
            continue
        device = device_registry.async_get(entity.device_id) if entity.device_id else None
        name = (device.name_by_user or device.name) if device else None
        devices.append({"id": entity.id, "name": name or entity.entity_id})
    return sorted(devices, key=lambda device: device["name"].casefold())


async def async_send_push(hass: HomeAssistant, devices: list[str], kind: str) -> dict[str, Any]:
    """Nachricht an die gewählten Geräte. Ein Fehler bei einem Gerät stoppt die anderen nicht."""
    title, message = _TEXTS["de" if is_german(hass.config.language) else "en"][kind]
    known = {device["id"]: device["name"] for device in async_push_devices(hass)}
    registry = er.async_get(hass)
    sent = 0
    failed: list[str] = []
    for device_id in devices:
        entity = registry.entities.get_entry(device_id)
        if device_id not in known or entity is None:
            _LOGGER.warning("A device selected for push notifications no longer exists")
            failed.append("?")
            continue
        try:
            await hass.services.async_call(
                NOTIFY_DOMAIN,
                NOTIFY_SEND_MESSAGE,
                {ATTR_ENTITY_ID: entity.entity_id, ATTR_TITLE: title, ATTR_MESSAGE: message},
                blocking=True,
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Push notification to %s failed: %s", entity.entity_id, err)
            failed.append(known[device_id])
        else:
            sent += 1
    return {"sent": sent, "failed": failed}


class ConnectionMonitor:
    """Beobachtet die Verbindung und meldet sich nach der eingestellten Wartezeit einmal."""

    def __init__(self, hass: HomeAssistant, entry: FluesterpostConfigEntry) -> None:
        """Überwachung für einen Config Entry."""
        self._hass = hass
        self._entry = entry
        self._coordinator: FluesterpostCoordinator = entry.runtime_data.coordinator
        self._reported = False

    @callback
    def async_start(self) -> Callable[[], None]:
        """Bei jeder Aktualisierung und regelmäßig prüfen. Rückgabe: Funktion zum Beenden."""
        remove_listener = self._coordinator.async_add_listener(self._async_check)

        @callback
        def _on_interval(_now: datetime) -> None:
            self._async_check()

        remove_timer = async_track_time_interval(self._hass, _on_interval, PUSH_CHECK_INTERVAL)

        @callback
        def _stop() -> None:
            remove_listener()
            remove_timer()

        return _stop

    @callback
    def _async_check(self) -> None:
        settings = (self._coordinator.data or {}).get("notify")
        if not isinstance(settings, dict):
            return  # Ältere Version der App
        devices = settings.get("devices") or []
        active = settings.get("enabled") is True and bool(devices)
        since = self._coordinator.outage_since

        if since is None:
            if self._reported and active and settings.get("reconnect") is True:
                self._async_send(devices, "connected")
            self._reported = False
            return

        delay = timedelta(minutes=settings.get("delay_minutes") or PUSH_DEFAULT_DELAY)
        if active and not self._reported and dt_util.utcnow() - since >= delay:
            self._reported = True
            self._async_send(devices, self._reason())

    def _reason(self) -> str:
        if not self._coordinator.last_update_success:
            return "unreachable"
        if self._coordinator.data.get("status") in RELINK_STATES:
            return "relink"
        return "disconnected"

    @callback
    def _async_send(self, devices: list[str], kind: str) -> None:
        self._entry.async_create_background_task(
            self._hass, async_send_push(self._hass, list(devices), kind), "fluesterpost_push"
        )
