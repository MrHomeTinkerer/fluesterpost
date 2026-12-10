"""Kurze Aussetzer ausblenden und Push-Nachricht über die Home-Assistant-App."""

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_fire_time_changed,
)

from custom_components.fluesterpost.api import CannotConnect

from .conftest import STATUS_CONNECTED, WEBHOOK_ID, pass_grace_period

BINARY = "binary_sensor.flusterpost_whatsapp_connected"
STATUS = "sensor.flusterpost_status"
DOWN = {"connected": False, "status": "disconnected", "webhook_configured": True}


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _post(hass: HomeAssistant, client, event: str, data: Any):
    resp = await client.post(f"/api/webhook/{WEBHOOK_ID}", json={"event": event, "data": data})
    assert resp.status == 200
    await hass.async_block_till_done(wait_background_tasks=True)
    return resp


async def _status(hass: HomeAssistant, client, status: str) -> None:
    await _post(hass, client, "status", {"status": status, "connected": status == "connected"})


async def _tick(hass: HomeAssistant, freezer: FrozenDateTimeFactory, seconds: int) -> None:
    """Zeit in kleinen Schritten vergehen lassen, wie im echten Betrieb."""
    for _ in range(seconds // 15):
        freezer.tick(timedelta(seconds=15))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)


# ---------- Kurze Aussetzer ----------


