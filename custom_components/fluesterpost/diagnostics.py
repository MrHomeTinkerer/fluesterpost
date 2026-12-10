"""Diagnose-Download: hilft bei der Fehlersuche, ohne private Daten preiszugeben."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_API_KEY
from homeassistant.core import HomeAssistant

from .const import CONF_ALLOWED_SENDERS, CONF_TARGET, CONF_WEBHOOK_ID
from .coordinator import FluesterpostConfigEntry

# Alles, was eine Person, ein Konto oder einen Zugang verrät
TO_REDACT = {
    CONF_API_KEY,
    CONF_WEBHOOK_ID,
    CONF_ALLOWED_SENDERS,
    CONF_TARGET,
    "devices",
    "number",
    "name",
    "jid",
    "webhook_url",
    "title",
    "unique_id",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: FluesterpostConfigEntry
) -> dict[str, Any]:
    """Zustand der Integration mit unkenntlich gemachten persönlichen Daten."""
    runtime = entry.runtime_data
    coordinator = runtime.coordinator
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": {
                # Nur die Anzahl, nie die Nummern selbst
                "allowed_senders_count": len(entry.options.get(CONF_ALLOWED_SENDERS, [])),
            },
            "recipients": [
                {
                    "type": sub.data.get("recipient_type"),
                    "subentry_type": sub.subentry_type,
                }
                for sub in entry.subentries.values()
            ],
        },
        "bridge": {
            "last_update_success": coordinator.last_update_success,
            "connected": coordinator.connected,
            "status": async_redact_data(dict(coordinator.data or {}), TO_REDACT),
            "webhook_url": "**REDACTED**",
        },
    }
