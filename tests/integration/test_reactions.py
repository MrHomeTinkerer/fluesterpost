"""Reaktionen: empfangen (Event), senden (Aktion), 👍-Quittung für Assist, Rückfrage-Automation."""

import asyncio
from unittest.mock import AsyncMock, patch

from homeassistant.components.conversation import ConversationResult
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import intent
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.fluesterpost import assist as assist_module
from custom_components.fluesterpost.api import FluesterpostError
from custom_components.fluesterpost.const import DOMAIN, EVENT_REACTION_RECEIVED

from .conftest import WEBHOOK_ID


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def _reaction(**overrides) -> dict:
    data = {
        "message_id": "MSG1",
        "target_from_me": True,
        "emoji": "👍",
        "removed": False,
        "chat_jid": "491711111111@s.whatsapp.net",
        "is_group": False,
        "group_id": None,
        "sender_jid": "491711111111@s.whatsapp.net",
        "sender_number": "491711111111",
        "sender_lid": None,
        "sender_name": "Ich",
        "timestamp": "2026-12-07T10:00:00.000Z",
    }
    data.update(overrides)
    return {"event": "reaction", "data": data}


async def test_reaction_event_only_for_allowed(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    events = async_capture_events(hass, EVENT_REACTION_RECEIVED)
    client = await hass_client_no_auth()
    await client.post(f"/api/webhook/{WEBHOOK_ID}", json=_reaction())
    await client.post(f"/api/webhook/{WEBHOOK_ID}", json=_reaction(sender_number="491799999999"))
    await client.post(f"/api/webhook/{WEBHOOK_ID}", json=_reaction(emoji="", removed=True))
    await hass.async_block_till_done()
    assert [e.data["emoji"] for e in events] == ["👍", ""]
    assert events[0].data == {
        "message_id": "MSG1",
        "emoji": "👍",
        "removed": False,
        "target_from_me": True,
        "sender": "491711111111",
        "sender_name": "Ich",
        "sender_lid": None,
        "is_group": False,
        "group_id": None,
        "timestamp": "2026-12-07T10:00:00.000Z",
    }
    assert events[1].data["removed"] is True


async def test_react_service(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    await hass.services.async_call(DOMAIN, "react", {"message_id": "ABC"}, blocking=True)
    mock_client["react"].assert_awaited_with("ABC", "👍")
    await hass.services.async_call(
        DOMAIN, "react", {"message_id": "ABC", "emoji": "❤️"}, blocking=True
    )
    mock_client["react"].assert_awaited_with("ABC", "❤️")

    mock_client["react"].side_effect = FluesterpostError("nicht bekannt", "unknown_message")
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "react", {"message_id": "ALT"}, blocking=True)


def _result(speech: str, *, executed: bool) -> ConversationResult:
    response = intent.IntentResponse(language="de")
    response.async_set_speech(speech)
    if executed:
        response.async_set_results(
            success_results=[
                intent.IntentResponseTarget(
                    type=intent.IntentResponseTargetType.ENTITY,
                    name="Stehlampe",
                    id="light.stehlampe",
                )
            ]
        )
    else:
        response.response_type = intent.IntentResponseType.QUERY_ANSWER
    return ConversationResult(response=response, conversation_id="c1")


def _message(text: str, react: bool) -> dict:
    return {
        "event": "message",
        "data": {
            "id": "IN1",
            "sender_number": "491711111111",
            "is_group": False,
            "group_id": None,
            "text": text,
            "message_type": "conversation",
        },
        "assist": {"enabled": True, "keyword": "", "groups": False, "react": react},
    }


@pytest.mark.parametrize(
    ("react", "executed", "expect_thumb", "expect_text"),
    [
        (True, True, True, False),  # Befehl ausgeführt + Haken → nur 👍
        (True, False, False, True),  # Frage → Text, auch mit Haken
        (False, True, False, True),  # ohne Haken → Text wie bisher
    ],
)
async def test_assist_thumbs_up_receipt(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    react: bool,
    executed: bool,
    expect_thumb: bool,
    expect_text: bool,
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    converse = AsyncMock(return_value=_result("Erledigt", executed=executed))
    with patch.object(assist_module.conversation, "async_converse", converse):
        await client.post(f"/api/webhook/{WEBHOOK_ID}", json=_message("Stehlampe an", react))
        await hass.async_block_till_done(wait_background_tasks=True)
    assert mock_client["react"].await_count == (1 if expect_thumb else 0)
    if expect_thumb:
        mock_client["react"].assert_awaited_with("IN1", "👍")
    assert mock_client["send"].await_count == (1 if expect_text else 0)


async def test_thumb_fails_falls_back_to_text(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    mock_client["react"].side_effect = FluesterpostError("weg", "unknown_message")
    converse = AsyncMock(return_value=_result("Licht an", executed=True))
    with patch.object(assist_module.conversation, "async_converse", converse):
        await client.post(f"/api/webhook/{WEBHOOK_ID}", json=_message("Stehlampe an", True))
        await hass.async_block_till_done(wait_background_tasks=True)
    mock_client["send"].assert_awaited_once_with("491711111111", "Licht an")


async def test_question_automation_with_reaction(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    """Rückfrage per WhatsApp: senden, auf 👍 warten, dann handeln."""
    await _setup(hass, config_entry)
    assert await async_setup_component(
        hass, "input_boolean", {"input_boolean": {"trockner": {"name": "Trockner"}}}
    )
    mock_client["send"].return_value = "FRAGE1"
    automation = {
        "id": "rueckfrage",
        "alias": "Rückfrage",
        "triggers": [{"trigger": "event", "event_type": "test_start"}],
        "actions": [
            {
                "action": "fluesterpost.send_message",
                "data": {"to": "491711111111", "message": "Trockner starten? 👍/👎"},
                "response_variable": "gesendet",
            },
            {
                "wait_for_trigger": [
                    {
                        "trigger": "event",
                        "event_type": "fluesterpost_reaction_received",
                        "event_data": {"message_id": "{{ gesendet.message_id }}"},
                    }
                ],
                "timeout": "00:30:00",
                "continue_on_timeout": False,
            },
            {
                "if": [
                    {
                        "condition": "template",
                        "value_template": "{{ wait.trigger.event.data.emoji == '👍' }}",
                    }
                ],
                "then": [
                    {
                        "action": "input_boolean.turn_on",
                        "target": {"entity_id": "input_boolean.trockner"},
                    }
                ],
            },
        ],
    }
    assert await async_setup_component(hass, "automation", {"automation": [automation]})

    # Nicht async_block_till_done(): Das würde auf die wartende Automation warten (30 min).
    async def wait_until(check) -> None:
        for _ in range(200):
            if check():
                return
            await asyncio.sleep(0.01)
        raise AssertionError("Zeitüberschreitung")

    hass.bus.async_fire("test_start")
    await wait_until(lambda: mock_client["send"].await_count == 1)

    client = await hass_client_no_auth()
    # Reaktion auf eine ANDERE Nachricht → wird ignoriert
    await client.post(f"/api/webhook/{WEBHOOK_ID}", json=_reaction(message_id="ANDERE"))
    await asyncio.sleep(0.1)
    assert hass.states.get("input_boolean.trockner").state == "off"
    # 👍 auf die Frage → Trockner an
    await client.post(f"/api/webhook/{WEBHOOK_ID}", json=_reaction(message_id="FRAGE1"))
    await wait_until(lambda: hass.states.get("input_boolean.trockner").state == "on")
