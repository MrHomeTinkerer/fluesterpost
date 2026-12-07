"""Aktionen (Services) der Integration: senden, Medien, Reaktionen."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import NoReturn

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .api import FluesterpostError
from .const import (
    ATTR_CAPTION,
    ATTR_EMOJI,
    ATTR_FILE,
    ATTR_FILENAME,
    ATTR_GROUP_ID,
    ATTR_MESSAGE,
    ATTR_MESSAGE_ID,
    ATTR_TO,
    ATTR_URL,
    DOMAIN,
    SERVICE_REACT,
    SERVICE_SEND_GROUP_MESSAGE,
    SERVICE_SEND_MEDIA,
    SERVICE_SEND_MESSAGE,
)
from .coordinator import FluesterpostConfigEntry, FluesterpostData

MAX_FILE_BYTES = 50 * 1024 * 1024

SEND_MESSAGE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_TO): cv.string,
        vol.Required(ATTR_MESSAGE): cv.string,
    }
)
SEND_GROUP_MESSAGE_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_GROUP_ID): cv.string,
        vol.Required(ATTR_MESSAGE): cv.string,
    }
)
SEND_MEDIA_SCHEMA = vol.Schema(
    {
        vol.Exclusive(ATTR_TO, "recipient"): cv.string,
        vol.Exclusive(ATTR_GROUP_ID, "recipient"): cv.string,
        vol.Exclusive(ATTR_URL, "source"): cv.url,
        vol.Exclusive(ATTR_FILE, "source"): cv.string,
        vol.Optional(ATTR_CAPTION): cv.string,
        vol.Optional(ATTR_FILENAME): cv.string,
    }
)


REACT_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_MESSAGE_ID): cv.string,
        vol.Optional(ATTR_EMOJI, default="👍"): vol.All(cv.string, vol.Length(max=16)),
    }
)


def _get_runtime(hass: HomeAssistant) -> FluesterpostData:
    entries: list[FluesterpostConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
    return entries[0].runtime_data


def _raise_send_error(err: FluesterpostError) -> NoReturn:
    if err.code == "not_connected":
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="not_connected"
        ) from err
    if err.code in ("invalid_request", "not_on_whatsapp", "unknown_message"):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_request",
            translation_placeholders={"error": str(err)},
        ) from err
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="send_failed",
        translation_placeholders={"error": str(err)},
    ) from err


class FileTooLargeError(Exception):
    """Datei überschreitet MAX_FILE_BYTES."""


def _read_file(path: str) -> bytes:
    file = Path(path)
    if file.stat().st_size > MAX_FILE_BYTES:
        raise FileTooLargeError
    return file.read_bytes()


async def _async_load_file(hass: HomeAssistant, file: str) -> bytes:
    """Lokale Datei prüfen (Freigabe, Größe) und lesen."""
    if not hass.config.is_allowed_path(file):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="file_not_allowed",
            translation_placeholders={"file": file},
        )
    try:
        return await hass.async_add_executor_job(_read_file, file)
    except FileTooLargeError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="file_too_large",
            translation_placeholders={"file": file},
        ) from err
    except OSError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="file_read_failed",
            translation_placeholders={"file": file, "error": str(err)},
        ) from err


def async_setup_services(hass: HomeAssistant) -> None:
    """Aktionen registrieren (einmalig für die Integration)."""

    async def send_message(call: ServiceCall) -> ServiceResponse:
        runtime = _get_runtime(hass)
        try:
            msg_id = await runtime.client.async_send_message(
                call.data[ATTR_TO], call.data[ATTR_MESSAGE]
            )
        except FluesterpostError as err:
            _raise_send_error(err)
        return {"message_id": msg_id} if call.return_response else None

    async def send_group_message(call: ServiceCall) -> ServiceResponse:
        runtime = _get_runtime(hass)
        try:
            msg_id = await runtime.client.async_send_group_message(
                call.data[ATTR_GROUP_ID], call.data[ATTR_MESSAGE]
            )
        except FluesterpostError as err:
            _raise_send_error(err)
        return {"message_id": msg_id} if call.return_response else None

    async def send_media(call: ServiceCall) -> ServiceResponse:
        runtime = _get_runtime(hass)
        to = call.data.get(ATTR_TO)
        group_id = call.data.get(ATTR_GROUP_ID)
        url = call.data.get(ATTR_URL)
        file = call.data.get(ATTR_FILE)
        if not (to or group_id):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="missing_recipient"
            )
        if not (url or file):
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="missing_source"
            )

        content: bytes | None = None
        mimetype: str | None = None
        filename = call.data.get(ATTR_FILENAME)
        if file:
            content = await _async_load_file(hass, file)
            mimetype = mimetypes.guess_type(file)[0] or "application/octet-stream"
            filename = filename or Path(file).name

        try:
            msg_id = await runtime.client.async_send_media(
                to=to,
                group_id=group_id,
                url=url,
                content=content,
                mimetype=mimetype,
                filename=filename,
                caption=call.data.get(ATTR_CAPTION),
            )
        except FluesterpostError as err:
            _raise_send_error(err)
        return {"message_id": msg_id} if call.return_response else None

    async def react(call: ServiceCall) -> None:
        runtime = _get_runtime(hass)
        try:
            await runtime.client.async_react(call.data[ATTR_MESSAGE_ID], call.data[ATTR_EMOJI])
        except FluesterpostError as err:
            _raise_send_error(err)

    hass.services.async_register(DOMAIN, SERVICE_REACT, react, schema=REACT_SCHEMA)
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_MESSAGE,
        send_message,
        schema=SEND_MESSAGE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_GROUP_MESSAGE,
        send_group_message,
        schema=SEND_GROUP_MESSAGE_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_MEDIA,
        send_media,
        schema=SEND_MEDIA_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
