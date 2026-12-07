"""Status der Bridge: Abfrage alle 60 s, Sofort-Meldungen per Webhook, Reparatur-Hinweise."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import FluesterpostClient, FluesterpostError, InvalidAuth
from .const import (
    DOMAIN,
    INGRESS_PATH,
    ISSUE_BRIDGE_UNREACHABLE,
    ISSUE_DELAY,
    ISSUE_RELINK_REQUIRED,
    SCAN_INTERVAL,
)

# Zustände, in denen WhatsApp neu gekoppelt werden muss
RELINK_STATES = ("qr", "logged_out")

_LOGGER = logging.getLogger(__name__)


@dataclass
class FluesterpostData:
    """Laufzeitdaten eines Config Entries."""

    client: FluesterpostClient
    coordinator: FluesterpostCoordinator
    webhook_url: str


type FluesterpostConfigEntry = ConfigEntry[FluesterpostData]


class FluesterpostCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Status der Bridge: alle 60 Sekunden abgefragt und bei Änderungen sofort gemeldet."""

    config_entry: FluesterpostConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: FluesterpostConfigEntry,
        client: FluesterpostClient,
        webhook_url: str,
    ) -> None:
        """Coordinator anlegen."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        self.webhook_url = webhook_url
        self._relink_since: datetime | None = None
        self._unreachable_since: datetime | None = None

    @property
    def connected(self) -> bool:
        """WhatsApp verbunden und Bridge erreichbar."""
        return bool(self.last_update_success and (self.data or {}).get("connected"))

    @callback
    def async_handle_status_push(self, data: dict[str, Any]) -> None:
        """Statusänderung, die die Bridge per Webhook geschickt hat."""
        self.async_set_updated_data({**(self.data or {}), **data})

    @callback
    def async_start_issue_tracking(self) -> Callable[[], None]:
        """Reparatur-Meldungen bei jeder Aktualisierung und zusätzlich jede Minute prüfen.

        Der Timer ist nötig, weil der Coordinator bei mehreren Fehlschlägen hintereinander
        seine Listener nur beim ersten benachrichtigt (update_coordinator.py, _async_refresh).
        """
        remove_listener = self.async_add_listener(self._async_check_issues)

        @callback
        def _on_interval(_now: datetime) -> None:
            self._async_check_issues()

        remove_timer = async_track_time_interval(self.hass, _on_interval, SCAN_INTERVAL)

        @callback
        def _stop() -> None:
            remove_listener()
            remove_timer()
            for issue_id in (ISSUE_RELINK_REQUIRED, ISSUE_BRIDGE_UNREACHABLE):
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)

        return _stop

    @callback
    def _async_check_issues(self) -> None:
        """Meldung anlegen, wenn ein Problem länger als ISSUE_DELAY besteht, sonst löschen."""
        now = dt_util.utcnow()
        reachable = self.last_update_success
        status = (self.data or {}).get("status") if reachable else None

        self._unreachable_since = None if reachable else (self._unreachable_since or now)
        needs_relink = status in RELINK_STATES
        self._relink_since = (self._relink_since or now) if needs_relink else None

        self._async_set_issue(ISSUE_BRIDGE_UNREACHABLE, self._unreachable_since, now)
        self._async_set_issue(ISSUE_RELINK_REQUIRED, self._relink_since, now)

    @callback
    def _async_set_issue(self, issue_id: str, since: datetime | None, now: datetime) -> None:
        if since is not None and now - since >= ISSUE_DELAY:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key=issue_id,
                learn_more_url=INGRESS_PATH,
            )
        elif since is None:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            status = await self.client.async_get_status()
        except InvalidAuth as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="invalid_auth"
            ) from err
        except FluesterpostError as err:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="update_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        # Bridge wurde z. B. neu installiert und kennt den Webhook nicht mehr
        if not status.get("webhook_configured"):
            try:
                await self.client.async_set_webhook(self.webhook_url)
                status["webhook_configured"] = True
                _LOGGER.info("Webhook-URL erneut an die Bridge übergeben")
            except FluesterpostError as err:
                _LOGGER.warning("Webhook-URL konnte nicht gesetzt werden: %s", err)
        return status
