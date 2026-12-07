"""Die Beispiel-Automationen (Seitenleiste/README) müssen für HA gültig sein."""

from pathlib import Path

from homeassistant.components.automation.config import async_validate_config_item
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
import pytest
import yaml

EXAMPLES = Path(__file__).parents[2] / "examples"


@pytest.mark.parametrize(
    "name", sorted(str(p.relative_to(EXAMPLES)) for p in EXAMPLES.glob("*/*.yaml"))
)
async def test_example_is_valid_automation(hass: HomeAssistant, name: str) -> None:
    assert await async_setup_component(hass, "homeassistant", {})
    # Für den Auslöser „conversation“ (eigene Assist-Sätze)
    assert await async_setup_component(hass, "conversation", {})
    config = yaml.safe_load((EXAMPLES / name).read_text(encoding="utf-8"))
    result = await async_validate_config_item(hass, name, config)
    assert result is not None
    assert result.validation_error is None, result.validation_error


def test_examples_exist_in_both_languages() -> None:
    found = {str(p.relative_to(EXAMPLES)) for p in EXAMPLES.glob("*/*.yaml")}
    assert found == {
        "de/waschmaschine_fertig.yaml",
        "de/licht_aus_per_whatsapp.yaml",
        "de/temperatur_im_raum.yaml",
        "de/rueckfrage_mit_reaktion.yaml",
        "en/washing_machine_done.yaml",
        "en/lights_off_via_whatsapp.yaml",
        "en/temperature_in_room.yaml",
        "en/question_with_reaction.yaml",
    }
