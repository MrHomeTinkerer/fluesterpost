"""Webhook: Nachrichten, Reaktionen und Statusänderungen von der Bridge."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
import json
import logging
from typing import Any

from aiohttp import web
from homeassistant.components import webhook
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.hassio import is_hassio
from homeassistant.helpers.network import get_url

from .assist import async_assist_reply
from .const import (
    CONF_ALLOWED_SENDERS,
    CONF_WEBHOOK_ID,
    DOMAIN,
    EVENT_MESSAGE_RECEIVED,
    EVENT_REACTION_RECEIVED,
)
from .coordinator import FluesterpostConfigEntry
from .helpers import (
    assist_request,
    build_event_data,
    build_reaction_event_data,
    is_sender_allowed,
)
from .push import async_push_devices, async_send_push

_LOGGER = logging.getLogger(__name__)


def build_webhook_url(hass: HomeAssistant, webhook_id: str) -> str:
    """URL, unter der die Bridge den Webhook erreicht.

    Unter Home Assistant OS/Supervised läuft die Bridge als Add-on im internen
    Netz und erreicht Home Assistant unter dem Hostnamen „homeassistant“.
    """
    path = webhook.async_generate_path(webhook_id)
    if is_hassio(hass):
        api = hass.config.api
        port = api.port if api else 8123
        scheme = "https" if api and api.use_ssl else "http"
        return f"{scheme}://homeassistant:{port}{path}"
    return f"{get_url(hass, allow_external=False, prefer_external=False)}{path}"


@callback
def async_register_webhook(
    hass: HomeAssistant, entry: FluesterpostConfigEntry
) -> Callable[[], None]:
    """Webhook registrieren. Gibt eine Funktion zum Abmelden zurück."""
    webhook_id: str = entry.data[CONF_WEBHOOK_ID]

    async def handle_webhook(
        hass: HomeAssistant, webhook_id: str, request: web.Request
    ) -> web.Response:
        try:
            body: dict[str, Any] = await request.json()
        except (ValueError, json.JSONDecodeError):
            return web.Response(status=400)
        event = body.get("event")
        if isinstance(body.get("data"), dict) and isinstance(event, str):
            handler = _HANDLERS.get(event)
            if handler is not None:
                handler(hass, entry, body)
            elif (responder := _RESPONDERS.get(event)) is not None:
                return web.json_response(await responder(hass, body["data"]))
        return web.Response(status=200)

    webhook.async_register(
        hass,
        DOMAIN,
        "Flüsterpost",
        webhook_id,
        handle_webhook,
        local_only=True,
        allowed_methods=["POST"],
    )
    return lambda: webhook.async_unregister(hass, webhook_id)


@callback
def _handle_status(
    hass: HomeAssistant, entry: FluesterpostConfigEntry, body: dict[str, Any]
) -> None:
    entry.runtime_data.coordinator.async_handle_status_push(body["data"])


@callback
def _handle_notify_settings(
    hass: HomeAssistant, entry: FluesterpostConfigEntry, body: dict[str, Any]
) -> None:
    entry.runtime_data.coordinator.async_handle_notify_settings(body["data"])


async def _respond_notify_devices(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Geräte zur Auswahl auf der Seite der App."""
    return {"devices": async_push_devices(hass)}


async def _respond_notify_test(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Test-Nachricht an die ausgewählten Geräte."""
    devices = data.get("devices")
    if not isinstance(devices, list):
        devices = []
    return await async_send_push(hass, [str(device) for device in devices], "test")


@callback
def _handle_reaction(
    hass: HomeAssistant, entry: FluesterpostConfigEntry, body: dict[str, Any]
) -> None:
    reaction = body["data"]
    if is_sender_allowed(entry.options.get(CONF_ALLOWED_SENDERS, []), reaction):
        hass.bus.async_fire(EVENT_REACTION_RECEIVED, build_reaction_event_data(reaction))


@callback
def _handle_message(
    hass: HomeAssistant, entry: FluesterpostConfigEntry, body: dict[str, Any]
) -> None:
    data = body["data"]
    if not is_sender_allowed(entry.options.get(CONF_ALLOWED_SENDERS, []), data):
        _LOGGER.debug(
            "Ignored message from a sender that is not allowed (number %s, LID %s, group %s)",
            data.get("sender_number"),
            data.get("sender_lid"),
            data.get("group_id"),
        )
        return

    request_for_assist = assist_request(body.get("assist"), data)
    event_data = build_event_data(data)
    event_data["assist"] = request_for_assist is not None
    hass.bus.async_fire(EVENT_MESSAGE_RECEIVED, event_data)

    if request_for_assist is not None:
        text, key = request_for_assist
        # Im Hintergrund, damit der Webhook sofort antwortet
        entry.async_create_background_task(
            hass,
            async_assist_reply(
                hass,
                entry.runtime_data.client,
                data,
                text,
                key,
                react_on_success=body["assist"].get("react") is True,
            ),
            "fluesterpost_assist",
        )


_HANDLERS: dict[str, Callable[[HomeAssistant, FluesterpostConfigEntry, dict[str, Any]], None]] = {
    "status": _handle_status,
    "notify_settings": _handle_notify_settings,
    "reaction": _handle_reaction,
    "message": _handle_message,
}

# Ereignisse, bei denen die Bridge eine Antwort erwartet
_RESPONDERS: dict[str, Callable[[HomeAssistant, dict[str, Any]], Awaitable[dict[str, Any]]]] = {
    "notify_devices": _respond_notify_devices,
    "notify_test": _respond_notify_test,
}
