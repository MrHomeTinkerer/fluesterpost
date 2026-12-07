"""Assist per WhatsApp."""

from unittest.mock import AsyncMock, patch

from homeassistant.components.conversation import ConversationResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_capture_events

from custom_components.fluesterpost import assist as assist_module
from custom_components.fluesterpost.const import EVENT_MESSAGE_RECEIVED
from custom_components.fluesterpost.helpers import assist_request, strip_keyword

from .conftest import WEBHOOK_ID

GROUP = "120363000000000001@g.us"


# ---------- Reine Logik ----------


@pytest.mark.parametrize(
    ("text", "keyword", "expected"),
    [
        ("Wie warm ist es?", "", "Wie warm ist es?"),
        ("Haus, wie warm ist es?", "Haus", "wie warm ist es?"),
        ("haus: Licht aus", "Haus", "Licht aus"),
        ("HAUS licht aus", "haus", "licht aus"),
        ("Hey Haus, Licht an", "Hey Haus", "Licht an"),
        ("@ha Licht an", "@ha", "Licht an"),
        ("Hausaufgaben fertig", "Haus", None),  # Stichwort muss eigenes Wort sein
        ("Licht aus", "Haus", None),
        ("Haus", "Haus", None),  # nur Stichwort, keine Frage
        ("   ", "", None),
    ],
)
def test_strip_keyword(text: str, keyword: str, expected: str | None) -> None:
    assert strip_keyword(text, keyword) == expected


def _data(**overrides):
    data = {
        "sender_number": "491711111111",
        "sender_lid": None,
        "is_group": False,
        "group_id": None,
        "text": "Haus, Licht aus",
    }
    data.update(overrides)
    return data


def test_assist_request_rules() -> None:
    on = {"enabled": True, "keyword": "Haus", "groups": False}
    assert assist_request(on, _data()) == ("Licht aus", "491711111111")
    assert assist_request({**on, "enabled": False}, _data()) is None
    assert assist_request(None, _data()) is None
    assert assist_request(on, _data(text="Licht aus")) is None  # ohne Stichwort
    assert assist_request({**on, "keyword": ""}, _data(text="Licht aus")) == (
        "Licht aus",
        "491711111111",
    )
    # Einzelchat ohne Nummer (nur LID) → keine Antwort möglich
    assert assist_request(on, _data(sender_number=None, sender_lid="1@lid")) is None

    group = _data(is_group=True, group_id=GROUP)
    assert assist_request(on, group) is None  # Gruppen aus
    assert assist_request({**on, "groups": True}, group) == ("Licht aus", f"{GROUP}|491711111111")
    # Gruppen nur mit Stichwort
    assert (
        assist_request(
            {**on, "groups": True, "keyword": ""},
            _data(is_group=True, group_id=GROUP, text="Licht aus"),
        )
        is None
    )


# ---------- Ende-zu-Ende über den Webhook ----------


def _result(speech: str, conversation_id: str = "conv-1") -> ConversationResult:
    response = intent.IntentResponse(language="de")
    response.async_set_speech(speech)
    return ConversationResult(response=response, conversation_id=conversation_id)


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


def _body(assist: dict, **data_overrides) -> dict:
    data = {
        "id": "MSG",
        "chat_jid": "491711111111@s.whatsapp.net",
        "sender_jid": "491711111111@s.whatsapp.net",
        "sender_name": "Ich",
        "message_type": "conversation",
        "timestamp": "2026-12-07T10:00:00.000Z",
        **_data(),
    }
    data.update(data_overrides)
    return {"event": "message", "data": data, "assist": assist}


@pytest.fixture(autouse=True)
def reset_conversations():
    assist_module._conversations.clear()
    yield
    assist_module._conversations.clear()


async def test_assist_replies_in_private_chat(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    events = async_capture_events(hass, EVENT_MESSAGE_RECEIVED)
    client = await hass_client_no_auth()
    converse = AsyncMock(
        side_effect=[_result("Welches Licht?", "c1"), _result("Licht ausgeschaltet.", "c1")]
    )
    with patch.object(assist_module.conversation, "async_converse", converse):
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body({"enabled": True, "keyword": "Haus", "groups": False}),
        )
        await hass.async_block_till_done(wait_background_tasks=True)
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body({"enabled": True, "keyword": "Haus", "groups": False}, text="Haus, im Bad"),
        )
        await hass.async_block_till_done(wait_background_tasks=True)

    first, second = converse.await_args_list
    assert first.args[1] == "Licht aus"
    assert first.args[2] is None  # neues Gespräch
    assert second.args[1] == "im Bad"
    assert second.args[2] == "c1"  # Rückfrage im selben Gespräch
    assert [c.args for c in mock_client["send"].await_args_list] == [
        ("491711111111", "Welches Licht?"),
        ("491711111111", "Licht ausgeschaltet."),
    ]
    # Ereignis kommt trotzdem, mit Kennzeichen
    assert [e.data["assist"] for e in events] == [True, True]


