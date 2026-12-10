"""Flüsterpost: selbst gehostete WhatsApp-Anbindung für Home Assistant."""

from __future__ import annotations

import logging
from pathlib import Path
import shutil

from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import FluesterpostClient, FluesterpostError, InvalidAuth
from .const import BLUEPRINT_FILES, CONF_WEBHOOK_ID, DOMAIN
from .coordinator import FluesterpostConfigEntry, FluesterpostCoordinator, FluesterpostData
from .helpers import is_german
from .push import ConnectionMonitor
from .services import async_setup_services
from .webhook import async_register_webhook, build_webhook_url

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.NOTIFY, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


def _install_blueprint(src: Path, dst: Path) -> bool:
    """Blueprint kopieren, falls noch nicht vorhanden (eigene Änderungen bleiben erhalten)."""
    if dst.exists():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    return True


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Aktionen registrieren und Blueprint bereitstellen (einmalig für die Integration)."""
    name = BLUEPRINT_FILES["de" if is_german(hass.config.language) else "en"]
    src = Path(__file__).parent / "blueprints" / name
    dst = Path(hass.config.path("blueprints", "automation", DOMAIN, name))
    try:
        if await hass.async_add_executor_job(_install_blueprint, src, dst):
            _LOGGER.info("Created blueprint: %s", dst)
    except OSError as err:
        _LOGGER.warning("Could not create the blueprint: %s", err)

    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: FluesterpostConfigEntry) -> bool:
    """Verbindung zur Bridge aufbauen, Webhook registrieren, Plattformen laden."""
    client = FluesterpostClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_API_KEY],
        language=hass.config.language,
    )
    webhook_id: str = entry.data[CONF_WEBHOOK_ID]
    webhook_url = build_webhook_url(hass, webhook_id)

    try:
        await client.async_set_webhook(webhook_url)
    except InvalidAuth as err:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN, translation_key="invalid_auth"
        ) from err
    except FluesterpostError as err:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="cannot_connect",
            translation_placeholders={"error": str(err)},
        ) from err

    coordinator = FluesterpostCoordinator(hass, entry, client, webhook_url)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = FluesterpostData(client, coordinator, webhook_url)
    entry.async_on_unload(coordinator.async_start_issue_tracking())
    entry.async_on_unload(ConnectionMonitor(hass, entry).async_start())

    entry.async_on_unload(async_register_webhook(hass, entry))

    # Hauptgerät vor den Plattformen anlegen, damit Empfänger-Geräte darauf verweisen können
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        entry_type=dr.DeviceEntryType.SERVICE,
        manufacturer="Flüsterpost",
        model="WhatsApp-Bridge",
        name=entry.title,
    )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Neu laden, wenn Optionen oder Empfänger (Subentries) geändert werden
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: FluesterpostConfigEntry) -> None:
    """Optionen oder Empfänger geändert → neu laden."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: FluesterpostConfigEntry) -> bool:
    """Integration entladen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: FluesterpostConfigEntry) -> None:
    """Beim Entfernen der Integration den Webhook in der Bridge zurücksetzen."""
    client = FluesterpostClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        entry.data[CONF_API_KEY],
        language=hass.config.language,
    )
    try:
        await client.async_set_webhook(None)
    except FluesterpostError as err:
        _LOGGER.debug("Could not reset the webhook in the bridge: %s", err)
