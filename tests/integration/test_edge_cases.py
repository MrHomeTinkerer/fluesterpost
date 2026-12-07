"""Fehler- und Randfälle (für die Testabdeckung je Modul > 95 %)."""

from http import HTTPStatus
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.components.conversation import ConversationResult
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState, ConfigSubentryData
from homeassistant.const import CONF_NAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import intent
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.fluesterpost import assist as assist_module
from custom_components.fluesterpost.api import FluesterpostClient, FluesterpostError, InvalidAuth
from custom_components.fluesterpost.const import (
    CONF_RECIPIENT_TYPE,
    CONF_TARGET,
    DOMAIN,
    RECIPIENT_NUMBER,
    SUBENTRY_RECIPIENT,
)

from .conftest import WEBHOOK_ID

STATUS = "custom_components.fluesterpost.api.FluesterpostClient.async_get_status"
BASE = "http://bridge:8099"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


# ---------- __init__.py ----------


async def test_blueprint_write_error_does_not_break_setup(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    with patch(
        "custom_components.fluesterpost._install_blueprint", side_effect=OSError("schreibgeschützt")
    ):
        await _setup(hass, config_entry)
    assert config_entry.state is ConfigEntryState.LOADED


async def test_setup_with_invalid_key_starts_reauth(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    mock_client["set_webhook"].side_effect = InvalidAuth("falsch", "unauthorized")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_remove_entry_resets_webhook_in_bridge(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert mock_client["set_webhook"].await_args_list[-1].args == (None,)


async def test_remove_entry_with_bridge_down(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    mock_client["set_webhook"].side_effect = FluesterpostError("weg")
    await hass.config_entries.async_remove(config_entry.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.async_get_entry(config_entry.entry_id) is None


# ---------- api.py ----------


async def test_api_non_json_and_media_fields(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    client = FluesterpostClient(async_get_clientsession(hass), "bridge", 8099, "key")
    aioclient_mock.get(f"{BASE}/status", text="kein JSON")
    assert await client.async_get_status() == {}
    aioclient_mock.get(f"{BASE}/groups", json={"groups": "kaputt"})
    assert await client.async_get_groups() == []
    aioclient_mock.post(f"{BASE}/send", status=HTTPStatus.INTERNAL_SERVER_ERROR, text="Fehler")
    with pytest.raises(FluesterpostError, match="HTTP 500"):
        await client.async_send_message("491711111111", "x")
    aioclient_mock.post(f"{BASE}/send/media", json={"id": "M"})
    assert (
        await client.async_send_media(
            group_id="1@g.us", url="http://cam/x.pdf", filename="x.pdf", mimetype="application/pdf"
        )
        == "M"
    )
    assert aioclient_mock.mock_calls[-1][2] == {
        "group_id": "1@g.us",
        "url": "http://cam/x.pdf",
        "mimetype": "application/pdf",
        "filename": "x.pdf",
    }
    aioclient_mock.post(f"{BASE}/react", json={"success": True})
    await client.async_react("ID", "❤️")
    assert aioclient_mock.mock_calls[-1][2] == {"message_id": "ID", "emoji": "❤️"}


# ---------- assist.py ----------


@pytest.mark.parametrize(
    ("pipeline_language", "expected_language"), [("de", "de"), ("*", "en"), ("", "en")]
)
async def test_assist_uses_preferred_pipeline(
    hass: HomeAssistant, pipeline_language: str, expected_language: str
) -> None:
    pipeline = SimpleNamespace(
        conversation_engine="conversation.mein_agent", conversation_language=pipeline_language
    )
    fake = SimpleNamespace(async_get_pipeline=lambda _hass: pipeline)
    hass.config.components.add("assist_pipeline")
    with patch("homeassistant.components.assist_pipeline", fake, create=True):
        agent, language = assist_module._preferred_agent(hass)
    assert agent == "conversation.mein_agent"
    assert language == expected_language


async def test_assist_pipeline_error_falls_back(hass: HomeAssistant) -> None:
    def broken(_hass):
        raise RuntimeError("keine Pipeline")

    hass.config.components.add("assist_pipeline")
    with patch(
        "homeassistant.components.assist_pipeline",
        SimpleNamespace(async_get_pipeline=broken),
        create=True,
    ):
        assert assist_module._preferred_agent(hass) == (None, hass.config.language)


async def test_assist_empty_answer_and_send_error(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    client = config_entry.runtime_data.client
    data = {"id": "IN", "sender_number": "491711111111", "is_group": False}

    empty = intent.IntentResponse(language="en")
    with patch.object(
        assist_module.conversation,
        "async_converse",
        AsyncMock(return_value=ConversationResult(response=empty)),
    ):
        await assist_module.async_assist_reply(hass, client, data, "Hallo", "k1")
    mock_client["send"].assert_not_awaited()

    answer = intent.IntentResponse(language="en")
    answer.async_set_speech("Antwort")
    mock_client["send"].side_effect = FluesterpostError("weg")
    with patch.object(
        assist_module.conversation,
        "async_converse",
        AsyncMock(return_value=ConversationResult(response=answer)),
    ):
        await assist_module.async_assist_reply(hass, client, data, "Hallo", "k2")
    mock_client["send"].assert_awaited_once()


# ---------- config_flow.py ----------


async def test_user_flow_unknown_error(hass: HomeAssistant, mock_client) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    with patch(STATUS, AsyncMock(side_effect=FluesterpostError("seltsam"))):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"host": "local-fluesterpost-bridge", "port": 8099, "api_key": "k"},
        )
    assert result["errors"] == {"base": "unknown"}


async def test_group_subentry_without_list_and_errors(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    mock_client["groups"].side_effect = FluesterpostError("nicht verbunden", "not_connected")
    await _setup(hass, config_entry)

    async def start_group_flow():
        result = await hass.config_entries.subentries.async_init(
            (config_entry.entry_id, SUBENTRY_RECIPIENT), context={"source": SOURCE_USER}
        )
        return await hass.config_entries.subentries.async_configure(
            result["flow_id"], {"next_step_id": "group"}
        )

    result = await start_group_flow()
    assert result["step_id"] == "group"  # Textfeld statt Liste
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_TARGET: "keine-gruppe"}
    )
    assert result["errors"] == {CONF_TARGET: "invalid_group"}

    # Gruppe „Familie“ gibt es schon (conftest)
    result = await start_group_flow()
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_TARGET: "120363000000000001"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"

    # Eigener Name statt Gruppenname
    result = await start_group_flow()
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_TARGET: "120363000000000005", CONF_NAME: "Nachbarn"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Nachbarn"


# ---------- coordinator.py ----------


async def test_coordinator_auth_error_and_webhook_resync_error(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data.coordinator

    mock_client["status"].return_value = {"connected": True, "status": "connected"}
    mock_client["set_webhook"].side_effect = FluesterpostError("weg")
    await coordinator.async_refresh()
    assert coordinator.data.get("webhook_configured") is None  # bleibt offen, kein Absturz

    mock_client["status"].side_effect = InvalidAuth("falsch", "unauthorized")
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [f["context"]["source"] for f in flows] == ["reauth"]


# ---------- notify.py ----------


async def test_notify_skips_unknown_subentry_and_reports_errors(
    hass: HomeAssistant, mock_client
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Flüsterpost",
        data={"host": "h", "port": 8099, "api_key": "k", "webhook_id": WEBHOOK_ID},
        options={"allowed_senders": []},
        subentries_data=[
            ConfigSubentryData(
                data={CONF_RECIPIENT_TYPE: RECIPIENT_NUMBER, CONF_TARGET: "491711111111"},
                subentry_type=SUBENTRY_RECIPIENT,
                title="Ich",
                unique_id="491711111111",
            ),
            ConfigSubentryData(data={}, subentry_type="unbekannt", title="Anderes", unique_id="x"),
        ],
    )
    await _setup(hass, entry)
    assert hass.states.async_entity_ids("notify") == ["notify.whatsapp_ich"]

    for code, exc in (("not_connected", HomeAssistantError), ("andere", HomeAssistantError)):
        mock_client["send"].side_effect = FluesterpostError("Fehler", code)
        with pytest.raises(exc) as err:
            await hass.services.async_call(
                "notify",
                "send_message",
                {"entity_id": "notify.whatsapp_ich", "message": "x"},
                blocking=True,
            )
        assert err.value.translation_key == (
            "not_connected" if code == "not_connected" else "send_failed"
        )


# ---------- services.py ----------


async def test_services_when_not_loaded(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    await hass.config_entries.async_unload(config_entry.entry_id)
    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN, "send_message", {"to": "491711111111", "message": "x"}, blocking=True
        )
    assert err.value.translation_key == "not_loaded"


async def test_service_errors_for_group_media_and_files(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, tmp_path: Path
) -> None:
    await _setup(hass, config_entry)
    hass.config.allowlist_external_dirs = {str(tmp_path)}

    mock_client["send_group"].side_effect = FluesterpostError("kaputt", "andere")
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "send_group_message", {"group_id": "1@g.us", "message": "x"}, blocking=True
        )
    assert err.value.translation_key == "send_failed"

    mock_client["send_media"].side_effect = FluesterpostError("kaputt", "andere")
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN, "send_media", {"to": "491711111111", "url": "http://x/y.jpg"}, blocking=True
        )

    big = tmp_path / "gross.bin"
    big.write_bytes(b"0123456789")
    with (
        patch("custom_components.fluesterpost.services.MAX_FILE_BYTES", 5),
        pytest.raises(ServiceValidationError) as err,
    ):
        await hass.services.async_call(
            DOMAIN, "send_media", {"to": "491711111111", "file": str(big)}, blocking=True
        )
    assert err.value.translation_key == "file_too_large"

    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            DOMAIN,
            "send_media",
            {"to": "491711111111", "file": str(tmp_path / "fehlt.jpg")},
            blocking=True,
        )
    assert err.value.translation_key == "file_read_failed"
