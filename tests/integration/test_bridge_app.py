"""App über den Supervisor finden: Host vorschlagen und genaue Fehlermeldungen."""

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.fluesterpost.api import CannotConnect
from custom_components.fluesterpost.bridge_app import AppState, async_find_bridge_app
from custom_components.fluesterpost.const import DOMAIN

STATUS = "custom_components.fluesterpost.api.FluesterpostClient.async_get_status"
IS_HASSIO = "custom_components.fluesterpost.bridge_app.is_hassio"
ADDONS = "homeassistant.components.hassio.get_addons_list"


def _apps(*apps: tuple[str, str]) -> list[dict]:
    return [{"slug": "core_mosquitto", "state": "started"}] + [
        {"slug": slug, "state": state, "name": "Flüsterpost Bridge"} for slug, state in apps
    ]


def _suggested_host(result) -> str | None:
    for key in result["data_schema"].schema:
        if key == CONF_HOST:
            return (key.description or {}).get("suggested_value")
    return None


@pytest.mark.parametrize(
    ("apps", "state", "hostname"),
    [
        (
            _apps(("local_fluesterpost_bridge", "started")),
            AppState.STARTED,
            "local-fluesterpost-bridge",
        ),
        # Aus einem GitHub-Repository installiert: Kennung davor
        (
            _apps(("a1b2c3d4_fluesterpost_bridge", "stopped")),
            AppState.STOPPED,
            "a1b2c3d4-fluesterpost-bridge",
        ),
        (_apps(), AppState.NOT_INSTALLED, None),
    ],
)
async def test_find_bridge_app(hass: HomeAssistant, apps, state, hostname) -> None:
    with patch(IS_HASSIO, return_value=True), patch(ADDONS, return_value=apps):
        app = async_find_bridge_app(hass)
    assert app.state is state
    assert app.hostname == hostname


async def test_find_bridge_app_without_supervisor(hass: HomeAssistant) -> None:
    with patch(IS_HASSIO, return_value=False):
        assert async_find_bridge_app(hass).state is AppState.UNKNOWN
    # Supervisor da, aber Daten noch nicht geladen
    with patch(IS_HASSIO, return_value=True), patch(ADDONS, side_effect=RuntimeError("not ready")):
        assert async_find_bridge_app(hass).state is AppState.UNKNOWN


async def test_config_flow_suggests_host_of_installed_app(hass: HomeAssistant) -> None:
    with (
        patch(IS_HASSIO, return_value=True),
        patch(ADDONS, return_value=_apps(("a1b2c3d4_fluesterpost_bridge", "started"))),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert _suggested_host(result) == "a1b2c3d4-fluesterpost-bridge"
    assert "my.home-assistant.io" in result["description_placeholders"]["add_app_url"]


async def test_config_flow_default_host_without_supervisor(hass: HomeAssistant) -> None:
    with patch(IS_HASSIO, return_value=False):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert _suggested_host(result) == "local-fluesterpost-bridge"


@pytest.mark.parametrize(
    ("apps", "error"),
    [
        (_apps(), "app_not_installed"),
        (_apps(("local_fluesterpost_bridge", "stopped")), "app_not_running"),
        (_apps(("local_fluesterpost_bridge", "started")), "cannot_connect"),
    ],
)
async def test_config_flow_explains_why_bridge_is_unreachable(
    hass: HomeAssistant, apps, error: str
) -> None:
    with patch(IS_HASSIO, return_value=True), patch(ADDONS, return_value=apps):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        with patch(STATUS, AsyncMock(side_effect=CannotConnect("weg"))):
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {"host": "local-fluesterpost-bridge", "port": 8099, "api_key": "k"},
            )
    assert result["errors"] == {"base": error}


async def test_reconfigure_has_app_link(
    hass: HomeAssistant, config_entry: MockConfigEntry, mock_client
) -> None:
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reconfigure_flow(hass)
    assert "add_app_url" in result["description_placeholders"]
