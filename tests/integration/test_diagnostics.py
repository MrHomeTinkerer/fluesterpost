"""Diagnose-Download und Verfügbarkeit der Benachrichtigungs-Entitäten."""

import json

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.fluesterpost.api import CannotConnect
from custom_components.fluesterpost.diagnostics import async_get_config_entry_diagnostics

from .conftest import WEBHOOK_ID, pass_grace_period


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_diagnostics_contain_no_private_data(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    await _setup(hass, config_entry)
    diag = await async_get_config_entry_diagnostics(hass, config_entry)
    text = json.dumps(diag, ensure_ascii=False)

    # Nichts davon darf in der Datei stehen
    for secret in (
        "test-key",  # API-Schlüssel
        WEBHOOK_ID,  # Webhook-ID
        "491700000000",  # eigene Nummer (Status der Bridge)
        "491711111111",  # Empfänger und erlaubte Absender
        "120363000000000001",  # Gruppen-ID
        "Haus",  # WhatsApp-Name
        "Familie",  # Empfänger-Titel
        "/api/webhook/",
    ):
        assert secret not in text, f"{secret} steht in der Diagnose"

    # Was zur Fehlersuche hilft, ist da
    assert diag["bridge"]["last_update_success"] is True
    assert diag["bridge"]["connected"] is True
    assert diag["bridge"]["status"]["status"] == "connected"
    assert diag["entry"]["options"]["allowed_senders_count"] == 2
    assert [r["type"] for r in diag["entry"]["recipients"]] == ["number", "group"]
    assert diag["entry"]["data"]["host"] == "local-fluesterpost-bridge"


async def test_notify_unavailable_when_whatsapp_or_bridge_down(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, config_entry)
    assert hass.states.get("notify.whatsapp_ich").state != "unavailable"

    # WhatsApp abgemeldet (Statusmeldung der Bridge)
    client = await hass_client_no_auth()
    await client.post(
        f"/api/webhook/{WEBHOOK_ID}",
        json={"event": "status", "data": {"status": "logged_out", "connected": False}},
    )
    await hass.async_block_till_done()
    assert hass.states.get("notify.whatsapp_ich").state == "unavailable"

    # Wieder verbunden
    await client.post(
        f"/api/webhook/{WEBHOOK_ID}",
        json={"event": "status", "data": {"status": "connected", "connected": True}},
    )
    await hass.async_block_till_done()
    assert hass.states.get("notify.whatsapp_ich").state != "unavailable"

    # App nicht erreichbar
    mock_client["status"].side_effect = CannotConnect("weg")
    await config_entry.runtime_data.coordinator.async_refresh()
    await pass_grace_period(hass, freezer)
    assert hass.states.get("notify.whatsapp_familie").state == "unavailable"