async def test_short_dropouts_are_hidden(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Genau das Muster aus dem echten Betrieb: getrennt → verbindet → verbunden in 3 s."""
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    changes = async_capture_events(hass, "state_changed")
    for _ in range(5):
        await _status(hass, client, "disconnected")
        freezer.tick(timedelta(seconds=2))
        await _status(hass, client, "connecting")
        freezer.tick(timedelta(seconds=1))
        await _status(hass, client, "connected")
        freezer.tick(timedelta(seconds=40))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    seen = {e.data["new_state"].state for e in changes if e.data["entity_id"] in (BINARY, STATUS)}
    assert seen <= {"on", "connected"}
    assert hass.states.get(STATUS).attributes["number"] == "491700000000"
    assert config_entry.runtime_data.coordinator.outage_since is None


async def test_long_outage_is_shown_after_grace(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    mock_client["status"].return_value = dict(DOWN)
    await _status(hass, client, "disconnected")
    await _tick(hass, freezer, 45)
    assert hass.states.get(BINARY).state == "on"
    await _tick(hass, freezer, 30)
    assert hass.states.get(BINARY).state == "off"
    assert hass.states.get(STATUS).state == "disconnected"

    # Zurück → sofort; der nächste Aussetzer bekommt wieder die volle Frist
    mock_client["status"].return_value = dict(STATUS_CONNECTED)
    await _status(hass, client, "connected")
    assert hass.states.get(BINARY).state == "on"
    await _status(hass, client, "disconnected")
    assert hass.states.get(BINARY).state == "on"


async def test_bridge_restart_is_hidden(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    freezer: FrozenDateTimeFactory,
) -> None:
    """Fällt eine Abfrage genau in einen Neustart der App, ändert sich nichts."""
    await _setup(hass, config_entry)
    coordinator = config_entry.runtime_data.coordinator
    mock_client["status"].side_effect = CannotConnect("weg")
    await coordinator.async_refresh()
    assert hass.states.get(STATUS).state == "connected"
    mock_client["status"].side_effect = None
    await pass_grace_period(hass, freezer)
    assert hass.states.get(STATUS).state == "connected"
    assert coordinator.outage_since is None


async def test_relink_is_shown_immediately_during_grace(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    await _status(hass, client, "disconnected")
    assert hass.states.get(STATUS).state == "connected"
    await _status(hass, client, "qr")
    assert hass.states.get(STATUS).state == "qr"
    assert hass.states.get(BINARY).state == "off"


async def test_unload_during_grace(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    """Der laufende Timer wird beim Entladen beendet (sonst meldet das Testpaket ihn)."""
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    await _status(hass, client, "disconnected")
    assert await hass.config_entries.async_unload(config_entry.entry_id)


# ---------- Push-Nachricht ----------


@pytest.fixture
def phones(hass: HomeAssistant) -> dict[str, er.RegistryEntry]:
    """Zwei Geräte mit der Home-Assistant-App, dazu Entitäten, die nicht zählen."""
    entry = MockConfigEntry(domain="mobile_app")
    entry.add_to_hass(hass)
    devices, entities = dr.async_get(hass), er.async_get(hass)
    result = {}
    for key, name in (("b", "Zweites Handy"), ("a", "Erstes Handy")):
        device = devices.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={("mobile_app", key)}, name=name
        )
        result[key] = entities.async_get_or_create(
            "notify", "mobile_app", key, config_entry=entry, device_id=device.id
        )
    entities.async_get_or_create("sensor", "mobile_app", "akku", config_entry=entry)
    entities.async_get_or_create("notify", "andere", "x")
    entities.async_get_or_create(
        "notify", "mobile_app", "aus", disabled_by=er.RegistryEntryDisabler.USER
    )
    return result


@pytest.fixture
def pushes(hass: HomeAssistant, phones) -> list[ServiceCall]:
    """Ersetzt notify.send_message erst nach dem Setup (siehe _start)."""
    return []


async def _start(hass, config_entry, mock_client, pushes, **settings: Any) -> None:
    notify = {"enabled": True, "devices": [], "delay_minutes": 5, "reconnect": False, **settings}
    mock_client["status"].return_value = {**STATUS_CONNECTED, "notify": notify}
    await _setup(hass, config_entry)

    async def _send(call: ServiceCall) -> None:
        pushes.append(call)
        if call.data["entity_id"] in ("notify.kaputt", ["notify.kaputt"]):
            raise HomeAssistantError("nicht verbunden")

    hass.services.async_register("notify", "send_message", _send)


def _down(mock_client, status: str = "disconnected") -> None:
    notify = mock_client["status"].return_value["notify"]
    mock_client["status"].return_value = {**DOWN, "status": status, "notify": notify}


async def test_push_after_delay_once_and_on_reconnect(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
    phones,
    pushes,
) -> None:
    hass.config.language = "de"
    await _start(hass, config_entry, mock_client, pushes, devices=[phones["a"].id], reconnect=True)
    client = await hass_client_no_auth()
    _down(mock_client)
    await _status(hass, client, "disconnected")
    await _tick(hass, freezer, 4 * 60 + 30)
    assert not pushes
    await _tick(hass, freezer, 60)
    assert len(pushes) == 1
    assert pushes[0].data["entity_id"] in (phones["a"].entity_id, [phones["a"].entity_id])
    assert pushes[0].data["title"] == "WhatsApp getrennt"
    await _tick(hass, freezer, 20 * 60)
    assert len(pushes) == 1  # nur einmal je Störung

    await _status(hass, client, "connected")
    assert [p.data["title"] for p in pushes[1:]] == ["WhatsApp verbunden"]


@pytest.mark.parametrize(
    ("settings", "expected"),
    [({"enabled": False}, 0), ({"reconnect": False}, 1), ({"devices": []}, 0)],
)
async def test_push_respects_settings(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
    phones,
    pushes,
    settings,
    expected,
) -> None:
    await _start(
        hass, config_entry, mock_client, pushes, **{"devices": [phones["a"].id], **settings}
    )
    client = await hass_client_no_auth()
    _down(mock_client)
    await _status(hass, client, "disconnected")
    await _tick(hass, freezer, 7 * 60)
    await _status(hass, client, "connected")
    assert len(pushes) == expected


async def test_no_push_for_short_outage(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
    phones,
    pushes,
) -> None:
    """Auch keine „wieder verbunden“-Nachricht, wenn vorher nichts gemeldet wurde."""
    await _start(hass, config_entry, mock_client, pushes, devices=[phones["a"].id], reconnect=True)
    client = await hass_client_no_auth()
    _down(mock_client)
    await _status(hass, client, "disconnected")
    await _tick(hass, freezer, 3 * 60)
    await _status(hass, client, "connected")
    assert not pushes


async def test_push_when_app_is_down(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    freezer: FrozenDateTimeFactory,
    phones,
    pushes,
) -> None:
    """Die App selbst läuft nicht mehr: Die Integration meldet sich trotzdem, an alle Geräte."""
    await _start(hass, config_entry, mock_client, pushes, devices=[phones["a"].id, phones["b"].id])
    mock_client["status"].side_effect = CannotConnect("weg")
    await _tick(hass, freezer, 8 * 60)
    assert [p.data["title"] for p in pushes] == ["Flüsterpost not reachable"] * 2


async def test_push_relink_and_settings_changed_live(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
    phones,
    pushes,
) -> None:
    """Einstellungen aus der App wirken sofort, ohne auf die nächste Abfrage zu warten."""
    await _start(hass, config_entry, mock_client, pushes, enabled=False)
    client = await hass_client_no_auth()
    _down(mock_client, "qr")
    await _status(hass, client, "qr")
    await _tick(hass, freezer, 3 * 60)
    assert not pushes
    new = {"enabled": True, "devices": [phones["a"].id], "delay_minutes": 2, "reconnect": False}
    await _post(hass, client, "notify_settings", new)
    assert [p.data["title"] for p in pushes] == ["WhatsApp logged out"]


async def test_device_list_for_the_app(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth, phones
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    resp = await _post(hass, client, "notify_devices", {})
    assert await resp.json() == {
        "devices": [
            {"id": phones["a"].id, "name": "Erstes Handy"},
            {"id": phones["b"].id, "name": "Zweites Handy"},
        ]
    }


async def test_test_message_reports_failures(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    phones,
    pushes,
) -> None:
    await _start(hass, config_entry, mock_client, pushes)
    er.async_get(hass).async_update_entity(phones["b"].entity_id, new_entity_id="notify.kaputt")
    client = await hass_client_no_auth()
    devices = [phones["b"].id, "gibtesnicht", phones["a"].id]
    resp = await _post(hass, client, "notify_test", {"devices": devices})
    # Ein Fehler hält die anderen Geräte nicht auf; Umbenennen schadet der Auswahl nicht
    assert await resp.json() == {"sent": 1, "failed": ["Zweites Handy", "?"]}
    resp = await _post(hass, client, "notify_test", {"devices": "quatsch"})
    assert await resp.json() == {"sent": 0, "failed": []}
