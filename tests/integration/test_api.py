"""Tests des Bridge-Clients (api.py)."""

import base64
from http import HTTPStatus

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.fluesterpost.api import (
    CannotConnect,
    FluesterpostClient,
    FluesterpostError,
    InvalidAuth,
)

BASE = "http://bridge:8099"


@pytest.fixture
async def client(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> FluesterpostClient:
    return FluesterpostClient(async_get_clientsession(hass), "bridge", 8099, "key")


async def test_status_and_api_key_header(
    client: FluesterpostClient, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{BASE}/status", json={"connected": True, "status": "connected"})
    assert (await client.async_get_status())["status"] == "connected"
    assert aioclient_mock.mock_calls[0][3]["X-Api-Key"] == "key"
    # Ohne Sprachangabe Englisch
    assert aioclient_mock.mock_calls[0][3]["X-Language"] == "en"


async def test_language_header(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """Die Sprache von Home Assistant geht an die Bridge (für deutsche/englische Meldungen)."""
    aioclient_mock.get(f"{BASE}/status", json={})
    client = FluesterpostClient(async_get_clientsession(hass), "bridge", 8099, "key", language="de")
    await client.async_get_status()
    assert aioclient_mock.mock_calls[0][3]["X-Language"] == "de"


async def test_invalid_auth(
    client: FluesterpostClient, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{BASE}/status", status=HTTPStatus.UNAUTHORIZED, json={"error": "x"})
    with pytest.raises(InvalidAuth):
        await client.async_get_status()


async def test_error_with_code(
    client: FluesterpostClient, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(
        f"{BASE}/send",
        status=HTTPStatus.SERVICE_UNAVAILABLE,
        json={"success": False, "error": "WhatsApp ist nicht verbunden", "code": "not_connected"},
    )
    with pytest.raises(FluesterpostError) as err:
        await client.async_send_message("491711111111", "Hallo")
    assert err.value.code == "not_connected"
    assert str(err.value) == "WhatsApp ist nicht verbunden"


async def test_cannot_connect(
    client: FluesterpostClient, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.get(f"{BASE}/status", exc=aiohttp.ClientConnectionError())
    with pytest.raises(CannotConnect):
        await client.async_get_status()
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/status", exc=TimeoutError())
    with pytest.raises(CannotConnect):
        await client.async_get_status()


async def test_send_variants(
    client: FluesterpostClient, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(f"{BASE}/send", json={"success": True, "id": "A"})
    aioclient_mock.post(f"{BASE}/send/group", json={"success": True, "id": "B"})
    aioclient_mock.post(f"{BASE}/send/media", json={"success": True, "id": "C"})
    aioclient_mock.put(f"{BASE}/webhook", json={"success": True})
    aioclient_mock.get(f"{BASE}/groups", json={"groups": [{"id": "1@g.us", "name": "G"}]})

    assert await client.async_send_message("491711111111", "Hi") == "A"
    assert aioclient_mock.mock_calls[-1][2] == {"to": "491711111111", "message": "Hi"}

    assert await client.async_send_group_message("1@g.us", "Hi") == "B"
    assert aioclient_mock.mock_calls[-1][2] == {"group_id": "1@g.us", "message": "Hi"}

    assert (
        await client.async_send_media(
            to="491711111111", content=b"JPEG", mimetype="image/jpeg", caption="Tür"
        )
        == "C"
    )
    assert aioclient_mock.mock_calls[-1][2] == {
        "to": "491711111111",
        "base64": base64.b64encode(b"JPEG").decode(),
        "mimetype": "image/jpeg",
        "caption": "Tür",
    }

    await client.async_set_webhook("http://homeassistant:8123/api/webhook/x")
    assert aioclient_mock.mock_calls[-1][2] == {"url": "http://homeassistant:8123/api/webhook/x"}

    assert await client.async_get_groups() == [{"id": "1@g.us", "name": "G"}]
