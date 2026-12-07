"""Die Beispiel-Automationen (Seitenleiste/README) müssen für HA gültig sein."""

from pathlib import Path

from homeassistant.components.automation.config import async_validate_config_item
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
import yaml

EXAMPLES = Path(__file__).parents[2] / "examples"


@pytest.mark.parametrize("name", sorted(p.name for p in EXAMPLES.glob("*.yaml")))
async def test_example_is_valid_automation(hass: HomeAssistant, name: str) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    # Für den Auslöser „conversation“ (eigene Assist-Sätze)
    assert await async_setup_component(hass, "conversation", {})
    config = yaml.safe_load((EXAMPLES / name).read_text(encoding="utf-8"))
    result = await async_validate_config_item(hass, name, config)
    assert result is not None
    assert result.validation_error is None, result.validation_error


def test_examples_exist() -> None:
    assert {p.name for p in EXAMPLES.glob("*.yaml")} == {
        "waschmaschine_fertig.yaml",
        "licht_aus_per_whatsapp.yaml",
        "temperatur_im_raum.yaml",
        "rueckfrage_mit_reaktion.yaml",
    }
