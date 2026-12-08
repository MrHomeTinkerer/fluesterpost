"""Tests für Config Flow, Options Flow, Reconfigure, Reauth und Empfänger."""

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.fluesterpost.api import CannotConnect, InvalidAuth
from custom_components.fluesterpost.const import (
    CONF_ALLOWED_SENDERS,
    CONF_RECIPIENT_TYPE,
    CONF_TARGET,
    CONF_WEBHOOK_ID,
    DOMAIN,
    RECIPIENT_GROUP,
    RECIPIENT_NUMBER,
    SUBENTRY_RECIPIENT,
)

STATUS = "custom_components.fluesterpost.api.FluesterpostClient.async_get_status"
USER_INPUT = {CONF_HOST: "local-fluesterpost-bridge", CONF_PORT: 8099, CONF_API_KEY: " key "}


async def test_user_flow_success(hass: HomeAssistant, mock_client) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Flüsterpost"
    data = result["data"]
    assert data[CONF_HOST] == "local-fluesterpost-bridge"
    assert data[CONF_PORT] == 8099
    assert data[CONF_API_KEY] == "key"
    assert len(data[CONF_WEBHOOK_ID]) == 64
    assert result["options"] == {CONF_ALLOWED_SENDERS: []}


async def test_user_flow_errors_then_success(hass: HomeAssistant, mock_client) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    for exc, error in ((CannotConnect("x"), "cannot_connect"), (InvalidAuth("x"), "invalid_auth")):
        with patch(STATUS, AsyncMock(side_effect=exc)):
            result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
        assert result["type"] is FlowResultType.FORM
        assert result["errors"] == {"base": error}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_single_instance(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_reconfigure(hass: HomeAssistant, config_entry: MockConfigEntry, mock_client) -> None:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await config_entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "anderer-host", CONF_PORT: 8100, CONF_API_KEY: "neu"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data[CONF_HOST] == "anderer-host"
    assert config_entry.data[CONF_API_KEY] == "neu"
    assert config_entry.data[CONF_WEBHOOK_ID]  # bleibt erhalten
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED


async def test_reauth(hass: HomeAssistant, config_entry: MockConfigEntry, mock_client) -> None:
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reauth_flow(hass)
    assert result["step_id"] == "reauth_confirm"
    with patch(STATUS, AsyncMock(side_effect=InvalidAuth("x"))):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_API_KEY: "falsch"}
        )
    assert result["errors"] == {"base": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_API_KEY: "richtig"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data[CONF_API_KEY] == "richtig"
    # Integration war nicht geladen → wird mit dem neuen Schlüssel neu gestartet
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.LOADED


async def test_options_flow(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"]["webhook_url"].endswith("/api/webhook/abc123webhook")

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_ALLOWED_SENDERS: ["abc"]}
    )
    assert result["errors"] == {CONF_ALLOWED_SENDERS: "invalid_sender"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_ALLOWED_SENDERS: ["+49 171 3333333", "120363000000000009@g.us", "+49 171 3333333"]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_ALLOWED_SENDERS] == ["120363000000000009@g.us", "491713333333"]


async def test_options_flow_offers_recipients(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    """Angelegte Empfänger stehen mit Namen zur Auswahl, eigene Werte bleiben erhalten."""
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_ALLOWED_SENDERS: ["491711111111", "123456789@lid"]}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    selector = next(v for k, v in result["data_schema"].schema.items() if k == CONF_ALLOWED_SENDERS)
    assert selector.config["multiple"] is True
    assert selector.config["custom_value"] is True
    assert selector.config["options"] == [
        {"value": "491711111111", "label": "Ich (+491711111111)"},
        {"value": "120363000000000001@g.us", "label": "Familie 👥"},
        {"value": "123456789@lid", "label": "123456789@lid"},
    ]

    # Gruppe aus den Empfängern anhaken → wird wie bisher gespeichert
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_ALLOWED_SENDERS: ["491711111111", "120363000000000001@g.us", "123456789@lid"]},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options[CONF_ALLOWED_SENDERS] == [
        "120363000000000001@g.us",
        "123456789@lid",
        "491711111111",
    ]


async def test_subentry_number(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.subentries.async_init(
        (config_entry.entry_id, SUBENTRY_RECIPIENT), context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "number"}
    )
    assert result["step_id"] == "number"

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_NAME: "Alex", CONF_TARGET: "abc"}
    )
    assert result["errors"] == {CONF_TARGET: "invalid_number"}

    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_NAME: "Alex", CONF_TARGET: "+49 171 4444444"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    sub = next(s for s in config_entry.subentries.values() if s.title == "Alex")
    assert dict(sub.data) == {CONF_RECIPIENT_TYPE: RECIPIENT_NUMBER, CONF_TARGET: "491714444444"}
    # Nach dem Neuladen gibt es die neue Notify-Entity
    assert hass.states.get("notify.whatsapp_alex") is not None


async def test_subentry_duplicate(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.subentries.async_init(
        (config_entry.entry_id, SUBENTRY_RECIPIENT), context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "number"}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_NAME: "Nochmal ich", CONF_TARGET: "491711111111"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_subentry_group_from_list(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    mock_client["groups"].return_value = [
        {"id": "120363000000000002@g.us", "name": "Nachbarn", "participants": 5}
    ]
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.subentries.async_init(
        (config_entry.entry_id, SUBENTRY_RECIPIENT), context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"next_step_id": "group"}
    )
    assert result["step_id"] == "group"
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {CONF_TARGET: "120363000000000002@g.us"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Nachbarn"
    await hass.async_block_till_done()
    sub = next(s for s in config_entry.subentries.values() if s.title == "Nachbarn")
    assert sub.data[CONF_RECIPIENT_TYPE] == RECIPIENT_GROUP