async def test_assist_off_or_no_keyword_only_event(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    events = async_capture_events(hass, EVENT_MESSAGE_RECEIVED)
    client = await hass_client_no_auth()
    converse = AsyncMock(return_value=_result("x"))
    with patch.object(assist_module.conversation, "async_converse", converse):
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body({"enabled": False, "keyword": "", "groups": False}),
        )
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body({"enabled": True, "keyword": "Haus", "groups": False}, text="Licht aus"),
        )
        # Ältere Bridge ohne „assist“-Feld
        body = _body({})
        body.pop("assist")
        await client.post(f"/api/webhook/{WEBHOOK_ID}", json=body)
        await hass.async_block_till_done(wait_background_tasks=True)
    converse.assert_not_awaited()
    mock_client["send"].assert_not_awaited()
    assert [e.data["assist"] for e in events] == [False, False, False]


async def test_assist_not_for_disallowed_sender(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    converse = AsyncMock(return_value=_result("x"))
    with patch.object(assist_module.conversation, "async_converse", converse):
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body(
                {"enabled": True, "keyword": "", "groups": False}, sender_number="491799999999"
            ),
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    converse.assert_not_awaited()


async def test_assist_in_group(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    converse = AsyncMock(return_value=_result("Es sind 21 Grad."))
    group_msg = {
        "is_group": True,
        "group_id": GROUP,
        "sender_number": "491799999999",
        "text": "Haus wie warm?",
    }
    with patch.object(assist_module.conversation, "async_converse", converse):
        # Gruppen aus → nichts
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body({"enabled": True, "keyword": "Haus", "groups": False}, **group_msg),
        )
        await hass.async_block_till_done(wait_background_tasks=True)
        converse.assert_not_awaited()
        # Gruppen an → Antwort in die Gruppe (Gruppe ist erlaubt, Absender selbst nicht)
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body({"enabled": True, "keyword": "Haus", "groups": True}, **group_msg),
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    assert converse.await_args.args[1] == "wie warm?"
    mock_client["send_group"].assert_awaited_once_with(GROUP, "Es sind 21 Grad.")
    mock_client["send"].assert_not_awaited()


async def test_assist_error_sends_apology(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    with patch.object(
        assist_module.conversation, "async_converse", AsyncMock(side_effect=RuntimeError("kaputt"))
    ):
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body({"enabled": True, "keyword": "", "groups": False}, text="Hallo"),
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    # Testsystem ist englisch → englische Entschuldigung
    mock_client["send"].assert_awaited_once_with(
        "491711111111", "Sorry, Assist is not available right now."
    )
    mock_client["send"].reset_mock()
    hass.config.language = "de"
    with patch.object(
        assist_module.conversation, "async_converse", AsyncMock(side_effect=RuntimeError("kaputt"))
    ):
        await client.post(
            f"/api/webhook/{WEBHOOK_ID}",
            json=_body({"enabled": True, "keyword": "", "groups": False}, text="Hallo"),
        )
        await hass.async_block_till_done(wait_background_tasks=True)
    mock_client["send"].assert_awaited_once_with(
        "491711111111", "Entschuldigung, Assist ist gerade nicht erreichbar."
    )


async def test_assist_uses_real_default_agent(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    """Ohne Mock: echter HA-Standard-Agent antwortet (hier: versteht den Satz nicht)."""
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    await client.post(
        f"/api/webhook/{WEBHOOK_ID}",
        json=_body({"enabled": True, "keyword": "", "groups": False}, text="Blubb blubb"),
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    mock_client["send"].assert_awaited_once()
    number, speech = mock_client["send"].await_args.args
    assert number == "491711111111"
    assert speech  # irgendeine Antwort des Agenten, z. B. „Sorry, I couldn't understand that“
