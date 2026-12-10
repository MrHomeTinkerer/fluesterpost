"""Gemeinsame Fixtures."""

from __future__ import annotations

from collections.abc import Generator
from datetime import timedelta
import shutil
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigSubentryData
from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.fluesterpost.const import (
    CONF_ALLOWED_SENDERS,
    CONF_RECIPIENT_TYPE,
    CONF_TARGET,
    CONF_WEBHOOK_ID,
    DOMAIN,
    OUTAGE_GRACE,
    RECIPIENT_GROUP,
    RECIPIENT_NUMBER,
    SUBENTRY_RECIPIENT,
)

STATUS_CONNECTED = {
    "connected": True,
    "status": "connected",
    "number": "491700000000",
    "name": "Haus",
    "jid": "491700000000@s.whatsapp.net",
    "queue_length": 0,
    "webhook_configured": True,
}

WEBHOOK_ID = "abc123webhook"


async def pass_grace_period(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Störung so lange bestehen lassen, dass sie angezeigt wird."""
    freezer.tick(OUTAGE_GRACE + timedelta(seconds=1))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Custom Integrations in allen Tests erlauben."""
    return


@pytest.fixture(autouse=True)
async def setup_homeassistant_core(hass) -> None:
    """Kernkomponente laden – in echten Installationen immer vorhanden, Assist braucht sie."""
    assert await async_setup_component(hass, "homeassistant", {})


@pytest.fixture(autouse=True)
def clean_blueprints(hass) -> Generator[None]:
    """Vom Setup angelegten Blueprint nach jedem Test entfernen (Testordner wird geteilt)."""
    yield
    shutil.rmtree(hass.config.path("blueprints", "automation", DOMAIN), ignore_errors=True)


@pytest.fixture
def mock_client() -> Generator[dict[str, AsyncMock]]:
    """Alle Bridge-Aufrufe ersetzen."""
    base = "custom_components.fluesterpost.api.FluesterpostClient"
    with (
        patch(f"{base}.async_get_status", AsyncMock(return_value=dict(STATUS_CONNECTED))) as status,
        patch(f"{base}.async_set_webhook", AsyncMock(return_value=None)) as set_webhook,
        patch(f"{base}.async_send_message", AsyncMock(return_value="MSG1")) as send,
        patch(f"{base}.async_send_group_message", AsyncMock(return_value="MSG2")) as send_group,
        patch(f"{base}.async_send_media", AsyncMock(return_value="MSG3")) as send_media,
        patch(f"{base}.async_react", AsyncMock(return_value=None)) as react,
        patch(
            f"{base}.async_get_groups",
            AsyncMock(
                return_value=[
                    {"id": "120363000000000001@g.us", "name": "Familie", "participants": 3}
                ]
            ),
        ) as groups,
    ):
        yield {
            "status": status,
            "set_webhook": set_webhook,
            "send": send,
            "send_group": send_group,
            "send_media": send_media,
            "react": react,
            "groups": groups,
        }


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """Eingerichtete Integration mit zwei Empfängern."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Flüsterpost",
        data={
            CONF_HOST: "local-fluesterpost-bridge",
            CONF_PORT: 8099,
            CONF_API_KEY: "test-key",
            CONF_WEBHOOK_ID: WEBHOOK_ID,
        },
        options={CONF_ALLOWED_SENDERS: ["491711111111", "120363000000000001@g.us"]},
        subentries_data=[
            ConfigSubentryData(
                data={CONF_RECIPIENT_TYPE: RECIPIENT_NUMBER, CONF_TARGET: "491711111111"},
                subentry_type=SUBENTRY_RECIPIENT,
                title="Ich",
                unique_id="491711111111",
            ),
            ConfigSubentryData(
                data={CONF_RECIPIENT_TYPE: RECIPIENT_GROUP, CONF_TARGET: "120363000000000001@g.us"},
                subentry_type=SUBENTRY_RECIPIENT,
                title="Familie",
                unique_id="120363000000000001@g.us",
            ),
        ],
    )
