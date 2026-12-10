"""Tests für Setup, Webhook/Event, Services, Notify und Sensor."""

from pathlib import Path
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.fluesterpost.api import CannotConnect, FluesterpostError
from custom_components.fluesterpost.const import DOMAIN, EVENT_MESSAGE_RECEIVED

from .conftest import WEBHOOK_ID, pass_grace_period


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _payload(**overrides):
    data = {
        "id": "MSGID",
        "chat_jid": "491711111111@s.whatsapp.net",
        "is_group": False,
        "group_id": None,
        "sender_jid": "491711111111@s.whatsapp.net",
        "sender_number": "491711111111",
        "sender_lid": None,
        "sender_name": "Ich",
        "text": "Licht aus",
        "message_type": "conversation",
        "timestamp": "2026-12-07T10:00:00.000Z",
    }
    data.update(overrides)
    return {"event": "message", "data": data}


async def test_setup_sets_webhook_and_entities(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED
    url = mock_client["set_webhook"].call_args_list[0].args[0]
    assert url.endswith(f"/api/webhook/{WEBHOOK_ID}")

    state = hass.states.get("sensor.flusterpost_status")
    assert state is not None
    assert state.state == "connected"
    assert state.attributes["number"] == "491700000000"

    assert hass.states.get("notify.whatsapp_ich") is not None
    assert hass.states.get("notify.whatsapp_familie") is not None


async def test_webhook_url_under_supervisor(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    """Unter HA OS erreicht die Bridge HA über den Hostnamen „homeassistant“."""
    with patch("custom_components.fluesterpost.webhook.is_hassio", return_value=True):
        await _setup(hass, config_entry)
    url = mock_client["set_webhook"].call_args_list[0].args[0]
    assert url == f"http://homeassistant:8123/api/webhook/{WEBHOOK_ID}"


async def test_setup_not_ready(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    mock_client["set_webhook"].side_effect = CannotConnect("weg")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload(hass: HomeAssistant, config_entry: MockConfigEntry, mock_client) -> None:
    await _setup(hass, config_entry)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED


async def test_webhook_fires_event_only_for_allowed(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    events = async_capture_events(hass, EVENT_MESSAGE_RECEIVED)
    client = await hass_client_no_auth()
    path = f"/api/webhook/{WEBHOOK_ID}"

    # Erlaubte Nummer
    assert (await client.post(path, json=_payload())).status == 200
    # Unbekannte Nummer
    await client.post(path, json=_payload(sender_number="491799999999"))
    # Unbekannte Nummer in erlaubter Gruppe
    await client.post(
        path,
        json=_payload(
            sender_number="491799999999",
            is_group=True,
            group_id="120363000000000001@g.us",
            text="Hallo",
        ),
    )
    # Anderes Event / kaputtes JSON
    await client.post(path, json={"event": "status"})
    assert (await client.post(path, data="kaputt")).status == 400
    await hass.async_block_till_done()

    assert [e.data["text"] for e in events] == ["Licht aus", "Hallo"]
    assert events[0].data == {
        "sender": "491711111111",
        "sender_name": "Ich",
        "sender_lid": None,
        "text": "Licht aus",
        "is_group": False,
        "group_id": None,
        "timestamp": "2026-12-07T10:00:00.000Z",
        "message_id": "MSGID",
        "message_type": "conversation",
        "assist": False,
    }


async def test_service_send_message(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    response = await hass.services.async_call(
        DOMAIN,
        "send_message",
        {"to": "491711111111", "message": "Hi"},
        blocking=True,
        return_response=True,
    )
    assert response == {"message_id": "MSG1"}
    mock_client["send"].assert_awaited_once_with("491711111111", "Hi")

    await hass.services.async_call(
        DOMAIN,
        "send_group_message",
        {"group_id": "120363000000000001@g.us", "message": "Hallo"},
        blocking=True,
    )
    mock_client["send_group"].assert_awaited_once_with("120363000000000001@g.us", "Hallo")


async def test_service_errors(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    mock_client["send"].side_effect = FluesterpostError(
        "WhatsApp ist nicht verbunden", "not_connected"
    )
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "send_message", {"to": "4917", "message": "x"}, blocking=True
        )
    assert err.value.translation_key == "not_connected"

    mock_client["send"].side_effect = FluesterpostError(
        "Nummer nicht bei WhatsApp", "not_on_whatsapp"
    )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "send_message", {"to": "4917", "message": "x"}, blocking=True
        )


async def test_service_send_media_url_and_file(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, tmp_path: Path
) -> None:
    await _setup(hass, config_entry)

    await hass.services.async_call(
        DOMAIN,
        "send_media",
        {"group_id": "120363000000000001@g.us", "url": "http://cam/snap.jpg", "caption": "Tür"},
        blocking=True,
    )
    kwargs = mock_client["send_media"].call_args.kwargs
    assert kwargs["group_id"] == "120363000000000001@g.us"
    assert kwargs["url"] == "http://cam/snap.jpg"
    assert kwargs["content"] is None

    # Datei außerhalb der Freigabe
    file = tmp_path / "snap.jpg"
    file.write_bytes(b"JPEGDATA")
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, "send_media", {"to": "491711111111", "file": str(file)}, blocking=True
        )
    assert err.value.translation_key == "file_not_allowed"

    hass.config.allowlist_external_dirs = {str(tmp_path)}
    await hass.services.async_call(
        DOMAIN, "send_media", {"to": "491711111111", "file": str(file)}, blocking=True
    )
    kwargs = mock_client["send_media"].call_args.kwargs
    assert kwargs["content"] == b"JPEGDATA"
    assert kwargs["mimetype"] == "image/jpeg"
    assert kwargs["filename"] == "snap.jpg"

    # Weder Empfänger noch Quelle
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "send_media", {"url": "http://cam/x.jpg"}, blocking=True
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "send_media", {"to": "491711111111"}, blocking=True)


async def test_notify_entities(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    await hass.services.async_call(
        "notify",
        "send_message",
        {
            "entity_id": "notify.whatsapp_ich",
            "message": "Waschmaschine fertig",
            "title": "Haushalt",
        },
        blocking=True,
    )
    mock_client["send"].assert_awaited_once_with("491711111111", "*Haushalt*\nWaschmaschine fertig")

    await hass.services.async_call(
        "notify",
        "send_message",
        {"entity_id": "notify.whatsapp_familie", "message": "Essen!"},
        blocking=True,
    )
    mock_client["send_group"].assert_awaited_once_with("120363000000000001@g.us", "Essen!")
    assert hass.states.get("notify.whatsapp_ich").state not in ("unknown", "unavailable")


async def test_coordinator_resets_webhook(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    calls = mock_client["set_webhook"].await_count
    mock_client["status"].return_value = {
        "connected": True,
        "status": "connected",
        "webhook_configured": False,
    }
    await config_entry.runtime_data.coordinator.async_refresh()
    assert mock_client["set_webhook"].await_count == calls + 1


async def test_sensor_unavailable_when_bridge_down(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, config_entry)
    mock_client["status"].side_effect = CannotConnect("weg")
    await config_entry.runtime_data.coordinator.async_refresh()
    await pass_grace_period(hass, freezer)
    assert hass.states.get("sensor.flusterpost_status").state == "unavailable"
