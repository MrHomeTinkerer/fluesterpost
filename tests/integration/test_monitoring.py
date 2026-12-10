"""Verbindungsüberwachung: Status-Push, Binärsensor, Reparaturen, Blueprint."""

from datetime import timedelta
from pathlib import Path

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.automation.config import (
    AUTOMATION_BLUEPRINT_SCHEMA,
    async_validate_config_item,
)
from homeassistant.components.blueprint import models
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, issue_registry as ir
from homeassistant.setup import async_setup_component
from homeassistant.util.yaml import load_yaml
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.fluesterpost.api import CannotConnect
from custom_components.fluesterpost.const import (
    BLUEPRINT_FILES,
    DOMAIN,
    ISSUE_BRIDGE_UNREACHABLE,
    ISSUE_RELINK_REQUIRED,
)

from .conftest import WEBHOOK_ID, pass_grace_period

BINARY = "binary_sensor.flusterpost_whatsapp_connected"
STATUS = "sensor.flusterpost_status"
BLUEPRINT_DIR = Path(__file__).parents[2] / "custom_components" / DOMAIN / "blueprints"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _push(hass: HomeAssistant, client, status: str, connected: bool) -> None:
    resp = await client.post(
        f"/api/webhook/{WEBHOOK_ID}",
        json={"event": "status", "data": {"status": status, "connected": connected}},
    )
    assert resp.status == 200
    await hass.async_block_till_done()


async def test_status_push_updates_immediately(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, hass_client_no_auth
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    assert hass.states.get(BINARY).state == "on"

    await _push(hass, client, "logged_out", False)
    assert hass.states.get(BINARY).state == "off"
    assert hass.states.get(STATUS).state == "logged_out"
    # Übrige Daten bleiben erhalten
    assert hass.states.get(STATUS).attributes["number"] == "491700000000"

    await _push(hass, client, "connected", True)
    assert hass.states.get(BINARY).state == "on"


async def test_binary_sensor_off_when_bridge_down(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, config_entry)
    mock_client["status"].side_effect = CannotConnect("weg")
    await config_entry.runtime_data.coordinator.async_refresh()
    await pass_grace_period(hass, freezer)
    # Bewusst „aus“ statt „nicht verfügbar“, damit Automationen einfach bleiben
    assert hass.states.get(BINARY).state == "off"
    assert hass.states.get(STATUS).state == "unavailable"


async def test_relink_issue_after_delay(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    issues = ir.async_get(hass)

    await _push(hass, client, "qr", False)
    assert issues.async_get_issue(DOMAIN, ISSUE_RELINK_REQUIRED) is None  # noch nicht

    # Nach 6 Minuten (nächste Abfrage liefert weiter „qr“) → Meldung
    mock_client["status"].return_value = {
        "connected": False,
        "status": "qr",
        "webhook_configured": True,
    }
    freezer.tick(timedelta(minutes=6))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    issue = issues.async_get_issue(DOMAIN, ISSUE_RELINK_REQUIRED)
    assert issue is not None
    assert issue.learn_more_url == "/hassio/ingress/local_fluesterpost_bridge"

    # Wieder verbunden → Meldung verschwindet
    await _push(hass, client, "connected", True)
    assert issues.async_get_issue(DOMAIN, ISSUE_RELINK_REQUIRED) is None


async def test_short_outage_creates_no_issue(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    hass_client_no_auth,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, config_entry)
    client = await hass_client_no_auth()
    await _push(hass, client, "qr", False)
    freezer.tick(timedelta(minutes=2))
    await _push(hass, client, "connected", True)
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_RELINK_REQUIRED) is None


async def test_bridge_unreachable_issue(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, config_entry)
    issues = ir.async_get(hass)
    mock_client["status"].side_effect = CannotConnect("weg")
    for _ in range(7):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, ISSUE_BRIDGE_UNREACHABLE) is not None

    mock_client["status"].side_effect = None
    freezer.tick(timedelta(minutes=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert issues.async_get_issue(DOMAIN, ISSUE_BRIDGE_UNREACHABLE) is None


async def test_issues_removed_on_unload(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    mock_client,
    freezer: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, config_entry)
    mock_client["status"].side_effect = CannotConnect("weg")
    for _ in range(7):
        freezer.tick(timedelta(minutes=1))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_BRIDGE_UNREACHABLE) is not None
    await hass.config_entries.async_unload(config_entry.entry_id)
    assert ir.async_get(hass).async_get_issue(DOMAIN, ISSUE_BRIDGE_UNREACHABLE) is None


@pytest.mark.parametrize(
    ("language", "expected"),
    [("de", "de"), ("de-CH", "de"), ("en", "en"), ("en-GB", "en"), ("fr", "en"), ("nl", "en")],
)
async def test_blueprint_installed_in_language(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client, language: str, expected: str
) -> None:
    """Deutsch nur bei Deutsch, alle anderen Sprachen bekommen den englischen Blueprint."""
    hass.config.language = language
    folder = Path(hass.config.path("blueprints", "automation", DOMAIN))
    await _setup(hass, config_entry)
    installed = sorted(p.name for p in folder.glob("*.yaml"))
    assert installed == [BLUEPRINT_FILES[expected]]
    src = BLUEPRINT_DIR / BLUEPRINT_FILES[expected]
    assert (folder / installed[0]).read_text(encoding="utf-8") == src.read_text(encoding="utf-8")


async def test_blueprint_not_overwritten(hass: HomeAssistant) -> None:
    target = Path(hass.config.path("blueprints", "automation", DOMAIN, BLUEPRINT_FILES["en"]))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# eigene Änderung\n", encoding="utf-8")
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    assert target.read_text(encoding="utf-8") == "# eigene Änderung\n"


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("notify_reconnect", [False, True])
async def test_blueprint_is_valid(hass: HomeAssistant, notify_reconnect: bool, lang: str) -> None:
    """Blueprint-Schema und daraus erzeugte Automation sind für HA gültig."""
    assert await async_setup_component(hass, "homeassistant", {})
    # Companion-App-Integration laden, damit HA deren Geräte-Aktion „notify“ prüfen kann
    assert await async_setup_component(hass, "mobile_app", {})
    blueprint = models.Blueprint(
        load_yaml(BLUEPRINT_DIR / BLUEPRINT_FILES[lang]),
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )
    assert blueprint.validate() is None

    # Ein Handy aus der Companion App simulieren
    phone_entry = MockConfigEntry(domain="mobile_app")
    phone_entry.add_to_hass(hass)
    phone = dr.async_get(hass).async_get_or_create(
        config_entry_id=phone_entry.entry_id, identifiers={("mobile_app", "handy")}, name="Handy"
    )

    inputs = models.BlueprintInputs(
        blueprint,
        {
            "use_blueprint": {
                "path": f"{DOMAIN}/{BLUEPRINT_FILES[lang]}",
                "input": {
                    "connection_sensor": BINARY,
                    "notify_device": phone.id,
                    "notify_reconnect": notify_reconnect,
                },
            }
        },
    )
    inputs.validate()
    config = inputs.async_substitute()
    config.pop("use_blueprint", None)
    result = await async_validate_config_item(hass, "blueprint_test", config)
    assert result is not None
    assert result.validation_error is None, result.validation_error
