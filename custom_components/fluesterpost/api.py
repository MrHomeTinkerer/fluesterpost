"""Asynchroner Client für die Flüsterpost-Bridge."""

from __future__ import annotations

import base64
from typing import Any

import aiohttp

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)
MEDIA_TIMEOUT = aiohttp.ClientTimeout(total=120)


class FluesterpostError(Exception):
    """Allgemeiner Fehler der Bridge."""

    def __init__(self, message: str, code: str | None = None) -> None:
        """Fehler mit optionalem Fehlercode der Bridge."""
        super().__init__(message)
        self.code = code


class CannotConnect(FluesterpostError):
    """Bridge nicht erreichbar."""


class InvalidAuth(FluesterpostError):
    """API-Key falsch."""


class FluesterpostClient:
    """Spricht mit der REST-API der Bridge."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        port: int,
        api_key: str,
        *,
        language: str | None = None,
    ) -> None:
        """Client mit der aiohttp-Session von Home Assistant.

        Die Sprache (z. B. hass.config.language) geht als X-Language mit, damit die Bridge
        Fehlermeldungen auf Deutsch oder – bei allen anderen Sprachen – auf Englisch liefert.
        """
        self._session = session
        self._base = f"http://{host}:{port}"
        self._headers = {"X-Api-Key": api_key, "X-Language": language or "en"}

    async def _request(
        self,
        method: str,
        path: str,
        json: dict[str, Any] | None = None,
        request_timeout: aiohttp.ClientTimeout = REQUEST_TIMEOUT,
    ) -> dict[str, Any]:
        try:
            async with self._session.request(
                method,
                self._base + path,
                json=json,
                headers=self._headers,
                timeout=request_timeout,
            ) as resp:
                try:
                    data = await resp.json(content_type=None)
                except (aiohttp.ContentTypeError, ValueError):
                    data = None
                if resp.status == 401:
                    raise InvalidAuth("Ungültiger API-Key", "unauthorized")
                if resp.status >= 400:
                    error = data.get("error") if isinstance(data, dict) else None
                    code = data.get("code") if isinstance(data, dict) else None
                    raise FluesterpostError(error or f"HTTP {resp.status}", code)
                return data if isinstance(data, dict) else {}
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CannotConnect(f"Bridge nicht erreichbar: {err}") from err

    async def async_get_status(self) -> dict[str, Any]:
        """Verbindungsstatus der Bridge."""
        return await self._request("GET", "/status")

    async def async_get_groups(self) -> list[dict[str, Any]]:
        """Gruppen mit ID und Namen."""
        groups = (await self._request("GET", "/groups")).get("groups", [])
        return groups if isinstance(groups, list) else []

    async def async_send_message(self, to: str, message: str) -> str | None:
        """Textnachricht an eine Nummer."""
        data = await self._request("POST", "/send", {"to": to, "message": message})
        return data.get("id")

    async def async_send_group_message(self, group_id: str, message: str) -> str | None:
        """Textnachricht an eine Gruppe."""
        data = await self._request(
            "POST", "/send/group", {"group_id": group_id, "message": message}
        )
        return data.get("id")

    async def async_send_media(
        self,
        *,
        to: str | None = None,
        group_id: str | None = None,
        url: str | None = None,
        content: bytes | None = None,
        mimetype: str | None = None,
        filename: str | None = None,
        caption: str | None = None,
    ) -> str | None:
        """Bild/Datei per URL oder als Bytes senden."""
        body: dict[str, Any] = {}
        if to:
            body["to"] = to
        if group_id:
            body["group_id"] = group_id
        if url:
            body["url"] = url
        if content is not None:
            body["base64"] = base64.b64encode(content).decode()
        for key, value in (
            ("mimetype", mimetype),
            ("filename", filename),
            ("caption", caption),
        ):
            if value:
                body[key] = value
        data = await self._request("POST", "/send/media", body, request_timeout=MEDIA_TIMEOUT)
        return data.get("id")

    async def async_react(self, message_id: str, emoji: str = "👍") -> None:
        """Mit einem Emoji auf eine Nachricht reagieren ('' entfernt die Reaktion)."""
        await self._request("POST", "/react", {"message_id": message_id, "emoji": emoji})

    async def async_set_webhook(self, url: str | None) -> None:
        """Webhook-URL in der Bridge setzen (None = zurücksetzen)."""
        await self._request("PUT", "/webhook", {"url": url})
