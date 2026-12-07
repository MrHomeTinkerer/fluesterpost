"""Findet die App „Flüsterpost Bridge“ über den Supervisor (Home Assistant OS/Supervised)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.hassio import is_hassio

_LOGGER = logging.getLogger(__name__)

# Lokal installiert: „local_fluesterpost_bridge“,
# aus einem Repository: „<kennung>_fluesterpost_bridge“
APP_SLUG = "fluesterpost_bridge"

# „My Home Assistant“-Link: fügt das App-Repository in Home Assistant hinzu
ADD_APP_REPOSITORY_URL = (
    "https://my.home-assistant.io/redirect/supervisor_add_addon_repository/"
    "?repository_url=https%3A%2F%2Fgithub.com%2FMrHomeTinkerer%2Ffluesterpost"
)


class AppState(StrEnum):
    """Zustand der App aus Sicht des Supervisors."""

    UNKNOWN = "unknown"  # kein Supervisor (z. B. Home Assistant Container) oder noch nicht bereit
    NOT_INSTALLED = "not_installed"
    STOPPED = "stopped"
    STARTED = "started"


@dataclass(frozen=True)
class BridgeApp:
    """Gefundene App mit dem Hostnamen, unter dem sie intern erreichbar ist."""

    state: AppState
    slug: str | None = None
    hostname: str | None = None


def _addons(hass: HomeAssistant) -> list[dict[str, Any]] | None:
    if not is_hassio(hass):
        return None
    try:
        from homeassistant.components.hassio import get_addons_list  # noqa: PLC0415

        return get_addons_list(hass)
    except Exception:
        _LOGGER.debug("Could not read the app list from the Supervisor")
        return None


def async_find_bridge_app(hass: HomeAssistant) -> BridgeApp:
    """Sucht die App und liefert Zustand und Hostnamen (Unterstriche → Bindestriche)."""
    addons = _addons(hass)
    if addons is None:
        return BridgeApp(AppState.UNKNOWN)
    for addon in addons:
        slug = str(addon.get("slug", ""))
        if slug == APP_SLUG or slug.endswith(f"_{APP_SLUG}"):
            state = AppState.STARTED if addon.get("state") == "started" else AppState.STOPPED
            return BridgeApp(state, slug, slug.replace("_", "-"))
    return BridgeApp(AppState.NOT_INSTALLED)
